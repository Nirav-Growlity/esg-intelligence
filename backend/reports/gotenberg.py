"""PDFs and chart images from HTML, through Gotenberg's Chromium (ADR 0005 D7, ADR 0022).

Everything a page needs travels in the request: `index.html`, scripts, fonts, images and data.
The service is started without network access, so a page that asks for anything else gets
nothing.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

import httpx
from django.conf import settings

# Rendering a long deck takes a while; Gotenberg's own limit is 180 s (compose files).
TIMEOUT: Final = httpx.Timeout(200.0, connect=10.0)
# Pages that draw with JavaScript set this flag when they are done.
READY: Final = "window.reportReady === true"


class RenderError(RuntimeError):
    """Gotenberg refused or failed a render."""


@dataclass(frozen=True)
class Page:
    """Paper size and margins, with CSS units (`420mm`, `1920px`)."""

    width: str
    height: str
    margin_top: str = "0"
    margin_bottom: str = "0"
    margin_left: str = "0"
    margin_right: str = "0"


A2_LANDSCAPE: Final = Page("594mm", "420mm", "10mm", "16mm", "10mm", "10mm")
SLIDE: Final = Page("1920px", "1080px")


def _post(
    route: str,
    files: Mapping[str, bytes],
    fields: Mapping[str, str],
    timeout: httpx.Timeout = TIMEOUT,
) -> bytes:
    multipart = [("files", (name, body, _content_type(name))) for name, body in files.items()]
    try:
        response = httpx.post(
            f"{settings.GOTENBERG_URL.rstrip('/')}{route}",
            data=dict(fields),
            files=multipart,
            timeout=timeout,
        )
    except httpx.HTTPError as error:
        raise RenderError(f"Gotenberg unreachable: {type(error).__name__}") from error
    if response.status_code != 200:
        raise RenderError(f"Gotenberg {response.status_code}: {response.text[:300]}")
    return response.content


def _content_type(name: str) -> str:
    lower = name.lower()
    for suffix, kind in (
        (".html", "text/html"),
        (".js", "text/javascript"),
        (".css", "text/css"),
        (".json", "application/json"),
        (".png", "image/png"),
        (".jpg", "image/jpeg"),
        (".svg", "image/svg+xml"),
        (".woff2", "font/woff2"),
        (".ttf", "font/ttf"),
        (".otf", "font/otf"),
        (".pdf", "application/pdf"),
    ):
        if lower.endswith(suffix):
            return kind
    return "application/octet-stream"


def html_to_pdf(
    index_html: str,
    *,
    page: Page,
    assets: Mapping[str, bytes] | None = None,
    footer_html: str | None = None,
    header_html: str | None = None,
    wait_for_ready: bool = False,
    single_page: bool = False,
) -> bytes:
    files: dict[str, bytes] = {"index.html": index_html.encode(), **(assets or {})}
    if footer_html is not None:
        files["footer.html"] = footer_html.encode()
    if header_html is not None:
        files["header.html"] = header_html.encode()
    fields = {
        "paperWidth": page.width,
        "paperHeight": page.height,
        "marginTop": page.margin_top,
        "marginBottom": page.margin_bottom,
        "marginLeft": page.margin_left,
        "marginRight": page.margin_right,
        "printBackground": "true",
        "emulatedMediaType": "screen",
        "singlePage": "true" if single_page else "false",
    }
    if wait_for_ready:
        fields["waitForExpression"] = READY
    return _post("/forms/chromium/convert/html", files, fields)


def html_to_png(
    index_html: str,
    *,
    width: int,
    height: int,
    assets: Mapping[str, bytes] | None = None,
    wait_for_ready: bool = False,
    transparent: bool = False,
    timeout: float | None = None,
) -> bytes:
    files: dict[str, bytes] = {"index.html": index_html.encode(), **(assets or {})}
    fields = {"width": str(width), "height": str(height), "format": "png", "clip": "true"}
    if wait_for_ready:
        fields["waitForExpression"] = READY
    if transparent:
        fields["omitBackground"] = "true"
    limit = httpx.Timeout(timeout, connect=10.0) if timeout is not None else TIMEOUT
    return _post("/forms/chromium/screenshot/html", files, fields, limit)


def merge(pdfs: list[bytes]) -> bytes:
    if len(pdfs) == 1:
        return pdfs[0]
    files = {f"{index:04d}.pdf": body for index, body in enumerate(pdfs)}
    return _post("/forms/pdf/merge", files, {})

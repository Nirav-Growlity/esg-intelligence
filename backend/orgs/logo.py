"""The organization logo check (organizations.md, "Calculations: logo acceptance"): the file's name
and declared type, then its decoded content, then the name against the decoded format. What passes
comes back with the bytes to store: PNG and JPEG as uploaded, SVG and WebP as the checked PNG,
since Word reports embed neither (ADR 0024, 2)."""

import hashlib
import io
import re
import time
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Final

import structlog
from django.db import transaction
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat

from audit.writer import record
from files.storage import store
from orgs.models import Organization
from reports import gotenberg
from tenancy.scope import current, scoped

log = structlog.get_logger(__name__)

MAX_BYTES: Final = 10 * 1024 * 1024
MAX_PIXELS: Final = 25_000_000
EDGE: Final = 1600
MIN_LONG: Final = 220
MIN_SHORT: Final = 48
# Pixels at or above this alpha are the visible logo; below it, padding.
VISIBLE_ALPHA: Final = 16
OPAQUE_ALPHA: Final = 250
SVG_TIMEOUT: Final = 30.0

# Extension: the decoded format it names, and the types a browser may declare for it.
FORMATS: Final = {
    "png": ("png", ("image/png",)),
    "jpg": ("jpeg", ("image/jpeg", "image/jpg")),
    "jpeg": ("jpeg", ("image/jpeg", "image/jpg")),
    "webp": ("webp", ("image/webp",)),
    "svg": ("svg", ("image/svg+xml",)),
}
_PILLOW_FORMATS: Final = {"PNG": "png", "JPEG": "jpeg", "MPO": "jpeg", "WEBP": "webp"}
CONTENT_TYPES: Final = {
    "png": "image/png",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "svg": "image/svg+xml",
}

# Not a plain logo export (companyLogoValidation.ts:21-29).
UNSAFE_SVG: Final = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"<script",
        r"<foreignObject",
        r"<!ENTITY",
        r"@import",
        r"\son[a-z]+\s*=",
        r"\bhref\s*=\s*[\"']\s*(?!#|data:image/)",
        r"url\(\s*[\"']?\s*(?!#|data:image/)",
    )
)
# CSS absolute units at today's decoder's 72 dpi.
_UNITS: Final = {"": 1.0, "px": 1.0, "pt": 1.0, "pc": 12.0, "in": 72.0, "cm": 72 / 2.54}
_UNITS_MM: Final = 72 / 25.4
_LENGTH: Final = re.compile(r"^\s*([0-9]*\.?[0-9]+(?:e[-+]?[0-9]+)?)\s*([a-z%]*)\s*$", re.I)

MESSAGES: Final = {
    "empty": "This image is empty. Export the logo again as PNG, JPG/JPEG, WebP or SVG and retry.",
    "file_too_large": "This file exceeds 10 MB. Upload a smaller logo file.",
    "name": (
        "Upload a static PNG, JPG/JPEG, WebP or SVG logo with a matching file extension and "
        "format. Export the image again rather than renaming it."
    ),
    "format": (
        "Upload a static PNG, JPG/JPEG, WebP or SVG logo. Other file formats are not supported."
    ),
    "unsafe_svg": (
        "Upload a plain SVG logo without scripts, embedded web content or links to other files."
    ),
    "animated": (
        "Upload a static PNG, JPG/JPEG, WebP or SVG logo. Animated images are not supported."
    ),
    "too_many_pixels": (
        "This image is too large to process safely. Export a smaller logo, preferably 800-1600 px "
        "on its longest side."
    ),
    "prepared_too_large": (
        "This image cannot be prepared within the report image-size limit. Export a smaller PNG, "
        "JPG/JPEG, WebP or SVG logo."
    ),
    "invisible": (
        "This image is fully transparent or has no visible logo. Upload a PNG with a visible "
        "company mark."
    ),
    "blank": (
        "This image appears blank or contains only a background. Upload a company logo with a "
        "visible mark."
    ),
    "corrupt": (
        "We could not read this image. Export the logo again as PNG, JPG/JPEG, WebP or SVG and "
        "retry."
    ),
    "mismatch": (
        "The image format does not match its filename. Export the logo again as PNG, JPG/JPEG, "
        "WebP or SVG."
    ),
}

# Draws an SVG to a PNG of the given size, transparent where the SVG draws nothing.
SvgRenderer = Callable[[bytes, int, int], bytes]


class LogoRejected(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class StoredLogo:
    name: str
    content_type: str
    data: bytes


@dataclass(frozen=True)
class CheckedLogo:
    width: int
    height: int
    usable_width: int
    usable_height: int
    stored: StoredLogo


def draw_svg(svg: bytes, width: int, height: int) -> bytes:
    """Gotenberg's Chromium, which has no network, so the drawing loads nothing else."""
    page = (
        "<!doctype html><html><head><style>html,body{margin:0;background:transparent}"
        f"img{{display:block;width:{width}px;height:{height}px}}</style></head>"
        '<body><img src="logo.svg" alt=""></body></html>'
    )
    return gotenberg.html_to_png(
        page,
        width=width,
        height=height,
        assets={"logo.svg": svg},
        transparent=True,
        timeout=SVG_TIMEOUT,
    )


def check(
    name: str, content_type: str, data: bytes, *, render_svg: SvgRenderer | None = None
) -> CheckedLogo:
    """Raises `LogoRejected` with today's code and message. A failure of the SVG renderer itself
    is not the image's fault and propagates as is. SVGs go to `draw_svg` unless given another."""
    _check_file(name, content_type, len(data))
    checked, fmt = _check_content(data, render_svg or draw_svg)
    if FORMATS.get(_extension(name), ("", ()))[0] != fmt:
        raise LogoRejected("unsupported_format", MESSAGES["mismatch"])
    if fmt in ("svg", "webp"):
        stored = StoredLogo(
            re.sub(r"\.(svg|webp)$", ".png", name, flags=re.IGNORECASE), "image/png", checked[1]
        )
    else:
        stored = StoredLogo(name, CONTENT_TYPES[fmt], data)
    width, height, usable_width, usable_height = checked[0]
    return CheckedLogo(width, height, usable_width, usable_height, stored)


def _extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower()


def _check_file(name: str, content_type: str, size: int) -> None:
    if size == 0:
        raise LogoRejected("empty", MESSAGES["empty"])
    if size > MAX_BYTES:
        raise LogoRejected("too_large", MESSAGES["file_too_large"])
    supported = FORMATS.get(_extension(name))
    declared = content_type.lower()
    generic = declared in ("", "application/octet-stream")
    if supported is None or (not generic and declared not in supported[1]):
        raise LogoRejected("unsupported_format", MESSAGES["name"])


def _check_content(
    data: bytes, render_svg: SvgRenderer
) -> tuple[tuple[tuple[int, int, int, int], bytes], str]:
    """((width, height, usable width, usable height), checked PNG), decoded format."""
    if not data:
        raise LogoRejected("empty", MESSAGES["empty"])
    if len(data) > MAX_BYTES:
        raise LogoRejected("too_large", MESSAGES["file_too_large"])
    if _looks_like_svg(data):
        source = _drawn_svg(data, render_svg)
        fmt = "svg"
    else:
        source = _decoded(data)
        fmt = _PILLOW_FORMATS[source.format or ""]
    with source:
        return _measured(source), fmt


def _looks_like_svg(data: bytes) -> bool:
    head = data[:4096].removeprefix(b"\xef\xbb\xbf").lstrip()
    return head.startswith(b"<") and b"<svg" in head


def _decoded(data: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(data))
    except Image.DecompressionBombError as error:
        raise LogoRejected("too_many_pixels", MESSAGES["too_many_pixels"]) from error
    except Exception as error:
        raise LogoRejected("corrupt", MESSAGES["corrupt"]) from error
    if image.format not in _PILLOW_FORMATS:
        image.close()
        raise LogoRejected("unsupported_format", MESSAGES["format"])
    # Today's decoder reads one page of a PNG, so only WebP can be animated.
    if image.format == "WEBP" and getattr(image, "n_frames", 1) > 1:
        image.close()
        raise LogoRejected("animated", MESSAGES["animated"])
    return image


def _drawn_svg(data: bytes, render_svg: SvgRenderer) -> Image.Image:
    text = data.decode("utf-8", errors="replace")
    # Entities are refused before the parser could expand them.
    if "<!entity" in text.lower():
        raise LogoRejected("unsupported_format", MESSAGES["unsafe_svg"])
    try:
        # Entities are refused above and expat loads nothing external.
        root = ET.fromstring(data)  # noqa: S314
    except ET.ParseError as error:
        raise LogoRejected("corrupt", MESSAGES["corrupt"]) from error
    size = _svg_size(root) if root.tag.rsplit("}", 1)[-1] == "svg" else None
    if size is None:
        raise LogoRejected("corrupt", MESSAGES["corrupt"])
    if any(pattern.search(text) for pattern in UNSAFE_SVG):
        raise LogoRejected("unsupported_format", MESSAGES["unsafe_svg"])
    # Drawn so its longest side reaches 1600, at most 2400 dpi (companyLogoValidation.ts:83).
    scale = min(2400 / 72, EDGE / max(size))
    width, height = (max(1, int(side * scale + 0.5)) for side in size)
    if width * height > MAX_PIXELS:
        raise LogoRejected("too_many_pixels", MESSAGES["too_many_pixels"])
    return _decoded(render_svg(data, width, height))


def _svg_size(root: ET.Element) -> tuple[float, float] | None:
    width = _length(root.get("width"))
    height = _length(root.get("height"))
    box = _view_box(root.get("viewBox"))
    if width is None and height is None:
        return box
    if width is not None and height is not None:
        return width, height
    if box is None:
        return None
    if width is not None:
        return width, width * box[1] / box[0]
    if height is not None:
        return height * box[0] / box[1], height
    return None


def _length(value: str | None) -> float | None:
    match = _LENGTH.match(value or "")
    if match is None:
        return None
    unit = match.group(2).lower()
    factor = _UNITS_MM if unit == "mm" else _UNITS.get(unit)
    number = float(match.group(1)) * factor if factor is not None else 0.0
    return number if number > 0 else None


def _view_box(value: str | None) -> tuple[float, float] | None:
    parts = re.split(r"[\s,]+", (value or "").strip())
    try:
        width, height = float(parts[2]), float(parts[3])
    except IndexError, ValueError:
        return None
    return (width, height) if width > 0 and height > 0 else None


def _measured(source: Image.Image) -> tuple[tuple[int, int, int, int], bytes]:
    if source.width * source.height > MAX_PIXELS:
        raise LogoRejected("too_many_pixels", MESSAGES["too_many_pixels"])
    try:
        orientation = source.getexif().get(0x0112, 1)
        normalized = ImageOps.exif_transpose(source).convert("RGBA")
        normalized.thumbnail((EDGE, EDGE), Image.Resampling.LANCZOS)
    except Exception as error:
        raise LogoRejected("corrupt", MESSAGES["corrupt"]) from error
    normalized_png = _png(normalized)
    if len(normalized_png) > MAX_BYTES:
        raise LogoRejected("too_large", MESSAGES["prepared_too_large"])

    rgb = normalized.convert("RGB")
    alpha = normalized.getchannel("A")
    low, _high = alpha.getextrema()
    min_alpha = int(low)  # type: ignore[arg-type]
    visible = alpha.point(lambda a: 255 if a >= VISIBLE_ALPHA else 0)
    box = visible.getbbox()
    if box is None:
        raise LogoRejected("invisible", MESSAGES["invisible"])
    spread = ImageStat.Stat(rgb, visible).extrema
    if min_alpha >= OPAQUE_ALPHA and all(high - low <= 2 for low, high in spread):
        raise LogoRejected("blank", MESSAGES["blank"])
    if min_alpha >= OPAQUE_ALPHA:
        box = _without_white_background(rgb, box)

    usable_width, usable_height = box[2] - box[0], box[3] - box[1]
    if max(usable_width, usable_height) < MIN_LONG or min(usable_width, usable_height) < MIN_SHORT:
        raise LogoRejected(
            "too_small",
            f"The visible logo is {usable_width} x {usable_height} px. Upload a logo with a "
            f"longest side of at least {MIN_LONG} px and a shortest side of at least "
            f"{MIN_SHORT} px.",
        )
    # Only transparent padding is cropped, never opaque branding or a white clear space.
    image = _png(normalized.crop(box)) if min_alpha < VISIBLE_ALPHA else normalized_png
    if len(image) > MAX_BYTES:
        raise LogoRejected("too_large", MESSAGES["prepared_too_large"])
    width, height = source.size
    if orientation >= 5:
        width, height = height, width
    return (width, height, usable_width, usable_height), image


def _without_white_background(
    rgb: Image.Image, box: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
    """An opaque image on white, where the white fills the corners and 98% of the border, is
    measured without it."""
    background = rgb.getpixel((0, 0))
    if not isinstance(background, tuple) or not all(int(c) >= 250 for c in background):
        return box
    difference = ImageChops.difference(rgb, Image.new("RGB", rgb.size, background))
    bands = [band.point(lambda d: 255 if d > 2 else 0) for band in difference.split()]
    other = ImageChops.lighter(ImageChops.lighter(bands[0], bands[1]), bands[2])
    width, height = rgb.size
    corners = ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1))
    if any(other.getpixel(corner) for corner in corners):
        return box
    border = Image.new("L", rgb.size, 255)
    if width > 2 and height > 2:
        ImageDraw.Draw(border).rectangle((1, 1, width - 2, height - 2), fill=0)
    border_count = border.histogram()[255]
    differing = ImageChops.multiply(other, border).histogram()[255]
    if (border_count - differing) / border_count < 0.98:
        return box
    trimmed = other.getbbox()
    if trimmed is None:
        raise LogoRejected("blank", MESSAGES["blank"])
    return trimmed


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


# Where logos live. Today's keys start with the environment's name; each environment here has its
# own bucket, so new keys don't, and imported ones keep theirs (r2-storage.ts:235).
_ENVIRONMENTS: Final = ("local", "development", "staging", "production")
_UNSAFE_CODE: Final = re.compile(r"[^a-zA-Z0-9_-]")
_UNSAFE_NAME: Final = re.compile(r"[^a-zA-Z0-9._-]")


def _folder(org_code: str, kind: str) -> str:
    return f"organizations/{_UNSAFE_CODE.sub('_', org_code)}/{kind}/"


def _stamp() -> int:
    return time.time_ns() // 1_000_000


def image_key(org_code: str, name: str) -> str:
    """`organizations/<code>/images/<ms>_<uuid>_<name>` (insert/route.tsx:188-192)."""
    return f"{_folder(org_code, 'images')}{_stamp()}_{uuid.uuid4()}_{_UNSAFE_NAME.sub('_', name)}"


def pending_key(org_code: str, name: str) -> str:
    """A held logo, as uploaded, until the request is decided (ChangeRequests.ts:149-153)."""
    return f"{_folder(org_code, 'pending')}{_stamp()}_{_UNSAFE_NAME.sub('_', name)}"


def in_image_folder(key: str, org_code: str) -> bool:
    folder = _folder(org_code, "images")
    return key.startswith(folder) or any(key.startswith(f"{env}/{folder}") for env in _ENVIRONMENTS)


def foreign_key(key: str | None, org_code: str) -> bool:
    """A saved logo outside the org's own folder (and not a link) is never replaced or deleted
    here (organization/update/route.tsx:197-212)."""
    if not key or key.lower().startswith("https://"):
        return False
    return not in_image_folder(key, org_code)


LINK_SECONDS: Final = 3600


def saved_png(key: str | None, org_code: str) -> bytes | None:
    """The saved logo checked again and prepared as PNG, for a report; None when there is none,
    it sits outside the org's folder, or it no longer passes (ghgClientReadyCoverBrand.ts
    readDatabaseImage). Imported links (https) are not fetched."""
    if not key or not in_image_folder(key, org_code):
        return None
    try:
        info = store().head(key)
        if info is None or info.size > MAX_BYTES:
            return None
        data = store().get(key)
        if data is None:
            return None
        return _check_content(data, _no_svg)[0][1]
    except LogoRejected:
        log.warning("saved_logo_invalid", key=key)
    except Exception:
        log.exception("saved_logo_unreadable", key=key)
    return None


def _no_svg(svg: bytes, width: int, height: int) -> bytes:
    # Saved logos are PNG or JPEG; an SVG there was never stored by an upload.
    raise LogoRejected("unsupported_format", MESSAGES["format"])


def link(key: str, *, inline: bool = True) -> str | None:
    """A signed link to show the logo, valid an hour, or None when no object is there
    (organization/image/route.ts:40-56)."""
    if store().head(key) is None:
        return None
    return store().signed_get(key, key.rsplit("/", 1)[-1], LINK_SECONDS, inline=inline)


def version(key: str | None) -> str | None:
    """Changes with the key, so a browser shows a replaced logo at once."""
    return hashlib.sha256(key.encode()).hexdigest()[:12] if key else None


_on_put_failure: ContextVar[Callable[[], None] | None] = ContextVar(
    "logo_put_failure", default=None
)


@contextmanager
def put_failure_handler(handler: Callable[[], None]) -> Iterator[None]:
    """Runs `handler` after commit when a logo saved inside this block could not be stored (an
    approve puts its request back to pending)."""
    token = _on_put_failure.set(handler)
    try:
        yield
    finally:
        _on_put_failure.reset(token)


def save_after_commit(
    stored: StoredLogo | None,
    key: str | None,
    *,
    previous: str | None,
    org: Organization,
    robust: bool = False,
) -> None:
    """Puts the new logo once the save commits, then deletes the one it replaced if that sits in
    the org's folder. A failed put points the org back at `previous`, so it never names a missing
    file, runs the `put_failure_handler` around the save, and fails the request (only logged when
    `robust`: a create that answered 500 would be sent again); a failed delete is only logged."""
    org_id, org_code, name = org.pk, org.org_code, org.company_name
    scope = current().acting_in(org_id)
    on_failure = _on_put_failure.get()

    def revert() -> None:
        with transaction.atomic(), scoped(scope):
            reverted = Organization.objects.filter(pk=org_id, company_image=key).update(
                company_image=previous
            )
            if reverted:
                record(
                    action="update",
                    module="organization",
                    object_type="organizations",
                    object_id=org_id,
                    summary=f"Updated organization {name} · Company image",
                    before={"company_image": key},
                    after={"company_image": previous},
                )
        if on_failure is not None:
            on_failure()

    def write() -> None:
        if stored is not None and key is not None:
            try:
                store().put(key, stored.data, stored.content_type)
            except Exception:
                revert()
                raise
        if previous and previous != key and in_image_folder(previous, org_code):
            try:
                store().delete([previous])
            except Exception:
                log.exception("previous_logo_cleanup_failed")

    transaction.on_commit(write, robust=robust)


def delete_after_commit(key: str) -> None:
    def delete() -> None:
        store().delete([key])

    transaction.on_commit(delete, robust=True)

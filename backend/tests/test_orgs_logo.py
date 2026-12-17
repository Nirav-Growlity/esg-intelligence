"""The organization logo check (organizations.md, "Calculations: logo acceptance";
companyLogoPolicy.ts, companyLogoValidation.ts). Images are drawn here with Pillow; SVG drawing is
a fake that records the size it was asked for, plus one run against Gotenberg when it is up."""

import contextlib
import io
import os
import zlib

import httpx
import pytest
from django.test import override_settings
from PIL import Image, ImageDraw

from orgs import logo

PNG = "image/png"


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def _encoded(image: Image.Image, fmt: str, **options: object) -> bytes:
    out = io.BytesIO()
    image.save(out, fmt, **options)
    return out.getvalue()


def _mark(
    size: tuple[int, int],
    box: tuple[int, int, int, int],
    *,
    background: tuple[int, int, int, int] = (0, 0, 0, 0),
    ink: tuple[int, int, int, int] = (20, 60, 200, 255),
) -> Image.Image:
    image = Image.new("RGBA", size, background)
    ImageDraw.Draw(image).rectangle(box, fill=ink)
    return image


def _two_tone(size: tuple[int, int]) -> Image.Image:
    """An opaque logo filling its canvas: blue with a red band."""
    image = _mark(size, (0, 0, size[0] - 1, size[1] - 1))
    ImageDraw.Draw(image).rectangle((0, 0, size[0] // 3, size[1] - 1), fill=(220, 30, 30, 255))
    return image


def _no_svg(svg: bytes, width: int, height: int) -> bytes:
    raise AssertionError("no SVG expected")


def _rejected(data: bytes, name: str = "logo.png", content_type: str = PNG) -> logo.LogoRejected:
    with pytest.raises(logo.LogoRejected) as caught:
        logo.check(name, content_type, data, render_svg=_no_svg)
    return caught.value


def test_transparent_png_with_a_large_mark_passes_and_is_kept_as_uploaded() -> None:
    # Worked example: 1000x300 transparent PNG with a 900x280 mark.
    data = _png(_mark((1000, 300), (50, 10, 949, 289)))

    checked = logo.check("Acme Logo.png", PNG, data, render_svg=_no_svg)

    assert (checked.width, checked.height) == (1000, 300)
    assert (checked.usable_width, checked.usable_height) == (900, 280)
    assert checked.stored.data == data
    assert checked.stored.content_type == PNG
    assert checked.stored.name == "Acme Logo.png"


def test_a_200_by_100_logo_is_too_small() -> None:
    issue = _rejected(_png(_two_tone((200, 100))))

    assert issue.code == "too_small"
    assert issue.message == (
        "The visible logo is 200 x 100 px. Upload a logo with a longest side of at least 220 px "
        "and a shortest side of at least 48 px."
    )


def test_a_thin_mark_is_too_small_on_its_short_side() -> None:
    issue = _rejected(_png(_mark((600, 200), (0, 0, 599, 46))))

    assert issue.code == "too_small"
    assert issue.message.startswith("The visible logo is 600 x 47 px.")


def test_pure_white_opaque_image_is_blank() -> None:
    issue = _rejected(_png(Image.new("RGBA", (800, 800), (255, 255, 255, 255))))

    assert issue.code == "blank"
    assert issue.message == (
        "This image appears blank or contains only a background. Upload a company logo with a "
        "visible mark."
    )


def test_one_colour_image_of_any_colour_is_blank() -> None:
    assert _rejected(_png(Image.new("RGB", (800, 400), (10, 120, 30)))).code == "blank"


def test_fully_transparent_image_is_invisible() -> None:
    issue = _rejected(_png(Image.new("RGBA", (800, 400), (255, 0, 0, 10))))

    assert issue.code == "invisible"
    assert issue.message == (
        "This image is fully transparent or has no visible logo. Upload a PNG with a visible "
        "company mark."
    )


def test_white_background_is_left_out_of_the_measurement_but_kept_in_the_file() -> None:
    image = _mark((1000, 1000), (400, 450, 599, 549), background=(255, 255, 255, 255))
    data = _png(image)

    issue = _rejected(data)
    assert issue.code == "too_small"
    assert issue.message.startswith("The visible logo is 200 x 100 px.")

    big = _png(_mark((1000, 1000), (100, 450, 899, 549), background=(255, 255, 255, 255)))
    checked = logo.check("logo.png", PNG, big, render_svg=_no_svg)
    assert (checked.usable_width, checked.usable_height) == (800, 100)
    assert checked.stored.data == big


def test_a_coloured_background_counts_as_part_of_the_logo() -> None:
    image = _mark((1000, 1000), (400, 450, 599, 549), background=(240, 200, 10, 255))

    checked = logo.check("logo.png", PNG, _png(image), render_svg=_no_svg)

    assert (checked.usable_width, checked.usable_height) == (1000, 1000)


def test_white_background_broken_at_the_border_is_measured_whole() -> None:
    image = _mark((1000, 1000), (400, 450, 599, 549), background=(255, 255, 255, 255))
    ImageDraw.Draw(image).rectangle((0, 0, 999, 30), fill=(0, 0, 0, 255))
    ImageDraw.Draw(image).rectangle((0, 990, 999, 999), fill=(255, 255, 255, 255))
    # A dark band along the top edge: the corners no longer match the background.

    checked = logo.check("logo.png", PNG, _png(image), render_svg=_no_svg)

    assert (checked.usable_width, checked.usable_height) == (1000, 1000)


def test_white_background_with_nothing_else_after_trimming_is_blank() -> None:
    # Spread over the channels is 4, so not blank at first sight; every pixel is within 2 of the
    # corner's white, so nothing remains once the background is left out.
    image = Image.new("RGBA", (800, 800), (253, 253, 253, 255))
    ImageDraw.Draw(image).rectangle((100, 100, 120, 120), fill=(255, 255, 255, 255))
    image.putpixel((400, 400), (251, 251, 251, 255))

    assert _rejected(_png(image)).code == "blank"


def test_webp_is_stored_as_png_cropped_to_its_visible_area() -> None:
    image = _mark((1000, 400), (100, 50, 799, 349))
    data = _encoded(image, "WEBP", lossless=True)

    checked = logo.check("brand.WEBP", "image/webp", data, render_svg=_no_svg)

    assert (checked.usable_width, checked.usable_height) == (700, 300)
    assert checked.stored.content_type == PNG
    assert checked.stored.name == "brand.png"
    with Image.open(io.BytesIO(checked.stored.data)) as stored:
        assert stored.format == "PNG"
        assert stored.size == (700, 300)


def test_semi_transparent_padding_is_not_cropped() -> None:
    image = _mark((1000, 400), (100, 50, 799, 349), background=(255, 255, 255, 40))
    # Lowest alpha is 40: no pixel below 16, so the WebP keeps its whole canvas.

    checked = logo.check(
        "brand.webp", "image/webp", _encoded(image, "WEBP", lossless=True), render_svg=_no_svg
    )

    with Image.open(io.BytesIO(checked.stored.data)) as stored:
        assert stored.size == (1000, 400)


def test_large_images_are_measured_after_fitting_inside_1600() -> None:
    image = _two_tone((3200, 1000))

    checked = logo.check("big.png", PNG, _png(image), render_svg=_no_svg)

    assert (checked.width, checked.height) == (3200, 1000)
    assert (checked.usable_width, checked.usable_height) == (1600, 500)


def test_jpeg_keeps_its_bytes_and_swaps_its_size_when_exif_rotates_it() -> None:
    image = Image.new("RGB", (1000, 300), (255, 255, 255))
    ImageDraw.Draw(image).rectangle((100, 50, 899, 249), fill=(200, 10, 10))
    exif = Image.Exif()
    exif[0x0112] = 6
    data = _encoded(image, "JPEG", quality=95, exif=exif)

    checked = logo.check("photo.jpg", "image/jpeg", data, render_svg=_no_svg)

    assert (checked.width, checked.height) == (300, 1000)
    assert checked.stored.data == data
    assert checked.stored.content_type == "image/jpeg"


def test_animated_webp_is_refused() -> None:
    frames = [_mark((600, 300), (0, 0, 599, 299), ink=(i * 100, 0, 0, 255)) for i in range(2)]
    data = _encoded(frames[0], "WEBP", save_all=True, append_images=frames[1:], lossless=True)

    issue = _rejected(data, "anim.webp", "image/webp")

    assert issue.code == "animated"
    assert issue.message == (
        "Upload a static PNG, JPG/JPEG, WebP or SVG logo. Animated images are not supported."
    )


def test_an_animated_png_counts_as_its_first_frame() -> None:
    # Today's decoder reads one page of an APNG, so it passes as a still image.
    frames = [_two_tone((600, 300)), _mark((600, 300), (0, 0, 599, 299))]
    data = _encoded(frames[0], "PNG", save_all=True, append_images=frames[1:])

    checked = logo.check("anim.png", PNG, data, render_svg=_no_svg)

    assert (checked.usable_width, checked.usable_height) == (600, 300)


def _png_header_only(width: int, height: int) -> bytes:
    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body).to_bytes(4, "big")
        return len(body).to_bytes(4, "big") + kind + body + crc

    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([8, 6, 0, 0, 0])
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IEND", b"")


def test_more_than_25_million_pixels_is_refused_before_decoding() -> None:
    issue = _rejected(_png_header_only(5001, 5000))

    assert issue.code == "too_many_pixels"
    assert issue.message == (
        "This image is too large to process safely. Export a smaller logo, preferably 800-1600 px "
        "on its longest side."
    )


def test_unreadable_bytes_are_corrupt() -> None:
    issue = _rejected(b"\x89PNG\r\n\x1a\nnot really")

    assert issue.code == "corrupt"
    assert issue.message == (
        "We could not read this image. Export the logo again as PNG, JPG/JPEG, WebP or SVG and "
        "retry."
    )


def test_a_truncated_png_is_corrupt() -> None:
    data = _png(_mark((1000, 300), (50, 10, 949, 289)))

    assert _rejected(data[: len(data) // 2]).code == "corrupt"


def test_another_decodable_format_is_unsupported() -> None:
    gif = _encoded(_mark((600, 300), (0, 0, 599, 299)), "GIF")

    issue = _rejected(gif, "logo.png")

    assert issue.code == "unsupported_format"
    assert issue.message == (
        "Upload a static PNG, JPG/JPEG, WebP or SVG logo. Other file formats are not supported."
    )


def test_empty_file() -> None:
    issue = _rejected(b"")

    assert issue.code == "empty"
    assert issue.message == (
        "This image is empty. Export the logo again as PNG, JPG/JPEG, WebP or SVG and retry."
    )


def test_file_over_10_mb() -> None:
    issue = _rejected(b"\0" * (10 * 1024 * 1024 + 1))

    assert issue.code == "too_large"
    assert issue.message == "This file exceeds 10 MB. Upload a smaller logo file."


@pytest.mark.parametrize(
    ("name", "content_type"),
    [
        ("logo.gif", "image/gif"),
        ("logo", PNG),
        ("logo.png", "image/jpeg"),
        ("logo.svg", PNG),
    ],
)
def test_extension_and_declared_type_must_agree(name: str, content_type: str) -> None:
    issue = _rejected(_png(_mark((1000, 300), (50, 10, 949, 289))), name, content_type)

    assert issue.code == "unsupported_format"
    assert issue.message == (
        "Upload a static PNG, JPG/JPEG, WebP or SVG logo with a matching file extension and "
        "format. Export the image again rather than renaming it."
    )


@pytest.mark.parametrize("content_type", ["", "application/octet-stream", "IMAGE/PNG"])
def test_a_generic_declared_type_passes(content_type: str) -> None:
    data = _png(_mark((1000, 300), (50, 10, 949, 289)))

    assert logo.check("logo.png", content_type, data, render_svg=_no_svg).usable_width == 900


def test_jpg_extension_accepts_the_image_jpg_type() -> None:
    data = _encoded(_mark((1000, 300), (50, 10, 949, 289)).convert("RGB"), "JPEG")

    assert logo.check("logo.JPG", "image/jpg", data, render_svg=_no_svg).width == 1000


def test_a_renamed_file_is_caught_after_decoding() -> None:
    data = _encoded(_mark((1000, 300), (50, 10, 949, 289)).convert("RGB"), "JPEG")

    issue = _rejected(data, "logo.png", "")

    assert issue.code == "unsupported_format"
    assert issue.message == (
        "The image format does not match its filename. Export the logo again as PNG, JPG/JPEG, "
        "WebP or SVG."
    )


class FakeDrawing:
    def __init__(self, box: tuple[float, float, float, float] = (0.1, 0.1, 0.9, 0.9)) -> None:
        self.box = box
        self.calls: list[tuple[bytes, int, int]] = []

    def __call__(self, svg: bytes, width: int, height: int) -> bytes:
        self.calls.append((svg, width, height))
        left, top, right, bottom = self.box
        return _png(
            _mark(
                (width, height),
                (
                    round(left * width),
                    round(top * height),
                    round(right * width) - 1,
                    round(bottom * height) - 1,
                ),
            )
        )


SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 50">'
    b'<rect x="10" y="5" width="180" height="40" fill="#123"/></svg>'
)


def test_svg_is_drawn_with_its_longest_side_at_1600_and_stored_as_png() -> None:
    drawing = FakeDrawing()

    checked = logo.check("mark.svg", "image/svg+xml", SVG, render_svg=drawing)

    assert [(w, h) for _, w, h in drawing.calls] == [(1600, 400)]
    assert drawing.calls[0][0] == SVG
    assert (checked.width, checked.height) == (1600, 400)
    assert (checked.usable_width, checked.usable_height) == (1280, 320)
    assert checked.stored.name == "mark.png"
    assert checked.stored.content_type == PNG
    with Image.open(io.BytesIO(checked.stored.data)) as stored:
        assert stored.size == (1280, 320)


@pytest.mark.parametrize(
    ("root", "size"),
    [
        ('width="300" height="100"', (1600, 533)),
        ('width="300px" height="100px" viewBox="0 0 30 10"', (1600, 533)),
        ('width="2in" height="1in"', (1600, 800)),
        ('width="400" viewBox="0 0 200 50"', (1600, 400)),
        ('width="0.5" height="0.25"', (17, 8)),
    ],
)
def test_svg_drawing_size_follows_its_declared_size(root: str, size: tuple[int, int]) -> None:
    drawing = FakeDrawing()
    svg = f'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" {root}></svg>'.encode()

    with contextlib.suppress(logo.LogoRejected):
        logo.check("mark.svg", "", svg, render_svg=drawing)

    assert [(w, h) for _, w, h in drawing.calls] == [size]


@pytest.mark.parametrize(
    "inner",
    [
        "<script>alert(1)</script>",
        "<foreignObject><div/></foreignObject>",
        '<rect onclick="x()"/>',
        '<image href="https://example.com/a.png"/>',
        '<image xlink:href="file:///etc/passwd"/>',
        "<style>@import 'x.css';</style>",
        '<rect style="fill:url(https://example.com/p)"/>',
    ],
)
def test_svg_with_active_or_linked_content_is_refused(inner: str) -> None:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 200 50">{inner}</svg>'
    ).encode()

    with pytest.raises(logo.LogoRejected) as caught:
        logo.check("mark.svg", "image/svg+xml", svg, render_svg=_no_svg)

    assert caught.value.code == "unsupported_format"
    assert caught.value.message == (
        "Upload a plain SVG logo without scripts, embedded web content or links to other files."
    )


def test_svg_entities_are_refused_before_parsing() -> None:
    svg = (
        b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa">]>'
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 50">&a;</svg>'
    )

    with pytest.raises(logo.LogoRejected) as caught:
        logo.check("mark.svg", "image/svg+xml", svg, render_svg=_no_svg)

    assert caught.value.code == "unsupported_format"


def test_svg_fragment_and_embedded_image_links_are_allowed() -> None:
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 50">'
        b'<defs><linearGradient id="g"/></defs><rect fill="url(#g)" width="10" height="10"/>'
        b'<use href="#g"/><image href="data:image/png;base64,AAAA"/></svg>'
    )

    checked = logo.check("mark.svg", "image/svg+xml", svg, render_svg=FakeDrawing())

    assert checked.usable_width == 1280


@pytest.mark.parametrize(
    "svg",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 50"><rect></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"></svg>',
        b"<svg",
    ],
)
def test_svg_that_does_not_parse_or_has_no_size_is_corrupt(svg: bytes) -> None:
    with pytest.raises(logo.LogoRejected) as caught:
        logo.check("mark.svg", "image/svg+xml", svg, render_svg=_no_svg)

    assert caught.value.code == "corrupt"


def test_svg_bytes_named_png_fail_the_extension_check() -> None:
    with pytest.raises(logo.LogoRejected) as caught:
        logo.check("mark.png", "", SVG, render_svg=FakeDrawing())

    assert caught.value.message.startswith("The image format does not match its filename.")


def _gotenberg_url() -> str | None:
    url = os.environ.get("GOTENBERG_URL", "http://localhost:3000")
    try:
        httpx.get(f"{url}/health", timeout=2)
    except httpx.HTTPError:
        return None
    return url


@pytest.mark.skipif(_gotenberg_url() is None, reason="Gotenberg is not reachable")
def test_gotenberg_draws_an_svg_with_a_transparent_background() -> None:
    with override_settings(GOTENBERG_URL=_gotenberg_url()):
        checked = logo.check("mark.svg", "image/svg+xml", SVG)

    assert (checked.width, checked.height) == (1600, 400)
    # The rect spans x 10..190 and y 5..45 of a 200x50 view box, drawn at 8x.
    assert abs(checked.usable_width - 1440) <= 2
    assert abs(checked.usable_height - 320) <= 2
    with Image.open(io.BytesIO(checked.stored.data)) as stored:
        assert stored.mode == "RGBA"


def test_an_svg_with_a_byte_order_mark_is_read() -> None:
    drawing = FakeDrawing()

    checked = logo.check("mark.svg", "image/svg+xml", b"\xef\xbb\xbf" + SVG, render_svg=drawing)

    assert checked.stored.name == "mark.png"


def test_a_name_without_a_dot_is_its_own_extension() -> None:
    data = _png(_two_tone((600, 200)))

    assert logo.check("png", "", data, render_svg=_no_svg).stored.name == "png"


def test_a_16_bit_greyscale_png_is_not_blank() -> None:
    image = Image.new("I;16", (1000, 300), 65535)
    ImageDraw.Draw(image).rectangle((100, 50, 900, 250), fill=0)
    out = io.BytesIO()
    image.save(out, "PNG")

    checked = logo.check("grey.png", PNG, out.getvalue(), render_svg=_no_svg)

    assert (checked.usable_width, checked.usable_height) == (801, 201)

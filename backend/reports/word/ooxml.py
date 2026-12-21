"""WordprocessingML pieces the Word report needs and python-docx has no API for: runs with four
fonts, fixed tables with per-cell borders and merges, bookmarks, internal links, page fields and
page borders. Child order follows the schema, which Word enforces."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final, cast

from docx.oxml.ns import qn
from docx.oxml.parser import OxmlElement
from docx.oxml.xmlchemy import BaseOxmlElement

# lxml ships no type information; python-docx's element class is typed and is an lxml element.
type Element = BaseOxmlElement


@dataclass(frozen=True)
class Font:
    ascii: str
    east_asia: str
    cs: str


@dataclass(frozen=True)
class Spacing:
    before: int | None = None
    after: int | None = None
    line: int | None = None
    # "auto" or "exact"
    rule: str = "auto"


@dataclass(frozen=True)
class Edge:
    """One border line; `val` "none" draws nothing."""

    val: str = "none"
    size: int = 0
    color: str = "auto"
    space: int = 0


NONE: Final = Edge()


def el(tag: str, **attrs: str | int) -> Element:
    element = OxmlElement(tag)
    for name, value in attrs.items():
        element.set(qn(f"w:{name}"), str(value))
    return element


def sub(parent: Element, tag: str, **attrs: str | int) -> Element:
    child = el(tag, **attrs)
    parent.append(child)
    return child


def find(parent: Element, path: str) -> Element:
    """The element at `path`, which the package built here always has."""
    found = parent.find(path)
    if found is None:
        raise ValueError(f"Missing {path} in {parent.tag}")
    return cast(Element, found)


def run_properties(
    font: Font,
    size: int,
    color: str,
    *,
    bold: bool = False,
    vertical: str | None = None,
) -> Element:
    rpr = el("w:rPr")
    sub(rpr, "w:rFonts", ascii=font.ascii, hAnsi=font.ascii, eastAsia=font.east_asia, cs=font.cs)
    if bold:
        sub(rpr, "w:b")
        sub(rpr, "w:bCs")
    sub(rpr, "w:color", val=color)
    sub(rpr, "w:sz", val=size)
    sub(rpr, "w:szCs", val=size)
    if vertical:
        sub(rpr, "w:vertAlign", val=vertical)
    return rpr


def run(
    text: str,
    font: Font,
    size: int,
    color: str,
    *,
    bold: bool = False,
    vertical: str | None = None,
) -> Element:
    r = el("w:r")
    r.append(run_properties(font, size, color, bold=bold, vertical=vertical))
    for index, part in enumerate(text.split("\t")):
        if index:
            sub(r, "w:tab")
        if part:
            t = sub(r, "w:t")
            t.text = part
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return r


def text_runs(text: str, font: Font, size: int, color: str, *, bold: bool = False) -> list[Element]:
    """Poppins has no "₂" glyph, so Word would switch font for the rest of the run; a subscript
    "2" keeps every unit in Poppins."""
    runs: list[Element] = []
    for index, part in enumerate(text.split("₂")):
        if index:
            runs.append(run("2", font, size, color, bold=bold, vertical="subscript"))
        if part:
            runs.append(run(part, font, size, color, bold=bold))
    return runs


def paragraph(
    children: Iterable[Element] = (),
    *,
    style: str | None = None,
    keep_next: bool = False,
    page_break_before: bool = False,
    widow_control: bool = False,
    tabs: Sequence[tuple[str, int, str | None]] = (),
    spacing: Spacing | None = None,
    indent: tuple[int, int] | None = None,
    align: str | None = None,
) -> Element:
    """`tabs` are (alignment, position, leader); `indent` is (left, hanging)."""
    p = el("w:p")
    ppr = sub(p, "w:pPr")
    if style:
        sub(ppr, "w:pStyle", val=style)
    if keep_next:
        sub(ppr, "w:keepNext")
    if page_break_before:
        sub(ppr, "w:pageBreakBefore")
    if widow_control:
        sub(ppr, "w:widowControl")
    if tabs:
        tab_list = sub(ppr, "w:tabs")
        for kind, position, leader in tabs:
            tab = sub(tab_list, "w:tab", val=kind, pos=position)
            if leader:
                tab.set(qn("w:leader"), leader)
    if spacing:
        sp = sub(ppr, "w:spacing")
        if spacing.before is not None:
            sp.set(qn("w:before"), str(spacing.before))
        if spacing.after is not None:
            sp.set(qn("w:after"), str(spacing.after))
        if spacing.line is not None:
            sp.set(qn("w:line"), str(spacing.line))
            sp.set(qn("w:lineRule"), spacing.rule)
    if indent:
        ind = sub(ppr, "w:ind", left=indent[0])
        if indent[1]:
            ind.set(qn("w:hanging"), str(indent[1]))
    if align:
        sub(ppr, "w:jc", val=align)
    for child in children:
        p.append(child)
    return p


def bookmark(identifier: int, name: str, children: Iterable[Element]) -> list[Element]:
    return [
        el("w:bookmarkStart", id=identifier, name=name),
        *children,
        el("w:bookmarkEnd", id=identifier),
    ]


def internal_link(anchor: str, children: Iterable[Element]) -> Element:
    link = el("w:hyperlink", anchor=anchor, history=1)
    for child in children:
        link.append(child)
    return link


def page_field(font: Font, size: int, color: str) -> list[Element]:
    """The current page number, as a field Word updates on its own."""

    def piece(kind: str) -> Element:
        r = el("w:r")
        r.append(run_properties(font, size, color))
        sub(r, "w:fldChar", fldCharType=kind)
        return r

    instruction = el("w:r")
    instruction.append(run_properties(font, size, color))
    code = sub(instruction, "w:instrText")
    code.text = " PAGE "
    code.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return [
        piece("begin"),
        instruction,
        piece("separate"),
        run("1", font, size, color),
        piece("end"),
    ]


def _edges(parent: Element, edges: Sequence[tuple[str, Edge]]) -> None:
    for name, edge in edges:
        sub(parent, f"w:{name}", val=edge.val, sz=edge.size, space=edge.space, color=edge.color)


def cell(
    children: Iterable[Element],
    width: int,
    *,
    top: Edge = NONE,
    left: Edge = NONE,
    bottom: Edge = NONE,
    right: Edge = NONE,
    margins: tuple[int, int, int, int] = (0, 0, 0, 0),
    valign: str | None = None,
    span: int | None = None,
    vmerge: str | None = None,
) -> Element:
    """`margins` are (top, left, bottom, right) in twips."""
    tc = el("w:tc")
    tcpr = sub(tc, "w:tcPr")
    sub(tcpr, "w:tcW", w=width, type="dxa")
    if span and span > 1:
        sub(tcpr, "w:gridSpan", val=span)
    if vmerge:
        sub(tcpr, "w:vMerge", val=vmerge)
    _edges(
        sub(tcpr, "w:tcBorders"),
        (("top", top), ("left", left), ("bottom", bottom), ("right", right)),
    )
    mar = sub(tcpr, "w:tcMar")
    for name, value in zip(("top", "left", "bottom", "right"), margins, strict=True):
        sub(mar, f"w:{name}", w=value, type="dxa")
    if valign:
        sub(tcpr, "w:vAlign", val=valign)
    content = list(children)
    for child in content or [paragraph()]:
        tc.append(child)
    return tc


def row(cells: Iterable[Element], *, header: bool = False, cant_split: bool = False) -> Element:
    tr = el("w:tr")
    if header or cant_split:
        trpr = sub(tr, "w:trPr")
        if cant_split:
            sub(trpr, "w:cantSplit")
        if header:
            sub(trpr, "w:tblHeader")
    for c in cells:
        tr.append(c)
    return tr


def table(widths: Sequence[int], rows: Iterable[Element], total: int) -> Element:
    """A fixed-layout table; cells draw every visible line, so the table itself carries none."""
    tbl = el("w:tbl")
    tblpr = sub(tbl, "w:tblPr")
    sub(tblpr, "w:tblW", w=total, type="dxa")
    _edges(
        sub(tblpr, "w:tblBorders"),
        [(name, NONE) for name in ("top", "left", "bottom", "right", "insideH", "insideV")],
    )
    sub(tblpr, "w:tblLayout", type="fixed")
    grid = sub(tbl, "w:tblGrid")
    for width in widths:
        sub(grid, "w:gridCol", w=width)
    for r in rows:
        tbl.append(r)
    return tbl


def page_borders(color: str) -> Element:
    borders = el("w:pgBorders", offsetFrom="page", display="allPages", zOrder="front")
    edge = Edge("single", 14, color, 24)
    _edges(borders, [(name, edge) for name in ("top", "left", "bottom", "right")])
    return borders

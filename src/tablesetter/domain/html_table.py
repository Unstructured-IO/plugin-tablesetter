from __future__ import annotations

from copy import deepcopy

from lxml import etree, html

from tablesetter.domain.heuristics import infer_header, normalize_cell_text
from tablesetter.domain.models import HeaderCandidate, ParsedTable, TableRow


def parse_table_html(raw_html: str) -> ParsedTable | None:
    if not raw_html or "<table" not in raw_html.lower():
        return None

    tree = _parse_fragment(raw_html)
    if tree is None:
        return None

    table = tree if getattr(tree, "tag", None) == "table" else tree.find(".//table")
    if table is None:
        return None

    row_elements = tuple(table.xpath(".//tr"))
    rows = tuple(_extract_row(row_element) for row_element in row_elements)
    header = _extract_explicit_header(table, rows) or infer_header(rows)

    return ParsedTable(
        original_html=raw_html,
        tree=tree,
        table=table,
        row_elements=row_elements,
        rows=rows,
        header=header,
    )


def prepend_header_rows(raw_html: str, header: HeaderCandidate) -> str:
    parsed = parse_table_html(raw_html)
    if parsed is None or not parsed.row_elements:
        return raw_html

    first_row = parsed.row_elements[0]
    parent = first_row.getparent()
    if parent is None:
        return raw_html

    insertion_index = parent.index(first_row)
    for offset, row in enumerate(header.rows):
        try:
            cloned_row = html.fromstring(row.html)
        except (etree.ParserError, ValueError):
            return raw_html
        if cloned_row is None or getattr(cloned_row, "tag", None) != "tr":
            return raw_html

        parent.insert(insertion_index + offset, deepcopy(cloned_row))

    return html.tostring(parsed.table, encoding="unicode")


def table_text_from_html(raw_html: str) -> str | None:
    parsed = parse_table_html(raw_html)
    if parsed is None:
        return None

    parts = [" ".join(filter(None, row.cells)).strip() for row in parsed.rows]
    return " ".join(part for part in parts if part)


def _parse_fragment(raw_html: str):
    try:
        return html.fragment_fromstring(raw_html, create_parent="div")
    except (etree.ParserError, ValueError):
        try:
            return html.fromstring(raw_html)
        except (etree.ParserError, ValueError):
            return None


def _extract_row(row_element) -> TableRow:
    cell_elements = tuple(row_element.xpath("./th|./td"))
    cells = tuple(normalize_cell_text(" ".join(cell.itertext())) for cell in cell_elements)
    cell_tags = tuple(cell.tag.lower() for cell in cell_elements)
    return TableRow(
        cells=cells,
        cell_tags=cell_tags,
        html=html.tostring(row_element, encoding="unicode"),
        is_explicit_header=any(tag == "th" for tag in cell_tags),
    )


def _extract_explicit_header(table, rows: tuple[TableRow, ...]) -> HeaderCandidate | None:
    if not rows:
        return None

    thead_rows = tuple(table.xpath("./thead//tr"))
    if thead_rows:
        row_lookup = {
            html.tostring(row_element, encoding="unicode"): row
            for row_element, row in zip(table.xpath(".//tr"), rows, strict=True)
        }
        header_rows = []
        for row_element in thead_rows:
            key = html.tostring(row_element, encoding="unicode")
            row = row_lookup.get(key)
            if row is not None:
                header_rows.append(row)
        if header_rows:
            return HeaderCandidate(rows=tuple(header_rows), inferred=False)

    header_rows = []
    for row in rows:
        if row.is_explicit_header:
            header_rows.append(row)
            continue
        break

    if header_rows:
        return HeaderCandidate(rows=tuple(header_rows), inferred=False)

    return None

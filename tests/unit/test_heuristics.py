from __future__ import annotations

from tablesetter.domain.heuristics import classify_value, infer_header
from tablesetter.domain.models import TableRow


def build_row(*cells: str) -> TableRow:
    cell_tags = tuple("td" for _ in cells)
    html = "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
    return TableRow(cells=cells, cell_tags=cell_tags, html=html)


def test_classify_value_handles_numbers_and_text() -> None:
    assert classify_value("44.5") == "float"
    assert classify_value("7,009") == "integer"
    assert classify_value("Language") == "text"


def test_infer_header_when_first_row_differs_from_numeric_columns() -> None:
    rows = (
        build_row("Month", "Widgets"),
        build_row("Jan", "44.5"),
        build_row("Feb", "45.1"),
    )

    header = infer_header(rows)

    assert header is not None
    assert header.inferred is True
    assert header.rows[0].cells == ("Month", "Widgets")


def test_does_not_infer_header_for_all_text_columns() -> None:
    rows = (
        build_row("name", "color", "status"),
        build_row("Alice", "blue", "complete"),
        build_row("Bob", "green", "in progress"),
    )

    assert infer_header(rows) is None

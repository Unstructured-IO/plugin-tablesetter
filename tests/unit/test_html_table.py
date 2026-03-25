from __future__ import annotations

from tablesetter.domain.html_table import (
    parse_table_html,
    prepend_header_rows,
    table_text_from_html,
)


def test_parse_table_detects_explicit_header() -> None:
    parsed = parse_table_html(
        "<table><thead><tr><th>Name</th><th>Age</th></tr></thead><tbody><tr><td>Alice</td><td>30</td></tr></tbody></table>"
    )

    assert parsed is not None
    assert parsed.header is not None
    assert parsed.header.inferred is False
    assert parsed.column_count == 2


def test_prepend_header_rows_preserves_table_shape() -> None:
    source = parse_table_html(
        "<table><tr><td>Month</td><td>Widgets</td></tr>"
        "<tr><td>Jan</td><td>44.5</td></tr></table>"
    )
    assert source is not None
    assert source.header is not None

    repaired = prepend_header_rows(
        "<table><tbody><tr><td>Feb</td><td>41.2</td></tr></tbody></table>",
        source.header,
    )

    assert repaired.startswith("<table>")
    assert "Month" in repaired
    assert repaired.count("<tr>") == 2


def test_table_text_from_html_flattens_rows() -> None:
    text = table_text_from_html(
        "<table><tr><td>Month</td><td>Widgets</td></tr><tr><td>Jan</td><td>44.5</td></tr></table>"
    )

    assert text == "Month Widgets Jan 44.5"

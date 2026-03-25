from __future__ import annotations

import re
from collections.abc import Sequence

from tablesetter.domain.models import HeaderCandidate, TableRow

BOOLEAN_VALUES = {"false", "no", "true", "yes"}
DATE_PATTERNS = (
    re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}$"),
)
INTEGER_PATTERN = re.compile(r"^[+-]?\d+$")
FLOAT_PATTERN = re.compile(r"^[+-]?(?:\d+\.\d+|\d+\.\d+%|\d+%|\d{1,3}(?:,\d{3})+(?:\.\d+)?%?)$")
WHITESPACE_PATTERN = re.compile(r"\s+")


def normalize_cell_text(value: str) -> str:
    return WHITESPACE_PATTERN.sub(" ", value).strip()


def classify_value(value: str) -> str:
    normalized = normalize_cell_text(value)
    if not normalized:
        return "empty"

    lowercase = normalized.lower()
    if lowercase in BOOLEAN_VALUES:
        return "boolean"

    if any(pattern.match(normalized) for pattern in DATE_PATTERNS):
        return "date"

    numeric = normalized.replace(",", "")
    if numeric.endswith("%"):
        numeric = numeric[:-1]

    if INTEGER_PATTERN.match(numeric):
        return "integer"

    if FLOAT_PATTERN.match(normalized) or FLOAT_PATTERN.match(numeric):
        return "float"

    return "text"


def infer_header(rows: Sequence[TableRow]) -> HeaderCandidate | None:
    if len(rows) < 2:
        return None

    if any(not row.cells for row in rows):
        return None

    shared_columns = min(len(row.cells) for row in rows)
    if shared_columns == 0:
        return None

    header_row = rows[0]
    data_rows = rows[1:]
    distinct_columns = 0
    data_like_columns = 0

    for index in range(shared_columns):
        header_type = classify_value(header_row.cells[index])
        data_types = {
            classify_value(row.cells[index])
            for row in data_rows
            if normalize_cell_text(row.cells[index])
        }
        if len(data_types) != 1:
            continue

        only_type = next(iter(data_types))
        if only_type != "text":
            data_like_columns += 1

        if header_type != only_type:
            distinct_columns += 1

    if distinct_columns >= 1 and data_like_columns >= 1:
        return HeaderCandidate(rows=(header_row,), inferred=True)

    return None


def rows_are_mergeable(left_column_count: int, right_column_count: int) -> bool:
    return left_column_count > 0 and left_column_count == right_column_count

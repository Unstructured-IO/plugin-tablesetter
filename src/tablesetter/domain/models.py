from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TableRow:
    cells: tuple[str, ...]
    cell_tags: tuple[str, ...]
    html: str
    is_explicit_header: bool = False


@dataclass(frozen=True)
class HeaderCandidate:
    rows: tuple[TableRow, ...]
    inferred: bool = False


@dataclass
class ParsedTable:
    original_html: str
    tree: Any
    table: Any
    row_elements: tuple[Any, ...]
    rows: tuple[TableRow, ...]
    header: HeaderCandidate | None = None

    @property
    def column_count(self) -> int:
        return max((len(row.cells) for row in self.rows), default=0)


@dataclass
class TableChunkState:
    parsed: ParsedTable | None
    header: HeaderCandidate | None
    column_count: int
    page_number: int | None
    is_continuation: bool
    source_id: str | None

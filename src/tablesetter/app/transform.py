from __future__ import annotations

from copy import deepcopy
from typing import Any

import orjson

from tablesetter.app.settings import TransformSettings
from tablesetter.domain.heuristics import rows_are_mergeable
from tablesetter.domain.html_table import (
    parse_table_html,
    prepend_header_rows,
    table_text_from_html,
)
from tablesetter.domain.models import HeaderCandidate, TableChunkState

JsonValue = list[Any] | dict[str, Any]


def transform_elements(
    elements: list[dict[str, Any]],
    settings: TransformSettings | None = None,
) -> list[dict[str, Any]]:
    options = settings or TransformSettings()
    output = deepcopy(elements)
    states = [_build_state(element) for element in output]

    for index, element in enumerate(output):
        state = states[index]
        if state.parsed is None or state.header is not None:
            continue

        header = _find_prior_header(states, index, state)
        if header is None:
            continue

        metadata = element.setdefault("metadata", {})
        original_html = metadata.get("text_as_html")
        if not isinstance(original_html, str):
            continue

        new_html = prepend_header_rows(original_html, header)
        if new_html == original_html:
            continue

        metadata["text_as_html"] = new_html
        if options.modify_text:
            rebuilt_text = table_text_from_html(new_html)
            if rebuilt_text is not None:
                element["text"] = rebuilt_text

        states[index] = _build_state(element)

    return output


def transform_json_value(
    value: JsonValue,
    settings: TransformSettings | None = None,
) -> JsonValue:
    if isinstance(value, list):
        return transform_elements(value, settings=settings)

    if isinstance(value, dict):
        elements = value.get("elements")
        if isinstance(elements, list):
            output = deepcopy(value)
            output["elements"] = transform_elements(elements, settings=settings)
            return output

    raise ValueError("Expected a JSON array or an object with an 'elements' array.")


def transform_json_bytes(
    payload: bytes,
    settings: TransformSettings | None = None,
    *,
    pretty: bool = False,
) -> bytes:
    parsed = orjson.loads(payload)
    transformed = transform_json_value(parsed, settings=settings)
    option = orjson.OPT_INDENT_2 if pretty else 0
    return orjson.dumps(transformed, option=option)


def _build_state(element: dict[str, Any]) -> TableChunkState:
    if element.get("type") != "TableChunk":
        return TableChunkState(
            parsed=None,
            header=None,
            column_count=0,
            page_number=None,
            is_continuation=False,
            source_id=None,
        )

    metadata = element.get("metadata")
    if not isinstance(metadata, dict):
        return TableChunkState(
            parsed=None,
            header=None,
            column_count=0,
            page_number=None,
            is_continuation=False,
            source_id=None,
        )

    raw_html = metadata.get("text_as_html")
    parsed = parse_table_html(raw_html) if isinstance(raw_html, str) else None
    page_number = metadata.get("page_number")

    return TableChunkState(
        parsed=parsed,
        header=parsed.header if parsed is not None else None,
        column_count=parsed.column_count if parsed is not None else 0,
        page_number=page_number if isinstance(page_number, int) else None,
        is_continuation=bool(metadata.get("is_continuation")),
        source_id=_source_id(metadata),
    )


def _find_prior_header(
    states: list[TableChunkState],
    current_index: int,
    current_state: TableChunkState,
) -> HeaderCandidate | None:
    if current_state.column_count == 0:
        return None

    target_page = (
        current_state.page_number - 1
        if not current_state.is_continuation and current_state.page_number is not None
        else None
    )
    seen_compatible_chain = False

    for prior_index in range(current_index - 1, -1, -1):
        prior_state = states[prior_index]
        if prior_state.parsed is None:
            continue

        if current_state.source_id and prior_state.source_id:
            if current_state.source_id != prior_state.source_id:
                continue

        if not rows_are_mergeable(current_state.column_count, prior_state.column_count):
            if current_state.is_continuation and seen_compatible_chain:
                break
            continue

        if target_page is not None:
            if prior_state.page_number is None:
                continue
            if prior_state.page_number < target_page:
                break
            if prior_state.page_number != target_page:
                continue

        seen_compatible_chain = True
        if prior_state.header is not None:
            return prior_state.header

    return None


def _source_id(metadata: dict[str, Any]) -> str | None:
    filename = metadata.get("filename")
    if isinstance(filename, str) and filename:
        return filename

    data_source = metadata.get("data_source")
    if isinstance(data_source, dict):
        url = data_source.get("url")
        if isinstance(url, str) and url:
            return url

    return None

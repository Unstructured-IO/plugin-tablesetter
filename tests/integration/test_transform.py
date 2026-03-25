from __future__ import annotations

from pathlib import Path

import orjson

from tablesetter.app.settings import TransformSettings
from tablesetter.app.transform import transform_elements, transform_json_value

ROOT = Path(__file__).resolve().parents[2]


def test_transform_matches_supplied_deepseek_fixture() -> None:
    before = orjson.loads((ROOT / "prompts" / "deepseek-coder-page-6-before.json").read_bytes())
    expected = orjson.loads((ROOT / "prompts" / "deepseek-coder-page-6-after.json").read_bytes())

    assert transform_elements(before) == expected


def test_transform_handles_page_break_chain_without_continuation_flag() -> None:
    elements = [
        {
            "type": "TableChunk",
            "element_id": "page-1",
            "metadata": {
                "filename": "demo.pdf",
                "page_number": 1,
                "text_as_html": (
                    "<table><tr><td>Month</td><td>Widgets</td></tr>"
                    "<tr><td>Jan</td><td>44.5</td></tr></table>"
                ),
            },
        },
        {
            "type": "TableChunk",
            "element_id": "page-2",
            "metadata": {
                "filename": "demo.pdf",
                "page_number": 2,
                "text_as_html": "<table><tr><td>Feb</td><td>50.1</td></tr></table>",
            },
        },
    ]

    transformed = transform_elements(elements)

    assert transformed[1]["metadata"]["text_as_html"] == (
        "<table><tr><td>Month</td><td>Widgets</td></tr><tr><td>Feb</td><td>50.1</td></tr></table>"
    )


def test_transform_json_value_supports_object_wrapper() -> None:
    payload = {
        "elements": [
            {
                "type": "TableChunk",
                "metadata": {
                    "filename": "demo.pdf",
                    "page_number": 1,
                    "text_as_html": (
                        "<table><tr><td>Month</td><td>Widgets</td></tr>"
                        "<tr><td>Jan</td><td>44.5</td></tr></table>"
                    ),
                },
            },
            {
                "type": "TableChunk",
                "metadata": {
                    "filename": "demo.pdf",
                    "page_number": 1,
                    "is_continuation": True,
                    "text_as_html": "<table><tr><td>Feb</td><td>50.1</td></tr></table>",
                },
            },
        ]
    }

    result = transform_json_value(payload, settings=TransformSettings(modify_text=True))

    assert result["elements"][1]["metadata"]["text_as_html"].startswith("<table><tr><td>Month</td>")
    assert result["elements"][1]["text"] == "Month Widgets Feb 50.1"

from __future__ import annotations


def build_benchmark_document(chunk_count: int = 250) -> list[dict]:
    elements = [
        {
            "type": "TableChunk",
            "element_id": "header",
            "text": "Month Widgets",
            "metadata": {
                "filename": "benchmark.pdf",
                "page_number": 1,
                "text_as_html": (
                    "<table><tr><td>Month</td><td>Widgets</td></tr>"
                    "<tr><td>Jan</td><td>44.5</td></tr></table>"
                ),
            },
        }
    ]

    for index in range(1, chunk_count):
        elements.append(
            {
                "type": "TableChunk",
                "element_id": f"chunk-{index}",
                "text": f"Month-{index} {index * 10}",
                "metadata": {
                    "filename": "benchmark.pdf",
                    "page_number": 1 + (index // 40),
                    "is_continuation": True,
                    "text_as_html": (
                        f"<table><tr><td>Month-{index}</td><td>{index * 10}</td></tr></table>"
                    ),
                },
            }
        )

    return elements

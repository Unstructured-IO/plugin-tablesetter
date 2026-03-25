from __future__ import annotations

from benchmarks.fixture_factory import build_benchmark_document
from tablesetter.app.transform import transform_elements


def test_transform_benchmark(benchmark) -> None:
    document = build_benchmark_document()
    result = benchmark(transform_elements, document)
    assert len(result) == len(document)

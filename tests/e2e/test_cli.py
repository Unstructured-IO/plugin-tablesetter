from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import orjson

ROOT = Path(__file__).resolve().parents[2]


def test_cli_transforms_stdin_to_stdout() -> None:
    payload = (ROOT / "prompts" / "deepseek-coder-page-6-before.json").read_bytes()

    completed = subprocess.run(
        [sys.executable, "-m", "tablesetter", "--pretty"],
        cwd=ROOT,
        input=payload,
        capture_output=True,
        check=True,
    )

    output = orjson.loads(completed.stdout)

    assert output[1]["metadata"]["text_as_html"].startswith("<table><tr><td>Language</td>")

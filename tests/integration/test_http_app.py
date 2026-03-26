from __future__ import annotations

import base64
from pathlib import Path

import orjson
from fastapi.testclient import TestClient

from tablesetter.interfaces.http.app import app, create_app

ROOT = Path(__file__).resolve().parents[2]


def test_metadata_endpoint_reports_plugin_identity() -> None:
    client = TestClient(app)

    response = client.get("/metadata")

    assert response.status_code == 200
    assert response.json()["api_version"] == "3"
    assert response.json()["identifier"].startswith("tablesetter-v")


def test_metadata_endpoint_includes_build_provenance_tags(monkeypatch) -> None:
    monkeypatch.setenv("TABLESETTER_BUILD_REF", "git-deadbeef1234")
    monkeypatch.setenv("TABLESETTER_IMAGE_REF", "tablesetter:src-abcdef123456")
    monkeypatch.setenv(
        "TABLESETTER_SOURCE_HASH",
        "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
    )
    monkeypatch.setenv("TABLESETTER_WORKTREE_STATUS", "dirty")
    client = TestClient(create_app())

    response = client.get("/metadata")

    assert response.status_code == 200
    tags = set(response.json()["developer_tags"])
    assert "build-ref:git-deadbeef1234" in tags
    assert "image-ref:tablesetter:src-abcdef123456" in tags
    assert (
        "source-hash:abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890"
        in tags
    )
    assert "worktree:dirty" in tags


def test_schema_endpoint_exposes_one_to_one_json_signature() -> None:
    client = TestClient(app)

    response = client.get("/v3/schema")

    assert response.status_code == 200
    body = response.json()
    assert body["plugin_api_version"] == "3"
    assert body["inputs"][0]["name"] == "input"
    assert body["outputs"][0]["name"] == "output"
    assert body["inputs"][0]["compatibility_specifier"] == "/structured/text/json/utic-elements"


def test_invoke_supports_inline_input_and_output() -> None:
    client = TestClient(app)
    payload_bytes = (ROOT / "prompts" / "deepseek-coder-page-6-before.json").read_bytes()

    response = client.post(
        "/v3/invoke",
        json={
            "invocation_settings": {"modify_text": False},
            "input_descriptors": {
                "input": {
                    "location_type": "inline",
                    "attributes": {},
                    "data": base64.b64encode(payload_bytes).decode("ascii"),
                }
            },
            "output_descriptors": {
                "output": {
                    "location_type": "inline",
                    "attributes": {},
                    "data": "",
                }
            },
        },
    )

    assert response.status_code == 200
    result = response.json()
    output_bytes = base64.b64decode(result["output"]["output"]["data"])
    transformed = orjson.loads(output_bytes)
    assert transformed[1]["metadata"]["text_as_html"].startswith("<table><tr><td>Language</td>")


def test_invoke_supports_mounted_path_input_and_output(tmp_path: Path) -> None:
    client = TestClient(app)
    input_path = tmp_path / "before.json"
    output_path = tmp_path / "after.json"
    input_path.write_bytes((ROOT / "prompts" / "deepseek-coder-page-6-before.json").read_bytes())

    response = client.post(
        "/v3/invoke",
        json={
            "invocation_settings": {"modify_text": True},
            "input_descriptors": {
                "input": {
                    "location_type": "path",
                    "attributes": {},
                    "data": str(input_path),
                }
            },
            "output_descriptors": {
                "output": {
                    "location_type": "path",
                    "attributes": {},
                    "data": str(output_path),
                }
            },
        },
    )

    assert response.status_code == 200
    assert response.json()["output"]["output"]["data"] == str(output_path)
    transformed = orjson.loads(output_path.read_bytes())
    assert transformed[1]["metadata"]["text_as_html"].startswith("<table><tr><td>Language</td>")

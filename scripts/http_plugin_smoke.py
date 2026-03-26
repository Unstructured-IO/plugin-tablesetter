#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smoke-test the Table Setter HTTP plugin.")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--expect-build-ref")
    parser.add_argument("--expect-image-ref")
    parser.add_argument("--expect-source-hash")
    parser.add_argument("--expect-worktree-status")
    return parser.parse_args()


def fetch_json(url: str, timeout: float) -> tuple[int, dict]:
    with urlopen(url, timeout=timeout) as response:
        return response.status, json.loads(response.read())


def invoke_plugin(base_url: str, fixture_path: Path, timeout: float) -> tuple[int, dict]:
    payload_bytes = fixture_path.read_bytes()
    request_payload = {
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
    }

    request = Request(
        urljoin(base_url, "/v3/invoke"),
        data=json.dumps(request_payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=timeout) as response:
        return response.status, json.loads(response.read())


def require_tag(tags: list[str], prefix: str, expected: str | None) -> None:
    if not expected:
        return

    tag = f"{prefix}:{expected}"
    if tag not in tags:
        raise SystemExit(f"Expected developer tag '{tag}', got {tags}")


def main() -> None:
    args = parse_args()
    fixture_path = Path(args.fixture)

    metadata_status, metadata = fetch_json(urljoin(args.base_url, "/metadata"), args.timeout)
    tags = metadata.get("developer_tags", [])

    require_tag(tags, "build-ref", args.expect_build_ref)
    require_tag(tags, "image-ref", args.expect_image_ref)
    require_tag(tags, "source-hash", args.expect_source_hash)
    require_tag(tags, "worktree", args.expect_worktree_status)

    invoke_status, invocation = invoke_plugin(args.base_url, fixture_path, args.timeout)
    output = invocation["output"]["output"]["data"]
    decoded = base64.b64decode(output)
    transformed = json.loads(decoded)
    html = transformed[1]["metadata"]["text_as_html"]

    print(f"metadata_status={metadata_status}")
    print(f"metadata_identifier={metadata['identifier']}")
    print(f"developer_tags={','.join(tags)}")
    print(f"invoke_status={invoke_status}")
    print(f"inline_output_length={len(output)}")
    print(f"header_injected={html.startswith('<table><tr><td>Language</td>')}")


if __name__ == "__main__":
    main()

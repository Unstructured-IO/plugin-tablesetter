from __future__ import annotations

import os
from dataclasses import dataclass


def _clean_env(name: str) -> str | None:
    value = os.getenv(name)
    if value is None:
        return None

    cleaned = value.strip()
    return cleaned or None


@dataclass(frozen=True, slots=True)
class BuildInfo:
    build_ref: str | None = None
    image_ref: str | None = None
    source_hash: str | None = None
    worktree_status: str | None = None

    def developer_tags(self, base_tags: list[str] | tuple[str, ...]) -> list[str]:
        tags = list(base_tags)

        for prefix, value in (
            ("build-ref", self.build_ref),
            ("image-ref", self.image_ref),
            ("source-hash", self.source_hash),
            ("worktree", self.worktree_status),
        ):
            if value:
                tags.append(f"{prefix}:{value}")

        return list(dict.fromkeys(tags))


def get_build_info() -> BuildInfo:
    return BuildInfo(
        build_ref=_clean_env("TABLESETTER_BUILD_REF"),
        image_ref=_clean_env("TABLESETTER_IMAGE_REF"),
        source_hash=_clean_env("TABLESETTER_SOURCE_HASH"),
        worktree_status=_clean_env("TABLESETTER_WORKTREE_STATUS"),
    )

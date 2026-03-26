#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import shlex
import subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BUILD_CONTEXT_PATHS = (
    ".dockerignore",
    "Dockerfile",
    "README.md",
    "pyproject.toml",
    "src",
)
SKIP_DIR_NAMES = {"__pycache__"}
SKIP_FILE_SUFFIXES = {".pyc", ".pyo"}


def iter_context_files() -> list[Path]:
    files: list[Path] = []

    for relative_path in BUILD_CONTEXT_PATHS:
        path = ROOT_DIR / relative_path
        if not path.exists():
            continue
        if path.is_file():
            files.append(path)
            continue

        for candidate in sorted(path.rglob("*")):
            if not candidate.is_file():
                continue
            if any(part in SKIP_DIR_NAMES for part in candidate.parts):
                continue
            if candidate.suffix in SKIP_FILE_SUFFIXES:
                continue
            files.append(candidate)

    return sorted(files)


def compute_source_hash() -> str:
    digest = hashlib.sha256()

    for path in iter_context_files():
        relative_path = path.relative_to(ROOT_DIR).as_posix()
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")

    return digest.hexdigest()


def run_git(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT_DIR), *args],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None

    return result.stdout.strip()


def compute_build_ref() -> str:
    short_sha = run_git("rev-parse", "--short=12", "HEAD")
    if short_sha:
        return f"git-{short_sha}"
    return "workspace"


def compute_worktree_status() -> str:
    status = run_git(
        "status",
        "--porcelain",
        "--untracked-files=all",
        "--",
        *BUILD_CONTEXT_PATHS,
    )
    if status is None:
        return "unknown"
    return "dirty" if status else "clean"


def main() -> None:
    image_repository = "tablesetter"
    source_hash = compute_source_hash()
    image_tag = f"src-{source_hash[:12]}"
    image_ref = f"{image_repository}:{image_tag}"
    build_ref = compute_build_ref()
    worktree_status = compute_worktree_status()

    values = {
        "BUILD_REF": build_ref,
        "IMAGE_REF": image_ref,
        "IMAGE_REPOSITORY": image_repository,
        "IMAGE_TAG": image_tag,
        "SOURCE_HASH": source_hash,
        "WORKTREE_STATUS": worktree_status,
    }

    for key, value in values.items():
        print(f"{key}={shlex.quote(value)}")


if __name__ == "__main__":
    main()

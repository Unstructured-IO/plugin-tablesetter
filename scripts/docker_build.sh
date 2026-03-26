#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Python is required but was not found on PATH." >&2
  exit 1
fi

eval "$("$PYTHON_BIN" "$ROOT_DIR/scripts/docker_build_env.py")"

TARGET_IMAGE_REF="${IMAGE:-$IMAGE_REF}"

printf '+ docker build -t %s %s\n' "$TARGET_IMAGE_REF" "$ROOT_DIR"
docker build \
  --build-arg "TABLESETTER_BUILD_REF=$BUILD_REF" \
  --build-arg "TABLESETTER_IMAGE_REF=$TARGET_IMAGE_REF" \
  --build-arg "TABLESETTER_SOURCE_HASH=$SOURCE_HASH" \
  --build-arg "TABLESETTER_WORKTREE_STATUS=$WORKTREE_STATUS" \
  -t "$TARGET_IMAGE_REF" \
  "$ROOT_DIR"

printf '%s\n' "$TARGET_IMAGE_REF"

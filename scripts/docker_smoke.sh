#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
FIXTURE="${FIXTURE:-$ROOT_DIR/prompts/deepseek-coder-page-6-before.json}"
PORT="${PORT:-18010}"
REQUEST_TIMEOUT="${REQUEST_TIMEOUT:-20}"
CONTAINER_NAME="${CONTAINER_NAME:-tablesetter-smoke}"
LOG_PATH="${LOG_PATH:-$ROOT_DIR/.tablesetter-smoke.log}"

BUILD_IMAGE=1
KEEP_CONTAINER=0
CONTAINER_PID=""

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

usage() {
  cat <<EOF
Usage: $(basename "$0") [options]

Build and smoke-test a fresh Table Setter image using a source-derived tag.

Options:
  --no-build   Reuse the computed image ref instead of building first
  --keep       Keep the running container and log file for inspection
  --help       Show this help text
EOF
}

show_cmd() {
  printf '+ %s\n' "$*"
}

cleanup() {
  if [[ -n "$CONTAINER_PID" ]]; then
    kill "$CONTAINER_PID" >/dev/null 2>&1 || true
    wait "$CONTAINER_PID" 2>/dev/null || true
  fi

  if (( KEEP_CONTAINER == 0 )); then
    docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
    rm -f "$LOG_PATH"
  fi
}

trap cleanup EXIT

while (($# > 0)); do
  case "$1" in
    --no-build)
      BUILD_IMAGE=0
      ;;
    --keep)
      KEEP_CONTAINER=1
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if (( BUILD_IMAGE == 1 )); then
  show_cmd IMAGE="$TARGET_IMAGE_REF" "$ROOT_DIR/scripts/docker_build.sh"
  IMAGE="$TARGET_IMAGE_REF" "$ROOT_DIR/scripts/docker_build.sh"
fi

docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
rm -f "$LOG_PATH"

show_cmd docker run --rm -p "${PORT}:8000" --name "$CONTAINER_NAME" "$TARGET_IMAGE_REF"
docker run --rm -p "${PORT}:8000" --name "$CONTAINER_NAME" "$TARGET_IMAGE_REF" \
  >"$LOG_PATH" 2>&1 &
CONTAINER_PID="$!"

deadline=$((SECONDS + REQUEST_TIMEOUT))
while (( SECONDS < deadline )); do
  if curl -fsS --max-time 2 "http://127.0.0.1:${PORT}/metadata" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! curl -fsS --max-time 2 "http://127.0.0.1:${PORT}/metadata" >/dev/null 2>&1; then
  cat "$LOG_PATH" >&2 || true
  echo "Timed out waiting for Table Setter container on port ${PORT}." >&2
  exit 1
fi

show_cmd "$PYTHON_BIN" "$ROOT_DIR/scripts/http_plugin_smoke.py" --base-url "http://127.0.0.1:${PORT}" --fixture "$FIXTURE"
"$PYTHON_BIN" "$ROOT_DIR/scripts/http_plugin_smoke.py" \
  --base-url "http://127.0.0.1:${PORT}" \
  --fixture "$FIXTURE" \
  --timeout "$REQUEST_TIMEOUT" \
  --expect-build-ref "$BUILD_REF" \
  --expect-image-ref "$TARGET_IMAGE_REF" \
  --expect-source-hash "$SOURCE_HASH" \
  --expect-worktree-status "$WORKTREE_STATUS"

if (( KEEP_CONTAINER == 1 )); then
  printf 'container_log=%s\n' "$LOG_PATH"
fi

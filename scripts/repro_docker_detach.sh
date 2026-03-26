#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
FIXTURE="${FIXTURE:-$ROOT_DIR/prompts/deepseek-coder-page-6-before.json}"
FOREGROUND_PORT="${FOREGROUND_PORT:-18012}"
DETACHED_PORT="${DETACHED_PORT:-18013}"
RUN_TIMEOUT="${RUN_TIMEOUT:-20}"
REQUEST_TIMEOUT="${REQUEST_TIMEOUT:-20}"

FOREGROUND_NAME="tablesetter-repro-foreground"
DETACHED_NAME="tablesetter-repro-detached"
CONTROL_NAME="tablesetter-repro-control"

BUILD_IMAGE=0
KEEP_CONTAINERS=0
RUN_FOREGROUND=1
RUN_DETACHED=1
RUN_CONTROL=1

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Python is required but was not found on PATH." >&2
  exit 1
fi

eval "$("$PYTHON_BIN" "$ROOT_DIR/scripts/docker_build_env.py")"
IMAGE="${IMAGE:-$IMAGE_REF}"

FOREGROUND_PID=""
FOREGROUND_LOG="$ROOT_DIR/.tablesetter-foreground.log"

usage() {
  cat <<EOF
Usage: $(basename "$0") [options]

Run a repeatable Docker repro for the phase-2 FastAPI plugin:
1. Starts the plugin image in a shell-backgrounded foreground container and probes /metadata and /v3/invoke.
2. Starts the same image with 'docker run -d' and repeats the probes.
3. Runs a stock detached Docker control case to spot daemon-level weirdness.

Options:
  --build            Build \$IMAGE before running probes
  --keep             Keep containers/logs around for inspection
  --foreground-only  Run only the shell-backgrounded foreground probe
  --detached-only    Run only the detached plugin probe
  --help             Show this help text

Environment overrides:
  IMAGE=$IMAGE
  FIXTURE=$ROOT_DIR/prompts/deepseek-coder-page-6-before.json
  FOREGROUND_PORT=18012
  DETACHED_PORT=18013
  RUN_TIMEOUT=20
  REQUEST_TIMEOUT=20

Examples:
  ./scripts/repro_docker_detach.sh
  ./scripts/repro_docker_detach.sh --build
  DETACHED_PORT=18055 ./scripts/repro_docker_detach.sh --detached-only
EOF
}

log() {
  printf '\n== %s ==\n' "$1"
}

show_cmd() {
  printf '+ %s\n' "$*"
}

cleanup_container() {
  local name="$1"
  docker rm -f "$name" >/dev/null 2>&1 || true
}

cleanup() {
  if [[ -n "$FOREGROUND_PID" ]]; then
    kill "$FOREGROUND_PID" >/dev/null 2>&1 || true
    wait "$FOREGROUND_PID" 2>/dev/null || true
  fi

  if (( KEEP_CONTAINERS == 0 )); then
    cleanup_container "$FOREGROUND_NAME"
    cleanup_container "$DETACHED_NAME"
    cleanup_container "$CONTROL_NAME"
    rm -f "$FOREGROUND_LOG"
  fi
}

trap cleanup EXIT

run_with_timeout() {
  "$PYTHON_BIN" - "$RUN_TIMEOUT" "$@" <<'PY'
import subprocess
import sys

timeout = float(sys.argv[1])
cmd = sys.argv[2:]

try:
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
except subprocess.TimeoutExpired:
    print(f"TIMEOUT: {' '.join(cmd)}", file=sys.stderr)
    sys.exit(124)
except subprocess.CalledProcessError as exc:
    if exc.stdout:
        sys.stdout.write(exc.stdout)
    if exc.stderr:
        sys.stderr.write(exc.stderr)
    sys.exit(exc.returncode)

if result.stdout:
    sys.stdout.write(result.stdout)
if result.stderr:
    sys.stderr.write(result.stderr)
PY
}

wait_for_metadata() {
  local port="$1"
  local label="$2"
  local deadline=$((SECONDS + REQUEST_TIMEOUT))

  while (( SECONDS < deadline )); do
    if curl -fsS --max-time 2 "http://127.0.0.1:${port}/metadata" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done

  echo "Timed out waiting for ${label} on port ${port}." >&2
  return 1
}

probe_metadata() {
  local port="$1"
  show_cmd curl -fsS --max-time "$REQUEST_TIMEOUT" "http://127.0.0.1:${port}/metadata"
  curl -fsS --max-time "$REQUEST_TIMEOUT" "http://127.0.0.1:${port}/metadata"
  printf '\n'
}

probe_http() {
  local port="$1"
  show_cmd "$PYTHON_BIN" "$ROOT_DIR/scripts/http_plugin_smoke.py" --base-url "http://127.0.0.1:${port}" --fixture "$FIXTURE"
  "$PYTHON_BIN" "$ROOT_DIR/scripts/http_plugin_smoke.py" \
    --base-url "http://127.0.0.1:${port}" \
    --fixture "$FIXTURE" \
    --timeout "$REQUEST_TIMEOUT" \
    --expect-build-ref "$BUILD_REF" \
    --expect-image-ref "$IMAGE" \
    --expect-source-hash "$SOURCE_HASH" \
    --expect-worktree-status "$WORKTREE_STATUS"
}

dump_logs() {
  local name="$1"
  show_cmd docker logs --tail 50 "$name"
  run_with_timeout docker logs --tail 50 "$name" || true
}

run_foreground_probe() {
  log "Foreground Probe"
  cleanup_container "$FOREGROUND_NAME"
  rm -f "$FOREGROUND_LOG"

  show_cmd docker run --rm -p "${FOREGROUND_PORT}:8000" --name "$FOREGROUND_NAME" "$IMAGE"
  docker run --rm -p "${FOREGROUND_PORT}:8000" --name "$FOREGROUND_NAME" "$IMAGE" \
    >"$FOREGROUND_LOG" 2>&1 &
  FOREGROUND_PID="$!"

  wait_for_metadata "$FOREGROUND_PORT" "foreground probe"
  probe_http "$FOREGROUND_PORT"

  if (( KEEP_CONTAINERS == 0 )); then
    kill "$FOREGROUND_PID" >/dev/null 2>&1 || true
    wait "$FOREGROUND_PID" 2>/dev/null || true
    FOREGROUND_PID=""
  else
    printf 'foreground log: %s\n' "$FOREGROUND_LOG"
  fi
}

run_detached_probe() {
  local container_id

  log "Detached Plugin Probe"
  cleanup_container "$DETACHED_NAME"

  show_cmd docker run -d --rm -p "${DETACHED_PORT}:8000" --name "$DETACHED_NAME" "$IMAGE"
  if ! container_id="$(
    run_with_timeout docker run -d --rm -p "${DETACHED_PORT}:8000" --name "$DETACHED_NAME" "$IMAGE"
  )"; then
    dump_logs "$DETACHED_NAME"
    return 1
  fi

  printf 'container_id=%s\n' "${container_id//$'\n'/}"

  if ! wait_for_metadata "$DETACHED_PORT" "detached plugin probe"; then
    dump_logs "$DETACHED_NAME"
    return 1
  fi

  probe_http "$DETACHED_PORT"
}

run_control_probe() {
  local container_id

  log "Detached Control Probe"
  cleanup_container "$CONTROL_NAME"

  show_cmd docker run -d --rm --name "$CONTROL_NAME" python:3.12-slim sleep 30
  if ! container_id="$(
    run_with_timeout docker run -d --rm --name "$CONTROL_NAME" python:3.12-slim sleep 30
  )"; then
    return 1
  fi

  printf 'container_id=%s\n' "${container_id//$'\n'/}"
  show_cmd docker ps --filter "name=${CONTROL_NAME}"
  run_with_timeout docker ps --filter "name=${CONTROL_NAME}"
}

while (($# > 0)); do
  case "$1" in
    --build)
      BUILD_IMAGE=1
      ;;
    --keep)
      KEEP_CONTAINERS=1
      ;;
    --foreground-only)
      RUN_FOREGROUND=1
      RUN_DETACHED=0
      RUN_CONTROL=0
      ;;
    --detached-only)
      RUN_FOREGROUND=0
      RUN_DETACHED=1
      RUN_CONTROL=1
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

if [[ ! -f "$FIXTURE" ]]; then
  echo "Fixture not found: $FIXTURE" >&2
  exit 1
fi

for tool in docker curl; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Required tool not found on PATH: $tool" >&2
    exit 1
  fi
done

if (( BUILD_IMAGE == 1 )); then
  log "Build Image"
  show_cmd IMAGE="$IMAGE" "$ROOT_DIR/scripts/docker_build.sh"
  IMAGE="$IMAGE" "$ROOT_DIR/scripts/docker_build.sh"
fi

failures=0

if (( RUN_FOREGROUND == 1 )); then
  if ! run_foreground_probe; then
    failures=$((failures + 1))
  fi
fi

if (( RUN_DETACHED == 1 )); then
  if ! run_detached_probe; then
    failures=$((failures + 1))
  fi
fi

if (( RUN_CONTROL == 1 )); then
  if ! run_control_probe; then
    failures=$((failures + 1))
  fi
fi

if (( failures > 0 )); then
  printf '\nRepro completed with %d failing probe(s).\n' "$failures" >&2
  exit 1
fi

printf '\nAll repro probes passed.\n'

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:${PATH}"

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m venv .venv \
    && .venv/bin/pip install --no-cache-dir --upgrade pip \
    && .venv/bin/pip install --no-cache-dir .

# Build-metadata args/env/labels last so their per-build values don't bust the layer cache above.
ARG TABLESETTER_BUILD_REF=workspace
ARG TABLESETTER_IMAGE_REF=tablesetter:unknown
ARG TABLESETTER_SOURCE_HASH=unknown
ARG TABLESETTER_WORKTREE_STATUS=unknown

ENV TABLESETTER_BUILD_REF="${TABLESETTER_BUILD_REF}" \
    TABLESETTER_IMAGE_REF="${TABLESETTER_IMAGE_REF}" \
    TABLESETTER_SOURCE_HASH="${TABLESETTER_SOURCE_HASH}" \
    TABLESETTER_WORKTREE_STATUS="${TABLESETTER_WORKTREE_STATUS}"

LABEL org.opencontainers.image.revision="${TABLESETTER_BUILD_REF}" \
      org.opencontainers.image.version="${TABLESETTER_SOURCE_HASH}" \
      org.opencontainers.image.ref.name="${TABLESETTER_IMAGE_REF}" \
      io.tablesetter.worktree-status="${TABLESETTER_WORKTREE_STATUS}"

EXPOSE 8000

CMD ["uvicorn", "tablesetter.interfaces.http.app:app", "--host", "0.0.0.0", "--port", "8000"]

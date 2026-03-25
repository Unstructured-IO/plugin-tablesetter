# Table Setter
A Platform Plugin for "fixing up" HTML Table Chunks by projecting header information into all applicable chunks.

The project is a simple JSON-to-JSON Platform plugin.
It modifies `metadata.text_as_html` of TableChunk elements.
It injects "missing" table header information if such information can be discovered in _other_ TableChunk elements.
It uses simple heuristics to find and apply this information.

The intended use is downstream of a Chunker when the files often have large tables. It can 
sometimes be observed that header information is only available in the first chunk, but you
may want it in every chunk from the same table.

Project initially vibe-coded from prompt in prompts/main.md

## Phase 1 Layout

Phase 1 focuses on the reusable core plus a CLI, while keeping a clean seam for the future HTTP plugin.

```text
src/tablesetter/
  domain/       # pure table parsing and heuristics
  app/          # document-level orchestration and settings
  interfaces/   # CLI now, HTTP adapter later
tests/
  unit/
  integration/
  e2e/
benchmarks/
```

## Developer Experience

This project uses `uv`, `orjson`, `lxml`, `pytest`, and `ruff`.

```bash
uv sync --all-groups
make help
make check
make status
uv run ruff check .
uv run ruff format .
uv run pytest
uv run pytest --cov=tablesetter
```

## CLI

```bash
cat foo.json | uv run tablesetter > fixedup.json
cat foo.json | uv run tablesetter --modify-text > fixedup.json
uv run tablesetter --in foo.json --out fixedup.json
```

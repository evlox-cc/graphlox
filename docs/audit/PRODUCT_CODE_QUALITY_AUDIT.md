# Product & Code Quality Audit (`PRODUCT_CODE_QUALITY_AUDIT.md`)

**Date:** 2026-12-31

## 1. Strengths
- **Clean shared service layer:** CLI (`status`, `mcp`, `open`, `doctor`), STDIO MCP (`mcp_server.py`), Local API (`local_api.py`), and Studio UI all delegate to **`GraphLoxProductService`** (`service.py`) — zero duplicated retrieval logic across product surfaces.
- **Consistent versioning:** Unified at `0.2.0` across `pyproject.toml`, `src/graphlox/__init__.py`, `PRODUCT_VERSION`, `graphlox --version`, `studio/package.json`, and `packages/npm-graphlox/package.json` (enforced by automated test).
- **Strong reliability & test coverage:** **263/263** unit tests pass, zero-dependency stdlib fallbacks verified alongside optional `mcp==1.30.0` and `FastAPI` adapters, real official MCP SDK client compatibility verified.
- **Honest metrics & clean error handling:** No fabricated accuracy metrics (`"Not measured"` when GT absent); structured JSON error responses; WAL SQLite with foreign keys and schema migrations.
- **Clear CI baseline:** `.github/workflows/ci.yml` runs `ruff check`, `ruff format --check`, `mypy src/graphlox`, and `pytest -q`.

## 2. Quality & Maintainability Gaps
| Issue | Impact | Recommendation |
|---|---|---|
| **3 separate MCP servers** (`integrations/mcp_adapter.py`, `product/mcp_server.py`, `studio_product/mcp_server.py`) | Confusing for contributors & users | Designate `studio_product/mcp_server.py` canonical; deprecate legacy servers cleanly |
| **387+ untracked files / 7 historical `product/v28–v33/` folders** inside `src/graphlox/` | Increases repo & wheel size and cognitive load | Exclude historical packages from wheel; archive after approval |
| **`uv.lock` out of sync with `pyproject.toml`** | `uv sync --frozen` in CI will fail after adding `numpy`/`scipy`/`product` extra and version `0.2.0` | Run `uv lock` before committing/pushing to CI |
| **Lazy-import `adco_v121` missing in `graphlox/__init__.py`** | Forces heavy `numpy`/`scipy` install even for product-only users | Refactor top-level imports in `graphlox/__init__.py` (requires approval) |
| **Pre-existing `PytestCollectionWarning`s (3)** | Noisy test output from `TestSelectionStrategy`, `TestFileWriteMode`, `TestFileWritePolicy` | Frozen/locked research files — document, do not rename |
| **Node.js `studio/` unbuilt & `lucide-react` unused** | React frontend unverified at build time; 1 dead dependency | Remove `lucide-react` (or use it); build on Node >= 18 host |
| **Missing open-source hygiene files** | `NOTICE`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`, `.gitattributes`, PR template, YAML issue templates | Add minimal set prior to public release (see `CLEANUP_PLAN.md`) |
| **Dual `pyproject.toml` `scipy` declaration** | Listed in both core deps and `[experiments]` extra | Remove duplicate from `[experiments]` once lockfile updated |

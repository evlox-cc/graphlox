# Code & Dependency Audit (`DEPENDENCY_AUDIT.md`)

**Date:** 2026-12-31  
**Scope:** All Python dependencies (`pyproject.toml` + `.venv`), all imports inside `src/graphlox/`, and all JavaScript dependencies (`studio/package.json` + `packages/npm-graphlox/package.json`).

---

## 1. Python Direct Dependencies (`pyproject.toml`)

| Package | Constraint | Locked / Installed | Where Used (`src/graphlox/`) | Runtime / Optional / Dev | License | Notes |
|---|---|---|---|---|---|---|
| `tree-sitter` | `>=0.25,<0.28` | `0.27.0` | `parsing/python_parser.py`, `product/parsers/python_adapter.py` | **Core Runtime** | MIT *(upstream; metadata unspecified)* | Required |
| `tree-sitter-python` | `>=0.25,<0.26` | `0.25.0` | `parsing/python_parser.py`, `product/parsers/python_adapter.py` | **Core Runtime** | MIT | Required |
| `networkx` | `>=3.7,<4.0` | `3.7` | `models/graph.py` | **Core Runtime** | BSD-3-Clause | Required |
| `tiktoken` | `>=0.14,<1.0` | `0.14.0` | `optimization/tokenizer.py` | **Core Runtime** | MIT | Pulls `regex`, `requests`, `urllib3`, `idna`, `charset-normalizer`, `certifi` |
| `numpy` | `>=2.0,<3.0` | `2.5.5` | `adco_v121/accel.py`, `adco_v121/milp_oracle.py`, `optimization/milp_oracle.py` | **Core Runtime** *(due to top-level import)* | BSD-3-Clause + bundled | Heavy runtime dep solely from `adco_v121` top-level import! |
| `scipy` | `>=1.16,<2.0` | `1.18.1` | `adco_v121/accel.py`, `adco_v121/milp_oracle.py`, `optimization/milp_oracle.py` | **Core Runtime** *(and duplicated in `experiments` extra!)* | BSD-3-Clause + bundled | **Optimization opportunity:** lazy-import `adco_v121` so product-only users don't pay SciPy/NumPy install weight! |
| `mcp` | `>=1.0,<2.0` | *(optional; tested `1.30.0`)* | `studio_product/mcp_server.py` (`build_official_mcp_app`) | Optional (`[product]`) | MIT | Pinned `<2.0` to avoid `cryptography 51.0.1` Rust build failure on Intel macOS |
| `fastapi` | `>=0.115` | *(optional; tested `0.170.8`)* | `studio_product/local_api.py` (`create_fastapi_app`) | Optional (`[product]`) | MIT | Zero-dep stdlib server works without it |
| `uvicorn` | `>=0.30` | *(optional; tested `0.58.0`)* | Optional ASGI server | Optional (`[product]`) | BSD-3-Clause | Not required for default `graphlox open` |
| `pydantic` | `>=2.0` | *(optional; tested `2.14.4`)* | Transitive via FastAPI/MCP | Optional (`[product]`) | MIT | Not directly imported by `studio_product` |
| `pytest`, `pytest-cov`, `ruff`, `mypy` | see `pyproject.toml` | `9.2.0`, `7.1.0`, `0.17.7`, `2.4.1` | Development & CI | Dev only | MIT / Apache-2.0 | Never bundled in wheel |

### Transitive Runtime Dependencies (Installed in `.venv`)
- `certifi 2026.11.20` (`MPL-2.0`), `charset-normalizer 3.5.3` (`MIT`), `idna 3.22` (`BSD-3-Clause`), `regex 2026.12.10` (`Apache-2.0 AND CNRI-Python`), `requests 2.34.2` (`Apache-2.0`), `urllib3 2.8.0` (`MIT`), `typing-extensions 4.16.0` (`PSF-2.0`).

---

## 2. Frontend Dependencies (`studio/package.json`)

| Package | Version | Used in `studio/src/`? | Action |
|---|---|---|---|
| `react` | `^18.3.1` | **YES** | KEEP |
| `react-dom` | `^18.3.1` | **YES** | KEEP |
| `cytoscape` | `^3.30.2` | **YES** (`App.tsx`) | KEEP |
| **`lucide-react`** | `^0.453.0` | **NO (0 imports)** | **REMOVE** (or use for sidebar icons — currently unused!) |
| `tailwindcss`, `postcss`, `autoprefixer`, `vite`, `typescript`, `@vitejs/plugin-react`, `@types/*` | devDependencies | **YES** (build pipeline) | KEEP (cannot verify npm lockfile until Node.js is installed) |

`packages/npm-graphlox/package.json` has **zero** runtime or dev dependencies (pure Node.js stdlib).

---

## 3. Duplicate / Unused Code Hotspots in `src/graphlox/`
1. **Duplicate MCP servers:** `src/graphlox/integrations/mcp_adapter.py` (ADCO-only JSON-RPC), `src/graphlox/product/mcp_server.py` (legacy 12-tool `graphlox_*` server), and `src/graphlox/studio_product/mcp_server.py` (canonical 10-tool server). Recommend keeping `studio_product/mcp_server.py` as primary and deprecating/archiving the older product MCP server after migration approval.
2. **Duplicate `scipy` declaration:** Listed in both `[project].dependencies` AND `[project.optional-dependencies].experiments`.
3. **7 historical versioned packages** inside `src/graphlox/product/v28_*` through `v33_engineering_campaign` (**~560 KB / 41 files**) are NOT imported by any production runtime entrypoint (`cli.py`, `studio_product/`).

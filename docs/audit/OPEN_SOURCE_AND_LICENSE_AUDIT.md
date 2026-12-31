# Open-Source & License Audit (`OPEN_SOURCE_AND_LICENSE_AUDIT.md`)

**Date:** 2026-12-31  
> *Note: This audit flags factual license metadata and obligations for engineering readiness. It is NOT legal advice; ambiguous items are flagged `NEEDS LEGAL REVIEW`.*

## 1. Repository License & Ownership Gaps
- **Existing `LICENSE`:** Apache License 2.0 (full standard text, 202 lines).
- **Finding (`BLOCKER` / `NEEDS LEGAL REVIEW`):**
  1. Appendix in `LICENSE` still contains unfilled template text: `Copyright [yyyy] [name of copyright owner]`.
  2. No `NOTICE` file exists (Apache-2.0 §4(d) convention for attributing EVLOX and upstream notices).
  3. Git commits show author `alifglobalschool321` and remote `https://github.com/midlajmidu/graphlox.git` — confirm copyright assignment / ownership transfer to **EVLOX** before publishing under `Copyright 2026 EVLOX`.
  4. Confirm whether any code from **Graphify** or other upstream repos was copied into `src/graphlox/` (earlier ADRs state Strategy D: original architecture inspired by Graphify, zero copied code — verify before final legal sign-off).

## 2. Python Dependency Licenses
- **Permissive (Apache-2.0 compatible):** `tree-sitter-python` (MIT), `networkx` (BSD-3-Clause), `tiktoken` (MIT), `numpy` (BSD-3-Clause + 0BSD/MIT/Zlib/CC0), `scipy` (BSD-3-Clause + bundled HiGHS MIT), `requests` (Apache-2.0), `urllib3` (MIT), `idna` (BSD-3-Clause), `charset-normalizer` (MIT), `typing-extensions` (PSF-2.0), `pytest`/`pytest-cov`/`ruff`/`mypy` (MIT/Apache-2.0).
- **Weak File-Level Copyleft (review for redistribution):** `certifi` (`MPL-2.0`, transitive via `requests` <- `tiktoken`). Generally compatible with Apache-2.0 when redistributed unmodified with notice and source link; flag for formal review if distributing single-file binaries.
- **Dual/Historical:** `regex` (`Apache-2.0 AND CNRI-Python`, transitive via `tiktoken`).
- **Missing Metadata in dist-info (`NEEDS VERIFICATION`):** `tree-sitter 0.27.0` (MIT upstream) and `pathspec 1.1.1` (MPL-2.0 upstream, dev-only via `ruff`/`mypy`? check lockfile) report `(unspecified)` in installed wheel metadata.

## 3. JavaScript Dependencies (`studio/package.json`)
- Direct packages (`react`, `react-dom`, `cytoscape`, `lucide-react`, `vite`, `typescript`, `tailwindcss`, `postcss`, `autoprefixer`) are MIT-licensed upstream, **but full transitive npm license audit could NOT run** because Node.js/npm is not installed on this machine. Run `npx license-checker --summary` once Node is installed.

## 4. `THIRD_PARTY_NOTICES` Status
- Existing `THIRD_PARTY_NOTICES` is **outdated**: it still lists `scipy` as optional and omits `numpy`, optional `[product]` extras (`mcp`, `fastapi`, `uvicorn`, `pydantic`), and `studio/` frontend dependencies.

## 5. License Recommendation for GraphLox
- **Keep Apache-2.0** (already chosen across `LICENSE`, `pyproject.toml`, and `packages/npm-graphlox/package.json`). It allows commercial use, modification, and redistribution, includes an **explicit patent grant**, and requires attribution/`NOTICE` preservation — well suited for an EVLOX-backed developer infrastructure tool.
- **Required before public release:**
  1. Confirm ownership & fill copyright line in `LICENSE` appendix (`Copyright 2026 EVLOX` once confirmed).
  2. Add root `NOTICE` file.
  3. Update `THIRD_PARTY_NOTICES` (and optionally rename/alias `THIRD_PARTY_NOTICES.md`).
  4. Verify transitive npm licenses after `npm install`.

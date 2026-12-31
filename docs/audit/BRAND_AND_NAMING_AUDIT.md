# Brand & Naming Audit (`BRAND_AND_NAMING_AUDIT.md`)

**Date:** 2026-12-31  
**Target Brand:** **GraphLox by EVLOX** (`https://evlox.cc`)

## 1. Current Branding & Naming Findings
| Location | Current Text / Issue | Severity | Recommended Update |
|---|---|---|---|
| `README.md` | Opens with `"Working Research Title: ..."` and `"Research Initialization"` style notes | **High** | Rewrite opening as **GraphLox by EVLOX** developer tool overview; move research index to `docs/research/README.md` |
| `CONTRIBUTING.md` | Says `"currently in the Research Initialization phase"` & `"Python 3.11+"` | **High** | Update to active open-source product guidelines & Python `>=3.12` |
| `src/graphlox/cli.py` | Description says `Context Optimization (ADCO v1.1)` | **Medium** | Update to `GraphLox by EVLOX — Local-first repository intelligence, MCP server, and Graph Studio` |
| `pyproject.toml` | No `[project.urls]` pointing to `https://evlox.cc` / EVLOX GitHub org | **Medium** | Add Homepage (`https://graphlox.evlox.cc` once live), Company (`https://evlox.cc`), Repo URL |
| Git remote & commits | `https://github.com/midlajmidu/graphlox.git`; author `alifglobalschool321` | **Medium** | Transfer/create repository under EVLOX GitHub org before public launch |
| `src/graphlox/studio_product/studio_ui/index.html` & `studio/src/App.tsx` | Missing subtle `"by EVLOX"` footer link (`https://evlox.cc`) | **Low** | Add minimal `"GraphLox by EVLOX"` footer link |
| `src/graphlox/adco_v13/experiments.py:324` & `docs/product/*.md` | Hardcoded local path `/Users/asifrec/...` | **Medium** | Replace with relative paths / `<repo_root>` in docs and archive `adco_v13` |
| `src/graphlox/benchmarks/*` | References `Graphify` (benchmark baseline comparison) | **Low** | Acceptable inside research benchmarks; keep out of user-facing product copy |
| `src/graphlox/live_eval/spending.py` | Contains 1 `todo` token (false-positive or minor note) | **Low** | Inspect during cleanup if `live_eval` remains |
| Spelling consistency | Consistent `GraphLox` casing across product code & docs | **OK** | Retain `GraphLox` |

## 2. Recommended Positioning Statement
> **GraphLox by EVLOX** is a local-first repository intelligence engine, dependency graph explorer, and MCP server that gives AI coding agents structured, token-budgeted code context — with zero required LLM API keys.

**What GraphLox does:** Statically indexes codebases, maps imports/calls/inheritance, retrieves provenance-backed source context under strict token budgets, serves 10 typed MCP tools, records local telemetry, and visualizes repository graphs in GraphLox Studio.  
**What GraphLox does NOT do:** It is not an autonomous coding agent, does not execute repository code, does not require paid cloud APIs, and does not fabricate task-resolution metrics.

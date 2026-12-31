# Documentation Audit (`DOCUMENTATION_AUDIT.md`)

**Date:** 2026-12-31  
**Files inspected:** `README.md`, `CONTRIBUTING.md`, `42` files in `docs/`, `2` skill files in `skills/`.

## 1. Automated Link Integrity
- **Broken relative Markdown links in `README.md` + `docs/`:** **`0` broken links found.**

## 2. Specific Quality Issues Identified
| File | Issue | Severity | Action |
|---|---|---|---|
| `README.md` | Opens with `"Working Research Title: ..."` and mixes product quickstart with full academic architecture/benchmark narrative | **High** | Trim public `README.md` to concise **GraphLox by EVLOX** product overview; link research docs under `docs/research/` |
| `CONTRIBUTING.md` | Outdated: says `"Research Initialization phase"` and `"Python 3.11+"` (conflicts with `pyproject.toml` `>=3.12`) | **High** | Update to active product contribution guide + Python `>=3.12` |
| `docs/cli.md` vs `docs/product/CLI.md` | **Duplicate CLI docs** covering legacy ADCO CLI vs new product CLI | **Medium** | Merge or cross-link clearly (`docs/product/CLI.md` = primary) |
| `docs/development.md` vs `docs/product/DEVELOPMENT.md` | **Duplicate development docs** | **Medium** | Consolidate |
| `docs/architecture.md` vs `docs/architecture/README.md` vs `docs/product/ARCHITECTURE.md` | **3 overlapping architecture docs** | **Medium** | Make 1 canonical product architecture doc + 1 research architecture doc |
| `docs/product/*.md` (5 files) | Contain local machine path `/Users/asifrec/Desktop/graphlox` | **Medium** | Replace with `<repo_root>` or relative paths |
| `skills/graphlox/SKILL.md` vs `skills/graphlox-repository-intelligence/SKILL.md` | **2 overlapping agent skills** | **Low–Med** | Keep `skills/graphlox-repository-intelligence/SKILL.md` as canonical; archive older skill |
| `docs/pilot_audit_remediation_report.md`, `docs/pilot_runner.md` | Research-only docs mixed into top-level `docs/` | **Low** | Move under `docs/research/` (with approval) |

## 3. Recommended Target Documentation Structure
- **Public Product Docs (`docs/product/`):** Overview, Installation, Quickstart, CLI, MCP Setup, Graph Studio, Telemetry & Privacy, Security, Troubleshooting, FAQ.
- **Contributor Docs (`docs/development/`):** Setup, Architecture, Testing, Packaging, Release Process (`CONTRIBUTING.md`).
- **Research Docs (`docs/research/`):** Frozen specs, ADCO v1.1/v1.2.1 reports, benchmark methodology, pilot docs, verification archives.

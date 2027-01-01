# 02 — Clean Python Installation Validation (0.3.10 Phase B)

**Source Data:** [python_installation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/040/python_installation_results.json)  
**Overall Verdict:** **`PASS`** (`4/4` isolated environments, neutral `/tmp` working directory, zero `PYTHONPATH`, zero dev/optional deps)

---

## 1. Built Distribution Artifacts (Local Inspection Only — Not Published)

| Artifact | Filename | Size | Files | `__main__.py` | `studio_ui/index.html` | Excludes Research/Secrets |
|---|---|---:|---:|---|---|---|
| **Wheel** | `graphlox-0.2.0-py3-none-any.whl` | `403.2 KiB` | `117` | `PASS` | `PASS` | `PASS` |
| **Source Dist** | `graphlox-0.2.0.tar.gz` | `352.7 KiB` | `143` | `PASS` | `PASS` | `PASS` |

## 2. Clean Isolated Environment Matrix

| Isolated Environment | Status | Checks Passed | Studio Startup | Verified Installed Module Path |
|---|---|---:|---:|---|
| `uv_wheel_clean` | **PASS** | `11/11` | `641.91 ms` | `/var/folders/75/b24sxhkx0w9c1wwysvys_bs80000gn/T/gx_v040_venvs_dw1zjk0o/uv_wheel/lib/python3.12/site-packages/graphlox/__init__.py` |
| `pip_wheel_clean` | **PASS** | `10/10` | `625.51 ms` | `/var/folders/75/b24sxhkx0w9c1wwysvys_bs80000gn/T/gx_v040_venvs_dw1zjk0o/pip_wheel/lib/python3.12/site-packages/graphlox/__init__.py` |
| `pip_sdist_clean` | **PASS** | `10/10` | `620.92 ms` | `/var/folders/75/b24sxhkx0w9c1wwysvys_bs80000gn/T/gx_v040_venvs_dw1zjk0o/pip_sdist/lib/python3.12/site-packages/graphlox/__init__.py` |
| `uv_sdist_clean` | **PASS** | `10/10` | `714.83 ms` | `/var/folders/75/b24sxhkx0w9c1wwysvys_bs80000gn/T/gx_v040_venvs_dw1zjk0o/uv_sdist/lib/python3.12/site-packages/graphlox/__init__.py` |

### Verified Commands Across Every Clean Environment
- `python -m graphlox --help` and `python -m graphlox --version` (`graphlox 0.2.0`)
- `graphlox --help` and `graphlox --version` (`graphlox 0.2.0`)
- `graphlox init`, `graphlox index --product`, `graphlox status --format json`, `graphlox doctor --format json`
- `graphlox mcp` (`full` = 10 tools) and `graphlox mcp --tool-profile adaptive` (`1` tool on tiny repo + grounded `get_task_context`)
- `graphlox open --no-browser` serving `/`, `/cost-optimization`, and `/api/cost-optimization`, exiting cleanly (`0`) on `SIGTERM`
- Confirmed `pytest`, `fastapi`, and `mcp` were **not** installed in the clean venv — proving zero undeclared runtime dependencies.

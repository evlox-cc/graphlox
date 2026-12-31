# AI & Model Dependency Audit (`AI_AND_MODEL_DEPENDENCY_AUDIT.md`)

**Date:** 2026-12-31

## 1. Key Conclusion
**GraphLox's core product is 100% deterministic and requires zero LLM APIs, zero paid keys, and zero model downloads.**

Indexing, graph construction, cross-file resolution, lexical retrieval, dependency traversal, ADCO context selection, token accounting (`tiktoken`), MCP serving, local HTTP API, telemetry, and GraphLox Studio all operate entirely locally with no outbound LLM calls.

## 2. Inventory of All AI / LLM References in `src/graphlox/`

11 files contain AI/LLM provider references — **every single one is outside the core product runtime**:

| File | Referenced Terms | Purpose | Required by Product Core? | Paid API / External Code Upload? | Recommendation |
|---|---|---|---|---|---|
| `src/graphlox/cli.py` | `anthropic`, `openai`, `openrouter`, `ollama` | `eval` / `pilot` CLI subcommands | **NO** | Only if user runs `eval`/`pilot` | Move behind optional research extra / separate CLI namespace |
| `src/graphlox/live_eval/providers.py` | `anthropic`, `claude`, `openai`, `openrouter`, `ollama` | Phase 4 live SWE-bench evaluation | **NO** | YES (when invoked) | **ARCHIVE / RESEARCH ONLY** |
| `src/graphlox/live_eval/spending.py` | `anthropic`, `openai`, `openrouter`, `ollama` | USD spend guard for live eval | **NO** | No (guards spend) | **ARCHIVE / RESEARCH ONLY** |
| `src/graphlox/pilot/config.py` | `anthropic`, `claude`, `litellm` | Arm A/B pilot runner config | **NO** | Only if run | **ARCHIVE / RESEARCH ONLY** |
| `src/graphlox/pilot/provider.py` | `anthropic`, `claude`, `deepseek`, `gemini`, `litellm`, `ollama`, `openai`, `openrouter` | Pilot LLM adapter | **NO** | YES (when invoked) | **ARCHIVE / RESEARCH ONLY** |
| `src/graphlox/pilot/runner.py` | `litellm` | Pilot execution loop | **NO** | Only if run | **ARCHIVE / RESEARCH ONLY** |
| `src/graphlox/pilot/schema.py` | `anthropic`, `claude`, `litellm` | Pilot telemetry schema | **NO** | No | **ARCHIVE / RESEARCH ONLY** |
| `src/graphlox/product/v32_bottleneck_corrections/{__init__,planning_fixes,retrieval_fixes}.py` | `claude` | Docstrings/comments citing Claude eval | **NO** | No | **PROTECTED / ARCHIVE** |
| `src/graphlox/product/v33_engineering_campaign/planner_v33.py` | `claude` | Docstring/comment citing Claude eval | **NO** | No | **PROTECTED / ARCHIVE** |

## 3. Zero LLM SDKs in Runtime Dependencies
- Neither `openai`, `anthropic`, `google-generativeai`, `litellm`, `langchain`, `transformers`, `sentence-transformers`, nor `torch` are declared in `pyproject.toml` or installed in `.venv`.
- **Recommendation:** Keep GraphLox product positioning honest and crisp: **local-first, deterministic repository intelligence & MCP context infrastructure** — never add an unnecessary LLM runtime dependency.

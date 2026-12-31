# Development Guide

## Running Locally
```bash
# Activate environment / install editable
.venv/bin/pip install -e ".[dev]"

# Run unit tests
.venv/bin/pytest tests/unit/ -q --tb=short

# Run product tests only
.venv/bin/pytest tests/unit/product/test_studio_product.py -v

# Start Studio on this repo
.venv/bin/graphlox init --root .
.venv/bin/graphlox index --product --root .
.venv/bin/graphlox open --root . --port 8765
```

## Optional Extras
```bash
# Install optional FastAPI + official MCP SDK + Pydantic transports
pip install -e ".[product]"
```

## Building the Optional React/Vite Frontend (`studio/`)
When Node.js >= 18 is installed:
```bash
cd studio
npm install
npm run build
```
The compiled bundle targets `src/graphlox/studio_product/studio_dist/`.

## Protected Research Boundaries
Do not edit frozen research specs (`ADCO v1.1`, `ADCO v1.2.1`, Spec 37), manifests, or historical results under `experiments/` and `research/`. Keep product changes isolated in `src/graphlox/studio_product/`, `studio/`, `docs/product/`, `skills/graphlox-repository-intelligence/`, `packages/npm-graphlox/`, and `tests/unit/product/`.

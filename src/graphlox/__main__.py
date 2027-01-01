"""Module entrypoint enabling ``python -m graphlox``."""

from __future__ import annotations

from graphlox.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

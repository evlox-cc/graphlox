# 03 — Desktop IDE GUI Integration Validation (`PRG-06`, GraphLox 0.3.12)

**Status:** **`BLOCKED` (None of the 4 Target Desktop IDE Applications Are Installed on This Host)**

---

## 1. Installed Application & Licensing Audit (`Darwin 24.6.0 (x86_64)`)

| Target IDE | Installed on Host | Free Without Paid Licensing? | STDIO Command Contract | Actual GUI Click-Through |
|---|---|---|---|---|
| **VS Code** | No | **Yes** — Free, open-source (`https://code.visualstudio.com/`) | **PASS** (0.3.10) | **BLOCKED** |
| **Cursor** | No | **Yes** — Free Hobby tier (`https://www.cursor.com/`) | **PASS** (0.3.10) | **BLOCKED** |
| **Windsurf** | No | **Yes** — Free tier (`https://windsurf.com/`) | **PASS** (0.3.10) | **BLOCKED** |
| **Claude Code** | No | CLI is free (`@anthropic-ai/claude-code`), but live model turns consume Anthropic quota/billing | **PASS** (0.3.10) | **BLOCKED** |

Per strict rules, no external applications were installed and no user IDE settings were modified without authorization.

## 2. Reproducible 14-Step GUI Verification Kit (Ready Once Authorized)

### Step A — Create Two Disposable Test Repositories
```bash
mkdir -p /tmp/gx_ide_repo_a/app /tmp/gx_ide_repo_b/app
printf 'def add_tax(p: float) -> float:
    return round(p * 1.15, 2)
' > /tmp/gx_ide_repo_a/app/tax.py
printf 'from app.tax import add_tax
def invoice(s: float) -> float:
    return add_tax(s)
' > /tmp/gx_ide_repo_a/app/billing.py
printf 'def solo_b() -> int:
    return 42
' > /tmp/gx_ide_repo_b/app/solo.py
/Users/asifrec/Desktop/graphlox/.venv/bin/graphlox index --product --root /tmp/gx_ide_repo_a
/Users/asifrec/Desktop/graphlox/.venv/bin/graphlox index --product --root /tmp/gx_ide_repo_b
```

### Step B — Configure MCP in Target IDE & Execute 14-Step Checklist
Use the copy-paste config in [MCP_INTEGRATION_GUIDE.md](file:///Users/asifrec/Desktop/graphlox/docs/product/MCP_INTEGRATION_GUIDE.md) pointing `--root` to `/tmp/gx_ide_repo_a` with `--tool-profile adaptive`, reload the IDE, verify green MCP status + tool discovery (`get_task_context`), ask *"Trace invoice calling add_tax"*, ask a follow-up (*"What tax rate does add_tax apply?"*), switch `--root` to `/tmp/gx_ide_repo_b` and verify isolation (`solo_b` found, `add_tax` absent), restart the MCP server, and inspect IDE MCP logs for zero errors.

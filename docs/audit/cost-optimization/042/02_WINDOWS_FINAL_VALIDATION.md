# 02 — Windows Final Validation (`PRG-10`, GraphLox 0.3.12)

**Status:** **`BLOCKED` (Authorization Boundary Reached — Git Push Required)**

---

## 1. Proactive Windows Platform Defects Caught & Fixed in 0.3.12
Before running `windows-2022` CI, line-by-line Windows auditing caught and fixed two real platform defects:
1. **Empty Lock-File NTFS Bug ([storage.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/product/storage.py)):** On Windows, `msvcrt.locking(fd, msvcrt.LK_LOCK, 1)` fails on a 0-byte file or text-mode CRLF stream. Switched `exclusive_lock()` to binary `"a+b"` mode and ensured 1 byte (`b"\0"`) is written when empty before locking region `[0, 1)`.
2. **Unprivileged Windows Symlink Guard ([test_v038_adaptive_overhead_and_quality.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v038_adaptive_overhead_and_quality.py)):** Guarded `symlink_to()` `OSError` strictly on `sys.platform == "win32"` (POSIX never swallows errors) while preserving `../` traversal checks unconditionally.

## 2. Upgraded `windows-2022` CI Workflow
[cross-platform-release-validation.yml](file:///Users/asifrec/Desktop/graphlox/.github/workflows/cross-platform-release-validation.yml) covers all 18 required Windows checks (`Scripts/python.exe`, `Scripts/graphlox.exe`, wheel & sdist clean installs, all 4 MCP profiles, Studio `proc.terminate()`, spaces/Unicode paths, npm launcher, React Studio build, and full `pytest`) and uploads `python-validation-windows-2022` JSON results.

## 3. Why Status Remains `BLOCKED`
No native Windows host is available locally and pushing to trigger GitHub Actions requires explicit user authorization.

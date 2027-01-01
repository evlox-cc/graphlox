#!/usr/bin/env node
"use strict";

const { spawnSync, spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

function realPathSafe(p) {
  try {
    return fs.realpathSync(p);
  } catch {
    return path.resolve(p);
  }
}

const selfPaths = new Set([realPathSafe(__filename)]);
if (process.argv[1]) {
  selfPaths.add(realPathSafe(process.argv[1]));
}

function isExecutableFile(p) {
  try {
    return fs.statSync(p).isFile();
  } catch {
    return false;
  }
}

function resolveOnPath(binName) {
  const pathEnv = process.env.PATH || "";
  const sep = process.platform === "win32" ? ";" : ":";
  const exts = process.platform === "win32" ? [".exe", ".cmd", ".bat", ""] : [""];
  for (const dir of pathEnv.split(sep)) {
    if (!dir) continue;
    for (const ext of exts) {
      const candidate = path.join(dir, binName + ext);
      if (isExecutableFile(candidate)) {
        const real = realPathSafe(candidate);
        // Never recurse into this npm launcher script itself!
        if (selfPaths.has(real)) continue;
        return candidate;
      }
    }
  }
  return null;
}

function commandWorks(cmd, args = ["--version"]) {
  const res = spawnSync(cmd, args, { stdio: "ignore", shell: false });
  return res.status === 0;
}

function findLocalVenvGraphlox(cwd) {
  const isWin = process.platform === "win32";
  const relCandidates = isWin
    ? [
        path.join(".venv", "Scripts", "graphlox.exe"),
        path.join("venv", "Scripts", "graphlox.exe"),
      ]
    : [
        path.join(".venv", "bin", "graphlox"),
        path.join("venv", "bin", "graphlox"),
      ];
  for (const rel of relCandidates) {
    const abs = path.join(cwd, rel);
    if (isExecutableFile(abs) && !selfPaths.has(realPathSafe(abs)) && commandWorks(abs, ["--version"])) {
      return { cmd: abs, prefix: [] };
    }
  }
  return null;
}

function pythonVersionInfo(cmd) {
  const res = spawnSync(
    cmd,
    ["-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
    { encoding: "utf8", shell: false },
  );
  if (res.status !== 0 || !res.stdout) return null;
  const parts = res.stdout.trim().split(".");
  const major = Number(parts[0]);
  const minor = Number(parts[1]);
  if (!Number.isInteger(major) || !Number.isInteger(minor)) return null;
  return { major, minor, text: `${major}.${minor}`, compatible: major > 3 || (major === 3 && minor >= 12) };
}

function findAnyPython() {
  const names = process.platform === "win32" ? ["python", "py"] : ["python3", "python"];
  let fallback = null;
  for (const name of names) {
    const found = resolveOnPath(name);
    if (!found) continue;
    const ver = pythonVersionInfo(found);
    if (!ver) continue;
    if (ver.compatible) return { cmd: found, ...ver };
    if (!fallback) fallback = { cmd: found, ...ver };
  }
  return fallback;
}

function findLauncher() {
  // 0. Explicit GRAPHLOX_PYTHON environment override
  const envPy = process.env.GRAPHLOX_PYTHON;
  if (envPy && isExecutableFile(envPy)) {
    const ver = pythonVersionInfo(envPy);
    if (ver && ver.compatible) {
      const check = spawnSync(envPy, ["-c", "import graphlox"], { stdio: "ignore", shell: false });
      if (check.status === 0) {
        return { cmd: envPy, prefix: ["-m", "graphlox"] };
      }
    }
  }

  // 1. Check project-local virtual environment (.venv / venv) first
  const localVenv = findLocalVenvGraphlox(process.cwd());
  if (localVenv) return localVenv;

  // 2. Check non-self `graphlox` executable on PATH
  const gx = resolveOnPath("graphlox");
  if (gx && commandWorks(gx, ["--version"])) {
    return { cmd: gx, prefix: [] };
  }

  // 3. Check Python >= 3.12 on PATH with `graphlox` installed
  const names = process.platform === "win32" ? ["python", "py"] : ["python3", "python"];
  for (const py of names) {
    const found = resolveOnPath(py);
    if (!found) continue;
    const ver = pythonVersionInfo(found);
    if (!ver || !ver.compatible) continue;
    const check = spawnSync(found, ["-c", "import graphlox"], { stdio: "ignore", shell: false });
    if (check.status === 0) {
      return { cmd: found, prefix: ["-m", "graphlox"] };
    }
  }

  // 4. Fallback to `uv run graphlox` only when pyproject.toml exists in cwd
  const uv = resolveOnPath("uv");
  if (uv && fs.existsSync(path.join(process.cwd(), "pyproject.toml")) && commandWorks(uv, ["--version"])) {
    return { cmd: uv, prefix: ["run", "graphlox"] };
  }
  return null;
}

const launcher = findLauncher();
if (!launcher) {
  const pyInfo = findAnyPython();
  let msg;
  if (pyInfo && pyInfo.compatible) {
    msg = [
      `GraphLox Python package is not installed in ${pyInfo.cmd} (Python ${pyInfo.text}).`,
      "",
      "Install GraphLox (Python >= 3.12 required):",
      "  pip install graphlox",
      "  # or with uv:",
      "  uv tool install graphlox",
      "  # optional FastAPI + official MCP SDK extras:",
      '  pip install "graphlox[product]"',
      "",
      "Then verify with: graphlox doctor",
      "",
    ];
  } else if (pyInfo && !pyInfo.compatible) {
    msg = [
      `Incompatible Python version detected: ${pyInfo.cmd} is Python ${pyInfo.text}, but GraphLox requires Python >= 3.12.`,
      "",
      "1. Install Python 3.12+ (or use uv: https://docs.astral.sh/uv/)",
      "2. Create a Python 3.12+ environment and install GraphLox: pip install graphlox",
      "3. Optionally set GRAPHLOX_PYTHON=/path/to/python3.12",
      "",
    ];
  } else {
    msg = [
      "Python >= 3.12 was not found on your PATH.",
      "",
      "GraphLox requires Python >= 3.12 to run its local indexing engine and Studio API.",
      "1. Install Python 3.12+ from https://www.python.org/downloads/ (or via uv: https://docs.astral.sh/uv/)",
      "2. Install GraphLox: pip install graphlox",
      "3. Run: graphlox open",
      "",
    ];
  }
  process.stderr.write(msg.join("\n"));
  process.exit(1);
}

const args = [...launcher.prefix, ...process.argv.slice(2)];
const child = spawn(launcher.cmd, args, { stdio: "inherit", shell: false });

for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.on(sig, () => {
    if (!child.killed) child.kill(sig);
  });
}

child.on("error", (err) => {
  process.stderr.write(`Failed to start GraphLox (${launcher.cmd}): ${err.message}\n`);
  process.exit(1);
});

child.on("exit", (code, signal) => {
  if (signal) process.kill(process.pid, signal);
  process.exit(code ?? 1);
});

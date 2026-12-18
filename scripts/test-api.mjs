#!/usr/bin/env node
// Runs the backend & security test suite (pytest) with the project virtualenv.
// Cross-platform: resolves the venv python for Windows/POSIX and falls back
// to an explicit PYTHON env var or the system python.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

function findPython() {
  if (process.env.PYTHON) return process.env.PYTHON;
  const candidates = [
    join(root, ".venv-agt", "Scripts", "python.exe"),
    join(root, ".venv-agt", "bin", "python"),
    join(root, ".venv", "Scripts", "python.exe"),
    join(root, ".venv", "bin", "python"),
    "python",
  ];
  for (const c of candidates) {
    if (c === "python" || existsSync(c)) return c;
  }
  return "python";
}

const python = findPython();
const child = spawn(python, ["-m", "pytest", "-q", "backend/tests", ...process.argv.slice(2)], {
  cwd: root,
  stdio: "inherit",
  env: process.env,
});
child.on("exit", (code) => process.exit(code ?? 0));

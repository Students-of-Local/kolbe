#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic software architecture checker (kolbe-systems).

Pure Python 3 stdlib (zero third-party dependencies).
Checks source files for high-signal structural hazards:
  - Bare `except:` clauses in Python
  - Mutable default arguments (`=[]`, `={}`, `=set()`) in Python
  - Oversized functions (>120 lines warn, >250 lines fail)
  - Oversized god-files (>700 lines warn, >1400 lines fail)
  - Cyclic local imports in Python packages
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".pytest_cache"}
CODE_EXTS = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs"}


def iter_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    out: list[Path] = []
    for p in sorted(target.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in CODE_EXTS:
            out.append(p)
    return out


def check_python_ast(path: Path, text: str, rel: str) -> tuple[list[dict[str, object]], set[str]]:
    findings: list[dict[str, object]] = []
    imports: set[str] = set()
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        findings.append({
            "severity": "FAIL",
            "rule": "syntax-error",
            "file": rel,
            "line": exc.lineno or 1,
            "message": f"Python syntax error: {exc.msg}",
        })
        return findings, imports

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append({
                "severity": "FAIL",
                "rule": "bare-except",
                "file": rel,
                "line": node.lineno,
                "message": "Bare `except:` catches SystemExit/KeyboardInterrupt; catch explicit exception types.",
            })
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
            span = end_line - node.lineno + 1
            if span > 250:
                findings.append({
                    "severity": "FAIL",
                    "rule": "oversized-function",
                    "file": rel,
                    "line": node.lineno,
                    "message": f"Function `{node.name}` is {span} lines (>250); split into cohesive helpers.",
                })
            elif span > 120:
                findings.append({
                    "severity": "WARN",
                    "rule": "long-function",
                    "file": rel,
                    "line": node.lineno,
                    "message": f"Function `{node.name}` is {span} lines (>120); consider decomposing.",
                })
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append({
                        "severity": "FAIL",
                        "rule": "mutable-default",
                        "file": rel,
                        "line": node.lineno,
                        "message": f"Function `{node.name}` uses a mutable default argument; use `None` instead.",
                    })
                elif isinstance(default, ast.Call) and isinstance(default.func, ast.Name) and default.func.id in {"list", "dict", "set"}:
                    findings.append({
                        "severity": "FAIL",
                        "rule": "mutable-default",
                        "file": rel,
                        "line": node.lineno,
                        "message": f"Function `{node.name}` calls `{default.func.id}()` as a default argument; use `None`.",
                    })
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                imports.add(node.module.split(".")[0])
    return findings, imports


def find_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    cycles: list[list[str]] = []
    seen_canonical: set[tuple[str, ...]] = set()
    state: dict[str, int] = {}
    stack: list[str] = []

    def dfs(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for nxt in sorted(graph.get(node, ())):
            if nxt not in graph:
                continue
            st = state.get(nxt, 0)
            if st == 1:
                idx = stack.index(nxt)
                cyc = stack[idx:]
                rot = min(tuple(cyc[i:] + cyc[:i]) for i in range(len(cyc)))
                if rot not in seen_canonical:
                    seen_canonical.add(rot)
                    cycles.append(list(rot) + [rot[0]])
            elif st == 0:
                dfs(nxt)
        stack.pop()
        state[node] = 2

    for n in sorted(graph):
        if state.get(n, 0) == 0:
            dfs(n)
    return cycles


def audit(target: Path, max_file_lines: int = 1400, warn_file_lines: int = 700) -> dict[str, object]:
    root = target.resolve() if target.is_dir() else target.resolve().parent
    files = iter_files(target.resolve())
    findings: list[dict[str, object]] = []
    py_graph: dict[str, set[str]] = {}
    py_modules: dict[str, str] = {}

    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
        if lines > max_file_lines:
            findings.append({
                "severity": "FAIL",
                "rule": "oversized-file",
                "file": rel,
                "line": 1,
                "message": f"File has {lines} lines (>{max_file_lines}); decompose along deep module seams.",
            })
        elif lines > warn_file_lines:
            findings.append({
                "severity": "WARN",
                "rule": "large-file",
                "file": rel,
                "line": 1,
                "message": f"File has {lines} lines (>{warn_file_lines}); verify single cohesive responsibility.",
            })
        if path.suffix.lower() == ".py":
            mod = path.stem
            py_modules[mod] = rel
            py_findings, imps = check_python_ast(path, text, rel)
            findings.extend(py_findings)
            py_graph[mod] = imps - {mod}

    local_graph = {m: imps & set(py_graph) for m, imps in py_graph.items()}
    for cycle in find_cycles(local_graph):
        findings.append({
            "severity": "FAIL",
            "rule": "cyclic-import",
            "file": py_modules.get(cycle[0], cycle[0]),
            "line": 1,
            "message": f"Cyclic local Python import detected: {' -> '.join(cycle)}",
        })

    fails = [f for f in findings if f["severity"] == "FAIL"]
    warns = [f for f in findings if f["severity"] == "WARN"]
    return {
        "ok": len(fails) == 0,
        "files_checked": len(files),
        "fail_count": len(fails),
        "warn_count": len(warns),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static architecture checker (kolbe-systems).")
    parser.add_argument("target", type=Path, help="File or directory to inspect")
    parser.add_argument("--max-file-lines", type=int, default=1400)
    parser.add_argument("--warn-file-lines", type=int, default=700)
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    if not args.target.exists():
        print(f"ERROR: path not found: {args.target}", file=sys.stderr)
        return 2

    res = audit(args.target, max_file_lines=args.max_file_lines, warn_file_lines=args.warn_file_lines)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS" if res["ok"] else "FAIL"
        print(f"{status} arch_check: {res['files_checked']} files, {res['fail_count']} fail, {res['warn_count']} warn")
        for f in res["findings"]:
            print(f"  [{f['severity']}] {f['rule']} {f['file']}:{f['line']} | {f['message']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

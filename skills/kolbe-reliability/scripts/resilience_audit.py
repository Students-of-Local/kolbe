#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic reliability & resilience static auditor (kolbe-reliability).

Pure Python 3 stdlib. Detects high-impact reliability hazards:
  - Python HTTP requests (`requests.*`, `httpx.*`, `urllib.request.urlopen`) lacking `timeout=`
  - Python `subprocess.run` / `check_output` / `check_call` lacking `timeout=`
  - Pattern/port process killing (`pkill`, `killall`, `fuser -k`) instead of handle-strict PID cleanup
  - Silently swallowed exceptions (`except ...: pass` or `...` with no logging/handling)
  - JS/TS `fetch(...)` calls lacking an AbortSignal / `signal` timeout guard (warn)
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".pytest_cache"}
HTTP_CALLS = {
    ("requests", "get"), ("requests", "post"), ("requests", "put"), ("requests", "delete"),
    ("requests", "patch"), ("requests", "head"), ("requests", "options"), ("requests", "request"),
    ("httpx", "get"), ("httpx", "post"), ("httpx", "put"), ("httpx", "delete"),
    ("httpx", "patch"), ("httpx", "head"), ("httpx", "request"),
}
SUBPROC_CALLS = {
    ("subprocess", "run"), ("subprocess", "check_output"), ("subprocess", "check_call"), ("subprocess", "call"),
    ("subprocess", "Popen"),
}
JS_FETCH_RE = re.compile(r"\bfetch\s*\(([^)]{0,300})\)")
KILL_PATTERN_RE = re.compile(r"(?:^|[;&|(\s`])(?:pkill|killall)\b|(?:^|[;&|(\s`])fuser\s+[^\n;|&]*-k\b")


def _attr_pair(func: ast.AST) -> tuple[str, str] | None:
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return (func.value.id, func.attr)
    if (
        isinstance(func, ast.Attribute)
        and func.attr == "urlopen"
        and isinstance(func.value, ast.Attribute)
        and func.value.attr == "request"
    ):
        return ("urllib.request", "urlopen")
    return None


def audit_python(path: Path, rel: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        return [{
            "severity": "FAIL",
            "rule": "syntax-error",
            "file": rel,
            "line": exc.lineno or 1,
            "message": f"Syntax error: {exc.msg}",
        }]

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            pair = _attr_pair(node.func)
            kw_names = {kw.arg for kw in node.keywords if kw.arg}
            if pair in HTTP_CALLS or pair == ("urllib.request", "urlopen"):
                if "timeout" not in kw_names and not (pair == ("urllib.request", "urlopen") and len(node.args) >= 3):
                    findings.append({
                        "severity": "FAIL",
                        "rule": "missing-http-timeout",
                        "file": rel,
                        "line": node.lineno,
                        "message": f"`{pair[0]}.{pair[1]}()` called without explicit `timeout=`.",
                    })
            elif pair in SUBPROC_CALLS:
                if pair != ("subprocess", "Popen") and "timeout" not in kw_names:
                    findings.append({
                        "severity": "FAIL",
                        "rule": "missing-subprocess-timeout",
                        "file": rel,
                        "line": node.lineno,
                        "message": f"`{pair[0]}.{pair[1]}()` called without explicit `timeout=`.",
                    })
                if node.args:
                    first_arg = node.args[0]
                    cmd_str = ""
                    if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                        cmd_str = first_arg.value
                    elif isinstance(first_arg, (ast.List, ast.Tuple)):
                        parts = [
                            elt.value for elt in first_arg.elts
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                        ]
                        cmd_str = " ".join(parts)
                    if cmd_str and KILL_PATTERN_RE.search(cmd_str):
                        findings.append({
                            "severity": "FAIL",
                            "rule": "kill-by-pattern",
                            "file": rel,
                            "line": node.lineno,
                            "message": "Stop processes strictly by recorded handle or verified PID, never `pkill`/`killall`/`fuser -k`.",
                        })
        elif isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], (ast.Pass, ast.Expr)):
                is_ellipsis = (
                    isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and node.body[0].value.value is Ellipsis
                )
                if isinstance(node.body[0], ast.Pass) or is_ellipsis:
                    findings.append({
                        "severity": "WARN",
                        "rule": "swallowed-exception",
                        "file": rel,
                        "line": node.lineno,
                        "message": "Exception silently swallowed (`pass`/`...`); log, handle, or re-raise explicitly.",
                    })
    return findings


def audit_js(path: Path, rel: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for m in JS_FETCH_RE.finditer(text):
        args_blob = m.group(1)
        if "signal" not in args_blob:
            line = text.count("\n", 0, m.start()) + 1
            findings.append({
                "severity": "WARN",
                "rule": "fetch-missing-signal",
                "file": rel,
                "line": line,
                "message": "`fetch()` call has no `signal` (e.g. `AbortSignal.timeout(...)`); bound network waits.",
            })
    return findings


def audit_shell(path: Path, rel: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for idx, line in enumerate(text.splitlines(), start=1):
        code = line.split("#", 1)[0]
        if code.strip() and KILL_PATTERN_RE.search(code):
            findings.append({
                "severity": "FAIL",
                "rule": "kill-by-pattern",
                "file": rel,
                "line": idx,
                "message": "Stop processes strictly by recorded handle or verified PID, never `pkill`/`killall`/`fuser -k`.",
            })
    return findings


def audit(target: Path) -> dict[str, object]:
    root = target.resolve() if target.is_dir() else target.resolve().parent
    files = [target.resolve()] if target.is_file() else [
        p for p in sorted(target.resolve().rglob("*"))
        if p.is_file() and not any(part in SKIP_DIRS for part in p.parts)
    ]
    checked = 0
    findings: list[dict[str, object]] = []
    for p in files:
        ext = p.suffix.lower()
        rel = p.relative_to(root).as_posix()
        if ext == ".py":
            checked += 1
            findings.extend(audit_python(p, rel))
        elif ext in {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"}:
            checked += 1
            findings.extend(audit_js(p, rel))
        elif ext in {".sh", ".bash", ".zsh"}:
            checked += 1
            findings.extend(audit_shell(p, rel))

    fails = [f for f in findings if f["severity"] == "FAIL"]
    warns = [f for f in findings if f["severity"] == "WARN"]
    return {
        "ok": len(fails) == 0,
        "files_checked": checked,
        "fail_count": len(fails),
        "warn_count": len(warns),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static reliability and resilience auditor (kolbe-reliability).")
    parser.add_argument("targets", nargs="+", type=Path, help="File(s) or directory(ies) to audit")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)
    total_files = 0
    all_findings: list[dict[str, object]] = []
    for target in args.targets:
        if not target.exists():
            print(f"ERROR: path not found: {target}", file=sys.stderr)
            return 2
        part = audit(target)
        total_files += int(part["files_checked"])
        all_findings.extend(part["findings"])  # type: ignore[arg-type]
    fails = [f for f in all_findings if f["severity"] == "FAIL"]
    warns = [f for f in all_findings if f["severity"] == "WARN"]
    res = {
        "ok": len(fails) == 0,
        "files_checked": total_files,
        "fail_count": len(fails),
        "warn_count": len(warns),
        "findings": all_findings,
    }
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS" if res["ok"] else "FAIL"
        print(f"{status} resilience_audit: {res['files_checked']} files, {res['fail_count']} fail, {res['warn_count']} warn")
        for f in res["findings"]:
            print(f"  [{f['severity']}] {f['rule']} {f['file']}:{f['line']} | {f['message']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

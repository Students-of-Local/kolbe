#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic static security auditor (kolbe-security).

Pure Python 3 stdlib. Scans source repositories for high-signal CWE hazards:
  - Hardcoded private keys and cloud/GitHub/API tokens (CWE-798)
  - Command injection via `shell=True` or `os.system` (CWE-78)
  - Unsafe code execution/deserialization (`eval`, `exec`, `pickle.loads`, `yaml.load` without SafeLoader) (CWE-94/502)
  - SQL injection via formatted strings inside `.execute(...)` (CWE-89)
  - DOM XSS sinks (`innerHTML =`, `dangerouslySetInnerHTML`) (CWE-79)
  - Unpinned GitHub Actions (`uses: owner/repo@tag` without 40-char commit SHA) (CWE-829)
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".pytest_cache"}
SKIP_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".woff", ".woff2", ".mp4", ".mp3", ".wav", ".zip", ".gz"}

SECRET_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("CRITICAL", "private-key", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |PGP )?PRIVATE KEY-----")),
    ("CRITICAL", "github-token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{36}|gho_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})\b")),
    ("CRITICAL", "aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("CRITICAL", "google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
)

JS_XSS_RE = re.compile(r"\.(?:innerHTML|outerHTML)\s*=|dangerouslySetInnerHTML")
GHA_USES_RE = re.compile(r"^\s*-?\s*uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@([^\s#]+)")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SQL_KEYWORDS_RE = re.compile(r"\b(?:SELECT|INSERT|UPDATE|DELETE|DROP|ALTER)\b", re.I)


def audit_python_ast(text: str, rel: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        return findings

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        fname = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
        owner = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else ""

        if fname in {"eval", "exec"} and isinstance(func, ast.Name):
            findings.append({
                "severity": "HIGH",
                "rule": "unsafe-eval-exec",
                "file": rel,
                "line": node.lineno,
                "message": f"Call to `{fname}()` creates code-injection risk (CWE-94); use ast.literal_eval or structured parsers.",
            })
        elif owner == "os" and fname == "system":
            findings.append({
                "severity": "HIGH",
                "rule": "os-system-shell",
                "file": rel,
                "line": node.lineno,
                "message": "`os.system()` invokes a shell (CWE-78); use `subprocess.run([...], shell=False, timeout=...)`.",
            })
        elif owner == "subprocess" and any(
            kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
            for kw in node.keywords
        ):
            findings.append({
                "severity": "HIGH",
                "rule": "subprocess-shell-true",
                "file": rel,
                "line": node.lineno,
                "message": "`subprocess` called with `shell=True` (CWE-78); pass an explicit argv list with `shell=False`.",
            })
        elif owner == "pickle" and fname in {"load", "loads"}:
            findings.append({
                "severity": "HIGH",
                "rule": "unsafe-pickle",
                "file": rel,
                "line": node.lineno,
                "message": f"`pickle.{fname}()` allows arbitrary code execution on untrusted bytes (CWE-502); use JSON.",
            })
        elif owner == "yaml" and fname == "load":
            has_safe_loader = any(
                kw.arg == "Loader" and isinstance(kw.value, (ast.Name, ast.Attribute))
                and ("Safe" in (kw.value.id if isinstance(kw.value, ast.Name) else kw.value.attr))
                for kw in node.keywords
            )
            if not has_safe_loader:
                findings.append({
                    "severity": "HIGH",
                    "rule": "unsafe-yaml-load",
                    "file": rel,
                    "line": node.lineno,
                    "message": "`yaml.load()` without SafeLoader allows arbitrary object execution (CWE-502); use `yaml.safe_load()`.",
                })
        elif fname == "execute" and node.args:
            arg0 = node.args[0]
            if isinstance(arg0, ast.JoinedStr):
                findings.append({
                    "severity": "CRITICAL",
                    "rule": "sql-injection-fstring",
                    "file": rel,
                    "line": node.lineno,
                    "message": "SQL `.execute()` uses an f-string (CWE-89); pass bound query parameters instead.",
                })
            elif isinstance(arg0, ast.BinOp) and isinstance(arg0.op, (ast.Add, ast.Mod)):
                if isinstance(arg0.left, ast.Constant) and isinstance(arg0.left.value, str) and SQL_KEYWORDS_RE.search(arg0.left.value):
                    findings.append({
                        "severity": "CRITICAL",
                        "rule": "sql-injection-concat",
                        "file": rel,
                        "line": node.lineno,
                        "message": "SQL `.execute()` concatenates or interpolates strings (CWE-89); use parameterized placeholders.",
                    })
    return findings


def audit(target: Path) -> dict[str, object]:
    root = target.resolve() if target.is_dir() else target.resolve().parent
    files = [target.resolve()] if target.is_file() else [
        p for p in sorted(target.resolve().rglob("*"))
        if p.is_file() and not any(part in SKIP_DIRS for part in p.parts) and p.suffix.lower() not in SKIP_EXTS
    ]
    findings: list[dict[str, object]] = []
    checked = 0

    for p in files:
        rel = p.relative_to(root).as_posix()
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:4096]:
            continue
        checked += 1
        text = raw.decode("utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            for sev, rule, pat in SECRET_RULES:
                if pat.search(line):
                    findings.append({
                        "severity": sev,
                        "rule": rule,
                        "file": rel,
                        "line": lineno,
                        "message": f"Hardcoded secret pattern `{rule}` detected (CWE-798).",
                    })
            if p.suffix.lower() in {".js", ".mjs", ".ts", ".tsx", ".jsx"} and JS_XSS_RE.search(line):
                findings.append({
                    "severity": "MEDIUM",
                    "rule": "dom-xss-sink",
                    "file": rel,
                    "line": lineno,
                    "message": "HTML injection sink (`innerHTML`/`dangerouslySetInnerHTML`); prefer `textContent` or sanitized DOM nodes.",
                })
            if rel.startswith(".github/workflows/") and p.suffix.lower() in {".yml", ".yaml"}:
                m = GHA_USES_RE.match(line)
                if m and not SHA40_RE.match(m.group(2)):
                    findings.append({
                        "severity": "MEDIUM",
                        "rule": "unpinned-github-action",
                        "file": rel,
                        "line": lineno,
                        "message": f"GitHub Action `{m.group(1)}@{m.group(2)}` is not pinned to a 40-char commit SHA (CWE-829).",
                    })
        if p.suffix.lower() == ".py":
            findings.extend(audit_python_ast(text, rel))

    blocking = [f for f in findings if f["severity"] in {"CRITICAL", "HIGH"}]
    return {
        "ok": len(blocking) == 0,
        "files_checked": checked,
        "blocking_count": len(blocking),
        "total_findings": len(findings),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static security auditor (kolbe-security).")
    parser.add_argument("target", type=Path, help="File or directory to audit")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)
    if not args.target.exists():
        print(f"ERROR: path not found: {args.target}", file=sys.stderr)
        return 2
    res = audit(args.target)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS" if res["ok"] else "FAIL"
        print(f"{status} security_audit: {res['files_checked']} files, {res['blocking_count']} critical/high, {res['total_findings']} total")
        for f in res["findings"]:
            print(f"  [{f['severity']}] {f['rule']} {f['file']}:{f['line']} | {f['message']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

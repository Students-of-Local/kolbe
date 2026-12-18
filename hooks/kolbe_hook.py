#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Kolbe agent enforcement hook (PostToolUse + standalone CLI).

Runs deterministic Kolbe checkers automatically on written code and web files:
  - .html / .css -> kolbe-web/scripts/check_design.py --html
  - .py / .js / .mjs / .ts / .tsx -> security_audit.py + resilience_audit.py
Standalone CLI:
  python3 -B hooks/kolbe_hook.py --check <path>
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_DESIGN = ROOT / "skills" / "kolbe-web" / "scripts" / "check_design.py"
NATIVE_AUDIT = ROOT / "skills" / "kolbe-native" / "scripts" / "native_audit.py"
SECURITY_AUDIT = ROOT / "skills" / "kolbe-security" / "scripts" / "security_audit.py"
RESILIENCE_AUDIT = ROOT / "skills" / "kolbe-reliability" / "scripts" / "resilience_audit.py"


def inspect_file(path: Path) -> list[str]:
    if not path.is_file() or path.is_symlink():
        return []
    ext = path.suffix.lower()
    errors: list[str] = []
    if ext in {".html", ".htm"} and CHECK_DESIGN.is_file():
        res = subprocess.run(
            [sys.executable, "-B", str(CHECK_DESIGN), "--html", str(path)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if res.returncode != 0:
            errors.append(f"[Kolbe web-check] {path.name}:\n{(res.stdout + res.stderr).strip()}")
    if (ext in {".rs", ".swift", ".kt"} or path.name == "Cargo.toml") and NATIVE_AUDIT.is_file():
        res = subprocess.run(
            [sys.executable, "-B", str(NATIVE_AUDIT), str(path)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if res.returncode != 0:
            errors.append(f"[Kolbe native-check] {path.name}:\n{(res.stdout + res.stderr).strip()}")
    if ext in {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".yml", ".yaml"}:
        for label, script in (("security", SECURITY_AUDIT), ("resilience", RESILIENCE_AUDIT)):
            if not script.is_file():
                continue
            res = subprocess.run(
                [sys.executable, "-B", str(script), str(path)],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if res.returncode != 0:
                errors.append(f"[Kolbe {label}-check] {path.name}:\n{(res.stdout + res.stderr).strip()}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kolbe deterministic enforcement hook.")
    parser.add_argument("--check", type=Path, help="Standalone file check")
    args = parser.parse_args(argv)

    if args.check:
        errs = inspect_file(args.check)
        if errs:
            print("\n".join(errs), file=sys.stderr)
            return 1
        print(f"OK kolbe_hook: {args.check}")
        return 0

    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0
    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("path") or ""
    if not file_path:
        return 0
    errs = inspect_file(Path(file_path))
    if errs:
        print(json.dumps({"hookSpecificOutput": {"additionalContext": "\n\n".join(errs)}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

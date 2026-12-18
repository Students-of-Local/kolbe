#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic static native-app audit checker for kolbe-native (pure Python 3 stdlib).

Flags:
  - FAIL: Electron / Tauri / NW.js / Capacitor / Cordova web-wrapper dependencies
          in greenfield projects (downgraded to WARN only with --allow-legacy-shell)
  - FAIL: Unpinned anomalyco/rune git dependencies in Cargo.toml (missing rev = "...")
  - FAIL: Synchronous blocking file/network I/O or sleep inside UI render/view/draw/body blocks
  - WARN: Scattered raw hex color literals outside theme/tokens modules when a theme module exists

Usage:
  python3 native_audit.py <file_or_dir> [--allow-legacy-shell] [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SKIP_DIRS = {
    ".git",
    "node_modules",
    "target",
    "build",
    "dist",
    ".build",
    "DerivedData",
    "__pycache__",
    ".venv",
    "venv",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
}

WEB_WRAPPER_NPM_PKGS = {
    "electron",
    "electron-builder",
    "electron-forge",
    "@electron-forge/cli",
    "@electron-forge/core",
    "@tauri-apps/api",
    "@tauri-apps/cli",
    "nw",
    "nwjs",
    "@capacitor/core",
    "@capacitor/cli",
    "cordova",
}

WEB_WRAPPER_CARGO_CRATES = (
    "tauri",
    "tauri-build",
    "wry",
)

THEME_NAME_RE = re.compile(r"(?:theme|tokens?|palette|colors?)", re.IGNORECASE)

UI_FUNC_RE = {
    ".rs": re.compile(r"\bfn\s+(?:view|render|paint|draw|layout|build_ui|ui)\s*(?:<[^>]*>)?\s*\("),
    ".swift": re.compile(r"\bvar\s+body\s*:\s*some\s+(?:View|Scene)\b|\bfunc\s+(?:draw|layoutSubviews)\s*\("),
    ".kt": re.compile(r"@Composable\b|\boverride\s+fun\s+onDraw\s*\("),
}

BLOCKING_CALL_RE = {
    ".rs": re.compile(
        r"\b(?:std::fs::(?:read|read_to_string|write|metadata|read_dir)|"
        r"fs::(?:read|read_to_string|write)|"
        r"File::(?:open|create)|"
        r"(?:std::)?thread::sleep|"
        r"reqwest::blocking)\b"
    ),
    ".swift": re.compile(
        r"\b(?:Data\s*\(\s*contentsOf:|"
        r"String\s*\(\s*contentsOf:|"
        r"Thread\.sleep\s*\(|"
        r"FileManager\.default\.contents\s*\()"
    ),
    ".kt": re.compile(
        r"\b(?:Thread\.sleep\s*\(|"
        r"File\s*\([^)]*\)\.(?:readText|readBytes|writeText)\s*\(|"
        r"URL\s*\([^)]*\)\.readText\s*\()"
    ),
}

RAW_HEX_COLOR_RE = re.compile(
    r"(?:Color(?:::|\s*\()|rgb\s*\(|rgba\s*\(|hex\s*\()\s*(?:0x[0-9a-fA-F]{6,8}|[\"']#[0-9a-fA-F]{6,8}[\"'])"
)

RUNE_GIT_RE = re.compile(r"github\.com/anomalyco/rune(?:\.git)?", re.IGNORECASE)
REV_PIN_RE = re.compile(r'\brev\s*=\s*"[0-9a-fA-F]{7,40}"')


def collect_files(target: Path) -> list[Path]:
    if target.is_file():
        return [] if target.is_symlink() else [target]
    found: list[Path] = []
    for p in sorted(target.rglob("*")):
        if p.is_symlink() or not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        found.append(p)
    return found


def check_package_json(path: Path, rel: str, allow_legacy_shell: bool) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except json.JSONDecodeError:
        return findings
    if not isinstance(data, dict):
        return findings
    sev = "WARN" if allow_legacy_shell else "FAIL"
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        deps = data.get(section)
        if not isinstance(deps, dict):
            continue
        for pkg in sorted(deps):
            low = pkg.lower()
            if low in WEB_WRAPPER_NPM_PKGS or low.startswith("@electron-forge/") or low.startswith("@tauri-apps/"):
                findings.append({
                    "severity": sev,
                    "rule": "web-wrapper-dependency",
                    "file": rel,
                    "line": 1,
                    "message": (
                        f"Web-in-shell dependency '{pkg}' in {section}. "
                        "Build new desktop/mobile apps fully native (Rune, GPUI, SwiftUI, WinUI 3, GTK4, Compose)."
                    ),
                })
    return findings


def check_cargo_toml(path: Path, rel: str, allow_legacy_shell: bool) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    sev = "WARN" if allow_legacy_shell else "FAIL"

    # Track table headers for multi-line dependency tables like [dependencies.rune]
    current_table = ""
    table_start_line = 1
    table_buf: list[str] = []

    def flush_table() -> None:
        if not table_buf:
            return
        block = "\n".join(table_buf)
        if RUNE_GIT_RE.search(block) and not REV_PIN_RE.search(block):
            findings.append({
                "severity": "FAIL",
                "rule": "unpinned-rune-git-dep",
                "file": rel,
                "line": table_start_line,
                "message": (
                    f"Cargo table {current_table} references anomalyco/rune without an explicit rev = \"<sha>\" pin."
                ),
            })

    for lineno, raw in enumerate(lines, start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("["):
            flush_table()
            current_table = line
            table_start_line = lineno
            table_buf = []
            continue

        # Inline dependency check for web-wrapper crates
        if "dependencies" in current_table.lower():
            m = re.match(r"^([A-Za-z0-9_-]+)\s*=", line)
            if m and m.group(1).lower() in WEB_WRAPPER_CARGO_CRATES:
                findings.append({
                    "severity": sev,
                    "rule": "web-wrapper-dependency",
                    "file": rel,
                    "line": lineno,
                    "message": (
                        f"WebView shell crate '{m.group(1)}' found in {current_table}. "
                        "Use native GPU/OS toolkits (Rune, GPUI, SwiftUI, WinUI 3, GTK4) for greenfield apps."
                    ),
                })

        # Inline git dep on anomalyco/rune
        if RUNE_GIT_RE.search(line):
            if "{" in line and "}" in line:
                if not REV_PIN_RE.search(line):
                    findings.append({
                        "severity": "FAIL",
                        "rule": "unpinned-rune-git-dep",
                        "file": rel,
                        "line": lineno,
                        "message": "Inline anomalyco/rune git dependency is missing an explicit rev = \"<sha>\" pin.",
                    })
            else:
                table_buf.append(line)
        elif table_buf or current_table.startswith("[dependencies.") or current_table.startswith("[patch."):
            table_buf.append(line)

    flush_table()
    return findings


def check_ui_source(path: Path, rel: str, has_theme_module: bool) -> list[dict[str, Any]]:
    ext = path.suffix.lower()
    func_re = UI_FUNC_RE.get(ext)
    blocking_re = BLOCKING_CALL_RE.get(ext)
    if func_re is None or blocking_re is None:
        return []

    findings: list[dict[str, Any]] = []
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()

    in_ui_block = False
    pending_open_brace = False
    brace_depth = 0
    raw_color_hits: list[int] = []
    is_theme_file = bool(THEME_NAME_RE.search(rel))

    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue

        code = re.sub(r"//.*$", "", raw)

        if not in_ui_block and func_re.search(code):
            opens = code.count("{")
            closes = code.count("}")
            if opens > 0:
                in_ui_block = True
                brace_depth = opens - closes
                if brace_depth <= 0:
                    in_ui_block = False
                    brace_depth = 0
            else:
                pending_open_brace = True
        elif pending_open_brace:
            opens = code.count("{")
            closes = code.count("}")
            if opens > 0:
                pending_open_brace = False
                in_ui_block = True
                brace_depth = opens - closes
                if brace_depth <= 0:
                    in_ui_block = False
                    brace_depth = 0
        elif in_ui_block:
            if blocking_re.search(code):
                findings.append({
                    "severity": "FAIL",
                    "rule": "ui-thread-blocking-io",
                    "file": rel,
                    "line": lineno,
                    "message": (
                        "Synchronous blocking I/O or sleep detected inside UI render/view path. "
                        "Move I/O to an async task or post-first-frame on_ready worker."
                    ),
                })
            brace_depth += code.count("{") - code.count("}")
            if brace_depth <= 0:
                in_ui_block = False
                brace_depth = 0

        if has_theme_module and not is_theme_file and RAW_HEX_COLOR_RE.search(code):
            raw_color_hits.append(lineno)

    if len(raw_color_hits) >= 3:
        findings.append({
            "severity": "WARN",
            "rule": "scattered-raw-colors",
            "file": rel,
            "line": raw_color_hits[0],
            "message": (
                f"{len(raw_color_hits)} raw hex color literals outside theme/tokens module; "
                "route colors through central design tokens."
            ),
        })

    return findings


def audit(target: Path, *, allow_legacy_shell: bool = False) -> dict[str, Any]:
    files = collect_files(target)
    base = target.parent if target.is_file() else target
    rels = [(p, p.relative_to(base).as_posix()) for p in files]
    has_theme_module = any(
        p.suffix.lower() in {".rs", ".swift", ".kt"} and THEME_NAME_RE.search(rel)
        for p, rel in rels
    )

    findings: list[dict[str, Any]] = []
    checked = 0
    for path, rel in rels:
        name = path.name
        ext = path.suffix.lower()
        if name == "package.json":
            checked += 1
            findings.extend(check_package_json(path, rel, allow_legacy_shell))
        elif name == "Cargo.toml":
            checked += 1
            findings.extend(check_cargo_toml(path, rel, allow_legacy_shell))
        elif ext in UI_FUNC_RE:
            checked += 1
            findings.extend(check_ui_source(path, rel, has_theme_module))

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
    parser = argparse.ArgumentParser(description="Static native-app audit checker (kolbe-native).")
    parser.add_argument("target", type=Path, help="File or directory to inspect")
    parser.add_argument(
        "--allow-legacy-shell",
        action="store_true",
        help="Downgrade web-wrapper-dependency to WARN for existing legacy Electron/Tauri repos only",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    if not args.target.exists():
        print(f"ERROR: path not found: {args.target}", file=sys.stderr)
        return 2

    res = audit(args.target, allow_legacy_shell=args.allow_legacy_shell)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS" if res["ok"] else "FAIL"
        print(f"{status} native_audit: {res['files_checked']} files, {res['fail_count']} fail, {res['warn_count']} warn")
        for f in res["findings"]:
            print(f"  [{f['severity']}] {f['rule']} {f['file']}:{f['line']} | {f['message']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

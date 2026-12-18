#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deterministic static native-app audit checker for kolbe-native (pure Python 3 stdlib).

Flags:
  - FAIL: Electron / Tauri / NW.js / Capacitor / Cordova web-wrapper dependencies
          in greenfield projects (downgraded to WARN only with --allow-legacy-shell)
  - FAIL: Unpinned anomalyco/rune git dependencies in Cargo.toml (missing rev = "<sha>")
  - FAIL: Malformed package.json or Cargo.toml manifests (fail closed)
  - FAIL: Synchronous blocking file/network I/O or sleep inside UI render/view/draw/body blocks
  - WARN: Scattered raw hex color literals outside theme/tokens modules when a theme module exists

Usage:
  python3 native_audit.py <file_or_dir> [--allow-legacy-shell] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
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

WEB_WRAPPER_CARGO_CRATES = {
    "tauri",
    "tauri-build",
    "wry",
}

THEME_NAME_RE = re.compile(r"(?:theme|tokens?|palette|colors?)", re.IGNORECASE)

UI_FUNC_RE = {
    ".rs": re.compile(r"\bfn\s+(?:view|render|paint|draw|layout|build_ui|ui)\s*(?:<[^>]*>)?\s*\("),
    ".swift": re.compile(r"\bvar\s+body\s*:\s*some\s+(?:View|Scene)\b|\bfunc\s+(?:draw|layoutSubviews)\s*\("),
    ".kt": re.compile(r"^\s*@Composable\b|\boverride\s+fun\s+onDraw\s*\("),
}

BLOCKING_CALL_RE = {
    ".rs": re.compile(
        r"(?:\bstd::fs::(?:read|read_to_string|write|metadata|read_dir|File::(?:open|create))\b|"
        r"(?<![:\w])fs::(?:read|read_to_string|write)\b|"
        r"(?<![:\w])File::(?:open|create)\b|"
        r"(?:\bstd::|(?<![:\w]))thread::sleep\b|"
        r"\breqwest::blocking\b)"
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

RUNE_GIT_RE = re.compile(r"github\.com[:/]anomalyco/rune(?:\.git)?(?:/|$)", re.IGNORECASE)
REV_HEX_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")


def collect_files(target: Path) -> list[Path]:
    if target.is_file():
        return [] if target.is_symlink() else [target]
    found: list[Path] = []
    for root, dirs, files in os.walk(target, followlinks=False):
        dirs[:] = [d for d in sorted(dirs) if d not in SKIP_DIRS]
        root_path = Path(root)
        for fname in sorted(files):
            p = root_path / fname
            if not p.is_symlink() and p.is_file():
                found.append(p)
    return found


def check_package_json(path: Path, rel: str, allow_legacy_shell: bool) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except json.JSONDecodeError as exc:
        return [{
            "severity": "FAIL",
            "rule": "manifest-parse-error",
            "file": rel,
            "line": exc.lineno,
            "message": f"Malformed package.json cannot be audited: {exc.msg}",
        }]
    if not isinstance(data, dict):
        return [{
            "severity": "FAIL",
            "rule": "manifest-parse-error",
            "file": rel,
            "line": 1,
            "message": "Malformed package.json root: expected a JSON object.",
        }]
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


def _iter_cargo_dep_tables(data: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    tables: list[tuple[str, dict[str, Any]]] = []
    for key in ("dependencies", "dev-dependencies", "build-dependencies"):
        tbl = data.get(key)
        if isinstance(tbl, dict):
            tables.append((key, tbl))
    ws = data.get("workspace")
    if isinstance(ws, dict) and isinstance(ws.get("dependencies"), dict):
        tables.append(("workspace.dependencies", ws["dependencies"]))
    targets = data.get("target")
    if isinstance(targets, dict):
        for cfg, tval in targets.items():
            if not isinstance(tval, dict):
                continue
            for key in ("dependencies", "dev-dependencies", "build-dependencies"):
                tbl = tval.get(key)
                if isinstance(tbl, dict):
                    tables.append((f"target.{cfg}.{key}", tbl))
    patch = data.get("patch")
    if isinstance(patch, dict):
        for source, pval in patch.items():
            if isinstance(pval, dict):
                tables.append((f"patch.{source}", pval))
    return tables


def _find_line(lines: list[str], needle: str) -> int:
    for idx, line in enumerate(lines, start=1):
        if needle in line:
            return idx
    return 1


def check_cargo_toml(path: Path, rel: str, allow_legacy_shell: bool) -> list[dict[str, Any]]:
    raw_text = path.read_text(encoding="utf-8", errors="ignore")
    try:
        data = tomllib.loads(raw_text)
    except tomllib.TOMLDecodeError as exc:
        return [{
            "severity": "FAIL",
            "rule": "manifest-parse-error",
            "file": rel,
            "line": 1,
            "message": f"Malformed Cargo.toml cannot be audited: {exc}",
        }]

    lines = raw_text.splitlines()
    findings: list[dict[str, Any]] = []
    sev = "WARN" if allow_legacy_shell else "FAIL"

    for table_name, deps in _iter_cargo_dep_tables(data):
        for dep_key, spec in sorted(deps.items()):
            candidates = {dep_key.lower()}
            if isinstance(spec, dict) and isinstance(spec.get("package"), str):
                candidates.add(spec["package"].lower())
            matched_wrappers = sorted(candidates & WEB_WRAPPER_CARGO_CRATES)
            if matched_wrappers:
                findings.append({
                    "severity": sev,
                    "rule": "web-wrapper-dependency",
                    "file": rel,
                    "line": _find_line(lines, matched_wrappers[0]),
                    "message": (
                        f"WebView shell crate '{matched_wrappers[0]}' found in [{table_name}] (entry '{dep_key}'). "
                        "Use native GPU/OS toolkits (Rune, GPUI, SwiftUI, WinUI 3, GTK4) for greenfield apps."
                    ),
                })

            if isinstance(spec, dict) and isinstance(spec.get("git"), str) and RUNE_GIT_RE.search(spec["git"]):
                rev = spec.get("rev")
                if not (isinstance(rev, str) and REV_HEX_RE.fullmatch(rev)):
                    findings.append({
                        "severity": "FAIL",
                        "rule": "unpinned-rune-git-dep",
                        "file": rel,
                        "line": _find_line(lines, dep_key),
                        "message": (
                            f"Dependency '{dep_key}' in [{table_name}] references anomalyco/rune "
                            'without an explicit hex rev = "<sha>" pin.'
                        ),
                    })

    return findings


def lex_source(text: str, ext: str) -> tuple[list[str], list[str]]:
    """Return (no_comments_lines, structural_lines) preserving line numbers.

    no_comments_lines replaces comments with spaces while keeping string literals intact.
    structural_lines also empties string literal interiors so '//', '{', '}', ';', '(', ')'
    inside strings never affect brace/signature tracking.
    """
    no_comments: list[str] = []
    structural: list[str] = []
    i = 0
    n = len(text)
    block_depth = 0

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if block_depth > 0:
            if ch == "\n":
                no_comments.append("\n")
                structural.append("\n")
                i += 1
            elif ch == "/" and nxt == "*" and ext in {".rs", ".swift"}:
                block_depth += 1
                no_comments.append("  ")
                structural.append("  ")
                i += 2
            elif ch == "*" and nxt == "/":
                block_depth -= 1
                no_comments.append("  ")
                structural.append("  ")
                i += 2
            else:
                no_comments.append(" ")
                structural.append(" ")
                i += 1
            continue

        # Line comment
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                no_comments.append(" ")
                structural.append(" ")
                i += 1
            continue

        # Block comment start
        if ch == "/" and nxt == "*":
            block_depth = 1
            no_comments.append("  ")
            structural.append("  ")
            i += 2
            continue

        # Rust raw string r#"..."#
        if ext == ".rs" and ch == "r" and (nxt == "#" or nxt == '"'):
            j = i + 1
            hashes = 0
            while j < n and text[j] == "#":
                hashes += 1
                j += 1
            if j < n and text[j] == '"':
                no_comments.append(text[i : j + 1])
                structural.append('"')
                i = j + 1
                end_seq = '"' + ("#" * hashes)
                while i < n:
                    if text.startswith(end_seq, i):
                        no_comments.append(end_seq)
                        structural.append('"')
                        i += len(end_seq)
                        break
                    c = text[i]
                    no_comments.append(c)
                    structural.append("\n" if c == "\n" else " ")
                    i += 1
                continue

        # Rust/Kotlin single-quoted character literals ('"', '}', '\'', '\\', '\u{...}')
        # without touching Rust lifetimes ('a, 'static).
        if ext in {".rs", ".kt"} and ch == "'":
            if i + 2 < n and text[i + 1] != "\\" and text[i + 1] != "\n" and text[i + 2] == "'":
                lit = text[i : i + 3]
                no_comments.append(lit)
                structural.append("' '")
                i += 3
                continue
            if i + 3 < n and text[i + 1] == "\\":
                j = i + 2
                if j < n and text[j] == "u" and j + 1 < n and text[j + 1] == "{":
                    end_brace = text.find("}", j + 2)
                    if end_brace != -1 and end_brace + 1 < n and text[end_brace + 1] == "'":
                        lit = text[i : end_brace + 2]
                        no_comments.append(lit)
                        structural.append(" " * len(lit))
                        i = end_brace + 2
                        continue
                elif j + 1 < n and text[j + 1] == "'":
                    lit = text[i : j + 2]
                    no_comments.append(lit)
                    structural.append(" " * len(lit))
                    i = j + 2
                    continue
                elif j + 3 < n and text[j] in {"x", "u"} and text[j + 3] == "'":
                    lit = text[i : j + 4]
                    no_comments.append(lit)
                    structural.append(" " * len(lit))
                    i = j + 4
                    continue

        # Double-quoted string literal (including """ triple-quoted in Swift/Kotlin)
        if ch == '"':
            if text.startswith('"""', i):
                no_comments.append('"""')
                structural.append('"')
                i += 3
                while i < n:
                    if text.startswith('"""', i):
                        no_comments.append('"""')
                        structural.append('"')
                        i += 3
                        break
                    c = text[i]
                    no_comments.append(c)
                    structural.append("\n" if c == "\n" else " ")
                    i += 1
                continue
            no_comments.append('"')
            structural.append('"')
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    esc_next = text[i + 1]
                    no_comments.append(text[i : i + 2])
                    structural.append(" \n" if esc_next == "\n" else "  ")
                    i += 2
                    continue
                if c == '"':
                    no_comments.append('"')
                    structural.append('"')
                    i += 1
                    break
                no_comments.append(c)
                structural.append("\n" if c == "\n" else " ")
                i += 1
            continue

        no_comments.append(ch)
        structural.append(ch)
        i += 1

    return "".join(no_comments).splitlines(), "".join(structural).splitlines()


def check_ui_source(path: Path, rel: str, has_theme_module: bool) -> list[dict[str, Any]]:
    ext = path.suffix.lower()
    func_re = UI_FUNC_RE.get(ext)
    blocking_re = BLOCKING_CALL_RE.get(ext)
    if func_re is None or blocking_re is None:
        return []

    raw_text = path.read_text(encoding="utf-8", errors="ignore")
    no_comments_lines, structural_lines = lex_source(raw_text, ext)

    findings: list[dict[str, Any]] = []
    state = "outside"  # "outside" | "sig" | "body"
    paren_depth = 0
    brace_depth = 0
    raw_color_hits: list[int] = []
    is_theme_file = bool(THEME_NAME_RE.search(rel))

    for lineno, (nc_line, st_line) in enumerate(zip(no_comments_lines, structural_lines), start=1):
        if has_theme_module and not is_theme_file and RAW_HEX_COLOR_RE.search(nc_line):
            raw_color_hits.append(lineno)

        pos = 0
        line_len = len(st_line)
        body_segments: list[str] = []

        while pos < line_len:
            if state == "outside":
                m = func_re.search(st_line, pos)
                if not m:
                    break
                state = "sig"
                paren_depth = 0
                # Include any '(' already consumed by func_re
                matched_text = m.group(0)
                paren_depth += matched_text.count("(") - matched_text.count(")")
                pos = m.end()
                continue

            if state == "sig":
                ch = st_line[pos]
                if ch == "(":
                    paren_depth += 1
                elif ch == ")":
                    paren_depth = max(0, paren_depth - 1)
                elif ch == ";" and paren_depth == 0:
                    # Trait/interface declaration with no body
                    state = "outside"
                elif ext == ".kt" and ch == "=" and paren_depth == 0:
                    # Kotlin single-expression function (`@Composable fun Foo() = ...`):
                    # audit the expression on this line and exit signature mode.
                    body_segments.append(st_line[pos + 1 :])
                    state = "outside"
                    pos = line_len
                    continue
                elif ch == "{" and paren_depth == 0:
                    state = "body"
                    brace_depth = 1
                pos += 1
                continue

            # state == "body"
            seg_start = pos
            while pos < line_len and brace_depth > 0:
                ch = st_line[pos]
                if ch == "{":
                    brace_depth += 1
                elif ch == "}":
                    brace_depth -= 1
                pos += 1
            body_segments.append(st_line[seg_start:pos])
            if brace_depth <= 0:
                state = "outside"
                brace_depth = 0

        for seg in body_segments:
            if blocking_re.search(seg):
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
                break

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

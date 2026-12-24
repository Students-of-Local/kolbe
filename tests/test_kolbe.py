# SPDX-License-Identifier: MIT
"""Comprehensive contract and behavioral tests for Students-of-Local/kolbe."""

from __future__ import annotations

import json
import pathlib
import re
import runpy
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run_py(script: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


class KolbeSuiteTests(unittest.TestCase):
    def test_local_router_targets_are_runnable_from_root(self):
        routes = (ROOT / "SKILL.md").read_text().split("## 2.", 1)[0]
        links = re.findall(r"\[kolbe-[^\]]+\]\(([^)]+)\)", routes)
        checks = re.findall(r"python3 (\S+\.py)", routes)
        self.assertGreaterEqual(len(links), 7)
        self.assertGreaterEqual(len(checks), len(links))
        for path in links + checks:
            self.assertTrue((ROOT / path).resolve().is_relative_to(ROOT / "skills"), path)
            self.assertTrue((ROOT / path).is_file(), path)

    def test_manifests_and_skills_present(self):
        expected_skills = [
            "kolbe",
            "kolbe-native",
            "kolbe-web",
            "kolbe-systems",
            "kolbe-perf",
            "kolbe-reliability",
            "kolbe-security",
            "kolbe-ai-ml",
        ]
        for name in expected_skills:
            skill_md = ROOT / "skills" / name / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing {skill_md}")
            text = skill_md.read_text(encoding="utf-8")
            self.assertIn(f"name: {name}", text)

        plugin_toml = tomllib.loads((ROOT / "plugin.toml").read_text(encoding="utf-8"))
        self.assertEqual(plugin_toml["id"], "kolbe")
        for cmd in plugin_toml["commands"]:
            self.assertIn(cmd["skill"], expected_skills)

        for rel in (
            ".claude-plugin/plugin.json",
            ".claude-plugin/marketplace.json",
            ".codex-plugin/plugin.json",
            ".cursor-plugin/plugin.json",
            "hooks/hooks.json",
        ):
            data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)

        # Ensure hooks.json has no unsafe CWD fallback (:-.)
        hooks_txt = (ROOT / "hooks/hooks.json").read_text(encoding="utf-8")
        self.assertNotIn(":-.", hooks_txt)

    def test_markdown_hygiene_no_dashes_no_lfm_crutches(self):
        for md in sorted(ROOT.rglob("*.md")):
            text = md.read_text(encoding="utf-8")
            rel = md.relative_to(ROOT).as_posix()
            self.assertNotIn("\u2014", text, f"Em dash found in {rel}")
            self.assertNotIn("\u2013", text, f"En dash found in {rel}")
            # Model floor is DeepSeek-V4.1-Flash-1214; LFM should only appear when redirecting to project-90-public.
            for line in text.splitlines():
                if re.search(r"\bLFM\d", line, re.I) and "project-90" not in line.lower():
                    self.fail(f"Unexpected LFM model targeting in {rel}: {line}")

    def test_brand_logo_passes_check_design(self):
        checker = ROOT / "skills/kolbe-web/scripts/check_design.py"
        logo = ROOT / "brand/logo.svg"
        res = run_py(checker, "--logo", str(logo), "--surface", "#FFFFFF", "--json")
        self.assertEqual(res.returncode, 0, f"logo check failed: {res.stdout}\n{res.stderr}")
        payload = json.loads(res.stdout)
        self.assertTrue(payload.get("ok"), payload)

    def test_kolbe_web_templates_pass_html_floor(self):
        checker = ROOT / "skills/kolbe-web/scripts/check_design.py"
        templates_dir = ROOT / "skills/kolbe-web/templates"
        templates = sorted(p for p in templates_dir.iterdir() if p.is_dir())
        self.assertEqual(len(templates), 8)
        for tpl in templates:
            res = run_py(checker, "--html", str(tpl))
            self.assertEqual(res.returncode, 0, f"Template {tpl.name} failed --html: {res.stdout}\n{res.stderr}")

    def test_arch_check_passes_clean_and_flags_hazards(self):
        checker = ROOT / "skills/kolbe-systems/scripts/arch_check.py"
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            good = tdir / "clean.py"
            good.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
            ok_res = run_py(checker, str(good), "--json")
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout)

            bad = tdir / "bad.py"
            bad.write_text(
                "def broken(items=[]):\n"
                "    try:\n"
                "        items.append(1)\n"
                "    except:\n"
                "        return []\n"
                "    return items\n",
                encoding="utf-8",
            )
            bad_res = run_py(checker, str(bad), "--json")
            self.assertEqual(bad_res.returncode, 1)
            data = json.loads(bad_res.stdout)
            rules = {f["rule"] for f in data["findings"]}
            self.assertIn("bare-except", rules)
            self.assertIn("mutable-default", rules)

    def test_bench_gate_promotes_speedup_and_rejects_regression(self):
        checker = ROOT / "skills/kolbe-perf/scripts/bench_gate.py"
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            fast = tdir / "fast.json"
            fast.write_text(json.dumps({
                "baseline_ms": [100.0, 102.0, 99.0, 101.0, 100.5],
                "candidate_ms": [60.0, 61.0, 59.5, 60.5, 61.5],
            }), encoding="utf-8")
            ok_res = run_py(checker, "--input", str(fast), "--min-speedup-pct", "20", "--json")
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout)
            self.assertEqual(json.loads(ok_res.stdout)["verdict"], "PROMOTE")

            slow = tdir / "slow.json"
            slow.write_text(json.dumps({
                "baseline_ms": [100.0, 101.0, 99.0, 100.5, 100.0],
                "candidate_ms": [115.0, 118.0, 114.0, 116.0, 117.0],
            }), encoding="utf-8")
            bad_res = run_py(checker, "--input", str(slow), "--max-regression-pct", "2.0", "--json")
            self.assertEqual(bad_res.returncode, 1)
            self.assertEqual(json.loads(bad_res.stdout)["verdict"], "REJECT")

    def test_bench_gate_enforces_byte_exact_parity_before_timing(self):
        checker = ROOT / "skills/kolbe-perf/scripts/bench_gate.py"
        py = sys.executable
        same_res = run_py(
            checker,
            "--baseline", f'{py} -c "print(1); print(2)"',
            "--candidate", f'{py} -c "print(1); print(2)"',
            "--runs", "3",
            "--warmup", "1",
            "--check-parity",
            "--max-regression-pct", "500",
            "--json",
        )
        self.assertEqual(same_res.returncode, 0, same_res.stdout + same_res.stderr)
        self.assertTrue(json.loads(same_res.stdout)["parity"]["ok"])

        mismatch_res = run_py(
            checker,
            "--baseline", f'{py} -c "print(1); print(2)"',
            "--candidate", f'{py} -c "print(1); print(3)"',
            "--runs", "3",
            "--warmup", "0",
            "--check-parity",
            "--json",
        )
        self.assertEqual(mismatch_res.returncode, 1)
        payload = json.loads(mismatch_res.stdout)
        self.assertEqual(payload["verdict"], "PARITY_FAIL")
        self.assertFalse(payload["parity"]["ok"])

        sorted_res = run_py(
            checker,
            "--baseline", f'{py} -c "print(1); print(2)"',
            "--candidate", f'{py} -c "print(2); print(1)"',
            "--runs", "3",
            "--warmup", "0",
            "--check-parity",
            "--parity-sort",
            "--max-regression-pct", "500",
            "--json",
        )
        self.assertEqual(sorted_res.returncode, 0, sorted_res.stdout + sorted_res.stderr)
        self.assertTrue(json.loads(sorted_res.stdout)["parity"]["ok"])

    def test_resilience_audit_flags_missing_timeouts_and_kill_by_pattern(self):
        checker = ROOT / "skills/kolbe-reliability/scripts/resilience_audit.py"
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            good = tdir / "good.py"
            good.write_text(
                "import subprocess, urllib.request\n"
                "def fetch():\n"
                "    urllib.request.urlopen('https://example.com', timeout=5)\n"
                "    subprocess.run(['echo', 'ok'], timeout=5, check=True)\n",
                encoding="utf-8",
            )
            self.assertEqual(run_py(checker, str(good)).returncode, 0)

            bad = tdir / "bad.py"
            bad.write_text(
                "import requests, subprocess\n"
                "def fetch():\n"
                "    requests.get('https://example.com')\n"
                "    subprocess.run(['echo', 'ok'])\n"
                "    subprocess.run(['pkill', '-f', 'dev-server'], timeout=5)\n",
                encoding="utf-8",
            )
            bad_res = run_py(checker, str(bad), "--json")
            self.assertEqual(bad_res.returncode, 1)
            rules = {f["rule"] for f in json.loads(bad_res.stdout)["findings"]}
            self.assertIn("missing-http-timeout", rules)
            self.assertIn("missing-subprocess-timeout", rules)
            self.assertIn("kill-by-pattern", rules)

            bad_sh = tdir / "cleanup.sh"
            bad_sh.write_text("#!/usr/bin/env bash\nkillall node\nfuser -k 3000/tcp\n", encoding="utf-8")
            sh_res = run_py(checker, str(bad_sh), "--json")
            self.assertEqual(sh_res.returncode, 1)
            sh_rules = {f["rule"] for f in json.loads(sh_res.stdout)["findings"]}
            self.assertIn("kill-by-pattern", sh_rules)

            good_sh = tdir / "cleanup_safe.sh"
            good_sh.write_text('#!/usr/bin/env bash\nkill -TERM "$PID"\n', encoding="utf-8")
            self.assertEqual(run_py(checker, str(good_sh)).returncode, 0)

    def test_security_audit_flags_cwe_hazards_and_passes_repo(self):
        checker = ROOT / "skills/kolbe-security/scripts/security_audit.py"
        repo_res = run_py(checker, str(ROOT), "--json")
        self.assertEqual(repo_res.returncode, 0, repo_res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            bad = pathlib.Path(tmp) / "vuln.py"
            bad.write_text(
                "import subprocess, yaml\n"
                "def run(user_input, cur):\n"
                "    subprocess.run(user_input, shell=True)\n"
                "    cur.execute(f'SELECT * FROM users WHERE name = {user_input}')\n"
                "    yaml.load(user_input)\n",
                encoding="utf-8",
            )
            bad_res = run_py(checker, str(bad), "--json")
            self.assertEqual(bad_res.returncode, 1)
            rules = {f["rule"] for f in json.loads(bad_res.stdout)["findings"]}
            self.assertTrue({"subprocess-shell-true", "sql-injection-fstring", "unsafe-yaml-load"} <= rules)

    def test_eval_gate_enforces_zero_regression(self):
        checker = ROOT / "skills/kolbe-ai-ml/scripts/eval_gate.py"
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            good = tdir / "good.json"
            good.write_text(json.dumps([
                {"id": "c1", "baseline_score": 0.70, "candidate_score": 0.90, "baseline_tokens": 1000, "candidate_tokens": 1100},
                {"id": "c2", "baseline_score": 0.80, "candidate_score": 0.80, "baseline_tokens": 1000, "candidate_tokens": 1050},
                {"id": "c3", "baseline_score": 0.60, "candidate_score": 0.85, "baseline_tokens": 1000, "candidate_tokens": 1120},
            ]), encoding="utf-8")
            ok_res = run_py(checker, "--results", str(good), "--veto-regression", "--max-token-overhead-pct", "20", "--json")
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout)
            self.assertEqual(json.loads(ok_res.stdout)["verdict"], "PROMOTE")

            regressed = tdir / "regressed.json"
            regressed.write_text(json.dumps([
                {"id": "c1", "baseline_score": 0.50, "candidate_score": 0.95},
                {"id": "c2", "baseline_score": 0.90, "candidate_score": 0.70},
            ]), encoding="utf-8")
            bad_res = run_py(checker, "--results", str(regressed), "--veto-regression", "--json")
            self.assertEqual(bad_res.returncode, 1)
            self.assertEqual(json.loads(bad_res.stdout)["verdict"], "REJECT")

    def test_eval_gate_rejects_duplicate_json_fields_before_scoring(self):
        checker = ROOT / "skills/kolbe-ai-ml/scripts/eval_gate.py"
        win = '{"id":"screen","baseline_score":0.9,"candidate_score":1}'
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "results.json"
            for raw in (
                '[{"id":"screen","baseline_score":0.9,"candidate_score":0.6,"candidate_score":1}]',
                '{"cases":[],"cases":[' + win + ']}',
                r'{"cases":[' + win + r'],"meta":[{"private":8675309,"priv\u0061te":1}]}',
            ):
                with self.subTest(raw=raw):
                    path.write_text(raw, encoding="utf-8")
                    result = run_py(checker, "--results", str(path), "--json")
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("duplicate JSON field", result.stderr)
                    self.assertNotIn("private", result.stderr)
                    self.assertNotIn("8675309", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(result.stdout, "")
            path.write_text('{"cases":[' + win + ']}', encoding="utf-8")
            result = run_py(checker, "--results", str(path), "--json")
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["verdict"], "PROMOTE")

    def test_token_budget_applies_to_each_pair(self):
        checker = ROOT / "skills/kolbe-ai-ml/scripts/eval_gate.py"
        evaluate = runpy.run_path(str(checker))["evaluate"]
        gain = dict(id="saving", baseline_score=0, candidate_score=1, baseline_tokens=100, candidate_tokens=20)
        tie = dict(id="extra", baseline_score=1, candidate_score=1, prompt="fake-input", output="fake-output")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "pairs.json"
            for start, end, limit, ok in ((100, 101, 0, False), (100, 100, 0, True),
                                          (0, 1, 5, False), (0, 0, 5, True),
                                          (8, 9, 12.5, True), (8, 10, 12.5, False)):
                extra = dict(tie, baseline_tokens=start, candidate_tokens=end)
                for rows in ([gain, extra], [extra, gain]):
                    with self.subTest(start=start, end=end, limit=limit, first=rows[0]["id"]):
                        report = evaluate(rows, max_token_overhead_pct=limit)
                        self.assertEqual(report["ok"], ok)
                        if not ok:
                            self.assertIn("extra", " ".join(report["reasons"]))
                        path.write_text(json.dumps(rows), encoding="utf-8")
                        run = run_py(checker, "--results", str(path), "--json", "--max-token-overhead-pct", str(limit))
                        self.assertEqual(run.returncode, int(not ok))
                        self.assertEqual(json.loads(run.stdout), report)
                        self.assertNotIn("fake-", run.stdout + run.stderr)

    def test_eval_gate_cached_cases_without_percentage_budget(self):
        checker = ROOT / "skills/kolbe-ai-ml/scripts/eval_gate.py"
        evaluate = runpy.run_path(str(checker))["evaluate"]
        cached = dict(id="cached", baseline_score=0.5, baseline_tokens=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "cases.json"

            def run(rows, *flags):
                path.write_text(json.dumps(rows), encoding="utf-8")
                return run_py(checker, "--results", str(path), "--json", *flags)

            for tokens in (0, 7):
                for score, expected in ((1, "PROMOTE"), (0.5, "REJECT"), (0, "REJECT")):
                    rows = [dict(cached, candidate_tokens=tokens, candidate_score=score)]
                    report = evaluate(rows)
                    self.assertEqual(report["verdict"], expected)
                    self.assertIsNone(report["token_overhead_pct"])
                    result = run(rows)
                    self.assertEqual(result.returncode, int(expected == "REJECT"))
                    self.assertEqual(json.loads(result.stdout), report)
                    with self.assertRaisesRegex(ValueError, "positive baseline"):
                        evaluate(rows, max_token_overhead_pct=5)
                    budgeted = run(rows, "--max-token-overhead-pct", "5")
                    self.assertEqual(budgeted.returncode, 2)
                    self.assertIn("positive baseline", budgeted.stderr)

            win = dict(cached, candidate_tokens=0, candidate_score=1)
            for key in ("baseline_tokens", "candidate_tokens"):
                missing = win.copy()
                del missing[key]
                for rows in ([missing], [dict(win, **{key: -1}), dict(win, id="other", **{key: 1})]):
                    with self.assertRaises(ValueError):
                        evaluate(rows)
                    self.assertEqual(run(rows).returncode, 2)

    def test_eval_gate_protects_every_pair_by_default(self):
        checker = ROOT / "skills/kolbe-ai-ml/scripts/eval_gate.py"
        evaluate = runpy.run_path(str(checker))["evaluate"]
        win = dict(id="one", baseline_score=0, candidate_score=1)
        loss = dict(id="two", baseline_score=1, candidate_score=0.99999999999)
        tie = dict(win, candidate_score=0)
        saving = dict(tie, baseline_tokens=100, candidate_tokens=70)
        self.assertFalse(evaluate([win, loss], veto_regression=False)["ok"])
        self.assertTrue(evaluate([saving])["ok"])
        self.assertFalse(evaluate([saving], min_lift=0.01)["ok"])
        with self.assertRaises(ValueError):
            evaluate([win, loss], max_case_drop=1)
        with self.assertRaises(ValueError):
            evaluate([win], max_token_overhead_pct=10)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "cases.json"

            def check(rows, *flags):
                path.write_text(json.dumps({"cases": rows}), encoding="utf-8")
                return run_py(checker, "--results", str(path), "--json", *flags)

            def rejected(rows, reason, *flags):
                result = check(rows, *flags)
                self.assertEqual(result.returncode, 1, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["verdict"], "REJECT")
                self.assertIn(reason, " ".join(report["reasons"]))
                self.assertNotIn("Traceback", result.stderr)

            boundary = [dict(win, baseline_score=0.6, candidate_score=0.7)]
            self.assertTrue(evaluate(boundary, min_lift=0.1)["ok"])
            self.assertEqual(check(boundary, "--min-lift", "0.1").returncode, 0)
            rejected(boundary, "below minimum", "--min-lift", "0.10000000000000001")
            rejected([win, loss], "two")
            large = [win, dict(loss, baseline_score=2**53+1, candidate_score=2**53)]
            self.assertFalse(evaluate(large)["ok"])
            rejected(large, "two")
            rejected([tie], "no score gain")
            self.assertEqual(check([saving]).returncode, 0)
            rejected([dict(saving, candidate_score=1, candidate_tokens=130)],
                     "exceeds budget", "--max-token-overhead-pct", "10")
            mixed = dict(loss, baseline_score=10**23 - 1, candidate_score=1e23)
            self.assertEqual(evaluate([mixed])["losses"], 1)
            for bad_id in ("\0", "line\nbreak", "a\x1bb"):
                bad = dict(win, id=bad_id)
                with self.assertRaises(ValueError):
                    evaluate([bad])
                self.assertEqual(check([bad]).returncode, 2)
            huge = dict(win, baseline_tokens=1, candidate_tokens=10**307)
            self.assertEqual(check([huge]).returncode, 2)
            for flag in ("--max-case-drop", "--min-lift", "--max-token-overhead-pct"):
                for malformed in ("0._5", "0__0"):
                    self.assertEqual(check([saving], flag, malformed).returncode, 2)
            for flag in ("--max-case-drop", "--min-lift"):
                self.assertEqual(check([saving], flag, "1e-400").returncode, 2)
            for rows in ([dict(win, critical=float("nan"))], [dict(win, id="\ud800")],
                         [], [None], [{}], [win, win], [dict(win, id=42)], [dict(win, id=" ")],
                         [win, dict(win, id=" one ")], [dict(win, candidate_score=True)],
                         [dict(win, baseline_score=float("nan"))], [dict(win, baseline_tokens=1)],
                         [saving, loss],
                         [dict(saving, candidate_tokens=-1)], [dict(saving, candidate_tokens=1.1)]):
                with self.subTest(rows=rows):
                    result = check(rows)
                    self.assertEqual(result.returncode, 2, result.stdout)
                    self.assertNotIn("Traceback", result.stderr)
            for flag, value in (("--min-lift", "-1"), ("--max-case-drop", "1"),
                                ("--min-lift", "nan"), ("--max-token-overhead-pct", "inf"),
                                ("--max-token-overhead-pct", "10")):
                self.assertEqual(check([win], flag, value).returncode, 2)
            path.write_text("[", encoding="utf-8")
            self.assertEqual(run_py(checker, "--results", str(path)).returncode, 2)

    def test_native_audit_flags_wrappers_unpinned_rune_and_ui_blocking_io(self):
        checker = ROOT / "skills/kolbe-native/scripts/native_audit.py"
        with tempfile.TemporaryDirectory() as tmp:
            clean = pathlib.Path(tmp) / "clean_rune"
            (clean / "src").mkdir(parents=True)
            (clean / "Cargo.toml").write_text(
                '[package]\nname = "app"\nversion = "0.1.0"\n\n'
                '[dependencies]\n'
                'rune = { git = "https://github.com/anomalyco/rune.git", rev = "4340375e8db571c50d4329e789070c36d99639da" }\n',
                encoding="utf-8",
            )
            (clean / "src" / "theme.rs").write_text("pub const ACCENT: u32 = 0x1E66F5;\n", encoding="utf-8")
            (clean / "src" / "main.rs").write_text(
                "fn view(state: &State) -> Element {\n    text(&state.title)\n}\n",
                encoding="utf-8",
            )
            ok_res = run_py(checker, str(clean), "--json")
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout)
            self.assertEqual(json.loads(ok_res.stdout)["fail_count"], 0)

            bad = pathlib.Path(tmp) / "bad_app"
            (bad / "src").mkdir(parents=True)
            (bad / "package.json").write_text(
                json.dumps({"dependencies": {"electron": "^35.0.0"}}),
                encoding="utf-8",
            )
            (bad / "Cargo.toml").write_text(
                '[dependencies]\n'
                'tauri = "2.0"\n'
                'rune = { git = "https://github.com/anomalyco/rune.git", branch = "dev" }\n',
                encoding="utf-8",
            )
            (bad / "src" / "theme.rs").write_text("pub const BG: u32 = 0x111111;\n", encoding="utf-8")
            (bad / "src" / "ui.rs").write_text(
                "fn view() {\n"
                "    let _ = std::fs::read_to_string(\"cfg.toml\");\n"
                "    let _a = Color::rgb(0x112233);\n"
                "    let _b = Color::rgb(0x445566);\n"
                "    let _c = Color::rgb(0x778899);\n"
                "}\n",
                encoding="utf-8",
            )
            bad_res = run_py(checker, str(bad), "--json")
            self.assertEqual(bad_res.returncode, 1)
            data = json.loads(bad_res.stdout)
            rules = {f["rule"] for f in data["findings"]}
            self.assertIn("web-wrapper-dependency", rules)
            self.assertIn("unpinned-rune-git-dep", rules)
            self.assertIn("ui-thread-blocking-io", rules)
            self.assertIn("scattered-raw-colors", rules)

            # Legacy shell flag downgrades web-wrapper-dependency only; other FAILs still block
            legacy_only = pathlib.Path(tmp) / "legacy_only"
            legacy_only.mkdir()
            (legacy_only / "package.json").write_text(
                json.dumps({"devDependencies": {"electron": "^35.0.0"}}),
                encoding="utf-8",
            )
            self.assertEqual(run_py(checker, str(legacy_only), "--json").returncode, 1)
            leg_res = run_py(checker, str(legacy_only), "--allow-legacy-shell", "--json")
            self.assertEqual(leg_res.returncode, 0, leg_res.stdout)
            self.assertEqual(json.loads(leg_res.stdout)["warn_count"], 1)

            # Ancestor SKIP_DIRS directory (e.g. .../build/app) must NOT skip the audited project
            under_build = pathlib.Path(tmp) / "build" / "electron_app"
            under_build.mkdir(parents=True)
            (under_build / "package.json").write_text(
                json.dumps({"dependencies": {"electron": "^35.0.0"}}),
                encoding="utf-8",
            )
            self.assertEqual(run_py(checker, str(under_build), "--json").returncode, 1)

            # Cargo subtables, renamed package = "tauri", multi-entry patch.crates-io, and non-dep homepage
            cargo_edge = pathlib.Path(tmp) / "cargo_edge"
            cargo_edge.mkdir()
            (cargo_edge / "Cargo.toml").write_text(
                '[package]\nname = "demo"\nversion = "0.1.0"\nhomepage = "https://github.com/anomalyco/rune"\n\n'
                '[dependencies.tauri]\nversion = "2"\n\n'
                '[dependencies]\nshell = { package = "wry", version = "0.40" }\n\n'
                '[patch.crates-io]\n'
                'other = { git = "https://github.com/example/other.git", rev = "01234567" }\n'
                'rune = { git = "https://github.com/anomalyco/rune.git", branch = "dev" }\n',
                encoding="utf-8",
            )
            ce_res = run_py(checker, str(cargo_edge), "--json")
            self.assertEqual(ce_res.returncode, 1)
            ce_data = json.loads(ce_res.stdout)
            ce_rules = [f["rule"] for f in ce_data["findings"]]
            self.assertEqual(ce_rules.count("web-wrapper-dependency"), 2)
            self.assertEqual(ce_rules.count("unpinned-rune-git-dep"), 1)

            # Clean Cargo with homepage referencing anomalyco/rune must not false-fail
            clean_home = pathlib.Path(tmp) / "clean_home"
            clean_home.mkdir()
            (clean_home / "Cargo.toml").write_text(
                '[package]\nname = "demo"\nversion = "0.1.0"\nhomepage = "https://github.com/anomalyco/rune"\n',
                encoding="utf-8",
            )
            self.assertEqual(run_py(checker, str(clean_home), "--json").returncode, 0)

            # Malformed manifests fail closed
            malformed = pathlib.Path(tmp) / "malformed"
            malformed.mkdir()
            (malformed / "package.json").write_text('{"dependencies": {"electron": "1",}}', encoding="utf-8")
            mf_res = run_py(checker, str(malformed), "--json")
            self.assertEqual(mf_res.returncode, 1)
            self.assertEqual(json.loads(mf_res.stdout)["findings"][0]["rule"], "manifest-parse-error")

            # UI parser edge cases: trait decl + async tokio::fs pass; single-line Rust + Kotlin Composable URL fail
            ui_clean = pathlib.Path(tmp) / "ui_clean"
            ui_clean.mkdir()
            (ui_clean / "lib.rs").write_text(
                "trait Widget {\n    fn render(&mut self);\n}\n"
                "fn on_ready() {\n    let _ = std::fs::read_to_string(\"ok.toml\");\n}\n"
                "fn view() {\n"
                "    spawn(async { let _ = tokio::fs::read_to_string(\"x\").await; let _ = tokio::fs::File::open(\"y\").await; });\n"
                "    let _url = \"https://example.com/a\";\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(run_py(checker, str(ui_clean), "--json").returncode, 0)

            ui_bad = pathlib.Path(tmp) / "ui_bad"
            ui_bad.mkdir()
            (ui_bad / "one_line.rs").write_text(
                'fn view() { let _ = std::fs::read_to_string("a.txt"); }\n',
                encoding="utf-8",
            )
            (ui_bad / "Screen.kt").write_text(
                "@Composable\n"
                "fun Screen(onClick: () -> Unit = {}) {\n"
                '    val body = URL("https://example.com/api").readText()\n'
                "}\n",
                encoding="utf-8",
            )
            ub_res = run_py(checker, str(ui_bad), "--json")
            self.assertEqual(ub_res.returncode, 1)
            ub_files = {f["file"] for f in json.loads(ub_res.stdout)["findings"] if f["rule"] == "ui-thread-blocking-io"}
            self.assertEqual(ub_files, {"one_line.rs", "Screen.kt"})

            # Char literals ('"', '}') in Rust and @Composable slot types / single-expr functions in Kotlin
            char_and_kt = pathlib.Path(tmp) / "char_and_kt"
            char_and_kt.mkdir()
            (char_and_kt / "char_bad.rs").write_text(
                "fn is_quote(c: char) -> bool { c == '\"' }\n"
                "fn view() {\n"
                "    let q = '\"';\n"
                "    let b = '}';\n"
                '    let _ = std::fs::read_to_string("a.txt");\n'
                "}\n",
                encoding="utf-8",
            )
            (char_and_kt / "SlotClean.kt").write_text(
                "data class NavTab(val label: String, val content: @Composable () -> Unit)\n"
                "@Composable\n"
                "fun Greeting(s: String) = Text(s)\n"
                "fun backgroundWorker() {\n"
                '    val x = URL("https://example.com/ok").readText()\n'
                "}\n",
                encoding="utf-8",
            )
            (char_and_kt / "SingleExprBad.kt").write_text(
                "@Composable\n"
                'fun BadBanner() = Text(URL("https://example.com/bad").readText())\n',
                encoding="utf-8",
            )
            ck_res = run_py(checker, str(char_and_kt), "--json")
            self.assertEqual(ck_res.returncode, 1)
            ck_files = {f["file"] for f in json.loads(ck_res.stdout)["findings"] if f["rule"] == "ui-thread-blocking-io"}
            self.assertEqual(ck_files, {"char_bad.rs", "SingleExprBad.kt"})

    def test_kolbe_hook_checks_clean_and_bad_files(self):
        hook = ROOT / "hooks/kolbe_hook.py"
        with tempfile.TemporaryDirectory() as tmp:
            good = pathlib.Path(tmp) / "ok.py"
            good.write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(run_py(hook, "--check", str(good)).returncode, 0)

            bad = pathlib.Path(tmp) / "bad.py"
            bad.write_text("import subprocess\nsubprocess.run('ls', shell=True)\n", encoding="utf-8")
            self.assertEqual(run_py(hook, "--check", str(bad)).returncode, 1)

    def test_zero_private_leaks_and_secrets(self):
        safe_users = (
            r"user|username|yourname|your-name|you|me|name|alice|bob|charlie|jane|john|jdoe|alex|"
            r"runner|ubuntu|vscode|codespace|example|demo|student|learner|dev|app|ci|root|admin"
        )
        home_re = re.compile(rf"/(?:Users|home)/(?!(?:{safe_users})(?:/|$))[A-Za-z0-9._-]+/")
        secret_re = re.compile(
            r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |PGP )?PRIVATE KEY-----|"
            r"\b(?:ghp_[A-Za-z0-9]{36}|gho_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,}|AKIA[0-9A-Z]{16})\b"
        )
        for p in sorted(ROOT.rglob("*")):
            if not p.is_file() or ".git" in p.parts or "__pycache__" in p.parts:
                continue
            if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff2"}:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            rel = p.relative_to(ROOT).as_posix()
            self.assertIsNone(home_re.search(text), f"Personal home path leaked in {rel}")
            self.assertIsNone(secret_re.search(text), f"Secret token leaked in {rel}")


if __name__ == "__main__":
    unittest.main()

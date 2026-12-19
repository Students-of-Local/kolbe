# SPDX-License-Identifier: MIT
"""The result belongs to the runs whose time was measured."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/kolbe-perf/scripts/bench_gate.py"
spec = importlib.util.spec_from_file_location("bench_gate", SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class Measurements(unittest.TestCase):
    def test_invalid_sample_on_either_side_is_never_diluted(self):
        valid = [100] * 5
        for value in (0, -1, True, None, "bad", float("nan"), float("inf"), -float("inf")):
            bad = [100, 100, value, 100, 100]
            for a, b in ((valid, bad), (bad, valid)):
                with self.subTest(value=value, baseline=a is bad), self.assertRaises(ValueError):
                    gate.evaluate_pairs(a, b)
        for a, b in (([], []), ([1], [1, 2]), ("1", [1]), ([1], {"x": 1}),
                     ([1e308, 1e308], [1, 2]), ([1], [1e-320])):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                gate.evaluate_pairs(a, b)

    def invalid_cli(self, *args):
        with patch.object(gate, "run_once", side_effect=AssertionError("unexpected launch")), \
             contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()), \
             self.assertRaises(SystemExit) as err:
            gate.main([*args, "--json"])
        self.assertEqual(err.exception.code, 2)

    def test_recording_schema_and_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "times.json"
            self.invalid_cli("--input", str(path))
            for key in ("baseline_ms", "candidate_ms"):
                for a, b in (("false", "100"), ("100", "false")):
                    other = "candidate_ms" if key == "baseline_ms" else "baseline_ms"
                    path.write_text(f'{{"{key}":[{a}],"{key}":[{b}],"{other}":[100]}}')
                    with self.subTest(duplicate=key, first=a):
                        self.invalid_cli("--input", str(path))
            for record in (None, {}, {"baseline_ms": [1]}, {"baseline_ms": "1", "candidate_ms": [1]},
                           {"baseline_ms": [1], "candidate_ms": [True]},
                           {"baseline_ms": [1], "candidate_ms": ["NaN"]}):
                path.write_text(json.dumps(record))
                with self.subTest(record=record):
                    self.invalid_cli("--input", str(path))
            path.write_text('{"baseline_ms":["10"],"candidate_ms":[9]}')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(gate.main(["--input", str(path), "--json"]), 0)
            self.assertEqual(json.loads(out.getvalue())["median_delta_pct"], -10)
            self.invalid_cli("--input", str(path), "--check-parity")
            path.write_text("[" * 10000 + "]" * 10000)
            self.invalid_cli("--input", str(path))

    def test_direct_limits_and_threshold_boundaries(self):
        for limit in (False, -1, float("nan"), float("inf"), 10**400):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                gate.evaluate_pairs([100], [101], max_regression_pct=limit)
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                gate.evaluate_pairs([100], [99], min_speedup_pct=limit)
        self.assertTrue(gate.evaluate_pairs([100], [102])["ok"])
        self.assertFalse(gate.evaluate_pairs([100], [101], max_regression_pct=0)["ok"])
        report = gate.evaluate_pairs([2**53], [2**53 + 1], max_regression_pct=0)
        self.assertEqual((report["verdict"], report["paired_losses"]), ("REJECT", 1))

    def test_interpolated_integer_thresholds(self):
        n = 10**18
        for count in (1, 2, 3, 8):
            xs = [n] * count
            with self.subTest(count=count):
                self.assertFalse(gate.evaluate_pairs(xs, [n + 1] * count, 0)["ok"])
                self.assertTrue(gate.evaluate_pairs(xs, [n - 1] * count, 0)["ok"])
                edge = n + 3 * (n // 1000)
                self.assertTrue(gate.evaluate_pairs(xs, [edge] * count, 0.3)["ok"])
                self.assertFalse(gate.evaluate_pairs(xs, [edge + 1] * count, 0.3)["ok"])
                goal = n - 3 * (n // 1000)
                self.assertTrue(gate.evaluate_pairs(xs, [goal] * count, min_speedup_pct=0.3)["ok"])
                self.assertFalse(gate.evaluate_pairs(xs, [goal + 1] * count, min_speedup_pct=0.3)["ok"])
        report = gate.evaluate_pairs([n] * 4, [n, n, n, n + 1], 0)
        self.assertEqual(len(report["reasons"]), 1)
        self.assertTrue(report["reasons"][0].startswith("p95"))
        self.assertTrue(gate.evaluate_pairs([1000, 1000], [1003, 1003], 0.3)["ok"])
        self.assertTrue(gate.evaluate_pairs([1, 2], [1, 2], 0)["ok"])
        self.assertFalse(gate.evaluate_pairs([1, 2], [1, 3], 0)["ok"])

    def test_recorded_integer_threshold(self):
        n = 10**18
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "recording.json"
            for extra in (0, 1):
                for convert in (int, str):
                    candidate = convert(n + 3 * (n // 1000) + extra)
                    path.write_text(json.dumps({"baseline_ms": [n, n], "candidate_ms": [candidate] * 2}))
                    with self.subTest(extra=extra, convert=convert), contextlib.redirect_stdout(io.StringIO()) as out:
                        code = gate.main(["--input", str(path), "--max-regression-pct", "0.3", "--json"])
                        self.assertEqual(code, extra)
                        result = json.loads(out.getvalue())
                        self.assertEqual(result["paired_losses"], 2)
                        self.assertEqual(result["candidate"]["median_ms"], int(candidate))
                        json.dumps(result, allow_nan=False)

    def test_integer_p95_uses_linear_interpolation(self):
        for scale in (1, 10**17):
            n = 85 * scale
            xs = [n] * 4
            edge = [n] * 3 + [n + 2 * scale]
            self.assertTrue(gate.evaluate_pairs(xs, edge, 1)["ok"])
            edge[-1] += 1
            report = gate.evaluate_pairs(xs, edge, 1)
            self.assertEqual(len(report["reasons"]), 1)
            self.assertTrue(report["reasons"][0].startswith("p95"))

    def test_integer_precision_in_mixed_and_padded_data(self):
        n = 10**18
        xs = [1.0] * 19
        self.assertFalse(gate.evaluate_pairs(xs + [n] * 2, xs + [n + 1] * 2, 0)["ok"])
        padding = "0" * 5000
        self.assertFalse(gate.evaluate_pairs([padding + str(n)], [padding + str(n + 1)], 0)["ok"])

    def test_cli_keeps_distinct_decimal_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "recording.json"
            for option, value in (("--max-regression-pct", 1003), ("--min-speedup-pct", 997)):
                path.write_text(json.dumps({"baseline_ms": [1000] * 2, "candidate_ms": [value] * 2}))
                for index, limit in enumerate(("0.29999999999999999", "0.3", "0.30000000000000001")):
                    rejects = index == (0 if value > 1000 else 2)
                    with self.subTest(option=option, limit=limit), contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(gate.main(["--input", str(path), option, limit]), int(rejects))

    def test_invalid_options_do_not_launch_commands(self):
        for option in ("--max-regression-pct nan", "--min-speedup-pct inf", "--runs 0",
                       "--max-regression-pct=-1e-400", "--min-speedup-pct=1e-400",
                       "--max-regression-pct=2__0", "--min-speedup-pct=2__0",
                       "--warmup -1", "--timeout 0", "--timeout nan", "--parity-sort",
                       "--max-regression-pct -1", "--min-speedup-pct -1"):
            with self.subTest(option=option):
                self.invalid_cli("--baseline", "a", "--candidate", "b", *option.split())

    def live(self, responses, *options):
        with patch.object(gate, "run_once", side_effect=responses) as run, \
             contextlib.redirect_stdout(io.StringIO()) as out:
            code = gate.main(["--baseline", "a", "--candidate", "b", "--runs", "2",
                              "--warmup", "1", "--json", *options])
        return code, json.loads(out.getvalue()), [call.args[0][0] for call in run.call_args_list]

    def test_delayed_mismatch_stops_in_either_order(self):
        pair = [(10, b"base"), (5, b"base")]
        for i, phase in enumerate(("preflight", "warmup", "measurement", "measurement")):
            samples = pair * 3 + pair[::-1]
            samples[2 * i + (i != 3)] = (5, b"wrong")
            with self.subTest(phase=phase, index=i):
                code, report, order = self.live(samples, "--check-parity")
                self.assertEqual((code, report["verdict"]), (1, "PARITY_FAIL"))
                self.assertEqual(order, list("abababba")[:2 * i + 2])
                self.assertEqual(report["parity"]["baseline_sha256"], gate.output_digest(b"base")[0])
                self.assertEqual(report["parity"]["candidate_sha256"], gate.output_digest(b"wrong")[0])
                self.assertEqual((report["phase"], report["pair"]), (phase, 2 if i == 3 else 1))

    def test_sorted_output_preserves_multiplicity(self):
        pair = [(10, b"1\n2\n"), (5, b"2\n1\n")]
        samples = pair * 3 + pair[::-1]
        self.assertEqual(self.live(samples, "--check-parity")[0], 1)
        code, report, order = self.live(samples, "--check-parity", "--parity-sort")
        self.assertEqual((code, report["paired_wins"], order), (0, 2, list("abababba")))
        samples[-2] = (5, b"1\n2\n2\n")
        self.assertEqual(self.live(samples, "--check-parity", "--parity-sort")[0], 1)

    def test_timing_only_does_not_digest_or_add_calls(self):
        pair = [(10, b"a"), (5, b"b")]
        with patch.object(gate, "output_digest", side_effect=AssertionError("unexpected digest")):
            code, report, order = self.live(pair * 2 + pair[::-1])
        self.assertEqual((code, report["verdict"], order), (0, "PROMOTE", list("ababba")))

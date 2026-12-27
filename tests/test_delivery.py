# SPDX-License-Identifier: AGPL-3.0-only
"""Replays the lab evidence contract with a fixed observation clock."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1]/"skills/kolbe-web/scripts/check_lighthouse.py"
api = runpy.run_path(str(CLI))
check = api["check"]
NOW = datetime(2030, 4, 5, 12, 0, tzinfo=timezone.utc)
URL = "https://example.com/store/"
# Resolved audit metadata from both releases. Every other weighted check is binary.
MODES = {
    **dict.fromkeys(("first-contentful-paint", "largest-contentful-paint", "speed-index",
                     "cumulative-layout-shift", "total-blocking-time"), "numeric"),
    **dict.fromkeys(("bypass", "duplicate-id-aria", "form-field-multiple-labels",
                     "th-has-data-cells", "video-caption"), "informative"),
    "viewport": "metricSavings",
}


def stamp(delta):
    return (NOW + timedelta(seconds=delta)).isoformat().replace("+00:00", "Z")


def report(i, version="13.0.1"):
    mobile = i % 2 == 0
    width, height, scale = (412, 823, 1.75) if mobile else (1350, 940, 1)
    platform = "Linux; Android 11; moto g power (2022)" if mobile else "Macintosh; Intel Mac OS X 10_15_7"
    suffix = " Mobile Safari/537.36" if mobile else " Safari/537.36"
    agent = f"Mozilla/5.0 ({platform}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0{suffix}"
    net = (dict(rttMs=150, throughputKbps=1638.4, cpuSlowdownMultiplier=4, requestLatencyMs=562.5,
                downloadThroughputKbps=1474.5600000000002, uploadThroughputKbps=675) if mobile else
           dict(rttMs=40, throughputKbps=10240, cpuSlowdownMultiplier=1, requestLatencyMs=0,
                downloadThroughputKbps=0, uploadThroughputKbps=0))
    screen = dict(mobile=mobile, disabled=False, width=width, height=height, deviceScaleFactor=scale)
    cfg = dict(formFactor="mobile" if mobile else "desktop", screenEmulation=screen, locale="en",
               throttlingMethod="simulate", disableStorageReset=False, throttling=net, emulatedUserAgent=agent)
    env = dict(hostUserAgent="HeadlessChrome/145.0.0.0", networkUserAgent=agent.replace("/136.", "/145."))
    audits, categories = {}, {}
    for name, weights in api["stock_profile"](version).items():
        refs = []
        categories[name] = dict(score=api["scores"][name], auditRefs=refs)
        for key, weight in weights.items():
            mode = MODES.get(key, "binary") if weight else "notApplicable"
            refs.append(dict(id=key, weight=0 if mode == "informative" else weight))
            if weight:
                audits[key] = dict(id=key, score=1, scoreDisplayMode=mode)
            else:
                audits.setdefault(key, dict(id=key, score=None, scoreDisplayMode=mode))
    for key, value in api["limits"].items():
        audits[key]["numericValue"] = value
    return dict(lighthouseVersion=version, environment=env, gatherMode="navigation",
                runWarnings=[], fetchTime=stamp(i-6), configSettings=cfg, requestedUrl=URL, finalUrl=URL,
                finalDisplayedUrl=URL, categories=categories, audits=audits)


def fresh(count=6):
    now = datetime.now(timezone.utc)
    return [dict(report(i), fetchTime=(now-timedelta(seconds=count-i)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            for i in range(count)]


class Delivery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.paths = [Path(temp.name)/str(i) for i in range(6)]

    def series(self, rows, target=None):
        for p, row in zip(self.paths, rows):
            p.write_text(json.dumps(row), encoding="utf-8")
        return check(self.paths, URL, target, now=NOW)[1]

    def test_budget_and_compatibility(self):
        rows = list(map(report, range(6)))
        self.assertFalse(self.series(rows))
        self.assertFalse(check(self.paths[:2])[1])
        self.assertRaises(ValueError, check, self.paths[:4], URL, now=NOW)
        rows[2]["audits"]["total-blocking-time"]["numericValue"] += .01
        rows[3]["categories"]["performance"]["score"] = .949
        failures = self.series(rows)
        self.assertEqual(len(failures), 2)
        self.assertIn("blocking", failures[0])
        self.assertIn("performance", failures[1])

    def test_unexpected_destination(self):
        rows = [dict(report(i), finalUrl=URL+"login", finalDisplayedUrl=URL+"login") for i in range(6)]
        self.assertRaises(ValueError, self.series, rows)
        self.assertFalse(self.series(rows, URL+"login"))
        rows[-1]["finalDisplayedUrl"] = URL
        self.assertRaises(ValueError, self.series, rows, URL+"login")

    def test_clock_boundaries(self):
        # Each boundary must fail for just one reason.
        for index, start, end, bad in ((0, -86400, -86000, -86400.001), (5, -20, 60, 60.001),
                                       (5, -2000, -200, -199.999)):
            rows = [dict(report(i), fetchTime=stamp(start + (end-start)*i/5)) for i in range(6)]
            self.assertFalse(self.series(rows))
            rows[index]["fetchTime"] = stamp(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.series(rows)

    def test_changed_evidence(self):
        for field, bad in [("fetchTime", stamp(-6)), ("fetchTime", "today"), ("runWarnings", ["incomplete"]),
                           ("lighthouseVersion", "other"), ("environment", {}), ("gatherMode", "snapshot"),
                           ("requestedUrl", URL+"?skip"), ("runtimeError", {}), ("audits", {})]:
            rows = list(map(report, range(6)))
            rows[2][field] = bad
            with self.subTest(field=field), self.assertRaises((ValueError, KeyError)):
                self.series(rows)
        for field, bad in [("disableStorageReset", True), ("throttling", {}), ("screenEmulation", {}),
                           ("throttlingMethod", "provided"), ("locale", "es"), ("blockedUrlPatterns", ["*"])]:
            rows = list(map(report, range(6)))
            rows[4]["configSettings"][field] = bad
            with self.subTest(field=field), self.assertRaises((ValueError, KeyError)):
                self.series(rows)

    def test_bad_status_and_nonstandard_json(self):
        for bad in [True, "1", 0, None]:
            rows = list(map(report, range(6)))
            for row in rows:
                row["audits"]["http-status-code"]["score"] = bad
            with self.subTest(status=bad), self.assertRaises(ValueError):
                self.series(rows)
        rows = list(map(report, range(6)))
        self.assertFalse(self.series(rows))
        first = self.paths[0]
        original = first.read_text()
        for field in ['"extra":NaN', '"extra":Infinity', '"audits":{}']:
            first.write_text("{" + field + "," + original[1:])
            with self.assertRaises(ValueError):
                check(self.paths, URL, now=NOW)

    def test_policy_applies_even_to_consistently_modified_reports(self):
        for key, value in (("disableStorageReset", True), ("throttlingMethod", "provided"),
                           ("blockedUrlPatterns", ["*"]), ("skipAudits", ["color-contrast"]),
                           ("onlyAudits", ["http-status-code"]), ("extraHeaders", {"X-Test": "fast"}),
                           ("onlyCategories", ["seo"]), ("precomputedLanternData", {"rtt": 4})):
            for subset in (slice(None), slice(1, None, 2)):
                rows = list(map(report, range(6)))
                for row in rows[subset]:
                    row["configSettings"][key] = value
                with self.subTest(key=key, subset=subset), self.assertRaises(ValueError):
                    self.series(rows)
        rows = list(map(report, range(6)))
        for row in rows[1::2]:
            row["configSettings"]["maxWaitForLoad"] = 100
        self.assertRaises(ValueError, self.series, rows)

    def test_consistently_optimistic_profiles(self):
        for start in range(2):
            for group, field, bad in (("screenEmulation", "width", 1920), ("screenEmulation", "height", 1100),
                                      ("screenEmulation", "deviceScaleFactor", True), ("throttling", "rttMs", 1),
                                      ("throttling", "throughputKbps", 1000000),
                                      ("throttling", "cpuSlowdownMultiplier", 1 if not start else .5),
                                      (None, "emulatedUserAgent", "custom"), ("environment", "networkUserAgent", "custom")):
                rows = list(map(report, range(6)))
                for row in rows[start::2]:
                    cfg = row["configSettings"]
                    target = row if group == "environment" else cfg
                    (target[group] if group else target)[field] = bad
                with self.subTest(profile=start, field=field), self.assertRaises(ValueError):
                    self.series(rows)
        rows = [report(i, "12.6.1") for i in range(6)]
        self.assertFalse(self.series(rows))

    def test_stock_weights_and_membership(self):
        # Independent snapshots from each release's initializeConfig("navigation").
        # Map category to {id: nominal weight} before canonical JSON serialization.
        for version, digest in (
            ("13.0.1", "2afe208c890d31ffdd7acfc9860431fd41943374f3d11ff7227594d66957c8c1"),
            ("12.6.1", "0ac4c0937fd275d4a405fc81132863a2e18f3ba0f417ec7939083921286bb6d6"),
        ):
            profile = api["stock_profile"](version)
            text = json.dumps(profile, sort_keys=True, separators=(",", ":"))
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), digest)
            for name, key in (("accessibility", "color-contrast"), ("best-practices", "charset"),
                              ("seo", "is-crawlable"), ("performance", "speed-index")):
                for edit in ("omit", "reweight", "zero", "one"):
                    rows = [report(i, version) for i in range(6)]
                    for row in rows[:1] if edit == "one" else rows:
                        refs = row["categories"][name]["auditRefs"]
                        ref = next(r for r in refs if r["id"] == key)
                        if edit == "omit":
                            refs.remove(ref)
                            del row["audits"][key]
                        elif edit == "reweight":
                            ref["weight"] *= 2
                        else:
                            row["audits"][key]["score"] = ref["weight"] = 0
                    with self.subTest(version=version, key=key, edit=edit), self.assertRaises(ValueError):
                        self.series(rows)
        for version in ("unknown", "12.6.1"):  # A version label cannot change the scoring table.
            rows = [dict(report(i), lighthouseVersion=version) for i in range(6)]
            self.assertRaises(ValueError, self.series, rows)

    def test_stock_modes(self):
        # Hash the resolved, nominally weighted IDs and audit.meta.scoreDisplayMode
        # for each category, including audits later excluded from the denominator.
        for version, digest in (
            ("13.0.1", "fcbf80de778418c8ba530d94d4057e4dad79b67312a5eddcd8466e8c587056bc"),
            ("12.6.1", "c4f596b2999b8865ce46816833ba061cd82376c29a6ddcebe5e0d9672d66daf2"),
        ):
            rows = [report(i, version) for i in range(6)]
            audits = rows[0]["audits"]
            modes = {name: {key: audits[key]["scoreDisplayMode"] for key, weight in refs.items() if weight}
                     for name, refs in api["stock_profile"](version).items()}
            text = json.dumps(modes, sort_keys=True, separators=(",", ":"))
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), digest)
            self.assertFalse(self.series(rows))
            rows[0]["audits"]["charset"]["scoreDisplayMode"] = "numeric"
            self.assertRaises(ValueError, self.series, rows)

    def test_score_modes_and_exemptions(self):
        rows = list(map(report, range(6)))
        rows[0]["audits"]["extra"] = dict(scoreDisplayMode="binary", score=.999)
        self.assertRaises(ValueError, self.series, rows)
        for mode, score, weight, valid in (
            ("binary", .999, 7, False), ("numeric", .999, 7, False), ("manual", None, 0, False),
            ("informative", 1, 0, False), ("notApplicable", 0, 0, False), ("notApplicable", None, 0, True),
        ):
            rows = list(map(report, range(6)))
            row = rows[2]
            row["audits"]["color-contrast"].update(scoreDisplayMode=mode, score=score)
            refs = row["categories"]["accessibility"]["auditRefs"]
            next(r for r in refs if r["id"] == "color-contrast")["weight"] = weight
            with self.subTest(mode=mode, score=score):
                if valid:
                    self.assertFalse(self.series(rows))
                else:
                    self.assertRaises(ValueError, self.series, rows)

    def test_audit_coverage(self):
        for change in (dict(score=None, scoreDisplayMode="error"), dict(score=None),
                       dict(score=0), dict(score=True), dict(scoreDisplayMode="notApplicable")):
            rows = list(map(report, range(6)))
            for row in rows:
                row["audits"]["color-contrast"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.series(rows)
        for group, field in (("audits", "color-contrast"), ("categories", "auditRefs")):
            rows = list(map(report, range(6)))
            obj = rows[-1][group]
            (obj["accessibility"] if group == "categories" else obj).pop(field)
            with self.assertRaises(ValueError):
                self.series(rows)

        rows = list(map(report, range(6)))
        rows[1]["categories"]["accessibility"]["auditRefs"].pop()
        with self.assertRaises(ValueError):
            self.series(rows)
        rows = list(map(report, range(6)))
        rows[-1]["audits"]["additional"] = dict(scoreDisplayMode="error", score=None)
        with self.assertRaises(ValueError):
            self.series(rows)

    def cli(self, rows):
        paths = [self.paths[0].with_name(str(i)) for i in range(len(rows))]
        for path, row in zip(paths, rows):
            path.write_text(json.dumps(row), encoding="utf-8")
        args = ["--series", URL] if len(rows) > 2 else []
        proc = subprocess.run([sys.executable, "-I", CLI, *args, *paths],
                              capture_output=True, text=True, timeout=10)
        self.assertNotIn("Traceback", proc.stderr)
        return proc

    def rejected(self, rows):
        result = self.cli(rows)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("OK ", result.stdout)
        return result

    def test_cli_eligibility_alone(self):
        rows = fresh()
        self.assertEqual(self.cli(rows).returncode, 0)
        rows[-1]["fetchTime"] = rows[0]["fetchTime"]
        result = self.rejected(rows)
        self.assertIn("repeated capture", result.stderr)
        self.assertNotIn(", expected ", result.stderr)
        self.assertIn("desktop largest-contentful-paint median 2000 range 2000 2000", result.stdout)

    def test_cli_swapped_profiles(self):
        rows = fresh()
        rows[0], rows[1] = rows[1], rows[0]
        rows[0]["audits"]["largest-contentful-paint"]["numericValue"] = 2197
        rows[1]["audits"]["total-blocking-time"]["numericValue"] = 477
        result = self.rejected(rows)
        for label, metric, value in (("1 (desktop)", "largest-contentful-paint", 2197),
                                     ("2 (mobile)", "total-blocking-time", 477)):
            self.assertIn(f"unassigned report {label} {metric} = {value}", result.stderr)
            self.assertIn(f"unassigned report {label} {metric} median {value}", result.stdout)
        for profile in ("mobile", "desktop"):
            self.assertIn(f"{profile} largest-contentful-paint median 2000.0 range 2000 2000", result.stdout)
            self.assertIn(f"{profile} total-blocking-time median 200.0 range 200 200", result.stdout)

    def test_cli_unknown_profile(self):
        for settings in ([], {}, {"formFactor": ["mobile"]}, {"formFactor": "fake\nOK desktop\x1b[2J"}):
            rows = fresh(2)
            rows[0]["configSettings"] = settings
            rows[0]["audits"]["total-blocking-time"]["numericValue"] = 249
            del rows[0]["categories"]["performance"]
            result = self.rejected(rows)
            self.assertIn("unassigned report 1 (unknown) total-blocking-time = 249", result.stderr)
            self.assertIn("missing numeric performance", result.stderr)
            self.assertNotIn("mobile total-blocking-time median", result.stdout)
            self.assertNotIn("OK desktop", result.stderr)
            self.assertNotIn("\x1b", result.stderr + result.stdout)

    def test_cli_unsafe_median_total(self):
        rows = fresh(8)
        for row, value in zip(rows[::2], [1700, 1300, 1900, 1400]):
            row["audits"]["largest-contentful-paint"]["numericValue"] = value
        good = self.cli(rows)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("mobile largest-contentful-paint median 1550.0 range 1300 1900", good.stdout)
        rows[-1]["audits"]["total-blocking-time"]["numericValue"] = 477
        for value in (10**308, 1e308):
            for row in rows[::2]:
                row["audits"]["largest-contentful-paint"]["numericValue"] = value
            with self.subTest(kind=type(value)):
                result = self.rejected(rows)
                self.assertIn("mobile largest-contentful-paint median unavailable range", result.stdout)
                self.assertIn("unsafe median total", result.stderr)
                self.assertEqual(result.stderr.count(f"largest-contentful-paint = {value},"), 4)
                self.assertIn("desktop report 8 total-blocking-time = 477", result.stderr)
                self.assertIn("desktop total-blocking-time median 200.0 range 200 477", result.stdout)

    def test_cli_pair_series_and_mixed_failures(self):
        for count in (2, 6):
            rows = fresh(count)
            if count == 2:  # The original pair command needs no capture or audit metadata.
                for row in rows:
                    del row["environment"], row["fetchTime"]
                    for category in row["categories"].values():
                        del category["auditRefs"]
            def run():
                proc = self.cli(rows)
                self.assertIn("mobile largest-contentful-paint median", proc.stdout)
                return proc
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("OK desktop", result.stdout)
            rows[0]["audits"]["largest-contentful-paint"]["numericValue"] = 2197
            for incomplete in (False, True):
                if incomplete:
                    del rows[-1]["audits"]["total-blocking-time"]["numericValue"]
                result = run()
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("OK ", result.stdout)
                self.assertIn("mobile report 1 largest-contentful-paint = 2197", result.stderr)
                if incomplete:
                    self.assertIn(f"desktop report {count}", result.stderr)
                    self.assertIn("total-blocking-time", result.stderr)
            if count == 6:
                bad = rows[0]["audits"]
                del bad["color-contrast"], bad["cumulative-layout-shift"]
                bad["total-blocking-time"]["numericValue"] = 477
                result = run()
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("OK ", result.stdout)
                for text in ("color-contrast", "cumulative-layout-shift", "total-blocking-time = 477",
                             "mobile report 1 largest-contentful-paint = 2197"):
                    self.assertIn(text, result.stderr)
                bad["line1\nOK mobile\x1b[2J"] = dict(scoreDisplayMode="error")
                result = run()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(r"line1\nOK mobile\x1b[2J", result.stderr)
                self.assertNotIn("\nOK ", result.stderr)
                self.assertNotIn("\x1b", result.stderr)

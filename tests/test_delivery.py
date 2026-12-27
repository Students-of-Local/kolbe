# SPDX-License-Identifier: AGPL-3.0-only
"""Replays the lab evidence contract with a fixed observation clock."""
from datetime import datetime, timedelta, timezone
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


def stamp(delta):
    return (NOW + timedelta(seconds=delta)).isoformat().replace("+00:00", "Z")


def report(i):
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
    audits = {k: dict(score=1, scoreDisplayMode="numeric", numericValue=v) for k, v in api["limits"].items()}
    categories = {}
    for name, keys in (("performance", tuple(audits)), ("accessibility", ("color-contrast",)),
                       ("best-practices", ("doctype",)), ("seo", ("http-status-code",))):
        categories[name] = dict(score=api["scores"][name], auditRefs=[dict(id=k, weight=1) for k in keys])
        for k in keys:
            audits.setdefault(k, dict(score=1, scoreDisplayMode="binary"))
    audits["captions"] = dict(score=None, scoreDisplayMode="notApplicable")
    categories["accessibility"]["auditRefs"].append(dict(id="captions", weight=0))
    return dict(lighthouseVersion="13.0.1", environment=env, gatherMode="navigation",
                runWarnings=[], fetchTime=stamp(i-6), configSettings=cfg, requestedUrl=URL, finalUrl=URL,
                finalDisplayedUrl=URL, categories=categories, audits=audits)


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
        rows = [dict(report(i), lighthouseVersion="12.6.1") for i in range(6)]
        self.assertFalse(self.series(rows))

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

    def test_cli_pair_series_and_mixed_failures(self):
        for count in (2, 6):
            now = datetime.now(timezone.utc)
            rows = [dict(report(i), fetchTime=(now-timedelta(seconds=10-i)).strftime("%Y-%m-%dT%H:%M:%SZ"))
                    for i in range(count)]
            if count == 2:  # The original pair command needs no capture or audit metadata.
                for row in rows:
                    del row["environment"], row["fetchTime"]
                    for category in row["categories"].values():
                        del category["auditRefs"]
            def run():
                for path, row in zip(self.paths, rows):
                    path.write_text(json.dumps(row), encoding="utf-8")
                args = ["--series", URL] if count > 2 else []
                proc = subprocess.run([sys.executable, "-I", CLI, *args, *self.paths[:count]],
                                      capture_output=True, text=True, timeout=10)
                self.assertNotIn("Traceback", proc.stderr)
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

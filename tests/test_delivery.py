# SPDX-License-Identifier: AGPL-3.0-only
"""Replays the lab evidence contract with a fixed observation clock."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import runpy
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
    screen = dict(mobile=mobile, disabled=False, width=400 if mobile else 1300, height=820, deviceScaleFactor=1)
    cfg = dict(formFactor="mobile" if mobile else "desktop", screenEmulation=screen, locale="en",
               throttlingMethod="simulate", disableStorageReset=False,
               throttling=dict(rttMs=120, throughputKbps=1500, cpuSlowdownMultiplier=4))
    audits = {k: dict(numericValue=v) for k, v in api["limits"].items()}
    audits["http-status-code"] = dict(score=1)
    return dict(lighthouseVersion="13.1.0", environment=dict(hostUserAgent="test"), gatherMode="navigation",
                runWarnings=[], fetchTime=stamp(i-6), configSettings=cfg, requestedUrl=URL, finalUrl=URL,
                finalDisplayedUrl=URL, categories={k: dict(score=v) for k, v in api["scores"].items()}, audits=audits)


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
        for start, end in [(-86400, -84600), (-1740, 60)]:
            rows = [dict(report(i), fetchTime=stamp(start + i*360)) for i in range(6)]
            self.assertFalse(self.series(rows))
            rows[-1]["fetchTime"] = stamp(end+.001)
            self.assertRaises(ValueError, self.series, rows)
            rows[-1]["fetchTime"] = stamp(end-1)
            rows[0]["fetchTime"] = stamp(start-.001)
            if start == -86400:
                self.assertRaises(ValueError, self.series, rows)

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

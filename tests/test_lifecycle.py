# SPDX-License-Identifier: MIT
"""Example adapter and adversarial controls for the handle exercise."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/kolbe-systems/scripts/lifecycle.py"


def record(challenge, fault=None):
    """An incremental in-memory registry, independent of the history checker."""
    active, live, released = [0, 0, 0], set(), []
    rows = []
    for event in challenge["events"]:
        index, op, slot, handle = event
        if op == "open":
            active[slot] = handle
            live.add(handle)
        elif handle in live or fault == "twice":
            if op == "error" and fault == "leak":
                pass
            else:
                live.discard(handle)
                released.append(handle)
            if active[slot] == handle or fault == "erase" or (fault == "erase_error" and op == "error"):
                active[slot] = 0
            elif fault == "reclaim":
                live.discard(active[slot])
        rows.append({"event": event, "active": active.copy(), "live": sorted(live),
                     "released": released.copy()})
    return {"seed": challenge["seed"], "rows": rows}


def call(seed, capture=None):
    args = [sys.executable, "-I", "-B", str(SCRIPT), str(seed)]
    if capture is not None:
        args.append("--check")
    return subprocess.run(args, input=capture, text=True, capture_output=True, timeout=8)


class Lifetimes(unittest.TestCase):
    def setUp(self):
        self.seed = 7121
        result = call(self.seed)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.challenge = json.loads(result.stdout)
        self.capture = record(self.challenge)

    def reject(self, capture, reason):
        result = call(self.seed, capture if isinstance(capture, str) else json.dumps(capture))
        self.assertEqual(result.returncode, 2)
        self.assertIn(reason, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_mutants_and_recovery(self):
        for seed in [0, 7121, 2147483647]:
            self.seed = seed
            question = json.loads(call(seed).stdout)
            result = record(question)
            self.assertEqual(result["rows"][-1]["live"], [])
            self.assertEqual(result["rows"][-1]["active"], [0, 0, 0])
            self.assertEqual(call(seed, json.dumps(result)).returncode, 0)
            for mutation in ["erase", "leak", "twice", "reclaim", "erase_error"]:
                with self.subTest(seed=seed, mutation=mutation):
                    self.reject(record(question, mutation), "event ")
            self.assertEqual(call(seed, json.dumps(record(question))).returncode, 0)

    def test_other_faults_do_not_need_a_named_mode(self):
        rows = self.capture["rows"]
        # Resurrect a displaced handle after the newer handle completes.
        slot = rows[7]["event"][2]
        self.assertEqual(rows[7]["active"][slot], 0)
        rows[7]["active"][slot] = rows[2]["event"][3]
        self.reject(self.capture, "event 7: unexpected active")

    def test_boundaries_and_types(self):
        self.reject(record(json.loads(call(7122).stdout)), "seed")
        self.reject(dict(self.capture, answer=True), "shape")
        body = json.dumps(self.capture)
        self.reject('{"seed":7121,' + body[1:], "duplicate")
        self.reject(body.replace('"active": [', '"active": [false,', 1), "event ")
        self.reject(body.replace('"live": [1]', '"live": [1.0]', 1), "event 0: unexpected live")
        self.reject("[" * 3000, "invalid")
        self.reject(" " * 131073, "large")
        self.reject(dict(self.capture, seed=7121.0), "seed")
        rows = self.capture["rows"]
        self.reject(dict(self.capture, rows=rows[:-1]), "count")
        self.reject(dict(self.capture, rows=rows + rows[:1]), "count")
        rows[0]["live"] = [True]
        self.reject(self.capture, "event ")

    def test_equivalent_states_cannot_change_order(self):
        rows = self.capture["rows"]
        i = next(i for i in range(1, len(rows))
                 if all(rows[i][key] == rows[i-1][key] for key in ("live", "released", "active")))
        rows[i-1], rows[i] = rows[i], rows[i-1]
        self.reject(self.capture, "event ")
        rows[i] = rows[i-1]
        self.reject(self.capture, "event ")


def pairs():
    """Compare terminal cleanup alone with checking the full schedule."""
    results = []
    for seed in [419, 6313, 96191]:
        challenge = json.loads(call(seed).stdout)
        opened = sorted(h for _, op, _, h in challenge["events"] if op == "open")
        for fault in (None, "erase", "erase_error", "twice", "leak", "reclaim"):
            capture = record(challenge, fault)
            end = capture["rows"][-1]
            terminal = (end["active"] == [0, 0, 0] and not end["live"]
                        and sorted(end["released"]) == opened)
            run = call(seed, json.dumps(capture))
            if run.returncode and (run.returncode != 2 or "invalid recording: event " not in run.stderr):
                raise RuntimeError("checker failed outside the tested behavior")
            good = fault is None
            results.append({"id": f"{seed}-{fault or 'clean'}", "baseline_score": int(terminal == good),
                            "candidate_score": int((run.returncode == 0) == good)})
    return results


if __name__ == "__main__":
    if sys.argv[1:] == ["--pairs"]:
        print(json.dumps(pairs()))
    elif sys.argv[1:] == ["--record"]:
        print(json.dumps(record(json.load(sys.stdin))))
    else:
        unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline, single-writer release rehearsal. No external artifacts or real installations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(number, channel, target="local", defect=0):
    """A disposable app totals a saved document using the current scale setting."""
    revision = sha(f"{number}/{channel}/{target}/{defect}".encode())
    body = f"""import json
from pathlib import Path
root = Path(__file__).parent
scale = json.loads((root / "settings").read_bytes())["scale"]
items = json.loads((root / "document").read_bytes())
print(json.dumps(["{revision}", "{channel}", sum(items) * scale + {defect}]))
""".encode()
    meta = dict(app="total", target=target, build=number, channel=channel,
                revision=revision, size=len(body), digest=sha(body))
    return json.dumps(meta, sort_keys=True).encode(), body


BASE = build(1, "stable")
OLDER = build(2, "stable")
NIGHTLY = build(3, "nightly")
FOREIGN = build(4, "nightly", target="other")
UNTESTED = build(5, "nightly")
STABLE = build(6, "stable")
BROKEN = build(7, "nightly", defect=1)
# Exact, locally generated receipts stand in for independently verified approvals.
# A feed cannot supply its own approval. Only these synthetic programs can run.
APPROVED = {receipt: json.loads(receipt) for receipt, _ in (BASE, OLDER, NIGHTLY, FOREIGN, STABLE, BROKEN)}
RELEASES = {meta["digest"]: meta for meta in APPROVED.values()}


class Rejected(Exception):
    """A release, installation or health check failed."""


class Interrupted(Exception):
    """Simulate losing the updater process without any cleanup handlers."""


def replace(path, data):
    temp = path.with_suffix(".part")
    with temp.open("wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


class Installation:
    def __init__(self, root):
        self.root = root
        self.pointer = root / "selection"
        self.choice = root / "channel"

    def record(self, active, fallback=None):
        replace(self.pointer, json.dumps([active, fallback]).encode())

    def state(self):
        return json.loads(self.pointer.read_bytes())

    def run(self, digest):
        meta = RELEASES[digest]
        path = self.root / digest
        if sha(path.read_bytes()) != digest:
            raise Rejected("installed bytes changed")
        process = subprocess.run([sys.executable, "-I", "-B", str(path)],
                                 timeout=5, capture_output=True, check=True)
        output = json.loads(process.stdout)
        settings = json.loads((self.root / "settings").read_bytes())
        items = json.loads((self.root / "document").read_bytes())
        if output != [meta["revision"], meta["channel"], settings["scale"] * sum(items)]:
            raise Rejected("wrong installed revision, channel or saved result")
        return output

    def restart(self):
        active, fallback = self.state()
        # An interrupted first launch lacks a positive health receipt.
        if fallback is not None:
            result = self.run(fallback)
            self.record(fallback)
            return result
        return self.run(active)

    def update(self, receipt, payload, inject=lambda phase: None):
        active, pending = self.state()
        release = APPROVED.get(receipt)
        if pending or not release or release["target"] != "local":
            raise Rejected("pending recovery, unknown approval or wrong target")
        channel = self.choice.read_text()
        if release["channel"] != channel or release["build"] <= RELEASES[active]["build"]:
            raise Rejected("channel or release order")
        digest = release["digest"]
        quarantine = self.root / ("failed-" + digest)
        if quarantine.exists():
            raise Rejected("quarantined release")
        slot = self.root / digest
        if len(payload) != release["size"] or sha(payload) != digest:
            raise Rejected("download differs from approval")
        replace(slot, payload)
        inject("staged")
        if self.choice.read_text() != channel or self.state() != [active, None]:
            raise Rejected("stale selection")
        if quarantine.exists():
            raise Rejected("quarantined while staging")
        if APPROVED.get(receipt) != json.loads(receipt):
            raise Rejected("approval changed")
        if sha(slot.read_bytes()) != digest:
            raise Rejected("staged bytes changed")
        self.record(digest, active)
        # A recovery can supersede this activation, even with identical bytes.
        with self.pointer.open("rb") as pending:
            def confirm_owner():
                if not os.path.samestat(os.fstat(pending.fileno()), self.pointer.stat()):
                    raise Rejected("lost activation")
            inject("activated")
            confirm_owner()
            try:
                # Reserve failure state first. A full disk cannot turn a known
                # bad launch into an eligible retry after recovery.
                replace(quarantine, receipt)
                self.run(digest)
            except (Rejected, OSError, ValueError, subprocess.SubprocessError):
                confirm_owner()
                self.restart()
                raise
            confirm_owner()
            quarantine.unlink()
            self.record(digest)


class UpdateExercise(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = Installation(self.root)
        replace(self.app.choice, b"stable")
        replace(self.root / "settings", b'{"scale":2}')
        replace(self.root / "document", b'[2,3]')
        digest = sha(BASE[1])
        replace(self.root / digest, BASE[1])
        self.app.record(digest)

    def edit(self):
        replace(self.root / "settings", b'{"scale":3,"future":true}')
        replace(self.root / "document", b'[4,7]')

    def expect(self, package, preference, edited=False):
        app = Installation(self.root)
        actual = app.restart()
        info = json.loads(package[0])
        self.assertEqual(actual, [info["revision"], info["channel"], 33 if edited else 10])
        self.assertEqual(app.state(), [sha(package[1]), None])
        self.assertEqual(app.choice.read_text(), preference)
        self.assertEqual((self.root / "settings").read_bytes(),
                         b'{"scale":3,"future":true}' if edited else b'{"scale":2}')
        self.assertEqual((self.root / "document").read_bytes(), b'[4,7]' if edited else b'[2,3]')

    def test_stable_opt_in_and_forward_return(self):
        with self.assertRaises(Rejected):
            self.app.update(*NIGHTLY)
        self.expect(BASE, "stable")
        replace(self.app.choice, b"nightly")
        self.app.update(*NIGHTLY)
        self.expect(NIGHTLY, "nightly")
        self.edit()
        replace(self.app.choice, b"stable")
        with self.assertRaises(Rejected):
            self.app.update(*OLDER)
        self.expect(NIGHTLY, "stable", edited=True)
        self.app.update(*STABLE)
        self.expect(STABLE, "stable", edited=True)
        self.expect(STABLE, "stable", edited=True)

    def test_bad_download_never_activates(self):
        replace(self.app.choice, b"nightly")
        meta, body = NIGHTLY
        bad = [(b"{", body), (meta, body[:-1]), (meta, body[:-1] + b"!"),
               (meta, STABLE[1]), (meta.replace(b"nightly", b"stable"), body), FOREIGN, UNTESTED]
        for i, package in enumerate(bad):
            with self.subTest(case=i):
                with self.assertRaises(Rejected):
                    self.app.update(*package, inject=self.fail)
                self.expect(BASE, "nightly")

    def test_consent_withdrawn_during_staging(self):
        replace(self.app.choice, b"nightly")

        def withdraw(phase):
            self.assertEqual(phase, "staged")
            replace(self.app.choice, b"stable")
            self.edit()

        with self.assertRaises(Rejected):
            self.app.update(*NIGHTLY, inject=withdraw)
        self.expect(BASE, "stable", edited=True)

    def test_withdrawn_release_cannot_activate(self):
        receipt, _ = STABLE

        def revoke(phase):
            self.assertEqual(phase, "staged")
            self.edit()
            self.addCleanup(APPROVED.__setitem__, receipt, APPROVED.pop(receipt))

        with self.assertRaisesRegex(Rejected, "approval changed"):
            self.app.update(*STABLE, inject=revoke)
        self.expect(BASE, "stable", edited=True)

    def test_interrupt_before_activation(self):
        self.interrupt_and_retry("staged")

    def test_interrupt_after_activation(self):
        self.interrupt_and_retry("activated")

    def interrupt_and_retry(self, cut):
        replace(self.app.choice, b"nightly")

        def stop(phase):
            if phase == cut:
                self.edit()
                raise Interrupted
        with self.assertRaises(Interrupted):
            self.app.update(*NIGHTLY, inject=stop)
        expected = [sha(NIGHTLY[1]), sha(BASE[1])] if cut == "activated" else [sha(BASE[1]), None]
        self.assertEqual(self.app.state(), expected)
        self.expect(BASE, "nightly", edited=True)
        self.expect(BASE, "nightly", edited=True)
        Installation(self.root).update(*NIGHTLY)
        self.expect(NIGHTLY, "nightly", edited=True)

    def test_successful_process_with_wrong_result_rolls_back(self):
        replace(self.app.choice, b"nightly")
        self.app.update(*NIGHTLY)

        def modify(phase):
            if phase == "activated":
                self.edit()

        with self.assertRaisesRegex(Rejected, "saved result"):
            self.app.update(*BROKEN, inject=modify)
        self.assertEqual(self.app.state(), [sha(NIGHTLY[1]), None])
        self.expect(NIGHTLY, "nightly", edited=True)
        # A new process receiving the same approved artifact must leave it quarantined.
        with self.assertRaisesRegex(Rejected, "quarantined"):
            Installation(self.root).update(*BROKEN, inject=self.fail)
        self.expect(NIGHTLY, "nightly", edited=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

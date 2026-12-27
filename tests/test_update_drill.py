# SPDX-License-Identifier: MIT
"""Run the offline rehearsal plus independent failures at the handoff boundary."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/kolbe-reliability/scripts/update_drill.py"
spec = importlib.util.spec_from_file_location("update_drill", SCRIPT)
drill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drill)


class Handoffs(drill.UpdateExercise):
    def test_verified_stage_replaced_before_activation(self):
        drill.replace(self.app.choice, b"nightly")

        def replace_stage(phase):
            self.assertEqual(phase, "staged")
            drill.replace(self.root / drill.sha(drill.NIGHTLY[1]), drill.BASE[1])

        with self.assertRaisesRegex(drill.Rejected, "staged bytes"):
            self.app.update(*drill.NIGHTLY, inject=replace_stage)
        self.assertEqual(self.app.state(), [drill.sha(drill.BASE[1]), None])
        self.expect(drill.BASE, "nightly")

    def test_competing_commit_wins_and_repeat_is_inert(self):
        def newer(phase):
            self.assertEqual(phase, "staged")
            self.edit()
            drill.Installation(self.root).update(*drill.STABLE)

        with self.assertRaisesRegex(drill.Rejected, "stale selection"):
            self.app.update(*drill.OLDER, inject=newer)
        with self.assertRaises(drill.Rejected):
            self.app.update(*drill.STABLE, inject=self.fail)
        self.expect(drill.STABLE, "stable", edited=True)

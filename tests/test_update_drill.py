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

    def test_quarantine_while_another_copy_waits(self):
        drill.replace(self.app.choice, b"nightly")
        self.app.update(*drill.NIGHTLY)

        def compete(phase):
            self.assertEqual(phase, "staged")
            self.edit()
            with self.assertRaisesRegex(drill.Rejected, "wrong installed"):
                drill.Installation(self.root).update(*drill.BROKEN)

        with self.assertRaisesRegex(drill.Rejected, "quarantined"):
            self.app.update(*drill.BROKEN, inject=compete)
        self.expect(drill.NIGHTLY, "nightly", edited=True)

    def test_health_completion_lost_ownership(self):
        def supersede(phase):
            if phase == "activated":
                current = drill.Installation(self.root)
                current.restart()
                self.edit()
                current.update(*drill.STABLE)

        with self.assertRaisesRegex(drill.Rejected, "lost activation"):
            self.app.update(*drill.OLDER, inject=supersede)
        self.expect(drill.STABLE, "stable", edited=True)

    def test_no_first_launch_without_room_for_failure_record(self):
        from unittest.mock import patch
        write = drill.replace

        def no_space(path, data):
            if path.name.startswith("failed-"):
                raise OSError("full")
            write(path, data)

        drill.replace(self.app.choice, b"nightly")
        self.edit()
        with patch.object(drill, "replace", no_space), patch.object(self.app, "run", wraps=self.app.run) as run:
            with self.assertRaisesRegex(OSError, "full"):
                self.app.update(*drill.BROKEN)
            self.assertNotIn((drill.sha(drill.BROKEN[1]),), [c.args for c in run.call_args_list])
        self.expect(drill.BASE, "nightly", edited=True)
        with self.assertRaises(drill.Rejected):
            self.app.update(*drill.BROKEN)
        with self.assertRaisesRegex(drill.Rejected, "quarantined"):
            drill.Installation(self.root).update(*drill.BROKEN, inject=self.fail)
        self.expect(drill.BASE, "nightly", edited=True)

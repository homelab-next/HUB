"""Step 10 of the executor (docs/executor.md, section 11): `hub loop run --launch` launches and stops; it never waits and never takes back by itself."""

import sys
import unittest

from hublib import phasedoc, runner
from tests.exec.scene import Scene
from tests.support import inproc, inproc_json, write
from tests.test_runner import STAND_IN

T = "2026-12-13T10:00:00Z"
TS = ["--made-at", T, "--made-at", "2026-12-13T10:05:00Z"]


def commands_of(s):
    """A table of commands whose modules are stand-ins that only answer `describe`: the loop stops at the first thing owed before any is run."""
    script = write(s.folder, "module.py", STAND_IN)
    rows = [f'{token} = ["{sys.executable}", "-B", "{script}", "{token}", "{phasedoc.REVISION}", "{phasedoc.PATCH}"]' for token in ("plans", "goals", "s2t", "eval", "learn")]
    return write(s.folder, "commands.toml", "\n".join(rows) + "\n")


def lr(s, *more, launch=True, want=(0,)):
    code, out, err = inproc(["loop", "run", s.case, *TS, "--commands", commands_of(s), *(["--launch", "--adapters", s.table] if launch else []), *more])
    assert code in want, (code, out, err)
    return code, out


def calls(s):
    return {k: s.marks(k) for k in ("launch", "act", "notify")}


class LoopRun(unittest.TestCase):
    def test_without_the_option_no_adapter_is_ever_called_and_nothing_is_launched(self):
        s = Scene(self)
        s.authority(listing=s.launch_list(), levels=(), kit=None)
        before = s.snapshot()
        code, out = lr(s, launch=False)
        self.assertEqual(calls(s), {"launch": [], "act": [], "notify": []})
        self.assertEqual(s.snapshot(), before)

    def test_with_no_list_it_writes_the_brief_files_the_request_and_stops_at_owed_executions_by_the_owner(self):
        s = Scene(self)
        code, out = lr(s)
        self.assertIn("owed executions by the owner", out)
        self.assertEqual([m.split()[0] for m in s.marks("launch")], ["describe", "describe"])
        self.assertTrue((s.case / "briefs" / "only_20261213T100000Z" / "brief.json").is_file())
        self.assertTrue([f for f in s.files() if f.startswith("exec/requests/")])
        self.assertFalse([f for f in s.files() if f.startswith(("exec/claims", "exec/runs"))])
        self.assertFalse((s.case.parent.parent / "work").exists())

    def test_with_a_list_it_makes_one_launch_and_stops_and_never_takes_back(self):
        s = Scene(self, launch_extra={"back-file": "NOTE.txt=hello"})
        s.authority(listing=s.launch_list(), levels=(), kit=None)
        code, out = lr(s, "--by", "model:conductor", "--as-role", "loop-manager", "--entry", "ACT-L-01")
        self.assertEqual([m.split()[0] for m in s.marks("launch")].count("start"), 1)
        self.assertIn("start called once", out)
        self.assertFalse((s.case / "backs").exists() and list((s.case / "backs").iterdir()))
        self.assertFalse([f for f in s.files() if f.startswith("exec/events")])           # it asked nothing of the launch either
        again = lr(s, "--by", "model:conductor", "--as-role", "loop-manager", "--entry", "ACT-L-01")[1]
        self.assertEqual([m.split()[0] for m in s.marks("launch")].count("start"), 1)     # the step has a launch that has not ended: nothing more is started
        self.assertIn("not known to have ended", again)

    def test_a_manual_loop_asks_whatever_the_list_says(self):
        s = Scene(self, loop_mode="manual")
        s.authority(listing=s.launch_list(), levels=(), kit=None)
        code, out = lr(s, "--by", "model:conductor", "--as-role", "loop-manager", "--entry", "ACT-L-01")
        self.assertNotIn("start", [m.split()[0] for m in s.marks("launch")])
        self.assertIn("owed executions by the owner", out)

    def test_a_person_step_launches_nothing(self):
        s = Scene(self, shape="person", role="operator")
        code, out = lr(s)
        self.assertNotIn("start", [m.split()[0] for m in s.marks("launch")])
        self.assertEqual(s.marks("launch"), [])
        self.assertIn("a person", out)

    def test_with_no_time_left_it_stops_and_says_so(self):
        from hublib.executor import launching
        s = Scene(self)
        from hublib import case as case_module
        case = case_module.Case.open(s.case)
        lines = launching.after_stop(case, case.loop(), runner.load_commands(None, None), ["2026-12-13T10:00:00Z"], 1, type("A", (), {"adapters": str(s.table), "context": None, "by": None,
                                                                                                                                    "as_role": None, "entry": None, "dry_run": False})())
        self.assertTrue(any("no time was given for the launch" in l for l in lines), lines)
        self.assertEqual(s.marks("launch"), [])

    def test_a_dry_run_starts_nothing_and_writes_nothing(self):
        s = Scene(self)
        s.authority(listing=s.launch_list(), levels=(), kit=None)
        s.brief()
        before = s.snapshot()
        code, out, err = inproc(["loop", "run", s.case, "--made-at", T, "--launch", "--adapters", s.table, "--dry-run", "--by", "model:conductor", "--as-role", "loop-manager"])
        self.assertEqual(code, 0, err)
        self.assertEqual((s.snapshot(), calls(s)), (before, {"launch": [], "act": [], "notify": []}))
        self.assertIn("dry run", out)


if __name__ == "__main__":
    unittest.main()

"""Step 7 of the executor (docs/executor.md, section 11): `hub exec launch`, `status --ask`, `stop`, the events and `hub doer back --launch`."""

import json
import os
import unittest

from hublib.executor import records as xr
from tests.exec.scene import RUN_AT, REQ_AT, Scene
from tests.support import inproc, inproc_json, tmp

T3, T4 = "2026-12-13T11:00:00Z", "2026-12-13T11:30:00Z"


def launching(test, **kw):
    s = Scene(test, **kw)
    s.brief()
    s.authority(listing=s.launch_list(), levels=(), kit=None)
    return s


class Launch(unittest.TestCase):
    def test_a_person_step_starts_nothing_and_writes_nothing(self):
        s = Scene(self, shape="person", role="operator")
        s.brief()
        before = s.snapshot()
        code, said = s.launch(want=(3,))
        self.assertEqual(code, 3)
        self.assertEqual((s.snapshot(), s.marks("launch")), (before, []))

    def test_a_go_is_one_start_and_what_is_handed_is_the_brief_byte_for_byte(self):
        s = launching(self)
        code, said = s.launch()
        self.assertEqual(code, 0, said)
        self.assertEqual([m.split()[0] for m in s.marks("launch")].count("start"), 1)
        run = said["data"]["exec"]
        self.assertEqual((run["kind"], run["state"], run["verb"], run["answer"]["state"]), ("launch", "started", "start", "running"))
        self.assertEqual(xr.exec_problems(run), [])
        self.assertEqual(run["gate"]["loop_mode"], "semi")
        work = s.work_of(run["id"])
        self.assertEqual(sorted(p.name for p in work.iterdir()), ["back", "in", "request.json"])
        self.assertEqual(list((work / "back").iterdir()), [])
        brief = s.case / "briefs" / "only_20261212T100000Z"
        for path in brief.rglob("*"):
            if path.is_file():
                self.assertEqual((work / "in" / path.relative_to(brief)).read_bytes(), path.read_bytes())
        self.assertEqual({h["name"] for h in run["handed"]}, {"request.json", *{f"in/{p.relative_to(brief).as_posix()}" for p in brief.rglob("*") if p.is_file()}})
        self.assertIn(f"exec/answers/{run['id']}.start.json", s.files())

    def test_a_swarm_and_a_graph_are_one_start_with_the_group_in_in(self):
        from tests.test_doers import SWEEP_CELL
        for shape in ("curated-swarm", "graph"):
            with self.subTest(shape):
                s = Scene(self, shape=shape, group="group.sweep-cell")
                (s.case / "inputs" / "loadout").mkdir(parents=True, exist_ok=True)
                (s.case / "inputs" / "loadout" / "group.sweep-cell.toml").write_text(SWEEP_CELL, encoding="utf-8")
                s.brief()
                s.authority(listing=s.launch_list(), levels=(), kit=None)
                code, said = s.launch()
                self.assertEqual(code, 0, said)
                self.assertEqual([m.split()[0] for m in s.marks("launch")].count("start"), 1)
                run = said["data"]["exec"]
                self.assertTrue((s.work_of(run["id"]) / "in" / "copies" / "group.sweep-cell.toml").is_file())
                self.assertEqual(said["data"]["request"]["doer"]["group"], "group.sweep-cell")

    def test_a_launcher_that_does_not_declare_the_shape_is_refused(self):
        s = launching(self, shapes="graph")
        code, said = s.launch(want=(1,))
        self.assertEqual(code, 1)
        self.assertIn("does not declare the shape", json.dumps(said))
        self.assertNotIn("start", [m.split()[0] for m in s.marks("launch")])

    def test_status_without_ask_calls_nothing_and_a_launch_is_not_known_to_have_ended(self):
        s = launching(self)
        code, said = s.launch()
        exe = said["data"]["exec"]["id"]
        calls = list(s.marks("launch"))
        code, out, err = inproc(["exec", "status", s.case, "--adapters", s.table])
        self.assertEqual(code, 0, err)
        self.assertEqual(s.marks("launch"), calls)
        self.assertIn(f"launched  {exe}  only by agent-desk for agent-r (single-agent)", out)
        self.assertIn("not known to have ended", out)

    def test_status_ask_calls_status_once_and_writes_one_event(self):
        s = launching(self)
        exe = s.launch()[1]["data"]["exec"]["id"]
        before = len(s.marks("launch"))
        code, said = s.x("status", s.case, exe, "--ask", "--made-at", T3)
        self.assertEqual(code, 0, said)
        self.assertEqual([m.split()[0] for m in s.marks("launch")[before:]], ["status"])
        event = s.record(f"exec/events/{exe}.1.json")
        self.assertEqual(xr.event_problems(event), [])
        self.assertEqual((event["what"], event["by"], event["ended"], event["answer"]["state"]), ("status", None, False, "running"))
        self.assertIn(f"exec/answers/{exe}.status.1.json", s.files())
        code, out, _ = inproc(["exec", "status", s.case, "--adapters", s.table])
        self.assertIn("not known to have ended", out)

    def test_status_ask_needs_a_time_and_a_launch(self):
        s = launching(self)
        exe = s.launch()[1]["data"]["exec"]["id"]
        self.assertEqual(s.x("status", s.case, exe, "--ask", want=(2,))[0], 2)
        self.assertEqual(s.x("status", s.case, "--ask", "--made-at", T3, want=(2,))[0], 2)

    def test_stop_needs_no_decision_records_who_asked_and_ends_the_launch(self):
        s = launching(self)
        exe = s.launch()[1]["data"]["exec"]["id"]
        os.remove(s.case / "records" / "authority" / "list.json")                 # no list: stop passes no gate
        code, said = s.x("stop", s.case, exe, "--made-at", T3, "--by", "model:helper", "--reason", "the owner asked")
        self.assertEqual(code, 0, said)
        event = s.record(f"exec/events/{exe}.1.json")
        self.assertEqual((event["what"], event["by"], event["reason"], event["ended"], event["answer"]["state"]), ("stop", "model:helper", "the owner asked", True, "stopped"))
        code, out, _ = inproc(["exec", "status", s.case, "--adapters", s.table])
        self.assertNotIn("launched ", out)

    def test_a_stop_the_adapter_does_not_confirm_is_said_so(self):
        s = launching(self, launch_extra={"state": "unknown"})
        exe = s.launch()[1]["data"]["exec"]["id"]
        code, out, err = inproc(["exec", "stop", s.case, exe, "--made-at", T3, "--by", "person:owner", "--adapters", s.table])
        self.assertEqual(code, 0, err)
        self.assertIn("stop asked, not confirmed", out)
        self.assertFalse(s.record(f"exec/events/{exe}.1.json")["ended"])
        code, out, _ = inproc(["exec", "status", s.case, "--adapters", s.table])
        self.assertIn("not known to have ended; stop asked, not confirmed", out)

    def test_stop_in_a_dry_run_calls_nothing_and_writes_nothing(self):
        s = launching(self)
        exe = s.launch()[1]["data"]["exec"]["id"]
        before = (s.snapshot(), s.marks("launch"))
        code, said = s.x("stop", s.case, exe, "--made-at", T3, "--by", "person:owner", "--dry-run")
        self.assertEqual((s.snapshot(), s.marks("launch")), before)

    def test_what_is_in_back_is_taken_exactly_as_a_folder_would_be(self):
        s = launching(self, launch_extra={"back-file": "NOTE.txt=hello from the stand-in"})
        exe = s.launch()[1]["data"]["exec"]["id"]
        work_back = s.work_of(exe) / "back"
        self.assertEqual([p.name for p in work_back.iterdir()], ["NOTE.txt"])
        copy = tmp(self)
        (copy / "NOTE.txt").write_text((work_back / "NOTE.txt").read_text(encoding="utf-8"), encoding="utf-8")
        a = inproc_json(["doer", "back", s.case, "--launch", exe, "--made-at", T4, "--dry-run"])
        b = inproc_json(["doer", "back", s.case, copy, "--made-at", T4, "--dry-run"])
        self.assertEqual(a[1]["data"]["back"]["files"], b[1]["data"]["back"]["files"])
        self.assertEqual(a[1]["data"]["back"]["launch"], exe)
        self.assertNotIn("launch", b[1]["data"]["back"])
        code, said, _ = inproc_json(["doer", "back", s.case, "--launch", exe, "--made-at", T4])
        self.assertEqual(code, 0)
        self.assertEqual(s.record("backs/only_20261213T113000Z.json")["launch"], exe)
        self.assertTrue((s.case / "inputs" / "handed-back" / "only_20261213T113000Z" / "NOTE.txt").is_file())
        self.assertFalse([f for f in s.files() if f.startswith("exec/events")])       # taking back writes no event

    def test_back_wants_a_folder_or_a_launch_not_both_and_not_neither(self):
        s = launching(self)
        exe = s.launch()[1]["data"]["exec"]["id"]
        self.assertEqual(inproc(["doer", "back", s.case, "--made-at", T4])[0], 2)
        self.assertEqual(inproc(["doer", "back", s.case, tmp(self), "--launch", exe, "--made-at", T4])[0], 2)
        self.assertEqual(inproc(["doer", "back", s.case, "--launch", "exe-000000000000", "--made-at", T4])[0], 1)


if __name__ == "__main__":
    unittest.main()

"""Step 9 of the executor (docs/executor.md, section 11): `hub exec replay` and the line of `hub case replay`. A replay calls no adapter: the stand-ins' mark
files prove it."""

import json
import os
import unittest

from hublib import records as spine
from tests.exec import gatecase
from tests.exec.scene import ACTION, RUN_AT, Scene
from tests.support import inproc, inproc_json, tmp, write


def walked(test, **kw):
    """The walk of section 7: asks at routine, a person's level record, a go with notices; then a launch under another entry."""
    s = Scene(test, notifier=True, **kw)
    s.authority(listing=_both(s), levels=())
    code, asked = s.act()
    s.authority(listing=_both(s))
    code, ran = s.x("run", s.case, asked["data"]["request"]["id"], "--made-at", RUN_AT, "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01")
    assert code == 0, ran
    s.brief()
    code, launched = s.launch(at="2026-12-13T11:00:00Z")
    assert code == 0, launched
    s.x("status", s.case, launched["data"]["exec"]["id"], "--ask", "--made-at", "2026-12-13T11:10:00Z")
    return s, ran["data"]["exec"], launched["data"]["exec"]


def _both(s):
    listing = s.launch_list()
    listing["action"] = [*gatecase.actions()["action"], *listing["action"]]
    listing["restraint"] = []
    return listing


def replay(s, out=None):
    out = out or tmp(s.test) / "out"
    code, said = s.x("replay", s.case, "--out", out, want=(0, 1), table=False)
    return code, said, out


class Replay(unittest.TestCase):
    def test_the_walk_replays_identically_and_calls_no_adapter(self):
        s, run, launched = walked(self)
        marks = {k: list(s.marks(k)) for k in ("launch", "act", "notify")}
        before = s.snapshot()
        code, said, out = replay(s)
        self.assertEqual(code, 0, said)
        self.assertEqual({k: s.marks(k) for k in marks}, marks)
        self.assertEqual(s.snapshot(), before)                                          # a replay writes nothing in the case
        self.assertTrue((out / "exec" / "runs" / f"{run['id']}.json").is_file())
        self.assertEqual((out / "exec" / "runs" / f"{run['id']}.json").read_bytes(), (s.case / "exec" / "runs" / f"{run['id']}.json").read_bytes())
        self.assertEqual(said["data"]["lines"][-1], "identical")

    def test_a_replay_takes_no_adapters_option(self):
        s, run, launched = walked(self)
        code, out, err = inproc(["exec", "replay", s.case, "--out", tmp(self) / "o", "--adapters", s.table])
        self.assertEqual(code, 2)

    def test_the_same_case_replays_to_the_same_bytes(self):
        s, run, launched = walked(self)
        a = replay(s)[2]
        b = replay(s)[2]
        names = sorted(p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file())
        self.assertEqual(names, sorted(p.relative_to(b).as_posix() for p in b.rglob("*") if p.is_file()))
        for name in names:
            self.assertEqual((a / name).read_bytes(), (b / name).read_bytes())

    def named(self, s, what):
        code, said, out = replay(s)
        self.assertEqual(code, 1, said)
        self.assertTrue(any(what in line for line in said["error"]["problems"] + [said["error"]["message"]]), said)

    def test_a_kept_answer_changed_is_named(self):
        s, run, _ = walked(self)
        path = s.case / run["answer"]["file"]
        path.write_text(path.read_text(encoding="utf-8").replace('"done"', '"failed"').replace('"ok": true', '"ok": false'), encoding="utf-8")
        self.named(s, "kept answer")

    def test_a_decision_removed_is_named_and_the_gate_no_longer_says_go(self):
        s, run, _ = walked(self)
        for d in run["gate"]["decisions"]:
            os.remove(s.case / "records" / "decisions" / f"{d['id']}.json")
        self.named(s, "the decision")
        self.named(s, "the gate no longer says go")

    def test_the_list_changed_is_named(self):
        s, run, _ = walked(self)
        path = s.case / "records" / "authority" / "list.json"
        listing = json.loads(path.read_text(encoding="utf-8"))
        listing["action"][0]["what"] = "something else"
        path.write_text(json.dumps(listing), encoding="utf-8")
        self.named(s, "the list ACTIONS-0002")

    def test_a_brief_file_changed_is_named(self):
        s, run, launched = walked(self)
        (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").write_text("changed\n", encoding="utf-8")
        self.named(s, "a brief file changed")

    def test_a_claim_with_no_record_is_named(self):
        s, run, _ = walked(self)
        os.remove(s.case / "exec" / "runs" / f"{run['id']}.json")
        self.named(s, "a claim with no record")

    def test_a_record_with_no_claim_is_named(self):
        s, run, _ = walked(self)
        os.remove(s.case / "exec" / "claims" / run["request"]["id"])
        self.named(s, "a record with no claim")

    def test_a_kept_output_changed_is_named(self):
        s, run, _ = walked(self)
        (s.case / run["outputs"]["kept"][0]["path"]).write_text("tampered\n", encoding="utf-8")
        self.named(s, "a kept output changed")

    def test_out_must_be_new(self):
        s, run, _ = walked(self)
        folder = tmp(self)
        write(folder, "x", "y")
        self.assertEqual(inproc(["exec", "replay", s.case, "--out", folder])[0], 2)

    def test_hub_case_replay_adds_one_line_about_executions_only_where_there_are_some(self):
        s, run, launched = walked(self)
        code, out, err = inproc(["case", "replay", s.case, "--out", tmp(self) / "r", "--dry-run"])
        self.assertEqual(code, 0, err)
        self.assertIn("2 execution(s) are not run again: hub exec replay checks their records", out)
        bare = Scene(self)
        code, out, err = inproc(["case", "replay", bare.case, "--out", tmp(self) / "r2", "--dry-run"])
        self.assertNotIn("not run again", out)

    def test_the_executions_line_is_printed_when_replay_of_the_case_fails_too(self):
        s, run, launched = walked(self)
        line = "2 execution(s) are not run again: hub exec replay checks their records"
        folder = tmp(self)
        write(folder, "x", "y")                                                         # --out not empty: replay stops, exit 2
        code, out, err = inproc(["case", "replay", s.case, "--out", folder])
        self.assertEqual(code, 2)
        self.assertIn(line, out + err)
        code, said, err = inproc_json(["case", "replay", s.case, "--out", folder])
        self.assertIn(line, json.dumps(said))
        victim = next((s.case / "runs").iterdir()) if (s.case / "runs").is_dir() else None   # a run record that cannot be used: replay exits 1
        if victim is not None:
            victim.write_text("not json\n", encoding="utf-8")
            code, out, err = inproc(["case", "replay", s.case, "--out", tmp(self) / "r3"])
            self.assertNotEqual(code, 0)
            self.assertIn(line, out + err)


if __name__ == "__main__":
    unittest.main()

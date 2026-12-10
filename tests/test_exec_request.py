"""Step 3 of the executor (docs/executor.md, section 11): requests (pure) and `hub exec launch` / `hub exec act` with `--dry-run` only."""

import hashlib
import json
import os
import unittest
from unittest import mock

from hublib import case as case_module
from hublib.executor import records as xr
from tests.exec import make
from tests.support import inproc, tmp, write
from tests.test_doers import Doing, MADE

AT = "2026-12-13T10:00:00Z"
KIT = {"schema": "loadout-kit/1", "library": "loadout", "role": "role.incident-responder",
       "actions": [{"id": "action.isolate-workstation", "state": "approved-stated", "action_effect": "changes", "gate": "approve", "reversible": "true"},
                   {"id": "action.wipe", "state": "draft", "action_effect": "destructive", "gate": "two-person", "reversible": "unknown"}]}
ROLE_ONLY = {"schema": "loadout-record/1", "kind": "role", "id": "role.incident-responder", "actions": ["action.isolate-workstation"]}


class Scene(Doing):
    """A case whose loop stands at a step with a doer that is not a person, one stand-in launcher and one stand-in action adapter, listed in a table."""

    def __init__(self, test, shape="single-agent", role="agent-r", group=None):
        super().__init__(test, role=role, shape=shape, group=group)
        self.folder, self.script = make.standin(test, "agent-desk")
        self.act_folder, self.act_script = make.standin(test, "containment")
        self.table = write(self.folder, "adapters.toml", make.table_text([("launch", "agent-desk", self.script, 10, []), ("act", "containment", self.act_script, 10, [])]))

    def x(self, *argv, want=(0, 3), table=True):
        code, out, err = inproc(["exec", *argv, "--json", *(["--adapters", str(self.table)] if table else [])])
        test = self.test
        test.assertIn(code, want, (out, err))
        return code, json.loads(out)

    def snapshot(self):
        """Every file of the case with its hash, and the stand-ins' marks."""
        out = {}
        for p in sorted(self.case.rglob("*")):
            out[p.relative_to(self.case).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
        return out, make.marks(self.script), make.marks(self.act_script)


class Launch(unittest.TestCase):
    def test_a_dry_run_makes_the_request_from_the_brief_and_changes_nothing_and_calls_no_adapter(self):
        s = Scene(self)
        s.brief()
        before = s.snapshot()
        code, said = s.x("launch", s.case, "--made-at", AT, "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(s.snapshot(), before)                                   # the case is byte for byte as it was
        self.assertEqual(before[1:], ([], []))                                   # nothing was called, not even describe
        request = said["data"]["request"]
        self.assertEqual(xr.problems(request), [])
        self.assertEqual((request["kind"], request["verb"], request["word"], request["step"]), ("launch", "start", "agent-desk", "only"))
        self.assertEqual(request["doer"], {"role": "agent-r", "shape": "single-agent", "group": None})
        self.assertEqual((request["by"], request["as_role"], request["role_is"], request["reason"], request["params"]),
                         (None, None, "a stated claim, not checked", None, {}))
        self.assertEqual(request["brief"]["folder"], "briefs/only_20261212T100000Z")
        self.assertEqual(request["adapter"], {"name": "agent-desk", "kind": "launch", "version": None, "describe_sha256": None})

    def test_every_file_of_the_brief_is_named_with_its_hash(self):
        s = Scene(self)
        s.brief()
        request = s.x("launch", s.case, "--made-at", AT, "--dry-run")[1]["data"]["request"]
        folder = s.case / "briefs" / "only_20261212T100000Z"
        on_disk = {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file()}
        self.assertEqual({i["name"]: i["sha256"] for i in request["inputs"]}, on_disk)
        self.assertIn("brief.md", on_disk)
        for i in request["inputs"]:
            self.assertEqual((i["kind"], i["path"]), ("brief-file", f"briefs/only_20261212T100000Z/{i['name']}"))
        self.assertEqual([i["path"] for i in request["inputs"]], sorted(i["path"] for i in request["inputs"]))

    def test_same_inputs_same_bytes_and_another_time_another_hash(self):
        s = Scene(self)
        s.brief()
        a = inproc(["exec", "launch", str(s.case), "--made-at", AT, "--dry-run", "--json", "--adapters", str(s.table)])
        b = inproc(["exec", "launch", str(s.case), "--made-at", AT, "--dry-run", "--json", "--adapters", str(s.table)])
        self.assertEqual(a[1], b[1])
        c = s.x("launch", s.case, "--made-at", "2026-12-13T10:00:01Z", "--dry-run")[1]["data"]["request"]
        self.assertNotEqual(c["sha256"], json.loads(a[1])["data"]["request"]["sha256"])
        self.assertEqual(c["inputs"], json.loads(a[1])["data"]["request"]["inputs"])

    def test_the_dry_run_says_what_would_be_handed_over_and_to_whom(self):
        s = Scene(self)
        s.brief()
        code, out, _ = inproc(["exec", "launch", str(s.case), "--made-at", AT, "--dry-run", "--adapters", str(s.table)])
        self.assertEqual(code, 0)
        for word in ("agent-desk", "verb start", "would hand over request.json", "would hand over in/brief.md", "would hand over back/ (empty)", "describe is not called"):
            self.assertIn(word, out)
        self.assertNotIn(str(s.script), out)
        self.assertNotIn(str(s.work), out)

    def test_a_person_step_makes_no_request_and_starts_nothing_and_writes_nothing(self):
        s = Scene(self, role="operator", shape="person")
        s.brief()
        before = s.snapshot()
        for extra in (["--dry-run"], []):
            code, said = s.x("launch", s.case, "--made-at", AT, *extra)
            self.assertEqual(code, 3)
            self.assertIsNone(said["data"]["request"])
            self.assertIn("the doer of only is a person", said["data"]["why"])
        self.assertEqual(s.snapshot(), before)
        code, said = s.x("launch", s.case, "--made-at", AT, "--dry-run", table=False)               # with no table at all it says the same
        self.assertEqual(code, 3)

    def test_without_dry_run_an_adapter_that_is_not_usable_makes_no_request_and_writes_nothing(self):
        s = Scene(self)                                                          # these stand-ins are the older ones: their describe names another kind
        s.brief()
        before = s.snapshot()
        code, said = s.x("launch", s.case, "--made-at", AT, want=(1,))
        self.assertEqual(code, 1)
        self.assertEqual(s.snapshot()[0], before[0])

    def test_refusals_say_why(self):
        s = Scene(self)
        code, said = s.x("launch", s.case, "--made-at", AT, "--dry-run", want=(1,))                 # no brief yet
        self.assertIn("no brief for only", said["error"]["message"])
        s.brief()
        self.assertEqual(s.x("launch", s.case, "--made-at", "now", "--dry-run", want=(2,))[0], 2)
        self.assertEqual(s.x("launch", s.case, "--step", "nosuch", "--made-at", AT, "--dry-run", want=(1,))[0], 1)
        self.assertEqual(s.x("launch", s.case, "--made-at", AT, "--dry-run", table=False, want=(1,))[1]["error"]["message"],
                         "no launcher is listed in the table of adapters: nothing can be started")
        self.assertEqual(s.x("launch", s.case, "--made-at", AT, "--dry-run", "--adapter", "ghost", want=(1,))[0], 1)

    def test_several_launchers_with_no_name_are_exit_2_and_a_name_picks_one(self):
        s = Scene(self)
        s.brief()
        other, script = make.standin(self, "desk-two")
        both = write(s.folder, "two.toml", make.table_text([("launch", "agent-desk", s.script, 10, []), ("launch", "desk-two", script, 10, [])]))
        code, out, _ = inproc(["exec", "launch", str(s.case), "--made-at", AT, "--dry-run", "--json", "--adapters", str(both)])
        self.assertEqual(code, 2)
        code, out, _ = inproc(["exec", "launch", str(s.case), "--made-at", AT, "--dry-run", "--json", "--adapters", str(both), "--adapter", "desk-two"])
        self.assertEqual((code, json.loads(out)["data"]["request"]["word"]), (0, "desk-two"))

    def test_a_swarm_and_a_graph_are_one_request_with_the_group_named(self):
        for shape in ("curated-swarm", "graph"):
            s = Scene(self, shape=shape, group="group.sweep-cell")
            s.brief()
            request = s.x("launch", s.case, "--made-at", AT, "--dry-run")[1]["data"]["request"]
            self.assertEqual(request["doer"], {"role": "agent-r", "shape": shape, "group": "group.sweep-cell"})
            self.assertEqual(xr.problems(request), [])

    def test_a_model_asking_to_launch_is_a_stated_claim_and_a_person_by_flag_is_refused(self):
        s = Scene(self)
        s.brief()
        request = s.x("launch", s.case, "--made-at", AT, "--dry-run", "--by", "model:conductor", "--as-role", "loop-manager")[1]["data"]["request"]
        self.assertEqual((request["by"], request["as_role"]), ("model:conductor", "loop-manager"))
        for argv in (["--by", "person:owner", "--as-role", "x"], ["--by", "model:c"], ["--as-role", "x"], ["--by", "nobody", "--as-role", "x"],
                     ["--by", "model:c", "--as-role", "bad role"]):
            self.assertEqual(s.x("launch", s.case, "--made-at", AT, "--dry-run", *argv, want=(2,))[0], 2, argv)

    def test_a_hostile_brief_folder_is_refused_whole(self):
        s = Scene(self)
        s.brief()
        folder = s.case / "briefs" / "only_20261212T100000Z"
        os.symlink("/etc/hostname", folder / "link")
        self.assertEqual(s.x("launch", s.case, "--made-at", AT, "--dry-run", want=(1,))[0], 1)
        t = Scene(self)
        t.brief()
        write(t.case / "briefs" / "only_20261212T100000Z", "a‮b.txt", "x")
        self.assertEqual(t.x("launch", t.case, "--made-at", AT, "--dry-run", want=(1,))[0], 1)


class Act(unittest.TestCase):
    def act(self, s, *more, kit=KIT, want=(0, 3)):
        if kit is not None:
            write(s.case / "inputs" / "loadout", "kit.json", kit)
        return s.x("act", s.case, "--action", "action.isolate-workstation", "--reason", "an intruder is active", "--by", "model:helper",
                   "--as-role", "incident-responder", "--made-at", AT, "--dry-run", *more, want=want)

    def test_the_request_holds_what_the_kit_says_of_the_action(self):
        s = Scene(self)
        params = write(s.work, "p.toml", 'host = "ws-01"\nnote = "one line"\n')
        before = s.snapshot()
        code, said = self.act(s, "--params", str(params), "--evidence", "a" * 64, "--evidence", "ticket:T-1")
        request = said["data"]["request"]
        self.assertEqual(xr.problems(request), [])
        self.assertEqual(request["action"], {"id": "action.isolate-workstation", "loadout": {"name": "kit.json", "sha256": request["inputs"][0]["sha256"]},
                                             "action_effect": "changes", "reversible": True, "gate": "approve", "label": "approved-stated", "named": True})
        self.assertEqual((request["kind"], request["verb"], request["word"], request["step"], request["for"]), ("action", "do", "action.isolate-workstation", None, None))
        self.assertEqual((request["by"], request["as_role"], request["reason"], request["evidence"], request["params"]),
                         ("model:helper", "incident-responder", "an intruder is active", ["a" * 64, "ticket:T-1"], {"host": "ws-01", "note": "one line"}))
        self.assertEqual(request["inputs"], [{"name": "kit.json", "path": "inputs/loadout/kit.json", "kind": "loadout", "sha256": request["inputs"][0]["sha256"]}])
        self.assertEqual(request["adapter"]["name"], "containment")
        self.assertEqual(said["data"]["handed"][0]["name"], "request.json")
        self.assertEqual(said["data"]["empty"], ["out/ (empty)"])
        after = s.snapshot()
        self.assertEqual({k: v for k, v in after[0].items() if not k.startswith("inputs/loadout")}, {k: v for k, v in before[0].items()})
        self.assertEqual(after[1:], ([], []))

    def test_an_undo_is_the_same_action_with_its_own_word_and_is_read_from_its_row(self):
        s = Scene(self)
        request = self.act(s, "--undo")[1]["data"]["request"]
        self.assertEqual((request["word"], request["verb"], request["action"]["id"], request["action"]["action_effect"]), ("action.isolate-workstation:undo", "undo", "action.isolate-workstation", "changes"))
        self.assertEqual(xr.problems(request), [])

    def test_no_kit_an_unnamed_action_and_a_role_record_are_read_the_cautious_way(self):
        s = Scene(self)
        a = self.act(s, kit=None)[1]["data"]["request"]["action"]
        self.assertEqual(a, {"id": "action.isolate-workstation", "loadout": None, "action_effect": None, "reversible": None, "gate": None, "label": None, "named": None})
        s = Scene(self)
        write(s.case / "inputs" / "loadout", "role.json", ROLE_ONLY)
        a = self.act(s, kit=None)[1]["data"]["request"]["action"]
        self.assertEqual((a["named"], a["action_effect"], a["label"], a["loadout"]["name"]), (True, None, None, "role.json"))
        s = Scene(self)
        a = self.act(s, kit={**KIT, "actions": []})[1]["data"]["request"]["action"]
        self.assertEqual((a["named"], a["action_effect"], a["reversible"]), (False, None, None))
        s = Scene(self)
        kit = {**KIT, "actions": [{"id": "action.isolate-workstation", "state": "draft\nx", "action_effect": "changes", "reversible": "unknown"}]}
        a = self.act(s, kit=kit)[1]["data"]["request"]["action"]
        self.assertEqual((a["label"], a["reversible"], a["gate"]), (None, None, None))

    def test_params_beyond_the_caps_or_not_one_line_are_exit_2(self):
        s = Scene(self)
        bad = [("k = 1\n", "a number"), ("a = \"x\\ny\"\n", "two lines"), ("a = \"" + "x" * 201 + "\"\n", "too long"), ("\n".join(f'k{i} = "v"' for i in range(21)), "21 keys"),
               ('"a b" = "v"\n', "a key with a space"), ("a = [1]\n", "a list"), ("[t]\na = \"v\"\n", "a table"), ("not toml = =", "not toml"), ('a = "x\\u202ey"\n', "hostile")]
        for text, why in bad:
            with self.subTest(why):
                path = write(s.work, "p.toml", text)
                self.assertEqual(self.act(s, "--params", str(path), want=(2,))[0], 2)
        self.assertEqual(self.act(s, "--params", str(s.work / "nosuch.toml"), want=(2,))[0], 2)
        ok = write(s.work, "ok.json", {"a": "v"})
        self.assertEqual(self.act(s, "--params", str(ok))[0], 0)
        ok = write(s.work, "ok21.toml", "\n".join(f'k{i} = "v"' for i in range(20)))
        self.assertEqual(self.act(s, "--params", str(ok))[0], 0)

    def test_the_reason_the_evidence_the_maker_and_the_launch_are_checked(self):
        s = Scene(self)
        write(s.case / "inputs" / "loadout", "kit.json", KIT)
        base = ["act", s.case, "--action", "action.isolate-workstation", "--made-at", AT, "--dry-run"]
        okay = ["--reason", "r", "--by", "model:h", "--as-role", "incident-responder"]
        for argv in (["--reason", "", "--by", "model:h", "--as-role", "x"], ["--reason", "a\nb", "--by", "model:h", "--as-role", "x"], ["--reason", "x" * 201, "--by", "model:h", "--as-role", "x"],
                     ["--reason", "r", "--by", "person:owner", "--as-role", "x"], ["--reason", "r"], ["--reason", "r", "--by", "model:h"],
                     [*okay, "--evidence", "not evidence"], [*okay, "--evidence", "a" * 64] + ["--evidence", "b" * 64] * 20, [*okay, "--for", "exe-nothex"]):
            with self.subTest(argv):
                self.assertEqual(s.x(*base, *argv, want=(2,))[0], 2)
        self.assertEqual(s.x(*base, *okay, "--for", "exe-" + "a" * 12, want=(1,))[0], 1)             # no such launch in the case
        self.assertEqual(s.x("act", s.case, "--action", "action.x:undo", "--made-at", AT, "--dry-run", *okay, want=(2,))[0], 2)

    def test_several_action_adapters_need_a_name_in_a_dry_run(self):
        s = Scene(self)
        other, script = make.standin(self, "other")
        both = write(s.folder, "two.toml", make.table_text([("act", "containment", s.act_script, 10, []), ("act", "other", script, 10, [])]))
        argv = ["exec", "act", str(s.case), "--action", "action.a", "--reason", "r", "--by", "model:h", "--as-role", "x", "--made-at", AT, "--dry-run", "--json", "--adapters", str(both)]
        self.assertEqual(inproc(argv)[0], 2)
        self.assertEqual(json.loads(inproc([*argv, "--adapter", "other"])[1])["data"]["request"]["adapter"]["name"], "other")
        self.assertEqual(make.marks(script), [])

    def test_the_role_under_a_launch_is_read_from_the_launch_in_the_case(self):
        s = Scene(self)
        s.brief()
        launch = s.x("launch", s.case, "--made-at", AT, "--dry-run")[1]["data"]["request"]
        record = make.execution(launch)
        write(s.case / "exec" / "requests", f"{launch['id']}.json", launch)
        write(s.case / "exec" / "runs", f"{record['id']}.json", {**record, "kind": "launch", "verb": "start", "word": "agent-desk", "step": "only", "state": "started",
                                                               "adapter": {**launch["adapter"], "version": "1", "describe_sha256": make.H}})
        exe = record["id"]
        for role, want in (("agent-r", f"the role of launch {exe}"), ("someone-else", "a stated claim, not checked")):
            request = self.act(s, "--for", exe, kit=KIT)[1]["data"]["request"] if role == "agent-r" else s.x(
                "act", s.case, "--action", "action.isolate-workstation", "--reason", "r", "--by", "model:h", "--as-role", role, "--for", exe, "--made-at", AT, "--dry-run")[1]["data"]["request"]
            self.assertEqual(request["for"], exe)
            if role != "agent-r":
                self.assertEqual(request["role_is"], want)
                self.assertEqual(xr.problems(request), [])


if __name__ == "__main__":
    unittest.main()

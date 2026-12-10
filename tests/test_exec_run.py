"""Step 6 of the executor (docs/executor.md, section 11): `hub exec act` and `hub exec run` for actions: the claim, the work folder, `do`, the kept
answer, the outputs and `hub-exec/1`. Every adapter is the stand-in of examples/adapters/standin.py, which acts on nothing."""

import json
import os
import re
import unittest

from hublib.executor import records as xr
from tests.exec import make
from tests.exec.scene import ACTION, LEVEL_AT, REQ_AT, RUN_AT, Scene


def go_scene(test, **kw):
    s = Scene(test, **kw)
    s.authority()
    return s


class Act(unittest.TestCase):
    def test_a_request_with_no_list_asks_a_person_files_the_request_and_starts_nothing(self):
        s = Scene(self)
        s.authority(listing=None, levels=())
        os.remove(s.case / "records" / "authority" / "list.json")
        code, said = s.act(entry=None)
        self.assertEqual(code, 3)
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        self.assertEqual(said["data"]["gate"]["verdict"], "ask")
        self.assertIn(f"exec/requests/{said['data']['request']['id']}.json", s.files())
        self.assertFalse([f for f in s.files() if f.startswith(("exec/claims", "exec/runs", "exec/answers"))])
        self.assertFalse((s.case.parent.parent / "work").exists())

    def test_below_the_level_it_asks_and_after_a_persons_level_record_it_goes(self):
        s = Scene(self)
        s.authority(levels=())
        code, said = s.act()
        self.assertEqual(code, 3)
        self.assertIn("below", said["data"]["gate"]["reason"])
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        request = said["data"]["request"]
        s.authority()                                                        # a person files the level record
        code, ran = s.x("run", s.case, request["id"], "--made-at", RUN_AT, "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01")
        self.assertEqual(code, 0, ran)
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 1)
        run = ran["data"]["exec"]
        self.assertEqual(xr.exec_problems(run), [])
        self.assertEqual((run["state"], run["gate"]["passed_by"], run["gate"]["entry"], run["gate"]["level"]), ("done", "an entry", "ACT-BG-01", "emergency"))
        self.assertEqual(run["id"], "exe-" + request["id"][4:])

    def test_a_go_calls_the_adapter_once_and_a_second_run_of_the_request_is_refused(self):
        s = go_scene(self)
        code, ran = s.act(at=REQ_AT)
        self.assertEqual(code, 0, ran)
        rid = ran["data"]["request"]["id"]
        before = s.snapshot()
        code, said = s.x("run", s.case, rid, "--made-at", RUN_AT, "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01", want=(1,))
        self.assertEqual(code, 1)
        self.assertIn("already run", json.dumps(said))
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 1)
        after = s.snapshot()
        self.assertEqual({k: v for k, v in after.items() if k not in before}.keys() - {k for k in after if k.startswith(("records/decisions", "index.json"))}, set())

    def test_a_claim_with_no_record_is_never_run_again(self):
        s = go_scene(self)
        code, ran = s.act()
        rid = ran["data"]["request"]["id"]
        os.remove(s.case / "exec" / "runs" / f"exe-{rid[4:]}.json")
        code, said = s.x("run", s.case, rid, "--made-at", RUN_AT, "--by", "model:helper", "--as-role", "incident-responder", want=(1,))
        self.assertEqual(code, 1)
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 1)

    def test_the_kept_answer_the_outputs_and_the_record(self):
        s = go_scene(self)
        code, ran = s.act()
        run = ran["data"]["exec"]
        self.assertEqual(run["answer"]["file"], f"exec/answers/{run['id']}.do.json")
        answer = (s.case / run["answer"]["file"]).read_bytes()
        self.assertEqual(json.loads(answer)["state"], "done")
        import hashlib
        self.assertEqual(run["answer"]["sha256"], hashlib.sha256(answer).hexdigest())
        self.assertEqual([o["name"] for o in run["outputs"]["kept"]], ["do.txt"])
        kept = s.case / run["outputs"]["kept"][0]["path"]
        self.assertIn("pretended", kept.read_text(encoding="utf-8"))
        self.assertEqual(run["outputs"]["kept"][0]["sha256"], hashlib.sha256(kept.read_bytes()).hexdigest())
        self.assertEqual(run["command"]["arguments"], ["do", "--request", "<request>", "--out", "<out>", "--json"])
        self.assertEqual(s.record(f"exec/runs/{run['id']}.json"), run)
        # the work folder is outside the case and holds what was handed
        work = s.work_of(run["id"])
        self.assertEqual(sorted(p.name for p in work.iterdir()), ["out", "request.json"])
        self.assertEqual([h["name"] for h in run["handed"]], ["request.json"])

    def test_a_link_a_large_file_a_folder_and_a_hostile_name_are_set_aside(self):
        s = go_scene(self, act_mode="links")
        code, ran = s.act()
        run = ran["data"]["exec"]
        self.assertEqual([o["name"] for o in run["outputs"]["kept"]], ["do.txt"])
        why = {o["name"]: o["why"] for o in run["outputs"]["set_aside"]}
        self.assertEqual(len(why), 4, why)
        self.assertTrue(any("link" in w for w in why.values()))
        self.assertTrue(any("larger" in w for w in why.values()))
        self.assertTrue(any("folder" in w for w in why.values()))
        self.assertTrue(any("plain token" in w for w in why.values()))
        self.assertEqual(sorted(p.name for p in (s.case / "exec" / "out" / run["id"]).iterdir()), ["do.txt"])
        self.assertEqual(xr.exec_problems(run), [])

    def test_an_adapter_whose_describe_changed_after_the_request_is_refused(self):
        s = Scene(self)
        s.authority(levels=())
        os.remove(s.case / "records" / "authority" / "list.json")
        code, said = s.act(entry=None)                                           # no list, no decision: it asks
        self.assertEqual(code, 3, said)
        request = said["data"]["request"]
        s.person_decision(request)
        config = s.folder / "act.config.json"
        config.write_text(config.read_text(encoding="utf-8").replace(ACTION, ACTION + ",action.other"), encoding="utf-8")
        code, said = s.x("run", s.case, request["id"], "--made-at", RUN_AT, want=(1,))
        self.assertIn("changed after the request", json.dumps(said))
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        self.assertFalse([f for f in s.files() if f.startswith("exec/claims")])

    def test_a_persons_decision_goes_whatever_the_list_and_is_not_told(self):
        s = Scene(self)
        s.authority(listing=None, levels=())
        os.remove(s.case / "records" / "authority" / "list.json")
        code, said = s.act(by="model:helper", entry=None)
        self.assertEqual(code, 3)
        request = said["data"]["request"]
        s.person_decision(request)
        code, ran = s.x("run", s.case, request["id"], "--made-at", RUN_AT)
        self.assertEqual(code, 0, ran)
        run = ran["data"]["exec"]
        self.assertEqual((run["gate"]["passed_by"], run["told"]), ("a person", {"when": "not told: a person decided", "notices": []}))
        self.assertFalse([f for f in s.files() if f.startswith("records/notices/ntc-")])

    def test_the_same_answer_gives_the_same_record_bytes_and_no_path_of_this_machine_is_in_any_record(self):
        runs = []
        for _ in range(2):
            s = go_scene(self)
            code, ran = s.act()
            runs.append((s, ran["data"]["exec"]))
        self.assertEqual(json.dumps(runs[0][1], sort_keys=True), json.dumps(runs[1][1], sort_keys=True))
        s, run = runs[0]
        for name in s.files():
            if name.startswith(("exec/", "records/notices/", "records/decisions/")):
                text = (s.case / name).read_text(encoding="utf-8")
                for place in (str(s.case), str(s.case.parent.parent), "/dev" + "/shm", "/" + "home" + "/"):
                    self.assertNotIn(place, text, name)

    def test_a_dry_run_of_run_starts_nothing_and_writes_nothing(self):
        s = go_scene(self)
        code, said = s.act(entry="ACT-NONE", want=(0, 1, 2, 3))
        code, said = s.x("act", s.case, "--action", ACTION, "--params", s.params(), "--reason", "r", "--made-at", REQ_AT, "--by", "model:helper", "--as-role", "incident-responder", "--dry-run")
        s.act(at=REQ_AT)
        request = s.record(next(f for f in s.files() if f.startswith("exec/requests/")))
        before = (s.snapshot(), s.marks("act"))
        code, dry = s.x("run", s.case, request["id"], "--made-at", RUN_AT, "--dry-run", "--by", "model:helper", "--as-role", "incident-responder")
        self.assertEqual((s.snapshot(), s.marks("act")), before)
        self.assertTrue(dry["data"]["dry_run"])

    def test_by_person_is_exit_2_and_by_without_role_is_exit_2(self):
        s = go_scene(self)
        code, said = s.act(by="person:owner", entry=None, want=(2,))
        self.assertEqual(code, 2)
        code, said = s.x("act", s.case, "--action", ACTION, "--reason", "r", "--made-at", REQ_AT, "--by", "model:x", want=(2,))
        self.assertEqual(code, 2)

    def test_copy_out_copies_the_kept_files(self):
        s = go_scene(self)
        from tests.support import tmp
        target = tmp(self)
        code, ran = s.act("--copy-out", str(target))
        self.assertEqual(sorted(p.name for p in target.iterdir()), ["do.txt"])


if __name__ == "__main__":
    unittest.main()

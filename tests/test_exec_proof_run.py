"""Step 5 of part 19 (docs/part-19.md, section 7): the run and the replay on a real adapter. The adapter is the stand-in of examples/adapters/standin.py LEFT UNMARKED
(so the hub reads it as real; it acts on nothing), and the verifier is the STAND-IN of tests/exec/verifier_source.py: it proves nothing, no key, tool or network is used,
and a test says the account may not change the table by patching the one seam `proving.can_write`."""

import json
import os
import unittest
from pathlib import Path
from unittest import mock

from hublib.executor import proving, records as xr
from tests import support
from tests.exec import make
from tests.exec.scene import ACTION, REQ_AT, RUN_AT, Scene
from tests.test_exec_proof_records import REGISTER

PUBLIC = "one public line (a stand-in, not a key)"


def brief(said):
    data = said.get("data") or {}
    return str((data.get("gate") or {}).get("reason") or (said.get("error") or {}).get("message"))[:300]


class RealScene(Scene):
    """The Scene whose action adapter carries no `stand_in` mark, a verifier of the table, a register of keys, and a hub that finds them owner-only."""

    def __init__(self, test, **kw):
        super().__init__(test, **kw)
        text = self.table.read_text(encoding="utf-8").replace("stand_in = true\n", "")
        self.vfolder, self.vscript, words = make.verifier_standin(test)
        self.table.write_text(text + f"\n[verify.sig-check-stand-in]\ncommand = {json.dumps(words)}\nseconds = 10\n", encoding="utf-8")
        self.keys = support.write(self.folder, "keys.toml", REGISTER)
        patcher = mock.patch.object(proving, "can_write", return_value=False)
        patcher.start()
        test.addCleanup(patcher.stop)

    def vmarks(self):
        path = self.vscript.parent / "mark"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def run_it(self, rid, at=RUN_AT, want=(0, 1, 3)):
        return self.x("run", self.case, rid, "--made-at", at, "--keys", str(self.keys), want=want)

    def request(self):
        self.authority()
        code, said = self.act("--keys", str(self.keys), by="model:helper", entry=None)
        return said["data"]["request"]

    def sign(self, decision_id, key="KEY-0001", at="2026-12-13T10:20:00Z", signer=None):
        """Make the statement through the command, 'sign' it by the stand-in rule, and file the proof through the command."""
        code, out, err = support.inproc(["exec", "statement", self.case, decision_id, "--key", key, "--keys", self.keys, "--json"])
        assert code == 0, (out, err)
        statement = json.loads(out)["data"]["statement"]
        public = {"KEY-0001": "one public line (a stand-in, not a key)", "KEY-0002": "another public line"}[key]
        sig = support.write(self.folder, f"sig-{decision_id}-{key}.txt", make.stand_in_signature(statement, public) + "\n")
        code, out, err = support.inproc(["exec", "proof", self.case, decision_id, "--key", key, "--keys", self.keys, "--signature", sig, "--made-at", at, "--json"])
        assert code == 0, (out, err)
        return json.loads(out)["data"]["proof"]

    def verifier_calls(self):
        return [m for m in self.vmarks() if m.startswith("verify")]


class Run(unittest.TestCase):
    def test_an_unproven_person_go_on_a_real_adapter_starts_nothing_and_exits_three(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        before = s.snapshot()
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 3, brief(said))
        self.assertEqual(said["data"]["gate"]["verdict"], "ask")
        self.assertIn("not proven", json.dumps(said["data"]["gate"]))
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        self.assertEqual(s.verifier_calls(), [])                                                   # nothing was filed to ask about
        self.assertFalse([f for f in s.files() if f.startswith(("exec/claims", "exec/runs", "exec/verified"))])
        self.assertFalse((s.case.parent.parent / "work" / "C-1").exists() and any((s.case.parent.parent / "work" / "C-1").glob("exe-*")))

    def test_a_proven_person_go_runs_once_and_keeps_what_the_verifier_was_asked(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        proof = s.sign(decision["id"])
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 0, brief(said))
        run = said["data"]["exec"]
        self.assertEqual(xr.problems(run), [])
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 1)
        self.assertEqual(s.verifier_calls(), ["verify example-scheme"])
        self.assertEqual((run["gate"]["passed_by"], run["gate"]["reason"]), ("a person", "a person decided, proven by KEY-0001"))
        person = [d for d in run["gate"]["decisions"] if d["by"] == "person:owner"][0]
        self.assertEqual(person["by_is"], "proven by KEY-0001 (example-scheme), checked by sig-check-stand-in 1.0")
        kept = s.record(f"exec/verified/{run['id']}.json")
        self.assertEqual(xr.problems(kept), [])
        self.assertEqual((kept["adapter_is"], kept["register"], kept["exec"]), ("real", "owner-only", run["id"]))
        self.assertEqual([(a["proof"], a["key"], a["state"]) for a in kept["asked"]], [(proof["id"], "KEY-0001", "holds")])
        self.assertEqual(kept["not_asked"], [])
        index = {r["path"]: r["kind"] for r in s.record("index.json")["files"]}
        self.assertEqual(index[f"exec/verified/{run['id']}.json"], "exec-verify")
        # a second run of the request is refused and nothing more is started
        code, again = s.run_it(request["id"], want=(1,))
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 1)

    def test_the_folder_go_holds_exactly_what_the_go_rested_on(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        other = json.loads(s.person_decision(request, word="accept", by="person:owner", at="2026-12-13T10:05:00Z", ident="dec-other").read_text(encoding="utf-8"))
        proof = s.sign(decision["id"])
        s.sign("dec-other", "KEY-0001")
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 0, brief(said))
        work = s.work_of(said["data"]["exec"]["id"])
        names = sorted(p.name for p in (work / "go").iterdir())
        self.assertEqual(len(names), 3, names)                                                       # the newest accept it rested on: its record, its proof, its statement
        self.assertTrue(any(n.startswith("record-") for n in names) and any(n.startswith("proof-") for n in names) and any(n.startswith("statement-") for n in names))
        (record,) = [p for p in (work / "go").glob("record-*")]
        self.assertEqual(record.read_bytes(), (s.case / "records" / "decisions" / f"{json.loads(record.read_text())['id']}.json").read_bytes())

    def test_a_proof_whose_key_is_revoked_gets_no_go_and_the_verifier_is_not_called(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        s.sign(decision["id"])
        s.keys.write_text(REGISTER.replace("[[key]]\nid = \"KEY-0001\"", "[[key]]\nid = \"KEY-0001\"\nrevoked = true"), encoding="utf-8")
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 3, brief(said))
        self.assertIn("the key is revoked", json.dumps(said["data"]["gate"]))
        self.assertEqual(s.verifier_calls(), [])
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])

    def test_an_unproven_reject_still_stops(self):
        s = RealScene(self)
        request = s.request()
        s.person_decision(request, word="reject")
        code, said = s.run_it(request["id"], want=(1,))
        self.assertEqual(code, 1)
        self.assertIn("a reject needs no proof to stop", json.dumps(said))
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])

    def test_a_forged_hub_verify_in_the_case_gets_nothing_and_the_verifier_is_asked_anyway(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        exe = "exe-" + request["id"][4:]
        proof = s.sign(decision["id"], at="2026-12-13T10:20:00Z")
        forged = make.verification(id="vfy-" + exe[4:], case="C-1", exec=exe, request={"id": request["id"], "sha256": request["sha256"]})
        forged["asked"][0].update(record={"schema": "phase-decision/1", "id": decision["id"], "sha256": "0" * 64}, proof=proof["id"])
        support.write(s.case / "exec" / "verified", f"{exe}.json", forged)
        code, said = s.run_it(request["id"], want=(1, 3))
        self.assertEqual(code, 1, said)                                                              # the run is refused: a kept verification is written by the run alone
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        # a proof that does not hold: the verifier is asked, says no, and the forged answer is never read
        os.remove((s.case / "exec" / "verified" / f"{exe}.json"))
        bad = json.loads(next((s.case / "records" / "proofs").glob("*.json")).read_text())
        os.remove(next((s.case / "records" / "proofs").glob("*.json")))
        support.write(s.case / "records" / "proofs", "bad.json", make.proof(about=bad["about"], key="KEY-0001", signature="bm90LWEtc2ln", made_at=bad["made_at"]))
        code, said = s.run_it(request["id"], want=(3,))
        self.assertEqual(s.verifier_calls(), ["verify example-scheme"] * 2)                           # asked at the refused run too: a verification is never read from the case
        self.assertIn("does not hold", json.dumps(said["data"]["gate"]))
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])

    def test_e2r_the_hub_refuses_a_real_adapter_where_its_account_could_change_the_table_the_register_or_the_verifier(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        s.sign(decision["id"])
        with mock.patch.object(proving, "can_write", return_value=True):
            code, said = s.run_it(request["id"], want=(1,))
        self.assertEqual(code, 1)
        self.assertIn("can be changed by the account running the hub", json.dumps(said))
        self.assertEqual(s.verifier_calls(), [])
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])

    def test_a_table_with_no_verifier_or_no_register_refuses_a_real_adapter(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        s.sign(decision["id"])
        code, said = s.x("run", s.case, request["id"], "--made-at", RUN_AT, want=(1,))
        self.assertIn("no register of keys is found", json.dumps(said))
        s.table.write_text(s.table.read_text(encoding="utf-8").split("\n[verify.")[0], encoding="utf-8")
        code, said = s.run_it(request["id"], want=(1,))
        self.assertIn("no verifier is listed", json.dumps(said))

    def test_a_dry_run_calls_no_verifier_and_says_so(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        s.sign(decision["id"])
        code, said = s.x("run", s.case, request["id"], "--made-at", RUN_AT, "--dry-run", "--keys", str(s.keys), want=(0,))
        self.assertEqual(s.verifier_calls(), [])
        self.assertIn("proofs are not checked in a dry run", json.dumps(said))
        self.assertEqual(said["data"]["gate"]["verdict"], "ask")


class Replay(unittest.TestCase):
    def ran(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        proof = s.sign(decision["id"])
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 0, brief(said))
        return s, request, decision, proof, said["data"]["exec"]

    def replay(self, s, ok=True):
        out = support.tmp(self) / "again"
        code, out_, err = support.inproc(["exec", "replay", s.case, "--out", out, "--json"])
        return code, out_ + err

    def test_a_replay_of_a_real_run_is_identical_and_asks_no_one(self):
        s, request, decision, proof, run = self.ran()
        calls = (len(s.vmarks()), len(s.marks("act")))
        code, text = self.replay(s)
        self.assertEqual(code, 0, text)
        self.assertEqual((len(s.vmarks()), len(s.marks("act"))), calls)

    def test_a_proof_removed_or_changed_a_record_changed_and_a_verification_removed_are_each_named(self):
        for what in ("proof removed", "record changed", "verification removed", "verification with no execution", "proof changed"):
            s, request, decision, proof, run = self.ran()
            if what == "proof removed":
                os.remove((s.case / "records" / "proofs" / f"{proof['id']}.json"))
            elif what == "proof changed":
                path = s.case / "records" / "proofs" / f"{proof['id']}.json"
                path.write_text(path.read_text().replace(proof["signature"], "b3RoZXI="))
            elif what == "record changed":
                path = s.case / "records" / "decisions" / f"{decision['id']}.json"
                path.write_text(json.dumps({**decision, "reason": "edited later"}))
            elif what == "verification removed":
                os.remove((s.case / "exec" / "verified" / f"{run['id']}.json"))
            else:
                support.write(s.case / "exec" / "verified", "exe-ffffffffffff.json", make.verification(id="vfy-ffffffffffff", exec="exe-ffffffffffff"))
            code, text = self.replay(s)
            with self.subTest(what):
                self.assertEqual(code, 1, text)
                self.assertTrue(any(w in text for w in ("proof", "hash", "verification", "decision", "by_is", "gate")), text)

    def test_a_key_revoked_after_the_run_leaves_replay_identical_and_is_named_by_ask(self):
        s, request, decision, proof, run = self.ran()
        before = (s.vmarks(), s.snapshot())
        s.keys.write_text(REGISTER.replace("[[key]]\nid = \"KEY-0001\"", "[[key]]\nid = \"KEY-0001\"\nrevoked = true"), encoding="utf-8")
        self.assertEqual(self.replay(s)[0], 0)
        code, out, err = support.inproc(["exec", "proofs", s.case, "--ask", "--adapters", s.table, "--keys", s.keys, "--json"])
        said = json.loads(out)
        self.assertEqual(code, 3, out)
        row = said["data"]["proofs"][0]
        self.assertEqual((row["state"], row["rested_on"], row["register_changed_since_the_run"]), ("key revoked since", True, True))
        self.assertEqual(s.snapshot(), before[1])                                                    # asking again changes nothing in the case

    def test_ask_again_says_holds_while_the_register_is_the_one_of_the_run(self):
        s, request, decision, proof, run = self.ran()
        code, out, err = support.inproc(["exec", "proofs", s.case, "--ask", "--adapters", s.table, "--keys", s.keys, "--json"])
        self.assertEqual(code, 0, out)
        row = json.loads(out)["data"]["proofs"][0]
        self.assertEqual((row["state"], row["register_changed_since_the_run"]), ("holds", False))

    def test_the_replay_module_calls_no_adapter_and_asks_no_verifier(self):
        import ast
        tree = ast.parse((Path(__file__).resolve().parent.parent / "hublib" / "executor" / "replay.py").read_text(encoding="utf-8"))
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertNotIn("adapters", imported)
        self.assertNotIn("proving", imported)


if __name__ == "__main__":
    unittest.main()

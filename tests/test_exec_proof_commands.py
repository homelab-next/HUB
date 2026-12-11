"""Step 2 of part 19 (docs/part-19.md, section 7): the commands that file and show. No signature is made or checked here: the 'signature' is a made-up line, and
no key exists anywhere in these tests."""

import json
import os
import unittest

from hublib.doers import back
from hublib.executor import records as xr
from tests import support
from tests.exec import gatecase as g, make
from tests.exec.scene import Scene
from tests.test_exec_proof_records import REGISTER

SIGNATURE = "c3RhbmQtaW4tbm90LWEtc2lnbmF0dXJl"


def hubx(*argv, want=(0, 3)):
    code, out, err = support.inproc(["exec", *argv, "--json"])
    return code, (json.loads(out) if out.strip() else None), err


class Proofs(unittest.TestCase):
    def setUp(self):
        self.s = Scene(self)
        code, said = self.s.act()
        self.request = said["data"]["request"]
        self.decision = json.loads(self.s.person_decision(self.request).read_text(encoding="utf-8"))
        self.keys = support.write(self.s.folder, "keys.toml", REGISTER)
        self.sig = support.write(self.s.folder, "sig.txt", SIGNATURE + "\n")

    def statement(self, ident=None, key="KEY-0001"):
        return hubx("statement", self.s.case, ident or self.decision["id"], "--key", key, "--keys", self.keys)

    def proof(self, ident=None, key="KEY-0001", sig=None, at="2026-12-13T10:20:00Z"):
        return hubx("proof", self.s.case, ident or self.decision["id"], "--key", key, "--keys", self.keys, "--signature", sig or self.sig, "--made-at", at)

    def test_statement_prints_the_six_lines_and_what_the_record_says_and_writes_nothing(self):
        before = self.s.snapshot()
        code, said, err = self.statement()
        self.assertEqual(code, 0, said)
        text = said["data"]["statement"]
        self.assertEqual(text.splitlines()[:2], ["hub-statement/1", "purpose: hub-go"])
        self.assertIn("sha256: " + __import__("hublib.records", fromlist=["x"]).sha256_of(self.decision), text)
        self.assertTrue(any("accept" in l for l in said["data"]["reading"]))
        self.assertEqual(self.s.snapshot(), before)

    def test_statement_refuses_a_key_of_another_person_an_unknown_key_and_no_register(self):
        self.assertEqual(self.statement(key="KEY-0002")[0], 1)
        self.assertEqual(self.statement(key="KEY-9999")[0], 1)
        code, said, err = hubx("statement", self.s.case, self.decision["id"], "--key", "KEY-0001")
        self.assertEqual(code, 2)
        self.assertEqual(self.statement(ident="no-such-record")[0], 1)

    def test_a_delegates_decision_and_a_record_of_no_kind_cannot_be_stated_or_proved(self):
        delegate = g.decision(ident="dec-d", by="model:helper")
        delegate["about"] = {"library": "hub", "item": self.request["id"], "item_sha256": self.request["sha256"]}
        support.write(self.s.case / "records" / "decisions", "dec-d.json", delegate)
        self.assertEqual(self.statement(ident="dec-d")[0], 2)
        self.assertEqual(self.proof(ident="dec-d")[0], 2)

    def test_proof_files_one_whole_hub_proof_beside_the_record_and_says_it_verifies_nothing(self):
        code, said, err = self.proof()
        self.assertEqual(code, 0, said)
        made = said["data"]["proof"]
        self.assertEqual(xr.problems(made), [])
        self.assertFalse(said["data"]["checked"])
        self.assertTrue(any("verifies nothing" in n for n in said["notes"]) or "verifies nothing" in json.dumps(said))
        stored = json.loads((self.s.case / said["data"]["wrote"]).read_text(encoding="utf-8"))
        self.assertEqual(stored, made)
        self.assertEqual((made["about"]["id"], made["key"], made["scheme"], made["principal"]), (self.decision["id"], "KEY-0001", "example-scheme", "person:owner"))
        self.assertIn("records/proofs/" + made["id"] + ".json", [r["path"] for r in json.loads((self.s.case / "index.json").read_text())["files"]])
        kinds = {r["path"]: r["kind"] for r in json.loads((self.s.case / "index.json").read_text())["files"]}
        self.assertEqual(kinds["records/proofs/" + made["id"] + ".json"], "proof")
        self.assertEqual(self.proof()[0], 1)                                                      # never written over

    def test_proof_for_a_record_not_in_the_case_a_bad_signature_a_bad_time_is_refused(self):
        self.assertEqual(self.proof(ident="nothing-here")[0], 1)
        for text in ("", "two\nlines\n", "x" * 9000, "\x07bell"):
            with self.subTest(text[:10]):
                bad = support.write(self.s.folder, "bad.txt", text)
                self.assertEqual(self.proof(sig=bad)[0], 2)
        self.assertEqual(self.proof(at="yesterday")[0], 2)
        self.assertEqual(self.proof(sig=self.s.folder / "nope")[0], 2)
        self.assertFalse([f for f in self.s.files() if f.startswith("records/proofs")])

    def test_proofs_lists_what_each_is_about_and_calls_nothing(self):
        self.proof()
        code, said, err = hubx("proofs", self.s.case)
        self.assertEqual(code, 0)
        self.assertFalse(said["data"]["checked"])
        row = said["data"]["proofs"][0]
        self.assertEqual(row["record"], "the record is in the case with the hash signed")
        edited = dict(self.decision, reason="another reason")
        (self.s.case / "records" / "decisions" / f"{self.decision['id']}.json").write_text(json.dumps(edited), encoding="utf-8")
        self.assertEqual(hubx("proofs", self.s.case)[1]["data"]["proofs"][0]["record"], "the record in the case has another hash")
        support.write(self.s.case / "records" / "proofs", "junk.json", {"schema": "hub-proof/1"})
        rows = {r["file"]: r for r in hubx("proofs", self.s.case)[1]["data"]["proofs"]}
        self.assertFalse(rows["records/proofs/junk.json"]["whole"])

    def test_case_add_proofs_checks_the_form_only(self):
        good = support.write(self.s.folder / "made", "prf.json", make.proof())
        code, out, err = support.inproc(["case", "add", self.s.case, "proofs", good, "--json"])
        self.assertEqual(code, 0, out)
        self.assertTrue((self.s.case / "records" / "proofs" / "prf.json").is_file())
        bad = support.write(self.s.folder / "made", "bad.json", {**make.proof(), "principal": "model:x"})
        self.assertEqual(support.inproc(["case", "add", self.s.case, "proofs", bad, "--json"])[0], 1)
        other = support.write(self.s.folder / "made", "other.json", make.verifier())
        self.assertEqual(support.inproc(["case", "add", self.s.case, "proofs", other, "--json"])[0], 1)

    def test_a_back_folder_holding_a_proof_has_it_kept_for_a_person_not_filed(self):
        raw = json.dumps(make.proof()).encode("utf-8")
        done, folder, why, by, rec = back._check(raw, None, None, None, None, None, None)
        self.assertEqual(done, "kept")
        self.assertIsNone(folder)

    def test_keys_prints_each_key_and_whether_this_account_could_write_the_register(self):
        code, said, err = hubx("keys", "--keys", self.keys)
        self.assertEqual(code, 0)
        rows = {r["id"]: r for r in said["data"]["keys"]}
        self.assertEqual((rows["KEY-0001"]["in_use"], rows["KEY-0002"]["in_use"]), (True, False))
        self.assertEqual(len(rows["KEY-0001"]["public_sha256"]), 64)
        self.assertEqual(said["data"]["writable_by_this_account"], True)
        self.assertEqual(hubx("keys", "--keys", self.s.folder / "none.toml")[0], 2)
        for text in (REGISTER + 'extra = 1\n', REGISTER.replace("person:ann", "model:ann")):
            odd = support.write(self.s.folder, "odd.toml", text)
            self.assertEqual(hubx("keys", "--keys", odd)[0], 2)
        self.assertEqual(hubx("keys")[0], 3)                                                       # no register: incomplete, not a failure

    def test_no_command_writes_the_register_or_signs(self):
        before = self.keys.read_bytes()
        self.statement()
        self.proof()
        hubx("keys", "--keys", self.keys)
        self.assertEqual(self.keys.read_bytes(), before)
        text = (support.REPO / "hublib" / "executor" / "proofcli.py").read_text(encoding="utf-8")
        self.assertNotIn("ssh-keygen", text)
        self.assertNotIn("subprocess", text)


if __name__ == "__main__":
    unittest.main()

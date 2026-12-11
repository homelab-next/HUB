"""Step 1 of part 19 (docs/part-19.md, section 7): the records of proof, the reader of the register of keys and the statement builder. Every name here is invented;
no private key exists anywhere in these tests, and no external tool is called."""

import hashlib
import json
import random
import subprocess
import unittest
from pathlib import Path

from hublib import records as spine, registry
from hublib.executor import keys, proof, records as xr
from tests import support
from tests.exec import make, gatecase as g
from tests.exec.make import DELETE
from tests.test_exec_records import HOSTILE, leaves

REPO = Path(__file__).resolve().parent.parent
REGISTER = '''schema = "hub-keys/1"

[[key]]
id = "KEY-0001"
principal = "person:owner"
scheme = "ssh-sig"
public = "one public line (a stand-in, not a key)"
note = "added by a test"

[[key]]
id = "KEY-0002"
principal = "person:ann"
scheme = "ssh-sig"
public = "another public line"
revoked = true
'''


class Forms(unittest.TestCase):
    def test_each_new_record_is_whole_and_registered(self):
        for schema in (xr.PROOF, xr.VERIFY, xr.VERIFIER, xr.VERIFY_ANSWER):
            self.assertEqual(xr.problems(make.WHOLE[schema]()), [], schema)
            self.assertIn(schema, registry.default().schemas())
            self.assertTrue(xr.own(make.WHOLE[schema]()))

    def test_every_key_is_required_and_no_other_is_allowed(self):
        for schema in (xr.PROOF, xr.VERIFY, xr.VERIFIER, xr.VERIFY_ANSWER):
            whole = make.WHOLE[schema]()
            for key in whole:
                with self.subTest(schema, key=key):
                    self.assertTrue(xr.problems({k: v for k, v in whole.items() if k != key}))
            self.assertTrue(any("not one the record has" in p for p in xr.problems({**whole, "extra": 1})))

    def test_a_hostile_value_of_any_leaf_is_a_problem_or_whole_never_a_traceback(self):
        rng = random.Random(7)
        for schema in (xr.PROOF, xr.VERIFY, xr.VERIFIER, xr.VERIFY_ANSWER):
            whole = make.WHOLE[schema]()
            for path in leaves(whole):
                if not path:
                    continue
                for bad in rng.sample(HOSTILE, 8):
                    with self.subTest(schema, path=path):
                        self.assertIsInstance(xr.problems(make.changed(whole, list(path), bad)), list)
                for bad in ("a\nb", "\x00", "x" * 9000):
                    if isinstance(_get(whole, path), str):
                        self.assertTrue(xr.problems(make.changed(whole, list(path), bad)) or path in (("about", "sha256"),) and False, (schema, path))

    def test_a_proof_names_a_person_and_a_record_that_can_be_signed(self):
        self.assertTrue(xr.problems(make.proof(principal="model:helper")))
        self.assertTrue(xr.problems(make.changed(make.proof(), ["about", "schema"], "phase-notice/1")))
        self.assertTrue(xr.problems({**make.proof(), "id": "prf-000000000000"}))
        self.assertTrue(xr.problems({**make.proof(), "sha256": "0" * 64}))

    def test_a_verifier_declares_exactly_two_verbs_and_the_contract_one(self):
        self.assertTrue(xr.problems(make.verifier(verbs=["describe", "verify", "extra"])))
        self.assertTrue(xr.problems(make.verifier(contract=2)))
        self.assertTrue(xr.problems(make.verifier(contract=True)))
        self.assertTrue(xr.problems(make.verifier(kind="act")))
        self.assertTrue(xr.problems(make.verifier(schemes=["a"] * 11)))

    def test_a_verify_answer_has_one_of_three_states_and_no_other_word(self):
        for word in ("holds", "does not hold", "failed"):
            self.assertEqual(xr.problems(make.verify_answer(state=word)), [])
        self.assertTrue(xr.problems(make.verify_answer(state="maybe")))
        self.assertTrue(xr.problems(make.verify_answer(verb="do")))

    def test_hub_verify_names_its_execution_and_every_row_has_its_words(self):
        self.assertTrue(xr.problems(make.verification(id="vfy-ffffffffffff")))
        self.assertTrue(xr.problems(make.verification(adapter_is="stand-in")))
        bad = make.verification()
        bad["not_asked"][0]["why"] = "because"
        self.assertTrue(xr.problems(bad))


def _get(value, path):
    for key in path:
        value = value[key]
    return value


class Register(unittest.TestCase):
    def test_a_whole_register_is_read_and_hashed_as_its_bytes(self):
        found = keys.parse(REGISTER.encode("utf-8"))
        self.assertEqual([k.id for k in found.keys], ["KEY-0001", "KEY-0002"])
        self.assertEqual(found.sha256, hashlib.sha256(REGISTER.encode("utf-8")).hexdigest())
        self.assertTrue(found.find("KEY-0002").revoked)
        self.assertEqual([k.id for k in found.of("person:owner")], ["KEY-0001"])

    def test_an_odd_key_a_key_twice_or_a_principal_that_is_not_a_person_is_refused_whole(self):
        for text in (REGISTER + '\n[[key]]\nid = "KEY-0001"\nprincipal = "person:x"\nscheme = "s"\npublic = "p"\n',
                     REGISTER.replace('principal = "person:ann"', 'principal = "model:ann"'),
                     REGISTER.replace('revoked = true', 'revoked = "yes"'),
                     REGISTER.replace('note = "added by a test"', 'colour = "red"'),
                     REGISTER.replace('schema = "hub-keys/1"', 'schema = "hub-keys/2"'),
                     REGISTER + 'extra = 1\n', REGISTER.replace('public = "another public line"', 'public = ""'),
                     REGISTER.replace('"another public line"', '"two\\nlines"'), "not toml [[[", "\x00"):
            with self.subTest(text[-40:]), self.assertRaises(keys.KeysError) as caught:
                keys.parse(text.encode("utf-8"))
            self.assertTrue(caught.exception.problems)
        with self.assertRaises(keys.KeysError):
            keys.parse(b"\xff\xfe")

    def test_more_than_fifty_keys_are_refused(self):
        rows = "".join(f'[[key]]\nid = "K{n}"\nprincipal = "person:p"\nscheme = "s"\npublic = "p"\n' for n in range(51))
        with self.assertRaises(keys.KeysError):
            keys.parse(('schema = "hub-keys/1"\n' + rows).encode())

    def test_no_register_is_none_and_a_named_file_that_is_not_there_is_an_error(self):
        self.assertIsNone(keys.read(None, None))
        folder = support.tmp(self)
        self.assertIsNone(keys.read(None, folder))
        with self.assertRaises(keys.KeysError):
            keys.read(folder / "none.toml")
        (folder / "hub").mkdir()
        (folder / "hub" / "keys.toml").write_text(REGISTER)
        self.assertEqual(keys.read(None, folder).sha256, hashlib.sha256(REGISTER.encode()).hexdigest())

    def test_the_reader_writes_nothing(self):
        text = Path(keys.__file__).read_text(encoding="utf-8")
        for word in ("write_text", "write_bytes", "open(", "unlink", "rename"):
            self.assertNotIn(word, text)


class Statement(unittest.TestCase):
    def record(self, **over):
        return make.changed({**g.decision(ident="dec-1", by="person:owner", word="accept", sha="a" * 64), **over}, ["about", "item"], "req-0123456789ab")

    def test_the_statement_is_the_six_lines_and_the_same_bytes_for_the_same_record(self):
        rec = self.record()
        text = proof.statement(rec, "KEY-0001", "demo")
        lines = text.split("\n")
        self.assertEqual(lines[-1], "")
        self.assertEqual(lines[:5], ["hub-statement/1", "purpose: hub-go", "principal: person:owner", "key: KEY-0001", "record: phase-decision/1 dec-1 demo"])
        self.assertEqual(lines[5], "sha256: " + spine.sha256_of(rec))
        self.assertEqual(len(lines), 7)
        self.assertEqual(text, proof.statement(json.loads(json.dumps(rec)), "KEY-0001", "demo"))
        text.encode("ascii")

    def test_it_changes_with_every_key_of_the_record_and_with_the_key_id(self):
        rec = self.record()
        base = proof.statement(rec, "KEY-0001", "demo")
        for path in leaves(rec):
            if not path or not isinstance(_get(rec, path), str) or path in (("schema",), ("by",), ("about", "library")):
                continue
            other = make.changed(rec, list(path), _get(rec, path) + "x")
            if path[0] == "about" and path[1] == "item":
                other["about"]["item"] = "req-ffffffffffff"
            self.assertNotEqual(proof.statement(other, "KEY-0001", "demo"), base, path)
        self.assertNotEqual(proof.statement(rec, "KEY-0002", "demo"), base)

    def test_a_record_with_no_id_a_delegate_a_notice_or_a_bad_key_cannot_be_stated(self):
        rec = self.record()
        for bad in ({k: v for k, v in rec.items() if k != "id"}, self.record(by="model:helper"), {**rec, "schema": "phase-notice/1"},
                    make.changed(rec, ["about", "library"], "plans"), make.changed(rec, ["about", "item"], "other")):
            with self.assertRaises(ValueError):
                proof.statement(bad, "KEY-0001", "demo")
        with self.assertRaises(ValueError):
            proof.statement(rec, "bad key\n", "demo")

    def test_a_list_and_a_level_record_can_be_stated_by_their_maker(self):
        self.assertIn("record: hub-actions/1 ACTIONS-0002", proof.statement(g.actions(), "KEY-0001", "demo"))
        self.assertIn("record: hub-level/1 LEVEL-0002", proof.statement(g.level(), "KEY-0001", "demo"))
        with self.assertRaises(ValueError):
            proof.statement(g.level(by="model:x"), "KEY-0001", "demo")

    def test_the_modules_read_no_clock_and_start_nothing(self):
        for name in ("proof.py", "keys.py"):
            text = (REPO / "hublib" / "executor" / name).read_text(encoding="utf-8")
            for word in ("time.time", "datetime.now", "subprocess", "os.system", "runner"):
                self.assertNotIn(word, text, name)


class Spine(unittest.TestCase):
    def test_the_spine_files_and_the_contract_are_unchanged_since_the_head_of_part_19(self):
        base = subprocess.run(["git", "rev-list", "-1", "--grep=docs: part 19", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        if not base:
            self.skipTest("no history to compare with")
        done = subprocess.run(["git", "diff", "--quiet", base, "--", "hublib/phasedoc.py", "hublib/records.py", "hublib/inputs.py", "hublib/registry.py", "docs/contract-17.md"],
                              cwd=REPO)
        self.assertEqual(done.returncode, 0)


if __name__ == "__main__":
    unittest.main()

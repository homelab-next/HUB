"""Step 3 of part 19 (docs/part-19.md, section 7): the table (`stand_in`, `[verify.NAME]`), the call of the verifier, its folder of three files and the owner-only
check. The verifier here is the STAND-IN of tests/exec/verifier_source.py: it proves nothing, and no key, tool or network is used."""

import json
import os
import sys
import unittest
from unittest import mock

from hublib.executor import adapters, keys, made, proving, table
from tests import support
from tests.exec import make
from tests.test_exec_proof_records import REGISTER

PUBLIC = "one public line (a stand-in, not a key)"


class Table(unittest.TestCase):
    def test_an_adapter_is_real_unless_its_entry_says_stand_in_and_a_notifier_and_a_verifier_never_are(self):
        got = table.parse({"launch": {"a": {"command": ["x"], "stand_in": True}}, "act": {"b": {"command": ["y"]}}, "notify": {"n": {"command": ["z"]}}, "verify": {"v": {"command": ["w"]}}})
        self.assertEqual([(a.name, a.real) for a in got.adapters], [("a", False), ("b", True), ("n", False), ("v", False)])
        self.assertEqual([a.name for a in got.real_adapters], ["b"])
        self.assertEqual(got.verifier.name, "v")
        self.assertEqual(got.find("verify", "v").seconds, 30)

    def test_the_mark_is_a_truth_value_and_only_launchers_and_action_adapters_take_it(self):
        for bad in ({"act": {"a": {"command": ["x"], "stand_in": "yes"}}}, {"notify": {"a": {"command": ["x"], "stand_in": True}}},
                    {"verify": {"a": {"command": ["x"], "stand_in": True}}}, {"verify": {"a": {"command": ["x"], "pass_env": ["X"]}}},
                    {"verify": {"a": {"command": ["x"]}, "b": {"command": ["x"]}}}, {"verify": {"a b": {"command": ["x"]}}}):
            with self.subTest(str(bad)), self.assertRaises(table.TableError):
                table.parse(bad)

    def test_the_mark_does_not_change_what_is_shown_of_an_adapter(self):
        a = table.parse({"act": {"a": {"command": ["x"]}}}).adapters[0]
        b = table.parse({"act": {"a": {"command": ["x"], "stand_in": True}}}).adapters[0]
        self.assertEqual(a.shown(), b.shown())


class Verifier(unittest.TestCase):
    def setUp(self):
        self.folder, self.script, words = make.verifier_standin(self)
        self.work = support.tmp(self)
        self.statement = "hub-statement/1\nsome six lines\n"
        self.public = PUBLIC

    def adapter(self, mode="ok"):
        _, script, words = make.verifier_standin(self, mode)
        self.script = script
        return table.parse({"verify": {"sig-check-stand-in": {"command": words, "seconds": 3}}}).verifier

    def ask(self, adapter, signature=None, public=None, scheme="example-scheme", name="q1"):
        public = self.public if public is None else public
        sig = signature if signature is not None else make.stand_in_signature(self.statement, self.public)
        return proving.ask(adapter, self.work / name, self.statement.encode(), sig.encode(), public.encode(), scheme, self.folder)

    def marks(self):
        path = self.script.parent / "mark"
        return path.read_text().splitlines() if path.exists() else []

    def test_describe_is_read_as_a_verifier_and_the_name_is_marked_a_stand_in(self):
        facts, got = proving.describe(self.adapter(), self.folder)
        self.assertTrue(facts["usable"], facts)
        self.assertEqual((facts["name"], facts["schemes"]), ("sig-check-stand-in", ["example-scheme"]))
        self.assertIn("stand-in", facts["name"])

    def test_a_wrong_name_or_an_odd_describe_is_not_usable(self):
        for mode in ("wrongname", "extrakey", "nonsense", "flood", "twolines", "hang"):
            with self.subTest(mode):
                self.assertFalse(proving.describe(self.adapter(mode), self.folder)[0]["usable"])

    def test_the_stand_in_rule_holds_for_the_hash_and_for_nothing_else(self):
        adapter = self.adapter()
        row = self.ask(adapter)
        self.assertEqual((row["state"], row["exit"]), ("holds", 0))
        self.assertEqual(self.marks(), ["verify example-scheme"])
        self.assertEqual(self.ask(adapter, signature="0" * 64, name="q2")["state"], "does not hold")
        self.assertEqual(self.ask(adapter, scheme="another", name="q3")["state"], "does not hold")

    def test_a_verifier_that_hangs_prints_nonsense_or_adds_a_key_is_does_not_hold_with_a_reason(self):
        for mode in ("hang", "nonsense", "extrakey", "flood", "twolines", "badstate", "failexit"):
            with self.subTest(mode):
                row = self.ask(self.adapter(mode), name="q-" + mode)
                self.assertEqual(row["state"], "does not hold")
                self.assertTrue(row["note"], mode)
                self.assertNotIn("\n", row["note"])
        self.assertEqual(self.ask(self.adapter("hang"), name="q-hang2")["exit"], -1)

    def test_a_verifier_that_says_holds_to_everything_holds_the_hub_takes_its_word(self):
        self.assertEqual(self.ask(self.adapter("holds-all"), signature="nonsense", name="q-all")["state"], "holds")

    def test_the_public_line_handed_is_the_registers_and_the_folder_is_made_once(self):
        adapter = self.adapter()
        other = "a different public line that the case holds"
        self.assertEqual(self.ask(adapter, public=other, name="q-other")["state"], "does not hold")      # signed over the register's line: not this one
        self.assertEqual((self.work / "q-other" / "public").read_bytes(), other.encode())
        again = self.ask(adapter, name="q-again")
        self.assertEqual(again["state"], "holds")
        self.assertEqual((self.work / "q-again" / "public").read_bytes(), PUBLIC.encode())
        with self.assertRaises(made.RunError):
            proving.lay_out(self.work / "q-again", self.statement.encode(), b"other signature", PUBLIC.encode())
        marks = len(self.marks())
        with self.assertRaises(made.RunError):
            self.ask(adapter, public="changed", name="q-again")
        self.assertEqual(len(self.marks()), marks)                                                  # the verifier was not called

    def test_the_rows_carry_the_hashes_of_the_three_files(self):
        row = self.ask(self.adapter())
        import hashlib
        self.assertEqual(row["public_sha256"], hashlib.sha256(PUBLIC.encode()).hexdigest())
        self.assertEqual(row["statement_sha256"], hashlib.sha256(self.statement.encode()).hexdigest())


class Standing(unittest.TestCase):
    def setUp(self):
        self.folder, self.script, self.words = make.verifier_standin(self)
        self.table = table.parse({"act": {"c": {"command": ["x"]}}, "verify": {"sig-check-stand-in": {"command": self.words}}}, self.folder / "adapters.toml")
        self.register = keys.parse(REGISTER.encode(), self.folder / "keys.toml")

    def test_a_table_the_account_can_write_is_reported_and_a_real_adapter_is_not_run(self):
        found = proving.changeable(self.table, self.register)
        self.assertEqual(found[:2], ["the table of adapters", "the register of keys"])
        self.assertEqual(proving.standing(self.table, self.register)[0], proving.CHANGEABLE)
        self.assertIsNotNone(proving.standing(self.table, self.register)[1])

    def test_with_nothing_the_account_can_write_it_is_owner_only(self):
        with mock.patch.object(proving, "can_write", return_value=False):
            self.assertEqual(proving.changeable(self.table, self.register), [])
            self.assertEqual(proving.standing(self.table, self.register), (proving.OWNER_ONLY, None))
        for what, arg in (("the table of adapters", "adapters.toml"), ("the register of keys", "keys.toml")):
            with mock.patch.object(proving, "can_write", side_effect=lambda p, a=arg: str(p).endswith(a)):
                self.assertEqual(proving.changeable(self.table, self.register), [what])

    def test_the_verifiers_program_counts(self):
        with mock.patch.object(proving, "can_write", side_effect=lambda p: p is not None and str(p) == proving.program_of(self.table.verifier)):
            self.assertEqual(proving.changeable(self.table, self.register), ["the verifier's program"])

    def test_no_verifier_or_no_register_is_a_refusal_with_its_reason(self):
        none = table.parse({"act": {"c": {"command": ["x"]}}}, self.folder / "adapters.toml")
        with mock.patch.object(proving, "can_write", return_value=False):
            self.assertIn("no verifier", proving.standing(none, self.register)[1])
            self.assertIn("no register", proving.standing(self.table, None)[1])

    def test_can_write_asks_the_operating_system_about_the_file_and_its_folder(self):
        path = self.folder / "f"
        path.write_text("x")
        self.assertTrue(proving.can_write(path))
        self.assertTrue(proving.can_write(self.folder / "not-there"))                                   # the folder is ours
        self.assertFalse(proving.can_write(None))
        self.assertFalse(proving.can_write("/proc/version"))


class Listing(unittest.TestCase):
    def adapters(self, text):
        folder = support.tmp(self)
        path = support.write(folder, "adapters.toml", text)
        code, out, err = support.inproc(["exec", "adapters", "--adapters", str(path), "--keys", str(support.write(folder, "keys.toml", REGISTER)), "--json"])
        return code, json.loads(out)

    def test_exec_adapters_prints_real_or_stand_in_beside_each_adapter_and_what_a_real_one_needs(self):
        _, script = make.standin(self)
        _, verifier, words = make.verifier_standin(self)
        env = '["STANDIN_NAME", "STANDIN_KIND"]'
        entry = lambda name, mark: f'[act.{name}]\ncommand = ["{sys.executable}", "{script}"]\nseconds = 5\npass_env = {env}\n{mark}\n'
        text = entry("plain", "") + entry("marked", "stand_in = true") + make.verifier_table([], words)
        with mock.patch.dict(os.environ, {"STANDIN_NAME": "plain", "STANDIN_KIND": "act", "STANDIN_ACTIONS": "action.a"}):
            code, said = self.adapters(text)
        rows = {r["name"]: r for r in said["data"]["adapters"]}
        self.assertEqual(code, 3)                                                                   # "marked" answers as "plain": not the adapter its entry names
        self.assertEqual((rows["plain"]["real"], rows["marked"]["real"], rows["sig-check-stand-in"]["real"]), (True, False, None))
        self.assertEqual(rows["sig-check-stand-in"]["schemes"], ["example-scheme"])
        self.assertEqual(said["data"]["real"]["verifier"], "sig-check-stand-in")
        self.assertFalse(said["data"]["real"]["owner_only"])                                       # the test's own folder is writable by the test
        self.assertEqual(said["data"]["real"]["adapters"], ["plain"])

    def test_a_table_of_stand_ins_says_nothing_of_a_register(self):
        _, script = make.standin(self)
        code, said = self.adapters(make.table_text([("act", "plain", script, 5, [])]))
        self.assertNotIn("real", said["data"])
        self.assertIs(said["data"]["adapters"][0]["real"], False)


if __name__ == "__main__":
    unittest.main()

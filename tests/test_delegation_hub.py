"""Revision 6, what the hub does (docs/revision-6.md, section 6), proved with the reference module as the one `notes` module and invented records:
a full small loop with a list, a level, a delegate's decision that counts and is applied with a notice, one below the level, one hit by a
restraint, the owner's; `hub loop run` not stopping on a row a delegate may decide and stopping on one only the owner may. No sibling is needed."""
import json
import os
import sys
import unittest

from hublib import authority, case as case_module, phasedoc, records
from . import delegation_cases as dc
from . import test_case
from .support import REPO, inproc, inproc_json, tmp, write

REFMOD = REPO / "tests" / "conformance" / "refmod.py"
LOOP = '''schema = "loadout-record/1"
kind = "loop"
id = "loop.small"

[[steps]]
id = "first"
phase = "notes"
hand_in = ["own-latest", "inputs:LEARN_20261214T090000Z.md", "authority:actions", "authority:level", "records:decisions"]
doer = { role = "note-taker", shape = "person" }
needs_back = ["decisions"]

[[steps]]
id = "second"
phase = "notes"
hand_in = ["own-latest", "inputs:LEARN_20261214T090000Z.md", "authority:actions", "authority:level", "records:decisions"]
doer = { role = "note-taker", shape = "person" }
needs_back = ["decisions"]
'''


def small_case(test, list_edit=None, with_list=True):
    """(case, commands table, scene): a case holding the lesson as an input, the list and the level under authority/, and the first notes document."""
    work = tmp(test)
    store = work / "store"
    store.mkdir()
    (work / "w").mkdir()
    sc = dc.scene(work / "w", (lambda parts: list_edit(parts["list"])) if list_edit else None)      # the decision names the list as edited
    code, doc, err = inproc_json(["case", "new", "--store", store, "--id", "C-1", "--loop", write(work, "loop.toml", LOOP), "--opened-at", "2026-12-09T09:00:00Z"])
    test.assertEqual(code, 0, err)
    case = store / "cases" / "C-1"
    test.assertEqual(inproc(["case", "add", case, "inputs", sc["lesson"]])[0], 0)
    if with_list:
        test.assertEqual(inproc(["case", "add", case, "authority", sc["files"][0], sc["files"][1]])[0], 0)
    table = test_case.table(work)
    return case, table, sc


def step(case, table, when):
    return inproc_json(["loop", "step", case, "--commands", table, "--made-at", when])


def decision_file(work, sc, **edit):
    rec = json.loads(sc["decision"].read_text(encoding="utf-8"))
    rec.update(edit)
    return write(work, f"{rec['id']}.json", rec)


class Hand(unittest.TestCase):
    def test_a_list_and_a_level_are_filed_checked_and_a_wrong_file_is_refused(self):
        case, table, sc = small_case(self)
        self.assertEqual(sorted(os.listdir(case / "records" / "authority")), ["actions.json", "level-0.json"])
        bad = write(tmp(self), "bad.json", {"schema": "hub-actions/1", "id": "X"})
        code, out, err = inproc(["case", "add", case, "authority", bad])
        self.assertEqual(code, 1)
        self.assertEqual(inproc(["case", "add", case, "authority", sc["decision"]])[0], 1)          # a decision is not an authority record

    def test_a_list_no_person_issued_is_filed_and_said_to_count_for_nothing(self):
        work = tmp(self)
        listing = {**dc.LIST, "issued_by": "model:drafter"}
        case, table, sc = small_case(self, with_list=False)
        code, doc, err = inproc_json(["case", "add", case, "authority", write(work, "a.json", listing)])
        self.assertEqual(code, 0, err)
        self.assertTrue(any("not issued by a person" in n for n in doc["notes"]))

    def test_the_hand_in_rules_name_the_list_and_every_level_record_in_name_order(self):
        case, table, sc = small_case(self)
        code, doc, _ = inproc_json(["loop", "step", case, "--dry-run"])
        self.assertEqual(code, 0)
        text = "\n".join(doc["data"]["lines"])
        self.assertIn("records/authority/actions.json", text)
        self.assertIn("records/authority/level-0.json", text)


class Decide(unittest.TestCase):
    def setUp(self):
        self.case, self.table, self.sc = small_case(self)
        self.assertEqual(step(self.case, self.table, dc.T1)[0], 0)
        self.doc = next((self.case / "documents").iterdir())
        self.inputs = [self.sc["lesson"], *self.sc["files"]]
        self.work = tmp(self)

    def check(self, path, *more):
        return inproc_json(["decide", "check", path, self.doc, *self.inputs, *more])

    def test_check_exits_0_when_it_counts_and_1_when_it_does_not_naming_why(self):
        code, doc, _ = self.check(self.sc["decision"])
        self.assertEqual((code, doc["data"]["counts"], doc["data"]["entry"]), (0, True, "ACT-01"))
        below = decision_file(self.work, self.sc, id="dec-below", under={**self.sc["record"]["under"], "level": "raised"})
        code, doc, _ = self.check(below)
        self.assertEqual(code, 1)
        self.assertIn("not in force", json.dumps(doc))
        person = decision_file(self.work, self.sc, id="dec-p", by="person:owner")
        self.assertEqual(self.check(person)[0], 0)

    def test_check_with_no_list_handed_in_says_so(self):
        code, doc, _ = inproc_json(["decide", "check", self.sc["decision"], self.doc, self.sc["lesson"]])
        self.assertEqual(code, 1)
        self.assertIn("no list of authorized actions was handed in", json.dumps(doc))

    def test_who_says_the_owner_always_and_each_entry_that_allows_a_delegate(self):
        row = next(r["id"] for r in phasedoc.parse(self.doc)[0]["proposed"])
        code, out, _ = inproc(["decide", "who", self.doc, row, *self.inputs])
        self.assertEqual(code, 0)
        self.assertIn("owner: always", out)
        self.assertIn("loop-manager: may accept under ACT-01 at level routine (tell: now)", out)
        code, doc, _ = inproc_json(["decide", "who", self.doc, row, *self.inputs])
        self.assertEqual([m["entry"] for m in doc["data"]["may"]], ["ACT-01"])

    def test_who_says_why_none_does(self):
        row = next(r["id"] for r in phasedoc.parse(self.doc)[0]["proposed"])
        listing = write(self.work, "l.json", {**dc.LIST, "restraint": [dc.RESTRAINT]})
        code, out, _ = inproc(["decide", "who", self.doc, row, self.sc["lesson"], listing, self.sc["files"][1]])
        self.assertIn("no delegate may decide it now", out)
        self.assertIn("RST-01", out)
        code, out, _ = inproc(["decide", "who", self.doc, row, self.sc["lesson"]])
        self.assertIn("no list of authorized actions was handed in", out)

    def test_decision_new_under_fills_the_list_the_entry_and_the_level(self):
        code, out, _ = inproc(["decision", "new", self.sc["lesson"], dc.LESSON, "--under", self.sc["files"][0], "--entry", "ACT-01",
                               "--level-from", self.sc["files"][1]])
        self.assertEqual(code, 0)
        self.assertIn('origin = "delegated"', out)
        self.assertIn('as_role = "loop-manager"', out)
        self.assertIn('entry = "ACT-01"', out)
        self.assertIn('level = "routine"', out)
        self.assertEqual(inproc(["decision", "new", self.sc["lesson"], dc.LESSON, "--under", self.sc["files"][0], "--entry", "ACT-99"])[0], 2)
        self.assertEqual(inproc(["decision", "new", self.sc["lesson"], dc.LESSON, "--under", self.sc["files"][0]])[0], 2)


class Loop(unittest.TestCase):
    def setUp(self):
        self.work = tmp(self)

    def file(self, case, sc, **edit):
        self.assertEqual(inproc(["case", "add", case, "decisions", decision_file(self.work, sc, **edit)])[0], 0)

    def test_a_row_a_delegate_may_decide_is_owed_by_the_role_or_the_owner_and_does_not_stop_the_loop(self):
        case, table, sc = small_case(self)
        self.assertEqual(step(case, table, dc.T1)[0], 0)
        code, doc, _ = inproc_json(["loop", "next", case])
        self.assertEqual(doc["data"]["answer"], "run")
        text = inproc(["loop", "next", case])[1]
        self.assertIn("owed decisions by loop-manager (may decide under ACT-01), or the owner", text)
        code, doc, err = inproc_json(["loop", "run", case, "--commands", table, "--made-at", dc.T2, "--until", "second"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(os.listdir(case / "documents")), 2)

    def test_a_row_only_the_owner_may_decide_is_owed_by_the_owner_and_stops_it(self):
        case, table, sc = small_case(self, list_edit=lambda l: l.update(restraint=[dc.RESTRAINT]))
        self.assertEqual(step(case, table, dc.T1)[0], 0)
        code, doc, _ = inproc_json(["loop", "next", case])
        self.assertEqual(doc["data"]["answer"], "owed")
        self.assertIn("owed decisions by the owner", inproc(["loop", "next", case])[1])
        code, doc, err = inproc_json(["loop", "run", case, "--commands", table, "--made-at", dc.T2])
        self.assertEqual(len(os.listdir(case / "documents")), 1)

    def test_with_no_list_every_waiting_row_is_the_owners_as_before(self):
        case, table, sc = small_case(self, with_list=False)
        self.assertEqual(step(case, table, dc.T1)[0], 0)
        self.assertIn("owed decisions by", inproc(["loop", "next", case])[1])
        self.assertNotIn("may decide under", inproc(["loop", "next", case])[1])
        self.assertEqual(inproc_json(["loop", "next", case])[1]["data"]["answer"], "owed")

    def test_a_delegates_decision_counts_is_applied_with_a_notice_and_shown_on_the_status_page(self):
        case, table, sc = small_case(self)
        self.assertEqual(step(case, table, dc.T1)[0], 0)
        code, out, err = inproc(["case", "add", case, "decisions", sc["decision"]])
        self.assertEqual(code, 0, err)
        self.assertIn("told at once", out)
        notices = os.listdir(case / "records" / "notices")
        self.assertEqual(len(notices), 1)
        note = records.read(case / "records" / "notices" / notices[0])[0]
        self.assertEqual((note["schema"], note["decision"], note["as_role"], note["under"]["entry"], note["about"]["item"]),
                         ("phase-notice/1", "accept", "loop-manager", "ACT-01", dc.LESSON))
        self.assertEqual(records.problems(note), [])
        self.assertEqual(inproc(["case", "add", case, "decisions", sc["decision"]])[0], 1)          # never over what is there
        code, doc, err = step(case, table, dc.T2)
        self.assertEqual(code, 0, err)
        second = sorted(os.listdir(case / "documents"))[-1]
        data = phasedoc.parse(case / "documents" / second)[0]
        row = next(r for r in data["read"] if r["kind"] == "decision")
        self.assertEqual((row["effect"], row["under"]), ("applied", {"entry": "ACT-01", "level": "routine"}))
        text = inproc(["case", "status", case])[1]
        self.assertIn("decided under delegation", text)
        self.assertIn("told at once", text)
        self.assertIn("under ACT-01 at level routine", text)

    def test_tell_after_writes_no_notice_and_the_status_page_says_the_owner_is_told_afterwards(self):
        case, table, sc = small_case(self, list_edit=lambda l: l["action"][0].update(tell="after"))
        self.assertEqual(step(case, table, dc.T1)[0], 0)
        self.assertEqual(inproc(["case", "add", case, "decisions", sc["decision"]])[0], 0)
        self.assertEqual(os.listdir(case / "records" / "notices"), [])
        self.assertIn("(the owner is told afterwards)", inproc(["case", "status", case])[1])

    def test_a_decision_below_the_level_or_hit_by_a_restraint_counts_for_nothing_and_is_not_listed(self):
        for name, edit in (("below", lambda l: l["action"][0].update(from_level="raised")),
                           ("restraint", lambda l: l.update(restraint=[dc.RESTRAINT]))):
            with self.subTest(name):
                case, table, sc = small_case(self, list_edit=edit)
                self.assertEqual(step(case, table, dc.T1)[0], 0)
                self.assertEqual(inproc(["case", "add", case, "decisions", sc["decision"]])[0], 0)
                self.assertEqual(os.listdir(case / "records" / "notices"), [])
                self.assertEqual(inproc_json(["loop", "step", case, "--commands", table, "--made-at", dc.T2])[0], 1)          # the row still waits: the owner's
                code, doc, err = inproc_json(["loop", "step", case, "--commands", table, "--made-at", dc.T2, "--step", "second", "--owed-anyway", "go on", "--by", "person:owner"])
                self.assertEqual(code, 0, err)
                second = sorted(os.listdir(case / "documents"))[-1]
                row = next(r for r in phasedoc.parse(case / "documents" / second)[0]["read"] if r["kind"] == "decision")
                self.assertEqual(row["effect"], "counts-for-nothing")
                self.assertNotIn("decided under delegation", inproc(["case", "status", case])[1])

    def test_the_owners_decision_counts_whatever_the_list_says_and_writes_no_notice(self):
        case, table, sc = small_case(self, list_edit=lambda l: l.update(restraint=[dc.RESTRAINT]))
        self.assertEqual(step(case, table, dc.T1)[0], 0)
        owner = decision_file(self.work, sc, id="dec-owner", by="person:owner")
        rec = json.loads(owner.read_text(encoding="utf-8"))
        for key in ("origin", "as_role", "under"):
            rec.pop(key)
        self.assertEqual(inproc(["case", "add", case, "decisions", write(self.work, "o.json", rec)])[0], 0)
        self.assertEqual(os.listdir(case / "records" / "notices"), [])
        self.assertEqual(step(case, table, dc.T2)[0], 0)
        second = sorted(os.listdir(case / "documents"))[-1]
        row = next(r for r in phasedoc.parse(case / "documents" / second)[0]["read"] if r["kind"] == "decision")
        self.assertEqual(row["effect"], "applied")
        self.assertNotIn("under", row)


if __name__ == "__main__":
    unittest.main()

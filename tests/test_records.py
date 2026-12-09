"""The four records: the form printed, the reader, and the problems of a filled one."""
import unittest

from hublib import records
from .samples import H1, H2
from .support import tmp, write

REF = {"library": "plans", "id": "PLN-0001", "sha256": H1}
ABOUT = {"library": "plans", "item": "PLN-0001", "item_sha256": H1}
WHEN = "2026-12-08T10:00:00Z"


def outcome(**over):
    base = {"schema": "phase-outcome/1", "item": dict(REF), "document": H2, "result": "done", "what": "", "evidence": [H1, "ticket:T-1"],
            "by": "person:operator", "made_at": WHEN}
    base.update(over)
    return base


def issue(**over):
    base = {"schema": "phase-issue/1", "phase": "plans", "kind": "blocked", "what": "No access.", "by": "person:operator",
            "made_at": WHEN, "item": dict(REF)}
    base.update(over)
    return base


def proposal(**over):
    base = {"schema": "phase-proposal/1", "id": "prop-1", "source": {"file": "owner.txt", "text": "Check the figures.", "sha256": H1, "line": 3},
            "becomes": {"library": "notes", "kind": "note", "text": "Check the figures."}, "by": "model:drafter", "taken_by": ""}
    base.update(over)
    return base


def decision(**over):
    base = {"schema": "phase-decision/1", "id": "dec-1", "about": dict(ABOUT), "decision": "accept", "reason": "", "by": "person:reviewer",
            "made_at": WHEN}
    base.update(over)
    return base


class Forms(unittest.TestCase):
    def test_every_form_reads_back_and_a_blank_one_has_problems(self):
        for name, schema in records.SCHEMAS.items():
            with self.subTest(name):
                text = records.form(name, library="plans", id="PLN-0001", sha256=H1, phase="plans", file="owner.txt", text="a line")
                record, notes = records.read(text)
                self.assertEqual(notes, [])
                self.assertEqual(record["schema"], schema)
                self.assertTrue(records.problems(record))

    def test_a_form_names_what_is_known_and_leaves_the_rest(self):
        record, _ = records.read(records.form("outcome", library="plans", id="PLN-0001", sha256=H1, document=H2))
        self.assertEqual(record["item"], REF)
        self.assertEqual(record["document"], H2)
        self.assertEqual(record["result"], "")

    def test_a_filled_form_is_whole(self):
        text = records.form("outcome", library="plans", id="PLN-0001", sha256=H1).replace('result = ""', 'result = "done"') \
            .replace('by = "person:"', 'by = "person:operator"').replace('made_at = ""', f'made_at = "{WHEN}"')
        record, _ = records.read(text)
        self.assertEqual(records.problems(record), [])

    def test_a_hostile_value_in_prefill_stays_a_value(self):
        text = records.form("proposal", library="notes", file="a\"b", text="line {x}\n[evil]\nkey = 1")
        record, notes = records.read(text)
        self.assertEqual(notes, [])
        self.assertEqual(record["source"]["text"], "line {x}\n[evil]\nkey = 1")
        self.assertNotIn("evil", record)

    def test_unknown_record(self):
        with self.assertRaises(ValueError):
            records.form("nothing")


class Outcome(unittest.TestCase):
    def test_whole(self):
        self.assertEqual(records.problems(outcome()), [])

    def test_the_item_is_library_id_and_item_hash(self):
        for bad in ({"id": "PLN-0001", "sha256": H1}, {"library": "nosuch", "id": "x", "sha256": H1}, {"library": "plans", "id": "x", "sha256": "abc"},
                    {"library": "plans", "id": "", "sha256": H1}, "text"):
            with self.subTest(str(bad)):
                self.assertTrue(records.problems(outcome(item=bad)))

    def test_result_words_and_the_reason_where_required(self):
        for word in records.RESULTS:
            self.assertEqual(records.problems(outcome(result=word, what="a reason")), [])
        self.assertTrue(records.problems(outcome(result="finished")))
        for word in ("done-differently", "partly"):
            self.assertTrue(any("what" in p for p in records.problems(outcome(result=word, what=""))))
        for word in ("done", "not-done", "not-applicable"):
            self.assertEqual(records.problems(outcome(result=word)), [])

    def test_reasons_are_one_line(self):
        self.assertTrue(records.problems(outcome(result="partly", what="a\nb")))
        self.assertTrue(records.problems(outcome(result="partly", what="x" * 401)))

    def test_values_are_measure_value_unit_how(self):
        row = {"measure": "time to detect", "value": 4, "unit": "hours", "how": "from the ticket"}
        self.assertEqual(records.problems(outcome(values=[row])), [])
        self.assertTrue(records.problems(outcome(values=[dict(row, value=1.5)])))
        self.assertTrue(records.problems(outcome(values=[dict(row, how="")])))
        self.assertTrue(records.problems(outcome(values=[dict(row, extra="x")])))
        self.assertEqual(records.problems(outcome(values=[dict(row, value="1.5")])), [])

    def test_evidence_is_hashes_and_locators_only(self):
        self.assertTrue(records.problems(outcome(evidence=["a free sentence"])))
        self.assertTrue(records.problems(outcome(evidence=["file:/srv/data/x"])))
        self.assertTrue(records.problems(outcome(evidence="x")))

    def test_a_principal_and_a_time(self):
        self.assertTrue(records.problems(outcome(by="operator")))
        self.assertTrue(records.problems(outcome(made_at="yesterday")))
        self.assertEqual(records.problems(outcome(by="model:agent-1")), [])

    def test_unknown_keys_are_a_misspelling(self):
        self.assertTrue(any("not one the record has" in p for p in records.problems(outcome(resultt="done"))))


class Issue(unittest.TestCase):
    def test_whole_with_and_without_an_item(self):
        self.assertEqual(records.problems(issue()), [])
        self.assertEqual(records.problems({k: v for k, v in issue().items() if k != "item"}), [])
        self.assertEqual(records.problems(issue(item={})), [])

    def test_kind_phase_and_line(self):
        self.assertTrue(records.problems(issue(kind="broken")))
        self.assertTrue(records.problems(issue(phase="nosuch")))
        self.assertTrue(records.problems(issue(phase="")))
        self.assertTrue(records.problems(issue(what="")))
        for kind in records.ISSUE_KINDS:
            self.assertEqual(records.problems(issue(kind=kind)), [])


class Proposal(unittest.TestCase):
    def test_whole(self):
        self.assertEqual(records.problems(proposal()), [])

    def test_the_source_is_a_file_name_and_the_line_text(self):
        self.assertTrue(records.problems(proposal(source={"file": "a/b.txt", "text": "x"})))
        self.assertTrue(records.problems(proposal(source={"file": "a.txt", "text": ""})))
        self.assertEqual(records.problems(proposal(source={"file": "a.txt", "text": "x"})), [])       # the hints may be left out
        self.assertTrue(records.problems(proposal(source={"file": "a.txt", "text": "x", "line": -1})))

    def test_becomes_is_an_item_of_a_module(self):
        self.assertTrue(records.problems(proposal(becomes={"library": "notes", "kind": "weird", "text": "x"})))
        self.assertTrue(records.problems(proposal(becomes={"library": "nosuch", "kind": "note", "text": "x"})))
        self.assertTrue(records.problems(proposal(becomes={"library": "notes", "kind": "note", "text": "x", "id": "bad"})))
        self.assertEqual(records.problems(proposal(becomes={"library": "notes", "kind": "note", "text": "x", "id": "NOTE-004"})), [])

    def test_only_a_person_takes_it_and_a_model_is_not_refused(self):
        self.assertEqual(records.problems(proposal(taken_by="model:drafter")), [])
        self.assertEqual(records.counts(proposal(taken_by="model:drafter"))[0], False)
        self.assertEqual(records.counts(proposal())[0], False)
        self.assertEqual(records.counts(proposal(taken_by="person:owner"))[0], True)
        self.assertTrue(records.taken(proposal(taken_by="person:owner")))
        self.assertFalse(records.taken(proposal(taken_by="persona:red-team")))
        self.assertTrue(records.problems(proposal(taken_by="owner")))


class Decision(unittest.TestCase):
    def test_whole(self):
        self.assertEqual(records.problems(decision()), [])
        self.assertEqual(records.problems(decision(decision="reject", reason="not now")), [])

    def test_reject_needs_a_one_line_reason(self):
        self.assertTrue(any("reason" in p for p in records.problems(decision(decision="reject"))))
        self.assertTrue(records.problems(decision(decision="reject", reason="a\nb")))
        self.assertTrue(records.problems(decision(decision="maybe")))

    def test_a_model_decision_is_reported_as_counting_for_nothing_never_refused(self):
        found = decision(by="model:agent-1")
        self.assertEqual(records.problems(found), [])
        self.assertEqual(records.counts(found), (False, "no list of authorized actions was handed in", None))
        self.assertEqual(records.counts(decision(by="persona:red"))[0], False)
        self.assertEqual(records.counts(decision())[0], True)
        self.assertTrue(records.problems(decision(by="reviewer")))

    def test_about_names_library_id_and_item_hash(self):
        self.assertTrue(records.problems(decision(about={"library": "plans", "id": "PLN-0001"})))


class Locate(unittest.TestCase):
    def doc(self, sha):
        return {"items": [{"id": "PLN-0001", "sha256": sha}]}

    def test_an_item_reworded_since_is_still_found_by_its_id(self):
        item, how = records.locate(outcome(), self.doc(H1))
        self.assertEqual((item["id"], how), ("PLN-0001", "same"))
        item, how = records.locate(outcome(), self.doc(H2))
        self.assertEqual((item["id"], how), ("PLN-0001", "reworded"))
        self.assertEqual(records.locate(outcome(item={**REF, "id": "PLN-0002"}), self.doc(H1)), (None, "missing"))
        self.assertEqual(records.locate(decision(), self.doc(H1))[1], "same")


class Reader(unittest.TestCase):
    def test_json_and_toml(self):
        self.assertEqual(records.read('{"schema": "phase-decision/1"}')[0], {"schema": "phase-decision/1"})
        self.assertEqual(records.read('schema = "phase-decision/1"\nx = 1.5\n')[0], {"schema": "phase-decision/1", "x": "1.5"})

    def test_a_path(self):
        folder = tmp(self)
        path = write(folder, "d.toml", records.form("decision"))
        self.assertIsNotNone(records.read(path)[0])
        self.assertIsNone(records.read(folder / "missing.toml")[0])

    def test_hostile_text_is_never_a_traceback(self):
        for text in ("", "[[[[", "a = ", "{" * 50000, "[" * 50000, '{"a": 1, "a": 2}', "[1]", "\x00x", "a = 1e999", "x = nan",
                     '{"x": NaN}', "a = {" * 5000, "\ud800", b"\xff\xfe".decode("latin-1"), "x" * 300000):
            with self.subTest(text[:20]):
                record, notes = records.read(text)
                self.assertTrue(record is None or isinstance(record, dict))
                if record is None:
                    self.assertTrue(notes)

    def test_problems_never_raise_on_odd_shapes(self):
        for odd in (None, 5, "x", [], {}, {"schema": 5}, {"schema": "phase-outcome/1", "item": 5, "values": {"a": 1}, "evidence": 7},
                    {"schema": "phase-proposal/1", "source": [], "becomes": "x"}, {"schema": "phase-decision/1", "about": [1]},
                    {"schema": "phase-issue/1", "item": [1], "phase": 5, 5: 6}):
            with self.subTest(str(odd)):
                self.assertIsInstance(records.problems(odd), list)
                records.counts(odd)
                records.locate(odd if isinstance(odd, dict) else {}, {"items": [5]}) if False else None



class Patch1Kinds(unittest.TestCase):
    """6.1 P1: `counts` is handed the kinds of every item the row concerns."""

    def decide(self, kinds, entry_kind="step", restraint=None):
        from . import delegation_cases as dc
        from hublib import inputs, registry
        import json
        work = tmp(self)
        listing = json.loads(json.dumps(dc.LIST))
        listing["action"][0]["library"] = "plans"
        if entry_kind:
            listing["action"][0]["about_kind"] = entry_kind
        else:
            listing["action"][0].pop("about_kind")
        if restraint:
            listing["restraint"] = [restraint]
        path = write(work, "actions.json", listing)
        level = write(work, "level.json", dc.LEVEL)
        found = inputs.read_all([path, level], registry.default())
        rec = {"schema": "phase-decision/1", "id": "d", "about": {"library": "learn", "item": "PRP-1", "item_sha256": "0" * 64}, "decision": "accept",
               "by": "model:x", "made_at": dc.DECIDED, "as_role": dc.ROLE,
               "under": {"actions": "ACTIONS-0001", "actions_sha256": inputs.read_input(path).sha256, "entry": "ACT-01", "level": "routine"}}
        listing["action"][0]["change"] = "add-prerequisite"
        return records.counts(rec, {"library": "plans", "kinds": kinds, "change": "add-prerequisite"}, found)

    def test_every_item_must_fit_an_entry_and_a_restraint_applies_if_any_does(self):
        self.assertTrue(self.decide(["step", "step"])[0])
        said = self.decide(["step", "limit"])
        self.assertEqual((said[0], said[1].endswith("does not match: about_kind")), (False, True))
        said = self.decide(["step"], restraint={"id": "RST-1", "what": "x", "library": "plans", "about_kind": "limit", "never": True, "checked_by": "nothing"})
        self.assertTrue(said[0])
        said = self.decide(["step", "limit"], entry_kind="step", restraint={"id": "RST-1", "what": "x", "library": "plans", "about_kind": "limit", "never": True,
                                                                       "checked_by": "nothing"})
        self.assertIn("RST-1", said[1])

    def test_where_no_item_can_be_found_an_entry_with_a_kind_does_not_fit_and_says_so(self):
        said = self.decide([])
        self.assertEqual(said[0], False)
        self.assertIn("could not be told", said[1])
        self.assertTrue(self.decide([], entry_kind=None)[0])

    def test_the_plain_decision_form_offers_the_origin_words(self):
        form = records.form("decision", library="notes", id="NOTE-001", sha256="0" * 64)
        self.assertIn("directed, recommended-approved, recommended-modified, recommended-rejected, delegated", form)
        self.assertIn("# as_role", form)


if __name__ == "__main__":
    unittest.main()

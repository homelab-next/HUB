"""The shipped examples are what the code makes, and they pass the checker."""
import unittest

from hublib import inputs, phasedoc, records
from tests import make_examples
from .conformance import story
from .support import EXAMPLES, tmp

CASE = EXAMPLES / "case"
ONE, TWO = CASE / "NOTES_20261208T090000Z.md", CASE / "NOTES_20261215T090000Z.md"


def files(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Examples(unittest.TestCase):
    def test_the_shipped_files_are_byte_for_byte_what_the_script_makes(self):
        made = tmp(self) / "ex"
        self.assertEqual(make_examples.main([str(made)]), 0)
        self.assertEqual(files(made), files(EXAMPLES))
        self.assertEqual(sorted(files(EXAMPLES)), sorted(["case/NOTES_20261208T090000Z.md", "case/NOTES_20261215T090000Z.md",
                                                          "case/NOTES_20261222T090000Z.md", "case/proposals-later/proposal-1.toml",
                                                          "case/proposals-later/proposal-3.toml", "case/owner.txt", "case/lessons/LEARN_20261210T090000Z.md", "case/lessons/decision-learn-1.toml", "case/hub/decision-1.toml", "case/hub/decision-2.toml", "case/hub/issue-1.toml",
                                                          "case/hub/outcome-1.toml", "case/hub/outcome-2.toml",
                                                          "case/proposals/proposal-1.toml", "case/proposals/proposal-2.toml",
                                                          "case/proposals/proposal-3.toml"]))

    def test_the_third_document_supersedes_the_second_and_says_what_it_left_out(self):
        three = phasedoc.parse(CASE / "NOTES_20261222T090000Z.md")[0]
        self.assertEqual(three["supersedes"]["name"], TWO.name)
        self.assertEqual((three["revised_from"], three["changes"]), (None, []))
        self.assertEqual([(r["item"], r["why"]) for r in three["not_carried"]], [("NOTE-002", "not-re-derived"), ("NOTE-004", "not-re-derived")])
        self.assertEqual(phasedoc.check(CASE / "NOTES_20261222T090000Z.md", [CASE / "owner.txt", CASE / "proposals-later", CASE / "hub", TWO]), ([], []))

    def test_the_script_never_writes_over_a_folder(self):
        self.assertEqual(make_examples.main([str(tmp(self))]), 1)
        self.assertEqual(make_examples.main([]), 2)

    def test_both_documents_pass_the_checker_with_their_inputs(self):
        first = tmp(self)                       # the proposals folder of the case holds the second cycle's: make the first's again
        self.assertEqual(phasedoc.check(ONE, story.write_cycle1(first)), ([], []))
        self.assertEqual(phasedoc.check(TWO, [CASE / "owner.txt", CASE / "proposals", CASE / "hub", CASE / "lessons", ONE]), ([], []))
        self.assertEqual(phasedoc.check(TWO), ([], []))

    def test_the_model_proposal_is_not_taken_and_waits_for_a_person_until_a_person_decides(self):
        data = phasedoc.parse(ONE)[0]
        item = next(i for i in data["items"] if i["text"] == "Archive the old report.")
        self.assertEqual(item["state"], "proposed")
        self.assertIn(("proposal", item["id"]), {(r["kind"], r["id"]) for r in data["for_a_person"]})
        self.assertIn("Take or leave: Archive the old report.", ONE.read_text(encoding="utf-8").split("## 3.")[0])
        self.assertEqual([r["item"] for r in data["proposed"]], [None])
        two = phasedoc.parse(TWO)[0]                    # a person's decision takes it; a model's counts for nothing
        item = next(i for i in two["items"] if i["id"] == item["id"])
        self.assertEqual(item["state"], "current")
        self.assertEqual(sorted(r["effect"] for r in two["read"] if r["kind"] == "decision"), ["applied", "applied", "counts-for-nothing"])

    def test_cycle_two_changed_almost_nothing(self):
        one, two = phasedoc.parse(ONE)[0], phasedoc.parse(TWO)[0]
        self.assertEqual([(r["item"], r["change"], r["cause"]["kind"]) for r in two["changes"]],
                         [("NOTE-001", "added", "decision"), ("NOTE-002", "changed", "proposal"), ("NOTE-004", "added", "decision")])
        self.assertEqual(two["revised_from"], {"name": ONE.name, "sha256": one["sha256"]})
        bare = lambda items: [{k: v for k, v in i.items() if k not in ("beside", "lane")} for i in items if i["id"] not in ("NOTE-001", "NOTE-002", "NOTE-004", "NOTE-005")]
        self.assertEqual(bare(two["items"]), bare(one["items"]))               # what was handed in beside an item is not the item (C1, D6)
        done = next(i for i in two["items"] if i["id"] == "NOTE-003")          # a record says it is done: it is listed apart, and the record is named beside it
        self.assertEqual((done["lane"], done["beside"][0]["label"]), ("Already done by record", "Outcome"))
        self.assertEqual({i["id"] for i in two["items"] if i.get("beside")}, {"NOTE-002", "NOTE-003"})
        self.assertEqual(phasedoc.verify_changes(one, two, two["changes"]), [])

    def test_an_outcome_naming_an_item_later_reworded_is_found_by_its_id(self):
        two = phasedoc.parse(TWO)[0]
        found = {}
        for path in sorted((CASE / "hub").glob("outcome-*.toml")):
            record = records.read(path)[0]
            self.assertEqual(records.problems(record), [])
            item, how = records.locate(record, two)
            found[record["item"]["id"]] = (item["id"], how)
        self.assertEqual(found, {"NOTE-003": ("NOTE-003", "same"), "NOTE-002": ("NOTE-002", "reworded")})

    def test_every_record_is_whole_and_the_decision_counts_for_nothing(self):
        for path in sorted((CASE / "hub").glob("*.toml")) + sorted((CASE / "proposals").glob("*.toml")):
            with self.subTest(path.name):
                self.assertEqual(records.problems(records.read(path)[0]), [])
        self.assertFalse(records.counts(records.read(CASE / "hub" / "decision-1.toml")[0])[0])
        self.assertTrue(records.counts(records.read(CASE / "hub" / "decision-2.toml")[0])[0])
        taken = {p.name: records.taken(records.read(p)[0]) for p in (CASE / "proposals").glob("*.toml")}
        self.assertEqual(taken, {"proposal-1.toml": True, "proposal-2.toml": True, "proposal-3.toml": False})

    def test_the_text_of_sections_one_to_five_fits_two_screens(self):
        for path in (ONE, TWO):
            self.assertLessEqual(phasedoc.screens(path.read_text(encoding="utf-8")), 2)

    def test_the_lines_nobody_turned_into_anything_are_one_gap_with_the_count(self):
        data = phasedoc.parse(TWO)[0]
        self.assertEqual([g["text"] for g in data["gaps"]], ["2 lines of owner.txt were not turned into notes."])

    def test_the_examples_name_no_machine_path_or_person(self):
        for name, raw in files(EXAMPLES).items():
            text = raw.decode("utf-8")
            with self.subTest(name):
                self.assertNotIn("/" + "home" + "/", text)
                for who in phasedoc.machine_names():
                    self.assertNotIn(who, text)
                self.assertNotIn("http", text)


if __name__ == "__main__":
    unittest.main()

"""The reference module's own behaviour across cycles: what a decision, an owner's file handed in again, or left out, does."""
import json
import sys
import unittest

from hublib import phasedoc, records
from .conformance import story
from .support import tmp, write


class Cycles(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)
        self.inputs = story.write_cycle1(self.d)
        self.one = self.d / "out"
        self.one.mkdir()
        story.run_phase([*self.inputs, "--case", "C-9", "--made-at", story.T1, "--out", self.one])
        self.first_path = self.one / phasedoc.file_name("notes", story.T1)
        self.first = phasedoc.parse(self.first_path)[0]
        self.by_text = {i["text"]: i for i in self.first["items"]}

    def second(self, *extra, inputs=None):
        self.runs = getattr(self, "runs", 0) + 1
        folder = self.d / f"two-{self.runs}"
        folder.mkdir()
        self.last = folder / phasedoc.file_name("notes", story.T2)
        story.run_phase([*(self.inputs if inputs is None else inputs), self.first_path, *extra, "--made-at", story.T2, "--out", folder])
        return phasedoc.parse(self.last)[0]

    def decision(self, item, word, by, reason="", sha=None, proposal=None):
        form = records.form("decision", library="notes", id=item["id"], sha256=sha or item["sha256"])
        form = form.replace('decision = ""', f'decision = "{word}"').replace('by = "person:"', f'by = "{by}"') \
            .replace('made_at = ""', 'made_at = "2026-12-10T10:00:00Z"').replace('reason = ""', f'reason = "{reason}"') \
            .replace('id = ""   # a plain token', f'id = "dec-{word}-{by.split(":")[0]}"   # a plain token', 1)
        if proposal:
            form = form.replace('# proposal = ""', f'proposal = "{proposal}"')
        return write(self.d, f"hub/{word}-{by.split(':')[0]}.toml", form)

    def test_the_first_cycle(self):
        states = {i["text"]: i["state"] for i in self.first["items"] if i["kind"] == "note"}
        self.assertEqual(states, {"Check the weekly figures against the source list.": "current",
                                  "Ask the owner of the source list to confirm it.": "current", "Archive the old report.": "proposed"})
        self.assertEqual([i["id"] for i in self.first["items"] if i["kind"] == "note"], ["NOTE-001", "NOTE-002", "NOTE-003"])
        self.assertEqual([i["id"] for i in self.first["items"] if i.get("legend")], ["WORD-read"])
        self.assertEqual(self.first["changes"], [])
        self.assertIsNone(self.first["revised_from"])

    def test_a_person_accepts_a_proposed_item_and_it_stays_set_without_the_decision(self):
        item = self.by_text["Archive the old report."]
        two = self.second(self.decision(item, "accept", "person:lead-1", proposal=item["id"]))
        self.assertEqual(next(i for i in two["items"] if i["id"] == item["id"])["state"], "current")
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"]) for c in two["changes"]], [(item["id"], "added", "decision")])
        self.assertEqual(two["proposed"], [])
        self.assertEqual(two["for_a_person"], [r for r in two["for_a_person"] if r["kind"] == "gap"])
        later = folder = self.d / "three"
        folder.mkdir()
        story.run_phase([*self.inputs, self.last, "--made-at", "2026-12-22T09:00:00Z",
                         "--out", folder])
        three = phasedoc.parse(folder / phasedoc.file_name("notes", "2026-12-22T09:00:00Z"))[0]
        self.assertEqual(next(i for i in three["items"] if i["id"] == item["id"])["state"], "current")
        self.assertEqual(three["changes"], [])

    def test_a_person_rejects_and_a_model_does_not_count(self):
        item = self.by_text["Archive the old report."]
        two = self.second(self.decision(item, "reject", "person:lead-1", reason="not needed"))
        self.assertEqual(next(i for i in two["items"] if i["id"] == item["id"])["state"], "retired")
        two = self.second(self.decision(item, "accept", "model:bot"))
        self.assertEqual(next(i for i in two["items"] if i["id"] == item["id"])["state"], "proposed")
        self.assertTrue(any("counts for nothing" in u["why"] and u["fault"] is False for u in two["unused"]))
        self.assertIn("counts-for-nothing", [r["effect"] for r in two["read"]])

    def test_a_decision_on_an_item_that_changed_is_not_applied(self):
        item = self.by_text["Archive the old report."]
        two = self.second(self.decision(item, "accept", "person:lead-1", sha="a" * 64))
        self.assertEqual(next(i for i in two["items"] if i["id"] == item["id"])["state"], "proposed")
        self.assertEqual([(r["kind"], r["effect"]) for r in two["read"] if r["kind"] == "decision"], [("decision", "stale")])
        stale = [r for r in two["for_a_person"] if r["text"] == phasedoc.STALE]
        self.assertEqual([r["kind"] for r in stale], ["decision"])

    def test_the_owners_file_handed_in_again_without_the_line_retires_the_note_with_that_cause(self):
        write(self.d, "owner.txt", "Check the weekly figures against the source list.\nAsk the owner of the source list to confirm it.\n")
        two = self.second(inputs=[self.d / "owner.txt"])
        item = next(i for i in two["items"] if i["text"] == "Archive the old report.")
        self.assertEqual(item["state"], "retired")
        row = next(c for c in two["changes"] if c["item"] == item["id"])
        self.assertEqual((row["change"], row["cause"]["kind"]), ("retired", "owner-line"))
        self.assertEqual(phasedoc.check(self.last, [self.d / "owner.txt", self.first_path], names=[])[0], [])

    def test_an_input_left_out_retires_nothing_and_the_gap_says_it_could_not_be_checked(self):
        two = self.second(inputs=[])
        self.assertEqual([i["state"] for i in two["items"]], [i["state"] for i in self.first["items"]])
        self.assertEqual(two["changes"], [])
        self.assertTrue(any("could not be re-checked" in g["text"] for g in two["gaps"]))
        self.assertEqual(len([g for g in two["gaps"] if g["for"] == "hub"]), 3)

    def test_an_issue_that_says_wrong_only_proposes(self):
        item = self.by_text["Archive the old report."]
        form = records.form("issue", library="notes", id=item["id"], sha256=item["sha256"], phase="notes") \
            .replace('kind = ""', 'kind = "wrong"').replace('what = ""', 'what = "it is wrong"') \
            .replace('by = "person:"', 'by = "person:operator"').replace('made_at = ""', 'made_at = "2026-12-10T10:00:00Z"')
        two = self.second(write(self.d, "hub/issue.toml", form))
        self.assertEqual(two["changes"], [])
        self.assertEqual([p["item"] for p in two["proposed"]], [None, item["id"]])     # the new item still waits; the issue only proposes
        self.assertIn(("decision", f"P-{item['id']}"), {(r["kind"], r["id"]) for r in two["for_a_person"]})

    def test_a_proposal_that_is_not_whole_is_an_unusable_input(self):
        bad = write(self.d, "proposals/proposal-9.toml", 'schema = "phase-proposal/1"\n')
        story_code = story.run_phase([*self.inputs, bad, "--made-at", story.T2, "--out", self.d])
        self.assertEqual(story_code, 3)


if __name__ == "__main__":
    unittest.main()

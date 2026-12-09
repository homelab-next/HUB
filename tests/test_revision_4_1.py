"""One test for each of the five fixes of "Revision 4.1 of part 17, 2026-12-08" (docs/decisions.md). A1 is in test_two_checkers.py."""
import re
import unittest

from hublib import conformance, describe, lint, phasedoc, registry
from .conformance import story
from .samples import H1, data
from .support import REPO, inproc_json, tmp
from .test_conformance import REFERENCE
from .test_rulings import Both, resealed, sec3

REG = registry.default()
LONG = "A goal said at length, " * 6 + "to its end."


class Fixes(Both):
    def note(self, ident, text, **over):
        return phasedoc.new_item(ident, "note", text, **over)

    def test_a2_the_kit_passes_a_long_document_and_reports_the_screens(self):
        work = tmp(self)
        (work / "in").mkdir()
        (work / "kit").mkdir()
        inputs = story.write_cycle1(work / "in")
        results = conformance.run([*REFERENCE, "--with", "long"], inputs, work / "kit")
        [rule] = [r for r in results if r.name == "document-passes-check"]
        self.assertTrue(rule.ok, rule)
        self.assertRegex(rule.detail, r"take \d+ screens")
        self.assertEqual([r.name for r in results if not r.ok], [])

    def test_a3_a_group_heading_of_160_characters_is_printed_whole_and_161_is_refused(self):
        heading = (LONG * 2)[:160]
        text = phasedoc.make(data(items=[self.note("NOTE-001", "One.", group=heading), self.note("NOTE-002", "Two.", group=heading)],
                                  proposed=[], gaps=[], read=[]))
        self.assertIn(f"**{heading}**", sec3(text).split("\n"))
        self.both_pass(text)
        self.assertEqual((phasedoc.GROUP_CAP, lint.GROUP_CAP, phasedoc.LANE_CAP, lint.LANE_CAP), (160, 160, 60, 60))
        too_long = phasedoc.make(data(items=[self.note("NOTE-001", "One.", group=heading + "x")], proposed=[], gaps=[], read=[]), strict=False)
        mine, _, theirs, _ = self.judge(too_long)
        self.assertTrue(any("group" in p for p in mine), mine)
        self.assertTrue(any("group" in p for p in theirs), theirs)

    def test_a4_the_line_under_a_table_is_under_that_table_and_both_checkers_look_for_it(self):
        a = self.note("NOTE-001", "First lane.", lane="Alpha", beside=[{"label": "Outcome", "text": "done", "input": H1}])
        b = phasedoc.new_item("TASK-001", "task", "Second lane.", lane="Beta")
        c = phasedoc.new_item("TASK-002", "task", "Alpha again.", lane="Alpha", recommended=True, because="a reason")
        text = phasedoc.make(data(items=[a, b, c], proposed=[], gaps=[], read=[], built_from=[{"name": "o.txt", "kind": "text", "sha256": H1}]))
        work = sec3(text).split("\n")
        self.assertLess(work.index("NOTE-001: Outcome: done"), work.index("*Beta*"))
        self.assertLess(work.index("TASK-002: Why: a reason"), work.index("*Beta*"))
        self.assertLess(next(n for n, x in enumerate(work) if x.startswith("| NOTE-001")), work.index("NOTE-001: Outcome: done"))
        self.both_pass(text)
        sealed = phasedoc.parse(text)[0]
        late = resealed(sealed, lambda t: t.replace("NOTE-001: Outcome: done\n", "", 1).replace("## 4.", "NOTE-001: Outcome: done\n\n## 4.", 1))
        mine, _, theirs, _ = self.judge(late)
        self.assertTrue(any("NOTE-001" in p for p in mine), mine)
        self.assertTrue(any("NOTE-001" in p for p in theirs), theirs)

    def test_a5_a_proposed_child_is_listed_once_under_needs_a_person_and_on_its_parents_line(self):
        parent = self.note("NOTE-001", "The parent.")
        kid = self.note("NOTE-002", "A proposed child.", state="proposed", group="NOTE-001")
        kid2 = self.note("NOTE-003", "Another proposed child.", state="proposed", group="NOTE-001")
        rows = [{"id": k["id"], "item": None, "change": "added", "text": k["text"],
                 "cause": {"kind": "proposal", "input": "3" * 64, "id": "prop-3", "name": "proposal-3.toml"}} for k in (kid, kid2)]
        text = phasedoc.make(data(items=[parent, kid, kid2], proposed=rows, gaps=[], read=[]))
        work = sec3(text).split("\n")
        self.assertIn("NOTE-001: Proposals: NOTE-002: A proposed child., NOTE-003: Another proposed child.", work)
        self.assertFalse([x for x in work if x.startswith("| NOTE-002") or x.startswith("| NOTE-003") or "↳" in x])
        self.assertEqual(len(re.findall(r"A proposed child\.", text.split("## 3.")[0])), 1)        # under "Needs a person" once
        self.both_pass(text)
        self.assertEqual(phasedoc.item_line(parent, [], [kid, kid2]), "NOTE-001: Proposals: NOTE-002: A proposed child., NOTE-003: Another proposed child.")

    def test_the_fixes_of_4_1_stay_written_down_and_describe_has_moved_on_to_revision_5(self):
        said = describe.build()                          # revision 5 counts the patch from 0 again (docs/decisions.md)
        self.assertEqual((said["part17_revision"], said["part17_patch"]), (6, 0))
        code, doc, _ = inproc_json(["describe"])
        self.assertEqual((doc["part17_revision"], doc["part17_patch"]), (6, 0))
        self.assertIn("Revision 4.1 of part 17, 2026-12-08", (REPO / "docs" / "decisions.md").read_text(encoding="utf-8"))
        self.assertIn("Revision 4.1 of part 17, 2026-12-08", (REPO / "docs" / "contract-17.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

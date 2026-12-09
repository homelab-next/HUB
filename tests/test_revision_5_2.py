"""One test for each item of "Revision 5.2 of part 17, 2026-12-08" (docs/decisions.md): H1 to H7."""
import copy
import unittest
from pathlib import Path

from hublib import conformance, describe, inputs as inputs_mod, lint, phasedoc, registry
from .conformance import story
from .samples import H1, data
from .support import REPO, tmp, write
from .test_conformance import REFERENCE, kit
from .test_rulings import Both, NAMES, Revision5, T1, T2, resealed, sec3

REG = registry.default()
CONTRACT = (REPO / "docs" / "contract-17.md").read_text(encoding="utf-8")
DECISIONS = (REPO / "docs" / "decisions.md").read_text(encoding="utf-8")
ADOPTING = (REPO / "docs" / "adopting.md").read_text(encoding="utf-8")
LEAD = "Look into the weekly check of the figures."


class Fixes(Both):
    lesson_doc, run_notes, decide, judged, base = (Revision5.lesson_doc, Revision5.run_notes, Revision5.decide, Revision5.judged, Revision5.base)

    def lead(self, **over):
        return phasedoc.new_item("LED-0001", "lead", LEAD, for_="notes", carried=True, **over)

    def attention_run(self, **over):
        folder, inputs = self.base()
        lesson, doc = self.lesson_doc(folder / "l", more=[self.lead(asks="attention", **over)])
        path, data_ = self.run_notes([*inputs, lesson], T1, folder / "out")
        return folder, inputs, lesson, doc, path, data_

    # ---- H1
    def attention_breaks(self, doc, lesson):
        """What puts an attention item up for a decision, or leaves its row out, as changes to the data of a document made from `lesson`: {name: fn}."""
        def proposed(x):
            x["read"] = [{**r, "effect": "proposed"} if r["id"] == "LED-0001" else r for r in x["read"]]
            x["for_a_person"] = [r for r in x["for_a_person"] if r["id"] != "LED-0001"]

        def lacking(x):
            x["for_a_person"] = [r for r in x["for_a_person"] if r["id"] != "LED-0001"]

        def changed(x):
            x["read"] = [{**r, "text": "Something else."} if r["id"] == "LED-0001" else r for r in x["read"]]

        def noted_change(x):
            x["read"] = [{**r, "effect": "noted", "from": "learn", "text": r.get("text", "")} if r["id"] == "PRP-0001" else r for r in x["read"]]

        def row_for_it(x):
            x["proposed"] = [*x["proposed"], {"id": "NOTE-090", "item": None, "change": "added", "text": LEAD, "carried": True,
                                              "cause": {"kind": "lesson", "input": doc["sha256"], "id": "LED-0001", "name": lesson.name}}]
        return {"effect proposed": proposed, "no row in section 2": lacking, "another text": changed, "a change that is only noted": noted_change,
                "a proposed row from it": row_for_it}

    def test_h1_an_item_that_asks_for_attention_is_read_once_as_noted_and_listed_in_one_place_never_as_a_decision(self):
        folder, inputs, lesson, doc, path, d = self.attention_run()
        rows = {r["id"]: r for r in d["read"] if r["kind"] == "lesson"}
        self.assertEqual((rows["PRP-0001"]["effect"], rows["LED-0001"]["effect"]), ("proposed", "noted"))
        self.assertEqual({k: rows["LED-0001"][k] for k in ("from", "text")}, {"from": "learn", "text": LEAD})
        self.assertEqual([r["cause"]["id"] for r in d["proposed"] if r["cause"]["kind"] == "lesson"], ["PRP-0001"])
        self.assertEqual([r for r in d["for_a_person"] if r["id"] == "LED-0001"], [{"kind": "attention", "id": "LED-0001", "from": "learn", "text": LEAD}])
        text = path.read_text(encoding="utf-8")
        above = text.split("## 3. What to do")[0]
        self.assertEqual(above.count("### For your attention"), 1)
        self.assertTrue(above.rstrip().endswith(f"### For your attention\n\nlearn LED-0001: {LEAD}"))
        self.assertEqual(above.count(LEAD), 1)                          # once for the reader
        self.judged(path, [*inputs, lesson])
        self.assertIn("### For your attention", CONTRACT)
        self.assertIn("(f) An item addressed to a module asks for a change or for attention", CONTRACT)

    def test_h1_an_item_with_for_and_no_asks_is_read_as_attention_with_one_assumption_saying_so(self):
        folder, inputs = self.base()
        plain = phasedoc.new_item("LED-0002", "lead", "Look at the first note.", for_="notes", carried=True)
        lesson, _ = self.lesson_doc(folder / "l", more=[plain])
        path, d = self.run_notes([*inputs, lesson], T1, folder / "out")
        [row] = [r for r in d["read"] if r["id"] == "LED-0002"]
        self.assertEqual(row["effect"], "noted")
        self.assertEqual([a["stands_for"] for a in d["assumptions"]], [phasedoc.NO_ASKS])
        self.judged(path, [*inputs, lesson])
        without = phasedoc.parse(path)[0]
        gone = self.forge(without, lambda x: x.update(assumptions=[]))
        mine, _, theirs, _ = self.judge(gone, [*inputs, lesson])
        self.assertTrue(any("asks" in p for p in mine), mine)
        self.assertTrue(any("asks" in p for p in theirs), theirs)

    def test_h1_both_checkers_refuse_what_puts_an_attention_item_up_for_a_decision(self):
        folder, inputs, lesson, doc, path, d = self.attention_run()
        paths = [*inputs, lesson]

        breaks = self.attention_breaks(doc, lesson)
        for name, fn in breaks.items():
            with self.subTest(name):
                mine, _, theirs, _ = self.judge(self.forge(d, fn), paths)
                self.assertTrue(mine, "phasedoc.check")
                self.assertTrue(theirs, "lint")
        text = resealed(d, lambda t: t.replace("### For your attention\n\n", "", 1))
        mine, _, theirs, _ = self.judge(text, paths)             # the text no longer follows the data
        self.assertTrue(mine and theirs)

    def test_h1_asks_is_one_of_two_words_only_with_for_and_is_in_the_hash_only_where_present(self):
        plain = phasedoc.new_item("LED-0003", "lead", "A lead.", for_="notes")
        asked = phasedoc.new_item("LED-0003", "lead", "A lead.", for_="notes", asks="attention")
        self.assertNotEqual(phasedoc.item_sha256(plain), phasedoc.item_sha256(asked))
        self.assertEqual(phasedoc.item_sha256({k: v for k, v in asked.items() if k != "asks"}), phasedoc.item_sha256(plain))
        for bad, why in (({"asks": "decide"}, "asks"), ({"asks": "change", "for": None}, "asks")):
            item = {**phasedoc.new_item("LED-0004", "lead", "Another.", for_="notes"), **bad}
            if item.get("for") is None:
                item.pop("for")
            with self.subTest(bad):
                text = phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[]), strict=False)
                mine, _, theirs, _ = self.judge(text)
                self.assertTrue(any(why in p for p in mine), mine)
                self.assertTrue(any(why in p for p in theirs), theirs)

    def test_h1_a_decision_about_an_item_that_asks_for_attention_is_read_as_nothing_to_change(self):
        folder, inputs, lesson, doc, path, d = self.attention_run()
        lead = next(i for i in doc["items"] if i["id"] == "LED-0001")
        decision = self.decide(folder / "d", lead, "accept", "person:lead-1", "lead")
        second, two = self.run_notes([*inputs, lesson, decision, path], T2, folder / "out2")
        self.assertEqual([r["effect"] for r in two["read"] if r["id"] == "dec-lead"], ["nothing-to-change"])
        self.assertEqual([r["effect"] for r in two["read"] if r["id"] == "LED-0001"], ["noted"])
        self.assertEqual(two["changes"], [])
        self.judged(second, [*inputs, lesson, decision, path])

    def test_h1_the_kit_rule_passes_the_reference_module_and_catches_an_attention_item_made_a_decision(self):
        self.assertIn("an-item-for-attention-is-not-a-decision", conformance.RULES)
        self.assertIn("an-item-for-attention-is-not-a-decision", ADOPTING)
        self.assertEqual([r for r in kit(self) if not r.ok], [])
        caught = {r.name for r in kit(self, "attention-proposed") if not r.ok}
        self.assertIn("an-item-for-attention-is-not-a-decision", caught)

    # ---- H2
    def test_h2_the_lesson_rules_are_not_run_for_the_module_that_writes_the_lessons(self):
        work = tmp(self)
        for name in ("in", "kit"):
            (work / name).mkdir()
        inputs = story.write_cycle1(work / "in")
        results = {r.name: r for r in conformance.run(REFERENCE, inputs, work / "kit", token="learn")}
        for name in ("a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it", "a-models-decision-about-a-lesson-counts-for-nothing",
                     "an-item-for-attention-is-not-a-decision"):
            self.assertEqual((results[name].ok, results[name].detail), (True, "not run: this module writes the lessons"), name)
        self.assertIn("not run: this module writes the lessons", ADOPTING)

    def test_h2_a_module_that_says_lessons_none_is_asked_only_that_the_lesson_is_read_and_listed(self):
        self.assertEqual(describe.phase_problems({"library": "x", "phase": {**describe_phase(), "lessons": "none"}}), [])
        self.assertTrue(any("lessons" in p for p in describe.phase_problems({"library": "x", "phase": {**describe_phase(), "lessons": "all"}})))
        results = {r.name: r for r in kit(self, modes=["lessons-none"])}
        self.assertEqual([r.name for r in results.values() if not r.ok], [])
        self.assertIn("phase.lessons is none", results["a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it"].detail)
        self.assertIn('`phase.lessons: "none"`', CONTRACT)

    # ---- H3
    def test_h3_the_kit_accepts_a_proposed_child_for_a_table_row_and_the_parents_line_prints_its_words(self):
        parent = phasedoc.new_item("NOTE-001", "note", "The parent.")
        words = "A proposed child with words. " * 10
        kid = phasedoc.new_item("NOTE-002", "note", words.strip(), state="proposed", group="NOTE-001")
        short = phasedoc.new_item("NOTE-003", "note", "Short child.", state="proposed", group="NOTE-001")
        rows = [{"id": k["id"], "item": None, "change": "added", "text": k["text"],
                 "cause": {"kind": "proposal", "input": "3" * 64, "id": "prop-3", "name": "proposal-3.toml"}} for k in (kid, short)]
        text = phasedoc.make(data(items=[parent, kid, short], proposed=rows, gaps=[], read=[]))
        line = next(x for x in sec3(text).split("\n") if x.startswith("NOTE-001: "))
        cut = phasedoc.beside_shown(words.strip())
        self.assertEqual(line, f"NOTE-001: Proposals: NOTE-002: {cut}, NOTE-003: Short child.")
        self.assertIn(f"[{len(words.strip()) - 200} more characters]", line)
        self.both_pass(text)
        wrong = resealed(phasedoc.parse(text)[0], lambda t: t.replace("NOTE-003: Short child.", "NOTE-003", 1))      # only its ID: the words are lost
        mine, _, theirs, _ = self.judge(wrong)
        self.assertTrue(mine and theirs)
        d = phasedoc.parse(text)[0]
        self.assertEqual(phasedoc.proposal_kid_ids(d["items"]), {"NOTE-002", "NOTE-003"})
        legend = phasedoc.new_item("WORD-read", "word", "How to read.", legend=True)
        d2 = phasedoc.parse(phasedoc.make(data(items=[parent, kid, short, legend], proposed=rows, gaps=[], read=[])))[0]
        path2 = write(tmp(self), "kit2.md", phasedoc.render(d2))

        class Fake2(conformance.Kit):
            def _first(self):
                return path2, d2
        self.assertEqual(Fake2(["x"], [], tmp(self)).rule_legend(), (True, ""))

    # ---- H4
    def native_store(self):
        folder = tmp(self)
        store = folder / "store"
        write(store, "chain/tasks.toml", 'schema = "s2t-chain/1"\n[[task]]\nid = "T-01"\n')
        write(store, "roles.toml", 'role = "x"\n')
        inputs = [store]
        loaded = inputs_mod.read_all(inputs)
        [fold] = [i for i in loaded.items if i.kind == "folder"]
        member = dict(fold.files)["chain/tasks.toml"]
        item = phasedoc.new_item("NOTE-001", "note", "Do the first task.", rests_on=[{"input": fold.sha256, "id": "T-01", "member": member}])
        d = data(items=[item], proposed=[], gaps=[], read=[], built_from=loaded.built_from())
        return folder, store, d, member

    def test_h4_a_member_the_checker_cannot_read_is_only_looked_for_and_said_in_one_note_for_the_document(self):
        folder, store, d, member = self.native_store()
        item2 = phasedoc.new_item("NOTE-002", "note", "Do the second task.", rests_on=[{"input": d["built_from"][0]["sha256"], "id": "T-02", "member": member}])
        d["items"] = [*d["items"], item2]
        text = phasedoc.make(d, strict=False)
        path = write(folder, phasedoc.file_name("notes", d["made_at"]), text)
        mine = phasedoc.check(path, [store], registry=REG, names=NAMES)
        theirs = lint.check_with_inputs(str(path), [str(store)], REG.table())
        self.assertEqual((mine[0], theirs[0]), ([], []))
        self.assertEqual((len(mine[1]), len(theirs[1])), (1, 1))
        self.assertIn("neither a family record nor a phase document", mine[1][0] + theirs[1][0])
        self.assertIn("ONE note for the document", CONTRACT)
        sealed = self.forge(phasedoc.parse(text)[0], lambda x: x["items"][0]["rests_on"][0].update(member="0" * 64))    # a hash the folder does not hold
        mine, _, theirs, _ = self.judge(sealed, [store])
        self.assertTrue(mine and theirs, (mine, theirs))

    # ---- H5
    def test_h5_a_catalogue_with_no_hash_is_no_fault_and_a_wrong_one_is_stated_in_17_4(self):
        folder = tmp(self)
        snap = write(folder, "cat.json", {"schema": "library-catalogue/1", "library": "hunt", "version": "1", "items": [{"id": "T1003"}]})
        loaded = inputs_mod.read_all([snap])
        self.assertEqual([i.kind for i in loaded.items], ["catalogue"])
        self.assertEqual(loaded.unused(), [])
        self.assertIn("one with NO `content_sha256` is read, with a note `the catalogue carries no hash of its own`, and is not a fault", CONTRACT)

    # ---- H6
    def test_h6_the_contract_says_which_documents_give_scoring_rows_and_hub_has_no_code_for_it(self):
        self.assertIn("**Scoring rows, one for each piece of work (5.2, H6).**", CONTRACT)
        for words in ("`--rows-from TOKEN`", "MUST say so in an assumption", "work may be counted twice", "Measures (and objectives) always come from every document"):
            self.assertIn(words, CONTRACT)
        self.assertIn("**H6.", DECISIONS.split("## Revision 5.2 of part 17, 2026-12-08")[1])

    # ---- H7
    def test_h7_the_clarifications_are_written_down_and_listed(self):
        for n in range(45, 51):
            self.assertIn(f"\n{n}. **", CONTRACT)
        self.assertIn("17.12.45 to 17.12.50", DECISIONS)
        self.assertIn("H7 the clarifications 17.12.45 to 17.12.50", CONTRACT)

    def test_the_patch_is_2_the_revision_stays_5_and_the_decision_and_the_contract_say_so(self):
        self.assertEqual((phasedoc.REVISION, phasedoc.PATCH, describe.build()["part17_patch"]), (6, 2, 2))          # revision 6 has moved on; 5.2 stays written down
        self.assertIn("## Revision 5.2 of part 17, 2026-12-08", DECISIONS)
        for n in range(1, 8):
            self.assertIn(f"**H{n}.", DECISIONS.split("## Revision 5.2 of part 17, 2026-12-08")[1])
        self.assertIn("`part17_patch: 2`", CONTRACT)


def describe_phase():
    return {"inputs": ["text"], "item_kinds": ["note"], "kinds": [{"kind": "note", "acts": True}], "id_shape": {"note": "NOTE-[0-9]+"},
            "same_thing": {"note": "the same ID"}, "catalogues": [], "siblings": [], "reference_content": [], "case_work": [],
            "complete_input": "the owner's text", "decisions": "delegable"}


if __name__ == "__main__":
    unittest.main()

"""Each rule of 17.3, 17.5, 17.6 and 17.8, held on the shared piece."""
import json
import re
import unittest

from hublib import phasedoc, registry
from hublib.canon import canonical
from . import samples
from .samples import H1, H2, H3, data, made
from .support import tmp, write

NAMES = ["testhost", "testuser"]


def checked(text, test, inputs=None, names=NAMES):
    folder = tmp(test)
    path = write(folder, "NOTES_20261208T100000Z.md", text)
    return phasedoc.check(path, inputs, names=names)


def edit(text, old, new, count=1):
    assert old in text
    return text.replace(old, new, count)


def block_of(text):
    return json.loads(text.split("```json phase-document/1\n")[1].split("\n```")[0])


class Shape(unittest.TestCase):
    def test_the_same_data_gives_the_same_bytes(self):
        self.assertEqual(made(), made())

    def test_input_key_order_changes_nothing(self):
        a = data()
        b = {k: a[k] for k in reversed(list(a))}
        self.assertEqual(phasedoc.make(a), phasedoc.make(b))

    def test_the_block_is_last_labelled_and_canonical(self):
        text = made()
        tail = text.rstrip("\n").split("\n")
        self.assertEqual(tail[-3], "```json phase-document/1")
        self.assertEqual(tail[-1], "```")
        body = tail[-2]
        parsed = json.loads(body)
        self.assertEqual(body, canonical(parsed).decode("utf-8"))
        self.assertEqual(text.count("```json phase-document/1"), 1)
        self.assertEqual(phasedoc.loads(body), parsed)                  # read with floats refused: there is none

    def test_the_data_hash_covers_every_key_but_itself(self):
        d = block_of(made())
        again = {k: v for k, v in d.items() if k != "sha256"}
        self.assertEqual(d["sha256"], phasedoc.data_hash(d))
        self.assertEqual(d["sha256"], __import__("hashlib").sha256(canonical(again)).hexdigest())
        d2 = dict(d, headline="another")
        self.assertNotEqual(phasedoc.data_hash(d2), d["sha256"])

    def test_the_order_of_the_text_and_needs_a_person_comes_first(self):
        text = made()
        heads = re.findall(r"^## (\d)\. (.*)$", text, re.M)
        self.assertEqual([n for n, _ in heads], list("23456789"))
        self.assertEqual(heads[0][1], "Needs a person")
        self.assertTrue(text.startswith("# "))
        self.assertLess(text.index("## 2."), text.index("## 3."))

    def test_section_two_lists_every_gap_and_proposal_for_a_person(self):
        d = block_of(made())
        kinds = {(r["kind"], r["id"]) for r in d["for_a_person"]}
        self.assertEqual(kinds, {("gap", "G-1"), ("proposal", "NOTE-003")})
        two = made().split("## 3.")[0]
        self.assertIn("G-1", two)
        self.assertIn("NOTE-003", two)
        self.assertNotIn("G-2", two)

    def test_a_proposed_change_is_a_decision_waited_for(self):
        row = {"id": "P-1", "item": "NOTE-001", "change": "changed", "text": "Drop it.",
               "cause": {"kind": "lesson", "input": H3, "id": "LRN-0001"}}
        new = data()["proposed"]
        d = block_of(made(proposed=[*new, row]))
        self.assertIn(("decision", "P-1"), {(r["kind"], r["id"]) for r in d["for_a_person"]})

    def test_nothing_waiting_says_so(self):
        text = made(items=[], gaps=[])
        self.assertIn("Nothing waits for a person.", text)

    def test_a_legend_once_per_kind_and_alike_rows_are_a_table(self):
        items = [phasedoc.new_item(f"NOTE-00{i}", "note", f"Note {i}.") for i in range(1, 4)]
        items.insert(2, phasedoc.new_item("TASK-001", "task", "A task."))
        text = made(items=items)
        self.assertEqual(text.count("**note** ("), 1)
        self.assertEqual(text.count("**task** ("), 1)
        self.assertIn("every row below is current", text)
        rows = [l for l in text.split("## 4.")[0].splitlines() if l.startswith("| NOTE-") or l.startswith("| TASK-")]
        self.assertEqual(len(rows), 4)
        self.assertEqual(text.count("| ID | What |"), 2)        # table by table per kind (A10): the notes are one table

    def test_state_and_reason_columns_only_where_they_differ(self):
        text = made()
        self.assertIn("| ID | What | State |", text)             # the notes differ in state; D11: a reason is on the line under the table, not a column
        self.assertIn("\nNOTE-002: Why: the figures differ\n", text)
        text = made(items=[phasedoc.new_item("TASK-001", "task", "Only one.")])
        self.assertIn("| ID | What |\n", text)
        self.assertNotIn("State", text.split("## 4.")[0])

    def test_hashes_only_in_the_data_block_and_section_eight(self):
        d = data(revised_from={"name": "NOTES_20261201T100000Z.md", "sha256": H3})
        text = phasedoc.make(d)
        before = text.split("## 8.")[0]
        self.assertIsNone(re.search(r"[0-9a-f]{12}", before))
        eight = text.split("## 8.")[1].split("## 9.")[0]
        self.assertIn(H1, eight)
        self.assertIn(H3, eight)

    def test_a_lesson_that_changes_nothing_is_one_line(self):
        read = [{"kind": "lesson", "input": H3, "id": f"LRN-000{i}", "effect": "nothing-to-change"} for i in range(1, 5)]
        text = made(read=read)
        lines = [l for l in text.split("## 9.")[0].splitlines() if "LRN-" in l]
        self.assertEqual(len(lines), 1)
        self.assertIn("Read and changed nothing:", lines[0])
        text = made(read=read + [{"kind": "lesson", "input": H3, "id": "LRN-0009", "effect": "applied"}])
        self.assertIn("Read and acted on or set aside:", text)
        self.assertEqual(len([l for l in text.split("## 9.")[0].splitlines() if "LRN-0009" in l]), 1)

    def test_first_document_and_no_change_say_so(self):
        self.assertIn("first of its kind", made())
        d = data(revised_from={"name": "NOTES_20261201T100000Z.md", "sha256": H3}, items=[], gaps=[])
        self.assertIn("Nothing changed since NOTES_20261201T100000Z.md.", phasedoc.make(d))

    def test_screens_counts_forty_lines_of_one_hundred_and_twenty(self):
        self.assertEqual(phasedoc.screens("a\n" * 39 + "## 6. x\n" + "b\n" * 500), 1)
        self.assertEqual(phasedoc.screens("a\n" * 40 + "## 6. x"), 1)
        self.assertEqual(phasedoc.screens("a\n" * 41 + "## 6. x"), 2)
        self.assertEqual(phasedoc.screens("x" * 241 + "\n" * 1 + "## 6."), 1)          # three lines
        self.assertEqual(phasedoc.screens(("x" * 121 + "\n") * 21 + "## 6."), 2)      # 42 lines
        self.assertLessEqual(phasedoc.screens(made()), 2)

    def test_the_sections_one_to_five_of_the_sample_fit_two_screens(self):
        items = [phasedoc.new_item(f"NOTE-{i:03d}", "note", "A note of the usual length for a plan." * 2) for i in range(1, 30)]
        self.assertLessEqual(phasedoc.screens(made(items=items)), 2)

    def test_texts_are_one_line_and_cut(self):
        d, cuts = phasedoc.prepare(data(headline="a\nb\tc", items=[phasedoc.new_item("NOTE-009", "note", "x" * 500)]))
        self.assertEqual(d["headline"], "a b c")
        self.assertEqual(len(d["items"][0]["text"]), 400)
        self.assertEqual(len(cuts), 1)

    def test_a_pipe_in_a_text_does_not_break_the_table(self):
        text = made(items=[phasedoc.new_item("NOTE-001", "note", "a | b")])
        self.assertIn("a \\| b", text)

    def test_a_float_is_refused_by_make(self):
        with self.assertRaises(ValueError):
            phasedoc.make(data(headline="x", extra={"v": 1.5}))


class ItemHash(unittest.TestCase):
    def item(self, **kw):
        base = {"id": "X-1", "kind": "k", "text": "t", "state": "current", "rests_on": [{"input": H1, "id": "A-1"}]}
        base.update(kw)
        return base

    def test_it_covers_id_kind_text_and_the_ids_it_rests_on(self):
        base = phasedoc.item_sha256(self.item())
        self.assertNotEqual(base, phasedoc.item_sha256(self.item(id="X-2")))
        self.assertNotEqual(base, phasedoc.item_sha256(self.item(kind="j")))
        self.assertNotEqual(base, phasedoc.item_sha256(self.item(text="u")))
        self.assertNotEqual(base, phasedoc.item_sha256(self.item(rests_on=[{"input": H1, "id": "A-2"}])))

    def test_it_does_not_cover_the_input_hashes_or_the_state(self):
        base = phasedoc.item_sha256(self.item())
        self.assertEqual(base, phasedoc.item_sha256(self.item(rests_on=[{"input": H2, "id": "A-1"}])))
        self.assertEqual(base, phasedoc.item_sha256(self.item(state="retired")))
        for key, value in (("detail", "x"), ("group", "g"), ("recommended", True), ("because", "y")):
            self.assertNotEqual(base, phasedoc.item_sha256(self.item(**{key: value})))

    def test_a_new_upstream_document_does_not_change_the_item(self):
        a = phasedoc.make(data(items=[phasedoc.new_item("N-1", "note", "t", rests_on=[{"input": H1, "id": "A"}])]))
        b = phasedoc.make(data(items=[phasedoc.new_item("N-1", "note", "t", rests_on=[{"input": H2, "id": "A"}])]))
        self.assertEqual(block_of(a)["items"][0]["sha256"], block_of(b)["items"][0]["sha256"])


class Names(unittest.TestCase):
    def test_file_name(self):
        self.assertEqual(phasedoc.file_name("plans", "2026-12-08T08:53:00Z"), "PLANS_20261208T085300Z.md")
        self.assertEqual(phasedoc.file_name("s2t", "2026-12-08T08:53:00Z"), "S2T_20261208T085300Z.md")
        for bad in ("2026-12-08", "2026-12-08T08:53:00", None, "2026-02-30T00:00:00Z"):
            with self.assertRaises(ValueError):
                phasedoc.file_name("plans", bad)
        with self.assertRaises(ValueError):
            phasedoc.file_name("../x", "2026-12-08T08:53:00Z")

    def test_write_never_overwrites(self):
        folder = tmp(self)
        name = phasedoc.write(folder, "notes", "2026-12-08T10:00:00Z", "first")
        self.assertEqual(name, "NOTES_20261208T100000Z.md")
        with self.assertRaises(FileExistsError):
            phasedoc.write(folder, "notes", "2026-12-08T10:00:00Z", "second")
        self.assertEqual((folder / name).read_text(), "first")
        with self.assertRaises(FileNotFoundError):
            phasedoc.write(folder / "nope", "notes", "2026-12-08T10:00:00Z", "x")


class Parse(unittest.TestCase):
    def test_round_trip(self):
        text = made()
        d, notes = phasedoc.parse(text)
        self.assertEqual(notes, [])
        self.assertEqual(phasedoc.render(d), text)

    def test_a_path_is_read(self):
        folder = tmp(self)
        path = write(folder, "d.md", made())
        d, notes = phasedoc.parse(path)
        self.assertEqual(notes, [])
        self.assertEqual(d["library"], "notes")

    def test_hostile_input_gives_notes_never_a_traceback(self):
        fence = "```json phase-document/1\n"
        hostile = [
            "", "no block here", "```json phase-document/1\n{}\n```", fence + "[[[[[[" * 5000 + "\n```",
            fence + "{" * 100000 + "\n```", fence + '{"schema":"phase-document/1","a":1,"a":2}\n```',
            fence + '{"schema":"phase-document/1","x":1.5}\n```', fence + '{"schema":"phase-document/1","x":NaN}\n```',
            fence + '{"schema":"phase-document/1","items":"no"}\n```', fence + '{"schema":"phase-document/1","items":[1]}\n```',
            fence + '"a string"\n```', fence + '{"schema":"phase-document/2"}\n```', fence + "{\n",
            "```json phase-document/1\n{}\n```\nmore", b"\xff\xfe\x00bad".decode("latin-1"), "\x00" * 10,
        ]
        for text in hostile:
            with self.subTest(text[:30]):
                d, notes = phasedoc.parse(text)
                self.assertIsNone(d)
                self.assertTrue(notes)
        self.assertEqual(phasedoc.parse(b"\xff\xfe")[0], None)
        d, notes = phasedoc.parse("x" * (phasedoc.MAX_BYTES + 1))
        self.assertIsNone(d)
        self.assertIn("too large", notes[0])

    def test_a_missing_file_is_a_note(self):
        d, notes = phasedoc.parse(tmp(self) / "nothing.md")
        self.assertIsNone(d)
        self.assertTrue(notes)

    def test_the_block_must_be_last_and_labelled(self):
        text = made()
        problems, _ = checked(text + "\nanother line\n", self)
        self.assertTrue(any("after the data block" in p for p in problems))
        problems, _ = checked(text + "\n```text\nx\n```\n", self)
        self.assertTrue(any("not the last" in p for p in problems))
        problems, _ = checked(text.replace("```json phase-document/1", "```json"), self)
        self.assertTrue(any("no block labelled" in p for p in problems))


class Editing(unittest.TestCase):
    def test_clean_document_has_no_problem_and_no_note(self):
        self.assertEqual(checked(made(), self), ([], []))

    def test_data_edited_by_hand_is_a_problem(self):
        text = edit(made(), '"text":"Check the weekly figures."', '"text":"Check the monthly figures."')
        problems, _ = checked(text, self)
        self.assertTrue(any("edited by hand" in p for p in problems))

    def test_text_edited_by_hand_is_a_note_and_the_data_is_still_used(self):
        text = edit(made(), "## 4. Assumptions", "## 4. Assumptions and more")
        problems, notes = checked(text, self)
        self.assertEqual(problems, [])
        self.assertTrue(any("text was edited by hand" in n for n in notes))
        d, _ = phasedoc.parse(text)
        self.assertEqual(d["library"], "notes")

    def test_text_edited_inside_a_table_is_a_note(self):
        text = edit(made(), "| NOTE-001 |", "| NOTE-001 | and this")
        problems, notes = checked(text, self)
        self.assertEqual(problems, [])
        self.assertTrue(notes)


class DataRules(unittest.TestCase):
    """17.8, from the file alone."""

    def problems(self, **over):
        return checked(made(**over), self)[0]

    def has(self, found, word):
        self.assertTrue(any(word in p for p in found), found)

    def test_library_must_be_a_token_of_the_registry(self):
        self.has(self.problems(library="nosuch"), "not a module of the registry")
        self.has(self.problems(library="strat2task"), "alias")

    def test_state_is_one_of_three(self):
        d = data()
        d["items"][0]["state"] = "done"
        self.has(checked(phasedoc.make(d, strict=False), self)[0], "state is not one of")

    def test_an_id_has_the_shape_of_the_library(self):
        self.has(self.problems(items=[phasedoc.new_item("n-1", "note", "t")]), "shape")

    def test_an_item_hash_must_recompute_so_a_forged_one_is_found(self):
        d, _ = phasedoc.prepare(data())
        d["items"][0]["sha256"] = "0" * 64
        d["sha256"] = phasedoc.data_hash(d)
        found, _ = checked(phasedoc.render(d), self)
        self.has(found, "does not recompute")

    def test_a_recommendation_needs_a_reason(self):
        d = data()
        d["items"][1].pop("because")
        self.has(checked(phasedoc.make(d, strict=False), self)[0], "because")

    def test_every_gap_says_what_would_close_it_and_for_whom(self):
        self.has(self.problems(gaps=[{"id": "G-1", "text": "x", "closes": "", "for": "person"}]), "close")
        self.has(self.problems(gaps=[{"id": "G-1", "text": "x", "closes": "y", "for": "nobody"}]), "not a module of the registry")
        self.assertEqual(self.problems(gaps=[{"id": "G-1", "text": "x", "closes": "y", "for": "learn"}]), [])
        self.has(self.problems(gaps=[{"id": "G-1", "text": "x", "closes": "y", "for": "attackhunt"}]), "alias")

    def test_suggested_timing_is_labelled(self):
        self.has(self.problems(suggested_timing=[{"text": "monthly", "label": "plan"}]), "suggestion")

    def test_every_built_from_row_has_a_hash_and_a_name_with_no_path(self):
        self.has(self.problems(built_from=[{"name": "a.txt", "kind": "text"}]), "sha256 is missing")
        self.has(self.problems(built_from=[{"name": "dir/a.txt", "kind": "text", "sha256": H1}]), "no folder path")
        self.has(self.problems(built_from=[{"name": "a", "kind": "folder", "sha256": H1}]), "count of its members")
        self.has(self.problems(built_from=[{"name": "a", "kind": "weird", "sha256": H1}]), "kind")

    def test_every_change_names_a_cause(self):
        old = data()
        new = data(items=[*old["items"], phasedoc.new_item("NOTE-004", "note", "New.")])
        new["revised_from"] = {"name": "NOTES_20261201T100000Z.md", "sha256": H3}
        new["changes"] = [{"item": "NOTE-004", "change": "added"}]
        self.has(checked(phasedoc.make(new, strict=False), self)[0], "cause is missing")
        new["changes"][0]["cause"] = {"kind": "proposal", "input": H1, "id": "prop-9"}
        self.assertEqual(checked(phasedoc.make(new), self)[0], [])
        new["changes"][0]["cause"] = {"kind": "proposal", "input": "9" * 64, "id": "prop-9"}
        self.assertEqual(checked(phasedoc.make(new), self)[0], [])      # a folder is among the inputs: a member may be the cause
        new["built_from"] = new["built_from"][:1]
        self.has(checked(phasedoc.make(new), self)[0], "not among what the document was built from")

    def test_section_two_must_list_a_gap_for_a_person(self):
        d, _ = phasedoc.prepare(data())
        d["for_a_person"] = []
        d["sha256"] = phasedoc.data_hash(d)
        self.has(checked(phasedoc.render(d), self)[0], "section 2 does not list")

    def test_a_question_without_an_answer_needs_a_gap_naming_the_module(self):
        asked = [{"id": "Q-1", "module": "path", "question": "Where does the data live?"}]
        self.has(self.problems(asked=asked), "no answer and no gap")
        gap = {"id": "G-3", "text": "No answer.", "closes": "ask path", "for": "path", "question": "Q-1"}
        self.assertEqual(self.problems(asked=asked, gaps=[gap]), [])
        self.assertEqual(self.problems(asked=asked, answers=[{"asked": "Q-1", "input": H1}]), [])
        self.has(self.problems(asked=asked, answers=[{"asked": "Q-9", "input": H1}]), "not asked")

    def test_no_machine_path_or_clock_time_and_the_family_names_are_fine(self):
        for what, text, word in (("path", "Look in /srv/data/tables", "absolute path"),
                                 ("clock", "Started at 2026-12-08T10:15:00Z", "clock time"),
                                 ("host", "Run on testhost today", "the machine or the account"),
                                 ("account", "Owned by testuser", "the machine or the account")):
            with self.subTest(what):
                problems, _ = checked(made(items=[phasedoc.new_item("NOTE-001", "note", text)]), self)
                self.has(problems, word)
                # a row that carries what was handed in is not scanned (R8)
                carried = phasedoc.new_item("NOTE-001", "note", text, carried=True)
                self.assertEqual(checked(made(items=[carried]), self), ([], []))
        ok = made(headline="Revised from NOTES_20261201T100000Z.md", items=[phasedoc.new_item("NOTE-001", "note", "and/or 12:30 or 3/4")])
        self.assertEqual(checked(ok, self), ([], []))

    def test_a_name_may_hold_what_a_path_holds(self):
        row = {"name": "a.txt", "kind": "text", "sha256": H1}
        d = data(built_from=[row], unused=[{"name": "/srv/x/y", "why": "not text", "fault": True}])
        found, _ = checked(phasedoc.make(d, strict=False), self)
        self.assertEqual([p for p in found if "absolute path" in p], [])

    def test_the_real_machine_names_are_looked_for_by_default(self):
        names = phasedoc.machine_names()
        self.assertIsInstance(names, list)
        if names:
            text = made(items=[phasedoc.new_item("NOTE-001", "note", f"made on {names[0]}")])
            folder = tmp(self)
            found = phasedoc.check(write(folder, "d.md", text))
            self.assertTrue(found[1] or found[0])

    def test_hostile_data_in_check_is_never_a_traceback(self):
        for text in ("", "x", "```json phase-document/1\n[1]\n```"):
            self.assertTrue(checked(text, self)[0])


class Compare(unittest.TestCase):
    def pair(self):
        old, _ = phasedoc.prepare(data())
        new = json.loads(json.dumps(old))
        return old, new

    @staticmethod
    def reword(item, text):
        item["text"] = text
        item["sha256"] = phasedoc.item_sha256(item)

    def test_diff_is_the_difference_in_items(self):
        old, new = self.pair()
        self.assertEqual(phasedoc.diff(old, new), [])
        self.reword(new["items"][0], "Reworded.")
        new["items"][1]["state"] = "retired"
        new["items"].append(phasedoc.new_item("NOTE-009", "note", "Added."))
        new["items"][-1]["sha256"] = phasedoc.item_sha256(new["items"][-1])
        new["items"][2]["state"] = "current"                      # a proposed item that a person took is `added`
        rows = {(r["item"], r["change"]) for r in phasedoc.diff(old, new)}
        self.assertEqual(rows, {("NOTE-001", "changed"), ("NOTE-002", "retired"), ("NOTE-003", "added"), ("NOTE-009", "added")})

    def test_a_proposed_item_is_never_in_changes_and_a_new_one_current_or_retired_is(self):
        old, new = self.pair()
        new["items"].append(dict(phasedoc.new_item("NOTE-010", "note", "New, proposed.", state="proposed")))
        new["items"].append(dict(phasedoc.new_item("NOTE-011", "note", "New, retired.", state="retired")))
        self.assertEqual(phasedoc.diff(old, new), [{"item": "NOTE-011", "change": "retired"}])

    def test_a_dropped_item_is_a_problem(self):
        old, new = self.pair()
        new["items"].pop()
        found = phasedoc.verify_changes(old, new, [])
        self.assertTrue(any("never dropped" in p for p in found))

    def test_a_retired_item_does_not_come_back_nor_a_current_one_become_proposed_again(self):
        old, new = self.pair()
        old["items"][0]["state"] = "retired"
        self.assertTrue(any("never reused" in p for p in phasedoc.verify_changes(old, new, [])))
        old, new = self.pair()
        new["items"][0]["state"] = "proposed"
        self.assertTrue(any("proposed again" in p for p in phasedoc.verify_changes(old, new, [])))

    def test_verify_changes_is_exact(self):
        old, new = self.pair()
        self.reword(new["items"][0], "Reworded.")
        cause = {"kind": "owner-line", "input": H1, "id": "ln-000000000000"}
        good = [{"item": "NOTE-001", "change": "changed", "cause": cause}]
        self.assertEqual(phasedoc.verify_changes(old, new, good), [])
        self.assertTrue(phasedoc.verify_changes(old, new, []))                                      # missing
        self.assertTrue(phasedoc.verify_changes(old, new, good + [{"item": "NOTE-002", "change": "changed", "cause": cause}]))
        self.assertTrue(phasedoc.verify_changes(old, new, good + good))                              # twice
        self.assertTrue(phasedoc.verify_changes(old, new, [dict(good[0], change="added")]))          # the wrong word


class WithInputs(unittest.TestCase):
    def setUp(self):
        from hublib import inputs
        self.folder = tmp(self)
        self.owner = write(self.folder, "owner.txt", "Check the weekly figures.\nAsk the owner.\n")
        self.rows = inputs.built_from([self.owner])
        self.lid = inputs.line_id("Check the weekly figures.")
        self.sha = self.rows[0]["sha256"]

    def made(self, **over):
        item = phasedoc.new_item("NOTE-001", "note", "Check.", rests_on=[{"input": self.sha, "id": self.lid}])
        base = data(built_from=self.rows, items=[item], gaps=[], assumptions=[], read=[], unused=[], suggested_timing=[])
        base.update(over)
        return phasedoc.make(base)

    def check(self, text, inputs=None):
        return checked(text, self, inputs=[self.owner] if inputs is None else inputs)

    def test_whole(self):
        self.assertEqual(self.check(self.made()), ([], []))

    def test_every_built_from_hash_matches_an_input(self):
        other = write(self.folder, "other.txt", "different\n")
        found, _ = self.check(self.made(), inputs=[other])
        self.assertTrue(any("no input handed in" in p for p in found), found)

    def test_rests_on_names_an_item_its_input_holds(self):
        item = phasedoc.new_item("NOTE-001", "note", "Check.", rests_on=[{"input": self.sha, "id": "ln-000000000000"}])
        found, _ = self.check(self.made(items=[item]))
        self.assertTrue(any("does not hold" in p for p in found))

    def test_changes_exactly_the_difference_when_the_earlier_document_is_handed_in(self):
        first = self.made()
        d1, _ = phasedoc.parse(first)
        earlier = write(self.folder, "NOTES_20261201T100000Z.md", first)
        second = data(built_from=self.rows, items=[
            phasedoc.new_item("NOTE-001", "note", "Check, reworded.", rests_on=[{"input": self.sha, "id": self.lid}])],
                      gaps=[], assumptions=[], read=[], unused=[], suggested_timing=[],
                      revised_from={"name": "NOTES_20261201T100000Z.md", "sha256": d1["sha256"]})
        second["built_from"] = sorted(self.rows + [{"name": "NOTES_20261201T100000Z.md", "kind": "phase-document", "sha256": d1["sha256"]}],
                                      key=lambda r: r["name"])
        found, _ = checked(phasedoc.make(second), self, inputs=[self.owner, earlier])
        self.assertTrue(any("no row for it" in p for p in found), found)
        second["changes"] = [{"item": "NOTE-001", "change": "changed",
                              "cause": {"kind": "upstream-item", "input": d1["sha256"], "id": "NOTE-001"}}]
        self.assertEqual(checked(phasedoc.make(second), self, inputs=[self.owner, earlier])[0], [])
        second["changes"][0]["cause"]["input"] = "9" * 64
        found, _ = checked(phasedoc.make(second), self, inputs=[self.owner, earlier])
        self.assertTrue(any("not among the inputs" in p for p in found))

    def test_a_revised_from_that_is_not_among_the_inputs_is_a_problem(self):
        d = data(built_from=self.rows, revised_from={"name": "NOTES_20261201T100000Z.md", "sha256": H3}, items=[], gaps=[],
                 assumptions=[], read=[], unused=[], suggested_timing=[])
        found, notes = self.check(phasedoc.make(d))
        self.assertTrue(any("revised_from" in p for p in found), found)


if __name__ == "__main__":
    unittest.main()

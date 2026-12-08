"""The checker (hublib/lint.py) against hand-built clean documents and one-break mutations of them, one per rule."""
import contextlib
import copy
import io
import json
import os
import unittest

from hublib import lint
from . import lintdata as L


def CF(path, registry=L.REGISTRY):
    return lint.check_file(path, registry)


def CI(path, inputs, registry=L.REGISTRY):
    return lint.check_with_inputs(path, inputs, registry)


def CR(path, registry=L.REGISTRY):
    return lint.check_record(path, registry)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = L.tmp(self)
        self.w = L.world(os.path.join(self.dir, "w"))
        self.n = 0

    def folder(self):
        self.n += 1
        return os.path.join(self.dir, f"m{self.n}")

    def remake(self, d, fn):
        """Mutate the data, re-render the text and re-hash: only the intended rule should fire."""
        d = copy.deepcopy(d)
        fn(d)
        try:
            d, text = L.finish(d)
        except (KeyError, TypeError, AttributeError, IndexError):  # the text cannot be rendered from broken data
            d["sha256"] = L.sha({k: v for k, v in d.items() if k != "sha256"})
            text = self.w["a_text"] if d.get("library") == "plans" and d.get("revised_from") is None else self.w["b_text"]
        return L.write_doc(self.folder(), d, text, name="notnamed.md")

    def lint_a(self, fn):
        return CI(self.remake(self.w["a"], fn), self.w["a_inputs"])[0]

    def lint_b(self, fn):
        return CI(self.remake(self.w["b"], fn), self.w["b_inputs"])[0]

    def fires(self, problems, fragment):
        self.assertTrue(any(fragment in p for p in problems), f"{fragment!r} not in {problems}")


def drop(d, key, i):
    del d[key][i]


class Clean(Base):
    def test_the_clean_documents_lint_clean(self):
        for name in ("g1_path", "g2_path", "a_path", "b_path"):
            with self.subTest(name):
                self.assertEqual(CF(self.w[name]), ([], []))

    def test_the_clean_documents_lint_clean_with_their_inputs(self):
        self.assertEqual(CI(self.w["a_path"], self.w["a_inputs"]), ([], []))
        self.assertEqual(CI(self.w["b_path"], self.w["b_inputs"]), ([], []))

    def test_the_clean_records_lint_clean(self):
        for kind, rec in self.w["records"].items():
            with self.subTest(kind):
                path = L.write(self.folder(), kind + ".json", rec)
                self.assertEqual(CR(path), ([], []))

    def test_the_data_block_alone_is_checked_and_noted(self):
        path = L.write(self.folder(), "data.json", self.w["b"])
        problems, notes = CF(path)
        self.assertEqual(problems, [])
        self.assertTrue(any("only the data block" in n for n in notes))

    def test_the_hashes_are_the_contracts(self):
        a = self.w["a"]
        self.assertEqual(lint.data_hash(a), a["sha256"])
        for it in a["items"]:
            self.assertEqual(lint.item_hash(it), it["sha256"])
        self.assertEqual(lint.canonical({"b": 1, "a": ["é"]}), '{"a":["é"],"b":1}'.encode("utf-8"))
        with self.assertRaises(ValueError):
            lint.canonical({"a": 1.5})

    def test_read_document_reads_the_last_block_and_never_raises(self):
        data, above, problems = lint.read_document(self.w["b_path"])
        self.assertEqual((data["sha256"], problems), (self.w["b"]["sha256"], []))
        self.assertTrue(above.startswith("# " + self.w["b"]["headline"]))
        for text in ("", "```json phase-document/1\n", "```json phase-document/1\n[1]\n```\n", "```json phase-document/1\n{\n```\n",
                     "\ufeff```json phase-document/1\n{}\n```\n", "```json phase-document/1\n{\"a\": 1.5}\n```\n",
                     "```json phase-document/1\n" + "[" * 5000 + "\n```\n", "x" * 200000):
            path = L.write(self.folder(), "x.md", text)
            self.assertEqual(lint.read_document(path)[0], None)
        self.assertEqual(lint.read_document(os.path.join(self.dir, "none.md"))[0], None)
        self.assertTrue(lint.read_document(os.path.join(self.dir, "none.md"))[2][0].startswith("UNREADABLE"))

    def test_an_earlier_block_in_the_prose_does_not_count(self):
        text = "Example:\n\n```json\n{}\n```\n\n" + L.md(self.w["a"])
        data, _, problems = lint.read_document(L.write(self.folder(), "x.md", text))
        self.assertEqual((data["sha256"], problems), (self.w["a"]["sha256"], []))


class FromTheFile(Base):
    def test_a_wrong_block_label(self):
        path = L.write(self.folder(), L.doc_name(self.w["a"]), self.w["a_text"] + "\n\n```json phase-document/2\n{}\n```\n")
        text = L.read(self.w["a_path"]).replace("```json phase-document/1", "```json phase-document/2")
        self.fires(CF(L.write(self.folder(), L.doc_name(self.w["a"]), text))[0], "is labelled")
        del path

    def test_a_block_that_is_not_last(self):
        text = L.read(self.w["a_path"]) + "\nA closing remark.\n"
        self.fires(CF(L.write(self.folder(), L.doc_name(self.w["a"]), text))[0], "text follows it")
        text = L.read(self.w["a_path"]) + "\n```\nnot json\n```\n"
        self.fires(CF(L.write(self.folder(), L.doc_name(self.w["a"]), text))[0], "not the last fenced block")

    def test_the_file_name_must_agree_with_made_at_and_library(self):
        text = L.read(self.w["a_path"])
        self.fires(CF(L.write(self.folder(), "PLANS_20261209T090000Z.md", text))[0], "made_at")
        self.fires(CF(L.write(self.folder(), "HUNT_20261208T090000Z.md", text))[0], "token")
        self.assertEqual(CF(L.write(self.folder(), "anything-else.md", text)), ([], []))

    def test_the_data_hash_must_recompute(self):
        d = copy.deepcopy(self.w["a"])
        d["version"] = "9.9.9"
        self.fires(CF(L.write_doc(self.folder(), d, self.w["a_text"]))[0], "data hash")

    def test_the_text_changed_by_hand(self):
        text = self.w["a_text"].replace("Shorten the intake form", "Shorten the intake form a lot")
        problems, notes = CF(L.write_doc(self.folder(), self.w["a"], text))
        self.assertEqual(problems, [])                     # a text changed by hand is a note (R2): the data is still used
        self.fires(notes, "changed by hand")

    def test_without_a_text_hash_it_is_a_hard_problem(self):
        d = copy.deepcopy(self.w["a"])
        del d["text_sha256"]
        d["sha256"] = L.sha({k: v for k, v in d.items() if k != "sha256"})
        problems, notes = CF(L.write_doc(self.folder(), d, self.w["a_text"]))
        self.fires(problems, "text_sha256")

    def test_an_item_hash_that_covers_the_input_hash(self):
        def fn(d):
            it = d["items"][0]
            it["sha256"] = L.sha({"id": it["id"], "kind": it["kind"], "text": it["text"], "detail": None, "group": None,
                                  "rests_on": it["rests_on"], "recommended": False, "because": None})
        self.fires(self.lint_a(fn), "does not recompute over id, kind, text")

    def test_an_item_hash_does_not_depend_on_the_input_hash(self):
        it = copy.deepcopy(self.w["a"]["items"][0])
        h = lint.item_hash(it)
        it["rests_on"][0]["input"] = L.sha("another upstream")
        self.assertEqual(lint.item_hash(it), h)

    def test_a_change_with_no_cause(self):
        def fn(d):
            del d["changes"][0]["cause"]
        self.fires(self.lint_b(fn), "lacks the key 'cause'")

        def fn2(d):
            d["changes"][0]["cause"] = {}
        self.fires(self.lint_b(fn2), "cause lacks the key 'kind'")

    def test_a_cause_not_among_the_inputs(self):
        def fn(d):
            d["changes"][0]["cause"]["input"] = L.sha("no such input")
        self.fires(self.lint_b(fn), "not among the inputs")

    def test_a_gap_with_no_closes(self):
        def fn(d):
            del d["gaps"][0]["closes"]
        self.fires(self.lint_a(fn), "lacks the key 'closes'")

    def test_a_persons_gap_missing_from_the_first_section(self):
        def fn(d):
            del d["for_a_person"][0]
        self.fires(self.lint_a(fn), "does not list gap 'GP-1'")
        text = "\n".join(x for x in self.w["a_text"].split("\n") if "| GP-1 |" not in x)
        self.fires(lint.check_text(self.w["a"], text), "not in `Needs a person`")

    def test_a_proposal_missing_from_the_first_section(self):
        def fn(d):
            del d["for_a_person"][2]
        self.fires(self.lint_b(fn), "does not list decision 'PR-1'")

    def test_a_hash_printed_in_the_course_of_action(self):
        a = self.w["a"]
        for shown in (a["items"][0]["sha256"], a["items"][0]["sha256"][:8], a["sha256"][:12]):
            text = self.w["a_text"].replace("Shorten the intake form |", f"Shorten the intake form {shown} |")
            self.assertNotEqual(text, self.w["a_text"])
            self.fires(lint.check_text(a, text), "hash or hash prefix")

    def test_an_outcome_word_in_an_items_state(self):
        for word in ("done", "not-done", "partly"):
            def fn(d):
                d["items"][0]["state"] = word
            self.fires(self.lint_a(fn), "not one of current, proposed, retired")

    def test_an_outcome_word_in_an_items_detail_is_not_read(self):
        def fn(d):
            d["items"][0]["detail"] = "done"
            L.rehash_item(d["items"][0])
        self.assertEqual(self.lint_a(fn), [])               # A2: detail is data; no word of it is an outcome

        def fn2(d):
            d["items"][0]["outcome"] = "x"
        self.fires(self.lint_a(fn2), "the key 'outcome', which the contract does not give it")

    def test_a_detail_word_of_the_librarys_own_is_allowed(self):
        def fn(d):
            d["items"][0]["detail"] = "needs-review"
            L.rehash_item(d["items"][0])
        self.assertEqual(self.lint_a(fn), [])

    def test_a_done_looks_like_line_is_refused_outside_eval(self):
        def fn(d):
            d["items"][0]["success"] = "the form is short"
        self.fires(self.lint_a(fn), "the key 'success', which the contract does not give it")

    def test_required_keys_and_types(self):
        for key in lint.TOP_KEYS:
            if key in ("sha256", "text_sha256"):
                continue

            def fn(d, key=key):
                del d[key]
            self.fires(self.lint_a(fn), f"required key {key!r} is missing")
        for key, bad in (("built_from", {}), ("items", "x"), ("gaps", 3), ("made_at", "yesterday"), ("headline", 5),
                         ("revised_from", []), ("case", 1.5)):
            def fn(d):
                d[key] = bad
            self.assertTrue(self.lint_a(fn), key)

    def test_built_from_rows(self):
        for fn in (lambda d: d["built_from"][0].__setitem__("name", "dir/GOALS_20261201T090000Z.md"),
                   lambda d: d["built_from"][0].__setitem__("sha256", "abc"),
                   lambda d: d["built_from"][0].pop("kind")):
            self.assertTrue(self.lint_a(fn))

    def test_a_folder_row_needs_its_count(self):
        def fn(d):
            del d["built_from"][6]["members"]
        self.fires(self.lint_b(fn), "count of members")

    def test_a_line_must_be_one_line(self):
        def fn(d):
            d["items"][0]["text"] = "two\nlines"
        self.fires(self.lint_a(fn), "one-line text")

    def test_a_recommendation_needs_its_because(self):
        def fn(d):
            del d["items"][2]["because"]
        self.fires(self.lint_a(fn), "has a `because`")

    def test_suggested_timing_is_labelled(self):
        def fn(d):
            d["suggested_timing"][0]["label"] = "plan"
        self.fires(self.lint_a(fn), "not labelled a suggestion")

    def test_an_asked_question_without_an_answer_needs_a_gap_for_that_module(self):
        def fn(d):
            del d["gaps"][1]
            del d["for_a_person"][0:0]
        self.fires(self.lint_a(fn), "no gap that names it")

    def test_an_answer_names_an_asked_id(self):
        def fn(d):
            d["answers"][0]["asked"] = "Q-9"
        self.fires(self.lint_b(fn), "names no asked id")

    def test_a_retired_item_is_not_in_the_course_of_action_only_by_its_state(self):
        def fn(d):
            d["items"][1]["state"] = "retired"
        # the item is retired but nothing in changes says so
        self.assertTrue(self.lint_b(fn))

    def test_an_absolute_path_and_the_machine(self):
        for shown in ("/ho" + "me/someone/notes.txt", "C" + ":\\Us" + "ers\\x\\notes.txt", "~" + "/notes", "file" + ":///et" + "c/hosts"):
            def fn(d):
                d["items"][0]["text"] = "Read " + shown
                L.rehash_item(d["items"][0])
            self.fires(self.lint_a(fn), "absolute path")
        for name in lint._machine_names():
            def fn(d):
                d["items"][0]["text"] = "Ask " + name
                L.rehash_item(d["items"][0])
            self.fires(self.lint_a(fn), "machine or the account")

    def test_a_clock_time_is_refused_unless_it_is_made_at_or_in_a_carried_row(self):
        def fn(d):
            d["assumptions"][0]["text"] = "The review starts at 14:30:15"
        self.fires(CF(self.remake(self.w["a"], fn))[0], "14:30:15" and "clock time")

        def fn2(d):
            d["assumptions"][0]["text"] = "The review starts at 14:30:15"
            d["assumptions"][0]["carried"] = True
        self.assertEqual(CF(self.remake(self.w["a"], fn2))[0], [])

        def fn3(d):
            d["headline"] = "A plan made at " + d["made_at"] + ". It asks the reader to name a role."
        self.assertEqual(CF(self.remake(self.w["a"], fn3))[0], [])

    def test_a_path_in_a_carried_row_or_a_name_is_allowed(self):
        def fn(d):
            d["gaps"][0]["text"] = "See /srv/data/x for the list"
            d["gaps"][0]["carried"] = True
            d["unused"].append({"name": "/srv/odd/name", "why": "not text", "fault": True})
        self.assertEqual([p for p in CF(self.remake(self.w["a"], fn))[0] if "absolute path" in p], [])


class TheText(Base):
    def test_headings_order_and_needs_a_person_first(self):
        t = self.w["a_text"]
        swapped = t.replace("## 2. Needs a person", "## TMP").replace("## 3. What to do", "## 2. Needs a person").replace("## TMP", "## 3. What to do")
        self.fires(lint.check_text(self.w["a"], swapped), "order")
        self.fires(lint.check_text(self.w["a"], t.replace("## 5. Gaps", "## 5. Holes")), "'## 5. Gaps' is missing")
        self.fires(lint.check_text(self.w["a"], t.replace("# A plan", "# A plan\n\n# A plan", 1)), "headline" if False else "first line" if False else "second paragraph")

    def test_every_item_assumption_and_gap_is_shown(self):
        a, t = self.w["a"], self.w["a_text"]
        self.fires(lint.check_text(a, t.replace("| P-2 |", "| X |")), "item 'P-2' is not in `What to do`")
        self.fires(lint.check_text(a, t.replace("AS-1", "AS-9")), "assumption 'AS-1'")
        self.fires(lint.check_text(a, t.replace("GP-2", "GP-9")), "gap 'GP-2'")
        self.fires(lint.check_text(a, t.replace("PATH answers question Q-1", "ask")), "the closes of gap")

    def test_a_recommendation_is_marked(self):
        t = self.w["a_text"].replace("Why: the catalogue already holds a plan for it", "")        # D11: the reason is on the line under the table
        self.fires(lint.check_text(self.w["a"], t), "item 'P-3' has beside rows or is a recommendation")

    def test_a_proposed_item_is_marked_as_such(self):
        def fn(d):
            d["items"].append(L.item("P-9", "step", "Try a new form", state="proposed"))
            d["proposed"].append({"id": "P-9", "item": None, "change": "added", "text": "Try a new form (proposed by a model)",
                                  "cause": {"kind": "proposal", "input": d["built_from"][2]["sha256"], "id": "prop-9"}})
            d["for_a_person"].append({"kind": "proposal", "id": "P-9", "text": "Take or leave P-9: Try a new form"})
        path = self.remake(self.w["a"], fn)
        self.assertEqual(CF(path)[0], [])
        d, text, _ = lint.read_document(path)[0], lint.read_document(path)[1], 0
        unmarked = text.replace("| P-9 | step | Try a new form | proposed |", "| P-9 | step | Try a new form | current |")
        self.fires(lint.check_text(d, unmarked), "its row does not say so")
        elsewhere = text.replace("### Proposed, not applied", "### Others")
        self.fires(lint.check_text(d, elsewhere), "Proposed, not applied")

    def test_nothing_in_proposed_is_printed_as_applied(self):
        t = self.w["b_text"].replace("### Proposed, not applied", "### Applied too")
        self.fires(lint.check_text(self.w["b"], t), "Proposed, not applied")
        t2 = self.w["b_text"].replace("### Proposed, not applied\n\n", "").replace("\n## 7.", "\n### Proposed, not applied\n\n## 7.", 1)
        self.fires(lint.check_text(self.w["b"], t2), "is not under")

    def test_a_proposal_is_not_in_changes(self):
        def fn(d):
            d["changes"].append({"item": "P-2", "change": "changed", "cause": copy.deepcopy(d["proposed"][0]["cause"])})
        self.fires(self.lint_b(fn), "a proposal is not applied" if False else "has no row in changes" if False else "changed on a lesson")

    def test_two_screens_is_a_note_not_a_problem(self):
        def fn(d):
            for i in range(80):
                d["gaps"].append({"id": f"GX-{i}", "text": f"Another gap {i}", "closes": "A person says", "for": "hub"})
        path = self.remake(self.w["a"], fn)
        problems, notes = CF(path)
        self.assertEqual(problems, [])
        self.fires(notes, "screen lines")
        text = self.w["a_text"]
        self.assertEqual(lint.check_text(self.w["a"], text), [])

    def test_the_headline_is_what_the_text_opens_with(self):
        self.fires(lint.check_text(self.w["a"], self.w["a_text"].replace("A plan for the intake log.", "Something else.")), "first line")

    def test_a_headline_of_more_than_two_lines(self):
        def fn(d):
            d["headline"] = "one\ntwo\nthree"
        self.fires(self.lint_a(fn), "headline is not one line of text")


class WithTheInputs(Base):
    def test_a_dropped_change_row(self):
        for i in range(3):
            self.fires(self.lint_b(lambda d: drop(d, "changes", i)), "has no row in changes")

    def test_an_invented_change_row(self):
        def fn(d):
            d["changes"].append({"item": "P-2", "change": "changed", "cause": {"kind": "upstream-item", "input": d["built_from"][1]["sha256"], "id": "G-2"}})
            d["proposed"] = []
            del d["for_a_person"][2]
        self.fires(self.lint_b(fn), "not a real difference")

    def test_a_cause_that_the_input_does_not_hold(self):
        def fn(d):
            d["changes"][0]["cause"]["id"] = "G-9"
        self.fires(self.lint_b(fn), "does not hold")

    def test_a_carried_item_whose_hash_changed(self):
        def fn(d):
            d["items"][1]["text"] = "Review the log every day"
            L.rehash_item(d["items"][1])
        self.fires(self.lint_b(fn), "differs from revised_from (changed) and has no row in changes")

    def test_a_retired_item_with_no_reason_to_retire(self):
        def fn(d):
            d["changes"][1]["cause"] = {"kind": "upstream-item", "input": d["built_from"][1]["sha256"], "id": "G-9"}
        self.fires(self.lint_b(fn), "which it did not rest on")

        def fn1(d):
            d["changes"][1]["cause"] = {"kind": "upstream-item", "input": d["built_from"][1]["sha256"], "id": "G-2"}
        self.fires(self.lint_b(fn1), "still does")

        def fn2(d):
            d["changes"][1]["cause"] = {"kind": "proposal", "input": d["built_from"][3]["sha256"], "id": "prop-4"}
        self.assertTrue(self.lint_b(fn2))

    def test_an_item_retired_only_because_its_input_was_left_out_is_not_retired(self):
        def fn(d):
            d["items"][0]["state"] = "retired"
            d["changes"][0]["change"] = "retired"
        self.assertTrue(any("retired" in p for p in self.lint_b(fn)))

    def test_a_judgement_applied_without_a_decision(self):
        def fn(d):
            d["items"][1]["text"] = "Review the log every month"
            L.rehash_item(d["items"][1])
            d["changes"].append({"item": "P-2", "change": "changed", "cause": copy.deepcopy(d["proposed"][0]["cause"])})
            d["proposed"] = []
            del d["for_a_person"][2]
        self.fires(self.lint_b(fn), "a judgement is only proposed")

    def test_a_judgement_with_a_persons_decision_may_be_applied(self):
        folder = self.folder()
        w = L.world(os.path.join(folder, "w"))
        p2 = w["a"]["items"][1]
        dec = L.decision("P-2", p2["sha256"], did="dec-drop")
        dpath = L.write(folder, "decision-drop.json", dec)

        def fn(d):
            d["items"][1]["text"] = "Review the log every month"
            L.rehash_item(d["items"][1])
            d["changes"].append({"item": "P-2", "change": "changed", "cause": {"kind": "decision", "input": L.sha(dec), "id": "dec-drop"}})
            d["built_from"].append(L.row("decision-drop.json", "record", L.sha(dec)))
            d["read"].append({"kind": "decision", "input": L.sha(dec), "id": "dec-drop", "effect": "applied"})
            d["proposed"] = []
            del d["for_a_person"][2]
        path = self.remake(w["b"], fn)
        problems = CI(path, w["b_inputs"] + [dpath])[0]
        self.assertEqual(problems, [])

    def test_a_models_decision_honoured(self):
        def fn(d):
            d["items"][1]["state"] = "retired"
            d["changes"].append({"item": "P-2", "change": "retired", "cause": {"kind": "decision", "input": L.sha(self.w["d2"]), "id": "dec-model"}})
            d["proposed"] = []
            del d["for_a_person"][2]
        self.fires(self.lint_b(fn), "it counts for nothing")

    def test_a_rejection_by_a_person_may_retire_an_item(self):
        folder = self.folder()
        dec = L.decision("P-2", self.w["a"]["items"][1]["sha256"], "reject", reason="Not now", did="dec-no")
        dpath = L.write(folder, "decision-no.json", dec)

        def fn(d):
            d["items"][1]["state"] = "retired"
            d["changes"].append({"item": "P-2", "change": "retired", "cause": {"kind": "decision", "input": L.sha(dec), "id": "dec-no"}})
            d["built_from"].append(L.row("decision-no.json", "record", L.sha(dec)))
            d["read"].append({"kind": "decision", "input": L.sha(dec), "id": "dec-no", "effect": "applied"})
            d["proposed"] = []
            del d["for_a_person"][2]
        path = self.remake(self.w["b"], fn)
        self.assertEqual(CI(path, self.w["b_inputs"] + [dpath])[0], [])

    def test_a_proposal_no_person_took_stays_proposed(self):
        folder = self.folder()
        prop = L.proposal(taken_by=None)
        ppath = L.write(folder, "proposal-stale-check.json", prop)
        ins = [p if p != self.w["prop_path"] else ppath for p in self.w["b_inputs"]]

        def fn(d):
            d["built_from"][3]["sha256"] = L.sha(prop)
            d["changes"][2]["cause"]["input"] = L.sha(prop)
        path = self.remake(self.w["b"], fn)
        self.fires(CI(path, ins)[0], "no person took")

    def test_free_text_becomes_an_item_only_through_a_taken_proposal(self):
        def fn(d):
            d["changes"][2]["cause"] = {"kind": "owner-line", "input": d["built_from"][2]["sha256"], "id": L.line_id(L.OWNER_LINES[1])}
        self.assertTrue(self.lint_b(fn))
        self.fires(self.lint_b(fn), "no reason to change")

    def test_rests_on_names_an_item_its_input_does_not_hold(self):
        def fn(d):
            d["items"][0]["rests_on"] = [{"input": d["built_from"][1]["sha256"], "id": "G-9"}]
            L.rehash_item(d["items"][0])
        self.fires(self.lint_b(fn), "does not hold")

    def test_nothing_rests_on_an_input_never_handed_in(self):
        def fn(d):
            d["items"][3]["rests_on"] = [{"input": L.sha("never"), "id": "Z-1"}]
            L.rehash_item(d["items"][3])
        self.fires(self.lint_b(fn), "never handed in")

    def test_a_stale_rests_on_row_carried_from_revised_from_is_allowed(self):
        self.assertEqual(self.lint_b(lambda d: None), [])

    def test_a_built_from_hash_that_matches_no_input(self):
        def fn(d):
            d["built_from"][1]["sha256"] = L.sha("else")
        self.fires(self.lint_b(fn), "matches no input")

    def test_an_input_missing_from_built_from(self):
        def fn(d):
            del d["built_from"][2]
        self.fires(self.lint_b(fn), "has no row in built_from")

    def test_revised_from_is_the_newest_earlier_document(self):
        def fn(d):
            d["revised_from"] = None
        self.fires(self.lint_b(fn), "revised_from is null")
        w = self.w
        older = L.base("plans", "0.1.0", "2026-12-12T09:00:00Z")
        older, otext = L.finish(older)
        opath = L.write_doc(self.folder(), older, otext)

        def fn2(d):
            d["built_from"].append(L.row(L.doc_name(older), "phase-document", older["sha256"]))
        path = self.remake(w["b"], fn2)
        self.fires(CI(path, w["b_inputs"] + [opath])[0], "not the newest document")

    def test_a_retired_item_does_not_come_back_and_none_is_dropped(self):
        def fn(d):
            del d["items"][2]
            del d["changes"][1]
        self.fires(self.lint_b(fn), "gone")

    def test_an_unusable_input_is_listed_under_unused(self):
        folder = self.folder()
        blob = os.path.join(folder, "blob.bin")
        os.makedirs(folder)
        with open(blob, "wb") as fh:
            fh.write(b"\xff\xfe\x00\x01")

        def fn(d):
            d["built_from"].append(L.row("blob.bin", "unusable", L.sha_bytes(b"\xff\xfe\x00\x01")))
        path = self.remake(self.w["b"], fn)
        self.fires(CI(path, self.w["b_inputs"] + [blob])[0], "not listed under unused")

        def fn2(d):
            fn(d)
            d["unused"].append({"name": "blob.bin", "why": "not text", "fault": True})
        path = self.remake(self.w["b"], fn2)
        self.assertEqual(CI(path, self.w["b_inputs"] + [blob])[0], [])

    def test_a_missing_input_is_unreadable(self):
        problems = CI(self.w["a_path"], self.w["a_inputs"] + [os.path.join(self.dir, "none")])[0]
        self.assertTrue(any(p.startswith("UNREADABLE") for p in problems))


class Records(Base):
    def rec(self, kind, fn):
        r = copy.deepcopy(self.w["records"][kind])
        fn(r)
        return CR(L.write(self.folder(), "r.json", r))

    def test_outcome_rules(self):
        self.fires(self.rec("outcome", lambda r: r.__setitem__("result", "finished"))[0], "result")
        self.fires(self.rec("outcome", lambda r: r.pop("what"))[0], "required")
        self.fires(self.rec("outcome", lambda r: r.__setitem__("evidence", ["it went fine"]))[0], "locator")
        self.fires(self.rec("outcome", lambda r: r["item"].pop("sha256"))[0], "sha256")
        self.assertEqual(self.rec("outcome", lambda r: (r.__setitem__("result", "done"), r.pop("what")))[0], [])
        self.assertEqual(self.rec("outcome", lambda r: r.__setitem__("result", "not-applicable"))[0], [])

    def test_issue_rules(self):
        self.fires(self.rec("issue", lambda r: r.__setitem__("kind", "bad"))[0], "kind")
        self.assertEqual(self.rec("issue", lambda r: r.__setitem__("item", None))[0], [])
        self.fires(self.rec("issue", lambda r: r.__setitem__("what", ""))[0], "what")

    def test_proposal_rules(self):
        self.fires(self.rec("proposal", lambda r: r.pop("becomes"))[0], "becomes")
        self.fires(self.rec("proposal", lambda r: r["source"].__setitem__("file", "dir/notes.md"))[0], "folder path")
        problems, notes = self.rec("proposal", lambda r: r.__setitem__("taken_by", MODEL))
        self.assertEqual(problems, [])
        self.assertTrue(any("counts for nothing" in n for n in notes))
        self.assertEqual(self.rec("proposal", lambda r: r.__setitem__("taken_by", None)), ([], []))

    def test_decision_rules(self):
        self.fires(self.rec("decision", lambda r: r.__setitem__("decision", "maybe"))[0], "accept or reject")
        self.fires(self.rec("decision", lambda r: r.__setitem__("decision", "reject"))[0], "reason")
        self.assertEqual(self.rec("decision", lambda r: r.update(decision="reject", reason="Because"))[0], [])

    def test_a_models_decision_is_a_note_never_a_problem(self):
        problems, notes = self.rec("decision", lambda r: r.__setitem__("by", MODEL))
        self.assertEqual(problems, [])
        self.assertTrue(any("counts for nothing" in n for n in notes))
        self.fires(self.rec("decision", lambda r: r.__setitem__("by", "someone"))[0], "principal")

    def test_an_unknown_schema_and_unreadable_files(self):
        self.fires(self.rec("decision", lambda r: r.__setitem__("schema", "phase-other/1"))[0], "schema")
        path = L.write(self.folder(), "r.json", "{not json")
        self.fires(CR(path)[0], "not readable")
        self.assertTrue(CR(os.path.join(self.dir, "none.json"))[0][0].startswith("UNREADABLE"))

    def test_a_record_with_a_path(self):
        self.fires(self.rec("outcome", lambda r: r.__setitem__("what", "Saved to /ho" + "me/someone/x"))[0], "absolute path")


MODEL = "model:drafter-a"


class CommandLine(Base):
    def setUp(self):
        super().setUp()
        self.registry = L.write(self.folder(), "registry.toml", L.registry_toml())

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = lint.main(list(argv) + (["--registry", self.registry] if "--registry" not in argv else []))
        return code, out.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_main(self.w["a_path"])[0], 3 if False else 0)
        self.assertEqual(self.run_main(self.w["b_path"], *self.w["b_inputs"])[0], 0)
        bad = L.write(self.folder(), "PLANS_20261209T090000Z.md", L.read(self.w["a_path"]))
        self.assertEqual(self.run_main(bad)[0], 1)
        self.assertEqual(self.run_main(os.path.join(self.dir, "none.md"))[0], 2)
        self.assertEqual(self.run_main()[0], 2)
        noted = L.write_doc(self.folder(), self.w["a"], self.w["a_text"].replace("Shorten the intake form", "Shorten the form"))
        self.assertEqual(self.run_main(noted)[0], 3)         # the text was changed by hand: a note

    def test_json_output_and_records(self):
        code, out = self.run_main(self.w["a_path"], "--json")
        self.assertEqual((code, json.loads(out)["ok"]), (0, True))
        path = L.write(self.folder(), "d.json", self.w["records"]["decision"])
        self.assertEqual(self.run_main(path)[0], 0)
        code, out = self.run_main(path, "--json")
        self.assertEqual(json.loads(out)["problems"], [])


if __name__ == "__main__":
    unittest.main()

"""The library's own check (`phasedoc.check`) and the independent checker (`hublib.lint`) must agree on problem-or-not for every document:
the shipped examples, the reference module, the sixteen broken variants, a seeded generator of documents with one-break mutations, and the
fuzz. A difference is a bug in one of them, or a place where the contract is not exact. HUB_TWO=N sets the number of generated documents."""
import copy
import json
import os
import random
import sys
import unittest

from hublib import lint, phasedoc, records, registry
from . import delegation_cases as dc
from .conformance import refmod, story
from .samples import data
from .support import REPO, tmp, write

REG = registry.default()
TABLE = REG.table()
EXAMPLES = REPO / "hublib" / "data" / "examples" / "case"
COUNT = int(os.environ.get("HUB_TWO", "300"))
START = int(os.environ.get("HUB_TWO_START", "0"))
NAMES = ["x" * 40]                                    # no machine name looked for: the two checkers run as the same account


def hexes(rng):
    return "".join(rng.choice("0123456789abcdef") for _ in range(64))


def agree(test, path, inputs=None, label=""):
    """Both checkers judge the file; they must give the same answer to 'is there a problem'. Returns (library, checker)."""
    mine = phasedoc.check(path, inputs, registry=REG, names=NAMES)
    theirs = lint.check_with_inputs(str(path), [str(p) for p in inputs], TABLE) if inputs is not None else lint.check_file(str(path), TABLE)
    test.assertEqual(bool(mine[0]), bool(theirs[0]), f"{label}\nlibrary: {mine[0][:4]}\nchecker: {theirs[0][:4]}")
    return mine, theirs


def generate(seed):
    """The data of a valid document, built from a seed: invented, generic, never the same shape twice."""
    rng = random.Random(seed)
    inputs_ = [{"name": f"input-{n}.txt", "kind": "text", "sha256": hexes(rng)} for n in range(rng.randint(0, 3))]
    if rng.random() < 0.3:
        inputs_.append({"name": "folder", "kind": "folder", "sha256": hexes(rng), "members": rng.randint(0, 5)})
    items = []
    for n in range(1, rng.randint(0, 6) + 1):
        item = phasedoc.new_item(f"NOTE-{n:03d}", "note", f"Do thing number {n}.", state=rng.choice(["current", "current", "retired", "proposed"]),
                                 rests_on=[{"input": rng.choice(inputs_)["sha256"], "id": f"ln-{rng.randrange(16 ** 12):012x}"}]
                                 if inputs_ and rng.random() < 0.6 else [], recommended=rng.random() < 0.3, because="a reason",
                                 detail=rng.choice([None, None, "routine", "needs-review"]), carried=rng.random() < 0.3)
        if items and rng.random() < 0.3:
            item["group"] = rng.choice([items[0]["id"], "A heading"])
        items.append(item)
    parents = {i.get("group") for i in items}
    for item in items:                                # legend, shown and measure (A1, A3, A5); a legend item is never grouped with an actionable one
        if rng.random() < 0.25 and item["id"] not in parents and item.get("group") not in {i["id"] for i in items}:
            item["legend"] = True
        if rng.random() < 0.3:
            item["shown"] = [{"label": "For", "text": rng.choice(["plans", "path", "the owner"])}] + \
                ([{"label": "Success", "text": "five reports"}] if rng.random() < 0.3 else [])
        if rng.random() < 0.15 and item.get("group") not in {i["id"] for i in items}:            # D6: a lane, on an item that is not a child
            item["lane"] = rng.choice(["Already done by record", "Waiting"])
        if rng.random() < 0.15:                                                                  # D7: addressed to a module
            item["for"] = rng.choice(["plans", "path", "learn"])
        if rng.random() < 0.2:                                                                   # D12: one-token concerns
            item["concerns"] = rng.sample(["hunt:T1059", "scheduled-tasks", "assess:detect:T1053.005", "reporting"], rng.randint(1, 3))
        if rng.random() < 0.1:                                                                   # D11: more than four labels: the rest go on the line
            item["shown"] = [{"label": f"Label {k}", "text": f"text {k}"} for k in range(rng.randint(3, 7))]
        if rng.random() < 0.2:
            item["measure"] = {"id": "M-01", "kind": rng.choice(["mop", "moe"]), "indicator": "reports sent",
                               "target": rng.choice([None, 5, True, {"op": "at-least", "value": 3}]), "target_in_words": rng.choice([None, "about five"])}
    proposed = [{"id": i["id"], "item": None, "change": "added", "text": f"Take {i['id']}.",
                 "cause": {"kind": "proposal", "input": hexes(rng), "id": f"prop-{n}", "name": "proposal.toml"}}
                for n, i in enumerate(items) if i["state"] == "proposed"]
    gaps = [{"id": f"G-{n}", "text": f"Gap {n}.", "closes": "someone says", "for": rng.choice(["person", "hub", "plans", "path"])}
            for n in range(rng.randint(0, 3))]
    for gap in gaps:                                                                              # E5 (b): the IDs a gap is about
        if rng.random() < 0.25:
            gap["items"] = [f"M-{k:02d}" for k in range(1, rng.randint(2, 6))]
    asked, answers = [], []
    if rng.random() < 0.3:
        asked = [{"id": "Q-1", "module": "path", "question": "Where does it live?"}]
        if rng.random() < 0.5 and inputs_:
            answers = [{"asked": "Q-1", "input": inputs_[0]["sha256"]}]
        else:
            gaps.append({"id": "G-q", "text": "No answer.", "closes": "ask path", "for": "path", "question": "Q-1"})
    revised = None
    changes = []
    if inputs_ and inputs_[0]["kind"] == "text" and rng.random() < 0.4:
        revised = {"name": "NOTES_20261201T090000Z.md", "sha256": inputs_[0]["sha256"]}
        inputs_[0] = {**inputs_[0], "name": "NOTES_20261201T090000Z.md", "kind": "phase-document"}
        changes = [{"item": i["id"], "change": "retired" if i["state"] == "retired" else "added",
                    "cause": {"kind": "decision", "input": rng.choice(inputs_)["sha256"], "id": "dec-1", "name": "decision.toml"}}
                   for i in items if i["state"] != "proposed" and rng.random() < 0.7]
    read = [{"kind": "lesson", "input": hexes(rng), "id": f"LRN-{n}",
             "effect": rng.choice(["applied", "nothing-to-change", "proposed", "rejected", "none-for-this-module"])} for n in range(rng.randint(0, 2))]       # E1
    for n in range(rng.randint(0, 1)):
        read.append({"kind": "decision", "input": hexes(rng), "id": f"dec-{n + 5}", "effect": "stale"})
    unused = [{"name": f"junk-{n}.bin", "why": "not text", "fault": rng.random() < 0.5} for n in range(rng.randint(0, 2))]
    if rng.random() < 0.25:                                                                       # E5 (a): one row for several inputs
        count = rng.randint(2, 12)
        unused.append({"name": "outcomes for no item", "why": "they go to EVAL", "fault": rng.random() < 0.5, "count": count,
                       "names": [f"o-{k}.toml" for k in range(min(count, 5))]})
    out = {"library": "notes", "version": "0.1.0", "case": rng.choice([None, "C-1"]), "made_at": rng.choice([None, "2026-12-08T09:00:00Z"]),
           "headline": rng.choice(["Some notes wait.", "Notes: some current, some retired.", "Nothing much."]), "built_from": inputs_,
           "revised_from": revised, "items": items, "assumptions": [{"id": "A-1", "text": "Weekly.", "stands_for": "the period"}] * rng.randint(0, 1),
           "gaps": gaps, "changes": changes, "proposed": proposed, "asked": asked, "answers": answers, "read": read, "unused": unused,
           "suggested_timing": [{"text": "look again soon", "label": "suggestion"}] * rng.randint(0, 1)}
    return out


def one_break(rng, d):
    """A copy of the sealed data with one rule broken, written as a module would have written it: re-rendered and re-sealed, so that the
    text is the data's. Returns (name, text)."""
    d = copy.deepcopy(d)
    items, gaps = d["items"], d["gaps"]
    pick = lambda rows: rng.choice(rows) if rows else None
    tries = []

    def add(name):
        def wrap(fn):
            tries.append((name, fn))
            return fn
        return wrap

    @add("state")
    def _(): items and items[0].update(state="weird")

    @add("duplicate id")
    def _(): items and items.append(copy.deepcopy(items[0]))

    @add("gap without closes")
    def _(): gaps and gaps[0].pop("closes")

    @add("gap for nobody")
    def _(): gaps and gaps[0].update({"for": "nobody"})

    @add("an unknown key")
    def _(): d["unused"].append({"name": "a", "why": "b", "fault": True, "extra": 1})

    @add("headline of two lines")
    def _(): d.update(headline="one\ntwo")

    @add("recommended false")
    def _(): items and items[0].update(recommended=False)

    @add("because alone")
    def _(): items and items[0].update(because="x") and items[0].pop("recommended", None)

    @add("a path")
    def _(): d["gaps"].append({"id": "G-p", "text": "See /srv/data/x", "closes": "y", "for": "hub"})

    @add("a clock time")
    def _(): d["gaps"].append({"id": "G-t", "text": "At 10:15:00 sharp", "closes": "y", "for": "hub"})

    @add("a carried path")
    def _(): d["gaps"].append({"id": "G-c", "text": "See /srv/data/x", "closes": "y", "for": "hub", "carried": True})

    @add("a number for case")
    def _(): d.update(case=5)

    @add("made_at")
    def _(): d.update(made_at="yesterday")

    @add("alias")
    def _(): d.update(library="hublib")

    @add("a bad id")
    def _(): items and items[0].update(id="bad id")

    @add("an id of the wrong shape")
    def _(): items and items[0].update(id="N-1")

    @add("a group cycle")
    def _(): len(items) > 1 and (items[0].update(group=items[1]["id"]) or items[1].update(group=items[0]["id"]))

    @add("an outcome word in detail is no problem")
    def _(): items and items[0].update(detail="done")

    @add("a bad measure kind")
    def _(): items and items[0].update(measure={"id": "M-1", "kind": "mope", "indicator": "x", "target": None, "target_in_words": None})

    @add("a fixed column as a label")
    def _(): items and items[0].update(shown=[{"label": "ID", "text": "x"}])

    @add("a hash-like run in a shown text")
    def _(): items and items[0].update(shown=[{"label": "Line", "text": "see ln-9c1e04a7b3d2"}])

    @add("legend false")
    def _(): items and items[0].update(legend=False)

    @add("a legend item under an actionable one")
    def _(): len(items) > 1 and (items[0].update(legend=True) or items[1].pop("legend", None) or items[0].update(group=items[1]["id"]))

    @add("a read effect")
    def _(): d["read"].append({"kind": "lesson", "input": "a" * 64, "id": "L", "effect": "maybe"})

    @add("a decision read with a lesson's effect")
    def _(): d["read"].append({"kind": "decision", "input": "a" * 64, "id": "dec-x", "effect": "proposed"})

    @add("items twice in a gap")
    def _(): gaps and gaps[0].update(items=["M-01", "M-01"])

    @add("items that are not a list")
    def _(): gaps and gaps[0].update(items="M-01")

    @add("count without names")
    def _(): d["unused"].append({"name": "many", "why": "b", "fault": False, "count": 7})

    @add("names that are not the first five")
    def _(): d["unused"].append({"name": "many", "why": "b", "fault": False, "count": 7, "names": ["a", "b", "c"]})

    @add("a count below its names")
    def _(): d["unused"].append({"name": "many", "why": "b", "fault": False, "count": 1, "names": ["a", "b"]})

    @add("a role")
    def _(): d["unused"].append({"name": "a", "why": "b", "fault": False, "role": "later"})

    @add("members on a text")
    def _(): d["built_from"] and d["built_from"][0].update(members=1)

    @add("a built_from hash")
    def _(): d["built_from"] and d["built_from"][0].update(sha256="abc")

    @add("a name with a path")
    def _(): d["built_from"] and d["built_from"][0].update(name="dir/x.txt")

    @add("a change with no revised_from")
    def _(): d.update(revised_from=None, changes=d["changes"] or [{"item": "NOTE-001", "change": "added", "cause": {"kind": "decision", "input": "a" * 64, "id": "d"}}])

    @add("a cause of an unknown kind")
    def _(): d["changes"] and d["changes"][0]["cause"].update(kind="hunch")

    @add("a cause not among the inputs")
    def _(): d["changes"] and d["changes"][0]["cause"].update(input="c" * 64)

    @add("a question without an answer")
    def _(): d["asked"].append({"id": "Q-9", "module": "path", "question": "Where?"})

    @add("an answer to nothing")
    def _(): d["answers"].append({"asked": "Q-9", "input": "a" * 64})

    @add("a timing label")
    def _(): d["suggested_timing"].append({"text": "x", "label": "plan"})

    @add("a proposed row with an item's id")
    def _(): items and d["proposed"].append({"id": items[0]["id"], "item": items[0]["id"], "change": "changed", "text": "t",
                                            "cause": {"kind": "lesson", "input": "a" * 64, "id": "L"}})

    @add("a proposed item with no row")
    def _(): items and items[0].update(state="proposed")

    @add("a section 2 row dropped")
    def _(): d["for_a_person"] = d.get("for_a_person", phasedoc.for_a_person(d))[1:] if phasedoc.for_a_person(d) else []

    @add("a section 2 row added")
    def _(): d["for_a_person"] = [*phasedoc.for_a_person(d), {"kind": "gap", "id": "G-none", "text": "x"}]

    @add("a stale text")
    def _(): d["read"].append({"kind": "decision", "input": "a" * 64, "id": "dec-z", "effect": "stale"})

    @add("a changes row of a proposed item")
    def _(): d["proposed"] and d["changes"].append({"item": d["proposed"][0]["id"], "change": "added", "cause": d["proposed"][0]["cause"]})

    @add("a lane on a child")
    def _(): len(items) > 1 and (items[1].update(group=items[0]["id"], lane="Done") or items[0].pop("legend", None) or items[1].pop("legend", None))

    @add("a lane too long")
    def _(): items and items[0].update(lane="x" * 61)

    @add("a bad for")
    def _(): items and items[0].update({"for": "Plans"})

    @add("a concern with a space")
    def _(): items and items[0].update(concerns=["two words"])

    @add("a concern with an underscore")
    def _(): items and items[0].update(concerns=["a_b"])

    @add("nothing")
    def _(): None

    name, fn = rng.choice(tries)
    fn()
    keep = d.get("for_a_person")
    sealed = phasedoc.prepare(d, strict=False)[0]
    if "for_a_person" in d and keep is not None and name in ("a section 2 row dropped", "a section 2 row added"):
        sealed = phasedoc.seal({**sealed, "for_a_person": d["for_a_person"]})
    return name, phasedoc.render(sealed)


class Generated(unittest.TestCase):
    def test_a_generated_document_is_whole_for_both(self):
        for seed in range(START, START + COUNT):
            with self.subTest(seed):
                path = write(tmp(self), "NOTES_20261208T090000Z.md" if generate(seed)["made_at"] else "doc.md", phasedoc.make(generate(seed)))
                mine, theirs = agree(self, path, label=f"seed {seed}")
                self.assertEqual((mine[0], theirs[0]), ([], []), f"seed {seed}")

    def test_one_break_both_agree(self):
        broke = {}
        for seed in range(START, START + COUNT):
            rng = random.Random(seed * 7 + 1)
            name, text = one_break(rng, generate(seed))
            made = phasedoc.parse(text)[0]
            file = "doc.md"
            if made and phasedoc.is_time(made.get("made_at")):
                file = phasedoc.file_name("notes", made["made_at"])
            path = write(tmp(self), file, text)
            with self.subTest(f"{seed} {name}"):
                mine, theirs = agree(self, path, label=f"seed {seed}: {name}")
                broke[name] = broke.get(name, 0) + bool(mine[0])
        self.assertGreaterEqual(sum(1 for n in broke.values() if n), 12, broke)          # the breaks are caught, not merely agreed on

    def test_text_edits_agree(self):
        for seed in range(START, START + min(COUNT, 100)):
            rng = random.Random(seed)
            text = phasedoc.make(generate(seed))
            above, block = text.split("```json phase-document/1")
            variants = {"a word": above.replace("## 4.", "## 4. (edited)"), "a table": above.replace("|---|", "|--|", 1),
                        "text after": text + "\nmore\n", "a bom": "﻿" + text,
                        "a second block": text + "\n```json phase-document/1\n{}\n```\n", "no block": above}
            for name, variant in variants.items():
                made = phasedoc.parse(text)[0]
                path = write(tmp(self), phasedoc.file_name("notes", made["made_at"]) if made["made_at"] else "doc.md", variant)
                with self.subTest(f"{seed} {name}"):
                    agree(self, path, label=f"seed {seed}: {name}")
            del rng


class Answers(unittest.TestCase):
    def test_a_beside_row_naming_an_answer_the_module_asked_for_is_accepted_by_both(self):
        """4.1 (A1): D9 records an answer obtained by asking as a `built_from` row of kind `answer` named `answer-<asked id>.json`; a `beside` row
        may name its hash. `phasedoc.check` used to refuse it ("never handed in") while the independent checker accepted it."""
        answer = "4" * 64
        item = phasedoc.new_item("NOTE-001", "note", "Find the route.", beside=[{"label": "Route", "text": "the log is on the intake host", "input": answer}])
        d = data(items=[item], proposed=[], gaps=[], read=[], for_a_person=[], built_from=[{"name": "answer-Q-1.json", "kind": "answer", "sha256": answer}],
                 asked=[{"id": "Q-1", "module": "path", "question": "Where is it?"}], answers=[{"asked": "Q-1", "input": answer}])
        path = write(tmp(self), "NOTES_20261208T100000Z.md", phasedoc.make(d, strict=False))
        for inputs in (None, []):
            with self.subTest(inputs):
                mine, theirs = agree(self, path, inputs)
                self.assertEqual((mine[0], theirs[0]), ([], []))
        wrong = write(tmp(self), "NOTES_20261208T100000Z.md", phasedoc.make({**d, "items": [phasedoc.new_item(
            "NOTE-001", "note", "Find the route.", beside=[{"label": "Route", "text": "x", "input": "5" * 64}])]}, strict=False))
        mine, theirs = agree(self, wrong, [])                    # a hash that no row of built_from holds is still refused by both
        self.assertTrue(mine[0] and theirs[0])


class Shipped(unittest.TestCase):
    def test_the_examples_with_and_without_their_inputs(self):
        one, two = EXAMPLES / "NOTES_20261208T090000Z.md", EXAMPLES / "NOTES_20261215T090000Z.md"
        self.assertEqual(agree(self, one)[1][0], [])
        self.assertEqual(agree(self, two)[1][0], [])
        self.assertEqual(agree(self, two, [EXAMPLES / "owner.txt", EXAMPLES / "proposals", EXAMPLES / "hub", EXAMPLES / "lessons", one])[1], ([], []))
        first = tmp(self)
        self.assertEqual(agree(self, one, story.write_cycle1(first))[1], ([], []))

    def test_the_reference_module_across_a_cycle_and_every_broken_variant(self):
        for brk in [None, *refmod.BREAKS]:
            with self.subTest(brk):
                work = tmp(self)
                inputs_ = [*story.write_cycle1(work / "in"), story.lessons_folder(work / "lessons")]          # E1: lessons and a person's accept
                out1, out2 = work / "one", work / "two"
                out1.mkdir()
                out2.mkdir()
                argv = [sys.executable, "-B", str(story.REFMOD), *(["--break", brk] if brk else [])]
                import subprocess
                run = lambda *a: subprocess.run([*argv, "phase", *map(str, a)], capture_output=True, timeout=120,
                                                env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
                if run(*inputs_, "--case", "C-1", "--made-at", story.T1, "--out", out1).returncode not in (0, 3):
                    continue
                first = out1 / phasedoc.file_name("notes", story.T1)
                if first.is_file():
                    agree(self, first, label=f"{brk}: cycle 1")
                    agree(self, first, inputs_, label=f"{brk}: cycle 1 with inputs")
                    if run(*inputs_, first, "--case", "C-1", "--made-at", story.T2, "--out", out2).returncode in (0, 3):
                        second = out2 / phasedoc.file_name("notes", story.T2)
                        if second.is_file():
                            agree(self, second, label=f"{brk}: cycle 2")
                            agree(self, second, [*inputs_, first], label=f"{brk}: cycle 2 with inputs")


class Attention(unittest.TestCase):
    def test_the_two_checkers_agree_on_an_attention_document_and_on_each_thing_broken_in_it(self):
        from . import test_revision_5_2 as t52
        fixes = t52.Fixes("test_h1_asks_is_one_of_two_words_only_with_for_and_is_in_the_hash_only_where_present")
        self.addCleanup(fixes.doCleanups)
        folder, inputs, lesson, doc, path, d = fixes.attention_run()
        paths = [*inputs, lesson]
        self.assertEqual(agree(self, path, paths)[1], ([], []))
        for name, fn in fixes.attention_breaks(doc, lesson).items():
            broken = write(tmp(self), path.name, phasedoc.render(phasedoc.seal(_changed(d, fn))))
            mine, theirs = agree(self, broken, paths, label=name)
            self.assertTrue(mine[0] and theirs[0], name)


def _changed(d, fn):
    d = copy.deepcopy(d)
    fn(d)
    return d


class Delegation(unittest.TestCase):
    """Revision 6: the rule `counts` (the spine) and the independent checker's own code (written from docs/revision-6.md) agree on every case of the
    table, through documents: the reference module reads each decision with the spine's rule; both checkers then judge its document, and the independent
    one reaches the same answer to `does this decision count` by its own code, or it would say the decision is read wrong."""

    def test_the_table_of_cases(self):
        for number, (name, vary, expect, fragment) in enumerate(dc.TABLE):
            with self.subTest(name):
                work = tmp(self)
                sc = dc.scene(work, vary)
                said = records.counts(sc["record"], dc.about_item(sc), dc.authority_of(sc) if sc["files"] else None)
                self.assertEqual(said[0], expect, said)
                self.assertIn(fragment, said[1])
                path, doc = dc.second(sc)
                row = next(r for r in doc["read"] if r["kind"] == "decision")
                self.assertEqual(row["effect"] == "counts-for-nothing", not expect, row)
                self.assertEqual("under" in row, expect and sc["record"]["by"].startswith("model:"), row)
                paths = [*sc["inputs"]]
                mine, theirs = agree(self, path, paths, label=name)
                self.assertEqual((mine[0], theirs[0]), ([], []), name)

    def test_both_checkers_refuse_a_document_that_applies_a_decision_that_does_not_count(self):
        """The module is made to count what the rule says does not (below the level, a restraint, a list no person issued): both checkers say so."""
        for name, vary in (("below", dc.v_below), ("never", dc.v_never), ("notaperson", dc.v_notaperson), ("nolist", dc.v_nolist),
                           ("level", dc.v_under_level)):
            with self.subTest(name):
                work = tmp(self)
                sc = dc.scene(work, vary)
                out = work / "wrong"
                out.mkdir()
                code, text, err = _run_broken(sc, out, name)
                self.assertIn(code, (0, 3), err)
                path = out / phasedoc.file_name("notes", dc.T2)
                mine, theirs = agree(self, path, [*sc["inputs"]], label=name)
                self.assertTrue(mine[0] and theirs[0], name)

    def test_both_checkers_refuse_a_document_that_reads_a_decision_that_counts_as_counting_for_nothing(self):
        work = tmp(self)
        sc = dc.scene(work)
        out = work / "wrong"
        out.mkdir()
        code, text, err = _run_broken(sc, out, "delegate")
        path = out / phasedoc.file_name("notes", dc.T2)
        mine, theirs = agree(self, path, [*sc["inputs"]], label="delegate-ignored")
        self.assertTrue(mine[0] and theirs[0])

    def test_both_checkers_know_the_read_row_under_the_list_in_also_and_the_records(self):
        work = tmp(self)
        sc = dc.scene(work)
        path, doc = dc.second(sc)
        row = next(r for r in doc["read"] if r["kind"] == "decision")
        self.assertEqual(row["under"], {"entry": "ACT-01", "level": "routine"})
        changes = [c for c in doc["changes"] if c["cause"].get("kind") == "decision"]
        self.assertTrue(changes and any(a.get("kind") == "record" and a.get("id") == "ACT-01" for c in changes for a in c["also"]))
        self.assertEqual(agree(self, path, sc["inputs"])[1], ([], []))
        for name, edit in (("no under", lambda d: [r.pop("under") for r in d["read"] if "under" in r]),
                           ("another entry", lambda d: [r.update(under={"entry": "ACT-09", "level": "routine"}) for r in d["read"] if "under" in r]),
                           ("another level", lambda d: [r.update(under={"entry": "ACT-01", "level": "raised"}) for r in d["read"] if "under" in r]),
                           ("no also", lambda d: [c.pop("also") for c in d["changes"] if c["cause"].get("kind") == "decision"])):
            with self.subTest(name):
                broken = write(tmp(self), path.name, phasedoc.render(phasedoc.seal(_changed(doc, edit))))
                mine, theirs = agree(self, broken, sc["inputs"], label=name)
                self.assertTrue(mine[0] and theirs[0], name)

    def test_the_records_of_revision_6_are_judged_alike(self):
        work = tmp(self)
        sc = dc.scene(work)
        for path in (sc["files"][0], sc["files"][1], sc["decision"]):
            self.assertEqual(lint.check_record(str(path), TABLE)[0], [])
            self.assertEqual(records.problems(records.read(path)[0]), [])
        bad = {"actions": [("no id", lambda r: r["action"][0].pop("id")), ("no checked_by", lambda r: r["action"][0].pop("checked_by")),
                           ("no levels", lambda r: r.pop("levels")), ("a level twice", lambda r: r.update(levels=["a", "a"])),
                           ("no issuer", lambda r: r.pop("issued_by"))],
               "levels": [("no level", lambda r: r.pop("level")), ("no time", lambda r: r.pop("made_at"))]}
        for key, rows in bad.items():
            base = copy.deepcopy(dc.LIST if key == "actions" else dc.LEVEL)
            for name, edit in rows:
                with self.subTest(name):
                    record = copy.deepcopy(base)
                    edit(record)
                    path = write(tmp(self), "r.json", record)
                    self.assertTrue(lint.check_record(str(path), TABLE)[0], name)
                    self.assertTrue(records.problems(record), name)


class Patch1(unittest.TestCase):
    """Revision 6 patch 1 (docs/revision-6.md, section 10): both checkers hold the same line on P3, P5 and P6."""

    def test_a_supersede_reads_the_items_of_the_document_it_supersedes_for_an_entry_with_about_kind(self):
        """The decision's lesson names an item that only the superseded document holds: an entry with `about_kind` must still fit (both checkers)."""
        work = tmp(self)
        sc = dc.scene(work, dc.v_concerns_a_superseded_item)
        out = work / "super"
        out.mkdir()
        code, text, err = dc.run_module([*sc["inputs"], "--supersede", "--made-at", dc.T2, "--out", out])
        self.assertIn(code, (0, 3), err)
        path = out / phasedoc.file_name("notes", dc.T2)
        doc = phasedoc.parse(path)[0]
        row = next(r for r in doc["read"] if r["kind"] == "decision")
        self.assertEqual(row["effect"], "applied", row)
        mine, theirs = agree(self, path, [*sc["inputs"]], label="supersede")
        self.assertEqual((mine[0], theirs[0]), ([], []))

    def test_the_page_names_each_other_row_by_its_id_once_and_the_gap_reads_as_two_sentences(self):
        """6.1, as corrected: the line a person reads is `Also about this item: <ID>: <text>` once per other row; the gap is `<text>. To close it: ...`."""
        work = tmp(self)
        lessons, first, second = dc.same_item_scene(work)
        text = second.read_text(encoding="utf-8")
        data = phasedoc.parse(second)[0]
        rows = [r for r in data["proposed"] if r["cause"]["kind"] == "lesson"]
        legend = next(i for i in data["items"] if i["id"] == dc.LEGEND_ID)
        line = next(l for l in text.splitlines() if l.startswith(dc.LEGEND_ID + ": "))
        for row in rows:
            self.assertEqual(line.count(f"Also about this item: {row['id']}: {row['text'][:30]}"), 1, line)
        self.assertEqual(line.count("Also about this item:"), len(rows))
        self.assertEqual(phasedoc.beside_line(legend).count("Also about this item: PRP"), 0)
        [gap] = [r for r in data["for_a_person"] if r["kind"] == "gap" and "and may not all be wanted" in r["text"]]
        self.assertIn("wanted. To close it: ", gap["text"])
        self.assertIn("wanted. To close it: ", text)
        self.assertEqual(agree(self, second, [lessons, first])[1], ([], []))

    def test_p3_the_also_about_this_item_rows_name_rows_of_this_document(self):
        work = tmp(self)
        lessons, first, second = dc.same_item_scene(work)
        data = phasedoc.parse(second)[0]
        legend = next(i for i in data["items"] if i["id"] == dc.LEGEND_ID)
        also = [b for b in legend["beside"] if b["label"] == "Also about this item"]
        self.assertEqual(sorted(b["id"] for b in also), sorted(r["id"] for r in data["proposed"] if r["cause"]["kind"] == "lesson"))
        self.assertTrue(all("input" not in b for b in also))
        gaps = [g for g in data["gaps"] if g["text"].endswith(" and may not all be wanted") and g["closes"] == "decide which of them is wanted; deciding one does not decide the other"]
        self.assertEqual([sorted(g["items"]) for g in gaps], [sorted(b["id"] for b in also)])
        self.assertEqual(agree(self, second, [lessons, first])[1], ([], []))

        def edit(change):
            def run(d):
                for i in d["items"]:
                    for b in i.get("beside", []):
                        if b["label"] == "Also about this item":
                            change(b)
                            return
            return run
        for name, fn in (("an input", edit(lambda b: b.update(input="1" * 64))), ("an id that is no row", edit(lambda b: b.update(id="NOTE-999"))),
                         ("no id", edit(lambda b: b.pop("id")))):
            with self.subTest(name):
                broken = write(tmp(self), second.name, phasedoc.render(phasedoc.seal(_changed(data, fn))))
                mine, theirs = agree(self, broken, [lessons, first], label=name)
                self.assertTrue(mine[0] and theirs[0], name)

    def test_p5_p6_a_reworded_reason_and_a_decision_not_whole_that_is_read_are_refused_by_both(self):
        for flag, vary in (("reason-reworded", dc.v_nolist), ("whole-ignored", dc.v_hash_not_a_hash)):
            with self.subTest(flag):
                work = tmp(self)
                sc = dc.scene(work, vary)
                out = work / "wrong"
                out.mkdir()
                import subprocess
                done = subprocess.run([*dc.REFMOD, "--break", flag, "phase", *map(str, sc["inputs"]), "--case", "C-0001", "--made-at", dc.T2, "--out", str(out)],
                                      capture_output=True, timeout=120)
                self.assertIn(done.returncode, (0, 3), done.stderr.decode())
                mine, theirs = agree(self, out / phasedoc.file_name("notes", dc.T2), [*sc["inputs"]], label=flag)
                self.assertTrue(mine[0] and theirs[0], flag)

    def test_p6_a_decision_not_whole_is_unused_with_fault_true_and_has_no_read_row(self):
        work = tmp(self)
        sc = dc.scene(work, dc.v_hash_not_a_hash)
        path, doc = dc.second(sc)
        self.assertEqual([r for r in doc["read"] if r["kind"] == "decision"], [])
        self.assertTrue(any(u["name"] == "decision.json" and u["fault"] is True for u in doc["unused"]))
        self.assertEqual(agree(self, path, sc["inputs"])[1], ([], []))


def _run_broken(sc, out, name):
    """The reference module broken on purpose, handed the whole scene."""
    flag = {"below": "level-ignored", "never": "restraint-ignored", "notaperson": "list-ignored", "nolist": "list-ignored", "level": "level-ignored",
            "delegate": "delegate-ignored"}[name]
    import subprocess
    done = subprocess.run([*dc.REFMOD, "--break", flag, "phase", *map(str, sc["inputs"]), "--case", "C-0001", "--made-at", dc.T2, "--out", str(out)],
                          capture_output=True, timeout=120)
    return done.returncode, done.stdout.decode(), done.stderr.decode()


class Patch2(unittest.TestCase):
    """Q1 (docs/revision-6.md, section 11): the document's own `made_at` is never blanked by a short `beside` text."""

    def judged(self, beside, item_text="Find the route."):
        item = phasedoc.new_item("NOTE-001", "note", item_text, beside=[{"label": f"Route {n}", "text": t, "input": "4" * 64} for n, t in enumerate(beside)])
        d = data(items=[item], proposed=[], gaps=[], read=[], for_a_person=[], built_from=[{"name": "answer-Q-1.json", "kind": "answer", "sha256": "4" * 64}],
                 asked=[{"id": "Q-1", "module": "path", "question": "Where is it?"}], answers=[{"asked": "Q-1", "input": "4" * 64}])
        path = write(tmp(self), "NOTES_20261208T100000Z.md", phasedoc.make(d, strict=False))
        mine, theirs = agree(self, path, [], label=str(beside))
        return mine[0], theirs[0]

    def test_q1_a_bare_number_in_a_beside_text_is_legal_for_both(self):
        for beside in (["1"], ["2"], ["10"], ["0"], ["1", "2", "10", "0"]):
            with self.subTest(beside):
                self.assertEqual(self.judged(beside), ([], []))

    def test_q1_a_real_stray_clock_time_elsewhere_is_still_found_by_both(self):
        mine, theirs = self.judged(["1", "2", "10", "0"], "Look again at 7:35:46 today.")
        self.assertTrue(mine and theirs)

    def test_q1_a_beside_text_that_holds_a_clock_time_stays_set_aside(self):
        self.assertEqual(self.judged(["the run began at 7:35:46"]), ([], []))
        self.assertEqual(self.judged(["the run began at 7:35:46", "1", "10"]), ([], []))


class Fuzzed(unittest.TestCase):
    def test_a_mutated_document_gets_the_same_answer_from_both_or_a_note(self):
        from .test_fuzz import mutate
        base = [(EXAMPLES / "NOTES_20261215T090000Z.md").read_text(encoding="utf-8"), (EXAMPLES / "NOTES_20261208T090000Z.md").read_text(encoding="utf-8")]
        rounds = min(int(os.environ.get("HUB_FUZZ", "10000")), 400)
        folder = tmp(self)
        for seed in range(rounds):
            rng = random.Random(seed)
            text = mutate(rng, rng.choice(base))
            path = write(folder, "NOTES_20261215T090000Z.md", text.encode("utf-8", "replace"))
            with self.subTest(seed):
                agree(self, path, label=f"fuzz seed {seed}")


if __name__ == "__main__":
    unittest.main()

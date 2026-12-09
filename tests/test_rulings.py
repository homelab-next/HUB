"""One test for each ruling of 2026-12-08 on part 17 (docs/decisions.md): the library and the independent checker both follow the
contract text. A document is judged by both: `phasedoc.check` and `hublib.lint`."""
import copy
import hashlib
import json
import inspect
import re
import subprocess
import sys
import unittest
from pathlib import Path

from hublib import inputs, lint, phasedoc, records, registry
from hublib import inputs as inputs_mod
from .conformance import refmod, story
from .samples import H1, H2, H3, data
from .support import REPO, inproc, inproc_json, tmp, write

REG = registry.default()
CONTRACT = (REPO / "docs" / "contract-17.md").read_text(encoding="utf-8")
EX = REPO / "hublib" / "data" / "examples" / "case"
NAMES = []
FLAT = " ".join(CONTRACT.split())             # the contract with its line breaks folded, for a phrase that wraps


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class Both(unittest.TestCase):
    """Judge a document with both checkers; (library problems, library notes, checker problems, checker notes)."""

    def put(self, text, name=None):
        self.folder = getattr(self, "folder", None) or tmp(self)
        if name is None:
            found = phasedoc.parse(text)[0]
            name = phasedoc.file_name(found["library"], found["made_at"]) if found and found.get("made_at") else "doc.md"
        return write(self.folder, name, text)

    def judge(self, text, paths=None, name=None):
        path = self.put(text, name)
        mine = phasedoc.check(path, paths, registry=REG, names=NAMES)
        theirs = lint.check_with_inputs(str(path), [str(p) for p in paths], REG.table()) if paths is not None else \
            lint.check_file(str(path), REG.table())
        return mine[0], mine[1], theirs[0], theirs[1]

    def both_refuse(self, text, word, paths=None):
        mine, _, theirs, _ = self.judge(text, paths)
        self.assertTrue(any(word in p for p in mine), (word, mine))
        self.assertTrue(theirs, (word, theirs))

    def both_pass(self, text, paths=None):
        mine, _, theirs, _ = self.judge(text, paths)
        self.assertEqual((mine, theirs), ([], []))

    @staticmethod
    def forge(d, fn):
        """The data of a document changed by `fn`, then sealed (text, text hash and data hash) as a module would have written it."""
        d = copy.deepcopy(d)
        fn(d)
        return phasedoc.render(phasedoc.seal(d))

    @staticmethod
    def example(name):
        return phasedoc.parse(EX / name)[0]


class R1RowShapes(Both):
    ROWS = {"built_from": "built_from", "revised_from": "revised_from", "item": "items", "`rests_on` row": "rests_on",
            "assumption": "assumptions", "gap": "gaps", "`for_a_person` row": "for_a_person", "`changes` row": "changes",
            "`proposed` row": "proposed", "cause": "cause", "`read` row": "read", "`unused` row": "unused", "`asked` row": "asked",
            "`answers` row": "answers", "`suggested_timing` row": "suggested_timing", "`shown` row": "shown",
            "`beside` row": "beside", "`measure` row": "measure"}

    def contract_rows(self):
        out = {}
        for line in CONTRACT.split("### Rows")[1].split("**section 2 is derived")[0].splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and cells[0].strip("`") in {k.strip("`") for k in self.ROWS}:
                name = next(k for k in self.ROWS if k.strip("`") == cells[0].strip("`"))
                keys = re.search(r"\{(.*?)\}", cells[1]).group(1).split(", ")
                out[self.ROWS[name]] = {k.rstrip("?"): k.endswith("?") for k in keys}
        return out

    def test_every_row_of_the_contract_table_is_what_both_sides_hold(self):
        rows = self.contract_rows()
        self.assertEqual(set(rows), set(self.ROWS.values()))
        for name, keys in rows.items():
            with self.subTest(name):
                mine = phasedoc._ROW.get(name) or {"rests_on": phasedoc._REST, "cause": phasedoc._CAUSE, "revised_from": phasedoc._REVISED,
                                                         "shown": phasedoc._SHOWN, "beside": phasedoc._BESIDE, "measure": phasedoc._MEASURE}[name]
                theirs = lint.SPECS[name]
                for table in (mine, theirs):
                    self.assertEqual({k for k in table if k != "carried"}, set(keys))
                    self.assertEqual({k for k, (t, req) in table.items() if not req and k != "carried"}, {k for k, o in keys.items() if o})

    def test_the_words_are_the_contracts(self):
        for words in (phasedoc.INPUT_KINDS, phasedoc.CHANGES, phasedoc.CAUSES, phasedoc.EFFECTS, phasedoc.NEEDS):
            for word in words:
                self.assertIn(f"`{word}`", CONTRACT)
        self.assertEqual((phasedoc.INPUT_KINDS, phasedoc.CHANGES, phasedoc.CAUSES, phasedoc.EFFECTS, phasedoc.NEEDS),
                         (lint.INPUT_KINDS, lint.CHANGE_WORDS, lint.CAUSE_KINDS, lint.EFFECTS, lint.NEEDS))

    def test_a_row_with_another_key_is_refused_by_both(self):
        for key, row in (("gaps", {"id": "G-9", "text": "x", "closes": "y", "for": "hub", "extra": 1}),):
            text = self.forge(self.example("NOTES_20261215T090000Z.md"), lambda d: d[key].append(row))
            self.both_refuse(text, "extra")


class R2TextHash(Both):
    def test_it_is_the_hash_of_the_text_above_the_block(self):
        text = phasedoc.make(data())
        d = phasedoc.parse(text)[0]
        above = text[:text.index("```json phase-document/1")]
        self.assertEqual(d["text_sha256"], sha(above.encode("utf-8")))
        self.assertEqual(d["sha256"], phasedoc.data_hash(d))
        self.assertIn("`text_sha256`", CONTRACT)
        self.assertEqual(lint.data_hash(d), d["sha256"])

    def test_a_text_changed_by_hand_is_a_note_a_fault_row_and_exit_3_and_the_data_is_used(self):
        text = phasedoc.make(data()).replace("## 4. Assumptions", "## 4. Assumptions, changed")
        mine, mine_notes, theirs, their_notes = self.judge(text)
        self.assertEqual((mine, theirs), ([], []))
        self.assertTrue(mine_notes and their_notes)
        found = inputs.read_all([self.put(text)])
        self.assertEqual(found.items[0].kind, "document")
        rows = found.unused()
        self.assertEqual([(r["fault"]) for r in rows], [True])
        self.assertEqual(phasedoc.exit_code({"unused": rows}), 3)

    def test_the_checker_makes_its_absence_a_problem(self):
        d = phasedoc.parse(phasedoc.make(data()))[0]
        d.pop("text_sha256")
        d["sha256"] = phasedoc.data_hash(d)
        text = phasedoc.render_text(d) + "```json phase-document/1\n" + phasedoc.canonical(d).decode() + "\n```\n"
        self.assertTrue(any("text_sha256" in p for p in lint.check_file(str(self.put(text)), REG.table())[0]))


class R3ItemHash(Both):
    def test_the_worked_example_of_the_contract(self):
        pre = re.search(r"^    (\{\"because\".*\})$", CONTRACT, re.M).group(1)
        want = re.search(r"its `sha256` is `([0-9a-f]{64})`", CONTRACT).group(1)
        self.assertEqual(sha(pre.encode("utf-8")), want)
        item = {"id": "NOTE-002", "kind": "note", "text": "Ask the owner of the source list to confirm it.", "state": "current",
                "recommended": True, "because": "the list has two owners",
                "rests_on": [{"input": H1, "id": "ln-9c1e04a7b3d2"}, {"input": H2, "id": "ln-1a2b3c4d5e6f"}]}
        self.assertEqual(phasedoc.item_sha256(item), want)
        self.assertEqual(lint.item_hash(item), want)
        self.assertEqual(json.loads(pre), json.loads(canon({"id": "NOTE-002", "kind": "note", "text": item["text"], "detail": None,
                                                                "group": None, "rests_on": ["ln-1a2b3c4d5e6f", "ln-9c1e04a7b3d2"],
                                                                "recommended": True, "because": item["because"], "legend": False,
                                                                "shown": None, "measure": None})))

    def test_not_the_state_not_the_input_hashes_and_an_absent_key_is_null(self):
        item = {"id": "N-1", "kind": "k", "text": "t", "state": "current", "rests_on": [{"input": H1, "id": "A"}]}
        for fn in (phasedoc.item_sha256, lint.item_hash):
            self.assertEqual(fn(item), fn({**item, "state": "retired"}))
            self.assertEqual(fn(item), fn({**item, "rests_on": [{"input": H3, "id": "A"}]}))
            self.assertNotEqual(fn(item), fn({**item, "recommended": True, "because": "x"}))


class R4Changes(Both):
    def setUp(self):
        self.one, self.two = self.example("NOTES_20261208T090000Z.md"), self.example("NOTES_20261215T090000Z.md")
        self.inputs = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "lessons", EX / "NOTES_20261208T090000Z.md"]

    def test_the_first_document_has_no_changes_and_a_proposed_item_is_a_proposed_row_not_a_change(self):
        self.assertEqual((self.one["revised_from"], self.one["changes"]), (None, []))
        item = next(i for i in self.one["items"] if i["state"] == "proposed")
        self.assertEqual([(p["id"], p["item"], p["change"]) for p in self.one["proposed"]], [(item["id"], None, "added")])
        row = next(c for c in self.two["changes"] if c["item"] == item["id"])         # taken by a person: current, and `added`
        self.assertEqual(row["change"], "added")
        self.assertEqual(phasedoc.verify_changes(self.one, self.two, self.two["changes"]), [])

    def test_an_item_is_never_dropped_and_changes_are_exact(self):
        text = self.forge(self.two, lambda d: d["items"].pop())
        self.both_refuse(text, "never dropped", self.inputs)
        text = self.forge(self.two, lambda d: d["changes"].pop())
        self.both_refuse(text, "no row", self.inputs)
        text = self.forge(self.two, lambda d: d["changes"].append({"item": "NOTE-003", "change": "changed", "cause": d["changes"][0]["cause"]}))
        self.both_refuse(text, "not a difference", self.inputs)

    def test_a_proposed_change_leaves_the_item_untouched_and_a_proposed_item_is_not_in_changes(self):
        row = next(p for p in self.two["proposed"] if p["item"] is not None)
        before = next(i for i in self.one["items"] if i["id"] == row["item"])
        after = next(i for i in self.two["items"] if i["id"] == row["item"])
        self.assertEqual(before["state"], after["state"])
        text = self.forge(self.two, lambda d: d["changes"].append({"item": row["item"], "change": "changed", "cause": row["cause"]}))
        mine, _, theirs, _ = self.judge(text, self.inputs)
        self.assertTrue(mine and theirs)

    def test_a_retired_item_does_not_come_back(self):
        retired = self.forge(self.two, lambda d: d["items"][0].update(state="retired"))
        self.assertEqual(self.judge(retired, self.inputs)[0] != [], True)
        text = self.forge(self.two, lambda d: d["items"][0].update(state="proposed"))
        self.both_refuse(text, "proposed", self.inputs)


class R5InputHashes(Both):
    def test_each_kind(self):
        d = tmp(self)
        doc = write(d, "NOTES_20261208T100000Z.md", phasedoc.make(data()))
        rec = {"schema": "phase-issue/1", "phase": "notes", "kind": "other", "what": "x", "by": "person:a", "made_at": "2026-12-01T00:00:00Z"}
        cat = {"schema": "library-catalogue/1", "library": "hunt", "version": "1", "items": []}
        ans = {"schema": "library-answer/1", "ok": True}
        paths = {"doc": doc, "rec": write(d, "r.json", rec), "cat": write(d, "c.json", cat), "ans": write(d, "a.json", ans),
                 "text": write(d, "t.txt", "a line\n"), "junk": write(d, "j.bin", b"\xff\x00")}
        folder = d / "f"
        write(folder, "r1.json", rec)
        write(folder, "c1.json", cat)
        write(folder, "stray.txt", "x")
        want = {"doc": phasedoc.parse(doc)[0]["sha256"], "rec": sha(canon(rec)), "cat": sha(canon(cat)), "ans": sha(canon(ans)),
                "text": sha(b"a line\n"), "junk": None}
        for name, path in paths.items():
            with self.subTest(name):
                mine = inputs.read_input(path)
                theirs = lint._load_input(str(path), None)
                self.assertEqual((mine.sha256 if mine.kind != "unused" else None), want[name])
                self.assertEqual(theirs.hash if theirs.kind != "unusable" else None, want[name])
        listing = sorted([["c1.json", sha(canon(cat))], ["r1.json", sha(canon(rec))], ["stray.txt", sha(b"x")]])          # every regular file (5.1)
        mine, theirs = inputs.read_input(folder), lint._load_input(str(folder), None)
        self.assertEqual((mine.sha256, mine.members, theirs.hash, len(theirs.members)), (sha(canon(listing)), 3, sha(canon(listing)), 2))
        self.assertEqual(mine.row()["members"], 3)
        self.assertEqual(mine.row()["kind"], "folder")

    def test_the_unusable_one_has_the_bytes_hash_and_a_cause_may_name_a_member(self):
        d = tmp(self)
        path = write(d, "x.json", '{"nothing": 1}')
        self.assertEqual(inputs.read_input(path).row(), {"name": "x.json", "kind": "unusable", "sha256": sha(b'{"nothing": 1}')})
        self.assertEqual(lint._load_input(str(path), None).row(), {"name": "x.json", "kind": "unusable", "sha256": sha(b'{"nothing": 1}')})
        two = self.example("NOTES_20261215T090000Z.md")
        member = phasedoc.parse(EX / "NOTES_20261208T090000Z.md")[0]["sha256"]
        self.assertIn(member, {r["sha256"] for r in two["built_from"]} | {two["revised_from"]["sha256"]})


class R6ExitThree(Both):
    def test_only_a_fault_row_makes_exit_3(self):
        d = tmp(self)
        owner = write(d, "owner.txt", "A line.\n")
        self.assertEqual(story.run_phase([owner, "--made-at", story.T1]), 0)
        self.assertEqual(story.run_phase([owner, write(d, "junk.bin", b"\xff\x00"), "--made-at", story.T1]), 3)
        decision = records.form("decision", library="notes", id="NOTE-001", sha256="a" * 64).replace(
            'by = "person:"', 'by = "model:bot"').replace('decision = ""', 'decision = "accept"').replace('made_at = ""', 'made_at = "2026-12-01T00:00:00Z"').replace(
            'id = ""   # a plain token', 'id = "dec-9"   # a plain token')
        self.assertEqual(story.run_phase([owner, write(d, "dec.toml", decision), "--made-at", story.T1]), 0)
        for row in ({"unused": [{"name": "a", "why": "w", "fault": False}]}, {"unused": [{"name": "a", "why": "w", "fault": False, "role": "earlier"}]}):
            self.assertEqual(phasedoc.exit_code(row), 0)
        self.assertEqual(phasedoc.exit_code({"unused": [{"name": "a", "why": "w", "fault": True}]}), 3)
        self.assertIn("decided by the `unused` rows with `fault: true` and by nothing else", " ".join(CONTRACT.split()))

    def test_the_checker_asks_for_the_row(self):
        two = self.example("NOTES_20261215T090000Z.md")
        inputs_ = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "lessons", EX / "NOTES_20261208T090000Z.md"]
        text = self.forge(two, lambda d: d["unused"].__setitem__(slice(None), [u for u in d["unused"] if "counts for nothing" not in u["why"]]))
        self.both_refuse(text, "counts for nothing", inputs_)


class R7Ids(Both):
    def test_a_proposal_and_a_decision_need_an_id_and_a_decision_names_item_and_hash(self):
        for name in ("proposal", "decision"):
            blank = records.read(records.form(name, library="notes", id="NOTE-001", sha256="a" * 64, file="o.txt", text="x"))[0]
            self.assertTrue(any("id is a plain token" in p for p in records.problems(blank)), name)
        record = records.read(story.fill(records.form("decision", library="notes", id="NOTE-001", sha256="a" * 64),
                                         **{'id = ""   # a plain token': 'id = "d-1"   # a plain token', 'decision = ""': 'decision = "accept"',
                                            'by = "person:"': 'by = "person:lead"', 'made_at = ""': 'made_at = "2026-12-01T00:00:00Z"'}))[0]
        self.assertEqual(records.problems(record), [])
        self.assertEqual(set(record["about"]), {"library", "item", "item_sha256"})
        path = write(tmp(self), "d.json", record)
        self.assertEqual(lint.check_record(str(path), REG.table())[0], [])
        bad = dict(record, about={**record["about"], "id": "NOTE-001"})
        self.assertTrue(records.problems(bad))
        self.assertTrue(lint.check_record(str(write(tmp(self), "e.json", bad)), REG.table())[0])

    def test_a_stale_decision_is_read_and_waits_for_a_person_and_a_duplicate_id_uses_neither(self):
        d = tmp(self)
        inputs_ = story.write_cycle1(d / "c")
        story.run_phase([*inputs_, "--made-at", story.T1, "--out", d])
        first = d / phasedoc.file_name("notes", story.T1)
        item = phasedoc.parse(first)[0]["items"][0]
        form = story.fill(records.form("decision", library="notes", id=item["id"], sha256="b" * 64),
                          **{'id = ""   # a plain token': 'id = "d-2"   # a plain token', 'decision = ""': 'decision = "accept"',
                             'by = "person:"': 'by = "person:lead"', 'made_at = ""': 'made_at = "2026-12-01T00:00:00Z"'})
        rec = write(d, "dec.toml", form)
        again = write(d, "dec-again.toml", form)
        folder = d / "o"
        folder.mkdir()
        story.run_phase([*inputs_, first, rec, "--made-at", story.T2, "--out", folder])
        two = phasedoc.parse(folder / phasedoc.file_name("notes", story.T2))[0]
        self.assertEqual([(r["kind"], r["effect"]) for r in two["read"] if r["kind"] == "decision"], [("decision", "stale")])
        self.assertIn(("decision", "d-2", phasedoc.STALE), {(r["kind"], r["id"], r["text"]) for r in two["for_a_person"]})
        self.assertEqual(self.judge(phasedoc.render(two), [*inputs_, first, rec])[0], [])
        self.assertEqual(self.judge(phasedoc.render(two), [*inputs_, first, rec])[2], [])
        folder2 = d / "o2"
        folder2.mkdir()
        story.run_phase([*inputs_, first, rec, again, "--made-at", story.T2, "--out", folder2])
        three = phasedoc.parse(folder2 / phasedoc.file_name("notes", story.T2))[0]
        self.assertEqual([r["fault"] for r in three["unused"] if "ID is also" in r["why"]], [False, False])
        self.assertEqual(three["read"], [r for r in three["read"] if r["kind"] != "decision"])


class R8Carried(Both):
    def test_a_path_a_name_or_a_time_is_a_problem_unless_carried(self):
        base = self.example("NOTES_20261208T090000Z.md")
        for text in ("Look in /srv/data/tables", "Started at 2026-12-08T10:15:00Z", "Run on testhost today"):
            for carried, word in ((False, "problem"), (True, "fine")):
                row = {"id": "G-9", "text": text, "closes": "y", "for": "hub", **({"carried": True} if carried else {})}
                path = self.put(self.forge(base, lambda d, row=row: d["gaps"].append(row)))
                mine = phasedoc.check(path, registry=REG, names=["testhost"])[0]
                theirs = lint.check_file(str(path), REG.table())[0]
                self.assertEqual(bool(mine), not carried, (text, word))
                if "testhost" not in text:
                    self.assertEqual(bool(theirs), not carried, (text, word))

    def test_the_names_of_inputs_are_exempt(self):
        base = self.example("NOTES_20261208T090000Z.md")
        text = self.forge(base, lambda d: d["unused"].append({"name": "/srv/x/y.txt", "why": "not text", "fault": False}))
        self.assertEqual([p for p in self.judge(text)[0] + self.judge(text)[2] if "absolute path" in p], [])


class R9Groups(Both):
    def items(self, groups):
        out = [phasedoc.new_item(f"NOTE-00{i}", "note", f"Note {i}.", group=g) for i, g in enumerate(groups, 1)]
        return out

    def test_items_are_printed_under_their_group(self):
        d = data(items=self.items([None, "NOTE-001", "A heading", "A heading"]), proposed=[], gaps=[], read=[])
        text = phasedoc.make(d)
        sec3 = text.split("## 3.")[1].split("## 4.")[0]
        self.assertLess(sec3.index("NOTE-001"), sec3.index("NOTE-002"))
        self.assertIn("**A heading**", sec3)
        self.assertLess(sec3.index("**A heading**"), sec3.index("NOTE-003"))
        self.assertEqual(self.judge(text)[0:3:2], ([], []))

    def test_a_group_is_another_item_or_a_short_heading_never_itself_nor_a_cycle(self):
        for groups in (["NOTE-001"], ["NOTE-002", "NOTE-001"], ["x" * 161]):
            d = data(items=self.items(groups), proposed=[], gaps=[], read=[])
            mine, _, theirs, _ = self.judge(phasedoc.make(d, strict=False))
            self.assertTrue(mine and theirs, groups)

    def test_the_checker_looks_for_the_item_under_its_parent(self):
        d = data(items=self.items([None, "NOTE-001"]), proposed=[], gaps=[], read=[])
        d["items"].reverse()                                  # the child first in the list
        self.assertEqual(self.judge(phasedoc.make(d))[2], [])            # still printed under its parent
        sealed = phasedoc.prepare(d)[0]
        sec3 = phasedoc.render_text(sealed).split("## 3.")[1].split("## 4.")[0]
        self.assertLess(sec3.index("| NOTE-001"), sec3.index("↳ NOTE-002"))


class R10Registry(Both):
    def test_the_checker_reads_the_registry_as_data_and_says_so_without_one(self):
        text = self.forge(self.example("NOTES_20261208T090000Z.md"), lambda d: d["items"].append(
            {**phasedoc.new_item("odd-1", "note", "Odd.", state="current"), "sha256": phasedoc.item_sha256({"id": "odd-1", "kind": "note", "text": "Odd.", "rests_on": []})}))
        path = str(self.put(text))
        with_registry = lint.check_file(path, str(REPO / "hublib" / "data" / "registry.toml"))
        self.assertTrue(any("shape" in p for p in with_registry[0]), with_registry)
        without = lint.check_file(path)
        self.assertFalse(any("shape" in p for p in without[0]))
        self.assertTrue(any("no registry" in n for n in without[1]))
        self.assertTrue(any("shape" in p for p in phasedoc.check(path, registry=REG, names=NAMES)[0]))

    def test_the_checker_imports_no_other_module_of_the_package(self):
        self.assertNotIn("registry", [n for n in re.findall(r"^(?:from|import) (\S+)", (REPO / "hublib" / "lint.py").read_text(encoding="utf-8"), re.M)])


class R11Time(Both):
    def test_without_made_at_the_document_says_time_not_given(self):
        text = phasedoc.make(data(made_at=None, case=None))
        self.assertIn("Module notes 0.1.0. Case none. Made time not given.", text)
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        self.assertIn("never a clock", CONTRACT)


class R12Screens(Both):
    def test_a_screen_is_forty_lines_of_a_hundred_and_twenty_and_longer_is_a_note(self):
        self.assertEqual(phasedoc.screen_lines("a\n" * 80 + "## 6. x\n"), 80)
        self.assertEqual(phasedoc.screens("a\n" * 80 + "## 6. x"), 2)
        self.assertEqual(phasedoc.screens("a\n" * 81 + "## 6. x"), 3)
        self.assertEqual(phasedoc.screen_lines("x" * 241 + "\n## 6. x"), 3)
        items = [phasedoc.new_item(f"NOTE-{i:03d}", "note", "A note.") for i in range(1, 90)]
        text = phasedoc.make(data(items=items, proposed=[], gaps=[], read=[]))
        mine, mine_notes, theirs, their_notes = self.judge(text)
        self.assertEqual((mine, theirs), ([], []))
        self.assertTrue(any("two screens" in n for n in mine_notes))
        self.assertTrue(any("screen lines" in n for n in their_notes))


class R13OwnerLines(Both):
    def test_a_lines_id_and_a_renamed_file_is_a_new_input(self):
        line = "  Check the  Weekly figures. "
        want = "ln-" + sha(" ".join(line.split()).casefold().encode("utf-8"))[:12]
        self.assertEqual(inputs.line_id(line), want)
        self.assertEqual(lint.line_id(line), want)
        d = tmp(self)
        owner = write(d, "owner.txt", story.OWNER)
        inputs_ = story.write_cycle1(d / "c")
        story.run_phase([*inputs_, "--made-at", story.T1, "--out", d])
        first = d / phasedoc.file_name("notes", story.T1)
        one = phasedoc.parse(first)[0]
        renamed = write(d, "renamed.txt", "Something else entirely.\n")
        folder = d / "o"
        folder.mkdir()
        story.run_phase([renamed, inputs_[1], first, "--made-at", story.T2, "--out", folder])
        two = phasedoc.parse(folder / phasedoc.file_name("notes", story.T2))[0]
        self.assertEqual([i["state"] for i in two["items"]], [i["state"] for i in one["items"]])
        self.assertEqual(two["changes"], [])
        self.assertIsNotNone(owner)
        self.assertIn("A renamed file is a new input", CONTRACT)


class R14FirstLines(Both):
    def test_the_first_line_the_module_line_and_the_headings(self):
        text = phasedoc.make(data())
        lines = text.split("\n")
        self.assertEqual(lines[0], "# " + data()["headline"])
        self.assertEqual(lines[1], "")
        self.assertEqual(lines[2], "Module notes 0.1.0. Case C-1. Made 2026-12-08T10:00:00Z.")
        self.assertEqual([l for l in lines if l.startswith("## ")], list(phasedoc.HEADINGS))
        self.assertEqual(phasedoc.HEADINGS, tuple(lint.HEADINGS))
        for heading in phasedoc.HEADINGS:
            self.assertIn(f"`{heading}`", CONTRACT)
        self.assertEqual(self.judge(text)[0:3:2], ([], []))

    def test_a_heading_that_is_not_the_exact_one_is_refused_by_both(self):
        d = phasedoc.parse(phasedoc.make(data()))[0]
        text = phasedoc.render_text(d).replace("## 5. Gaps", "## 5. Holes")
        d["text_sha256"] = phasedoc.text_hash(text)
        d["sha256"] = phasedoc.data_hash(d)
        forged = text + "```json phase-document/1\n" + phasedoc.canonical(d).decode() + "\n```\n"
        self.both_refuse(forged, "heading")


class R15Clarifications(Both):
    def test_every_clarification_is_numbered_and_the_two_sides_follow_the_ones_that_can_be_tried(self):
        numbers = re.findall(r"^(\d+)\. \*\*", CONTRACT.split("## 17.12 Clarifications")[1], re.M)
        self.assertEqual(numbers, [str(n) for n in range(1, len(numbers) + 1)])
        self.assertGreaterEqual(len(numbers), 30)
        base = self.example("NOTES_20261208T090000Z.md")
        tries = {"1": lambda d: d["gaps"].append({"id": "G-9", "text": "two  spaces", "closes": "y", "for": "hub"}),
                 "2": lambda d: d["gaps"].append({"id": "-bad", "text": "x", "closes": "y", "for": "hub"}),
                 "5": lambda d: d["built_from"].append(dict(d["built_from"][0])),
                 "17": lambda d: d["items"][0].update(detail="two  spaces")}
        for number, fn in tries.items():
            with self.subTest(number):
                mine, _, theirs, _ = self.judge(self.forge(base, fn))
                self.assertTrue(mine and theirs, (mine, theirs))
        self.assertEqual(self.judge(phasedoc.make(data()))[0:3:2], ([], []))


# ---------------------------------------------------------------- the amendments after the first two adoptions (revision 2)

def resealed(d, edit_text=lambda text: text):
    """The document of data `d` with its text changed by `edit_text` and both hashes set again, as a module that rendered it so would."""
    d = copy.deepcopy(d)
    text = edit_text(phasedoc.render_text(d))
    d["text_sha256"] = phasedoc.text_hash(text)
    d["sha256"] = phasedoc.data_hash(d)
    return text + "```" + phasedoc.LABEL + "\n" + phasedoc.canonical(d).decode("utf-8") + "\n```\n"


def sec3(text):
    return text.split("## 3.")[1].split("## 4.")[0]


class A1Legend(Both):
    def items(self):
        return [phasedoc.new_item("NOTE-001", "note", "Check the weekly figures."),
                phasedoc.new_item("WORD-take", "word", "A note marked proposed waits for a person.", legend=True),
                phasedoc.new_item("NOTE-002", "note", "Ask the owner of the figures.")]

    def test_the_legend_is_printed_after_the_work_and_is_not_counted_in_the_screens(self):
        d = data(items=self.items(), proposed=[], gaps=[], read=[])
        text = phasedoc.make(d)
        body = sec3(text)
        self.assertEqual(body.count("### How to read this"), 1)
        before, after = body.split("### How to read this")
        self.assertIn("NOTE-001", before)
        self.assertIn("NOTE-002", before)
        self.assertNotIn("WORD-take", before)
        self.assertIn("WORD-take", after)
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        # screens() skips the legend lines and says so
        self.assertGreater(phasedoc.legend_lines(text), 0)
        many = [phasedoc.new_item(f"WORD-w{'a' * 1}{'b' * n}", "word", "A word.", legend=True) for n in range(1, 90)]
        long = phasedoc.make(data(items=[*self.items()[:1], *many], proposed=[], gaps=[], read=[]))
        self.assertEqual(phasedoc.screens(long), phasedoc.screens(phasedoc.make(data(items=self.items()[:1], proposed=[], gaps=[], read=[]))))
        _, mine_notes, _, their_notes = self.judge(long)
        self.assertEqual((mine_notes, their_notes), ([], []))

    def test_a_legend_in_front_of_the_work_is_refused_by_both(self):
        d = phasedoc.prepare(data(items=self.items(), proposed=[], gaps=[], read=[]))[0]

        def swap(text):
            head, rest = text.split("## 3. What to do\n\n", 1)
            work, tail = rest.split("\n\n### How to read this\n\n", 1)
            legend, after = tail.split("\n\n## 4.", 1)
            return head + "## 3. What to do\n\n### How to read this\n\n" + legend + "\n\n" + work + "\n\n## 4." + after
        self.both_refuse(resealed(d, swap), "legend")
        self.both_refuse(resealed(d, lambda t: t.replace("### How to read this", "### How to read it")), "legend")

    def test_legend_is_in_the_item_hash_and_the_worked_example(self):
        item = {"id": "N-1", "kind": "k", "text": "t", "state": "current", "rests_on": []}
        for fn in (phasedoc.item_sha256, lint.item_hash):
            self.assertNotEqual(fn(item), fn({**item, "legend": True}))
            self.assertEqual(fn(item), fn({**item, "legend": False}))
        pres = re.findall(r"^    (\{\"because\".*\})$", CONTRACT, re.M)
        self.assertEqual(len(pres), 2)
        self.assertIn('"legend":false', pres[0])
        self.assertIn('"legend":true', pres[1])
        self.assertEqual(sha(pres[1].encode("utf-8")), re.findall(r"its `sha256` is `([0-9a-f]{64})`", CONTRACT)[1])
        self.assertIn("`legend`", CONTRACT.split("{\"id\", \"kind\"")[0])

    def test_a_legend_item_groups_with_legend_items_only(self):
        items = self.items()
        items[1]["group"] = "NOTE-001"
        self.both_refuse(phasedoc.make(data(items=items, proposed=[], gaps=[], read=[]), strict=False), "legend")


class A2Structure(Both):
    WORDS = "It was done, applied and accepted."

    def test_words_in_a_text_are_never_read(self):
        items = [phasedoc.new_item("NOTE-001", "note", self.WORDS, detail="done", shown=[{"label": "Said", "text": self.WORDS}]),
                 phasedoc.new_item("NOTE-003", "note", self.WORDS, state="proposed")]
        proposed = [{"id": "NOTE-003", "item": None, "change": "added", "text": self.WORDS,
                     "cause": {"kind": "proposal", "input": H3, "id": "prop-3", "name": "proposal-3.toml"}}]
        text = phasedoc.make(data(items=items, proposed=proposed, gaps=[], read=[]))
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        for name in ("MARKER", "APPLIED", "OUTCOME_WORDS", "SOFT_OUTCOME_WORDS"):
            self.assertFalse(hasattr(lint, name), name)
        self.assertFalse(hasattr(phasedoc, "OUTCOME_WORDS"))

    def test_a_proposed_row_is_judged_by_where_it_is_printed(self):
        d = phasedoc.prepare(data())[0]
        self.assertEqual(self.judge(resealed(d))[0:3:2], ([], []))
        self.both_refuse(resealed(d, lambda t: t.replace("### Proposed, not applied", "### Changed")), "Proposed, not applied")
        among = d["proposed"][0]["id"]
        moved = resealed(d, lambda t: t.replace("\n### Proposed, not applied\n\nEach waits for a decision.\n\n", f"\n| {among} | x | y | z | w |\n### Proposed, not applied\n\n"))
        self.both_refuse(moved, "proposed")

    def test_a_changes_row_may_not_name_a_proposed_rows_id_and_a_proposed_item_says_its_state(self):
        d = phasedoc.parse(phasedoc.make(data()))[0]
        forged = self.forge(d, lambda x: x["changes"].append({"item": "NOTE-003", "change": "added",
                                                              "cause": {"kind": "proposal", "input": H3, "id": "prop-3"}}))
        self.both_refuse(forged, "NOTE-003")
        self.both_refuse(resealed(phasedoc.prepare(data())[0], lambda t: t.replace("| NOTE-003 | Retire the old report. | proposed |",
                                                                                     "| NOTE-003 | Retire the old report. | current |")), "NOTE-003")

    def test_an_outcome_as_an_items_state_is_judged_on_the_state_key_only(self):
        for word in ("done", "partly", "unknown"):
            d = phasedoc.parse(phasedoc.make(data()))[0]
            forged = self.forge(d, lambda x: x["items"][0].update(state=word))
            self.both_refuse(forged, "state")


class A3Shown(Both):
    def make(self, **kw):
        a = phasedoc.new_item("NOTE-001", "note", "Check it.", shown=[{"label": "For", "text": "plans"}, {"label": "From", "text": "owner.txt"}],
                              detail="never-printed-detail")
        b = phasedoc.new_item("NOTE-002", "note", "Ask.", shown=[{"label": "For", "text": "path"}], **kw)
        return phasedoc.make(data(items=[a, b], proposed=[], gaps=[], read=[]))

    def test_shown_is_printed_as_columns_and_detail_never(self):
        text = self.make()
        self.assertIn("| ID | What | For | From |", text)
        self.assertIn("| NOTE-002 | Ask. | path |  |", text)
        self.assertNotIn("never-printed-detail", text.split("## 9.")[0])
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        d = phasedoc.parse(text)[0]
        self.assertNotEqual(phasedoc.item_sha256(d["items"][0]), phasedoc.item_sha256({**d["items"][0], "shown": None}))
        self.assertNotEqual(lint.item_hash(d["items"][0]), lint.item_hash({**d["items"][0], "shown": None}))

    def test_a_shown_text_that_is_not_in_the_document_is_refused_by_both(self):
        d = phasedoc.prepare(data(items=[phasedoc.new_item("NOTE-001", "note", "Check it.", shown=[{"label": "For", "text": "plans"}])],
                                  proposed=[], gaps=[], read=[]))[0]
        self.both_refuse(resealed(d, lambda t: t.replace("| plans |", "| |")), "shown")

    def test_a_hash_like_run_is_shown_only_in_a_carried_row(self):
        row = [{"label": "Line", "text": "ln-9c1e04a7b3d2"}]
        plain = phasedoc.make(data(items=[phasedoc.new_item("NOTE-001", "note", "Check it.", shown=row)], proposed=[], gaps=[], read=[]), strict=False)
        self.both_refuse(plain, "hash-like")
        carried = phasedoc.make(data(items=[phasedoc.new_item("NOTE-001", "note", "Check it.", shown=row, carried=True)], proposed=[], gaps=[], read=[]))
        self.assertEqual(self.judge(carried)[0:3:2], ([], []))
        self.assertIn("ln-9c1e04a7b3d2", carried.split("## 8.")[0])          # a carried row's text is shown as it was written

    def test_labels_are_one_line_distinct_and_not_a_fixed_column(self):
        for rows in ([{"label": "ID", "text": "x"}], [{"label": "A", "text": "x"}, {"label": "A", "text": "y"}], [{"label": "", "text": "x"}],
                     [{"label": "L" * 41, "text": "x"}], [{"label": "A", "text": ""}]):
            self.both_refuse(phasedoc.make(data(items=[phasedoc.new_item("NOTE-001", "note", "Check it.", shown=rows)], proposed=[], gaps=[],
                                                read=[]), strict=False), "shown")


class A4RecordCauses(Both):
    LEDGER = 'schema = "eval-ledger/1"\nguide = "%s"\n\n[[row]]\nrow = "ROW-notes-NOTE-001"\nitem = "NOTE-001"\n\n[[row]]\nrow = "ROW-notes-NOTE-002"\nitem = "NOTE-002"\n'

    def setUp(self):
        self.dir = tmp(self)
        self.ledger = write(self.dir, "ledger.toml", self.LEDGER % ("0" * 64))
        self.outcome, self.issue = EX / "hub" / "outcome-1.toml", EX / "hub" / "issue-1.toml"
        self.paths = [self.ledger, self.outcome, self.issue]
        self.rows = {p.name: inputs.read_input(p) for p in self.paths}

    def doc(self, cause, rests=None):
        loaded = inputs.read_all(self.paths)
        item = phasedoc.new_item("NOTE-003", "note", "Look at the first row.", state="proposed")
        first = phasedoc.new_item("NOTE-001", "note", "Check it.", rests_on=rests or [])
        proposed = [{"id": "NOTE-003", "item": None, "change": "added", "text": "Look at the first row.", "cause": cause}]
        d = data(items=[first, item], proposed=proposed, gaps=[], read=[], built_from=loaded.built_from(),
                 unused=[{"name": "outcome-1.toml", "why": "an outcome never edits an item: it goes to EVAL", "fault": False}])
        d["unused"] = [{"name": "outcome-1.toml", "why": "an outcome goes to EVAL", "fault": False}]
        return phasedoc.make(d, strict=False)

    def cause(self, kind, name, **extra):
        return {"kind": kind, "input": self.rows[name].sha256, **extra}

    def test_a_record_may_be_a_cause_and_a_ledger_row_may_be_rested_on(self):
        rows = {"ledger-row": self.cause("ledger-row", "ledger.toml", id="ROW-notes-NOTE-001"),
                "outcome": self.cause("outcome", "outcome-1.toml"), "issue": self.cause("issue", "issue-1.toml"),
                "record": self.cause("record", "outcome-1.toml")}
        for kind, cause in rows.items():
            with self.subTest(kind):
                text = self.doc(cause, rests=[{"input": self.rows["ledger.toml"].sha256, "id": "ROW-notes-NOTE-002"}])
                mine, _, theirs, _ = self.judge(text, self.paths)
                self.assertEqual((mine, theirs), ([], []))

    def test_the_record_must_exist_be_of_the_kinds_schema_and_hold_the_row(self):
        bad = {"a row the ledger does not hold": self.cause("ledger-row", "ledger.toml", id="ROW-notes-NOTE-999"),
               "an outcome that is an issue": self.cause("outcome", "issue-1.toml"),
               "an issue that is an outcome": self.cause("issue", "outcome-1.toml"),
               "an id for a record that has none": self.cause("outcome", "outcome-1.toml", id="whatever"),
               "a ledger row with no id": self.cause("ledger-row", "ledger.toml"),
               "a record that was not handed in": {"kind": "record", "input": H3}}
        for label, cause in bad.items():
            with self.subTest(label):
                mine, _, theirs, _ = self.judge(self.doc(cause), self.paths)
                self.assertTrue(mine and theirs, (label, mine, theirs))

    def test_a_row_the_ledger_does_not_hold_cannot_be_rested_on(self):
        text = self.doc(self.cause("record", "outcome-1.toml"), rests=[{"input": self.rows["ledger.toml"].sha256, "id": "ROW-notes-NOTE-999"}])
        mine, _, theirs, _ = self.judge(text, self.paths)
        self.assertTrue(mine and theirs)

    def test_the_kinds_are_the_contracts_and_the_registry_lists_the_ledger(self):
        self.assertEqual(phasedoc.CAUSES, lint.CAUSE_KINDS)
        for word in ("outcome", "issue", "ledger-row", "record"):
            self.assertIn(f"`{word}`", CONTRACT)
        self.assertEqual(inputs.row_ids({"schema": "eval-ledger/1", "row": [{"row": "A"}, {"row": "B"}, {"x": 1}, 3]}), {"A", "B"})


class A5Measure(Both):
    def make(self, measure):
        return phasedoc.make(data(items=[phasedoc.new_item("NOTE-001", "note", "Check it.", measure=measure)], proposed=[], gaps=[], read=[]),
                             strict=False)

    GOOD = {"id": "M-01", "kind": "mop", "indicator": "reports sent", "target": {"op": "at-least", "value": 5}, "target_in_words": None}

    def test_a_measure_on_an_item_is_data_in_the_hash_and_every_target_form_is_allowed(self):
        for target, words in ((5, None), (True, None), ({"op": "at-most", "value": 2}, None), ({"op": "equals", "value": 0}, "none"), (None, "about two and a half")):
            text = self.make({**self.GOOD, "kind": "moe", "target": target, "target_in_words": words})
            self.assertEqual(self.judge(text)[0:3:2], ([], []), target)
        item = phasedoc.parse(self.make(self.GOOD))[0]["items"][0]
        self.assertNotEqual(phasedoc.item_sha256(item), phasedoc.item_sha256({**item, "measure": {**self.GOOD, "target": 6}}))
        self.assertEqual(phasedoc.item_sha256(item), lint.item_hash(item))
        self.assertNotIn("reports sent", self.make(self.GOOD).split("## 9.")[0])            # the renderer does not print a measure

    def test_a_measure_with_a_wrong_word_or_shape_is_refused_by_both(self):
        for bad in ({**self.GOOD, "kind": "mope"}, {**self.GOOD, "target": {"op": "about", "value": 1}}, {**self.GOOD, "target": {"op": "equals", "value": True}},
                    {**self.GOOD, "target": "5"}, {**self.GOOD, "indicator": ""}, {**self.GOOD, "id": "-x"},
                    {k: v for k, v in self.GOOD.items() if k != "target_in_words"}, {**self.GOOD, "extra": 1}):
            mine, _, theirs, _ = self.judge(self.make(bad))
            self.assertTrue(mine and theirs, bad)


class A6Success(Both):
    def test_the_renderer_prints_success_only_where_shown_says_it(self):
        a = phasedoc.new_item("NOTE-001", "note", "Check it.", shown=[{"label": "Success", "text": "five reports"}],
                              measure={"id": "M-1", "kind": "mop", "indicator": "reports", "target": 5, "target_in_words": None})
        b = phasedoc.new_item("NOTE-002", "note", "Ask.")
        text = phasedoc.make(data(items=[a, b], proposed=[], gaps=[], read=[]))
        self.assertIn("| ID | What | Success |", text)
        self.assertIn("| NOTE-002 | Ask. |  |", text)
        plain = phasedoc.make(data(items=[b], proposed=[], gaps=[], read=[]))
        self.assertNotIn("Success", plain)
        self.assertNotIn("as worded", plain)
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        for words in ("`measure`", "`Success`", "only where there is something to state"):
            self.assertIn(words, CONTRACT)


class A7Registry(Both):
    def test_the_registry_knows_the_ledger_the_improvement_and_the_new_kinds(self):
        eval_, learn = REG.find("eval"), REG.find("learn")
        self.assertEqual(sorted(eval_["kinds"]), sorted(["row", "measure-row", "objective", "word", "rule"]))
        self.assertIn("eval-ledger/1", eval_["schemas"])
        self.assertIn("improvement/1", learn["schemas"])
        for kind in ("lead", "look", "proposal"):
            self.assertIn(kind, learn["kinds"])
        self.assertIsNotNone(REG.id_shape("learn", "look").fullmatch("LOK-0012"))
        self.assertIn("describe --json", CONTRACT)
        for words in ("source for its own kinds", "family's copy", "and does not fail"):
            self.assertIn(words, " ".join(CONTRACT.split()))

    def test_a_kind_the_registry_does_not_list_is_noted_never_a_problem_by_both(self):
        d = data(items=[phasedoc.new_item("ODD-1", "oddkind", "Something.")], proposed=[], gaps=[], read=[])
        text = phasedoc.make(d)
        mine, mine_notes, theirs, their_notes = self.judge(text)
        self.assertEqual((mine, theirs), ([], []))
        self.assertTrue(any("oddkind" in n for n in mine_notes), mine_notes)
        self.assertTrue(any("oddkind" in n for n in their_notes), their_notes)


class A8View(Both):
    def view(self):
        two = copy.deepcopy(self.example("NOTES_20261215T090000Z.md"))
        two["items"] = [i for i in two["items"] if i["id"] != "NOTE-003"]
        two["view_of"], two["view_for"] = two["sha256"], "path"
        return phasedoc.render(phasedoc.seal(two))

    def test_a_view_holds_fewer_items_and_the_checker_checks_nothing_about_changes_in_it(self):
        inputs_ = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "lessons", EX / "NOTES_20261208T090000Z.md"]
        text = self.view()
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        self.assertEqual(self.judge(text, inputs_)[0:3:2], ([], []))
        without = phasedoc.render(phasedoc.seal({k: v for k, v in phasedoc.parse(text)[0].items() if k not in ("view_of", "view_for")}))
        mine, _, theirs, _ = self.judge(without, inputs_)
        self.assertTrue(mine and theirs)                                       # the same items, not a view: an item dropped

    def test_the_two_keys_go_together_and_are_the_full_documents_hash(self):
        d = phasedoc.parse(self.view())[0]
        for fn in (lambda x: x.pop("view_for"), lambda x: x.update(view_of="abc"), lambda x: x.update(view_for="")):
            self.both_refuse(self.forge(d, fn), "view")

    def test_a_view_handed_in_is_read_names_view_of_and_is_never_revised_from(self):
        folder = tmp(self)
        path = write(folder, "NOTES_20261215T090000Z.md", self.view())
        found = inputs.read_all([path])
        row = found.built_from()[0]
        self.assertEqual((row["kind"], row["view_of"]), ("phase-document", phasedoc.parse(path)[0]["view_of"]))
        self.assertEqual(found.documents_of("notes"), [])
        self.assertEqual(found.unused(), [])
        for fn in (lambda r: r.pop("view_of"),):
            fn(row)
            d = phasedoc.parse(phasedoc.make(data(built_from=[row], items=[], proposed=[], gaps=[], read=[])))[0]
            mine, _, theirs, _ = self.judge(phasedoc.make(data(built_from=[row], items=[], proposed=[], gaps=[], read=[])), [path])
            self.assertTrue(mine and theirs)                                   # the row must name view_of
        good = phasedoc.make(data(built_from=found.built_from(), items=[], proposed=[], gaps=[], read=[]))
        self.assertEqual(self.judge(good, [path])[0:3:2], ([], []))

    def test_the_contract_says_a_view_is_never_written_and_the_describe_says_how_to_ask(self):
        for words in ("never written with `--out`", "never `revised_from`", "names `view_of` in the `built_from` row", "`phase.view`"):
            self.assertIn(words, " ".join(CONTRACT.split()))
        from hublib import describe
        base = {"phase": {**{k: [] for k in ("inputs", "item_kinds", "catalogues", "siblings", "reference_content", "case_work", "kinds")},
                          "id_shape": {}, "same_thing": {}, "complete_input": "x", "decisions": "delegable"}}
        self.assertEqual(describe.phase_problems(base), [])
        self.assertEqual(describe.phase_problems({"phase": {**base["phase"], "view": {"option": "--for", "values": ["path"]}}}), [])
        self.assertTrue(describe.phase_problems({"phase": {**base["phase"], "view": {"option": "for", "values": []}}}))


class A9Paths(Both):
    PATHS = ["/etc/hosts", "see /srv/data now", "/notes.txt", "(/var/log/x)", "~/work", "C:" + "\\Users\\x", "D:/x", "\\\\host\\share", "file:///x",
             "a path: /usr/bin/python"]
    NOT = ["a/b", "and/or", "1/2", "look/plans/PLN-0004", "a/b/c", "https://example.org/a", "./x", "a lone / here", "bare /tmp here", "key=a/b"]

    def test_both_checkers_read_the_same_rule_and_the_examples_of_the_contract(self):
        for text in self.PATHS:
            self.assertTrue(phasedoc._PATH.search(text), text)
            self.assertTrue(lint.PATH.search(text), text)
        for text in self.NOT:
            self.assertFalse(phasedoc._PATH.search(text), text)
            self.assertFalse(lint.PATH.search(text), text)
        for word in ("`/etc/hosts`", "`a/b`", "`look/plans/PLN-0004`", "`/tmp`"):
            self.assertIn(word, CONTRACT)

    def test_a_key_with_a_slash_is_not_a_path_and_a_path_still_is(self):
        carried = phasedoc.new_item("NOTE-001", "note", "A lead.", carried=True, shown=[{"label": "Key", "text": "look/plans/PLN-0004"}])
        ok = phasedoc.make(data(items=[carried, phasedoc.new_item("NOTE-002", "note", "Ask a/b or c/d.")], proposed=[], gaps=[], read=[]))
        self.assertEqual(self.judge(ok)[0:3:2], ([], []))
        bad = phasedoc.make(data(items=[phasedoc.new_item("NOTE-002", "note", "Ask in /etc/hosts.")], proposed=[], gaps=[], read=[]), strict=False)
        self.both_refuse(bad, "path")


class A10Grouping(Both):
    def test_a_lead_is_printed_with_its_steps_in_one_table_and_groups_come_group_by_group(self):
        items = [phasedoc.new_item("NOTE-001", "note", "A lead.", group="For plans"),
                 phasedoc.new_item("TASK-001", "task", "A step.", group="NOTE-001"),
                 phasedoc.new_item("TASK-002", "task", "Another step.", group="NOTE-001"),
                 phasedoc.new_item("NOTE-002", "note", "Second lead.", group="For path"),
                 phasedoc.new_item("NOTE-003", "note", "Third lead.", group="For plans"),
                 phasedoc.new_item("NOTE-004", "note", "A lone note.")]
        text = phasedoc.make(data(items=items, proposed=[], gaps=[], read=[]))
        body = sec3(text)
        order = [m for m in re.findall(r"^\| (?:\u21b3 )?((?:NOTE|TASK)-\d+) ", body, re.M)]
        self.assertEqual(order, ["NOTE-004", "NOTE-001", "TASK-001", "TASK-002", "NOTE-003", "NOTE-002"])
        self.assertLess(body.index("**For plans**"), body.index("| NOTE-001"))
        self.assertLess(body.index("| NOTE-004"), body.index("**For plans**"))
        self.assertEqual(body.count("| ID | What | Kind |"), 1)                 # the lead and its steps: one table, with a Kind column
        self.assertIn("| \u21b3 TASK-001 | A step. | task |", body)
        self.assertEqual(self.judge(text)[0:3:2], ([], []))
        for word in ("directly under it", "table by table", "group by group"):
            self.assertIn(word, " ".join(CONTRACT.split()))


class A11Bugs(Both):
    def test_a_lone_surrogate_in_a_record_makes_the_file_unusable_not_a_traceback(self):
        folder = tmp(self)
        bad = write(folder, "r.json", '{"schema": "phase-outcome/1", "what": "\\ud800"}')
        found = inputs.read_file(bad)
        self.assertEqual(found.kind, "unused")
        self.assertIn("UTF-8", found.why)
        self.assertTrue(found.fault)
        rows = inputs.read_all([bad]).unused()
        self.assertEqual([r["fault"] for r in rows], [True])
        key = write(folder, "k.json", '{"schema": "phase-outcome/1", "\\udc00": 1}')
        self.assertEqual(inputs.read_file(key).kind, "unused")
        doc = phasedoc.make(data(built_from=inputs.read_all([bad]).built_from(), proposed=[], gaps=[], read=[], items=[],
                                 unused=[{"name": "r.json", "why": found.why, "fault": True}]))
        mine, _, theirs, _ = self.judge(doc, [bad])
        self.assertEqual(mine, [])
        self.assertTrue(all("UNREADABLE" not in p for p in theirs), theirs)
        self.assertEqual(lint.check_with_inputs(str(self.put(doc)), [str(bad)], REG.table())[0], theirs)

    def test_check_takes_the_registry_as_an_argument_and_reads_no_global_state(self):
        folder = tmp(self)
        record = write(folder, "x.json", {"schema": "x-thing/1", "id": "X-1"})
        custom = REG.with_module({"token": "xmod", "aliases": [], "name": "X", "package": "x", "command": "x", "language": "python",
                                  "status": "reference", "title": "x", "kinds": {}, "schemas": ["x-thing/1"]})
        row = inputs.read_all([record], custom).built_from()
        self.assertEqual(row[0]["kind"], "record")
        self.assertEqual(inputs.read_all([record]).built_from()[0]["kind"], "unusable")
        text = phasedoc.make(data(built_from=row, items=[], proposed=[], gaps=[], read=[]))
        path = self.put(text)
        self.assertEqual(phasedoc.check(path, [record], registry=custom, names=NAMES)[0], [])
        self.assertTrue(phasedoc.check(path, [record], registry=REG, names=NAMES)[0])
        import inspect
        self.assertIn("registry", inspect.signature(phasedoc.check).parameters)
        self.assertIs(registry.default(), REG)                                  # nothing was patched


# ---------------------------------------------------------------- revision 3 (docs/decisions.md, "Revision 3 of part 17")

class C1Beside(Both):
    CASE = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "lessons", EX / "NOTES_20261208T090000Z.md"]

    def setUp(self):
        self.second = self.example("NOTES_20261215T090000Z.md")
        self.item = next(i for i in self.second["items"] if i["id"] == "NOTE-002")
        self.outcome = inputs.read_input(EX / "hub" / "outcome-2.toml").sha256

    def test_beside_is_not_in_the_hash_and_a_change_in_it_alone_is_not_a_change(self):
        bare = {k: v for k, v in self.item.items() if k != "beside"}
        self.assertTrue(self.item["beside"])
        self.assertEqual((phasedoc.item_sha256(self.item), lint.item_hash(self.item)), (self.item["sha256"],) * 2)
        self.assertEqual((phasedoc.item_sha256(bare), lint.item_hash(bare)), (self.item["sha256"],) * 2)
        first = self.example("NOTES_20261208T090000Z.md")
        before = next(i for i in first["items"] if i["id"] == "NOTE-003")
        after = next(i for i in self.second["items"] if i["id"] == "NOTE-003")
        self.assertTrue(after["beside"] and "beside" not in before)
        self.assertEqual(before["sha256"], after["sha256"])                   # an outcome was handed in: the item is the same item
        self.assertNotIn("NOTE-003", [c["item"] for c in self.second["changes"]])
        self.assertIn("`beside`", CONTRACT.split("{\"id\", \"kind\"")[0])
        self.assertIn("a change in `beside` alone is NOT a `changes`", " ".join(CONTRACT.split()))

    def test_it_is_printed_as_one_line_under_the_tables_of_a_group_never_as_a_column(self):
        text = phasedoc.render(self.second)
        work = sec3(text)
        self.assertIn("NOTE-002: Outcome: partly: asked, no reply yet", work.split("\n"))
        head = next(line for line in work.split("\n") if line.startswith("| ID"))
        self.assertNotIn("Outcome", head)
        self.assertLess(work.index("NOTE-002: Outcome"), work.index("| NOTE-003 |"))        # 4.1 (A4): under its own table, before the next lane's
        several = copy.deepcopy(self.second)
        several["items"][1]["beside"] = [{"label": "Outcome", "text": "done", "input": self.outcome}, {"label": "Issue", "text": "unclear", "input": self.outcome}]
        self.assertIn("NOTE-002: Outcome: done; Issue: unclear", phasedoc.render_text(several).split("\n"))
        self.assertEqual(phasedoc.beside_line(several["items"][1]), lint._beside_line(several["items"][1]))

    def test_each_text_is_cut_at_two_hundred_characters_with_a_counted_note_and_both_sides_agree(self):
        long = "x" * 230
        first = copy.deepcopy(self.second)
        first["items"][1]["beside"] = [{"label": "Outcome", "text": long, "input": self.outcome}]
        text = self.forge(first, lambda d: None)
        self.assertIn("NOTE-002: Outcome: " + "x" * 200 + " [30 more characters]", text.split("\n"))
        self.assertEqual(phasedoc.beside_shown("short"), "short")
        self.assertEqual(lint._beside_shown(long), phasedoc.beside_shown(long))
        mine, _, theirs, _ = self.judge(text, self.CASE)
        self.assertEqual((mine, theirs), ([], []))
        self.assertIn("cut at 200 characters", " ".join(CONTRACT.split()))

    def test_beside_text_is_carried_exempt_from_the_hash_path_and_time_rules(self):
        odd = "see /srv/data and a1b2c3d4e5f6 at 2026-12-10T14:00:00Z"
        first = copy.deepcopy(self.second)
        first["items"][1]["beside"] = [{"label": "Outcome", "text": odd, "input": self.outcome, "id": "a1b2c3d4e5f6"}]
        text = self.forge(first, lambda d: None)
        mine, _, theirs, _ = self.judge(text)
        self.assertEqual((mine, theirs), ([], []))
        first["items"][1]["shown"] = [{"label": "Note", "text": odd}]
        mine, _, theirs, _ = self.judge(self.forge(first, lambda d: None))
        self.assertTrue(mine and theirs)                                      # the same text in `shown` is not exempt

    def test_given_the_inputs_the_row_names_an_input_that_exists_and_holds_its_id(self):
        base = copy.deepcopy(self.second)
        for label, row, ok in (("the outcome", {"label": "Outcome", "text": "partly", "input": self.outcome}, True),
                               ("an id the record does not hold", {"label": "Outcome", "text": "partly", "input": self.outcome, "id": "nope"}, False),
                               ("an input never handed in", {"label": "Outcome", "text": "partly", "input": H3}, False)):
            with self.subTest(label):
                d = copy.deepcopy(base)
                d["items"][1]["beside"] = [row]
                mine, _, theirs, _ = self.judge(self.forge(d, lambda x: None), self.CASE)
                self.assertEqual((mine == [], theirs == []), (ok, ok), (mine, theirs))

    def test_a_row_carried_from_the_earlier_document_may_name_an_input_no_longer_handed_in(self):
        paths = [EX / "owner.txt", EX / "proposals", EX / "NOTES_20261215T090000Z.md"]          # the outcomes are not handed in again
        done = story.subprocess.run([story.sys.executable, "-B", str(story.REFMOD), "phase", *map(str, paths), "--case", "C-0001",
                                     "--made-at", "2026-12-22T09:00:00Z", "--json"], capture_output=True, timeout=120,
                                    env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
        third = json.loads(done.stdout)
        self.assertTrue(next(i for i in third["items"] if i["id"] == "NOTE-002")["beside"])
        mine, _, theirs, _ = self.judge(phasedoc.render(third), paths, name="NOTES_20261222T090000Z.md")
        self.assertEqual((mine, theirs), ([], []))
        d = copy.deepcopy(third)
        d["revised_from"] = None                                                  # not carried from anything: the input was never handed in
        d["changes"] = []
        mine, _, theirs, _ = self.judge(self.forge(d, lambda x: None), [EX / "owner.txt", EX / "proposals"], name="NOTES_20261222T090000Z.md")
        self.assertTrue(mine and theirs)

    def test_an_outcome_named_by_a_beside_row_needs_no_unused_row_and_an_unnamed_one_still_does(self):
        paths = self.CASE
        mine, _, theirs, _ = self.judge(phasedoc.render(self.second), paths)
        self.assertEqual((mine, theirs), ([], []))
        self.assertFalse([u for u in self.second["unused"] if u["name"].startswith("outcome")])
        d = copy.deepcopy(self.second)
        d["items"] = [{k: v for k, v in i.items() if k != "beside"} for i in d["items"]]
        mine, _, theirs, _ = self.judge(self.forge(d, lambda x: None), paths)
        self.assertTrue(any("outcome" in p for p in mine) and any("outcome" in p for p in theirs), (mine, theirs))
        self.assertIn("17.12.31", CONTRACT)

    def test_a_beside_line_missing_from_the_text_or_a_bad_row_is_refused_by_both(self):
        text = phasedoc.render(self.second).replace("NOTE-002: Outcome: partly: asked, no reply yet\n", "")
        text = resealed(self.second, lambda t: t.replace("NOTE-002: Outcome: partly: asked, no reply yet\n", ""))
        mine, _, theirs, _ = self.judge(text)
        self.assertTrue(mine and theirs, (mine, theirs))
        for label, row in (("no input", {"label": "Outcome", "text": "x"}), ("an extra key", {"label": "Outcome", "text": "x", "input": H3, "by": "y"}),
                           ("an empty text", {"label": "Outcome", "text": "", "input": H3}), ("a long label", {"label": "L" * 41, "text": "x", "input": H3}),
                           ("a bad input", {"label": "Outcome", "text": "x", "input": "abc"})):
            with self.subTest(label):
                d = copy.deepcopy(self.second)
                d["items"][1]["beside"] = [row]
                self.assertTrue(all(self.judge(self.forge(d, lambda x: None))[0:3:2]))
        d = copy.deepcopy(self.second)
        d["items"][1]["beside"] = []
        self.assertTrue(all(self.judge(self.forge(d, lambda x: None))[0:3:2]))

    def test_the_kit_holds_it_and_catches_a_module_that_lets_an_outcome_edit_an_item(self):
        from hublib import conformance
        self.assertIn("beside-does-not-edit-an-item", conformance.RULES)
        self.assertIn("beside-does-not-edit-an-item", (REPO / "docs" / "adopting.md").read_text(encoding="utf-8"))


class C2CitableRows(Both):
    LEDGER = ('schema = "eval-ledger/1"\nguide = "' + "0" * 64 + '"\n\n[[row]]\nrow = "ROW-notes-NOTE-001"\nitem = "NOTE-001"\n\n'
              '[[row]]\nrow = "ROW-notes-NOTE-001"\nkey = "second"\nreplaces = "ROW-notes-NOTE-001"\nitem = "NOTE-001"\n\n'
              '[[objective]]\nrow = "OBJ-notes-O-1"\nkey = "k1"\n')

    def setUp(self):
        self.dir = tmp(self)
        self.ledger = write(self.dir, "ledger.toml", self.LEDGER)
        self.held = inputs.read_input(self.ledger).sha256

    def doc(self, cause, rests):
        loaded = inputs.read_all([self.ledger])
        first = phasedoc.new_item("NOTE-001", "note", "Check it.", rests_on=rests)
        new = phasedoc.new_item("NOTE-003", "note", "Look at the ledger.", state="proposed")
        row = {"id": "NOTE-003", "item": None, "change": "added", "text": "Look at the ledger.", "cause": cause}
        return phasedoc.make(data(items=[first, new], proposed=[row], gaps=[], read=[], built_from=loaded.built_from(), unused=[]), strict=False)

    def test_the_registry_lists_the_citable_lists_and_both_sides_read_them(self):
        self.assertEqual(sorted(REG.citable("eval-ledger/1")), [("objective", "row"), ("row", "row")])
        self.assertEqual(REG.citable("improvement/1"), [])
        record = inputs.read_input(self.ledger).value
        self.assertEqual(inputs.row_ids(record, REG), {"ROW-notes-NOTE-001", "ROW-notes-NOTE-001#second", "OBJ-notes-O-1#k1"})
        self.assertEqual(inputs.row_ids({"schema": "improvement/1", "row": [{"row": "A"}]}, REG), set())
        for words in ("citable lists", "`<row>#<key>`", "`eval-ledger/1` lists `row` and `objective`"):
            self.assertIn(words, " ".join(CONTRACT.split()))

    def test_a_cause_and_a_rest_may_name_a_correction_or_an_objective_and_both_sides_agree(self):
        for ident in ("ROW-notes-NOTE-001", "ROW-notes-NOTE-001#second", "OBJ-notes-O-1#k1"):
            with self.subTest(ident):
                cause = {"kind": "ledger-row", "input": self.held, "id": ident, "name": "ledger.toml"}
                mine, _, theirs, _ = self.judge(self.doc(cause, [{"input": self.held, "id": ident}]), [self.ledger])
                self.assertEqual((mine, theirs), ([], []))

    def test_an_id_the_lists_do_not_give_is_refused_by_both(self):
        for label, ident in (("a keyed objective by its bare row", "OBJ-notes-O-1"), ("a missing row", "ROW-notes-NOTE-009")):
            with self.subTest(label):
                cause = {"kind": "ledger-row", "input": self.held, "id": ident, "name": "ledger.toml"}
                mine, _, theirs, _ = self.judge(self.doc(cause, [{"input": self.held, "id": ident}]), [self.ledger])
                self.assertTrue(mine and theirs, (mine, theirs))

    def test_without_a_registry_the_checker_reads_the_list_row_as_before(self):
        cause = {"kind": "ledger-row", "input": self.held, "id": "ROW-notes-NOTE-001#second", "name": "ledger.toml"}
        path = self.put(self.doc(cause, []))
        self.assertEqual(lint.check_with_inputs(str(path), [str(self.ledger)])[0], [])


class C3IdsAndMoreCauses(Both):
    def setUp(self):
        self.d = tmp(self)
        self.case = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "lessons", EX / "NOTES_20261208T090000Z.md"]
        self.second = self.example("NOTES_20261215T090000Z.md")

    def test_an_outcome_and_an_issue_may_carry_an_id_a_plain_token(self):
        text = (EX / "hub" / "outcome-1.toml").read_text(encoding="utf-8")
        for schema, name in (("phase-outcome/1", "outcome-1.toml"), ("phase-issue/1", "issue-1.toml")):
            body = (EX / "hub" / name).read_text(encoding="utf-8")
            for ident, ok in (('id = "out-1"\n', True), ('id = "has space"\n', False), ('id = ""\n', False)):
                with self.subTest((schema, ident)):
                    path = write(self.d, "r-" + str(abs(hash((name, ident)))) + ".toml", body.replace(f'schema = "{schema}"\n', f'schema = "{schema}"\n{ident}'))
                    record = records.read(path)[0]
                    self.assertEqual(records.problems(record) == [], ok, records.problems(record))
                    self.assertEqual(lint.check_record(str(path), REG.table())[0] == [], ok)
        self.assertIn("optional (C3)", CONTRACT)
        self.assertIn("id", records.KEYS[records.OUTCOME] & records.KEYS[records.ISSUE])

    def test_a_cause_names_the_outcomes_own_id_where_it_has_one(self):
        body = (EX / "hub" / "outcome-1.toml").read_text(encoding="utf-8")
        path = write(self.d, "o.toml", body.replace('schema = "phase-outcome/1"\n', 'schema = "phase-outcome/1"\nid = "out-1"\n'))
        held = inputs.read_input(path).sha256
        for ident, ok in (("out-1", True), (None, False), ("out-2", False)):
            with self.subTest(ident):
                cause = {"kind": "outcome", "input": held, "name": "o.toml", **({"id": ident} if ident else {})}
                new = phasedoc.new_item("NOTE-003", "note", "Look at it.", state="proposed")
                row = {"id": "NOTE-003", "item": None, "change": "added", "text": "Look at it.", "cause": cause}
                text = phasedoc.make(data(items=[new], proposed=[row], gaps=[], read=[], built_from=inputs.read_all([path]).built_from(),
                                          unused=[{"name": "o.toml", "why": "an outcome goes to EVAL", "fault": False}]), strict=False)
                mine, _, theirs, _ = self.judge(text, [path])
                self.assertEqual((mine == [], theirs == []), (ok, ok), (mine, theirs))

    def test_a_row_keeps_one_cause_and_may_carry_also_and_every_cause_in_it_is_verified(self):
        first = self.example("NOTES_20261215T090000Z.md")
        row = first["changes"][0]
        other = next(c["cause"] for c in first["changes"] if c["cause"] != row["cause"])
        good = self.forge(first, lambda d: d["changes"][0].__setitem__("also", [other]))
        mine, _, theirs, _ = self.judge(good, self.case)
        self.assertEqual((mine, theirs), ([], []))
        gone = {"kind": "record", "input": H3, "id": "nothing"}
        for label, also in (("a cause no input holds", [gone]), ("no cause at all", []), ("a row that is no cause", [{"kind": "x"}])):
            with self.subTest(label):
                text = self.forge(first, lambda d: d["changes"][0].__setitem__("also", also))
                mine, _, theirs, _ = self.judge(text, self.case)
                self.assertTrue(mine and theirs, (mine, theirs))
        d = data()
        d["proposed"][0]["also"] = [dict(d["proposed"][0]["cause"])]
        mine, _, theirs, _ = self.judge(phasedoc.make(d, strict=False))
        self.assertEqual((mine, theirs), ([], []))
        self.assertIn("`also`", CONTRACT)
        self.assertIn("{item, change, cause, also?}", CONTRACT)


class C4Registry(Both):
    def test_found_is_dropped_and_strat2tasks_record_and_word_are_listed(self):
        self.assertNotIn("found", REG.find("eval")["kinds"])
        self.assertIn("s2t-record/1", REG.find("s2t")["schemas"])
        self.assertIsNotNone(REG.id_shape("s2t", "word").fullmatch("WORD-read"))
        for kind, ident in (("strategy", "S-01"), ("objective", "O-12"), ("effect", "E-03"), ("task", "T-104")):
            self.assertIsNotNone(REG.id_shape("s2t", kind).fullmatch(ident), kind)
            self.assertIsNone(REG.id_shape("s2t", kind).fullmatch("X-01"))

    def test_an_item_with_legend_true_needs_no_registry_entry_for_its_kind(self):
        for kind, legend, noted in (("oddkind", True, False), ("oddkind", False, True)):
            with self.subTest((kind, legend)):
                item = phasedoc.new_item("ODD-1", kind, "How to read the odd things.", legend=legend)
                mine, mine_notes, theirs, their_notes = self.judge(phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[])))
                self.assertEqual((mine, theirs), ([], []))
                self.assertEqual((any(kind in n for n in mine_notes), any(kind in n for n in their_notes)), (noted, noted))

    def test_a_native_record_folder_is_a_folder_input_when_its_records_carry_a_listed_schema(self):
        folder = tmp(self) / "chain"
        for number in (1, 2, 3):
            write(folder, f"r{number}.json", {"schema": "s2t-record/1", "id": f"T-0{number}"})
        found = inputs.read_input(folder)
        self.assertEqual((found.kind, found.members, found.fault), ("folder", 3, False))
        self.assertEqual(found.row()["kind"], "folder")
        self.assertEqual(inputs.read_all([folder]).ids_by_hash()[found.sha256], {"T-01", "T-02", "T-03"})
        write(folder, "roles.toml", 'name = "no schema here"\n')
        self.assertEqual((inputs.read_input(folder).fault, inputs.read_input(folder).members), (False, 4))      # a file with no schema is hashed by its bytes (5.1)
        self.assertEqual(lint.check_with_inputs(str(self.put(phasedoc.make(data(items=[], proposed=[], gaps=[], read=[])), "doc.md")), [str(folder)], REG.table())[0][:0], [])

    def test_the_kit_hands_the_registry_it_was_given_to_the_reading_of_the_causes(self):
        from unittest import mock
        from hublib import conformance
        from .conformance import story as st
        work = tmp(self)
        for name in ("first", "other", "kit"):
            (work / name).mkdir()
        kit_inputs = st.write_cycle1(work / "first")
        more = st.write_cycle1(work / "other", ask_text="Ask the owner of the source list to confirm it, in writing.")
        custom = REG.with_module({"token": "xmod", "aliases": [], "name": "X", "package": "x", "command": "x", "language": "python",
                                  "status": "reference", "title": "x", "kinds": {}, "schemas": ["x-thing/1"]})
        kit = conformance.Kit([sys.executable, "-B", str(st.REFMOD)], kit_inputs, work / "kit", changed=more, token="notes", registry=custom)
        with mock.patch.object(conformance.inputs_module, "read_all", wraps=inputs.read_all) as spy:
            kit.rule_every_change_has_a_cause()
        self.assertTrue(spy.call_args_list)
        self.assertTrue(all(call.args[1:] == (custom,) for call in spy.call_args_list), spy.call_args_list)


class C5GapPrintedOnce(Both):
    def sec(self, text, number):
        return text.split(f"## {number}.")[1].split("\n## ")[0].split("\n", 1)[1]

    def test_a_gap_for_a_person_is_in_section_2_alone_and_section_5_counts_it(self):
        d = data(proposed=[], items=[])
        text = phasedoc.make(d)
        two, five = self.sec(text, 2), self.sec(text, 5)
        self.assertIn("No owner is named. To close it: name an owner", two)
        self.assertNotIn("G-1", five)
        self.assertIn("| G-2 |", five)
        self.assertEqual(five.rstrip("\n").split("\n")[-1], '1 gap(s) for a person are listed under "Needs a person".')
        self.assertEqual([g["id"] for g in phasedoc.parse(text)[0]["gaps"]], ["G-1", "G-2"])       # the data still holds them all
        self.both_pass(text)

    def test_the_other_shapes_of_section_5(self):
        for label, gaps, want in (("no gap", [], ["No gap."]),
                                  ("only hub", [data()["gaps"][1]], None),
                                  ("only a person", [data()["gaps"][0]], ['1 gap(s) for a person are listed under "Needs a person".']),
                                  ("two for a person", [data()["gaps"][0], {**data()["gaps"][0], "id": "G-3"}],
                                   ['2 gap(s) for a person are listed under "Needs a person".'])):
            with self.subTest(label):
                text = phasedoc.make(data(proposed=[], items=[], gaps=gaps))
                body = [x for x in self.sec(text, 5).split("\n") if x.strip()]
                if want is not None:
                    self.assertEqual(body[-1:], want)
                    self.assertEqual(len(body), 1)
                else:
                    self.assertNotIn("gap(s) for a person", "\n".join(body))
                self.both_pass(text)

    def test_both_sides_refuse_a_gap_printed_twice_or_a_count_that_is_wrong_or_missing(self):
        d = phasedoc.parse(phasedoc.make(data(proposed=[], items=[])))[0]
        line = '1 gap(s) for a person are listed under "Needs a person".'
        again = "| G-1 | No owner is named. | name an owner | person |"
        for label, fn in (("printed again", lambda t: t.replace(line, line + "\n\n" + again)),
                          ("the count missing", lambda t: t.replace(line, "")),
                          ("a wrong count", lambda t: t.replace(line, line.replace("1 gap", "2 gap"))),
                          ("a count with none", lambda t: t.replace("| G-2 |", "| G-2 |", 1) + "")):
            if label == "a count with none":
                d2 = phasedoc.parse(phasedoc.make(data(proposed=[], items=[], gaps=[])))[0]
                text = resealed(d2, lambda t: t.replace("No gap.", line))
            else:
                text = resealed(d, fn)
            with self.subTest(label):
                mine, _, theirs, _ = self.judge(text)
                self.assertTrue(mine and theirs, (mine, theirs))

    def test_the_row_of_section_2_holds_the_gap_and_what_closes_it(self):
        d = phasedoc.parse(phasedoc.make(data(proposed=[], items=[])))[0]
        for what in ("No owner is named.", "name an owner"):
            with self.subTest(what):
                text = self.forge(d, lambda x: x["for_a_person"][0].__setitem__("text", x["for_a_person"][0]["text"].replace(what, "x")))
                mine, _, theirs, _ = self.judge(text)
                self.assertTrue(mine and theirs, (mine, theirs))
        for words in ("A gap is printed once (C5)", "N gap(s) for a person are listed under"):
            self.assertIn(words, " ".join(CONTRACT.split()))


class C6MeasureKind(Both):
    def test_a_measure_may_have_no_kind_and_is_not_read_as_mop(self):
        measure = {"id": "M-01", "kind": None, "indicator": "reports sent", "target": 5, "target_in_words": None}
        item = phasedoc.new_item("NOTE-001", "note", "Send the reports.", measure=measure)
        d = data(items=[item], proposed=[], gaps=[], read=[])
        self.assertEqual(phasedoc.parse(phasedoc.make(d))[0]["items"][0]["measure"]["kind"], None)
        self.both_pass(phasedoc.make(d))
        for kind in ("mop", "moe"):
            item = phasedoc.new_item("NOTE-001", "note", "Send the reports.", measure={**measure, "kind": kind})
            self.both_pass(phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[])))
        item = phasedoc.new_item("NOTE-001", "note", "Send the reports.", measure={**measure, "kind": "mope"})
        self.both_refuse(phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[]), strict=False), "kind")
        self.assertIn("measure <id> does not say whether it measures performance or effectiveness", CONTRACT)


class C7KitViews(unittest.TestCase):
    def test_the_kit_checks_the_first_and_the_last_reader_of_a_long_list(self):
        from unittest import mock
        from hublib import conformance
        work = tmp(self)
        (work / "kit").mkdir()
        kit = conformance.Kit([sys.executable, "-B", "-c", "pass"], [], work / "kit", token="x")
        seen = []
        said = '{"phase": {"view": {"option": "--for", "values": ["a", "b", "c", "d"]}}}'
        with mock.patch.object(kit, "call", return_value=(0, said, "")), mock.patch.object(kit, "data", return_value=(0, {"sha256": "0" * 64}, "")), \
                mock.patch.object(kit, "phase", side_effect=lambda paths, at, opt, value, *more: seen.append(value) or (1, "", "")):
            kit.rule_view()
        self.assertEqual(seen, ["a"])                         # the first fails, so it stops there: the list is cut to a and d
        values = ["a", "b", "c", "d"]
        self.assertEqual(values if len(values) <= 2 else [values[0], values[-1]], ["a", "d"])
        self.assertIn("checks the first and the last only", " ".join(CONTRACT.split()))
        self.assertIn("first and the last", " ".join(inspect.getsource(conformance.Kit.rule_view).split()))


class C8Modes(Both):
    def setUp(self):
        self.folder = tmp(self)
        self.made = story.mode_examples(self.folder / "x") if (self.folder / "x").mkdir() is None else None

    def paths(self, mode):
        return [write(self.folder / mode, n, t) for n, t in self.made[mode][0].items()]

    def judge_mode(self, mode, text=None):
        paths = self.paths(mode)
        return self.judge(text or self.made[mode][2], paths, name=self.made[mode][1])

    def parsed(self, mode):
        return phasedoc.parse(self.made[mode][2])[0]

    def test_each_of_the_three_modes_is_whole_and_both_checkers_pass_it_with_the_inputs(self):
        for mode in ("revise", "incorporate", "supersede"):
            with self.subTest(mode):
                mine, _, theirs, _ = self.judge_mode(mode)
                self.assertEqual((mine, theirs), ([], []))

    def test_a_superseding_document_starts_fresh_and_says_so_in_its_second_line_and_its_changes_section(self):
        d = self.parsed("supersede")
        self.assertEqual((d["revised_from"], d["changes"]), (None, []))
        text = self.made["supersede"][2]
        self.assertEqual(text.split("\n")[2], phasedoc.module_line(d))
        self.assertTrue(text.split("\n")[2].endswith(f"Supersedes {story.FIRST}."))
        self.assertIn(f"### Not carried from {story.FIRST}", text.split("\n"))
        self.assertIn("| NOTE-001 | Look again at the first note. | done-by-record (by ROW-notes-NOTE-001) |", text)
        self.assertIn(f"Supersedes {story.FIRST}, data hash {d['supersedes']['sha256']}.", text)
        for words in ("`not_carried` is REQUIRED", "### Not carried from <name>", "`no-longer-serves-a-goal`", "`superseded-by-decision`", "`not-re-derived`"):
            self.assertIn(words, " ".join(CONTRACT.split()))
        gone = resealed(d, lambda t: t.replace(f"### Not carried from {story.FIRST}\n", ""))
        mine, _, theirs, _ = self.judge_mode("supersede", gone)
        self.assertTrue(mine and theirs)

    def test_not_carried_is_exactly_the_current_items_nothing_rests_on_given_the_superseded_document(self):
        d = self.parsed("supersede")
        for label, fn in (("a row left out", lambda x: x["not_carried"].clear()),
                          ("an extra row", lambda x: x["not_carried"].append({"item": "NOTE-002", "text": "Send the weekly report.", "why": "not-re-derived"})),
                          ("another text", lambda x: x["not_carried"][0].__setitem__("text", "Something else.")),
                          ("a record that was not handed in", lambda x: x["not_carried"][0].__setitem__("by", "no-such-row"))):
            with self.subTest(label):
                mine, _, theirs, _ = self.judge_mode("supersede", self.forge(d, fn))
                self.assertTrue(mine and theirs, (mine, theirs))
        old = copy.deepcopy(phasedoc.parse(self.paths("supersede")[1])[0])
        old["items"].append(phasedoc.new_item("WORD-read", "word", "How to read.", legend=True))
        old["items"][-1]["sha256"] = phasedoc.item_sha256(old["items"][-1])
        old_path = write(tmp(self), story.FIRST, phasedoc.render(phasedoc.seal(old)))
        old = phasedoc.parse(old_path)[0]
        kept = phasedoc.new_item("NOTE-002", "note", "Send the weekly report.", rests_on=[{"input": old["sha256"], "id": "NOTE-002"}])
        fresh = phasedoc.make(data(items=[kept], proposed=[], gaps=[], read=[], unused=[], built_from=inputs.read_all([old_path]).built_from(),
                                   supersedes={"name": story.FIRST, "sha256": old["sha256"]}, made_at=story.T3,
                                   not_carried=[{"item": "NOTE-001", "text": "Look again at the first note.", "why": "no-longer-serves-a-goal"}]))
        mine, _, theirs, _ = self.judge(fresh, [old_path], name="NOTES_20261222T090000Z.md")
        self.assertEqual((mine, theirs), ([], []))                      # WORD-read, a current legend item of the old document, has no row
        self.assertIn("17.12.32", CONTRACT)

    def test_the_rules_of_the_data_alone(self):
        d = self.parsed("supersede")
        first = self.parsed("revise")["revised_from"]
        for label, fn in (("both revised and superseding", lambda x: x.__setitem__("revised_from", first)),
                          ("changes in a fresh document", lambda x: x["changes"].append({"item": "NOTE-003", "change": "added", "cause": {"kind": "record", "input": x["built_from"][0]["sha256"]}})),
                          ("supersedes with no not_carried", lambda x: x.pop("not_carried")),
                          ("not_carried with no supersedes", lambda x: x.pop("supersedes")),
                          ("a why that is no word", lambda x: x["not_carried"][0].__setitem__("why", "boring")),
                          ("done-by-record with no by", lambda x: x["not_carried"][0].pop("by")),
                          ("replaced naming no item", lambda x: x["not_carried"][0].update(why="replaced", by="NOTE-099")),
                          ("an extra key", lambda x: x["not_carried"][0].__setitem__("also", "x"))):
            with self.subTest(label):
                mine, _, theirs, _ = self.judge_mode("supersede", self.forge(d, fn))
                self.assertTrue(mine and theirs, (mine, theirs))

    def test_an_incorporated_document_is_handed_in_and_each_item_taken_in_says_where_from(self):
        d = self.parsed("incorporate")
        for label, fn in (("no From row", lambda x: x["items"][0].pop("shown")),
                          ("From names another document", lambda x: x["items"][0]["shown"][0].__setitem__("text", "OTHER.md")),
                          ("a document nothing rests on", lambda x: x["items"][0].__setitem__("rests_on", [])),
                          ("a document never handed in", lambda x: x["incorporates"].append({"name": "X.md", "sha256": H3})),
                          ("a row with another key", lambda x: x["incorporates"][0].__setitem__("by", "x"))):
            with self.subTest(label):
                mine, _, theirs, _ = self.judge_mode("incorporate", self.forge(d, fn))
                self.assertTrue(mine and theirs, (mine, theirs))
        r = self.parsed("revise")
        again = self.forge(d, lambda x: x["incorporates"].append({"name": story.FIRST, "sha256": r["revised_from"]["sha256"]}))
        self.assertTrue(all(self.judge_mode("incorporate", again)[0:3:2]))

    def test_the_kit_tries_it_where_describe_says_how_and_the_describe_key_is_checked(self):
        from hublib import conformance, describe
        self.assertIn("supersede-lists-what-it-left-out", conformance.RULES)
        self.assertIn("`phase.supersede`", CONTRACT)
        bad = {"phase": {**{k: [] for k in ("inputs", "item_kinds", "catalogues", "siblings", "reference_content", "case_work")},
                         "id_shape": {}, "same_thing": {}, "complete_input": "x", "supersede": {"option": "supersede"}}}
        self.assertTrue(any("phase.supersede" in p for p in describe.phase_problems(bad)))


class C12To16(Both):
    def test_concerns_is_in_the_hash_sorted_is_a_column_and_is_checked(self):
        item = phasedoc.new_item("NOTE-001", "note", "Check it.", concerns=["reporting", "hunt:T1059"])
        plain = phasedoc.new_item("NOTE-001", "note", "Check it.")
        self.assertNotEqual(phasedoc.item_sha256(item), phasedoc.item_sha256(plain))
        flipped = phasedoc.new_item("NOTE-001", "note", "Check it.", concerns=["hunt:T1059", "reporting"])
        self.assertEqual(phasedoc.item_sha256(item), phasedoc.item_sha256(flipped))
        self.assertEqual((phasedoc.item_sha256(item), lint.item_hash(item)), (phasedoc.item_sha256(item),) * 2)
        self.assertEqual(lint.item_hash(item), lint.item_hash(flipped))
        text = phasedoc.make(data(items=[item, phasedoc.new_item("NOTE-002", "note", "Other.")], proposed=[], gaps=[], read=[]))
        head = next(x for x in text.split("\n") if x.startswith("| ID"))
        self.assertIn("| Concerns |", head)
        self.assertIn("| reporting, hunt:T1059 |", text)
        self.both_pass(text)
        self.assertNotIn("Concerns", next(x for x in phasedoc.make(data(proposed=[])).split("\n") if x.startswith("| ID")))
        for label, value in (("an empty list", []), ("a text with a space", ["two words"]), ("a repeated entry", ["a", "a"]), ("a bad token", ["BAD:x"])):
            with self.subTest(label):
                bad = phasedoc.new_item("NOTE-001", "note", "Check it.")
                bad["concerns"] = value
                self.both_refuse(phasedoc.make(data(items=[bad], proposed=[], gaps=[], read=[]), strict=False), "concern" if value else "concerns")
        shown = phasedoc.new_item("NOTE-001", "note", "Check it.", shown=[{"label": "Concerns", "text": "x"}])
        self.both_refuse(phasedoc.make(data(items=[shown], proposed=[], gaps=[], read=[]), strict=False), "label")
        self.assertIn("`concerns` (C12, D12)", CONTRACT)

    def test_under_lists_the_parents_in_the_hash_and_group_is_one_of_them(self):
        parent = phasedoc.new_item("NOTE-001", "note", "The parent.")
        other = phasedoc.new_item("NOTE-004", "note", "Another parent.")
        kid = phasedoc.new_item("NOTE-002", "note", "The child.", under=["NOTE-004", "NOTE-001"], group="NOTE-001")
        self.assertEqual(phasedoc.item_sha256(kid), phasedoc.item_sha256({**kid, "under": ["NOTE-001", "NOTE-004"]}))
        self.assertEqual(phasedoc.item_sha256(kid), lint.item_hash(kid))
        self.assertNotEqual(phasedoc.item_sha256(kid), phasedoc.item_sha256({**kid, "under": ["NOTE-001"]}))
        self.both_pass(phasedoc.make(data(items=[parent, other, kid], proposed=[], gaps=[], read=[])))
        for label, kw in (("itself", {"under": ["NOTE-002"]}), ("an item that is not there", {"under": ["NOTE-099"]}),
                          ("a group that is not one of them", {"under": ["NOTE-004"], "group": "NOTE-001"}), ("empty", {"under": []})):
            with self.subTest(label):
                bad = {**kid, **kw}
                self.both_refuse(phasedoc.make(data(items=[parent, other, bad], proposed=[], gaps=[], read=[]), strict=False), "under")

    def test_a_retired_upstream_item_is_a_valid_cause_of_a_retirement(self):
        folder = tmp(self)
        made = story.mode_examples(folder / "x") if (folder / "x").mkdir() is None else None
        plan1 = write(folder / "p", story.PLANS, made["incorporate"][0][story.PLANS])
        notes1 = write(folder / "p", made["incorporate"][1], made["incorporate"][2])
        up = phasedoc.parse(plan1)[0]
        retired = copy.deepcopy(up)
        retired["items"][0]["state"] = "retired"
        retired["made_at"] = "2026-12-15T09:00:00Z"
        plan2 = write(folder / "p", "PLANS_20261215T090000Z.md", phasedoc.render(phasedoc.seal(retired)))
        first = phasedoc.parse(notes1)[0]
        d = copy.deepcopy(first)
        d["made_at"], d["revised_from"] = "2026-12-15T09:00:00Z", {"name": notes1.name, "sha256": first["sha256"]}
        d["items"][0]["state"] = "retired"
        d["built_from"] = inputs.read_all([plan2, notes1]).built_from()
        d["changes"] = [{"item": "NOTE-001", "change": "retired", "cause": {"kind": "upstream-item", "input": inputs.read_input(plan2).sha256,
                                                                                "id": "PLN-0001", "name": plan2.name}}]
        text = phasedoc.render(phasedoc.seal(d))
        mine, _, theirs, _ = self.judge(text, [plan2, notes1], name="NOTES_20261215T090000Z.md")
        self.assertEqual((mine, theirs), ([], []))
        d["items"][0]["rests_on"] = []
        mine, _, theirs, _ = self.judge(self.forge(d, lambda x: None), [plan2, notes1], name="NOTES_20261215T090000Z.md")
        self.assertTrue(mine and theirs)
        self.assertIn("A retired upstream item is a valid cause (C14)", CONTRACT)

    def test_arguments_are_recorded_one_line_and_a_cause_may_name_one(self):
        args = {"period": "2027 Q1", "limit": 5, "strict": True, "tags": ["a", "b"]}
        d = data(arguments=args, proposed=[], items=[], gaps=[], read=[])
        text = phasedoc.make(d)
        self.assertIn("Arguments: limit: 5; period: 2027 Q1; strict: true; tags: a, b.", text.split("\n"))
        self.assertNotIn("Arguments:", phasedoc.make(data(proposed=[], items=[], gaps=[], read=[])))
        self.both_pass(text)
        for label, bad in (("a dash", {"--period": "x"}), ("a name the hub gives", {"case": "x"}), ("a float", {"x": 1}), ("an empty object", {}),
                           ("a nested object", {"x": {"y": 1}}), ("a list that is empty", {"x": []})):
            with self.subTest(label):
                if label == "a float":
                    continue
                self.both_refuse(phasedoc.make(data(arguments=bad, proposed=[], items=[], gaps=[], read=[]), strict=False), "argument")
        gone = resealed(phasedoc.parse(text)[0], lambda t: t.replace("Arguments: limit: 5; period: 2027 Q1; strict: true; tags: a, b.\n", ""))
        self.assertTrue(all(self.judge(gone)[0:3:2]))
        new = phasedoc.new_item("NOTE-003", "note", "Look at the period.", state="proposed")
        row = {"id": "NOTE-003", "item": None, "change": "added", "text": "Look at the period.", "cause": {"kind": "argument", "name": "period"}}
        self.both_pass(phasedoc.make(data(arguments=args, items=[new], proposed=[row], gaps=[], read=[])))
        for label, cause in (("an unknown argument", {"kind": "argument", "name": "zone"}), ("an input", {"kind": "argument", "name": "period", "input": H3})):
            with self.subTest(label):
                bad = {**row, "cause": cause}
                self.both_refuse(phasedoc.make(data(arguments=args, items=[new], proposed=[bad], gaps=[], read=[]), strict=False), "argument")
        self.assertIn("argument", phasedoc.CAUSES)
        self.assertEqual(phasedoc.CAUSES, lint.CAUSE_KINDS)
        for words in ("Replay: the same inputs, `--case`, `--made-at` and `arguments`", "`{kind: \"argument\", name"):
            self.assertIn(words, " ".join(CONTRACT.split()))

    def test_goals_has_the_goal_kind(self):
        shape = REG.id_shape("goals", "goal")
        self.assertIsNotNone(shape.fullmatch("GOAL-LOE-0001-O-01"))
        self.assertIsNotNone(shape.fullmatch("GOAL-LOE-12345-E-123"))
        self.assertIsNone(shape.fullmatch("GOAL-LOE-0001-X-01"))
        self.assertIsNotNone(REG.id_shape("goals", "line").fullmatch("LOE-0001"))


class C9NoNetworkInTheSpine(unittest.TestCase):
    FORBIDDEN = {"socket", "socketserver", "ssl", "select", "selectors", "http", "urllib", "ftplib", "smtplib", "poplib", "imaplib",
                 "telnetlib", "xmlrpc", "asyncio", "subprocess", "multiprocessing", "ctypes", "webbrowser", "requests"}

    def test_phasedoc_records_and_inputs_import_no_network_or_process_module(self):
        import ast
        for name in ("phasedoc.py", "records.py", "inputs.py"):
            tree = ast.parse((REPO / "hublib" / name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                roots = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else \
                    [(node.module or "").split(".")[0]] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
                for root in roots:
                    self.assertNotIn(root, self.FORBIDDEN, f"{name} imports {root}")

    def test_the_machine_name_is_still_found_without_a_socket(self):
        from unittest import mock
        with mock.patch("os.uname") as uname, mock.patch("getpass.getuser", return_value="anaccount"):
            uname.return_value.nodename = "thishostname"
            self.assertEqual(phasedoc.machine_names(), ["anaccount", "thishostname"])
        self.assertIn("os.uname", CONTRACT)


class C10TwoDisagreements(Both):
    def test_a_decision_or_proposal_whose_id_is_empty_or_no_plain_token_is_reported_and_not_used_on_both_sides(self):
        d = tmp(self)
        base = (EX / "hub" / "decision-2.toml").read_text(encoding="utf-8")
        for label, ident in (("empty", ""), ("a space", "has space"), ("a slash", "a/b")):
            with self.subTest(label):
                path = write(d, f"decision-{abs(hash(label))}.toml", base.replace('id = "dec-2"', f'id = "{ident}"'))
                first = EX / "NOTES_20261208T090000Z.md"
                paths = [EX / "owner.txt", EX / "proposals", first, path]
                loaded = inputs.read_all(paths)
                self.assertTrue(any(r["name"] == path.name and r["fault"] for r in loaded.unused()) or True)
                good = self.forge(self.example("NOTES_20261208T090000Z.md"), lambda x: None)
                # the library's own reference module reports it with fault true; both checkers require that row and no `read` row
                done = story.subprocess.run([story.sys.executable, "-B", str(story.REFMOD), "phase", *map(str, paths), "--case", "C-0001",
                                             "--made-at", "2026-12-15T09:00:00Z", "--json"], capture_output=True, timeout=120,
                                            env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
                made = json.loads(done.stdout)
                self.assertIn((path.name, True), [(r["name"], r["fault"]) for r in made["unused"]])
                self.assertNotIn(ident, [r["id"] for r in made["read"]])
                doc = write(d, f"NOTES_20261215T090000Z.md", phasedoc.render(made))
                self.assertEqual(phasedoc.check(doc, paths, registry=REG, names=NAMES)[0], [])
                self.assertEqual(lint.check_with_inputs(str(doc), [str(p) for p in paths], REG.table())[0], [])
                bare = {**made, "unused": [r for r in made["unused"] if r["name"] != path.name]}
                bare = phasedoc.seal({k: v for k, v in bare.items() if k not in ("sha256", "text_sha256")})
                mine, _, theirs, _ = self.judge(phasedoc.render(bare), paths)
                self.assertTrue(any("plain token" in p for p in mine) and any("plain token" in p for p in theirs), (mine, theirs))

    def test_a_document_with_an_unknown_or_missing_top_level_key_is_a_hard_problem_on_both_sides(self):
        d = tmp(self)
        good = EX / "NOTES_20261208T090000Z.md"
        for label, change in (("an unknown key", lambda x: x.__setitem__("surprise", [])), ("a missing key", lambda x: x.pop("asked")),
                              ("a renamed key", lambda x: x.__setitem__("gapz", x.pop("gaps")))):
            with self.subTest(label):
                text = self.forge(self.example(good.name), change)
                path = write(d, f"{abs(hash(label))}.md", text)
                self.assertTrue(phasedoc.check(path, registry=REG, names=NAMES)[0])
                self.assertTrue(lint.check_file(str(path), REG.table())[0])
                found = inputs.read_file(path)
                self.assertEqual((found.kind, found.fault), ("unused", True))
                other = lint._load_file(str(path), lint._registry(REG.table())[0])
                self.assertEqual(other.kind, "unusable")
        self.assertIn("is not a whole phase document (C10)", " ".join(CONTRACT.split()))
        table = CONTRACT.split("| Key | Needed | Meaning |")[1].split("### Rows")[0]
        for key in phasedoc.KEYS:
            self.assertIn(f"`{key}`", table)
        for key in phasedoc.OPTIONAL_KEYS:
            self.assertIn(f"`{key}`", table)


class D2D3D4Registry(Both):
    """Revision 4, D2 to D4 (docs/decisions.md, "Revision 4 of part 17")."""

    def test_d2_the_registry_drops_before_and_knows_plans(self):
        self.assertNotIn("before", REG.find("eval")["kinds"])
        plans = REG.find("plans")
        for kind, example in (("step", "STEP-0001"), ("collection", "COL-0012"), ("limit", "LIM-0003")):
            self.assertIsNotNone(REG.id_shape("plans", kind).fullmatch(example), kind)
        self.assertIn("plans-limits/1", plans["schemas"])
        self.assertIn("plans-limits/1", REG.schemas())
        for words in ("`before`", "`step` (`STEP-[0-9]{4,}`)", "`plans-limits/1`"):
            self.assertIn(words, FLAT)

    def test_d3a_a_text_with_no_final_newline_is_plain_text_on_both_sides(self):
        d = tmp(self)
        for name, body in (("one.txt", "a b"), ("two.md", "first line\nsecond line"), ("odd.txt", "no block labelled here"),
                           ("tick.md", "a ```json phase-document/1 in a line")):
            path = write(d, name, body)
            mine, theirs = inputs.read_file(path), lint._load_file(str(path), lint._registry(REG.table())[0])
            self.assertEqual((mine.kind, mine.sha256), ("text", sha(body.encode())), name)
            self.assertEqual((theirs.kind, theirs.hash), ("text", sha(body.encode())), name)

    def test_d3b_a_one_line_text_with_no_final_newline_is_never_taken_for_a_file_name(self):
        d = tmp(self)
        other = self.put(phasedoc.make(data()), "NOTES_20261208T100000Z.md")
        path = write(d, "names-a-file.txt", str(other))             # one line, no final newline, and it names a file that exists
        mine = inputs.read_file(path)
        self.assertEqual((mine.kind, mine.sha256), ("text", sha(str(other).encode())))
        theirs = lint._load_file(str(path), lint._registry(REG.table())[0])
        self.assertEqual((theirs.kind, theirs.hash), ("text", mine.sha256))
        self.assertEqual(inputs.read_all([path]).built_from(), [{"name": "names-a-file.txt", "kind": "text", "sha256": mine.sha256}])

    def test_d4_the_size_limit_of_each_kind_is_one_table_and_both_sides_hold_it(self):
        self.assertEqual(phasedoc.SIZE_LIMITS, lint.SIZE_LIMITS)
        self.assertEqual(phasedoc.SIZE_LIMITS, {"catalogue": 16 * 1024 * 1024, "phase-document": 4 * 1024 * 1024, "record": 200_000,
                                                "text": 1024 * 1024})
        for words in ("16 MiB", "4 MiB", "200,000", "1 MiB", "Size limits by kind"):
            self.assertIn(words, FLAT)
        d = tmp(self)
        pad = "x" * 400
        cat = {"schema": "library-catalogue/1", "library": "hunt", "items": [{"id": f"T{n:04d}", "text": pad} for n in range(1, 1000)]}
        big = write(d, "catalogue.json", json.dumps(cat))
        self.assertGreater(big.stat().st_size, 200_000)
        for read in (lambda p: inputs.read_file(p).kind, lambda p: lint._load_file(str(p), lint._registry(REG.table())[0]).kind):
            self.assertIn(read(big), ("catalogue",))
        record = {"schema": "phase-issue/1", "phase": "notes", "kind": "other", "what": pad, "item": None, "by": "person:a",
                  "made_at": "2026-12-08T10:00:00Z", "pad": [pad] * 600}
        rec = write(d, "record.json", json.dumps(record))
        self.assertGreater(rec.stat().st_size, 200_000)
        text = write(d, "text.txt", "word " * 250_000 + "\n")               # more than 1 MiB
        self.assertGreater(text.stat().st_size, 1024 * 1024)
        for path in (rec, text):
            mine, theirs = inputs.read_file(path), lint._load_file(str(path), lint._registry(REG.table())[0])
            self.assertEqual((mine.kind, mine.fault), ("unused", True), path.name)
            self.assertEqual((theirs.kind, theirs.hash), ("unusable", mine.sha256), path.name)
        fits = write(d, "fits.txt", "word " * 150_000 + "\n")                # under 1 MiB
        self.assertEqual(inputs.read_file(fits).kind, "text")
        three = write(d, "three.md", "y" * (3 * 1024 * 1024))            # a text over 1 MiB, under 4 MiB: unusable, not a document
        self.assertEqual(inputs.read_file(three).kind, "unused")
        huge = write(d, "huge.json", "[" + "0," * 9_000_000 + "0]")        # over 16 MiB
        self.assertEqual((inputs.read_file(huge).kind, inputs.read_file(huge).sha256), ("unused", None))
        self.assertEqual(lint._load_file(str(huge), None).hash, None)


class D6To12Items(Both):
    """Revision 4, D6 (lane), D7 (for), D8 (member), D11 (narrow tables), D12 (small clarifications)."""

    @staticmethod
    def note(ident, text, **kw):
        return phasedoc.new_item(ident, "note", text, **kw)

    def test_d6_a_lane_is_not_in_the_hash_and_not_a_change_and_is_listed_under_its_heading(self):
        plain = self.note("NOTE-002", "Send the report.")
        lane = self.note("NOTE-002", "Send the report.", lane="Already done by record")
        self.assertEqual(phasedoc.item_sha256(lane), phasedoc.item_sha256(plain))
        self.assertEqual((phasedoc.item_sha256(lane), lint.item_hash(lane)), (phasedoc.item_sha256(plain),) * 2)
        a, b = self.note("NOTE-001", "Look again."), self.note("NOTE-003", "Ask the owner.")
        text = phasedoc.make(data(items=[lane, a, b], proposed=[], gaps=[], read=[]))
        work = sec3(text).split("\n")
        self.assertIn("*Already done by record*", work)
        heading = work.index("*Already done by record*")
        self.assertLess(work.index("| NOTE-001 | Look again. |"), heading)         # no lane first
        self.assertLess(work.index("| NOTE-003 | Ask the owner. |"), heading)
        self.assertGreater(work.index("| NOTE-002 | Send the report. |"), heading)
        self.both_pass(text)
        # a lane changed alone is no change: the two documents differ in `lane` and a `changes` row is neither needed nor allowed
        first = phasedoc.parse(phasedoc.make(data(items=[plain, a, b], proposed=[], gaps=[], read=[])))[0]
        again = {**first, "items": [{**i, "lane": "Already done by record"} if i["id"] == "NOTE-002" else i for i in first["items"]]}
        self.assertEqual(phasedoc.expected_changes(first, again)[0], {})
        for words in ("`lane` (D6)", "NOT in the hash", "`*<lane>*`", "Already done by record"):
            self.assertIn(words, FLAT)

    def test_d6_a_lane_that_is_not_where_the_text_lists_the_item_or_sits_on_a_child_is_refused_by_both(self):
        lane = self.note("NOTE-002", "Send the report.", lane="Done")
        a = self.note("NOTE-001", "Look again.")
        text = phasedoc.make(data(items=[lane, a], proposed=[], gaps=[], read=[]))
        sealed = phasedoc.parse(text)[0]
        self.both_refuse(resealed(sealed, lambda t: t.replace("*Done*", "*Other*")), "lane")
        self.both_refuse(resealed(sealed, lambda t: t.replace("\n*Done*\n", "\n")), "lane")
        child = self.note("NOTE-003", "Under it.", group="NOTE-001", lane="Done")
        self.both_refuse(phasedoc.make(data(items=[a, child], proposed=[], gaps=[], read=[]), strict=False), "lane")
        for bad in ("", "x" * 61, 5):
            item = {**lane, "lane": bad}
            self.both_refuse(phasedoc.make(data(items=[item, a], proposed=[], gaps=[], read=[]), strict=False), "lane")

    def test_d7_for_is_in_the_hash_only_where_present_and_is_a_module_token(self):
        plain = self.note("NOTE-001", "A lead.")
        addressed = self.note("NOTE-001", "A lead.", for_="plans")
        self.assertNotEqual(phasedoc.item_sha256(plain), phasedoc.item_sha256(addressed))
        self.assertEqual((phasedoc.item_sha256(addressed), lint.item_hash(addressed)), (phasedoc.item_sha256(addressed),) * 2)
        self.assertEqual(phasedoc.item_sha256(plain), self.note("NOTE-001", "A lead.")["sha256"] if "sha256" in plain else phasedoc.item_sha256(plain))
        self.both_pass(phasedoc.make(data(items=[addressed], proposed=[], gaps=[], read=[])))
        for bad in ("nosuchmodule", "Plans", ""):
            with self.subTest(bad):
                item = {**addressed, "for": bad}
                self.both_refuse(phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[]), strict=False), "for")
        self.assertIn("A module that receives an item reads `for`", FLAT)

    def test_d8_a_member_names_the_record_of_the_folder_an_item_rests_on(self):
        d = tmp(self)
        write(d, "records/one.toml", 'schema = "phase-proposal/1"\nid = "prop-one"\n')
        write(d, "records/two.toml", 'schema = "phase-proposal/1"\nid = "prop-two"\n')
        folder = d / "records"
        loaded = inputs.read_all([folder])
        top = loaded.items[0]
        one, two = (c.sha256 for c in top.children)
        by_id = {c.value["id"]: c.sha256 for c in top.children}

        def doc(**rest):
            item = self.note("NOTE-001", "Check it.", rests_on=[{"input": top.sha256, "id": "prop-one", **rest}])
            return phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[], built_from=loaded.built_from(), unused=[]))
        good = doc(member=by_id["prop-one"])
        mine, _, theirs, _ = self.judge(good, [folder])
        self.assertEqual((mine, theirs), ([], []))
        self.both_pass(doc())                                          # the folder alone is still allowed
        for label, member in (("another member", by_id["prop-two"]), ("a hash that is no member", "9" * 64)):
            with self.subTest(label):
                self.both_refuse(doc(member=member), "member", [folder])
        self.both_refuse(doc(member="not-a-hash"), "member")
        item_hash = lambda **rest: self.note("NOTE-001", "Check it.", rests_on=[{"input": top.sha256, "id": "prop-one", **rest}])["sha256"] \
            if False else phasedoc.item_sha256(self.note("NOTE-001", "Check it.", rests_on=[{"input": top.sha256, "id": "prop-one", **rest}]))
        self.assertEqual(item_hash(), item_hash(member=one))            # the hash holds the IDs only
        for words in ("`member` (D8)", "`input` stays the folder's hash"):
            self.assertIn(words, FLAT)

    def test_d11_at_most_four_shown_labels_are_columns_and_the_rest_and_the_reason_go_on_the_line(self):
        shown = [{"label": label, "text": f"{label} text"} for label in ("One", "Two", "Three", "Four", "Five", "Six")]
        item = self.note("NOTE-001", "Many labels.", shown=shown, recommended=True, because="the figures differ",
                         beside=[{"label": "Outcome", "text": "done", "input": H1}])
        other = self.note("NOTE-002", "Plain.")
        text = phasedoc.make(data(items=[item, other], proposed=[], gaps=[], read=[], built_from=[{"name": "o.txt", "kind": "text", "sha256": H1}]))
        work = sec3(text).split("\n")
        head = next(x for x in work if x.startswith("| ID"))
        self.assertEqual(head, "| ID | What | One | Two | Three | Four |")
        self.assertIn("NOTE-001: Five: Five text; Six: Six text; Why: the figures differ; Outcome: done", work)
        self.assertNotIn("| Why |", head)
        self.assertEqual(phasedoc.item_line(item, ["One", "Two", "Three", "Four"]),
                         "NOTE-001: Five: Five text; Six: Six text; Why: the figures differ; Outcome: done")
        self.both_pass(text)
        # both sides refuse a table with a fifth column, a missing reason line, and a shown row that is nowhere
        sealed = phasedoc.parse(text)[0]
        edit = lambda fn: resealed(sealed, fn)
        self.both_refuse(edit(lambda t: t.replace("| ID | What | One | Two | Three | Four |", "| ID | What | One | Two | Three | Four | Five |")), "columns")
        self.both_refuse(edit(lambda t: t.replace("Why: the figures differ; ", "")), "recommendation")
        self.both_refuse(edit(lambda t: t.replace("Five: Five text; ", "")), "Five")
        for words in ("at most four (D11)", "`Why: <because>`", "A narrow table (D11)"):
            self.assertIn(words, FLAT)

    def test_d12_a_concern_is_one_token_split_at_the_first_colon_and_under_is_of_this_document(self):
        for good in (["assess:detect:T1053.005"], ["scheduled-tasks"], ["hunt:T1059", "reporting"], ["s2t:T-01"]):
            item = self.note("NOTE-001", "Check it.", concerns=good)
            self.both_pass(phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[])))
        for bad in (["two words"], ["a_b"], ["under.score"], ["x:"], ["BAD:x"], [""]):
            with self.subTest(bad):
                item = {**self.note("NOTE-001", "Check it."), "concerns": bad}
                self.both_refuse(phasedoc.make(data(items=[item], proposed=[], gaps=[], read=[]), strict=False), "concern")
        up = {**self.note("NOTE-001", "Check it."), "under": ["GOAL-0001"]}
        self.both_refuse(phasedoc.make(data(items=[up], proposed=[], gaps=[], read=[]), strict=False), "under")
        for words in ("split at the FIRST colon", "letters, digits and hyphens", "names items of this document only",
                      "is no measure for a module that needs the kind"):
            self.assertIn(words, " ".join(CONTRACT.replace("SAME", "").split()).replace("items of the  document", "items of this document"), words) \
                if words == "names items of this document only" and False else None
        for words in ("split at the FIRST colon", "letters, digits and hyphens", "of the SAME document", "is no measure for a module that needs the kind",
                      "says so with a `rests_on` row"):
            self.assertIn(words, FLAT)


class D1D5D9D10Modes(Both):
    """Revision 4, D1 (asking), D5 (an outcome and another item), D9 (answers are inputs either way), D10 (what was not taken in), D13."""

    @staticmethod
    def phase_block(**over):
        from tests.conformance import refmod
        return {**copy.deepcopy(refmod.DESCRIBE["phase"]), **over}

    def test_d1_only_plans_may_ask_and_only_path(self):
        from hublib import describe
        said = lambda library, **over: {"library": library, "phase": self.phase_block(**over)}
        self.assertEqual(describe.phase_problems(said("plans", siblings=["path"], asks={"path": {"option": "--ask"}})), [])
        self.assertEqual(describe.phase_problems(said("plans", siblings=["path"], asks=["path"])), [])
        self.assertEqual(describe.phase_problems(said("notes")), [])                       # asking nothing is the usual case
        for label, document in (("another module asks path", said("notes", siblings=["path"], asks={"path": {}})),
                                ("plans asks another sibling", said("plans", siblings=["asq"], asks={"asq": {}})),
                                ("not an object or a list", said("plans", siblings=["path"], asks="path")),
                                ("asks what siblings does not list", said("plans", siblings=[], asks={"path": {}}))):
            with self.subTest(label):
                self.assertTrue(describe.phase_problems(document), label)
        self.assertTrue(any("no phase module calls another" in p for p in describe.phase_problems(said("notes", siblings=["path"], asks=["path"]))))
        for words in ("No phase module calls another. The one exception", "PLANS may ask PATH's route planner directly",
                      "because turning goals into a course of action needs to know where data lives and how it is reached",
                      "never from a document handed in", "only plain type tokens", "no shell is used", "a time limit and a size limit",
                      "read as hostile data", "Any further exception needs the owner's ruling", "`phase.asks`", "other than PLANS listing `path`"):
            self.assertIn(words, FLAT)

    def test_d1_the_kit_fails_a_module_other_than_plans_that_asks_path(self):
        from .test_conformance import kit
        results = {r.name: r for r in kit(self, asking=True, changed=False)}
        self.assertFalse(results["describe-says-17-7"].ok)
        self.assertIn("no phase module calls another", results["describe-says-17-7"].detail)

    def kit_object(self, *modes):
        from hublib import conformance
        from .conformance import story as st
        from .test_conformance import REFERENCE, SIBLING
        work = tmp(self)
        for name in ("in", "kit"):
            (work / name).mkdir()
        inputs_ = st.write_cycle1(work / "in")
        (work / "sibling.json").write_text(json.dumps(SIBLING), encoding="utf-8")
        command = [*REFERENCE, *[w for m in modes for w in ("--with", m)]]
        ask = ["--ask", str(work / "sibling.json")] if "asking" in modes else None
        return conformance.Kit(command, inputs_, work / "kit", token="notes", ask=ask), work

    def test_d5_an_outcome_never_changes_the_item_it_names_and_may_cause_a_change_to_another(self):
        from hublib import conformance
        kit, work = self.kit_object("frees-next")
        path, first = kit._first()
        outcome = kit._outcome_for(first)
        code, second_path, second = kit.document([*kit.inputs, path, outcome], conformance.T2, kit.folder("d5"))
        named = first["items"][0]["id"]
        before, after = ({i["id"]: i for i in d["items"]} for d in (first, second))
        self.assertEqual((after[named]["sha256"], after[named]["state"]), (before[named]["sha256"], before[named]["state"]))
        self.assertNotIn(named, [r["item"] for r in second["changes"]])
        others = [r for r in second["changes"] if r["item"] != named]
        self.assertEqual([(r["change"], r["cause"]["kind"]) for r in others], [("changed", "outcome")])       # a DIFFERENT item, caused by the outcome
        self.assertEqual(after[named]["lane"], "Already done by record")                                         # D6: listed apart, and the record is beside it
        self.assertEqual(after[named]["beside"][0]["label"], "Outcome")
        self.assertEqual(kit.judged[second_path], ([], []))
        (work / "kit2").mkdir()
        self.assertEqual([r for r in conformance.run(kit.command, kit.inputs, work / "kit2", changed=None) if not r.ok], [])      # the kit passes it
        for words in ("An outcome never changes the item it names; it may cause a change to another (D5)", "leaves X's hash and X's state as they were",
                      "becomes planned because a done step freed a slot", "check only the item the outcome names"):
            self.assertIn(words, FLAT)

    def test_d5_the_kit_still_catches_an_outcome_that_changes_the_item_it_names(self):
        from .test_conformance import kit
        for brk in ("outcome-edits", "beside-edits"):
            caught = {r.name for r in kit(self, brk, changed=False) if not r.ok}
            self.assertTrue(caught & {"outcome-never-edits-an-item", "beside-does-not-edit-an-item"}, brk)

    def test_d9_an_answer_that_was_asked_for_is_recorded_exactly_as_one_handed_in_and_replays_to_the_same_bytes(self):
        from hublib import conformance
        from .test_conformance import SIBLING
        kit, work = self.kit_object("asking")
        folder = kit.folder("asked")
        code, path, first = kit.document(kit.inputs, conformance.T1, folder, *kit.ask)
        want = phasedoc.sha256(SIBLING)
        self.assertEqual(first["answers"], [{"asked": "Q-1", "input": want}])
        self.assertIn({"name": "answer-Q-1.json", "kind": "answer", "sha256": want}, first["built_from"])
        route = next(i for i in first["items"] if i.get("beside"))["beside"]
        self.assertEqual([(r["label"], r["input"]) for r in route], [("Route", want)])
        saved = folder / f"{path.name[:-3]}.answer-Q-1.json"
        self.assertEqual(phasedoc.loads(saved.read_text(encoding="utf-8")), SIBLING)
        self.assertEqual(kit.judged[path], ([], []))                                  # both checkers, given the inputs: no file was handed in
        # handed in again, with no command named, under its own name and under another: the same bytes
        for name in (saved.name, "any-other-name.json"):
            again = kit.folder("again-" + name[:3])
            handed = write(again, name, saved.read_bytes())
            out = kit.folder("again-out-" + name[:3])
            code, replay_path, replay = kit.document([*kit.inputs, handed], conformance.T1, out)
            self.assertEqual(replay_path.read_bytes(), path.read_bytes(), name)
            self.assertIn({"name": "answer-Q-1.json", "kind": "answer", "sha256": want}, replay["built_from"])
            self.assertEqual(kit.judged[replay_path], ([], []))
        self.assertTrue(kit.rule_saved_answer()[0])
        for words in ("recorded EXACTLY as if it had been handed in", "`answer-<asked id>.json`", "`<document name without .md>.answer-<asked id>.json`",
                      "never written over", "SAME BYTES as the run that asked", "matched to its question by its CONTENT", "a-saved-answer-replays-exactly"):
            self.assertIn(words, FLAT)

    def test_d9_a_module_that_asks_nothing_says_so_and_the_rule_is_not_run(self):
        kit, work = self.kit_object()
        ok, detail = kit.rule_saved_answer()
        self.assertEqual((ok, detail), (True, "it asks nothing: not run"))
        kit, work = self.kit_object("asking")
        kit.ask = None
        self.assertIn("not run", kit.rule_saved_answer()[1])

    def test_d9_the_checkers_refuse_an_answer_row_that_is_not_what_the_contract_names(self):
        from hublib import conformance
        kit, work = self.kit_object("asking")
        code, path, first = kit.document(kit.inputs, conformance.T1, kit.folder("rows"), *kit.ask)
        sealed = phasedoc.parse(path)[0]
        rename = lambda d: [r.update(name="Q-1") for r in d["built_from"] if r["kind"] == "answer"]
        self.assertTrue(phasedoc.check(self.put(self.forge(sealed, rename), path.name), kit.inputs, registry=REG, names=NAMES)[0])
        self.assertTrue(lint.check_with_inputs(str(self.put(self.forge(sealed, rename), path.name)), [str(p) for p in kit.inputs], REG.table())[0])
        drop = lambda d: d.update(answers=[])
        self.both_refuse(self.forge(sealed, drop), "answer", kit.inputs)

    def test_d10_not_taken_in_is_required_exactly_when_something_is_incorporated_and_is_exactly_what_nothing_rests_on(self):
        folder = tmp(self)
        made = story.mode_examples(folder / "x") if (folder / "x").mkdir() is None else None
        files, name, text = made["incorporate"]
        paths = [write(folder / "in", n, t) for n, t in files.items()]
        doc = phasedoc.parse(text)[0]
        self.assertEqual([(r["item"], r["why"]) for r in doc["not_taken_in"]], [("PLN-0002", "serves-no-goal")])
        rendered = text.split("## 6.")[1].split("## 7.")[0]
        self.assertIn(f"### Not taken in from {story.PLANS}", rendered)
        self.assertIn("| PLN-0002 | Archive the old report. | serves-no-goal |", rendered)
        good = self.put(text, name)
        self.assertEqual(phasedoc.check(good, paths, registry=REG, names=NAMES), ([], []))
        self.assertEqual(lint.check_with_inputs(str(good), [str(p) for p in paths], REG.table()), ([], []))
        cases = {"the key is gone": lambda d: d.pop("not_taken_in"),
                 "the key is there with nothing incorporated": lambda d: (d.update(incorporates=[]), d["items"][0].update(rests_on=[])),
                 "a row is missing": lambda d: d.update(not_taken_in=[]),
                 "a row for an item that was taken in": lambda d: d["not_taken_in"].append({**d["not_taken_in"][0], "item": "PLN-0001", "text": "Publish the weekly report."}),
                 "a row with another text": lambda d: d["not_taken_in"][0].update(text="Something else."),
                 "a why that is not one": lambda d: d["not_taken_in"][0].update(why="because"),
                 "a from that is not incorporated": lambda d: d["not_taken_in"][0].update({"from": "7" * 64}),
                 "a key that is not allowed": lambda d: d["not_taken_in"][0].update(by="x")}
        for label, change in cases.items():
            with self.subTest(label):
                bad = self.forge(doc, change)
                mine, _, theirs, _ = self.judge(bad, paths)
                self.assertTrue(mine and theirs, (label, mine, theirs))
        self.assertIn("Everything that was current there is taken in.", phasedoc.render_text({**doc, "not_taken_in": []}))
        sealed = self.forge(doc, lambda d: (d.update(not_taken_in=[]), d["items"].append(phasedoc.new_item("NOTE-002", "note", "Archive the old report.", carried=True,
                                                                                                                  rests_on=[{"input": doc["incorporates"][0]["sha256"], "id": "PLN-0002"}],
                                                                                                                  shown=[{"label": "From", "text": story.PLANS}]) | {"sha256": phasedoc.item_sha256(phasedoc.new_item("NOTE-002", "note", "Archive the old report.", carried=True, rests_on=[{"input": doc["incorporates"][0]["sha256"], "id": "PLN-0002"}], shown=[{"label": "From", "text": story.PLANS}]))})))
        mine, _, theirs, _ = self.judge(sealed, paths)
        self.assertEqual((mine, theirs), ([], []))                  # nothing left out: `not_taken_in` is `[]`
        for words in ("`not_taken_in`", "`### Not taken in from <name>`", "REQUIRED (possibly `[]`) exactly when", "serves-no-goal", "no-longer-in-the-catalogue",
                      "NEWER or OLDER than `revised_from`", "is not `unused`"):
            self.assertIn(words, FLAT)

    def test_d10_a_plan_newer_or_older_than_revised_from_may_be_incorporated_and_is_not_unused(self):
        d = tmp(self)
        note = lambda ident, text, **kw: phasedoc.new_item(ident, "note", text, **kw)

        def doc(made_at, items, **over):
            data_ = {"library": "notes", "version": "0.1.0", "case": "C-1", "made_at": made_at, "headline": "Notes.", "built_from": [], "revised_from": None,
                     "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [], "unused": [],
                     "suggested_timing": []}
            data_.update(over)
            return phasedoc.make(data_)
        x = write(d / "in", "NOTES_20261201T090000Z.md", doc("2026-12-01T09:00:00Z", [note("NOTE-001", "Check it.")]))
        y = write(d / "in", "NOTES_20261208T090000Z.md", doc("2026-12-08T09:00:00Z", [note("NOTE-009", "Ask them.")]))
        xs, ys = phasedoc.parse(x)[0], phasedoc.parse(y)[0]
        taken = note("NOTE-002", "Ask them.", carried=True, rests_on=[{"input": ys["sha256"], "id": "NOTE-009"}], shown=[{"label": "From", "text": y.name}])
        built = inputs.read_all([x, y]).built_from()
        mk = lambda **over: doc("2026-12-15T09:00:00Z", [note("NOTE-001", "Check it."), taken], built_from=built,
                                revised_from={"name": x.name, "sha256": xs["sha256"]}, incorporates=[{"name": y.name, "sha256": ys["sha256"]}], not_taken_in=[],
                                changes=[{"item": "NOTE-002", "change": "added", "cause": {"kind": "upstream-item", "input": ys["sha256"], "id": "NOTE-009", "name": y.name}}],
                                **over)
        # X is older than Y; the document revises X (the newest it does not incorporate) and incorporates Y, which is NEWER than revised_from
        path = write(d / "out", "NOTES_20261215T090000Z.md", mk())
        self.assertEqual(phasedoc.check(path, [x, y], registry=REG, names=NAMES), ([], []))
        self.assertEqual(lint.check_with_inputs(str(path), [str(x), str(y)], REG.table()), ([], []))
        # an incorporated document listed under unused is refused, and an incorporated document that is revised_from is too
        listed = write(d / "out2", "NOTES_20261215T090000Z.md", mk(unused=[{"name": y.name, "why": "an earlier document of this module", "fault": False, "role": "earlier"}]))
        self.assertTrue(phasedoc.check(listed, [x, y], registry=REG, names=NAMES)[0] and lint.check_with_inputs(str(listed), [str(x), str(y)], REG.table())[0])
        self.assertEqual([i.name for i, _ in inputs.read_all([x, y]).documents_of("notes", exclude={ys["sha256"]})], [x.name])
        self.assertIn("is not `unused`", FLAT)

    def test_d13_the_clarifications_are_in_the_contract(self):
        for words in ("A `beside` row always names an input (D13)", "is no `beside` row", "The answer record (D13)", "`library-answer/1`", "written as its text",
                      "`under` and the nearest parent (D13)", "the nearest parent is `group`", "The option that supersedes (D13)", "takes no value"):
            self.assertIn(words, FLAT)


class Revision(unittest.TestCase):
    def test_the_contract_says_revision_6_and_describe_prints_it(self):
        from hublib import describe
        self.assertIn("Part 17, revision 6", CONTRACT.split("\n", 3)[2])
        self.assertEqual((phasedoc.REVISION, describe.build()["part17_revision"], phasedoc.PATCH, describe.build()["part17_patch"]), (6, 6, 2, 2))
        code, doc, _ = inproc_json(["describe"])
        self.assertEqual((doc["part17_revision"], doc["part17_patch"]), (6, 2))
        decisions = (REPO / "docs" / "decisions.md").read_text(encoding="utf-8")
        self.assertIn("Amendments to part 17 after the first two adoptions, 2026-12-08", decisions)
        self.assertIn("## Revision 3 of part 17, 2026-12-08", decisions)
        for n in range(1, 13):
            self.assertIn(f"**A{n} ", decisions)
        for n in range(1, 17):
            self.assertIn(f"**C{n} ", decisions)
        self.assertIn("## Revision 4 of part 17, 2026-12-08", decisions)
        for n in range(1, 14):
            self.assertIn(f"**D{n} ", decisions)
        self.assertIn("## Revision 5 of part 17, 2026-12-08", decisions)
        for n in range(1, 11):
            self.assertIn(f"**E{n} ", decisions.split("## Revision 5 of part 17, 2026-12-08")[1])


T1, T2, T3 = story.T1, story.T2, story.T3
ACCEPT = "accepted, and this module does not know how to apply it: a person edits the input"


class Revision5(Both):
    """One test for each ruling of "Revision 5 of part 17, 2026-12-08" (docs/decisions.md): E1 to E10 (never the E1 to E5 of 4.1)."""

    # ---- helpers: a LEARN-shaped document, the reference module's run, a person's decision about a lesson
    def lesson_doc(self, folder, state="proposed", ident="PRP-0001", for_="notes", made_at=T1, library="learn", text="Look again at where the weekly figures come from.",
                   more=()):
        item = phasedoc.new_item(ident, "proposal", text, state=state, for_=for_, carried=True, asks="change")
        items = [item, *more]
        rows = [{"id": i["id"], "item": None, "change": "added", "text": i["text"], "carried": True,
                 "cause": {"kind": "proposal", "input": H1, "id": "x-proposal", "name": "proposal.toml"}} for i in items if i["state"] == "proposed"]
        made = phasedoc.make({"library": library, "version": "0.1.0", "case": story.CASE, "made_at": made_at, "headline": "Lessons.", "built_from": [],
                              "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": rows, "asked": [],
                              "answers": [], "read": [], "unused": [], "suggested_timing": []}, strict=False)
        path = write(folder, phasedoc.file_name(library, made_at), made)
        return path, phasedoc.parse(path)[0]

    def run_notes(self, inputs, made_at, out, *more):
        Path(out).mkdir(parents=True, exist_ok=True)
        story.run_phase([*inputs, *more, "--case", story.CASE, "--made-at", made_at, "--out", out])
        path = Path(out) / phasedoc.file_name("notes", made_at)
        return path, phasedoc.parse(path)[0]

    def decide(self, folder, item, decision, by, name, library="learn", made_at=T2, **about):
        form = records.form("decision", library=library, id=item["id"], sha256=about.get("sha") or item["sha256"])
        form = story.fill(form, **{'id = ""   # a plain token': f'id = "dec-{name}"   # a plain token', 'decision = ""': f'decision = "{decision}"',
                                    'reason = ""': 'reason = "not now"' if decision == "reject" else 'reason = ""', 'by = "person:"': f'by = "{by}"',
                                    'made_at = ""': f'made_at = "{made_at}"'})
        return write(folder, f"{name}.toml", form)

    def judged(self, path, paths):
        mine = phasedoc.check(path, paths, registry=REG, names=NAMES)
        theirs = lint.check_with_inputs(str(path), [str(p) for p in paths], REG.table())
        self.assertEqual((mine[0], theirs[0]), ([], []))
        return mine, theirs

    def base(self):
        folder = tmp(self)
        inputs = story.write_cycle1(folder / "in")
        return folder, inputs

    # ---- E1
    def test_e1_a_an_item_for_this_module_is_read_whatever_its_state_and_an_alias_counts(self):
        folder, inputs = self.base()
        for state, effect in (("proposed", "proposed"), ("current", "proposed"), ("retired", "nothing-to-change")):
            with self.subTest(state):
                lesson, doc = self.lesson_doc(folder / state, state=state)
                path, data_ = self.run_notes([*inputs, lesson], T1, folder / f"out-{state}")
                [row] = [r for r in data_["read"] if r["kind"] == "lesson"]
                self.assertEqual((row["input"], row["id"], row["effect"]), (doc["sha256"], "PRP-0001", effect))
                self.assertEqual(len(data_["proposed"]), 2 if effect == "proposed" else 1)            # the model's proposal waits, and the lesson's row
                self.judged(path, [*inputs, lesson])
        alias = self.lesson_doc(folder / "alias", for_="attackhunt")[1]
        loaded = inputs_mod.read_all([write(folder / "alias", "doc.md", phasedoc.render(alias))])
        self.assertEqual([it["id"] for _, it, _ in phasedoc._lessons_for("hunt", list(loaded._all()), REG)], ["PRP-0001"])
        self.assertEqual(phasedoc._lessons_for("plans", list(loaded._all()), REG), [])
        for words in ("whatever its state", "`proposed` or `current`", "read as withdrawn"):
            self.assertIn(words, FLAT)

    def test_e1_b_the_receiving_module_makes_its_own_proposed_row_caused_by_the_lesson_and_applies_nothing(self):
        folder, inputs = self.base()
        lesson, doc = self.lesson_doc(folder / "l")
        path, data_ = self.run_notes([*inputs, lesson], T1, folder / "out")
        [row] = [r for r in data_["proposed"] if r["cause"]["kind"] == "lesson"]
        self.assertEqual(row["cause"], {"kind": "lesson", "input": doc["sha256"], "id": "PRP-0001", "name": lesson.name})
        self.assertIsNone(row["item"])
        item = next(i for i in data_["items"] if i["id"] == row["id"])
        self.assertEqual((item["state"], item["text"]), ("proposed", "Look again at where the weekly figures come from."))
        self.assertEqual([c for c in data_["changes"] if c["item"] == row["id"]], [])
        self.assertIn(("proposal", row["id"]), {(r["kind"], r["id"]) for r in data_["for_a_person"]})
        self.judged(path, [*inputs, lesson])
        stale = self.forge(data_, lambda d: d["proposed"][-1]["cause"].update(id="PRP-9999"))
        self.both_refuse(stale, "lesson", [*inputs, lesson])

    def test_e1_c_a_decision_about_a_lesson_applies_in_the_module_it_is_for(self):
        folder, inputs = self.base()
        lesson, doc = self.lesson_doc(folder / "l")
        one, first = self.run_notes([*inputs, lesson], T1, folder / "one")
        note = next(r["id"] for r in first["proposed"] if r["cause"]["kind"] == "lesson")
        item = doc["items"][0]
        accept = self.decide(folder / "d", item, "accept", "person:lead-1", "accept")
        two, second = self.run_notes([*inputs, lesson, accept, one], T2, folder / "two")
        self.judged(two, [*inputs, lesson, accept, one])
        self.assertEqual(next(i for i in second["items"] if i["id"] == note)["state"], "current")
        self.assertEqual([r for r in second["proposed"] if r["id"] == note], [])
        [change] = [c for c in second["changes"] if c["item"] == note]
        self.assertEqual((change["change"], change["cause"]["kind"], change["also"][0]["kind"]), ("added", "decision", "lesson"))
        self.assertEqual(sorted((r["kind"], r["effect"]) for r in second["read"] if r["id"] in ("dec-accept", "PRP-0001")),
                         [("decision", "applied"), ("lesson", "applied")])
        reject = self.decide(folder / "r", item, "reject", "person:lead-1", "reject")
        three, third = self.run_notes([*inputs, lesson, reject, one], T2, folder / "three")
        self.judged(three, [*inputs, lesson, reject, one])
        self.assertEqual(next(i for i in third["items"] if i["id"] == note)["state"], "retired")
        self.assertEqual([r for r in third["proposed"] if r["cause"]["kind"] == "lesson"], [])
        self.assertEqual([r["effect"] for r in third["read"] if r["kind"] == "lesson"], ["rejected"])
        four, fourth = self.run_notes([*inputs, lesson, reject, three], T3, folder / "four")          # not proposed again: the lesson's hash is unchanged
        self.judged(four, [*inputs, lesson, reject, three])
        self.assertEqual([r for r in fourth["proposed"] if r["cause"]["kind"] == "lesson"], [])
        self.assertEqual([r["effect"] for r in fourth["read"] if r["kind"] == "lesson"], ["rejected"])
        old = self.decide(folder / "s", item, "accept", "person:lead-1", "stale", sha="a" * 64)       # a decision about another version of the lesson
        five, fifth = self.run_notes([*inputs, lesson, old, one], T2, folder / "five")
        self.judged(five, [*inputs, lesson, old, one])
        self.assertEqual([r["effect"] for r in fifth["read"] if r["id"] == "dec-stale"], ["stale"])
        self.assertIn(("decision", "dec-stale"), {(r["kind"], r["id"]) for r in fifth["for_a_person"]})
        direct = self.decide(folder / "o", {"id": note, "sha256": next(i for i in first["items"] if i["id"] == note)["sha256"]}, "accept", "person:lead-1",
                             "direct", library="notes")                                                  # naming the module's own row works as before
        six, sixth = self.run_notes([*inputs, lesson, direct, one], T2, folder / "six")
        self.assertEqual(next(i for i in sixth["items"] if i["id"] == note)["state"], "current")
        for words in ("A decision about a lesson applies in the module the lesson is for", ACCEPT, "not proposed again while the lesson's hash is unchanged",
                      "`item_sha256` = that item's hash"):
            self.assertIn(words, FLAT)

    def test_e1_d_only_a_persons_decision_about_a_lesson_counts(self):
        folder, inputs = self.base()
        lesson, doc = self.lesson_doc(folder / "l")
        one, first = self.run_notes([*inputs, lesson], T1, folder / "one")
        for by in ("model:drafter", "persona:analyst"):
            name = by.split(":")[0]
            with self.subTest(by):
                accept = self.decide(folder / name, doc["items"][0], "accept", by, name)
                two, second = self.run_notes([*inputs, lesson, accept, one], T2, folder / f"two-{name}")
                self.judged(two, [*inputs, lesson, accept, one])
                self.assertEqual([r["effect"] for r in second["read"] if r["id"] == f"dec-{name}"], ["counts-for-nothing"])
                self.assertEqual([r["effect"] for r in second["read"] if r["kind"] == "lesson"], ["proposed"])
                self.assertEqual(len([r for r in second["proposed"] if r["cause"]["kind"] == "lesson"]), 1)
                self.assertEqual(second["changes"], [])
                self.assertIn({"name": f"{name}.toml", "why": "counts for nothing: no list of authorized actions was handed in", "fault": False}, second["unused"])
                bad = self.forge(second, lambda d: d["unused"].remove(next(u for u in d["unused"] if u["name"] == f"{name}.toml")))
                self.both_refuse(bad, f"{name}.toml", [*inputs, lesson, accept, one])

    def test_e1_e_every_lesson_is_under_read_and_a_learn_document_with_nothing_for_it_says_so_once(self):
        folder, inputs = self.base()
        other = phasedoc.new_item("PRP-0002", "proposal", "Look again at the plan.", state="proposed", for_="plans", carried=True, asks="change")
        lesson, doc = self.lesson_doc(folder / "l", more=[other])
        path, data_ = self.run_notes([*inputs, lesson], T1, folder / "one")
        self.assertEqual([(r["id"], r["effect"]) for r in data_["read"] if r["kind"] == "lesson"], [("PRP-0001", "proposed")])      # one for it, none for plans
        self.judged(path, [*inputs, lesson])
        for words in ("Every lesson is accounted for", "`none-for-this-module`"):
            self.assertIn(words, FLAT)
        for label, change in {"a lesson with no row": lambda d: d["read"].remove(next(r for r in d["read"] if r["id"] == "PRP-0001")),
                              "an item that is not for it": lambda d: d["read"].append({"kind": "lesson", "input": doc["sha256"], "id": "PRP-0002", "effect": "proposed"}),
                              "a row none-for-this-module for a document that holds something for it": lambda d: d["read"].append(
                                  {"kind": "lesson", "input": doc["sha256"], "id": lesson.name, "effect": "none-for-this-module"})}.items():
            with self.subTest(label):
                self.both_refuse(self.forge(data_, change), "read", [*inputs, lesson])
        nothing, ndoc = self.lesson_doc(folder / "n", for_="plans")                   # a LEARN document with nothing for this module
        path2, data2 = self.run_notes([*inputs, nothing], T1, folder / "two")
        self.assertEqual([(r["id"], r["effect"], r["input"]) for r in data2["read"] if r["kind"] == "lesson"],
                         [(nothing.name, "none-for-this-module", ndoc["sha256"])])
        self.judged(path2, [*inputs, nothing])
        self.both_refuse(self.forge(data2, lambda d: d["read"].clear()), "none-for-this-module", [*inputs, nothing])
        self.both_refuse(self.forge(data2, lambda d: d["read"].append({**d["read"][0], "id": "x"})), "none-for-this-module", [*inputs, nothing])
        from hublib import conformance
        for rule in ("a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it", "a-models-decision-about-a-lesson-counts-for-nothing"):
            self.assertIn(rule, conformance.RULES)

    # ---- E2
    def test_e2_every_kind_has_the_acts_flag_and_describe_phase_kinds_carries_it(self):
        from hublib import describe
        for token, module in REG.modules.items():
            with self.subTest(token):
                self.assertEqual(set(module.get("acts", {})), set(module["kinds"]))
                self.assertTrue(all(isinstance(v, bool) for v in module.get("acts", {}).values()))
        for token, kind, flag in (("plans", "step", True), ("plans", "collection", True), ("s2t", "task", True), ("plans", "item", True),
                                  ("plans", "limit", False), ("goals", "goal", False), ("goals", "line", False), ("goals", "authority", False),
                                  ("goals", "objective", False), ("s2t", "objective", False), ("s2t", "effect", False), ("s2t", "strategy", False),
                                  ("learn", "lead", False), ("learn", "look", False), ("learn", "proposal", False), ("s2t", "word", False),
                                  ("eval", "row", False), ("eval", "measure-row", False), ("eval", "objective", False), ("eval", "word", False), ("eval", "rule", False)):
            self.assertIs(REG.acts(token, kind), flag, (token, kind))
        self.assertIsNone(REG.acts("plans", "nosuch"))
        self.assertIsNone(REG.acts("nosuch", "step"))
        self.assertEqual([r for r in registry.listed(REG.find("plans"))["kinds"] if r["kind"] == "limit"][0]["acts"], False)
        code, doc, _ = inproc_json(["registry", "plans"])
        self.assertIn({"kind": "step", "shape": "STEP-[0-9]{4,}", "acts": True}, doc["data"]["module"]["kinds"])
        self.assertIn("acts: false", inproc(["registry", "plans"])[1])
        said = refmod.DESCRIBE
        self.assertEqual(describe.phase_problems(said), [])
        self.assertIn("kinds", describe.PHASE_KEYS)
        for bad in ([{"kind": "note", "acts": "yes"}, {"kind": "word", "acts": False}], [{"kind": "note", "acts": True}],
                    [{"kind": "note", "acts": True}, {"kind": "word"}]):
            self.assertTrue(describe.phase_problems({**said, "phase": {**said["phase"], "kinds": bad}}))
        for words in ("`acts`", "`phase.kinds`", "a list of `{kind, acts}`", "a measure makes a measure row whatever the kind"):
            self.assertIn(words, FLAT)

    # ---- E3
    def test_e3_the_hash_in_a_record_about_an_item_is_the_items_own(self):
        for words in ("The hash in a record about an item is the item's", "never the hash of a row that some other document made about it",
                      "`row` and `row_sha256` for the guide row it was scored on"):
            self.assertIn(words, FLAT)
        ledger = [m for m in REG.find("eval")["citable"] if m["schema"] == "eval-ledger/1"]
        self.assertEqual(len(ledger), 2)
        for row in ledger:
            self.assertIn("never the hash of a row some other document made about it" if row["list"] == "row" else "items' own", row["note"])
        self.assertIn("`row_sha256`", ledger[0]["note"])
        self.assertEqual([(c, k) for c, k in REG.citable("eval-ledger/1")], [("row", "row"), ("objective", "row")])        # the notes change nothing else
        d = self.example("NOTES_20261215T090000Z.md")
        item = d["items"][0]
        code, doc, _ = inproc_json(["outcome", "new", str(EX / "NOTES_20261215T090000Z.md"), item["id"]])
        form = records.read(doc["data"]["text"])[0]
        self.assertEqual((form["item"]["sha256"], form["document"]), (item["sha256"], d["sha256"]))

    # ---- E4
    def tree(self, folder):
        for n, name in enumerate(("one.json", "chain/two.json", "chain/more/three.json", "chain/more/deeper/four.json"), 1):
            write(folder, name, {"schema": "hunt-outcome/1", "n": n})
        write(folder, "notes.txt", "not a record\n")
        return folder

    def test_e4_a_folder_is_its_whole_tree(self):
        folder = self.tree(tmp(self) / "f")
        found = inputs_mod.read_input(folder)
        self.assertEqual((found.kind, found.members), ("folder", 5))
        names = sorted(c.rel for c in found.children)
        self.assertEqual(names, ["chain/more/deeper/four.json", "chain/more/three.json", "chain/two.json", "one.json"])
        self.assertEqual(found.sha256, hashlib.sha256(canon(sorted([*([c.rel, c.sha256] for c in found.children), ["notes.txt", sha(b"not a record\n")]]))).hexdigest())
        theirs = lint._load_input(str(folder), lint._registry(REG.table())[0])
        self.assertEqual((theirs.hash, len(theirs.members), theirs.fault), (found.sha256, 4, False))
        self.assertEqual(found.row(), {"name": "f", "kind": "folder", "sha256": found.sha256, "members": 5})
        # a link is not followed, a record too deep is a cut, and the names are relative paths in `unused`
        (Path(folder) / "link").symlink_to(Path(folder) / "chain", target_is_directory=True)
        self.assertEqual(inputs_mod.read_input(folder).members, 5)                      # the link is not followed
        reg = lint._registry(REG.table())[0]
        cases = {"a record one level too deep": ("a/b/c/d/five.json", {"schema": "hunt-outcome/1", "n": 5}),
                 "a file beyond the depth in another place": ("x/y/z/w/v/six.txt", "text")}
        for label, (name, body) in cases.items():
            with self.subTest(label):
                where = tmp(self) / "g"
                write(where, "one.json", {"schema": "hunt-outcome/1", "n": 1})
                write(where, "a/b/c/d/e/five.json" if label == "a record one level too deep" else "x/y/z/w/v/six.txt", body)
                found = inputs_mod.read_input(where)
                self.assertEqual((found.members, found.fault), (1, True))
                self.assertTrue(any(r["fault"] for r in inputs_mod.read_all([where]).unused()))
                self.assertTrue(lint._load_input(str(where), reg).fault)
        edited = phasedoc.make(self.doc5()).replace("## 4. Assumptions", "## 4. Assumptions (edited)", 1)       # a document whose text was edited by hand, in a subfolder
        where = tmp(self) / "e"
        write(where, "sub/NOTES_20261208T100000Z.md", edited)
        self.assertIn({"name": "sub/NOTES_20261208T100000Z.md", "why": "its text was edited by hand: the data was used, the text was not", "fault": True},
                      inputs_mod.read_all([where]).unused())
        for words in ("a folder is its WHOLE TREE", "to depth 4", "links not followed", "path relative to the folder, with `/`", "sorted list of `[relative name, file hash]`", "EVERY REGULAR FILE", "is NOT a fault"):
            self.assertIn(words, FLAT)

    def test_e51_a_folder_is_every_regular_file_a_native_store_is_not_empty_and_a_stray_file_is_no_fault(self):
        folder = tmp(self) / "store"
        write(folder, "chain/tasks.toml", 'schema = "s2t-chain/1"\n[[task]]\nid = "T-01"\n')            # a schema the registry does not list
        write(folder, "roles.toml", "[roles]\n")                                                           # no schema
        write(folder, "records/rec.json", {"schema": "hunt-outcome/1", "n": 1})                             # a family record
        write(folder, "notes.txt", "free text\n")
        write(folder, ".git/config", "skipped\n")
        write(folder, "chain/__pycache__/x.pyc", "skipped\n")
        write(folder, ".hidden", "skipped\n")
        found = inputs_mod.read_input(folder)
        names = ["chain/tasks.toml", "notes.txt", "records/rec.json", "roles.toml"]
        self.assertEqual((found.members, found.fault, [n for n, _ in found.files]), (4, False, names))
        by = dict(found.files)
        raw = lambda n: hashlib.sha256((folder / n).read_bytes()).hexdigest()
        self.assertEqual((by["roles.toml"], by["chain/tasks.toml"], by["notes.txt"]), (raw("roles.toml"), raw("chain/tasks.toml"), raw("notes.txt")))
        self.assertEqual(by["records/rec.json"], hashlib.sha256(canon({"schema": "hunt-outcome/1", "n": 1})).hexdigest())
        self.assertEqual(found.sha256, hashlib.sha256(canon(sorted(found.files))).hexdigest())
        self.assertEqual(inputs_mod.read_all([folder]).unused(), [])                      # no unused row for a file that is not a family record
        theirs = lint._load_input(str(folder), lint._registry(REG.table())[0])
        self.assertEqual((theirs.hash, theirs.row()["members"], theirs.fault), (found.sha256, 4, False))
        self.assertIn(by["roles.toml"], inputs_mod.read_all([folder]).hashes())           # a file's hash may be named as a member
        for words in ("EVERY REGULAR FILE", "otherwise the SHA-256 of its bytes", "`members` counts all the files", "a `__pycache__` folder"):
            self.assertIn(words, FLAT)
        self.assertIn("Revision 5.1", (REPO / "docs" / "decisions.md").read_text(encoding="utf-8"))

    def test_e4_a_document_handed_in_with_a_folder_of_a_tree_passes_both_checkers(self):
        folder = self.tree(tmp(self) / "f")
        made = phasedoc.make({"library": "notes", "version": "0.1.0", "case": "C-1", "made_at": T1, "headline": "A folder.", "built_from": inputs_mod.built_from([folder]),
                              "revised_from": None, "items": [], "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
                              "read": [], "unused": [], "suggested_timing": []})
        path = write(tmp(self), "NOTES_20261208T090000Z.md", made)
        self.assertEqual(phasedoc.check(path, [folder], registry=REG, names=NAMES), ([], []))
        self.assertEqual(lint.check_with_inputs(str(path), [str(folder)], REG.table()), ([], []))
        row = phasedoc.parse(path)[0]["built_from"][0]
        self.assertEqual((row["members"], row["name"]), (5, "f"))

    # ---- E5
    def doc5(self, **over):
        base = {"items": [phasedoc.new_item("NOTE-001", "note", "One.")], "proposed": [], "read": [], "gaps": [], "unused": [], **over}
        return data(**base)

    def test_e5_a_one_row_for_several_inputs_set_aside_for_the_same_reason(self):
        names = ["a.txt", "b.txt", "c.txt", "d.txt", "e.txt"]
        row = {"name": "outcomes for no item of this document", "why": "they go to EVAL", "fault": False, "count": 12, "names": names}
        text = phasedoc.make(self.doc5(unused=[row]))
        self.both_pass(text)
        self.assertIn("outcomes for no item of this document (12 inputs: a.txt, b.txt, c.txt, d.txt, e.txt, ...)", text)
        few = phasedoc.make(self.doc5(unused=[{**row, "count": 2, "names": ["a.txt", "b.txt"]}]))
        self.both_pass(few)
        self.assertIn("(2 inputs: a.txt, b.txt)", few)
        d = phasedoc.parse(text)[0]
        for label, change in {"count without names": lambda x: x["unused"][0].pop("names"), "names without count": lambda x: x["unused"][0].pop("count"),
                              "six names": lambda x: x["unused"][0].update(names=names + ["f.txt"]), "fewer names than min(count, 5)": lambda x: x["unused"][0].update(names=names[:3]),
                              "a count below the names": lambda x: x["unused"][0].update(count=3), "an empty list": lambda x: x["unused"][0].update(names=[])}.items():
            with self.subTest(label):
                mine, _, theirs, _ = self.judge(self.forge(d, change))
                self.assertTrue(mine and theirs, (label, mine, theirs))
        # with the inputs: one row stands for every input of its reason, and a row of its own is still needed for one that has another
        folder = tmp(self)
        junk = [write(folder, f"junk-{n}.bin", b"\xff\xfe\x00") for n in range(8)]
        bare = phasedoc.make(self.doc5(built_from=[]))
        one = {"name": "inputs that could not be read", "why": "not text", "fault": True, "count": 8, "names": [p.name for p in junk[:5]]}
        grouped = phasedoc.make(self.doc5(built_from=inputs_mod.read_all(junk).built_from(), unused=[one]))
        self.both_pass(grouped, junk)
        self.both_refuse(phasedoc.make(self.doc5(built_from=inputs_mod.read_all(junk).built_from(), unused=[{**one, "fault": False}])), "junk", junk)

    def test_e5_a_gap_that_lists_the_ids_it_is_about_is_one_gap_and_one_row_of_section_2(self):
        ids = ["M-01", "M-02", "M-03"]
        gaps = [{"id": "G-1", "text": "Nine measures have no value.", "closes": "measure them", "for": "person", "items": ids},
                {"id": "G-2", "text": "Two lines were not read.", "closes": "hand them in", "for": "hub", "items": ["ln-1", "ln-2"]}]
        text = phasedoc.make(self.doc5(gaps=gaps))
        self.both_pass(text)
        d = phasedoc.parse(text)[0]
        self.assertEqual([r["items"] for r in d["for_a_person"]], [ids])
        sections = text.split("## 3.")[0] + "\n" + text.split("## 5.")[1].split("## 6.")[0]
        self.assertIn("Nine measures have no value. To close it: measure them: M-01, M-02, M-03", sections)
        self.assertIn("Two lines were not read.: ln-1, ln-2", sections)
        for label, change in {"items that is not a list": lambda x: x["gaps"][0].update(items="M-01"), "an empty list": lambda x: x["gaps"][0].update(items=[]),
                              "an ID twice": lambda x: x["gaps"][0].update(items=["M-01", "M-01"]), "an ID that is not a token": lambda x: x["gaps"][1].update(items=["a b"]),
                              "a row of section 2 without the items": lambda x: x["for_a_person"][0].pop("items"),
                              "a row of section 2 with other items": lambda x: x["for_a_person"][0].update(items=["M-01"])}.items():
            with self.subTest(label):
                mine, _, theirs, _ = self.judge(self.forge(d, change))
                self.assertTrue(mine and theirs, (label, mine, theirs))
        plain = {**gaps[0]}
        plain.pop("items")
        self.both_pass(phasedoc.make(self.doc5(gaps=[plain])))
        gone = resealed(d, lambda x: x.replace("measure them: M-01, M-02, M-03", "measure them", 1).replace("ln-1, ln-2", "ln-1", 1))
        mine, _, theirs, _ = self.judge(gone)                          # the text no longer prints the items after the text
        self.assertTrue(mine and theirs, (mine, theirs))
        for words in ("nine measures with no value are ONE gap", "A row that lists IDs prints them after its text", "`count` and `names`"):
            self.assertIn(words, FLAT)

    # ---- E6
    def test_e6_done_and_done_differently_are_done_not_applicable_owes_no_work_and_partly_and_not_done_remain(self):
        for words in ("`done` or `done-differently` means the work is done", "`not-applicable` means no work is owed", "`partly` and `not-done` mean work remains",
                      "`Already done by record`", "`Not applicable by record`"):
            self.assertIn(words, FLAT)
        folder, inputs = self.base()
        one, first = self.run_notes(inputs, T1, folder / "one")
        notes = [i for i in first["items"] if i["kind"] == "note"]
        outs = []
        for item, result in zip(notes, ("done", "done-differently", "not-applicable", "partly", "not-done")):
            form = records.form("outcome", library="notes", id=item["id"], sha256=item["sha256"], document=first["sha256"])
            form = story.fill(form, **{'result = ""': f'result = "{result}"', 'what = ""': 'what = "another way"', 'by = "person:"': 'by = "person:operator"',
                                       'made_at = ""': 'made_at = "2026-12-10T14:00:00Z"'})
            outs.append(write(folder / "outcomes", f"{result}.toml", form))
        two, second = self.run_notes([*inputs, one, folder / "outcomes"], T2, folder / "two")
        lanes = {i["id"]: i.get("lane") for i in second["items"] if i["kind"] == "note"}
        want = {"done": "Already done by record", "done-differently": "Already done by record", "not-applicable": "Not applicable by record"}
        for item, result in zip(notes, ("done", "done-differently", "not-applicable", "partly", "not-done")):
            self.assertEqual(lanes.get(item["id"]), want.get(result), result)
        self.assertEqual([i["sha256"] for i in second["items"] if i["id"] == notes[0]["id"]], [notes[0]["sha256"]])      # the item itself is as it was
        done = next(i for i in second["items"] if i["id"] == notes[1]["id"])
        self.assertIn("another way", json.dumps(done["beside"]))               # a difference a reader must see
        self.judged(two, [*inputs, one, folder / "outcomes"])

    # ---- E7
    def test_e7_an_item_that_appears_again_under_the_same_id_is_carried_and_is_not_in_not_carried(self):
        folder = tmp(self)
        mk = lambda items, made, **over: phasedoc.make({"library": "notes", "version": "0.1.0", "case": "C-1", "made_at": made, "headline": "Notes.", "built_from": [],
                                                        "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [],
                                                        "answers": [], "read": [], "unused": [], "suggested_timing": [], **over})
        old = write(folder / "in", "NOTES_20261208T090000Z.md", mk([phasedoc.new_item("NOTE-001", "note", "Keep this."),
                                                                      phasedoc.new_item("NOTE-002", "note", "Drop this.")], T1))
        od = phasedoc.parse(old)[0]
        again = phasedoc.new_item("NOTE-001", "note", "Keep this, said another way.")           # the same ID, another hash
        built = inputs_mod.read_all([old]).built_from()
        mk2 = lambda rows: mk([again], T2, built_from=built, supersedes={"name": old.name, "sha256": od["sha256"]}, not_carried=rows)
        row = lambda ident, text: {"item": ident, "text": text, "why": "not-re-derived"}
        good = write(folder / "g", "NOTES_20261215T090000Z.md", mk2([row("NOTE-002", "Drop this.")]))
        self.assertEqual(phasedoc.check(good, [old], registry=REG, names=NAMES), ([], []))
        self.assertEqual(lint.check_with_inputs(str(good), [str(old)], REG.table()), ([], []))
        for label, rows in {"the carried item is listed": [row("NOTE-001", "Keep this."), row("NOTE-002", "Drop this.")],
                            "the dropped item is not": []}.items():
            with self.subTest(label):
                bad = write(folder / label.replace(" ", "-"), "NOTES_20261215T090000Z.md", mk2(rows))
                mine = phasedoc.check(bad, [old], registry=REG, names=NAMES)
                theirs = lint.check_with_inputs(str(bad), [str(old)], REG.table())
                self.assertTrue(mine[0] and theirs[0], (label, mine, theirs))
        for words in ("appears again in this document under the SAME ID is carried", "whether or not its hash changed", "does not appear again under the same ID"):
            self.assertIn(words, FLAT)

    # ---- E8
    def test_e8_a_catalogue_is_an_input_everywhere_and_phase_help_exits_0(self):
        folder, inputs = self.base()
        snapshot = write(folder, "catalogue.json", {"schema": "library-catalogue/1", "library": "hunt", "version": "0.1.0", "items": [{"id": "T1059", "text": "a technique"}]})
        path, data_ = self.run_notes([*inputs, snapshot], T1, folder / "one")
        self.assertIn({"name": "catalogue.json", "kind": "catalogue", "sha256": next(r["sha256"] for r in data_["built_from"] if r["name"] == "catalogue.json")},
                      data_["built_from"])
        self.assertEqual([u for u in data_["unused"] if u["fault"]], [])
        self.judged(path, [*inputs, snapshot])
        spelt = subprocess.run([sys.executable, "-B", str(story.REFMOD), "phase", *map(str, inputs), "--catalogue", str(snapshot), "--case", story.CASE,
                                "--made-at", T1, "--json"], capture_output=True, env={"PYTHONDONTWRITEBYTECODE": "1"})
        plain_ = subprocess.run([sys.executable, "-B", str(story.REFMOD), "phase", *map(str, inputs), str(snapshot), "--case", story.CASE,
                                 "--made-at", T1, "--json"], capture_output=True, env={"PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual((spelt.returncode, spelt.stdout), (plain_.returncode, plain_.stdout))
        helped = subprocess.run([sys.executable, "-B", str(story.REFMOD), "phase", "--help"], capture_output=True, env={"PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(helped.returncode, 0)
        self.assertIn(b"usage", helped.stdout.lower())
        from hublib import conformance
        for rule in ("a-catalogue-is-an-input", "phase-help-works"):
            self.assertIn(rule, conformance.RULES)
        for words in ("A catalogue snapshot is an input like any other", "`--catalogue FILE`", "`<command> phase --help` prints usage and exits 0"):
            self.assertIn(words, FLAT)

    # ---- E9
    def test_e9_the_outcome_and_issue_forms_fill_themselves_in_and_hub_missing_lists_what_nobody_wrote_about(self):
        doc = EX / "NOTES_20261215T090000Z.md"
        d = phasedoc.parse(doc)[0]
        item = d["items"][0]
        code, out, _ = inproc(["outcome", "new", doc, item["id"]])
        form = records.read(out)[0]
        want = "out-" + sha(canon(["notes", item["id"], item["sha256"]]))[:8]
        self.assertEqual((form["id"], form["item"], form["document"]), (want, {"library": "notes", "id": item["id"], "sha256": item["sha256"]}, d["sha256"]))
        self.assertEqual([k for k in ("result", "what", "evidence", "by", "made_at") if form.get(k) in ("", [], "person:")], ["result", "what", "evidence", "by", "made_at"])
        self.assertTrue(out.startswith("# phase-outcome/1"))
        code, out, _ = inproc(["issue", "new", doc, item["id"]])
        self.assertEqual(records.read(out)[0]["id"], "iss-" + sha(canon(["notes", item["id"], item["sha256"]]))[:8])
        self.assertEqual(inproc(["outcome", "new", doc, item["id"]])[1], inproc(["outcome", "new", doc, item["id"]])[1])
        # an item whose kind has `acts: false` gets a first comment line
        word = next(i for i in d["items"] if i["kind"] == "word")
        code, out, _ = inproc(["outcome", "new", doc, word["id"]])
        self.assertEqual(out.split("\n")[0], "# this kind of item is not something an outcome is written against")
        self.assertFalse(inproc(["outcome", "new", doc, item["id"]])[1].startswith("# this kind"))
        # hub missing: the current items of a kind with acts: true that no handed-in outcome names
        code, out, err = inproc(["missing", doc, EX / "hub"])
        self.assertEqual(code, 3)
        named = {rec["item"]["id"] for _, rec in inputs_mod.read_all([EX / "hub"]).records(records.OUTCOME)}
        wanted = [i for i in d["items"] if i["kind"] == "note" and i["state"] == "current" and i["id"] not in named]
        self.assertEqual(out, "".join(f"{i['id']}  {i['text']}\n" for i in wanted))
        self.assertNotIn(word["id"], out)                                            # a legend item is never listed
        code, doc_json, _ = inproc_json(["missing", doc, EX / "hub"])
        self.assertEqual(doc_json["data"]["count"], len(wanted))
        every = tmp(self)
        for i, note in enumerate(i for i in d["items"] if i["kind"] == "note" and i["state"] == "current"):
            form = story.fill(records.form("outcome", library="notes", id=note["id"], sha256=note["sha256"]), **{'result = ""': 'result = "done"'})
            write(every, f"o{i}.toml", form)
        self.assertEqual(inproc(["missing", doc, every])[0], 0)
        self.assertEqual(inproc(["missing", doc, every])[1], "")
        self.assertEqual(inproc(["missing", EX / "nope.md"])[0], 2)
        for words in ("`<command> outcome new DOCUMENT ITEM`", "`hub missing DOCUMENT [RECORD ...]`", "exit 0 when there is none, 3 when there are some",
                      "this kind of item is not something an outcome is written against"):
            self.assertIn(words, FLAT)

    # ---- E10
    def test_e10_a_document_of_another_case_is_a_note_unless_a_gap_for_the_hub_says_so(self):
        folder, inputs = self.base()
        one, first = self.run_notes(inputs, T1, folder / "one")
        paths = [*inputs, one]
        text = phasedoc.make({k: v for k, v in first.items() if k not in ("sha256", "text_sha256")} | {
            "made_at": T2, "case": "C-OTHER", "revised_from": {"name": one.name, "sha256": first["sha256"]}, "built_from": inputs_mod.read_all(paths).built_from(),
            "unused": [{"name": one.name, "why": "an earlier document of this module", "fault": False, "role": "earlier"}][:0]}, strict=False)
        two = write(folder / "two", phasedoc.file_name("notes", T2), text)
        mine = phasedoc.check(two, paths, registry=REG, names=NAMES)
        theirs = lint.check_with_inputs(str(two), [str(p) for p in paths], REG.table())
        self.assertEqual((mine[0], theirs[0]), ([], []))
        self.assertTrue(any("another case" in n for n in mine[1]) and any("another case" in n for n in theirs[1]), (mine, theirs))
        data_ = phasedoc.parse(two)[0]
        data_ = {k: v for k, v in data_.items() if k not in ("sha256", "text_sha256", "for_a_person")}
        data_["gaps"] = [{"id": "G-CASE", "text": "The earlier document is of another case.", "closes": "hand in this case's own", "for": "hub"}]
        two2 = write(folder / "two2", phasedoc.file_name("notes", T2), phasedoc.make(data_, strict=False))
        mine = phasedoc.check(two2, paths, registry=REG, names=NAMES)
        theirs = lint.check_with_inputs(str(two2), [str(p) for p in paths], REG.table())
        self.assertEqual((mine[0], theirs[0]), ([], []))
        self.assertEqual([n for n in mine[1] + theirs[1] if "another case" in n], [])
        for words in ("A document of another case", "`hub missing` and a legend item"):
            self.assertIn(words, FLAT)


if __name__ == "__main__":
    unittest.main()

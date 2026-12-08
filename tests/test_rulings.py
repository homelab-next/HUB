"""One test for each ruling of 2026-12-08 on part 17 (docs/decisions.md): the library and the independent checker both follow the
contract text. A document is judged by both: `phasedoc.check` and `hublib.lint`."""
import copy
import hashlib
import json
import re
import unittest

from hublib import inputs, lint, phasedoc, records, registry
from .conformance import story
from .samples import H1, H2, H3, data
from .support import REPO, tmp, write

REG = registry.default()
CONTRACT = (REPO / "docs" / "contract-17.md").read_text(encoding="utf-8")
EX = REPO / "hublib" / "data" / "examples" / "case"
NAMES = []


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
            "`answers` row": "answers", "`suggested_timing` row": "suggested_timing"}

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
                mine = phasedoc._ROW.get(name) or {"rests_on": phasedoc._REST, "cause": phasedoc._CAUSE, "revised_from": phasedoc._REVISED}[name]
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
        self.inputs = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "NOTES_20261208T090000Z.md"]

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
        listing = sorted([["c1.json", sha(canon(cat))], ["r1.json", sha(canon(rec))]])
        mine, theirs = inputs.read_input(folder), lint._load_input(str(folder), None)
        self.assertEqual((mine.sha256, mine.members, theirs.hash, len(theirs.members)), (sha(canon(listing)), 2, sha(canon(listing)), 2))
        self.assertEqual(mine.row()["members"], 2)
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
        inputs_ = [EX / "owner.txt", EX / "proposals", EX / "hub", EX / "NOTES_20261208T090000Z.md"]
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
        for groups in (["NOTE-001"], ["NOTE-002", "NOTE-001"], ["x" * 61]):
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
        self.assertEqual(numbers, [str(n) for n in range(1, 27)])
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


if __name__ == "__main__":
    unittest.main()

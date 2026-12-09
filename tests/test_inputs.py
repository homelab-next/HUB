"""Every row of the table of 17.4, the rows of built_from, proposals matched to lines, and not handed in is not taken back."""
import json
import unittest

from hublib import inputs, phasedoc, records
from .samples import data
from .support import tmp, write


def doc_text(**over):
    return phasedoc.make(data(**over))


class Classify(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)

    def kind(self, name, value):
        return inputs.classify(write(self.d, name, value))

    def test_a_phase_document(self):
        self.assertEqual(self.kind("NOTES_20261208T100000Z.md", doc_text()), "document")

    def test_a_family_record_json_or_toml(self):
        self.assertEqual(self.kind("a.toml", records.form("decision")), "record")
        self.assertEqual(self.kind("b.json", {"schema": "phase-issue/1"}), "record")
        self.assertEqual(self.kind("c.json", {"schema": "s2t-outcome/1"}), "record")          # a library's own record

    def test_a_catalogue_snapshot_and_an_answer(self):
        self.assertEqual(self.kind("c.json", {"schema": "library-catalogue/1", "items": []}), "catalogue")
        self.assertEqual(self.kind("a.json", {"schema": "library-answer/1", "ok": True}), "answer")

    def test_a_folder_of_records(self):
        write(self.d, "f/one.toml", records.form("decision"))
        write(self.d, "f/two.json", {"schema": "phase-issue/1"})
        write(self.d, "f/notes.txt", "a stray file")
        self.assertEqual(inputs.classify(self.d / "f"), "folder")
        row = inputs.built_from([self.d / "f"])[0]
        self.assertEqual((row["name"], row["kind"], row["members"]), ("f", "folder", 3))

    def test_the_owners_text_is_numbered_source_lines(self):
        path = write(self.d, "owner.txt", "First line.\n\n  Second line.  \n")
        self.assertEqual(inputs.classify(path), "text")
        self.assertEqual(inputs.read_input(path).lines(), [(1, "First line."), (3, "Second line.")])
        self.assertEqual(self.kind("o.md", "# Notes\nsome words\n"), "text")

    def test_anything_else_is_unused_with_the_reason_and_is_a_fault(self):
        cases = {"bin.dat": (b"\xff\xfe\x00\x01", "not text"), "nul.txt": ("a\x00b", "not text"),
                 "bad.json": ("{not json", "cannot be read as JSON"), "bad.toml": ("a = ", "cannot be read as TOML"),
                 "noschema.json": ({"a": 1}, "no schema"), "other.json": ({"schema": "unknown-thing/1"}, "not one the registry lists"),
                 "edited.md": (doc_text().replace('"headline":"Four', '"headline":"Five'), "edited by hand")}
        for name, (value, why) in cases.items():
            with self.subTest(name):
                found = inputs.read_input(write(self.d, name, value))
                self.assertEqual(found.kind, "unused")
                self.assertIn(why, found.why)
                self.assertTrue(found.fault)

    def test_too_large_and_missing(self):
        big = write(self.d, "big.txt", "x" * (inputs.MAX_BYTES + 1))
        found = inputs.read_input(big)
        self.assertEqual((found.kind, found.sha256), ("unused", None))
        self.assertIn("too large", found.why)
        self.assertEqual(inputs.classify(self.d / "nope.txt"), "unused")
        self.assertEqual(inputs.missing([big, self.d / "nope.txt"]), [str(self.d / "nope.txt")])

    def test_a_deeply_nested_input_is_unused(self):
        self.assertEqual(self.kind("deep.json", "[" * 5000 + "]" * 5000), "unused")
        self.assertEqual(self.kind("deep.toml", "a = " + "[" * 5000 + "]" * 5000), "unused")

    def test_a_document_with_hand_edited_text_is_used_and_says_so(self):
        text = doc_text().replace("## 4. Assumptions", "## 4. Assumptions, edited")
        loaded = inputs.read_all([write(self.d, "NOTES_20261208T100000Z.md", text)])
        self.assertEqual(loaded.items[0].kind, "document")
        rows = loaded.unused()
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["fault"])
        self.assertIn("edited by hand", rows[0]["why"])


class BuiltFrom(unittest.TestCase):
    def test_rows_have_no_folder_path_and_a_hash(self):
        d = tmp(self)
        a = write(d, "deep/er/a.txt", "one\n")
        rows = inputs.built_from([a])
        self.assertEqual(rows, [{"name": "a.txt", "kind": "text", "sha256": rows[0]["sha256"]}])
        self.assertRegex(rows[0]["sha256"], "^[0-9a-f]{64}$")

    def test_order_and_duplicates_change_nothing(self):
        d = tmp(self)
        a, b = write(d, "a.txt", "one\n"), write(d, "b.txt", "two\n")
        self.assertEqual(inputs.built_from([a, b]), inputs.built_from([b, a, a]))

    def test_the_hash_of_a_record_is_of_its_canonical_json_so_spacing_is_free(self):
        d = tmp(self)
        one = write(d, "x/r.json", '{"schema": "phase-issue/1",   "a": 1}')
        two = write(d, "y/r.json", '{"a":1,"schema":"phase-issue/1"}')
        self.assertEqual(inputs.built_from([one])[0]["sha256"], inputs.built_from([two])[0]["sha256"])

    def test_the_hash_of_a_document_is_its_data_hash(self):
        d = tmp(self)
        path = write(d, "NOTES_20261208T100000Z.md", doc_text())
        self.assertEqual(inputs.built_from([path])[0]["sha256"], phasedoc.parse(path)[0]["sha256"])

    def test_a_stray_file_in_a_folder_changes_nothing_but_a_record_does(self):
        d = tmp(self)
        write(d, "f/one.json", {"schema": "phase-issue/1"})
        before = inputs.built_from([d / "f"])
        write(d, "f/.hidden", "hello")                      # what a tool leaves is skipped and not counted (5.1); any other file is a member
        self.assertEqual(inputs.built_from([d / "f"]), before)
        write(d, "f/readme.txt", "hello")
        self.assertEqual(inputs.built_from([d / "f"])[0]["members"], before[0]["members"] + 1)
        write(d, "f/two.json", {"schema": "phase-issue/1", "x": 1})
        self.assertNotEqual(inputs.built_from([d / "f"]), before)


class Proposals(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)
        self.owner = write(self.d, "owner.txt", "Intro.\nCheck the weekly figures.\nAsk the owner.\n")
        self.sha = inputs.built_from([self.owner])[0]["sha256"]

    def prop(self, **source):
        return {"schema": "phase-proposal/1", "source": {"file": "owner.txt", "text": "Check the weekly figures.", **source}}

    def test_found_by_file_name_and_line_text(self):
        got = inputs.match_proposal(self.prop(), inputs.read_all([self.owner]))
        self.assertEqual((got.state, got.number), ("found", 2))
        self.assertEqual(got.id, inputs.line_id("Check the weekly figures."))

    def test_an_edit_elsewhere_in_the_file_does_not_orphan_it(self):
        edited = write(self.d, "owner.txt", "A new first line.\nIntro.\nCheck the weekly figures.\nAsk the owner, please.\n")
        got = inputs.match_proposal(self.prop(sha256=self.sha, line=2), inputs.read_all([edited]))
        self.assertEqual((got.state, got.number), ("found", 3))
        self.assertEqual(got.hints, ())

    def test_the_hints_only_break_a_tie(self):
        twice = write(self.d, "owner.txt", "Check the weekly figures.\nOther.\nCheck the weekly figures.\n")
        loaded = inputs.read_all([twice])
        self.assertEqual(inputs.match_proposal(self.prop(line=3), loaded).number, 3)
        self.assertEqual(inputs.match_proposal(self.prop(), loaded).number, 1)

    def test_spacing_and_case_of_the_line_do_not_matter(self):
        got = inputs.match_proposal(self.prop(text="  CHECK the   weekly figures. "), inputs.read_all([self.owner]))
        self.assertEqual(got.state, "found")

    def test_a_line_that_is_gone_and_a_file_not_handed_in(self):
        gone = write(self.d, "owner.txt", "Nothing of it.\n")
        self.assertEqual(inputs.match_proposal(self.prop(), inputs.read_all([gone])).state, "line-gone")
        self.assertEqual(inputs.match_proposal(self.prop(), inputs.read_all([])).state, "file-not-handed-in")
        other = write(self.d, "other.txt", "Check the weekly figures.\n")
        self.assertEqual(inputs.match_proposal(self.prop(), inputs.read_all([other])).state, "file-not-handed-in")

    def test_unreadable_proposals(self):
        for bad in ({}, {"source": 5}, {"source": {"file": 5, "text": "x"}}, None, 5):
            self.assertEqual(inputs.match_proposal(bad, inputs.read_all([self.owner])).state, "unreadable")


class NotTakenBack(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)
        owner = write(self.d, "owner.txt", "Check the weekly figures.\nAsk the owner.\n")
        row = inputs.built_from([owner])[0]
        self.lid = inputs.line_id("Check the weekly figures.")
        self.old = data(built_from=[row], items=[])
        self.item = phasedoc.new_item("NOTE-001", "note", "x", rests_on=[{"input": row["sha256"], "id": self.lid}])

    def test_unchanged_file_holds(self):
        loaded = inputs.read_all([self.d / "owner.txt"])
        self.assertEqual(loaded.recheck(self.old, self.item), "holds")

    def test_an_input_left_out_changes_nothing(self):
        self.assertEqual(inputs.read_all([]).recheck(self.old, self.item), "not-handed-in")

    def test_the_same_file_handed_in_again_without_the_line_retires_it(self):
        write(self.d, "owner.txt", "Only this now.\n")
        self.assertEqual(inputs.read_all([self.d / "owner.txt"]).recheck(self.old, self.item), "gone")

    def test_the_same_file_changed_elsewhere_still_holds_it(self):
        write(self.d, "owner.txt", "New.\nCheck the weekly figures.\n")
        self.assertEqual(inputs.read_all([self.d / "owner.txt"]).recheck(self.old, self.item), "holds")

    def test_a_renamed_file_is_a_new_input_so_nothing_is_retired(self):
        write(self.d, "renamed.txt", "Only this now.\n")
        self.assertEqual(inputs.read_all([self.d / "renamed.txt"]).recheck(self.old, self.item), "not-handed-in")

    def test_an_item_with_nothing_under_it_is_unrooted(self):
        self.assertEqual(inputs.read_all([]).recheck(self.old, {"id": "N", "rests_on": []}), "unrooted")


class Loaded(unittest.TestCase):
    def test_documents_of_a_module_newest_first_and_the_alias_is_the_same_module(self):
        d = tmp(self)
        old = write(d, "NOTES_20261201T100000Z.md", doc_text(made_at="2026-12-01T10:00:00Z"))
        new = write(d, "NOTES_20261208T100000Z.md", doc_text(made_at="2026-12-08T10:00:00Z", headline="Newer."))
        other = write(d, "S2T_20261208T100000Z.md", doc_text(library="s2t"))
        loaded = inputs.read_all([old, other, new])
        got = loaded.documents_of("notes")
        self.assertEqual([x[1]["made_at"] for x in got], ["2026-12-08T10:00:00Z", "2026-12-01T10:00:00Z"])
        self.assertEqual(len(loaded.documents_of("strat2task")), 1)
        self.assertEqual(len(loaded.documents_of("s2t")), 1)

    def test_records_in_a_folder_are_found_by_schema(self):
        d = tmp(self)
        write(d, "f/a.json", {"schema": "phase-issue/1"})
        write(d, "f/b.json", {"schema": "phase-decision/1"})
        self.assertEqual(len(inputs.read_all([d / "f"]).records("phase-issue/1")), 1)


if __name__ == "__main__":
    unittest.main()

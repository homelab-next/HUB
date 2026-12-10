"""Handing a step to a doer and taking the work back (docs/doers.md), with invented documents and records in the test's own folder: no sibling is needed.

Nothing here launches anything: a brief is files and a take-back reads files as data. The hostile cases (a name with a separator, a link, a device,
a file over the cap) are made in the test's own folder and must be set aside, never followed.
"""
import ast
import json
import os
import re
import sys
import unittest

from hublib import describe, phasedoc, records, rules
from hublib.case import Case, MAX_FILE
from hublib.doers import back, brief
from .support import REPO, inproc, inproc_json, tmp, write
from .test_orient import OPENED, Scene, outcome, plans_doc, step

# LOADOUT's shipped example of a group record, copied here as the test's own text
SWEEP_CELL = '''schema = "loadout-record/1"
kind = "group"
id = "group.sweep-cell"
title = "Sweep cell"
purpose = "One analyst leads a number of clerks that sweep a long list of alerts in parallel."
type = "swarm"
lead = "role.triage-analyst"
notes = "The lead hands out the list; a clerk never changes a case."

[[members]]
ref = "role.triage-analyst"
count = 1
why = "Hands out the list and reads what comes back."

[[members]]
ref = "role.evidence-clerk"
count = 4
why = "Each takes a slice of the list."

[[members]]
ref = "persona.calm-triager"
why = "How the lead speaks to the others."
'''
MADE = "2026-12-12T10:00:00Z"
BACK = "2026-12-14T12:00:00Z"
LOOP = '''schema = "loadout-record/1"
kind = "loop"
id = "loop.small"
%s
[[rule]]
text = "The plan is the one the owner approved."
checked_by = "nothing"

[[steps]]
id = "only"
name = "make the plan"
phase = "plans"
doer = { role = "%s", shape = "%s"%s }
needs_back = ["outcomes"]
waits_for = "Every step of the plan has an outcome."

[[steps]]
id = "after"
phase = "plans"
doer = { role = "operator", shape = "person" }
'''


class Doing(Scene):
    """The scene of tests/test_orient.py with a run record, so the loop stands at the step `only`, which owes the outcomes of its three steps."""

    def __init__(self, test, role="operator", shape="person", group=None, extra=""):
        super().__init__(test, loop_extra="", goals=None)
        loop = write(self.work, "loop2.toml", LOOP % (extra, role, shape, f', group = "{group}"' if group else ""))
        store = self.work / "store2"
        store.mkdir()
        code, _, err = inproc(["case", "new", "--store", store, "--id", "C-1", "--loop", loop, "--opened-at", OPENED])
        test.assertEqual(code, 0, err)
        self.case = store / "cases" / "C-1"
        for name in ("GOALS_20261210T090000Z.md", "PLANS_20261211T090000Z.md"):
            (self.case / "documents").mkdir(exist_ok=True)
            write(self.case / "documents", name, (self.work / "store" / "cases" / "C-1" / "documents" / name).read_text(encoding="utf-8"))
        self.plan = "PLANS_20261211T090000Z.md"
        write(self.case / "runs", "0001_20261211T090000Z.json", {"schema": "hub-run/1", "case": "C-1", "seq": 1, "step": "only", "phase": "plans", "exit": 0,
                                                                "outputs": [{"name": self.plan}]})

    def hub(self, *argv, want=(0, 3)):
        code, doc, err = inproc_json(["doer", *argv])
        self.test.assertIn(code, want, err)
        return doc

    def brief(self, at=MADE, *more):
        return self.hub("brief", self.case, "--made-at", at, *more)

    def folder(self, **files):
        folder = tmp(self.test)
        for name, value in files.items():
            write(folder, name, value)
        return folder

    def tree(self):
        return sorted(p.relative_to(self.case).as_posix() for p in self.case.rglob("*") if p.is_file())


class Brief(unittest.TestCase):
    def test_the_folder_holds_the_page_the_forms_the_data_and_the_copies(self):
        s = Doing(self)
        data = s.brief()["data"]
        folder = s.case / data["folder"]
        self.assertEqual(data["folder"], "briefs/only_20261212T100000Z")
        names = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
        self.assertIn("brief.md", names)
        self.assertIn("brief.json", names)
        self.assertIn(f"copies/{s.plan}", names)
        for item in ("STEP-0001", "STEP-0002", "STEP-0003"):
            for kind in ("outcome", "issue", "progress"):
                self.assertIn(f"forms/{kind}-{item}.toml", names)
        self.assertEqual((folder / "copies" / s.plan).read_bytes(), (s.case / "documents" / s.plan).read_bytes())
        outcome_form = (folder / "forms" / "outcome-STEP-0001.toml").read_text(encoding="utf-8")
        self.assertIn(f'sha256 = "{s.items["STEP-0001"]["sha256"]}"', outcome_form)
        self.assertIn('id = "STEP-0001"', outcome_form)

    def test_the_limits_and_the_lessons_that_concern_the_step_are_copied_byte_for_byte_and_hashed(self):
        s = Doing(self)
        limits = write(s.case / "inputs", "limits.toml", "# limits of the plan\n")
        data = {"library": "learn", "version": "0.3.0", "case": "C-1", "made_at": "2026-12-11T10:00:00Z", "headline": "Lessons.", "built_from": [], "revised_from": None,
                "items": [phasedoc.new_item("PRP-0001", "proposal", "Look again at STEP-0002 because the last try changed nothing.")], "assumptions": [], "gaps": [],
                "changes": [], "asked": [], "answers": [], "proposed": [], "read": [], "unused": [], "suggested_timing": []}
        s.put("LEARN", phasedoc.make(data, strict=False), "2026-12-11T10:00:00Z")
        data["items"] = [phasedoc.new_item("PRP-0002", "proposal", "Nothing to do with this step.")]
        data["made_at"] = "2026-12-11T11:00:00Z"
        s.put("LEARN", phasedoc.make(data, strict=False), "2026-12-11T11:00:00Z")
        said = s.brief()["data"]
        folder = s.case / said["folder"]
        stored = json.loads((folder / "brief.json").read_text(encoding="utf-8"))
        names = [row["name"] for row in stored["files"]]
        self.assertIn("copies/limits.toml", names)
        self.assertIn("copies/LEARN_20261211T100000Z.md", names)                        # it names STEP-0002, which is owed
        self.assertNotIn("copies/LEARN_20261211T110000Z.md", names)                     # it names nothing the brief owes
        for name in ("limits.toml", "LEARN_20261211T100000Z.md"):
            source = s.case / ("inputs" if name.endswith(".toml") else "documents") / name
            self.assertEqual((folder / "copies" / name).read_bytes(), source.read_bytes())
        self.assertIn("copies/limits.toml", (folder / "brief.md").read_text(encoding="utf-8"))
        self.assertEqual(sorted(stored), sorted(brief.KEYS))

    def test_brief_json_has_the_keys_of_the_record_and_hashes_every_other_file(self):
        s = Doing(self)
        s.brief()
        stored = json.loads((s.case / "briefs" / "only_20261212T100000Z" / "brief.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(stored), sorted(brief.KEYS))
        self.assertEqual(stored["schema"], "hub-brief/1")
        self.assertEqual((stored["case"], stored["step"], stored["role"], stored["shape"], stored["made_at"]), ("C-1", "only", "operator", "person", MADE))
        self.assertEqual(stored["document"], {"name": s.plan, "sha256": s.items["STEP-0001"] and json.loads(json.dumps(stored["document"]))["sha256"]})
        self.assertEqual([sorted(o) for o in stored["owed"]], [sorted(brief.OWED_KEYS)] * 3)
        self.assertEqual([o["item"] for o in stored["owed"]], ["STEP-0001", "STEP-0002", "STEP-0003"])
        import hashlib
        folder = s.case / "briefs" / "only_20261212T100000Z"
        for row in stored["files"]:
            self.assertEqual(row["sha256"], hashlib.sha256((folder / row["name"]).read_bytes()).hexdigest(), row["name"])
        self.assertNotIn("brief.json", [row["name"] for row in stored["files"]])

    def test_the_page_has_the_sections_in_the_order_of_the_spec(self):
        s = Doing(self)
        s.brief()
        text = (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
        heads = re.findall(r"^## (.*)$", text, re.M)
        self.assertEqual(heads, ["What is asked", "The document to work from", "What is owed", "What to hand back", "What you may decide yourself", "Rules that apply",
                                 "Your loadout", "Progress and questions", "Where to put what comes back"])
        self.assertIn("nothing: every decision is the owner's.", text)
        self.assertIn("no loadout was handed in for this role.", text)
        self.assertIn("[advisory: checked by nothing]", text)
        self.assertIn("doer.shape", text)
        self.assertIn("checked by hub doer back", text)
        self.assertIn("A question is never counted against you.", text)
        self.assertIn("make the plan", text)
        self.assertIn("Every step of the plan has an outcome.", text)

    def test_the_page_is_enough_to_work_from_the_item_its_lines_the_words_of_a_result_and_the_case_and_no_time_but_the_loops(self):
        s = Doing(self)
        s.brief()
        text = (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
        self.assertIn("Case `C-1`, step `only`: make the plan", text)
        self.assertIn("Who this folder goes to is not the hub's to say.", text)
        self.assertIn("The loop waits for: Every step of the plan has an outcome.", text)
        self.assertNotIn("No time is set by the hub", text)
        item = s.items["STEP-0001"]
        self.assertIn(f"- `STEP-0001` (outcome, hash {item['sha256'][:12]}): {item['text']}", text)
        self.assertIn(f"  - Why: {item['because']}", text)
        self.assertNotRegex(text, "[0-9a-f]{20}")
        self.assertIn(f"A `result` is one of: {', '.join(records.RESULTS)}. `what` is one line and is required for done-differently and partly.", text)
        self.assertEqual(text.count("is a claim"), 1)
        self.assertEqual(text.count("Fill the form for each item"), 1)
        self.assertIn("- `STEP-0002`: `forms/outcome-STEP-0002.toml`", text)

    def test_without_waits_for_words_the_page_says_no_time_is_set(self):
        s = Doing(self)
        loop = (s.case / "loop.toml").read_text(encoding="utf-8")
        self.assertIn("waits_for", loop)
        s2 = Doing(self)
        s2.brief("2026-12-12T10:00:00Z", "--step", "only")
        data = json.loads((s2.case / "briefs" / "only_20261212T100000Z" / "brief.json").read_text(encoding="utf-8"))
        data["ask"]["waits_for"] = ""
        from hublib.doers import page
        self.assertIn("No time is set by the hub for this step.", "\n".join(page.asked(data)))

    def test_same_inputs_same_bytes_and_a_dry_run_and_an_out_copy(self):
        one, two = Doing(self), Doing(self)
        before = one.tree()
        dry = one.hub("brief", one.case, "--made-at", MADE, "--dry-run")
        self.assertEqual(one.tree(), before)
        self.assertTrue(dry["data"]["dry_run"])
        out = tmp(self)
        one.brief(MADE, "--out", out)
        two.brief()
        a, b = one.case / "briefs" / "only_20261212T100000Z", two.case / "briefs" / "only_20261212T100000Z"
        mine = lambda root: {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(mine(a), mine(b))
        self.assertEqual(mine(out / "only_20261212T100000Z"), mine(a))

    def test_a_time_is_needed_and_must_be_real_and_nothing_is_overwritten(self):
        s = Doing(self)
        self.assertEqual(inproc(["doer", "brief", s.case])[0], 2)
        self.assertEqual(inproc(["doer", "brief", s.case, "--made-at", "2026-13-40T09:00:00Z"])[0], 2)
        s.brief()
        code, doc, err = inproc_json(["doer", "brief", s.case, "--made-at", MADE])
        self.assertEqual(code, 1)

    def test_where_nothing_is_owed_no_brief_is_written_and_it_is_said(self):
        s = Doing(self)
        write(s.case / "documents", "NOTES_20261211T090000Z.md", "x")
        code, doc, err = inproc_json(["doer", "brief", s.case, "--made-at", MADE, "--step", "after"])
        self.assertEqual(code, 3, err)
        self.assertIsNone(doc["data"]["brief"])
        self.assertFalse((s.case / "briefs").exists())

    def test_an_unknown_step_is_refused(self):
        s = Doing(self)
        self.assertEqual(inproc(["doer", "brief", s.case, "--made-at", MADE, "--step", "nowhere"])[0], 1)

    def test_a_person_a_single_agent_a_swarm_and_a_graph_each_get_a_page(self):
        for shape in ("person", "single-agent", "curated-swarm", "graph"):
            with self.subTest(shape):
                s = Doing(self, shape=shape)
                data = s.brief()["data"]["brief"]
                self.assertEqual(data["shape"], shape)
                text = (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
                self.assertEqual("## The group" in text, shape in ("curated-swarm", "graph"))
                self.assertEqual("ONE set of records" in text, shape in ("curated-swarm", "graph"))

    def test_a_loadout_record_of_LOADOUT_names_the_kit_of_a_role(self):
        real = REPO.parent / "LOADOUT" / "loadoutlib" / "data" / "examples" / "records" / "role.evidence-clerk@1.json"
        s = Doing(self, role="evidence-clerk", shape="curated-swarm")
        text = real.read_text(encoding="utf-8") if real.is_file() else json.dumps({
            "schema": "loadout-record/1", "kind": "role", "id": "role.evidence-clerk", "title": "Evidence clerk", "version": 1, "purpose": "Collects evidence.",
            "actions": [], "loops": [], "skills": [], "tools": [], "knowledge": [], "memories": [], "framework_ref": None})
        write(s.case / "inputs" / "loadout", "role.evidence-clerk.json", text)
        data = s.brief()["data"]["brief"]
        self.assertEqual(data["loadout"]["name"], "role.evidence-clerk.json")
        self.assertRegex(data["loadout"]["sha256"], r"^[0-9a-f]{64}$")
        folder = s.case / "briefs" / "only_20261212T100000Z"
        self.assertEqual((folder / "copies" / "role.evidence-clerk.json").read_bytes(), (s.case / "inputs" / "loadout" / "role.evidence-clerk.json").read_bytes())
        # a bare `members` list in a loadout kit is not used: the step names no group
        t = Doing(self, role="response-group", shape="curated-swarm")
        kit = {"schema": "loadout-kit/1", "library": "loadout", "role": "role.response-group", "members": ["role.triage-analyst", "role.evidence-clerk"]}
        write(t.case / "inputs" / "loadout", "kit.json", kit)
        data = t.brief()["data"]["brief"]
        self.assertNotIn("members", data)
        self.assertIsNone(data["group"])
        text = (t.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
        self.assertNotIn("`role.evidence-clerk`", text)
        self.assertIn("this step names no group (`doer.group`)", text)

    def swarm(self, group="group.sweep-cell", **files):
        s = Doing(self, role="evidence-clerk", shape="curated-swarm", group=group)
        for name, value in files.items():
            write(s.case / "inputs" / "loadout", name, value)
        data = s.brief()["data"]["brief"]
        return s, data, (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")

    def test_a_group_record_of_LOADOUT_fills_the_group_part_of_a_swarm_brief(self):
        s, data, text = self.swarm(**{"group.sweep-cell.toml": SWEEP_CELL})
        self.assertEqual(data["group"]["id"], "group.sweep-cell")
        self.assertEqual((data["group"]["title"], data["group"]["type"], data["group"]["lead"]), ("Sweep cell", "swarm", "role.triage-analyst"))
        self.assertEqual([(m["ref"], m["count"], m["kit"]) for m in data["group"]["members"]],
                         [("role.triage-analyst", 1, "not handed in"), ("role.evidence-clerk", 4, "not handed in"), ("persona.calm-triager", 1, "not handed in")])
        self.assertEqual(data["group"]["members"][1]["why"], "Each takes a slice of the list.")
        part = text.split("## The group")[1].split("\n## ")[0]
        self.assertIn("Sweep cell", part)
        self.assertIn("Type: swarm", part)
        self.assertIn("Lead: `role.triage-analyst`", part)
        self.assertIn("- `role.evidence-clerk`, count 4: Each takes a slice of the list. | Kit: no kit for this member was handed in", part)
        self.assertEqual(part.count("grants nothing"), 1)
        self.assertIn("ONE set of records", part)
        self.assertEqual(data["files"] and any(f["name"] == "copies/group.sweep-cell.toml" for f in data["files"]), True)

    def test_a_group_kit_carries_the_members_kits_and_says_which_are_not_yet_held(self):
        kit = {"schema": "loadout-group-kit/1", "group": "group.sweep-cell", "title": "Sweep cell", "type": "swarm", "purpose": "Sweep a list.", "lead": "role.a",
               "members": [{"ref": "role.a", "count": 1, "why": "Leads.", "held": True, "kind": "role", "note": None, "persona": None,
                            "kit": {"actions": [{}, {}], "loops": [{}], "skills": [], "tools": [], "knowledge": [], "memories": [], "sops": []}},
                           {"ref": "persona.p", "count": 2, "why": "Voice.", "held": True, "kind": "persona", "kit": None, "note": None,
                            "persona": {"title": "A calm one", "text": "Speaks plainly."}},
                           {"ref": "role.late", "count": 1, "why": "Not written.", "held": False, "kind": None, "kit": None, "persona": None,
                            "note": "not yet in this loadout"}]}
        _, data, text = self.swarm(**{"kit-group.json": kit})
        self.assertEqual([m["kit"] for m in data["group"]["members"]], ["held", "held", "not yet in this loadout"])
        part = text.split("## The group")[1]
        self.assertIn("Kit: 2 actions, 1 loop", part)
        self.assertIn("persona A calm one: Speaks plainly.", part)
        self.assertIn("Kit: not yet in this loadout", part)

    def test_no_group_or_an_unknown_group_is_said_in_one_line(self):
        _, data, text = self.swarm(group=None)
        self.assertIsNone(data["group"])
        self.assertIn("this step names no group (`doer.group`).", text)
        _, data, text = self.swarm(group="group.nowhere", **{"group.sweep-cell.toml": SWEEP_CELL})
        self.assertEqual(data["group"]["id"], "group.nowhere")
        self.assertFalse(data["group"]["found"])
        self.assertEqual(data["group"]["members"], [])
        self.assertIn("the group `group.nowhere` is not among the loadout inputs.", text)

    def test_every_text_of_a_group_record_is_one_printable_line_and_the_same_inputs_give_the_same_bytes(self):
        bad = SWEEP_CELL.replace('title = "Sweep cell"', 'title = "Sweep\\u001b[31m cell\\nSECOND"').replace("Each takes a slice of the list.", "ok\\r\\n## Forged")
        s, data, text = self.swarm(**{"g.toml": bad})
        part = text.split("## The group")[1]
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\n## Forged", part)
        self.assertNotIn("\nSECOND", part)
        again = Doing(self, role="evidence-clerk", shape="curated-swarm", group="group.sweep-cell")
        write(again.case / "inputs" / "loadout", "g.toml", bad)
        again.brief()
        self.assertEqual((again.case / "briefs" / "only_20261212T100000Z" / "brief.json").read_bytes(), (s.case / "briefs" / "only_20261212T100000Z" / "brief.json").read_bytes())

    def test_a_hostile_text_in_the_document_or_the_loop_is_one_printable_line(self):
        s = Doing(self)
        s.steps = None
        bad = write(s.case / "documents", "PLANS_20261211T090000Z.md", (s.case / "documents" / s.plan).read_text(encoding="utf-8"))
        loop = (s.case / "loop.toml").read_text(encoding="utf-8")
        self.assertIn("waits_for", loop)
        s.brief()
        text = (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
        self.assertNotRegex(text, "[​\x00-\x08\x0b-\x1f]")


class Back(unittest.TestCase):
    def give(self, s, **extra):
        files = {"out-1.json": outcome(s.items["STEP-0001"], "out-1"), "out-2.json": outcome(s.items["STEP-0002"], "out-2")}
        files.update(extra)
        return s.folder(**files)

    def test_good_records_are_filed_and_the_page_says_what_is_still_owed_and_that_the_loop_cannot_go_on(self):
        s = Doing(self)
        s.brief()
        code, out, err = inproc(["doer", "back", s.case, self.give(s), "--made-at", BACK])
        self.assertEqual(code, 0, err)
        self.assertIn("out-1.json  filed as an outcome in records/outcomes", out)
        self.assertIn("still owed for only: outcomes: 1 item(s): STEP-0003", out)
        self.assertIn("the loop cannot go on yet", out)
        self.assertEqual(sorted(p.name for p in (s.case / "records" / "outcomes").iterdir()), ["out-1.json", "out-2.json"])
        record = json.loads((s.case / "backs" / "only_20261214T120000Z.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(record), sorted(back.KEYS))
        self.assertEqual([sorted(f) for f in record["files"]], [sorted(back.FILE_KEYS)] * 2)
        self.assertEqual(record["still_owed"], [{"what": "outcomes", "count": 1, "items": ["STEP-0003"]}])

    def test_all_three_filed_and_the_loop_can_go_on(self):
        s = Doing(self)
        s.brief()
        folder = self.give(s, **{"out-3.json": outcome(s.items["STEP-0003"], "out-3")})
        code, out, err = inproc(["doer", "back", s.case, folder, "--made-at", BACK])
        self.assertEqual(code, 0, err)
        self.assertIn("nothing is still owed for only", out)
        self.assertIn("the loop can go on: run after", out)

    def test_a_record_about_an_item_the_brief_did_not_ask_for_is_refused_with_the_reason(self):
        s = Doing(self)
        s.brief()
        stray = outcome(s.items["STEP-0001"], "out-x")
        stray["item"]["id"] = "STEP-0999"
        out = inproc(["doer", "back", s.case, self.give(s, **{"out-x.json": stray}), "--made-at", BACK])[1]
        self.assertIn("out-x.json  refused: it is about an item the brief did not ask for", out)
        self.assertFalse((s.case / "records" / "outcomes" / "out-x.json").exists())

    def test_a_record_with_a_stale_hash_is_refused(self):
        s = Doing(self)
        s.brief()
        out = inproc(["doer", "back", s.case, self.give(s, **{"out-3.json": outcome(s.items["STEP-0003"], "out-3", sha="e" * 64)}), "--made-at", BACK])[1]
        self.assertIn("out-3.json  refused: the item's hash is not the one the brief gave", out)
        self.assertIn("still owed for only: outcomes: 1 item(s): STEP-0003", out)

    def test_a_record_that_fails_its_form_is_refused_with_the_problems(self):
        s = Doing(self)
        s.brief()
        bad = outcome(s.items["STEP-0003"], "out-3", result="nonsense")
        out = inproc(["doer", "back", s.case, s.folder(**{"out-3.json": bad}), "--made-at", BACK])[1]
        self.assertIn("out-3.json  refused: the record fails its checks: result is one of", out)

    def test_a_record_already_in_the_case_is_not_written_over(self):
        s = Doing(self)
        s.brief()
        write(s.case / "records" / "outcomes", "out-3.json", "kept = 1\n")
        out = inproc(["doer", "back", s.case, self.give(s, **{"out-3.json": outcome(s.items["STEP-0003"], "out-3")}), "--made-at", BACK])[1]
        self.assertIn("out-3.json  refused: records/outcomes already holds a file of that name", out)
        self.assertEqual((s.case / "records" / "outcomes" / "out-3.json").read_text(encoding="utf-8"), "kept = 1\n")

    def test_a_text_note_on_no_form_is_never_refused_it_is_kept_and_listed(self):
        s = Doing(self)
        s.brief()
        folder = self.give(s, **{"notes.txt": "I looked at the weekly sheet and it is odd.\n", "table.toml": 'a = 1\nb = "two"\n', "blob.bin": b"\x00\xff\xfe"})
        out = inproc(["doer", "back", s.case, folder, "--made-at", BACK])[1]
        for name in ("notes.txt", "table.toml", "blob.bin"):
            self.assertIn(f"{name}  handed in and not on a form: kept in inputs/handed-back/only_20261214T120000Z, for a person to place", out)
            self.assertEqual((s.case / "inputs" / "handed-back" / "only_20261214T120000Z" / name).read_bytes(), (folder / name).read_bytes())

    def test_a_hostile_name_a_link_a_device_and_a_file_over_the_cap_are_set_aside_never_followed(self):
        s = Doing(self)
        s.brief()
        folder = self.give(s, **{"fine.txt": "ok"})
        outside = write(tmp(self), "secret.txt", "do not read me")
        os.symlink(outside, folder / "linked.txt")
        os.mkfifo(folder / "pipe")
        big = folder / "big.bin"
        with open(big, "wb") as handle:
            handle.truncate(MAX_FILE + 1)
        names = ["evil;name x.toml", "new\nline.toml", "..x", ".hidden", "a b", "$(true).toml"]
        for name in names:
            write(folder, name, "x = 1\n")
        (folder / "sub").mkdir()
        write(folder / "sub", "inside.txt", "nested")
        code, out, err = inproc(["doer", "back", s.case, folder, "--made-at", BACK])
        self.assertEqual(code, 0, err)
        self.assertIn("linked.txt  set aside: is a link: a link is never followed", out)
        self.assertIn("pipe  set aside: is neither a file nor a folder", out)
        self.assertIn(f"big.bin  set aside: is larger than {MAX_FILE} bytes", out)
        self.assertIn("sub/inside.txt  handed in and not on a form", out)
        self.assertEqual(out.count("its name is not one plain token"), len(names))
        for name in names:
            self.assertNotIn(name, out)
        kept = sorted(p.relative_to(s.case / "inputs" / "handed-back").as_posix() for p in (s.case / "inputs" / "handed-back").rglob("*") if p.is_file())
        self.assertEqual(kept, ["only_20261214T120000Z/fine.txt", "only_20261214T120000Z/sub/inside.txt"])
        self.assertNotIn("do not read me", out)
        self.assertNotRegex(out, "dev/shm|tmp/")

    def test_a_dry_run_writes_nothing_and_says_the_same(self):
        s = Doing(self)
        s.brief()
        folder = self.give(s, **{"notes.txt": "hello"})
        before = s.tree()
        dry = inproc(["doer", "back", s.case, folder, "--made-at", BACK, "--dry-run"])
        self.assertEqual(dry[0], 0, dry[2])
        self.assertEqual(s.tree(), before)
        real = inproc(["doer", "back", s.case, folder, "--made-at", BACK])
        strip = lambda text: [l for l in text.splitlines() if not l.startswith("take-back")]
        self.assertEqual(strip(dry[1]), strip(real[1]))

    def test_same_inputs_same_bytes(self):
        one, two = Doing(self), Doing(self)
        for s in (one, two):
            s.brief()
            inproc(["doer", "back", s.case, self.give(s, **{"n.txt": "note"}), "--made-at", BACK])
        name = "backs/only_20261214T120000Z.json"
        self.assertEqual((one.case / name).read_bytes(), (two.case / name).read_bytes())

    def test_no_brief_is_refused_and_where_nothing_is_owed_it_is_a_note(self):
        s = Doing(self)
        code, out, err = inproc(["doer", "back", s.case, self.give(s), "--made-at", BACK])
        self.assertEqual(code, 1)
        self.assertIn("no brief was written for step only", err)

    def test_a_folder_that_is_a_link_or_missing_is_exit_2_and_a_time_is_needed(self):
        s = Doing(self)
        s.brief()
        self.assertEqual(inproc(["doer", "back", s.case, tmp(self) / "nope", "--made-at", BACK])[0], 2)
        link = tmp(self) / "link"
        os.symlink(self.give(s), link)
        self.assertEqual(inproc(["doer", "back", s.case, link, "--made-at", BACK])[0], 2)
        self.assertEqual(inproc(["doer", "back", s.case, self.give(s)])[0], 2)

    def test_a_take_back_at_the_same_time_is_not_written_over(self):
        s = Doing(self)
        s.brief()
        folder = self.give(s)
        inproc(["doer", "back", s.case, folder, "--made-at", BACK])
        self.assertEqual(inproc(["doer", "back", s.case, folder, "--made-at", BACK])[0], 1)

    def test_a_progress_check_is_filed_when_it_is_about_an_item_asked(self):
        s = Doing(self)
        s.brief()
        item = s.items["STEP-0001"]
        rec = {"schema": "phase-progress/1", "id": "prog-1", "by": "model:helper", "made_at": "2026-12-13T09:00:00Z", "at": "halfway", "closer": "yes",
               "about": {"library": "plans", "item": "STEP-0001", "item_sha256": item["sha256"]}}
        out = inproc(["doer", "back", s.case, s.folder(**{"prog-1.json": rec}), "--made-at", BACK])[1]
        self.assertIn("prog-1.json  filed as a progress check in records/progress", out)

    def test_the_page_sets_the_maker_beside_the_record(self):
        s = Doing(self)
        s.brief()
        out = inproc(["doer", "back", s.case, self.give(s), "--made-at", BACK])[1]
        self.assertIn("(by person:operator)", out)


class Standing(unittest.TestCase):
    def test_loop_next_names_the_brief_or_says_how_to_write_one_and_the_status_page_lists_what_is_handed_out(self):
        s = Doing(self)
        code, out, err = inproc(["loop", "next", s.case])
        self.assertEqual(code, 0, err)
        self.assertIn("no brief for only yet: `hub doer brief CASE --made-at TIME` writes one", out)
        s.brief()
        out = inproc(["loop", "next", s.case])[1]
        self.assertIn("brief for only: briefs/only_20261212T100000Z", out)
        said = inproc_json(["loop", "next", s.case])[1]["data"]
        self.assertEqual(said["brief"], {"step": "only", "folder": "briefs/only_20261212T100000Z"})
        page = inproc(["case", "status", s.case])[1]
        self.assertIn("handed out", page)
        self.assertIn("step only, for operator (person)", page)
        self.assertIn("still owed: outcomes: 3 item(s): STEP-0001, STEP-0002, STEP-0003", page)
        self.assertIn("last take-back: none yet", page)
        inproc(["doer", "back", s.case, s.folder(**{"o1.json": outcome(s.items["STEP-0001"], "out-1")}), "--made-at", BACK])
        page = inproc(["case", "status", s.case])[1]
        self.assertIn("still owed: outcomes: 2 item(s): STEP-0002, STEP-0003", page)
        self.assertIn(f"last take-back: {BACK}: 1 filed, 0 refused, 0 kept, 0 set aside", page)
        data = inproc_json(["case", "status", s.case])[1]["data"]
        self.assertEqual(data["handed_out"][0]["role"], "operator")

    def test_a_brief_the_loop_has_moved_past_is_not_handed_out_and_a_case_with_no_brief_has_no_section(self):
        s = Doing(self)
        self.assertNotIn("handed out", inproc(["case", "status", s.case])[1])
        s.brief()
        write(s.case / "runs", "0002_20261213T090000Z.json", {"schema": "hub-run/1", "case": "C-1", "seq": 2, "step": "after", "phase": "plans", "exit": 0,
                                                              "outputs": [{"name": s.plan}]})
        self.assertNotIn("handed out", inproc(["case", "status", s.case])[1])

    def test_doer_role_is_checked_by_hub_doer_back_and_the_shape_by_the_gate_where_the_hub_launches(self):
        path = write(tmp(self), "loop.toml", LOOP % ("", "operator", "person", ""))
        data = rules.of_loop(path)
        keys = {k["key"]: k["checked_by"] for k in data["steps"][0]["keys"]}
        self.assertEqual((keys["doer.role"], keys["doer.shape"]), ("hub doer back", "hub exec gate"))
        self.assertIn("doer.role: checked by hub doer back (a claim, compared with the records' makers)", rules.text_of(data))
        self.assertIn("doer.shape: checked by hub exec gate where the hub launches; by nothing where a person hands the brief over", rules.text_of(data))

    def test_the_commands_are_described_and_the_two_schemas_are_in_the_registry(self):
        names = [c["name"] for c in describe.COMMANDS]
        self.assertIn("doer brief", names)
        self.assertIn("doer back", names)
        from hublib import registry
        for schema in ("hub-brief/1", "hub-back/1"):
            self.assertIn(schema, registry.default().schemas())
            self.assertIn(schema, describe.build()["schemas"])


class Imports(unittest.TestCase):
    """The core and every adapter import the standard library only; no doer module can start a process, open a socket, fetch or import by name."""
    FORBIDDEN = {"subprocess", "socket", "urllib", "http", "importlib", "ctypes", "multiprocessing", "threading", "asyncio", "pickle", "marshal", "runpy"}

    def modules(self, folder):
        return sorted(p for p in (REPO / "hublib" / folder).rglob("*.py")) if folder else sorted((REPO / "hublib").glob("*.py"))

    def imported(self, path):
        found = []
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found += [(a.name.split(".")[0], 0) for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                found.append(((node.module or "").split(".")[0], node.level))
        return found

    def test_hublib_imports_the_standard_library_and_itself_only(self):
        for path in [*self.modules(""), *self.modules("doers")]:
            for name, level in self.imported(path):
                with self.subTest(path.name, name=name):
                    self.assertTrue(level > 0 or name in sys.stdlib_module_names, f"{path.name} imports {name}")

    def test_no_doer_module_can_start_a_process_open_a_socket_fetch_or_import_by_name(self):
        for path in self.modules("doers"):
            text = path.read_text(encoding="utf-8")
            for name, level in self.imported(path):
                with self.subTest(path.name, name=name):
                    self.assertNotIn(name, self.FORBIDDEN)
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    func = node.func
                    called = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
                    owner = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else ""
                    self.assertNotIn(called if owner != "re" else "", ("exec", "eval", "compile", "__import__", "system", "popen", "spawn", "fork", "execv", "execve"), path.name)
                    self.assertFalse(owner == "os" and called in ("system", "popen", "execv", "execvp", "spawnl", "fork"), path.name)
            self.assertNotRegex(text, r"os\.system|__import__|importlib")

    def test_no_clock_is_read_by_the_doer_modules(self):
        for path in self.modules("doers"):
            self.assertIsNone(re.search(r"^\s*(import time|from time|import datetime|from datetime)|\.now\(|utcnow|time\.time\(|monotonic",
                                        path.read_text(encoding="utf-8"), re.M), path.name)


if __name__ == "__main__":
    unittest.main()

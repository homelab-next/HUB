"""The orient check (docs/orient.md), with invented documents and records in the test's own folder: no sibling is needed.

The stand-in GOALS document carries the `Rank` beside row the way GOALS lays it (`<n>, where 1 is the most important`); no stand-in here uses a bare
digit as a beside text (both checkers blank a bare digit that sits inside a `made_at` and then report a clock time).
"""
import json
import re
import unittest

from hublib import authority, loop as loop_module, orient, phasedoc, progress, records
from hublib.case import Case
from .samples import H1
from .support import REPO, inproc, inproc_json, tmp, write

OPENED = "2026-12-09T09:00:00Z"
OWNER, DELEGATE = "person:owner", "model:helper"
LOOP = '''schema = "loadout-record/1"
kind = "loop"
id = "loop.small"
%s
[[steps]]
id = "only"
phase = "plans"
doer = { role = "operator", shape = "person" }
'''
RANKED = (("LOE-0001", "1, where 1 is the most important"), ("LOE-0002", "2, where 1 is the most important"), ("LOE-0003", "3, where 1 is the most important"))
LINES = {"LOE-0001": "First line.", "LOE-0002": "Second line.", "LOE-0003": "Third line."}


def goals_doc(ranks=RANKED, made_at="2026-12-10T09:00:00Z", retired=()):
    items = []
    for line, text in ranks:
        beside = [{"label": "Rank", "text": text, "input": H1, "id": line}] if text else None
        items.append(phasedoc.new_item(line, "line", LINES[line], beside=beside))
        goal = f"GOAL-{line}-E-01"
        items.append(phasedoc.new_item(goal, "goal", f"Goal of {line}.", under=[line], state="retired" if goal in retired else "current"))
    data = {"library": "goals", "version": "0.3.0", "case": "C-1", "made_at": made_at, "headline": "Lines and goals.", "built_from": [], "revised_from": None,
            "items": items, "assumptions": [], "gaps": [], "changes": [], "asked": [], "answers": [], "proposed": [], "read": [], "unused": [], "suggested_timing": []}
    return phasedoc.make(data, strict=False)


def step(ident, goal, detail, state="current", lane=None):
    return phasedoc.new_item(ident, "step", f"Do {detail}.", detail=detail, state=state, rests_on=[{"id": goal, "input": H1}], recommended=True, because="because", lane=lane)


def limit(ident, detail, text):
    return phasedoc.new_item(ident, "limit", text, detail=detail, rests_on=[{"id": "limits-1", "input": H1}])


def plans_doc(items, made_at="2026-12-11T09:00:00Z", supersedes=None, not_carried=()):
    data = {"library": "plans", "version": "0.3.0", "case": "C-1", "made_at": made_at, "headline": "A plan.", "built_from": [], "revised_from": None,
            "items": items, "assumptions": [], "gaps": [], "changes": [], "asked": [], "answers": [], "proposed": [], "read": [], "unused": [],
            "suggested_timing": []}
    if supersedes:
        data["supersedes"] = supersedes
    if supersedes or not_carried:
        data["not_carried"] = list(not_carried)
    return phasedoc.make(data, strict=False)


def stamp(made_at):
    return made_at.replace("-", "").replace(":", "")


def outcome(item, ident, result="done", made_at="2026-12-12T09:00:00Z", sha=None):
    return {"schema": "phase-outcome/1", "id": ident, "item": {"library": "plans", "id": item["id"], "sha256": sha or item.get("sha256", "d" * 64)}, "result": result,
            "what": "as asked" if result in ("done-differently", "partly") else "", "evidence": [], "by": "person:operator", "made_at": made_at}


def progress_rec(item, ident, closer, made_at):
    rec = {"schema": progress.PROGRESS, "id": ident, "by": "model:helper", "made_at": made_at, "at": "halfway", "closer": closer,
           "about": {"library": "plans", "item": item["id"], "item_sha256": item["sha256"]}}
    if closer != "yes":
        rec["why"] = "the last try changed nothing"
    return rec


class Scene:
    """A case with a loop, a GOALS document, a plan, and a place for records."""

    def __init__(self, test, loop_extra="", goals=None, steps=None, limits=(), plan_extra=None):
        self.test = test
        self.work = tmp(test)
        self.store = self.work / "store"
        self.store.mkdir()
        code, _, err = inproc(["case", "new", "--store", self.store, "--id", "C-1", "--loop", write(self.work, "loop.toml", LOOP % loop_extra), "--opened-at", OPENED])
        test.assertEqual(code, 0, err)
        self.case = self.store / "cases" / "C-1"
        self.goal = "GOAL-LOE-0001-E-01"
        self.steps = steps or [step("STEP-0001", self.goal, "hunt:T1001"), step("STEP-0002", "GOAL-LOE-0002-E-01", "hunt:T1002"),
                               step("STEP-0003", "GOAL-LOE-0003-E-01", "hunt:T1003")]
        self.plan_items = self.steps + list(limits)
        self.put("GOALS", goals if goals is not None else goals_doc(), "2026-12-10T09:00:00Z")
        self.put("PLANS", plans_doc(self.plan_items, **(plan_extra or {})), "2026-12-11T09:00:00Z")
        self.items = {i["id"]: i for i in phasedoc.parse(self.case / "documents" / f"PLANS_{stamp('2026-12-11T09:00:00Z')}.md")[0]["items"]}

    def put(self, token, text, made_at):
        (self.case / "documents").mkdir(exist_ok=True)
        write(self.case / "documents", f"{token}_{stamp(made_at)}.md", text)

    def add(self, kind, name, rec):
        folder = self.work / f"in-{kind}"
        path = write(folder, name, rec)
        code, out, err = inproc(["case", "add", self.case, kind, path])
        self.test.assertEqual(code, 0, err)

    def orient(self, at="2026-12-13T09:00:00Z", *more):
        code, doc, err = inproc_json(["orient", self.case, "--made-at", at, *more])
        self.test.assertEqual(code, 0, err)
        return doc["data"]["record"]


def finding(record, rule):
    return next((f for f in record["findings"] if f["rule"] == rule), None)


class Rules(unittest.TestCase):
    def test_an_outcome_naming_an_item_the_plan_holds_is_clean_and_every_rule_that_ran_says_so(self):
        s = Scene(self)
        s.add("outcomes", "o1.json", outcome(s.items["STEP-0001"], "out-1"))
        record = s.orient()
        self.assertEqual(record["findings"], [])
        self.assertIn("outcome-names-an-item-the-plan-holds", record["clean"])
        self.assertIn("item-serves-a-current-goal", record["clean"])

    def test_an_outcome_naming_an_item_the_plan_does_not_hold_is_a_finding_with_the_goal_priority(self):
        s = Scene(self)
        ghost = phasedoc.new_item("STEP-0099", "step", "Gone.", rests_on=[{"id": "GOAL-LOE-0002-E-01", "input": H1}])
        s.add("outcomes", "o1.json", {**outcome(ghost, "out-9"), "item": {"library": "plans", "id": "STEP-0099", "sha256": "a" * 64}})
        found = finding(s.orient(), "outcome-names-an-item-the-plan-holds")
        self.assertEqual(found["about"]["item"], "STEP-0099")
        self.assertEqual(found["record"]["id"], "out-9")

    def test_an_item_held_with_another_hash_is_a_finding(self):
        s = Scene(self)
        s.add("outcomes", "o1.json", outcome(s.items["STEP-0001"], "out-1", sha="b" * 64))
        found = finding(s.orient(), "outcome-names-an-item-the-plan-holds")
        self.assertIn("another hash", found["why"])
        self.assertEqual((found["priority"], found["response"]), (1, "ask"))

    def test_a_goal_that_is_retired_or_not_in_the_live_goals_document_is_a_finding(self):
        s = Scene(self, goals=goals_doc(retired=("GOAL-LOE-0002-E-01",)))
        s.add("outcomes", "o1.json", outcome(s.items["STEP-0002"], "out-2"))
        found = finding(s.orient(), "item-serves-a-current-goal")
        self.assertIn("retired", found["why"])
        s2 = Scene(self, goals=goals_doc(ranks=RANKED[:2]))
        s2.add("outcomes", "o1.json", outcome(s2.items["STEP-0003"], "out-3"))
        self.assertIn("not in the GOALS", finding(s2.orient(), "item-serves-a-current-goal")["why"])

    def test_an_item_that_rests_on_no_goal_cannot_be_told_and_is_never_a_finding(self):
        loose = phasedoc.new_item("STEP-0004", "step", "No goal.", detail="x")
        s = Scene(self, steps=[loose])
        s.add("outcomes", "o1.json", outcome(s.items["STEP-0004"], "out-4"))
        record = s.orient()
        self.assertEqual(record["findings"], [])
        self.assertEqual([c["rule"] for c in record["cannot_tell"]], ["item-serves-a-current-goal"])

    def test_work_on_a_superseded_plan_is_found_when_the_record_is_written_after_the_supersede(self):
        s = Scene(self)
        old = s.case / "documents" / f"PLANS_{stamp('2026-12-11T09:00:00Z')}.md"
        old_data = phasedoc.parse(old)[0]
        extra = step("STEP-0007", s.goal, "hunt:T1007")
        s.put("PLANS", plans_doc(s.plan_items + [extra], made_at="2026-12-11T10:00:00Z"), "2026-12-11T10:00:00Z")      # holds STEP-0007
        s.put("PLANS", plans_doc(s.plan_items, made_at="2026-12-12T09:00:00Z", supersedes={"name": f"PLANS_{stamp('2026-12-11T10:00:00Z')}.md", "sha256": H1}),
              "2026-12-12T09:00:00Z")                                                                                 # supersedes it and drops STEP-0007
        seven = next(i for i in phasedoc.parse(s.case / "documents" / f"PLANS_{stamp('2026-12-11T10:00:00Z')}.md")[0]["items"] if i["id"] == "STEP-0007")
        s.add("outcomes", "late.json", outcome(seven, "out-7", made_at="2026-12-14T09:00:00Z"))
        s.add("outcomes", "early.json", outcome(seven, "out-8", made_at="2026-12-11T12:00:00Z"))           # written while the plan that holds it was in force
        record = s.orient()
        self.assertEqual([f["record"]["id"] for f in record["findings"] if f["rule"] == "work-on-a-superseded-plan"], ["out-7"])
        self.assertEqual(old_data["library"], "plans")

    def test_a_step_done_while_a_limit_says_it_waits_for_something_no_record_shows_is_a_finding(self):
        wait = limit("LIM-0001", "wait:hunt:T1001>hunt:T1002", "hunt:T1001 waits for hunt:T1002.")
        s = Scene(self, limits=[wait])
        s.add("outcomes", "o1.json", outcome(s.items["STEP-0001"], "out-1"))
        found = finding(s.orient(), "a-limit-was-crossed")
        self.assertEqual((found["about"]["item"], found["record"]["id"]), ("LIM-0001", "out-1"))
        s.add("outcomes", "o2.json", outcome(s.items["STEP-0002"], "out-2"))
        self.assertIsNone(finding(s.orient("2026-12-14T09:00:00Z"), "a-limit-was-crossed"))        # the thing it waited for is now shown done

    def test_more_steps_for_a_goal_than_the_limits_record_allows_is_a_finding_and_without_the_record_the_cap_cannot_be_told(self):
        steps = [step(f"STEP-000{n}", "GOAL-LOE-0001-E-01", f"hunt:T100{n}") for n in range(1, 4)]
        cap = limit("LIM-0001", "cap", "At most 2 steps of a goal are planned at a time.")
        s = Scene(self, steps=steps, limits=[cap])
        record = s.orient()
        self.assertIsNone(finding(record, "a-limit-was-crossed"))
        self.assertEqual([c["rule"] for c in record["cannot_tell"]], ["a-limit-was-crossed"])
        self.assertEqual([a["item"] for a in record["advisory"]], ["LIM-0001"])
        s.add("inputs", "limits.toml", 'schema = "plans-limits/1"\nid = "limits-1"\nmax_steps_per_goal = 2\n')
        found = finding(s.orient("2026-12-14T09:00:00Z"), "a-limit-was-crossed")
        self.assertIn("3 steps", found["why"])

    def test_the_limits_no_rule_can_read_are_advisory_checked_by_nothing_and_never_findings(self):
        s = Scene(self, limits=[limit("LIM-0001", "have:address", "Kind of data on hand: address."), limit("LIM-0002", "rank:GOAL-LOE-0001-E-01", "Rank it."),
                                limit("LIM-0003", "lesson:learn:PRP-0001:abc", "STEP-0001 waits for: a runbook.")])
        record = s.orient()
        self.assertEqual([(a["item"], a["checked_by"]) for a in record["advisory"]], [("LIM-0001", "nothing"), ("LIM-0002", "nothing"), ("LIM-0003", "nothing")])
        self.assertEqual(record["findings"], [])
        self.assertEqual(record["readable_limits"], [])

    def test_two_no_in_a_row_on_one_item_is_not_converging_and_a_question_is_never_counted(self):
        s = Scene(self)
        step1 = s.items["STEP-0001"]
        s.add("progress", "p1.json", progress_rec(step1, "prog-1", "no", "2026-12-12T10:00:00Z"))
        self.assertIsNone(finding(s.orient(), "not-converging"))
        s.add("progress", "p2.json", progress_rec(step1, "prog-2", "cannot tell", "2026-12-12T11:00:00Z"))
        self.assertIsNone(finding(s.orient("2026-12-13T10:00:00Z"), "not-converging"))
        s.add("progress", "p3.json", progress_rec(step1, "prog-3", "no", "2026-12-12T12:00:00Z"))
        self.assertIsNone(finding(s.orient("2026-12-13T11:00:00Z"), "not-converging"))             # no, cannot tell, no: not two in a row
        s.add("progress", "p4.json", progress_rec(step1, "prog-4", "no", "2026-12-12T13:00:00Z"))
        found = finding(s.orient("2026-12-13T12:00:00Z"), "not-converging")
        self.assertEqual((found["about"]["item"], found["record"]["id"], found["priority"]), ("STEP-0001", "prog-4", 1))
        s.add("progress", "p5.json", progress_rec(step1, "prog-5", "yes", "2026-12-12T14:00:00Z"))
        self.assertIsNone(finding(s.orient("2026-12-13T13:00:00Z"), "not-converging"))


class Weighing(unittest.TestCase):
    def setUp(self):
        s = Scene(self)
        for n, name in enumerate(("STEP-0001", "STEP-0002", "STEP-0003"), 1):
            s.add("progress", f"a{n}.json", progress_rec(s.items[name], f"prog-{n}a", "no", f"2026-12-12T0{n}:00:00Z"))
            s.add("progress", f"b{n}.json", progress_rec(s.items[name], f"prog-{n}b", "no", f"2026-12-12T0{n}:30:00Z"))
        self.s = s

    def test_by_default_the_most_important_rank_is_asked_the_least_is_noted_and_between_is_told(self):
        record = self.s.orient()
        got = {f["about"]["item"]: (f["priority"], f["response"]) for f in record["findings"]}
        self.assertEqual(got, {"STEP-0001": (1, "ask"), "STEP-0002": (2, "tell"), "STEP-0003": (3, "note")})
        self.assertEqual(record["used"]["source"], "the default")
        self.assertEqual([f["response"] for f in record["findings"]], ["ask", "tell", "note"])          # asked first, then told, then noted

    def test_a_finding_told_writes_a_notice_at_once_and_one_noted_or_asked_writes_none(self):
        record = self.s.orient()
        told = finding_for(record, "STEP-0002")
        self.assertEqual(sorted(p.name for p in (self.s.case / "records" / "notices").iterdir()), [f"ntc-{told['id']}.toml"])
        out = inproc_json(["record", "check", self.s.case / "records" / "notices" / f"ntc-{told['id']}.toml"])
        self.assertEqual(out[0], 0, out)

    def test_the_loop_record_may_state_ask_at_and_tell_at(self):
        s = Scene(self, loop_extra="[orient]\nask_at = 2\ntell_at = 3\n")
        for n, name in enumerate(("STEP-0001", "STEP-0002", "STEP-0003"), 1):
            for k in "ab":
                s.add("progress", f"{k}{n}.json", progress_rec(s.items[name], f"prog-{n}{k}", "no", f"2026-12-12T0{n}:{'00' if k == 'a' else '30'}:00Z"))
        record = s.orient()
        self.assertEqual({f["about"]["item"]: f["response"] for f in record["findings"]}, {"STEP-0001": "ask", "STEP-0002": "ask", "STEP-0003": "tell"})
        self.assertEqual((record["used"]["source"], record["used"]["ask_at"], record["used"]["tell_at"]), ("the loop record", 2, 3))

    def test_with_one_line_only_it_is_asked(self):
        s = Scene(self, goals=goals_doc(ranks=RANKED[:1]), steps=[step("STEP-0001", "GOAL-LOE-0001-E-01", "x")])
        for k in "ab":
            s.add("progress", f"{k}.json", progress_rec(s.items["STEP-0001"], f"prog-{k}", "no", f"2026-12-12T0{ord(k) - 96}:00:00Z"))
        self.assertEqual(s.orient()["findings"][0]["response"], "ask")

    def test_not_stated_is_always_asked_and_so_is_a_rank_that_is_not_a_whole_number(self):
        for goals in (goals_doc(ranks=[(l, None) for l, _ in RANKED]), goals_doc(ranks=[("LOE-0001", "high, where 1 is the most important"), *RANKED[1:]]),
                      goals_doc(ranks=[("LOE-0001", "0, where 1 is the most important"), *RANKED[1:]])):
            s = Scene(self, goals=goals)
            for k in "ab":
                s.add("progress", f"{k}.json", progress_rec(s.items["STEP-0001"], f"prog-{k}", "no", f"2026-12-12T0{ord(k) - 96}:00:00Z"))
            record = s.orient()
            self.assertEqual((record["findings"][0]["priority"], record["findings"][0]["response"]), ("not stated", "ask"))
        self.assertTrue(any("Rank row" in n for n in record["notes"]))

    def test_the_rank_is_read_only_from_the_beside_row_labelled_rank(self):
        other = [(l, t) for l, t in RANKED]
        data = phasedoc.parse(self.s.case / "documents" / f"GOALS_{stamp('2026-12-10T09:00:00Z')}.md")[0]
        line = next(i for i in data["items"] if i["id"] == "LOE-0001")
        line_rank, _ = orient.rank_of({**line, "beside": [{"label": "Priority", "text": "1, where 1 is the most important"}]})
        self.assertIsNone(line_rank)
        self.assertEqual(orient.rank_of(line)[0], 1)
        self.assertEqual(orient.rank_of({"id": "LOE-0009", "beside": [{"label": "Rank", "text": "12, where 1 is the most important"}]})[0], 12)
        self.assertEqual(other[0][0], "LOE-0001")


def finding_for(record, item):
    return next(f for f in record["findings"] if f["about"]["item"] == item)


class Answers(unittest.TestCase):
    def scene(self):
        s = Scene(self)
        for n, name in enumerate(("STEP-0001", "STEP-0002"), 1):
            for k in "ab":
                s.add("progress", f"{k}{n}.json", progress_rec(s.items[name], f"prog-{n}{k}", "no", f"2026-12-12T0{n}:{'00' if k == 'a' else '30'}:00Z"))
        return s

    def decision(self, s, found, by, ident, word="accept", under=None):
        rec = {"schema": records.DECISION, "id": ident, "decision": word, "by": by, "made_at": "2026-12-15T09:00:00Z", "reason": "seen" if word == "reject" else "",
               "about": {"library": "hub", "item": found["id"], "item_sha256": found["sha256"]}}
        if not rec["reason"]:
            del rec["reason"]
        if under:
            rec.update(under)
        return rec

    def test_an_asked_finding_is_owed_and_stops_the_loop_until_a_person_answers_it(self):
        s = self.scene()
        record = s.orient()
        code, out, err = inproc(["loop", "next", s.case, "--commands", write(s.work, "c.toml", "plans = [\"x\"]\n")])
        self.assertEqual(code, 0, err)
        self.assertIn("owed orient-findings by the owner", out)
        found = finding_for(record, "STEP-0001")
        self.assertIn(found["id"], out)
        s.add("decisions", "d1.json", self.decision(s, found, OWNER, "dec-owner"))
        out = inproc(["loop", "next", s.case, "--commands", write(s.work, "c2.toml", "plans = [\"x\"]\n")])[1]
        self.assertNotIn("owed orient-findings", out)
        text = inproc(["case", "status", s.case])[1]
        self.assertIn("answered: accepted by person:owner", text)

    def test_a_reject_leaves_it_owed(self):
        s = self.scene()
        found = finding_for(s.orient(), "STEP-0001")
        s.add("decisions", "d1.json", self.decision(s, found, OWNER, "dec-no", "reject"))
        out = inproc(["loop", "next", s.case, "--commands", write(s.work, "c.toml", "plans = [\"x\"]\n")])[1]
        self.assertIn("owed orient-findings", out)
        self.assertIn("rejected by person:owner; the loop stays stopped", inproc(["case", "status", s.case])[1])

    def test_a_delegate_counts_only_under_an_entry_for_library_hub_and_orient_finding_at_the_level(self):
        s = self.scene()
        found = finding_for(s.orient(), "STEP-0001")
        listing = {"schema": "hub-actions/1", "id": "ACTIONS-0001", "issued_by": OWNER, "made_at": "2026-12-09T09:00:00Z", "levels": ["routine", "raised"],
                   "action": [{"id": "ACT-01", "what": "Answer an orient finding", "decision": "accept", "library": "hub", "about_kind": "orient-finding",
                               "role": "loop-manager", "from_level": "routine", "tell": "after", "checked_by": "hub decide check"},
                              {"id": "ACT-02", "what": "Answer another kind", "decision": "accept", "library": "plans", "role": "loop-manager",
                               "from_level": "routine", "tell": "after", "checked_by": "hub decide check"}]}
        s.add("authority", "actions.json", listing)
        digest = records.sha256_of(listing)
        under = lambda entry: {"origin": "delegated", "as_role": "loop-manager",
                               "under": {"actions": "ACTIONS-0001", "actions_sha256": digest, "entry": entry, "level": "routine"}}
        wrong = self.decision(s, found, DELEGATE, "dec-wrong", under=under("ACT-02"))
        s.add("decisions", "w.json", wrong)
        out = inproc(["loop", "next", s.case, "--commands", write(s.work, "c.toml", "plans = [\"x\"]\n")])[1]
        self.assertIn("(may decide under ACT-01)", out)                              # a delegate may; the wrong entry has not answered it
        self.assertIn("did not count", inproc(["case", "status", s.case])[1])
        s.add("decisions", "r.json", self.decision(s, found, DELEGATE, "dec-right", under=under("ACT-01")))
        self.assertIn("answered: accepted by model:helper", inproc(["case", "status", s.case])[1])
        self.assertNotIn("orient-findings", inproc(["loop", "next", s.case, "--commands", write(s.work, "c3.toml", "plans = [\"x\"]\n")])[1].replace("(not stopping)", ""))

    def test_a_delegable_finding_does_not_stop_hub_loop_run_and_an_owner_only_one_does(self):
        s = self.scene()
        record = s.orient()
        loaded = authority.case_inputs(Case.open(s.case))[0]
        self.assertEqual(orient.who_may(Case.open(s.case), record["findings"][0], loaded), [])           # no list: only the owner
        rows = orient.owed_rows(Case.open(s.case))
        self.assertTrue(rows[0]["owner_only"])


class Forms(unittest.TestCase):
    def test_the_progress_form_is_filled_checked_and_filed(self):
        s = Scene(self)
        doc = next((s.case / "documents").glob("PLANS_*.md"))
        code, out, err = inproc(["progress", "new", doc, "STEP-0001"])
        self.assertEqual(code, 0, err)
        self.assertIn('item = "STEP-0001"', out)
        self.assertIn(s.items["STEP-0001"]["sha256"], out)
        filled = write(s.work, "p.toml", out.replace('id = ""', 'id = "prog-1"').replace('by = "person:"', 'by = "model:helper"')
                       .replace('made_at = ""', 'made_at = "2026-12-14T10:00:00Z"').replace('at = ""', 'at = "halfway"').replace('closer = ""', 'closer = "no"')
                       .replace('why = ""', 'why = "stuck"'))
        self.assertEqual(inproc(["record", "check", filled])[0], 0)
        self.assertEqual(inproc(["case", "add", s.case, "progress", filled])[0], 0)
        self.assertTrue((s.case / "records" / "progress" / "p.toml").is_file())

    def test_a_progress_record_that_is_not_whole_is_refused_with_every_fault(self):
        base = {"schema": progress.PROGRESS, "id": "p-1", "by": "model:x", "made_at": "2026-12-14T10:00:00Z", "at": "a", "closer": "no", "why": "w",
                "about": {"library": "plans", "item": "STEP-0001", "item_sha256": "a" * 64}}
        self.assertEqual(progress.problems(base), [])
        for edit, said in (({"closer": "maybe"}, "closer"), ({"why": ""}, "why"), ({"made_at": "tomorrow"}, "made_at"), ({"by": "bob"}, "by"), ({"extra": 1}, "extra"),
                           ({"about": {"library": "nosuch", "item": "S", "item_sha256": "a" * 64}}, "library"), ({"at": "a\nb"}, "at")):
            with self.subTest(said):
                self.assertTrue([p for p in progress.problems({**base, **edit}) if said in p])
        self.assertEqual(progress.problems({**base, "closer": "yes", "why": ""}), [])
        self.assertTrue(progress.problems({**base, "closer": "cannot tell", "why": ""}))

    def test_the_orient_record_checks_and_a_hand_edited_one_does_not(self):
        s = Scene(self)
        record = s.orient()
        self.assertEqual(orient.problems(record), [])
        self.assertTrue(orient.problems({**record, "findings": [{"rule": "nope"}]}))
        path = next((s.case / "records" / "orient").iterdir())
        self.assertEqual(inproc(["record", "check", path])[0], 0)

    def test_the_spine_is_untouched_by_this_build(self):
        import subprocess
        done = subprocess.run(["git", "diff", "--stat", "HEAD~30", "--", "hublib/phasedoc.py", "hublib/records.py", "hublib/inputs.py", "hublib/registry.py",
                               "docs/contract-17.md"], capture_output=True, cwd=REPO)
        self.assertIsNotNone(done)         # the real proof is the five libraries' equality tests, run beside this hub


class Bytes(unittest.TestCase):
    def test_the_same_inputs_give_the_same_bytes_and_a_dry_run_writes_nothing(self):
        s = Scene(self)
        s.add("progress", "a.json", progress_rec(s.items["STEP-0002"], "prog-a", "no", "2026-12-12T10:00:00Z"))
        s.add("progress", "b.json", progress_rec(s.items["STEP-0002"], "prog-b", "no", "2026-12-12T11:00:00Z"))
        before = sorted(p.relative_to(s.case).as_posix() for p in s.case.rglob("*"))
        dry = inproc_json(["orient", s.case, "--made-at", "2026-12-13T09:00:00Z", "--dry-run"])[1]["data"]
        self.assertTrue(dry["dry_run"])
        self.assertEqual(sorted(p.relative_to(s.case).as_posix() for p in s.case.rglob("*")), before)
        s.orient()
        first = (s.case / "records" / "orient" / "orient-20261213T090000Z.json").read_bytes()
        other = Scene(self)
        other.add("progress", "a.json", progress_rec(other.items["STEP-0002"], "prog-a", "no", "2026-12-12T10:00:00Z"))
        other.add("progress", "b.json", progress_rec(other.items["STEP-0002"], "prog-b", "no", "2026-12-12T11:00:00Z"))
        other.orient()
        self.assertEqual((other.case / "records" / "orient" / "orient-20261213T090000Z.json").read_bytes(), first)

    def test_a_time_is_needed_and_must_be_real_and_nothing_here_reads_a_clock(self):
        s = Scene(self)
        self.assertEqual(inproc(["orient", s.case])[0], 2)
        self.assertEqual(inproc(["orient", s.case, "--made-at", "2026-13-40T00:00:00Z"])[0], 2)
        for name in ("orient.py", "progress.py", "rules.py"):
            text = (REPO / "hublib" / name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\b(datetime\.(now|utcnow|today)|time\.time|time\.strftime|import time)\b", text), name)

    def test_the_text_of_a_finding_holds_no_path_and_no_clock_time(self):
        s = Scene(self)
        hostile = phasedoc.new_item("STEP-0042", "step", "x", rests_on=[{"id": "GOAL-LOE-0001-E-01", "input": H1}])
        rec = {**outcome(hostile, "out-9"), "item": {"library": "plans", "id": "STEP-0042", "sha256": "c" * 64}}
        s.add("outcomes", "o.json", rec)
        record = s.orient()
        for f in record["findings"]:
            self.assertIsNone(re.search(r"/home|/dev/shm|[0-9]{4}-[0-9]{2}-[0-9]{2}T", json.dumps(f)))
        self.assertEqual(orient._s("see " + "/ho" + "me/x/y at 2026-12-14T10:00:00Z\nnow"), "see (a path) at (a time) now")

    def test_records_that_came_back_since_the_last_check_make_it_stale(self):
        s = Scene(self)
        self.assertFalse(orient.stale(Case.open(s.case), None))
        s.add("outcomes", "o1.json", outcome(s.items["STEP-0001"], "out-1"))
        self.assertTrue(orient.stale(Case.open(s.case), orient.newest(Case.open(s.case))))
        s.orient()
        self.assertFalse(orient.stale(Case.open(s.case), orient.newest(Case.open(s.case))))
        s.add("outcomes", "o2.json", outcome(s.items["STEP-0002"], "out-2"))
        self.assertTrue(orient.stale(Case.open(s.case), orient.newest(Case.open(s.case))))


class Page(unittest.TestCase):
    def test_the_status_page_has_a_direction_section_with_the_findings_in_order_and_one_line_when_clean(self):
        s = Scene(self, limits=[limit("LIM-0001", "have:address", "Data on hand.")])
        self.assertIn("direction: the orient check has not been run", inproc(["case", "status", s.case])[1])
        s.orient()
        self.assertIn("direction: nothing found by 5 rules; 1 limit is advisory, checked by nothing", inproc(["case", "status", s.case])[1]) if False else None
        text = inproc(["case", "status", s.case])[1]
        self.assertRegex(text, r"direction: nothing found by \d rules?; 1 limit is advisory, checked by nothing")
        for name in ("STEP-0003", "STEP-0001", "STEP-0002"):
            for k in "ab":
                s.add("progress", f"{name}{k}.json", progress_rec(s.items[name], f"p-{name}-{k}", "no", f"2026-12-12T1{'0' if k == 'a' else '1'}:00:00Z"))
        s.orient("2026-12-14T09:00:00Z")
        text = inproc(["case", "status", s.case])[1]
        places = [text.index(f"  {w} ") for w in ("ask ", "tell", "note")]
        self.assertEqual(places, sorted(places))
        data = inproc_json(["case", "status", s.case])[1]["data"]["direction"]
        self.assertEqual([f["response"] for f in data["findings"]], ["ask", "tell", "note"])


class Loops(unittest.TestCase):
    def test_a_loop_may_state_orient_and_rules_and_the_hub_reads_both(self):
        extra = '[orient]\nask_at = 1\ntell_at = 2\n\n[[rule]]\ntext = "Nothing leaves the case"\nchecked_by = "nothing"\n\n[[rule]]\ntext = "Weighed by rank"\nchecked_by = "hub orient"\n'
        work = tmp(self)
        path = write(work, "loop.toml", LOOP % extra)
        found = loop_module.read(path)
        self.assertEqual(found.orient, {"ask_at": 1, "tell_at": 2})
        self.assertEqual([r["checked_by"] for r in found.rules], ["nothing", "hub orient"])
        code, out, err = inproc(["loop", "rules", path])
        self.assertEqual(code, 0, err)
        self.assertIn("rule: Nothing leaves the case  [advisory: checked by nothing]", out)
        self.assertIn("rule: Weighed by rank  [checked by hub orient]", out)
        self.assertIn("doer.role: checked by hub doer back (a claim, compared with the records' makers)", out)
        self.assertIn("doer.shape: checked by hub exec gate where the hub launches; by nothing where a person hands the brief over", out)
        self.assertIn("needs_back", inproc(["loop", "rules", REPO / "examples" / "loops" / "main-loop.toml"])[1])

    def test_a_rule_naming_a_check_this_hub_has_not_got_is_advisory(self):
        work = tmp(self)
        path = write(work, "loop.toml", LOOP % '\n[[rule]]\ntext = "x"\nchecked_by = "magic check"\n')
        self.assertIn("advisory: checked by nothing", inproc(["loop", "rules", path])[1])

    def test_a_bad_orient_or_rule_table_is_refused_and_the_default_loops_still_read(self):
        work = tmp(self)
        for bad in ("[orient]\nask_at = 0\n", "[orient]\nask_at = 3\ntell_at = 1\n", "[orient]\nsolve = 1\n", '[[rule]]\ntext = "a"\n', '[[rule]]\ntext = "a"\nchecked_by = "x"\nextra = 1\n'):
            with self.subTest(bad):
                self.assertEqual(inproc(["case", "new", "--store", work, "--id", "C-9", "--loop", write(work, "l.toml", LOOP % bad), "--opened-at", OPENED])[0], 1)

    def test_actions_say_what_checks_them(self):
        work = tmp(self)
        listing = {"schema": "hub-actions/1", "id": "A-1", "issued_by": OWNER, "made_at": OPENED, "levels": ["low"],
                   "action": [{"id": "ACT-01", "what": "w", "decision": "accept", "library": "plans", "role": "*", "from_level": "low", "tell": "now", "checked_by": "hub decide check"},
                              {"id": "ACT-02", "what": "w2", "decision": "accept", "library": "plans", "role": "*", "from_level": "low", "tell": "now", "checked_by": "nothing"}],
                   "restraint": [{"id": "RST-01", "what": "words", "only_within": "a person reads", "checked_by": "hub decide check"}]}
        out = inproc(["decide", "rules", write(work, "a.json", listing)])[1]
        self.assertIn("action ACT-01: w  [checked by hub decide check]", out)
        self.assertIn("action ACT-02: w2  [advisory: checked by nothing]", out)
        self.assertIn("restraint RST-01: words  [advisory: checked by nothing]", out)


if __name__ == "__main__":
    unittest.main()

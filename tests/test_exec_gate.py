"""Step 4 of the executor (docs/executor.md, section 11): the gate E1 to E7, one test per line of section 5 with the exact reason; `hub exec who`, `hub exec form`."""

import json
import re
import unittest
from pathlib import Path
from unittest import mock

from hublib import records as spine
from hublib.executor import gate, records as xr
from tests.exec import gatecase as g, make
from tests.exec.make import H
from tests.support import inproc, tmp
from tests.test_doers import Doing

REPO = Path(__file__).resolve().parent.parent
ASK = "ask"


class Gate(unittest.TestCase):
    def run_gate(self, scenario, kind="action", dry=False):
        root = tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, scenario, kind)
        return gate.verdict(request, case, at, None if dry else adapter, unreviewed), request, root

    def verdict(self, scenario, kind="action"):
        return self.run_gate(scenario, kind)[0]

    def check(self, out, verdict, rule=None, reason=None):
        self.assertEqual(out["verdict"], verdict, out["reason"])
        if rule:
            self.assertEqual(out["rule"], rule)
        if reason is not None:
            self.assertEqual(out["reason"], reason)

    # ---- the cases a person most needs
    def test_an_entry_at_the_level_is_a_go_and_says_under_what(self):
        out = self.verdict(g.passing_action())
        self.check(out, "go", "E6", "allowed by ACT-BG-01 at level emergency")
        self.assertEqual((out["passed_by"], out["entry"], out["level"], out["tell"], out["list"]["id"], out["level_record"]["id"]),
                         ("an entry", "ACT-BG-01", "emergency", "now", "ACTIONS-0002", "LEVEL-0002"))
        self.assertEqual(out["decisions"][0]["by_is"], "a stated claim, not authenticated")
        self.assertTrue(out["decisions"][0]["passes"])
        self.assertEqual(out["loadout"], {"action_effect": "changes", "reversible": True, "gate": "none", "label": "approved-stated", "named": True})

    def test_with_no_list_every_request_asks_a_person_and_a_person_still_goes(self):
        s = g.passing_action()
        s["list"], s["levels"] = None, []
        out = self.verdict(s)
        self.check(out, ASK, "E6", "no list of authorized actions was handed in")
        self.assertEqual((out["who"]["owner"], out["who"]["may"], out["who"]["why"]), (True, [], ["no list of authorized actions was handed in"]))
        s["decisions"] = [g.decision(by="person:owner")]
        out = self.verdict({**s, "request": {"action": {**make.request()["action"], "gate": "approve"}}})
        self.check(out, "go", "E6", "a person decided")
        self.assertEqual(out["passed_by"], "a person")

    def test_a_person_passes_whatever_the_list_the_level_the_mode_and_loadout_say_two_person_excepted(self):
        s = g.passing_action()
        s["decisions"] = [g.decision(by="person:owner")]
        s["levels"] = [g.level("routine")]
        s["list"] = g.actions(action=[], restraint=[{"id": "R", "what": "never", "library": "*", "never": True, "checked_by": "nothing"}])
        s["request"] = {"action": {"id": g.ACTION, "loadout": None, "action_effect": "destructive", "reversible": False, "gate": "approve", "label": "draft", "named": False}}
        self.check(self.verdict(s), "go", "E6", "a person decided")

    def test_a_restraint_overrides_every_entry(self):
        s = g.passing_action()
        s["list"]["restraint"] = [{"id": "RST-1", "what": "no", "library": "hub", "about_kind": "action", "change": g.ACTION, "never": True, "checked_by": "hub exec gate"}]
        self.check(self.verdict(s), ASK, "E6", "the restraint RST-1 applies: never")
        s["list"]["restraint"] = [{"id": "RST-2", "what": "no", "library": "*", "never": True, "checked_by": "nothing"}]            # `*` with no about_kind: every execution
        self.check(self.verdict(s), ASK, "E6", "the restraint RST-2 applies: never")
        s["list"]["restraint"] = [{"id": "RST-3", "what": "words", "library": "hub", "only_within": "when it is quiet", "checked_by": "nothing"}]
        self.check(self.verdict(s), ASK, "E6", "a restraint applies that only a person can read (RST-3)")
        s["list"]["restraint"] = [{"id": "RST-4", "what": "no", "library": "hub", "about_kind": "launch", "never": True, "checked_by": "nothing"}]   # another kind: does not apply
        self.check(self.verdict(s), "go")

    def test_the_break_glass_undo_is_denied_to_a_delegate_by_its_restraint(self):
        s = g.passing_action()
        s["request"] = {"word": g.ACTION + ":undo", "verb": "undo"}
        s["list"]["action"][0]["change"] = g.ACTION + ":undo"
        self.check(self.verdict(s), ASK, "E6", "the restraint RST-BG-01 applies: never")

    # ---- E1 to E4
    def test_E1_a_request_that_is_not_whole_or_whose_hash_is_not_its_keys(self):
        root = tmp(self)
        case, request, at, adapter, un = g.write(root, g.passing_action())
        out = gate.verdict({**request, "reason": "changed after sealing"}, case, at, adapter, un)
        self.check(out, "refuse", "E1", "the request is not whole: sha256 is the hash of the other keys")
        out = gate.verdict({k: v for k, v in request.items() if k != "word"}, case, at, adapter, un)
        self.check(out, "refuse", "E1", "the request is not whole: word is missing")
        self.check(gate.verdict("nonsense", case, at, adapter, un), "refuse", "E1")
        dry = make.request(adapter={"name": "containment", "kind": "act", "version": None, "describe_sha256": None})
        self.check(gate.verdict(dry, case, at, adapter, un), "refuse", "E1", "the request was made without describe (a dry run): it cannot be run")
        self.assertNotEqual(gate.verdict(dry, case, at, None, un)["rule"], "E1")                  # in a dry run it is judged, with E2 not checked
        self.assertIn("E2 is not checked in a dry run", gate.verdict(dry, case, at, None, un)["notes"])

    def test_E2_the_adapter(self):
        for over, reason in (({"found": False}, "the adapter is not in the table of adapters"), ({"usable": False}, "the adapter is not usable: its describe is not whole"),
                             ({"describe_sha256": make.H2}, "the adapter changed after the request was made"),
                             ({"actions": ["action.other"]}, "the adapter does not declare the action action.isolate-workstation"),
                             ({"verbs": ["describe", "do"]}, None)):
            s = g.passing_action()
            s["adapter"].update(over)
            s["request"] = {"word": g.ACTION + ":undo", "verb": "undo"} if reason is None else {}
            s["list"]["action"][0]["change"] = g.ACTION + (":undo" if reason is None else "")
            s["list"]["restraint"] = []
            self.check(self.verdict(s), "refuse", "E2", reason or "the adapter has no undo verb")
        s = g.passing_launch()
        s["adapter"]["shapes"] = ["graph"]
        self.check(self.verdict(s, "launch"), "refuse", "E2", "the launcher does not declare the shape single-agent")

    def test_E3_a_claim_means_it_is_never_run_again(self):
        s = g.passing_action()
        s["claim"] = True
        self.check(self.verdict(s), "refuse", "E3", "this request was already run, or is being run")

    def test_E4_a_time_earlier_than_a_record_it_rests_on(self):
        words = "the time given is earlier than a record this rests on"
        s = g.passing_action()
        s["at"] = "2026-12-10T09:59:59Z"                                                         # before the request
        self.check(self.verdict(s), "refuse", "E4", words)
        s = g.passing_action()
        s["request"] = {"made_at": "2026-12-10T08:30:00Z"}
        s["at"] = "2026-12-10T08:45:00Z"                                                         # before the list in force
        self.check(self.verdict(s), "refuse", "E4", words)
        s = g.passing_action()
        s["request"] = {"made_at": "2026-12-10T09:05:00Z"}
        s["at"] = "2026-12-10T09:10:00Z"                                                         # after the list, before the level record: a level not yet in force
        self.check(self.verdict(s), "refuse", "E4", words)

    # ---- E5
    def test_E5b_below_the_level(self):
        s = g.passing_action()
        s["levels"] = [g.level("routine")]
        s["decisions"] = [g.decision(level_word="routine")]
        self.check(self.verdict(s), ASK, "E6", "the level in force, routine, is below emergency, the lowest level the entry ACT-BG-01 allows")
        s["levels"] = []
        self.check(self.verdict(s), ASK, "E6", "the level in force, routine, is below emergency, the lowest level the entry ACT-BG-01 allows")
        s["levels"] = [g.level("emergency")]
        s["decisions"] = [g.decision(level_word="raised")]
        self.check(self.verdict(s), ASK, "E6", "the decision names a level that was not in force")

    def test_E5b_a_role_a_list_and_an_entry_that_do_not_fit(self):
        s = g.passing_action()
        s["decisions"] = [g.decision(role="someone-else")]
        self.check(self.verdict(s), ASK, "E6", "the entry ACT-BG-01 does not match: role")
        s["decisions"] = [g.decision(entry_id="ACT-NOPE")]
        self.check(self.verdict(s), ASK, "E6", "the entry the decision names is not in the list")
        s["decisions"] = [g.decision(list_sha="f" * 64)]
        self.check(self.verdict(s), ASK, "E6")
        s["decisions"] = [g.decision(word="reject")]
        self.check(self.verdict(s), ASK, "E6", "the entry ACT-BG-01 does not match: decision")

    def test_E5b_a_list_no_person_issued_counts_for_nothing(self):
        s = g.passing_action()
        s["list"]["issued_by"] = "model:helper"
        self.check(self.verdict(s), ASK, "E6", "the list was not issued by a person: it counts for nothing")

    def test_E5c_an_entry_must_state_hub_a_kind_and_a_change(self):
        for key, value in (("library", "*"), ("about_kind", None), ("change", None)):
            s = g.passing_action()
            if value is None:
                del s["list"]["action"][0][key]
            else:
                s["list"]["action"][0][key] = value
            self.check(self.verdict(s), ASK, "E6", "the entry ACT-BG-01 does not name an execution")
        s = g.passing_action()                                                                    # a list written for decisions about rows starts nothing
        s["list"]["action"][0].update(library="plans", about_kind="step", change="add-prerequisite")
        self.assertEqual(self.verdict(s)["verdict"], ASK)

    def test_E5_a_level_record_not_set_by_a_person_is_not_read_and_is_listed(self):
        s = g.passing_action()
        s["levels"] = [g.level("emergency", by="model:helper")]
        out = self.verdict(s)
        self.check(out, ASK, "E6", "the level in force, routine, is below emergency, the lowest level the entry ACT-BG-01 allows")
        self.assertEqual(out["ignored_levels"], [{"id": "LEVEL-0002", "why": "the level record was not set by a person: it is not read"}])
        self.assertIsNone(out["level_record"])
        s["levels"] = [g.level("routine"), g.level("emergency", by="persona:x", at="2026-12-10T09:45:00Z", ident="LEVEL-0003")]       # the newest PERSON's is in force
        self.assertEqual(self.verdict(s)["level"], "routine")

    def test_E5_only_the_newest_list_is_in_force_an_older_one_allows_nothing(self):
        s = g.passing_action()
        root = tmp(self)
        case, request, at, adapter, un = g.write(root, s)
        newer = g.actions(id="ACTIONS-0003", made_at="2026-12-10T09:10:00Z", action=[], restraint=[])
        (root / "records/authority/newer.json").write_text(json.dumps(newer))
        out = gate.verdict(request, case, at, adapter, un)
        self.check(out, ASK, "E6", "the decision names no list among the inputs: it has no `under`, or the list's id or hash is not one handed in")
        self.assertEqual(out["list"]["id"], "ACTIONS-0003")

    def test_E5d_a_decision_older_than_the_level_record_or_the_request_or_later_than_the_time_given(self):
        s = g.passing_action()
        s["request"] = {"made_at": "2026-12-10T09:10:00Z"}
        s["list"]["action"][0]["from_level"] = "routine"
        s["decisions"] = [g.decision(at="2026-12-10T09:20:00Z", level_word="routine")]
        self.check(self.verdict(s), ASK, "E6", "the decision was made before the request or before the level record in force")
        s = g.passing_action()
        s["decisions"] = [g.decision(at="2026-12-10T09:30:00Z")]
        self.check(self.verdict(s), ASK, "E6", "the decision was made before the request or before the level record in force")
        s = g.passing_action()
        s["decisions"] = [g.decision(at="2026-12-10T10:06:00Z")]
        self.check(self.verdict(s), ASK, "E6", "the decision was made later than the time given")

    def test_E5_a_stale_hash_is_listed_and_not_used(self):
        s = g.passing_action()
        s["decisions"] = [g.decision(sha="e" * 64)]
        out = self.verdict(s)
        self.check(out, ASK, "E6", "no decision about this request is filed")
        self.assertEqual(len(out["stale"]), 1)
        self.assertIn("stale", out["stale"][0]["reason"])
        self.assertEqual(out["decisions"], [])

    def test_E5e_the_loop_and_the_step(self):
        for mode in (None, "manual", "turbo", "SEMI"):
            s = g.passing_launch()
            s["loop"]["automation_mode"] = mode
            self.check(self.verdict(s, "launch"), ASK, "E6", "the loop asks for a person at every launch")
        for mode in ("semi", "auto"):
            s = g.passing_launch()
            s["loop"]["automation_mode"] = mode
            self.check(self.verdict(s, "launch"), "go", "E6", "allowed by ACT-L-01 at level routine")
        for word in ("none", "approve", None):
            s = g.passing_launch()
            s["loop"]["gate"] = word
            self.check(self.verdict(s, "launch"), "go")
        for word in ("two-person", "banana"):
            s = g.passing_launch()
            s["loop"]["gate"] = word
            self.check(self.verdict(s, "launch"), ASK, "E6", f"the step's gate is {word}: a person decides")
        out = self.verdict(g.passing_launch(), "launch")
        self.assertEqual(out["loop_mode"], "semi")

    def test_E5f_each_word_of_loadout_read_the_cautious_way(self):
        base = make.request()["action"]
        cases = [({"named": False}, "nothing in the case describes this action for this role: unknown is read as destructive"),
                 ({"named": None}, "nothing in the case describes this action for this role: unknown is read as destructive"),
                 ({"label": "draft"}, "the kit does not call the action approved-stated (it says draft)"), ({"label": None}, "the kit does not call the action approved-stated (it says nothing)"),
                 ({"action_effect": "destructive"}, "the action's effect is destructive: a delegate does not do it"), ({"action_effect": None}, "the action's effect is not stated: a delegate does not do it"),
                 ({"action_effect": "unknown-word"}, "the action's effect is unknown-word: a delegate does not do it"),
                 ({"reversible": False}, "the action changes things and the kit does not say it is reversible"), ({"reversible": None}, "the action changes things and the kit does not say it is reversible"),
                 ({"gate": "two-person"}, "the action's gate is two-person: a person decides"), ({"gate": None}, "the action's gate is not stated: a person decides")]
        for over, reason in cases:
            with self.subTest(over):
                s = g.passing_action()
                s["request"] = {"action": {**base, **over}}
                self.check(self.verdict(s), ASK, "E6", reason)
        for over in ({"action_effect": "read-only", "reversible": None}, {"action_effect": "read-only", "reversible": False, "gate": "approve"}, {"gate": "approve"}):
            with self.subTest(over):
                s = g.passing_action()
                s["request"] = {"action": {**base, **over}}
                self.check(self.verdict(s), "go")

    def test_E5f_an_undo_is_read_from_the_row_of_the_action_it_undoes(self):
        s = g.passing_action()
        s["request"] = {"word": g.ACTION + ":undo", "verb": "undo"}
        s["list"]["action"][0]["change"] = g.ACTION + ":undo"
        s["list"]["restraint"] = []
        self.check(self.verdict(s), "go")
        s["request"]["action"] = {**make.request()["action"], "reversible": None}
        self.check(self.verdict(s), ASK, "E6", "the action changes things and the kit does not say it is reversible")

    def launched(self, ended=False, role="agent-r", group=None):
        """A scenario of an action asked under a launch recorded in the case."""
        launch = make.launch(doer={"role": role, "shape": "single-agent", "group": group})
        run = make.execution(launch, state="started", kind="launch", verb="start", word="agent-desk", step="only",
                             gate={**make.execution()["gate"], "loadout": None})
        run["answer"] = {"file": None, "sha256": None, "ok": None, "state": None, "handle": None, "note": None}
        s = g.passing_action()
        exe = run["id"]
        events = []
        if ended:
            events = [make.event(id=f"evt-{exe[4:]}-1", exec={"id": exe, "sha256": H}, what="status", by=None, reason=None, ended=True)]
        s["launches"] = [{"request": launch, "run": run, "events": events}]
        s["request"] = {"for": exe, "role_is": f"the role of launch {exe}"}
        return s, exe

    def test_E5g_the_role_claimed_must_be_the_role_the_doer_was_launched_in_and_the_launch_must_not_have_ended(self):
        s, exe = self.launched()
        s["decisions"] = [g.decision(role="incident-responder")]
        s["list"]["action"][0]["role"] = "*"
        self.check(self.verdict(s), ASK, "E6", "the role claimed is not the role the doer was launched in")
        s["request"]["as_role"] = "agent-r"
        s["decisions"] = [g.decision(role="agent-r")]
        self.check(self.verdict(s), "go")
        s, exe = self.launched(ended=True)
        s["list"]["action"][0]["role"] = "*"
        s["request"]["as_role"] = "agent-r"
        s["decisions"] = [g.decision(role="agent-r")]
        self.check(self.verdict(s), ASK, "E6", "the launch has ended")
        s["request"] = {"for": "exe-" + "9" * 12, "as_role": "agent-r"}
        self.check(self.verdict(s), ASK, "E6", "the launch the request works under is not recorded in the case")

    def test_E5h_the_brake(self):
        def runs(count, entry="ACT-BG-01"):
            out = []
            for number in range(count):
                req = make.request(reason=f"earlier {number}")
                gate_part = {**make.execution(req)["gate"], "entry": entry}
                out.append(make.execution(req, gate=gate_part))
            return out
        s = g.passing_action()
        s["runs"] = runs(4)
        self.check(self.verdict(s), "go")
        s["runs"] = runs(5)
        self.check(self.verdict(s), ASK, "E6", "5 or more executions under ACT-BG-01 wait for a review by a person: the next asks a person")
        s["unreviewed"] = 0
        self.check(self.verdict(s), "go")                                                          # 0 means no brake
        s["unreviewed"] = 2
        s["runs"] = runs(5, entry="ACT-OTHER")
        self.check(self.verdict(s), "go")                                                          # another entry's executions do not count
        s["runs"] = runs(2)
        self.check(self.verdict(s), ASK, "E6", "2 or more executions under ACT-BG-01 wait for a review by a person: the next asks a person")

    def test_E5h_only_a_persons_review_lifts_the_brake(self):
        s = g.passing_action()
        runs = []
        for number in range(5):
            req = make.request(reason=f"earlier {number}")
            runs.append(make.execution(req))
        s["runs"] = runs
        s["decisions"] += [{"schema": "phase-decision/1", "id": "rev-m", "decision": "accept", "reason": "ok", "by": "model:other", "made_at": g.DEC_AT,
                            "about": {"library": "hub", "item": runs[0]["id"], "item_sha256": spine.sha256_of(runs[0])}}]
        self.assertEqual(self.verdict(s)["verdict"], ASK)                                          # a model's review counts for nothing
        s["decisions"] += [{"schema": "phase-decision/1", "id": "rev-p", "decision": "reject", "reason": "wrong", "by": "person:owner", "made_at": g.DEC_AT,
                            "about": {"library": "hub", "item": runs[0]["id"], "item_sha256": spine.sha256_of(runs[0])}}]
        self.check(self.verdict(s), "go")
        s["decisions"][-1]["about"]["item_sha256"] = "0" * 64                                     # a review of another hash is no review
        self.assertEqual(self.verdict(s)["verdict"], ASK)

    # ---- E6
    def test_E6_a_person_after_a_delegate_and_the_reverse(self):
        s = g.passing_action()
        person = lambda ident, word, at: g.decision(ident=ident, by="person:owner", word=word, at=at)
        s["decisions"] = [g.decision(), person("p1", "reject", "2026-12-10T10:01:00Z")]
        out = self.verdict(s)
        self.check(out, "rejected", "E6")
        self.assertIn("a person rejected it", out["reason"])
        s["decisions"] = [person("p1", "reject", "2026-12-10T10:01:00Z"), g.decision(at="2026-12-10T10:02:00Z")]       # a newer delegate does not overrule a person
        self.check(self.verdict(s), "rejected", "E6")
        s["decisions"] = [g.decision(word="accept", at="2026-12-10T10:00:00Z"), g.decision(ident="d2", word="accept", at="2026-12-10T10:01:00Z"), person("p2", "accept", "2026-12-10T10:00:00Z")]
        self.check(self.verdict(s), "go", "E6", "a person decided")
        s["decisions"] = [person("p1", "reject", "2026-12-10T10:00:00Z"), person("p2", "accept", "2026-12-10T10:01:00Z")]        # the newest person decides
        self.check(self.verdict(s), "go", "E6", "a person decided")
        s["decisions"] = [person("p1", "accept", "2026-12-10T10:00:00Z"), person("p2", "reject", "2026-12-10T10:01:00Z")]
        self.check(self.verdict(s), "rejected", "E6")

    def test_E6_a_delegates_reject_under_an_entry_that_allows_it_is_a_reject(self):
        s = g.passing_action()
        s["list"]["action"][0]["decision"] = "either"
        s["decisions"] = [g.decision(word="reject")]
        out = self.verdict(s)
        self.check(out, "rejected", "E6", "a delegate rejected it under ACT-BG-01")

    def test_E6_two_person_needs_two_accepts_by_two_different_principals(self):
        base = make.request()["action"]
        for gate_word in ("two-person", None, "banana"):
            s = g.passing_action()
            s["request"] = {"action": {**base, "gate": gate_word}}
            p = lambda ident, by, word="accept", at="2026-12-10T10:00:00Z": g.decision(ident=ident, by=by, word=word, at=at)
            s["decisions"] = [p("a", "person:ann")]
            out = self.verdict(s)
            self.assertEqual((out["verdict"], out["rule"]), (ASK, "E6"))
            self.assertTrue(out["reason"].startswith("one more person"), out["reason"])
            s["decisions"] = [p("a", "person:ann"), p("b", "person:ann", at="2026-12-10T10:01:00Z")]
            self.assertEqual(self.verdict(s)["verdict"], ASK)                                      # the same principal twice
            s["decisions"] = [p("a", "person:ann"), p("b", "person:bob", at="2026-12-10T10:01:00Z")]
            self.check(self.verdict(s), "go", "E6", "a person decided")
            s["decisions"] = [p("a", "person:ann", word="reject"), p("b", "person:bob", at="2026-12-10T10:01:00Z")]
            self.assertEqual(self.verdict(s)["verdict"], ASK)                                      # an older reject is not an accept
            s["decisions"] = [p("a", "person:ann"), p("b", "person:bob", word="reject", at="2026-12-10T10:01:00Z")]
            self.check(self.verdict(s), "rejected", "E6")
        s = g.passing_launch()
        s["loop"]["gate"] = "two-person"
        s["decisions"] = [g.decision(by="person:ann")]
        self.assertTrue(self.verdict(s, "launch")["reason"].startswith("one more person"))
        s["decisions"] = [g.decision(by="person:ann"), g.decision(ident="b", by="person:bob")]
        self.check(self.verdict(s, "launch"), "go", "E6", "a person decided")

    def test_E6_with_no_decision_it_asks(self):
        s = g.passing_action()
        s["decisions"] = []
        self.check(self.verdict(s), ASK, "E6", "no decision about this request is filed")

    # ---- E7 and the sources
    def test_E7_who_may_decide_the_owner_always_and_each_entry_that_would_pass_now(self):
        s = g.passing_action()
        s["decisions"] = []
        who = self.verdict(s)["who"]
        self.assertEqual((who["owner"], who["level"]), (True, "emergency"))
        self.assertEqual(who["may"], [{"role": "incident-responder", "entry": "ACT-BG-01", "list": "ACTIONS-0002", "tell": "now", "decision": "accept"}])
        s["levels"] = [g.level("routine")]
        who = self.verdict(s)["who"]
        self.assertEqual(who["may"], [])
        self.assertEqual(who["why"], ["ACT-BG-01: the level in force, routine, is below emergency, the lowest level the entry ACT-BG-01 allows"])
        s["levels"] = []
        s["list"]["action"].append(g.entry(id="ACT-BG-02", from_level="routine", role="*", tell="after"))
        who = self.verdict(s)["who"]
        self.assertEqual([(r["entry"], r["role"], r["tell"]) for r in who["may"]], [("ACT-BG-02", "*", "after")])

    def test_records_delegation_is_called_and_not_copied(self):
        text = (REPO / "hublib" / "executor" / "gate.py").read_text(encoding="utf-8")
        self.assertIn("spine.delegation(", text)
        for words in ("was not in force", "the lowest level the entry", "a restraint applies", "does not match"):
            self.assertNotIn(words, text, "the rule of revision 6 is called, not copied")
        with mock.patch.object(spine, "delegation", wraps=spine.delegation) as called:
            self.verdict(g.passing_action())
        self.assertEqual(called.call_count, 1)
        decision, about = called.call_args.args[:2]
        self.assertEqual(about, {"library": "hub", "kind": "action", "change": g.ACTION})
        self.assertEqual(decision["by"], "model:helper")
        called_with = called.call_args.args[2]
        self.assertEqual(len(called_with), 2)                                                      # the list in force and the person-set level records, nothing else

    def test_no_date_blocks_anything_and_the_gate_reads_no_clock_and_starts_nothing(self):
        text = (REPO / "hublib" / "executor" / "gate.py").read_text(encoding="utf-8")
        self.assertNotIn("valid_until", text)
        self.assertNotIn("review_date", text)
        self.assertIsNone(re.search(r"import (time|datetime|subprocess)|from (time|datetime|subprocess)|\.now\(|utcnow|time\.time\(", text))
        self.assertNotIn("adapters", re.findall(r"^from \. import (.*)$", text, re.M).__str__())

    def test_the_gate_writes_nothing(self):
        root = tmp(self)
        case, request, at, adapter, un = g.write(root, g.passing_action())
        before = sorted((p.relative_to(root).as_posix(), p.read_bytes()) for p in root.rglob("*") if p.is_file())
        a = gate.verdict(request, case, at, adapter, un)
        b = gate.verdict(request, case, at, adapter, un)
        self.assertEqual(a, b)
        self.assertEqual(sorted((p.relative_to(root).as_posix(), p.read_bytes()) for p in root.rglob("*") if p.is_file()), before)


class Commands(unittest.TestCase):
    def case_with(self, scenario, kind="action"):
        root = Doing(self).case
        case, request, at, adapter, un = g.write(root, scenario, kind, with_loop=False)
        (root / "exec/requests").mkdir(parents=True, exist_ok=True)
        (root / "exec/requests" / f"{request['id']}.json").write_text(json.dumps(request), encoding="utf-8")
        return root, request

    def x(self, *argv, want=0):
        code, out, err = inproc(["exec", *argv, "--json"])
        self.assertEqual(code, want, (out, err))
        return json.loads(out)

    def test_who_says_what_the_gate_says_and_who_may_decide(self):
        s = g.passing_action()
        s["decisions"] = []
        root, request = self.case_with(s)
        said = self.x("who", str(root), request["id"])
        self.assertEqual((said["data"]["verdict"], said["data"]["rule"]), (ASK, "E6"))
        self.assertEqual(said["data"]["who"]["may"][0]["entry"], "ACT-BG-01")
        code, out, _ = inproc(["exec", "who", str(root), request["id"]])
        for line in ("owner: always", "incident-responder: may accept under ACT-BG-01 at level emergency (tell: now)", "the gate says ask (E6)"):
            self.assertIn(line, out)
        s["levels"] = []
        root, request = self.case_with(s)
        out = inproc(["exec", "who", str(root), request["id"]])[1]
        self.assertIn("no delegate may decide it now: ACT-BG-01: the level in force, routine, is below emergency", out)
        self.assertEqual(self.x("who", str(root), "req-" + "0" * 12, want=1)["error"]["code"], "rejected")
        self.assertEqual(self.x("who", str(root), request["id"], "--made-at", "yesterday", want=2)["error"]["code"], "bad-input")

    def test_who_reads_a_request_file_too_and_with_no_list_every_request_asks_the_owner(self):
        s = g.passing_action()
        s["list"], s["levels"], s["decisions"] = None, [], []
        root, request = self.case_with(s)
        said = self.x("who", str(root), str(root / "exec/requests" / f"{request['id']}.json"))
        self.assertEqual(said["data"]["who"]["may"], [])
        self.assertEqual(said["data"]["who"]["why"], ["no list of authorized actions was handed in"])

    def test_form_prints_the_decision_filled_in_for_a_person_and_for_an_entry(self):
        s = g.passing_action()
        s["decisions"] = []
        root, request = self.case_with(s)
        text = self.x("form", str(root), request["id"])["data"]["text"]
        plain = spine.read(text)[0]
        self.assertEqual(plain["about"], {"library": "hub", "item": request["id"], "item_sha256": request["sha256"]})
        self.assertNotIn("[under]", text)
        text = self.x("form", str(root), request["id"], "--entry", "ACT-BG-01")["data"]["text"]
        filled = spine.read(text)[0]
        self.assertEqual(filled["under"], {"actions": "ACTIONS-0002", "actions_sha256": spine.sha256_of(s["list"]), "entry": "ACT-BG-01", "level": "emergency"})
        self.assertEqual((filled["as_role"], filled["origin"]), ("incident-responder", "delegated"))
        self.assertEqual(self.x("form", str(root), request["id"], "--entry", "ACT-NOPE", want=2)["error"]["code"], "unknown-id")

    def test_form_of_an_execution_is_the_review(self):
        s = g.passing_action()
        root, request = self.case_with(s)
        run = make.execution(request)
        (root / "exec/runs").mkdir(parents=True)
        (root / "exec/runs" / f"{run['id']}.json").write_text(json.dumps(run), encoding="utf-8")
        filled = spine.read(self.x("form", str(root), run["id"])["data"]["text"])[0] if False else None
        text = self.x("form", str(root), run["id"])["data"]["text"]
        self.assertIn(run["id"], text)
        self.assertIn(spine.sha256_of(run), text)
        self.assertEqual(self.x("form", str(root), "exe-" + "0" * 12, want=1)["error"]["code"], "rejected")


if __name__ == "__main__":
    unittest.main()


from tests.test_exec_request import KIT, Scene as RequestScene, AT as DAY       # noqa: E402


class DryRun(unittest.TestCase):
    """What `hub exec act --dry-run` says of the five cases a person most needs; the case is not changed and no adapter is called."""

    def scene(self, level="emergency", kit=KIT, list_=None, listing=True):
        s = RequestScene(self)
        if listing:
            (s.case / "records" / "authority").mkdir(parents=True, exist_ok=True)
            (s.case / "records/authority/list.json").write_text(json.dumps(list_ or g.actions()), encoding="utf-8")
            if level:
                (s.case / "records/authority/level.json").write_text(json.dumps(g.level(level)), encoding="utf-8")
        if kit:
            (s.case / "inputs" / "loadout").mkdir(parents=True, exist_ok=True)
            (s.case / "inputs/loadout/kit.json").write_text(json.dumps(kit), encoding="utf-8")
        return s

    def ask(self, s, action=g.ACTION, by="model:helper", *more):
        before = s.snapshot()
        code, said = s.x("act", s.case, "--action", action, "--reason", "an intruder is active", "--by", by, "--as-role", "incident-responder", "--made-at", DAY, "--dry-run", *more)
        self.assertEqual(code, 0)
        self.assertEqual(s.snapshot(), before, "a dry run changes nothing and calls nothing")
        self.assertEqual(before[1:], ([], []))
        return said["data"]["gate"], said["data"]

    def test_1_no_list_in_the_case_asks_a_person(self):
        gate_, data = self.ask(self.scene(listing=False))
        self.assertEqual((gate_["verdict"], gate_["reason"]), (ASK, "no decision about this request is filed"))
        self.assertEqual(gate_["who"]["why"], ["no list of authorized actions was handed in"])
        self.assertIsNone(data["decision"])
        self.assertIn("no list of authorized actions is in the case", data["decision_note"])

    def test_2_a_delegate_under_an_entry_at_the_level_goes_and_is_told_at_once(self):
        gate_, data = self.ask(self.scene())
        self.assertEqual((gate_["verdict"], gate_["reason"], gate_["entry"], gate_["tell"]), ("go", "allowed by ACT-BG-01 at level emergency", "ACT-BG-01", "now"))
        self.assertEqual(data["decision"]["origin"], "delegated")
        self.assertIn("the first entry that would pass: the caller named none", data["decision"]["reason"])
        gate_, data = self.ask(self.scene(), g.ACTION, "model:helper", "--entry", "ACT-BG-01")
        self.assertEqual(gate_["verdict"], "go")
        self.assertIn("named by the caller", data["decision"]["reason"])
        out = inproc(["exec", "act", str(self.scene().case), "--action", g.ACTION, "--reason", "r", "--by", "model:helper", "--as-role", "incident-responder", "--made-at", DAY,
                      "--dry-run", "--adapters", str(RequestScene(self).table)])[1]
        self.assertIn("gate (E6): go: allowed by ACT-BG-01 at level emergency", out)
        self.assertIn("would be told: a notice before and after the adapter is called", out)

    def test_2_below_the_level_it_asks_and_says_who_may(self):
        gate_, data = self.ask(self.scene(level="routine"))
        self.assertEqual(gate_["verdict"], ASK)
        self.assertIn("no entry of the list in force would allow this request now", data["decision_note"])
        self.assertEqual(gate_["who"]["why"], ["ACT-BG-01: the level in force, routine, is below emergency, the lowest level the entry ACT-BG-01 allows"])

    def test_3_a_restraint_stops_a_delegate(self):
        gate_, data = self.ask(self.scene(), g.ACTION + "", "model:helper", "--undo")
        self.assertEqual(gate_["verdict"], ASK)
        listing = g.actions(action=[g.entry(change=g.ACTION + ":undo")])
        gate_, _ = self.ask(self.scene(list_=listing), g.ACTION, "model:helper", "--undo", "--entry", "ACT-BG-01")
        self.assertEqual((gate_["verdict"], gate_["reason"]), (ASK, "the restraint RST-BG-01 applies: never"))

    def test_4_a_destructive_loadout_action_is_not_a_delegates_to_do(self):
        kit = {**KIT, "actions": [{"id": g.ACTION, "state": "approved-stated", "action_effect": "destructive", "gate": "two-person", "reversible": "false"}]}
        gate_, _ = self.ask(self.scene(kit=kit), g.ACTION, "model:helper", "--entry", "ACT-BG-01")
        self.assertEqual((gate_["verdict"], gate_["reason"]), (ASK, "the action's effect is destructive: a delegate does not do it"))

    def test_5_break_glass_at_the_emergency_level_and_not_before(self):
        self.assertEqual(self.ask(self.scene(level="emergency"))[0]["verdict"], "go")
        self.assertEqual(self.ask(self.scene(level="raised"))[0]["verdict"], ASK)
        self.assertEqual(self.ask(self.scene(level=None))[0]["verdict"], ASK)

    def test_a_person_by_flag_is_exit_2_and_a_request_that_is_dry_run_files_nothing(self):
        s = self.scene()
        code, said = s.x("act", s.case, "--action", g.ACTION, "--reason", "r", "--by", "person:owner", "--as-role", "x", "--made-at", DAY, "--dry-run", want=(2,))
        self.assertEqual(code, 2)
        self.assertFalse((s.case / "exec").exists())
        self.assertEqual(list((s.case / "records" / "decisions").glob("*")), [])


if __name__ == "__main__":
    unittest.main()

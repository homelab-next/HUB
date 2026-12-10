"""Step 8 of the executor (docs/executor.md, section 11): telling and break-glass: the notices before and after, the notifier, the brake, the review, the
status section, the lines of `hub loop next`, the owed rows, the rules pages and `may_act` of a brief. The walk of section 7 with the stand-in."""

import re
import unittest

from hublib import records as spine
from hublib.case import Case
from hublib.executor import records as xr, view
from tests.exec import gatecase
from tests.exec.scene import ACTION, KIT, LEVEL_AT, REQ_AT, RUN_AT, Scene
from tests.support import inproc, write

TIMES = [f"2026-12-13T10:0{n}:00Z" for n in range(8)]


def status(s):
    code, out, err = inproc(["case", "status", s.case])
    assert code == 0, err
    return out


def execs(out):
    return out[out.index("executions"):].split("\n\n")[0]


class Walk(unittest.TestCase):
    def test_at_routine_it_asks_after_a_persons_level_record_it_goes_and_the_notice_before_exists_when_the_adapter_is_called(self):
        s = Scene(self, notifier=True)
        s.authority(levels=())
        code, asked = s.act()
        self.assertEqual(code, 3)
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        self.assertEqual(s.marks("notify"), [])
        self.assertIn("owed executions by the owner", execs_or_next(s))
        request = asked["data"]["request"]
        s.authority()                                                                    # a person files the level record emergency
        code, ran = s.x("run", s.case, request["id"], "--made-at", RUN_AT, "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01")
        self.assertEqual(code, 0, ran)
        run = ran["data"]["exec"]
        do = [m for m in s.marks("act") if m.startswith("do")]
        self.assertEqual(len(do), 1)
        self.assertIn(f"ntc-{request['id'][4:]}-before.json", do[0])                      # the stand-in looked: the notice before was there
        self.assertNotIn("-after.json", do[0])                                            # and the one after was not yet
        self.assertEqual([m.split()[0] for m in s.marks("notify")], ["send", "send"])
        self.assertEqual(run["told"]["when"], "now")
        self.assertEqual([n["delivery"] for n in run["told"]["notices"]], ["delivered", "delivered"])
        for when in ("before", "after"):
            note = s.record(f"records/notices/ntc-{request['id'][4:]}-{when}.json")
            self.assertEqual(xr.notice_problems(note), [])
            self.assertEqual(note["by"], "model:helper")
        self.assertIn("is about to run", s.record(f"records/notices/ntc-{request['id'][4:]}-before.json")["text"])
        self.assertIn("the state is done", s.record(f"records/notices/ntc-{request['id'][4:]}-after.json")["text"])
        code, out, err = inproc(["record", "check", s.case / f"records/notices/ntc-{request['id'][4:]}-after.json"])
        self.assertEqual(code, 0, (out, err))
        page = execs(status(s))
        self.assertIn("ran under delegation:", page)
        self.assertIn(f"{run['id']}  {ACTION}  done  model:helper as incident-responder under ACT-BG-01 at level emergency  (told at once)  review: waiting", page)

    def test_a_notifier_that_fails_does_not_hold_the_action_back_and_is_shown_first(self):
        s = Scene(self, notifier=True, notify_mode="fail")
        s.authority()
        code, ran = s.act()
        self.assertEqual(code, 0, ran)
        run = ran["data"]["exec"]
        self.assertEqual(run["state"], "done")
        self.assertTrue(all(n["delivery"].startswith("not delivered") for n in run["told"]["notices"]))
        self.assertEqual(xr.exec_problems(run), [])
        page = execs(status(s))
        self.assertIn("(not delivered)", page)
        self.assertIn(f"notice ntc-{run['request']['id'][4:]}-before: not delivered", page)

    def test_without_a_notifier_told_at_once_is_only_a_file(self):
        s = Scene(self)
        s.authority()
        run = s.act()[1]["data"]["exec"]
        self.assertEqual([n["delivery"] for n in run["told"]["notices"]], ["no notifier is listed"] * 2)
        self.assertIn("(told at once)", status(s))

    def test_tell_after_writes_no_notice_and_the_page_lists_it(self):
        s = Scene(self, notifier=True)
        s.authority(listing=gatecase.actions(action=[gatecase.entry(tell="after")]))
        run = s.act()[1]["data"]["exec"]
        self.assertEqual(run["told"], {"when": "after", "notices": []})
        self.assertEqual(s.marks("notify"), [])
        self.assertFalse([f for f in s.files() if f.startswith("records/notices/ntc-")])
        self.assertIn("(listed here)", status(s))

    def test_a_standing_entry_goes_at_the_lowest_level_with_no_level_record(self):
        s = Scene(self)
        s.authority(listing=gatecase.actions(action=[gatecase.entry(from_level="routine")]), levels=())
        code, ran = s.act()
        self.assertEqual((code, ran["data"]["exec"]["gate"]["level"]), (0, "routine"))


def execs_or_next(s):
    code, out, err = inproc(["loop", "next", s.case])
    return out


class Brake(unittest.TestCase):
    def go(self, s, n):
        return s.act(at=TIMES[n])

    def test_the_sixth_unreviewed_execution_asks_with_the_default_brake(self):
        s = Scene(self)
        s.authority()
        for n in range(5):
            self.assertEqual(self.go(s, n)[0], 0)
        code, said = self.go(s, 5)
        self.assertEqual(code, 3)
        self.assertIn("5 or more executions under ACT-BG-01 wait for a review by a person", said["data"]["gate"]["reason"])
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 5)

    def test_the_number_is_in_the_hubs_table_and_a_persons_review_lifts_one(self):
        s = Scene(self, unreviewed=2)
        s.authority()
        runs = [self.go(s, n)[1]["data"]["exec"] for n in range(2)]
        self.assertEqual(self.go(s, 2)[0], 3)
        run = runs[0]
        write(s.case / "records" / "decisions", "review-1.json", {"schema": "phase-decision/1", "id": "rev-1", "decision": "accept", "reason": "it was right", "by": "person:owner",
                                                                  "made_at": TIMES[3], "about": {"library": "hub", "item": run["id"], "item_sha256": spine.sha256_of(run)}})
        self.assertIn("review: accepted by person:owner", status(s))
        self.assertEqual(self.go(s, 4)[0], 0)

    def test_a_models_review_counts_for_nothing(self):
        s = Scene(self, unreviewed=1)
        s.authority()
        run = self.go(s, 0)[1]["data"]["exec"]
        body = gatecase.decision(ident="rev-m", by="model:other", word="accept", at=TIMES[1], sha=spine.sha256_of(run))
        body["about"]["item"] = run["id"]
        write(s.case / "records" / "decisions", "rev-m.json", body)
        self.assertIn("review: waiting", status(s))
        self.assertEqual(self.go(s, 2)[0], 3)

    def test_zero_is_no_brake(self):
        s = Scene(self, unreviewed=0)
        s.authority()
        for n in range(7):
            self.assertEqual(self.go(s, n)[0], 0)

    def test_a_persons_reject_is_shown_with_the_restraint_to_file_and_changes_nothing_by_itself(self):
        s = Scene(self)
        s.authority()
        run = self.go(s, 0)[1]["data"]["exec"]
        write(s.case / "records" / "decisions", "review-r.json", {"schema": "phase-decision/1", "id": "rev-r", "decision": "reject", "reason": "it should not have been done",
                                                                  "by": "person:owner", "made_at": TIMES[1],
                                                                  "about": {"library": "hub", "item": run["id"], "item_sha256": spine.sha256_of(run)}})
        page = execs(status(s))
        self.assertIn("review: rejected by person:owner", page)
        self.assertIn('[[restraint]] id = "RST-ACT-BG-01-NEW"', page)
        self.assertIn(f'change = "{ACTION}" never = true', page)
        self.assertEqual(self.go(s, 2)[0], 0)                                             # nothing changed by itself

    def test_a_newer_list_with_the_restraint_makes_the_next_request_ask(self):
        s = Scene(self)
        s.authority()
        self.assertEqual(self.go(s, 0)[0], 0)
        newer = gatecase.actions(id="ACTIONS-0003", made_at="2026-12-13T10:03:00Z",
                                 restraint=[{"id": "RST-N", "what": "No delegate isolates a workstation", "library": "hub", "about_kind": "action", "change": ACTION, "never": True,
                                             "checked_by": "hub exec gate"}])
        write(s.case / "records" / "authority", "list-2.json", newer)
        code, said = self.go(s, 4)
        self.assertEqual(code, 3)
        self.assertEqual([m.split()[0] for m in s.marks("act")].count("do"), 1)


class Surfaces(unittest.TestCase):
    def test_owed_rows_say_who_may_decide_and_a_delegable_row_does_not_stop(self):
        s = Scene(self)
        s.authority(levels=())
        code, asked = s.act()
        rows = view.owed_rows(Case.open(s.case))
        self.assertEqual([(r["what"], r.get("owner_only")) for r in rows], [("executions", True)])
        s.authority()                                                                    # now an entry would let the role decide it
        rows = view.owed_rows(Case.open(s.case))
        self.assertEqual([(r["what"], r.get("delegable")) for r in rows], [("executions", True)])
        from hublib import owed
        self.assertEqual(owed.say(rows[0]), "owed executions by incident-responder (may decide under ACT-BG-01), or the owner")

    def test_loop_next_adds_the_launch_line_after_the_brief_line(self):
        s = Scene(self)
        s.brief()
        code, out, err = inproc(["loop", "next", s.case])
        self.assertIn("no launcher is listed for single-agent", out)
        code, out, err = inproc(["loop", "next", s.case, "--adapters", s.table])
        self.assertTrue(out.rstrip().endswith("launch: hub exec launch CASE --made-at TIME (agent-desk)"), out)
        self.assertLess(out.index("brief for only"), out.index("launch: hub"))
        p = Scene(self, shape="person", role="operator")
        p.brief()
        self.assertIn("launch: nothing to launch: the doer is a person", inproc(["loop", "next", p.case])[1])
        s.authority(listing=s.launch_list(), levels=(), kit=None)
        code, said = s.launch()
        exe = said["data"]["exec"]["id"]
        out = inproc(["loop", "next", s.case, "--adapters", s.table])[1]
        self.assertIn(f"launched: {exe} by agent-desk at {REQ_AT}, not known to have ended", out)
        self.assertEqual([m.split()[0] for m in s.marks("launch")].count("start"), 1)         # loop next called nothing

    def test_the_rules_pages(self):
        s = Scene(self)
        code, out, _ = inproc(["loop", "rules", s.work / "loop2.toml"])
        self.assertIn("doer.shape: checked by hub exec gate where the hub launches; by nothing where a person hands the brief over", out)
        self.assertIn("automation_mode: checked by hub exec gate (launches only)", out)
        write(s.work, "actions.json", gatecase.actions())
        code, out, _ = inproc(["decide", "rules", s.work / "actions.json"])
        self.assertIn("[checked by hub exec gate]", out)
        from hublib import rules
        for name in ("hub exec gate", "hub exec run", "hub exec replay", "hub exec review"):
            self.assertIn(name, rules.CHECKS)

    def test_a_brief_for_an_agent_says_what_the_gate_would_answer_and_a_persons_page_is_unchanged(self):
        s = Scene(self, role="incident-responder")
        s.authority(levels=())
        data = s.brief()["data"]["brief"]
        rows = {r["action"]: r for r in data["may_act"]}
        self.assertEqual(sorted(rows), [ACTION])
        self.assertTrue(rows[ACTION]["verdict"].startswith("asks a person"), rows)
        self.assertEqual((rows[ACTION]["action_effect"], rows[ACTION]["reversible"], rows[ACTION]["gate"]), ("changes", True, "none"))
        page = (s.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
        self.assertIn("## Acting on a real system", page)
        self.assertLess(page.index("## What you may decide yourself"), page.index("## Acting on a real system"))
        self.assertLess(page.index("## Acting on a real system"), page.index("## Rules that apply"))
        self.assertIn("hub exec act", page)
        # at the level in force the row says may run
        s2 = Scene(self, role="incident-responder")
        s2.authority()
        row = s2.brief("2026-12-14T10:00:00Z")["data"]["brief"]["may_act"][0]
        self.assertEqual((row["verdict"], row["entry"], row["level"], row["tell"]), ("may run under ACT-BG-01", "ACT-BG-01", "emergency", "now"))
        # no kit: an empty list
        s3 = Scene(self, role="nobody")
        self.assertEqual(s3.brief()["data"]["brief"]["may_act"], [])
        # a person's page has no such section
        p = Scene(self, shape="person", role="incident-responder")
        p.authority()
        p.brief()
        text = (p.case / "briefs" / "only_20261212T100000Z" / "brief.md").read_text(encoding="utf-8")
        self.assertNotIn("Acting on a real system", text)
        self.assertEqual(re.findall(r"^## (.*)$", text, re.M), ["What is asked", "The document to work from", "What is owed", "What to hand back",
                                                               "What you may decide yourself", "Rules that apply", "Your loadout", "Progress and questions",
                                                               "Where to put what comes back"])


if __name__ == "__main__":
    unittest.main()

"""The loop, end to end, on the five real libraries, twice round (tests/loop/run_loop.py; the report is tests/loop/REPORT.md).

One walk is made for the whole class; each assertion is its own test method, so that a failure is its own line. All five libraries are at
patch 5.2 and no test is an expected failure: the siblings are read only and the story is not bent to hide a misfit, so a library that
falls behind shows as a failing line. Skipped, with one printed reason, where a sibling is not beside this repository."""
import json
import re
import socket
import sys
import unittest
from pathlib import Path

from hublib import inputs as inputs_mod, lint, phasedoc, registry
from .loop import run_loop
from .support import REPO, release, tmp

REG = registry.default()
EXPECTED = REPO / "tests" / "loop" / "expected"
NAMES = [socket.gethostname(), "x" * 40]
SCREEN_NOTE = "more than two screens"
OPAQUE_NOTE = "neither a family record nor a phase document"          # 5.2 H4: the one note for a document that rests on a file HUB cannot read


def data(path):
    return run_loop.read_json(path)


def by_id(path):
    return {i["id"]: i for i in data(path)["items"]}


class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        why = run_loop.beside()
        if why:
            print(why, file=sys.stderr)
            raise unittest.SkipTest(why)
        cls.work = tmp()
        cls.addClassCleanup(release, cls.work)
        cls.report = run_loop.run(cls.work)
        cls.one, cls.two = cls.report["first"], cls.report["replay"]
        cls.d = cls.one.docs
        cls.items = {k: by_id(v) for k, v in cls.d.items()}
        cls.step_of = {i["detail"]: i["id"] for i in data(cls.d["plans-1"])["items"] if i["kind"] == "step"}

    # ---- the commands
    def test_every_command_exits_0_or_3_never_1_or_2_and_leaves_no_traceback(self):
        for walk in (self.one, self.two):
            for row in walk.rows:
                with self.subTest(row["command"]):
                    self.assertIn(row["exit"], (0, 3), row["stderr"])
                    self.assertNotIn("Traceback", row["stderr"])

    # ---- the documents, judged by both checkers
    def judge(self, label, with_inputs):
        path = self.d[label]
        inputs = [str(p) for p in self.one.handed[label]] if with_inputs else None
        mine = phasedoc.check(path, inputs, registry=REG, names=NAMES)
        theirs = lint.check_with_inputs(str(path), inputs, REG.table()) if with_inputs else lint.check_file(str(path), REG.table())
        return mine, theirs

    def both_pass(self, labels, with_inputs):
        for label in labels:
            with self.subTest(label):
                mine, theirs = self.judge(label, with_inputs)
                self.assertEqual(mine[0], [], "phasedoc.check")
                self.assertEqual(theirs[0], [], "lint")
                self.assertEqual([n for n in mine[1] + theirs[1] if SCREEN_NOTE not in n and OPAQUE_NOTE not in n], [])        # the length is only reported

    # (the per-library tests of the two checkers are made below the class)

    # ---- the thread
    def rows_of(self, label):
        return data(self.d[label])["built_from"]

    def test_each_document_names_the_documents_it_was_handed_in_built_from(self):
        for label, handed in self.one.handed.items():
            with self.subTest(label):
                handed_docs = {(p.name, data(p)["sha256"]) for p in handed if p.is_file() and p.suffix == ".md"}
                rows = {(r["name"], r["sha256"]) for r in self.rows_of(label) if r["kind"] == "phase-document"}
                self.assertEqual(handed_docs, rows)

    def test_the_thread_is_unbroken_from_the_last_learn_document_back_to_the_strategy_folder(self):
        names = {p.name: p for p in self.one.case.glob("*.md")}
        seen, todo, folders = set(), ["learn-2"], []
        while todo:
            label = todo.pop()
            seen.add(label)
            for row in self.rows_of(label):
                if row["kind"] == "folder":
                    folders.append((label, row["name"]))
                if row["kind"] == "phase-document":
                    self.assertIn(row["name"], names, f"{label} names a document that is not in the case folder")
                    upstream = next(k for k, v in self.d.items() if v.name == row["name"])
                    self.assertEqual(data(self.d[upstream])["sha256"], row["sha256"])
                    if upstream not in seen:
                        todo.append(upstream)
        self.assertTrue({"learn-2", "learn-1", "plans-1", "goals-1", "s2t-1"} <= seen, seen)
        self.assertIn(("s2t-1", "strategy"), folders)

    # ---- carrying forward, and what changed
    def carried(self, old, new, legend=False):
        a, b = self.items[old], self.items[new]
        held = [i for i in a.values() if i["kind"] != "word" and i["state"] != "proposed"]
        same = [i for i in held if i["id"] in b and b[i["id"]]["sha256"] == i["sha256"]]
        return len(same) / len(held)

    def test_cycle_2_s2t_carries_forward_at_least_80_percent_of_its_items_with_the_same_hash(self):
        self.assertGreaterEqual(self.carried("s2t-1", "s2t-2"), 0.8)

    def test_cycle_2_goals_carries_forward_at_least_80_percent_of_its_items_with_the_same_hash(self):
        self.assertGreaterEqual(self.carried("goals-1", "goals-2"), 0.8)

    def test_cycle_2_plans_carries_forward_at_least_80_percent_of_its_items_with_the_same_hash(self):
        self.assertGreaterEqual(self.carried("plans-1", "plans-2"), 0.8)

    def changes_are_the_difference(self, old, new):
        a, b = {k: v for k, v in self.items[old].items() if v["state"] != "proposed"}, self.items[new]          # a proposed item is not there yet
        doc = data(self.d[new])
        want = {i: ("retired" if b[i]["state"] == "retired" else "changed") for i in b if i in a and (a[i]["sha256"] != b[i]["sha256"] or a[i]["state"] != b[i]["state"])
                and b[i]["state"] != "proposed"}
        want.update({i: "added" for i in b if i not in a and b[i]["state"] != "proposed"})
        self.assertEqual({c["item"]: c["change"] for c in doc["changes"]}, want)
        held = {r["sha256"] for r in doc["built_from"]} | inputs_mod.read_all(self.one.handed[new]).hashes()       # a file of a folder is an input too
        for row in doc["changes"]:
            self.assertIn(row["cause"].get("input"), held, f"the cause of {row['item']} is not among the inputs")

    def test_cycle_2_s2t_changes_are_exactly_the_difference_with_a_cause_among_the_inputs(self):
        self.changes_are_the_difference("s2t-1", "s2t-2")

    def test_cycle_2_goals_changes_are_exactly_the_difference_with_a_cause_among_the_inputs(self):
        self.changes_are_the_difference("goals-1", "goals-2")

    def test_cycle_2_plans_changes_are_exactly_the_difference_with_a_cause_among_the_inputs(self):
        self.changes_are_the_difference("plans-1", "plans-2")

    # ---- the decisions, the lanes, the leads
    def test_the_accepted_lesson_is_in_the_cycle_2_plan_as_an_added_or_changed_item_caused_by_the_owners_decision_with_the_lesson_in_also(self):
        doc = data(self.d["plans-2"])
        rows = [c for c in doc["changes"] if c["cause"].get("id") == "dec-c2-owner" and c["cause"]["kind"] == "decision"]
        self.assertEqual(len(rows), 1, "nothing in plans-2 is caused by the owner's decision")
        self.assertIn(rows[0]["change"], ("added", "changed"))
        lesson = {"kind": "lesson", "id": self.one.owner_lesson, "input": data(self.d["learn-1"])["sha256"]}
        self.assertIn(lesson, [{k: a[k] for k in lesson} for a in rows[0]["also"]])
        self.assertEqual(self.items["plans-2"][rows[0]["item"]]["state"], "current")
        self.assertEqual([r["effect"] for r in doc["read"] if r["id"] == "dec-c2-owner"], ["applied"])
        self.assertEqual([r["effect"] for r in doc["read"] if r["kind"] == "lesson" and r["id"] == self.one.owner_lesson], ["applied"])

    def test_the_decision_of_a_model_is_not_applied(self):
        if run_loop.revision_6():
            self.skipTest("revision 6 replaces the unlisted model decision by a delegated one: the revision 6 tests below say what holds")
        doc = data(self.d["plans-2"])
        self.assertEqual([c for c in doc["changes"] if "dec-c2-model" in json.dumps(c)], [])
        self.assertEqual([r for r in doc["read"] if r["id"] == "dec-c2-model" and r["effect"] == "applied"], [])

    def test_the_decision_of_a_model_is_read_as_counting_for_nothing_and_its_proposal_still_waits(self):
        if run_loop.revision_6():
            self.skipTest("revision 6 replaces the unlisted model decision by a delegated one: the revision 6 tests below say what holds")
        doc = data(self.d["plans-2"])
        self.assertEqual([r["effect"] for r in doc["read"] if r["kind"] == "decision" and r["id"] == "dec-c2-model"], ["counts-for-nothing"])
        waiting = [r for r in doc["proposed"] if r["cause"]["kind"] == "lesson" and r["cause"]["id"] == self.one.model_lesson]
        self.assertEqual(len(waiting), 1)
        self.assertEqual(self.items["plans-2"][waiting[0]["id"]]["state"], "proposed")
        self.assertEqual([r["effect"] for r in doc["read"] if r["kind"] == "lesson" and r["id"] == self.one.model_lesson], ["proposed"])

    def test_in_the_cycle_2_plan_two_rows_wait_for_a_decision_and_the_leads_and_looks_are_read_rows_noted(self):
        """Two proposals wait: the model's (its decision counts for nothing) and LEARN's "Look at retiring STEP" (nobody decided it)."""
        if run_loop.revision_6():
            self.skipTest("revision 6 replaces the unlisted model decision by a delegated one: the revision 6 tests below say what holds")
        doc = data(self.d["plans-2"])
        learn = data(self.d["learn-1"])["items"]
        waits = [r for r in doc["for_a_person"] if r.get("kind") != "attention"]
        self.assertEqual([(r["kind"], r["id"]) for r in waits], [("proposal", r["id"]) for r in doc["proposed"]])
        self.assertEqual(len(waits), 2)
        self.assertEqual({r["cause"]["id"] for r in doc["proposed"]}, {self.one.model_lesson, self.one.retire_lesson})
        leads = sorted(i["id"] for i in learn if i.get("for") == "plans" and i["kind"] != "proposal")
        self.assertTrue(leads)
        self.assertEqual(sorted(r["id"] for r in doc["read"] if r["kind"] == "lesson" and r["effect"] == "noted"), leads)
        self.assertEqual(sorted(r["id"] for r in doc["for_a_person"] if r.get("kind") == "attention"), leads)
        self.assertEqual(sorted(i["id"] for i in doc["items"] if i["state"] == "proposed"), sorted(r["id"] for r in doc["proposed"]))

    def test_in_strat2tasks_cycle_2_document_no_task_was_made_from_a_lead(self):
        doc = data(self.d["s2t-2"])
        learn = data(self.d["learn-1"])["items"]
        leads = sorted(i["id"] for i in learn if i.get("for") == "s2t" and i["kind"] != "proposal")
        self.assertTrue(leads)
        self.assertEqual(sorted(r["id"] for r in doc["read"] if r["kind"] == "lesson" and r["effect"] == "noted"), leads)
        self.assertEqual(doc["proposed"], [])
        self.assertEqual([i["id"] for i in doc["items"] if i["state"] == "proposed"], [])
        self.assertEqual([(c["item"], c["cause"]["kind"]) for c in doc["changes"]], [("T-07", "decision")])         # the one change is the person's confirmation
        self.assertEqual({i["id"] for i in doc["items"]} - {i["id"] for i in data(self.d["s2t-1"])["items"]}, set())

    # ---- the intent grade (EVAL's INTENT GRADE, read by LEARN)
    def test_eval_lays_an_intent_beside_each_work_row_or_lists_the_row_in_the_one_gap_for_rows_with_no_intent_handed_in(self):
        for label in ("eval-1", "eval-2"):
            with self.subTest(label):
                doc = data(self.d[label])
                rows = [i for i in doc["items"] if i["kind"] == "row" and i["state"] == "current"]
                [gap] = [g for g in doc["gaps"] if g["id"] == "GAP-nointent"]
                bare = sorted(i["id"] for i in rows if "Intent grade" not in [b["label"] for b in i["beside"]])
                self.assertEqual(sorted(gap["items"]), bare)
                self.assertTrue(bare and len(bare) < len(rows))
                self.assertIn(f"ROW-plans-{self.step_of[run_loop.NO_OUTCOME]}", bare)

    def test_the_stand_in_scorer_grades_the_intent_by_its_stated_rule_and_all_four_words_appear(self):
        rows = {r["row"]: r for r in self.ledger_rows("ledger-1.toml")["row"] if r["kind"] == "row"}
        by = {d: rows[f"ROW-plans-{s}"] for d, s in self.step_of.items() if f"ROW-plans-{s}" in rows}
        self.assertEqual(len(by), 9)
        for detail, (result, *_rest) in run_loop.CYCLE1_OUTCOMES.items():
            word = by[detail]["intent"]
            if detail == run_loop.INTENT_MISSED:
                self.assertEqual((result, word), ("done", "does not meet intent"))
            elif detail == run_loop.INTENT_MET_ANYWAY:
                self.assertEqual((result, word), ("not-done", "meets intent"))
            else:
                self.assertEqual(word, {"done": "meets intent", "done-differently": "meets intent", "partly": "partly meets intent"}[result], detail)
            if word != "meets intent":
                self.assertTrue(by[detail]["intent_why"], detail)
        self.assertEqual(by[run_loop.NO_OUTCOME]["intent"], "cannot tell")
        self.assertEqual(by[run_loop.NO_OUTCOME]["intent_why"], "no outcome was handed in")
        self.assertEqual({r["intent"] for r in by.values()}, {"meets intent", "partly meets intent", "does not meet intent", "cannot tell"})

    def test_learns_headline_counts_the_four_intent_words(self):
        for label, name in (("learn-1", "ledger-1.toml"), ("learn-2", "ledger-2.toml")):
            with self.subTest(label):
                words = [r["intent"] for r in self.ledger_rows(name)["row"] if r["kind"] == "row" and r.get("intent")]
                want = "Intent graded: " + ", ".join(f"{words.count(w)} {w}" for w in ("meets intent", "partly meets intent", "does not meet intent", "cannot tell")) + "."
                self.assertIn(want, data(self.d[label])["headline"])

    def test_learn_leads_a_done_step_whose_intent_was_not_met_and_proposes_to_retire_a_step_whose_intent_was_met_without_it(self):
        learn = data(self.d["learn-1"])["items"]
        missed, anyway = self.step_of[run_loop.INTENT_MISSED], self.step_of[run_loop.INTENT_MET_ANYWAY]
        [lead] = [i for i in learn if i["kind"] == "lead" and i["text"].startswith(f"{missed} of plans was done, and it did not serve the intent")]
        self.assertEqual((lead.get("for"), lead.get("asks"), lead["state"]), ("plans", "attention", "current"))
        self.assertIn("Intent grade", [b["label"] for b in lead["beside"]])
        [lead2] = [i for i in learn if i["kind"] == "lead" and i["text"].startswith(f"The intent of {anyway} of plans was met without this work")]
        self.assertEqual((lead2.get("for"), lead2.get("asks")), ("plans", "attention"))
        [prop] = [i for i in learn if i["kind"] == "proposal" and i["text"] == f"Look at retiring {anyway}: its intent was met without it"]
        self.assertEqual((prop.get("for"), prop.get("asks"), prop["id"]), ("plans", "change", self.one.retire_lesson))
        doc = data(self.d["plans-2"])
        attention = {r["id"]: r["text"] for r in doc["for_a_person"] if r.get("kind") == "attention"}
        self.assertIn(lead["id"], attention)
        self.assertTrue(attention[lead["id"]].startswith(f"{missed} of plans was done"))
        self.assertIn(f"Take or leave: {prop['text']}", [r["text"] for r in doc["for_a_person"] if r.get("kind") == "proposal"])

    def test_hub_missing_names_exactly_the_one_step_that_has_no_outcome(self):
        self.assertEqual([r["id"] for r in self.one.missing1["data"]["missing"]], [self.step_of[run_loop.NO_OUTCOME]])

    def test_the_strategy_record_only_suggested_is_confirmed_by_a_persons_decision_not_by_the_confirm_file(self):
        one, two = data(self.d["s2t-1"]), data(self.d["s2t-2"])
        self.assertEqual([i["state"] for i in one["items"] if i["id"] == "T-07"], ["proposed"])
        self.assertEqual([i["state"] for i in two["items"] if i["id"] == "T-07"], ["current"])
        [row] = [c for c in two["changes"] if c["item"] == "T-07"]
        self.assertEqual((row["change"], row["cause"]["kind"], row["cause"]["id"]), ("added", "decision", "dec-c2-confirm"))
        self.assertNotIn("T-07", (run_loop.STORY / "strategy" / "records" / "confirm.toml").read_text(encoding="utf-8"))

    def test_the_guide_of_eval_has_one_row_for_each_plan_step_and_none_for_a_limit_or_a_task(self):
        steps = {i["id"] for i in data(self.d["plans-1"])["items"] if i["kind"] == "step"}
        for label in ("eval-1", "eval-2"):
            with self.subTest(label):
                rows = [i["id"] for i in data(self.d[label])["items"] if i["kind"] == "row"]
                plan = {i["id"] for i in data(self.d["plans-1" if label == "eval-1" else "plans-2"])["items"] if i["kind"] == "step" and i["state"] == "current"}
                self.assertEqual(sorted(rows), sorted(f"ROW-plans-{i}" for i in plan))
                self.assertEqual(len(rows), len(set(rows)))
                self.assertFalse([r for r in rows if "-LIM-" in r or "-T-" in r])
        self.assertTrue(steps)

    def test_learns_needs_a_person_has_no_two_rows_with_the_same_sentence(self):
        for label in ("learn-1", "learn-2"):
            with self.subTest(label):
                texts = [r["text"] for r in data(self.d[label])["for_a_person"]]
                self.assertEqual(len(texts), len(set(texts)))

    def test_learns_rows_left_unknown_lead_names_exactly_the_step_with_no_outcome(self):
        step = self.step_of[run_loop.NO_OUTCOME]
        learn = data(self.d["learn-1"])
        [lead] = [i for i in learn["items"] if i["kind"] == "lead" and i["text"].startswith("Rows left unknown")]
        self.assertEqual({b["id"] for b in lead["beside"]}, {f"ROW-plans-{step}"})
        [gap] = [g for g in learn["gaps"] if g["id"] == "GAP-rows-unknown"]
        self.assertEqual(gap["items"] if "items" in gap else [step], [step])

    def test_learns_proposals_ask_for_a_change_and_its_leads_and_looks_ask_for_attention(self):
        """LEARN's items addressed to a module say what they ask: a proposal `change`, a lead or a look `attention` (patch 5.2, H1)."""
        for item in data(self.d["learn-1"])["items"]:
            if item.get("for"):
                with self.subTest(item["id"]):
                    self.assertEqual(item.get("asks"), "change" if item["kind"] == "proposal" else "attention")

    def test_no_document_of_the_walk_lists_a_gap_twice(self):
        for label, path in self.d.items():
            with self.subTest(label):
                gaps = data(path)["gaps"]
                self.assertEqual(len({g["id"] for g in gaps}), len(gaps))
                self.assertEqual(len({g["text"] for g in gaps}), len(gaps))

    def test_a_done_step_is_under_its_lane_with_its_hash_unchanged(self):
        done = [d for d, (result, *_) in run_loop.CYCLE1_OUTCOMES.items() if result == "done"]
        for detail in done:
            ident = self.step_of[detail]
            with self.subTest(ident):
                now, before = self.items["plans-2"][ident], self.items["plans-1"][ident]
                self.assertEqual(now["sha256"], before["sha256"])
                self.assertEqual(now.get("lane"), "Already done by record")

    def ledger_rows(self, name):
        import tomllib
        return tomllib.loads((self.one.work / name).read_text(encoding="utf-8"))

    def test_the_step_with_no_outcome_is_unknown_in_the_ledger_and_has_a_lead_or_sits_in_the_rows_left_unknown_lead(self):
        step = self.step_of[run_loop.NO_OUTCOME]
        rows = {r["row"]: r for r in self.ledger_rows("ledger-1.toml")["row"]}
        self.assertEqual(rows[f"ROW-plans-{step}"]["score"], "unknown")
        learn = data(self.d["learn-1"])
        named = [i for i in learn["items"] if i["kind"] == "lead" and (step in i["text"] or any(step in json.dumps(b) for b in i.get("beside", [])))]
        self.assertTrue(named, f"no lead of LEARN names {step}")

    def test_the_not_done_step_with_an_issue_has_a_lead_for_plans_with_the_issue_beside_it(self):
        step = self.step_of["clear:T1053.005"]
        leads = [i for i in data(self.d["learn-1"])["items"] if i["kind"] == "lead" and i.get("for") == "plans" and step in i["text"]]
        self.assertEqual(len(leads), 1)
        self.assertIn("Issue", [b["label"] for b in leads[0].get("beside", [])])

    def test_the_supersede_plan_lists_every_old_step_it_does_not_carry_with_a_reason(self):
        old, new = data(self.d["plans-2"]), data(self.d["plans-3"])
        self.assertEqual(new["supersedes"]["name"], self.d["plans-2"].name)
        carried = {i["id"] for i in new["items"]}
        left = {i["id"] for i in old["items"] if i["state"] == "current" and i["kind"] == "step" and i["id"] not in carried}
        rows = {r["item"]: r for r in new["not_carried"]}
        self.assertLessEqual(left, set(rows))
        for row in rows.values():
            self.assertTrue(row["why"])

    # ---- the replay, and what no document may hold
    def test_the_replay_is_byte_identical_for_every_document_and_record(self):
        self.assertTrue(self.report["same"])
        self.assertEqual([k for k, same in self.report["same"].items() if not same], [])

    def texts(self):
        for walk_ in (self.one,):
            for path in sorted(walk_.case.glob("*.md")):
                yield path, path.read_text(encoding="utf-8")

    def test_no_document_holds_an_absolute_path_or_the_machine_name(self):
        pattern = re.compile(r"(?<![\w.:/-])/(?:home|dev|tmp|var|usr|etc|root|mnt|Users)/[\w./-]*|" + re.escape(str(self.work)))
        for path, text in self.texts():
            with self.subTest(path.name):
                self.assertIsNone(pattern.search(text))
                self.assertNotIn(socket.gethostname(), text)

    def test_no_document_holds_a_clock_time_other_than_its_made_at(self):
        clock = re.compile(r"(?<![\d:])\d{2}:\d{2}(?::\d{2})?(?![\d:])")
        for path, text in self.texts():
            with self.subTest(path.name):
                made = data(path)["made_at"]
                self.assertEqual(clock.findall(text.replace(made, "")), [])

    # ---- the committed case folder
    KEPT = ("outcomes", "outcomes-2", "issues", "decisions")             # the records the walk writes, committed beside the documents

    def test_the_committed_case_folder_is_what_the_walk_makes(self):
        if run_loop.revision_6():
            self.skipTest("the five libraries report revision 6: tests/loop/expected/ is the revision 5.2 walk and must be regenerated first")
        hashes = json.loads((EXPECTED / "catalogue-hashes.json").read_text(encoding="utf-8"))
        now = {r["name"]: r["sha256"] for r in data(self.d["plans-1"])["built_from"] if r["kind"] == "catalogue"}
        if hashes != now:
            self.skipTest("a catalogue of HUNT, HARDEN or CLEAR is not the one the committed folder was made with")
        self.assertEqual(sorted(p.name for p in (EXPECTED / "case").iterdir()), sorted(p.name for p in self.one.case.iterdir()))
        for path in sorted((EXPECTED / "case").iterdir()):
            self.assertEqual((self.one.case / path.name).read_bytes(), path.read_bytes(), path.name)
        for path in sorted((EXPECTED / "inputs").rglob("*")):
            if path.is_file():
                self.assertEqual((self.one.work / path.relative_to(EXPECTED / "inputs")).read_bytes(), path.read_bytes(), str(path.relative_to(EXPECTED)))


    # ---- revision 6: the second cycle with a list of authorized actions and a level (only while ALL five libraries report revision 6)
    def need_revision_6(self):
        why = run_loop.pending_reason()
        if why:
            print(why, file=sys.stderr)
            self.skipTest(why)

    def read_rows(self, label):
        return {r["id"]: r for r in data(self.d[label])["read"] if r["kind"] == "decision"}

    def test_revision_6_a_delegates_decision_counts_and_is_applied_with_the_list_named(self):
        self.need_revision_6()
        row = self.read_rows("plans-2")["dec-c2-delegate"]
        self.assertEqual(row["effect"], "applied")
        self.assertEqual(row["under"], {"entry": "ACT-01", "level": "routine"})
        applied = [c for c in data(self.d["plans-2"])["changes"] if c["cause"].get("id") == "dec-c2-delegate"]
        self.assertTrue(applied)
        self.assertTrue(all(any(a.get("kind") == "record" and a.get("id") == "ACT-01" for a in c.get("also", [])) for c in applied))

    def test_revision_6_a_delegates_decision_below_the_level_counts_for_nothing_and_the_owners_counts(self):
        self.need_revision_6()
        rows = self.read_rows("plans-2")
        self.assertEqual(rows["dec-c2-below"]["effect"], "counts-for-nothing")
        self.assertEqual(rows["dec-c2-owner"]["effect"], "applied")
        self.assertNotIn("under", rows["dec-c2-owner"])

    def test_revision_6_a_delegates_decision_a_never_restraint_stops_counts_for_nothing(self):
        self.need_revision_6()
        row = self.read_rows("plans-2")["dec-c2-restrained"]
        self.assertEqual(row["effect"], "counts-for-nothing")
        self.assertNotIn("under", row)
        self.assertEqual(self.read_rows("plans-2")["dec-c2-owner"]["effect"], "applied")          # the owner's counts whatever the restraint says

    def test_revision_6_the_whole_walk_still_replays_byte_for_byte(self):
        self.need_revision_6()
        self.assertTrue(all(self.report["same"].values()))


# ---- both checkers, one test for each library, alone and with the inputs the document was made from
def _checker_test(token, with_inputs):
    def test(self):
        labels = [k for k in self.d if k.split("-")[0] == token]
        for label in labels:
            with self.subTest(label):
                mine, theirs = self.judge(label, with_inputs)
                self.assertEqual(mine[0], [], "phasedoc.check")
                self.assertEqual(theirs[0], [], "lint")
                self.assertEqual([n for n in mine[1] + theirs[1] if SCREEN_NOTE not in n and OPAQUE_NOTE not in n], [])        # the length is only reported
    word = "with_their_inputs" if with_inputs else "alone"
    test.__name__ = f"test_the_{token}_documents_pass_both_checkers_{word}"
    test.__doc__ = f"Every {token} document of the walk, judged by phasedoc.check and hublib.lint {'with the inputs it was made from' if with_inputs else 'from the file alone'}."
    return test.__name__, test


for _token in ("s2t", "goals", "plans", "eval", "learn"):
    for _with in (False, True):
        _name, _test = _checker_test(_token, _with)
        setattr(Loop, _name, _test)


if __name__ == "__main__":
    unittest.main()

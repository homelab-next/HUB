"""The loop, end to end, on the five real libraries, twice round (tests/loop/run_loop.py; the report is tests/loop/REPORT.md).

One walk is made for the whole class; each assertion is its own test method, so that a failure is its own line. An assertion that fails
because two libraries do not fit is marked `expectedFailure` with the exact reason in its docstring: the siblings are read only and the
story is not bent to hide a misfit. Skipped, with one printed reason, where a sibling is not beside this repository."""
import json
import re
import socket
import sys
import unittest
from pathlib import Path

from hublib import lint, phasedoc, registry
from .loop import run_loop
from .support import REPO, release, tmp

REG = registry.default()
EXPECTED = REPO / "tests" / "loop" / "expected"
NAMES = [socket.gethostname(), "x" * 40]
SCREEN_NOTE = "more than two screens"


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
                self.assertEqual([n for n in mine[1] + theirs[1] if SCREEN_NOTE not in n], [])        # the length is only reported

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
        a, b = self.items[old], self.items[new]
        doc = data(self.d[new])
        want = {i: ("retired" if b[i]["state"] == "retired" else "changed") for i in b if i in a and (a[i]["sha256"] != b[i]["sha256"] or a[i]["state"] != b[i]["state"])
                and b[i]["state"] != "proposed"}
        want.update({i: "added" for i in b if i not in a and b[i]["state"] != "proposed"})
        self.assertEqual({c["item"]: c["change"] for c in doc["changes"]}, want)
        held = {r["sha256"] for r in doc["built_from"]}
        for row in doc["changes"]:
            self.assertIn(row["cause"].get("input"), held, f"the cause of {row['item']} is not among the inputs")

    def test_cycle_2_s2t_changes_are_exactly_the_difference_with_a_cause_among_the_inputs(self):
        self.changes_are_the_difference("s2t-1", "s2t-2")

    def test_cycle_2_goals_changes_are_exactly_the_difference_with_a_cause_among_the_inputs(self):
        self.changes_are_the_difference("goals-1", "goals-2")

    def test_cycle_2_plans_changes_are_exactly_the_difference_with_a_cause_among_the_inputs(self):
        self.changes_are_the_difference("plans-1", "plans-2")

    # ---- the decisions, the lanes, the leads
    @unittest.expectedFailure
    def test_the_accepted_proposal_is_applied_in_plans_with_the_decision_as_its_cause(self):
        """EXPECTED FAILURE (PLANS does not follow revision 5, E1 of part 17; REPORT.md, misfit 1). The contract side is settled: an item of a
        handed-in document that is `for` this module is read whatever its state, becomes the module's own `proposed` row caused by the lesson, and
        a person's decision about the lesson item applies in the module the lesson is for (17.4, revision 5 E1). PLANS (`planslib/phase.py`,
        `proposals()`) still reads a proposal of LEARN only when its state is `current`, so it never proposes the step; its document sets the
        owner's decision aside as `a decision about another module` and lists no `read` row for the lesson. PLANS must read the `for: plans`
        items of LEARN in any state, write the rows `read` (17.3) and apply a person's decision about the lesson item to its own proposed row."""
        doc = data(self.d["plans-2"])
        cited = [c for c in doc["changes"] if "dec-c2-owner" in json.dumps(c)] + [r for r in doc["read"] if r["id"] == "dec-c2-owner" and r["effect"] == "applied"]
        self.assertTrue(cited, "nothing in plans-2 is caused by the owner's decision")

    def test_the_decision_of_a_model_is_not_applied(self):
        doc = data(self.d["plans-2"])
        self.assertEqual([c for c in doc["changes"] if "dec-c2-model" in json.dumps(c)], [])
        self.assertEqual([r for r in doc["read"] if r["id"] == "dec-c2-model" and r["effect"] == "applied"], [])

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


# ---- both checkers, one test for each library, alone and with the inputs the document was made from
A4 = ("revision 4.1 (A4, `docs/contract-17.md` 17.3): the line `<ID>: ...` of an item must be under THE TABLE of its row, before the next lane, table or "
      "group heading; ")
KNOWN = {            # (token, with_inputs) -> the exact reason a misfit makes the assertion fail
    ("s2t", True): "Strat2Task's `strategy` row of built_from is a folder of 12 members with the hash Strat2Task computes over the records it derives "
                   "from the strategy folder (S-01.json ...). Revision 5 (E4) reads a folder as its whole tree: HUB now reads chain/, records/ and "
                   "roles.toml, but none of their files is a record the registry lists (`chain/*.toml` carry the schema `s2t-chain/1`, which Strat2Task's "
                   "describe does not list, and `roles.toml` and `records/confirm.toml` carry none), so HUB reads 0 members and a fault, and its check "
                   "with inputs still says `the input strategy has no row in built_from` and `built_from names strategy, which is no input handed in` "
                   "(REPORT.md, misfit 4). The fix is Strat2Task's: hash the folder as the contract says, over the files it holds, and list the "
                   "schemas of those files.",
    ("goals", True): "GOALS (cycles 2 and 3) is handed LEARN's document, which holds nothing for `goals`; revision 5 (E1 (e), 17.4) asks ONE `read` row "
                     "(`kind: lesson`, the document's data hash, the document's name as `id`, effect `none-for-this-module`) and GOALS writes none "
                     "(REPORT.md, misfit 9). The fix is GOALS's.",
    ("plans", False): A4 + "plans-2 prints the line of STEP-0004 (first table) under the table of the later lane `Already done by record` (REPORT.md, misfit 5).",
    ("plans", True): A4 + "plans-2 prints the line of STEP-0004 (first table) under the table of the later lane `Already done by record` (REPORT.md, misfit 5).",
    ("eval", False): A4 + "EVAL prints the lines of the 9 rows that have a `beside` row at the end of the group, after other tables (REPORT.md, misfit 5).",
    ("eval", True): A4 + "EVAL prints the lines of the 9 rows that have a `beside` row at the end of the group, after other tables (REPORT.md, misfit 5).",
    ("learn", False): A4 + "LEARN prints the line of LED-0002 at the end of the group, and prints PRP-0001, a proposed item grouped under LED-0002, as a "
                      "table row of its own, not as `Proposals: PRP-0001` on its parent's line (A5) (REPORT.md, misfit 5).",
    ("learn", True): A4 + "LEARN prints the line of LED-0002 at the end of the group, and prints PRP-0001, a proposed item grouped under LED-0002, as a "
                     "table row of its own, not as `Proposals: PRP-0001` on its parent's line (A5) (REPORT.md, misfit 5).",
}


def _checker_test(token, with_inputs):
    def test(self):
        labels = [k for k in self.d if k.split("-")[0] == token]
        for label in labels:
            with self.subTest(label):
                mine, theirs = self.judge(label, with_inputs)
                self.assertEqual(mine[0], [], "phasedoc.check")
                self.assertEqual(theirs[0], [], "lint")
                self.assertEqual([n for n in mine[1] + theirs[1] if SCREEN_NOTE not in n], [])        # the length is only reported
    word = "with_their_inputs" if with_inputs else "alone"
    test.__name__ = f"test_the_{token}_documents_pass_both_checkers_{word}"
    test.__doc__ = f"Every {token} document of the walk, judged by phasedoc.check and hublib.lint {'with the inputs it was made from' if with_inputs else 'from the file alone'}."
    reason = KNOWN.get((token, with_inputs))
    if reason:
        test.__doc__ += "\n\nEXPECTED FAILURE: " + reason
        test = unittest.expectedFailure(test)
    return test.__name__, test


for _token in ("s2t", "goals", "plans", "eval", "learn"):
    for _with in (False, True):
        _name, _test = _checker_test(_token, _with)
        setattr(Loop, _name, _test)


if __name__ == "__main__":
    unittest.main()

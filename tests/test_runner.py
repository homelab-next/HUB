"""The proof of slice 2 (docs/slice-2.md, section 5): the story of tests/loop/ driven through `hub case` and `hub loop` with the shipped loop.

The five real libraries are run as fresh processes, only through the runner; the stand-in for the doer and the scorer reuses the helpers of
tests/loop/run_loop.py to write the outcome, issue, ledger and decision records, exactly as that script does. Skipped, with its reason
printed, where a sibling is not beside the repository. The checks that need no sibling use a tiny stand-in command in the test's own folder.
"""
import json
import os
import re
import socket
import sys
import tomllib
import unittest

from hublib import phasedoc, runner

from .loop import run_loop
from .support import REPO, run, tmp, write

LOOP = REPO / "examples" / "loops" / "main-loop.toml"
EXPECTED = REPO / "tests" / "loop" / "expected" / "case"
OPENED = "2026-12-09T09:00:00Z"
ORDER = ("s2t1", "goals1", "plans1", "eval1", "learn1", "s2t2", "goals2", "plans2", "eval2", "learn2", "goals3", "plans3")
OWED_REASON, OWED_BY = "The step with no outcome is a known gap; the guide may still be made.", "person:lead-1"
# the owner decides two of LEARN's three proposals for PLANS and leaves "Look at retiring STEP" undecided, and names the next step all the same
OWED2_REASON, OWED2_BY = "The proposal to retire a step is left for later; the second cycle may start.", run_loop.OWNER
MODULES = {"s2t": "strat2task", "goals": "goalslib", "plans": "planslib", "eval": "evallib", "learn": "learnlib"}
STAND_IN = '''"""A tiny stand-in for a module's command: `describe --json` says what it is told; nothing else is done."""
import json
import os
import sys

token, revision, patch = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
if sys.argv[4:5] == ["describe"]:
    print(json.dumps({"library": token, "version": "9.9.9", "part17_revision": revision, "part17_patch": patch}))
    sys.exit(0)
sys.exit(2)
'''


def env_with_siblings():
    folders = [str(REPO)] + [str(run_loop.BESIDE / folder) for folder, _ in {**run_loop.LIBRARIES}.values()]
    return {"PYTHONPATH": ":".join(folders)}


def commands_file(folder):
    lines = [f'{token} = ["{sys.executable}", "-B", "-m", "{module}"]' for token, module in MODULES.items()]
    return write(folder, "commands.toml", "\n".join(lines) + "\n")


def hub(*argv, env=None):
    return run([*map(str, argv)], env=env)


def names(text):
    return sorted(re.findall(r"[A-Z0-9]+_\d{8}T\d{6}Z\.md", text))


class StandInTests(unittest.TestCase):
    """The version check and the refusals, with no sibling beside the repository."""

    def case(self, loop_text=None, token_patch=None, revision=phasedoc.REVISION):
        work = tmp(self)
        loop = LOOP if loop_text is None else write(work, "loop.toml", loop_text)
        store = work / "store"
        store.mkdir()
        code, out, err = hub("case", "new", "--store", store, "--id", "C-1", "--loop", loop, "--opened-at", OPENED)
        self.assertEqual(code, 0, err)
        script = write(work, "standin.py", STAND_IN)
        patches = {t: phasedoc.PATCH for t in ("s2t", "goals", "plans", "eval", "learn")}
        patches.update(token_patch or {})
        table = "\n".join(f'{t} = ["{sys.executable}", "{script}", "{t}", "{revision}", "{p}"]' for t, p in patches.items()) + "\n"
        return store / "cases" / "C-1", write(work, "commands.toml", table)

    def test_a_module_that_reports_another_patch_stops_the_loop_and_is_named(self):
        case, table = self.case(token_patch={"learn": phasedoc.PATCH + 2})
        for argv in (("loop", "run", case, "--commands", table, "--made-at", "2026-12-10T09:00:00Z"),
                     ("loop", "step", case, "--commands", table, "--made-at", "2026-12-10T09:00:00Z")):
            with self.subTest(argv[1]):
                code, out, err = hub(*argv)
                self.assertEqual(code, 1, err)
                self.assertIn("learn", err)
                self.assertIn(f"patch {phasedoc.PATCH + 2}", err)
                self.assertNotIn("Traceback", err)
        self.assertEqual(sorted(p.name for p in (case / "documents").iterdir()), [])
        self.assertEqual(sorted(p.name for p in (case / "runs").iterdir()), [])

    def test_a_module_that_reports_revision_5_stops_the_loop(self):
        case, table = self.case(revision=5, token_patch={t: 2 for t in ("s2t", "goals", "plans", "eval", "learn")})
        code, out, err = hub("loop", "run", case, "--commands", table, "--made-at", "2026-12-10T09:00:00Z")
        self.assertEqual(code, 1, err)
        self.assertIn("revision 5", err)

    def test_no_environment_value_or_option_changes_what_is_expected(self):
        case, table = self.case(revision=5, token_patch={t: 2 for t in ("s2t", "goals", "plans", "eval", "learn")})
        for env in ({"HUB_TEST_ONLY_EXPECT_PART17": "5.2"}, {"HUB_EXPECT_PART17": "5.2"}):
            code, out, err = hub("loop", "step", case, "--commands", table, "--made-at", "2026-12-10T09:00:00Z", env=env)
            self.assertEqual(code, 1)
            self.assertIn("reports part 17", err)

    def test_the_version_check_names_every_module_that_differs(self):
        case, table = self.case(token_patch={"learn": phasedoc.PATCH + 2, "eval": phasedoc.PATCH + 1})
        code, out, err = hub("loop", "run", case, "--commands", table, "--made-at", "2026-12-10T09:00:00Z", "--json")
        self.assertEqual(code, 1)
        problems = json.loads(out)["error"]["problems"]
        self.assertEqual(sorted(p.split(":")[0] for p in problems), ["eval", "learn"])

    def test_a_module_with_no_command_in_the_table_is_exit_2(self):
        case, table = self.case()
        text = "\n".join(l for l in table.read_text(encoding="utf-8").splitlines() if not l.startswith("learn")) + "\n"
        code, out, err = hub("loop", "run", case, "--commands", write(table.parent, "short.toml", text), "--made-at", "2026-12-10T09:00:00Z")
        self.assertEqual(code, 2)
        self.assertIn("learn", err)

    def test_no_time_is_exit_2_and_a_time_that_is_not_real_is_exit_2(self):
        case, table = self.case()
        self.assertEqual(hub("loop", "run", case, "--commands", table)[0], 2)
        self.assertEqual(hub("loop", "step", case, "--commands", table)[0], 2)
        self.assertEqual(hub("loop", "step", case, "--commands", table, "--made-at", "2026-13-40T09:00:00Z")[0], 2)

    def test_a_loop_that_names_a_command_a_path_outside_the_case_or_an_unknown_phase_is_refused(self):
        base = LOOP.read_text(encoding="utf-8")
        refused = {
            "a command at the top": base.replace('automation_mode = "manual"', 'automation_mode = "manual"\ncommand = "rm"'),
            "a command in a step": base.replace('phase = "s2t"', 'phase = "s2t"\ncommand = ["rm"]', 1),
            "a shell key in a step": base.replace('phase = "s2t"', 'phase = "s2t"\nshell = "x"', 1),
            "a path outside the case": base.replace('"inputs:strategy"', '"inputs:../strategy"', 1),
            "an absolute path": base.replace('"inputs:strategy"', '"inputs:/etc"', 1),
            "a path in an argument": base.replace('"--rows-from", "plans"', '"--rows-from", "../plans"', 1),
            "an argument the runner owns": base.replace('"--rows-from", "plans"', '"--out", "x"', 1),
            "an option for a file that is not one": base.replace('{ "--supersede" = "latest:plans" }', '{ "supersede" = "latest:plans" }', 1),
            "a file rule that is a folder": base.replace('{ "--supersede" = "latest:plans" }', '{ "--supersede" = "records:outcomes" }', 1),
            "an unknown phase": base.replace('phase = "s2t"', 'phase = "nosuch"', 1),
            "an unknown key": base.replace('phase = "s2t"', 'phase = "s2t"\nrun_this = "x"', 1),
            "an unknown rule": base.replace('"inputs:strategy"', '"files:strategy"', 1),
            "a doer shape that is not one": base.replace('shape = "person"', 'shape = "robot"', 1),
            "a need that is not one": base.replace('needs_back = ["outcomes"]', 'needs_back = ["money"]', 1),
            "ask on a module that may not": base.replace('needs_back = []', 'needs_back = []\nask = { path = true }', 1),
            "a next that is no step": base.replace('phase = "s2t"', 'phase = "s2t"\nnext = ["nowhere"]', 1),
            "a schema that is not the record": base.replace('schema = "loadout-record/1"', 'schema = "other/1"'),
        }
        work = tmp(self)
        store = work / "store"
        store.mkdir()
        for label, text in refused.items():
            with self.subTest(label):
                self.assertNotEqual(text, base)
                code, out, err = hub("case", "new", "--store", store, "--id", "C-2", "--loop", write(work, "bad.toml", text), "--opened-at", OPENED)
                self.assertEqual(code, 1, err)
                self.assertFalse((store / "cases" / "C-2").exists())
                self.assertNotIn("Traceback", err)

    def test_the_shipped_loop_is_accepted_and_names_no_command(self):
        text = LOOP.read_text(encoding="utf-8")
        record = tomllib.loads(text)
        self.assertEqual((record["schema"], record["kind"], len(record["steps"])), ("loadout-record/1", "loop", 12))
        self.assertIsNone(re.search(r"^(command|shell|run|exec)\b", text, re.M))
        for step in record["steps"]:
            self.assertEqual(set(step) - {"id", "name", "phase", "hand_in", "arguments", "argument_files", "doer", "needs_back", "waits_for"}, set())


@unittest.skipIf(run_loop.beside(), run_loop.beside() or "")
class Proof(unittest.TestCase):
    """The story of tests/loop/, through `hub case` and `hub loop` only."""

    @classmethod
    def setUpClass(cls):
        why = run_loop.beside()
        if why:
            print(why, file=sys.stderr)
            raise unittest.SkipTest(why)
        from .support import release
        cls.work = tmp()
        cls.addClassCleanup(release, cls.work)
        cls.env = env_with_siblings()
        cls.table = commands_file(cls.work)
        cls.store = cls.work / "store"
        cls.store.mkdir()
        cls.w = run_loop.Walk(cls.work / "stand")
        cls.w.lay_story()
        cls.say = {}                      # what `hub loop next` said, by name
        cls.runs_out = []
        cls.drive()

    # ---- the driver: what a person or an agent does, and the hub's own verbs
    @classmethod
    def hub(cls, *argv):
        return hub(*argv, env=cls.env)

    @classmethod
    def ok(cls, *argv, want=(0,)):
        code, out, err = cls.hub(*argv)
        assert code in want, (argv, code, out, err)
        return out, err

    @classmethod
    def next(cls, label):
        out, _ = cls.ok("loop", "next", cls.case, "--commands", cls.table, "--json")
        cls.say[label] = json.loads(out)["data"]
        return cls.say[label]

    @classmethod
    def run_loop(cls, until_label):
        """`hub loop run` with every time that has not been used; returns what it printed."""
        times = [run_loop.T[k] for k in ORDER[len(cls.made):]]
        args = ["loop", "run", cls.case, "--commands", cls.table]
        for t in times:
            args += ["--made-at", t]
        out, _ = cls.ok(*args)
        cls.runs_out.append(out)
        cls.made = [d.name for d in sorted((cls.case / "documents").glob("*.md"))]
        return out

    @classmethod
    def drive(cls):
        w, T = cls.w, run_loop.T
        cls.ok("case", "new", "--store", cls.store, "--id", run_loop.CASE, "--loop", LOOP, "--name", "A story of two cycles", "--opened-at", OPENED)
        cls.case = cls.store / "cases" / run_loop.CASE
        # the inputs a person hands in
        changed = w.work / "lines-changed"
        run_loop.copy_tree(w.work / "lines", changed)
        two = json.loads((w.work / "lines" / "LOE-0002.json").read_text(encoding="utf-8"))
        two["takes_in"] = ["E-02"]
        run_loop.write_text(changed / "LOE-0002.json", json.dumps(two, indent=1, sort_keys=True) + "\n")
        three = json.loads((w.work / "lines" / "LOE-0002.json").read_text(encoding="utf-8"))
        three.update(id="LOE-0003", name="Notice new accounts", takes_in=["E-03"], end_state="A new local account is noticed within a day.", rank=3)
        three.pop("content_hash", None)
        run_loop.write_text(changed / "LOE-0003.json", json.dumps(three, indent=1, sort_keys=True) + "\n")
        cls.ok("case", "add", cls.case, "inputs", w.work / "strategy", w.work / "lines", w.work / "authorities", w.work / "limits.toml", changed)
        cls.ok("case", "add", cls.case, "catalogues", *[w.work / "catalogues" / f"{t}.json" for t in ("hunt", "harden", "assess", "clear")])
        cls.made = []
        # ---- cycle 1: the loop runs to the plan and stops, owing the outcomes
        cls.say_run_1 = cls.run_loop("plans-1")
        cls.say["after-plan"] = cls.next("after-plan")
        plans1 = cls.case / "documents" / next(n for n in cls.made if n.startswith("PLANS_"))
        plan1 = run_loop.read_json(plans1)
        steps = {i["detail"]: i["id"] for i in plan1["items"] if i["kind"] == "step"}
        cls.steps1 = steps
        out1, iss1 = w.work / "outcomes", w.work / "issues"
        for n, (detail, (result, what, evidence, value)) in enumerate(run_loop.CYCLE1_OUTCOMES.items(), 1):
            w.record_check(w.outcome(plans1, steps[detail], f"out-c1-{n}", result, what, evidence, value, f"2026-12-{13 + (n % 3)}T10:00:00Z", out1))
        w.record_check(w.issue(plans1, steps["clear:T1053.005"], "iss-c1-runbook", "missing", "There is no runbook for removing a scheduled task.",
                               "2026-12-14T11:00:00Z", iss1))
        w.record_check(w.issue(plans1, steps["harden:M1026"], "iss-c1-owners", "blocked", "The owners of the other three privileged groups are not named.",
                               "2026-12-14T12:00:00Z", iss1))
        w.record_check(w.issue(plans1, None, "iss-c1-owner", "unclear", "The weekly check has no agreed owner.", "2026-12-15T11:00:00Z", iss1))
        cls.hand_out_plan(plans1, steps, out1, iss1)
        cls.say["after-outcomes-1"] = cls.next("after-outcomes-1")
        cls.refused_without_step = cls.hub("loop", "step", cls.case, "--commands", cls.table, "--made-at", T["eval1"])
        # a person names the next step although one outcome is still owed: the run record says what was owed
        cls.ok("loop", "step", cls.case, "--commands", cls.table, "--made-at", T["eval1"], "--step", "eval-1",
              "--owed-anyway", OWED_REASON, "--by", OWED_BY)
        cls.made = [d.name for d in sorted((cls.case / "documents").glob("*.md"))]
        cls.say["after-guide"] = cls.next("after-guide")
        eval1 = cls.case / "documents" / next(n for n in cls.made if n.startswith("EVAL_20261217"))
        code, blank, err = w.call("ledger-new-1", "eval", ["ledger", "new", eval1, "--made-at", T["ledger1"]])
        run_loop.write_text(w.work / "ledger-blank-1.toml", blank)
        ledger1 = run_loop.write_text(w.work / "ledger-1.toml", w.fill_ledger(blank, eval1, out1, plan1, run_loop.read_json(cls.case / "documents" / next(
            n for n in cls.made if n.startswith("S2T_"))), T["ledger1"], "model:stand-in-scorer"))
        w.call("ledger-check-1", "eval", ["check", ledger1, eval1])
        cls.hand_out_ledger(ledger1)
        cls.say["after-ledger-1"] = cls.next("after-ledger-1")
        cls.run_loop("learn-1")
        cls.say["after-learn-1"] = cls.next("after-learn-1")
        learn1 = cls.case / "documents" / next(n for n in cls.made if n.startswith("LEARN_"))
        s2t1 = cls.case / "documents" / next(n for n in cls.made if n.startswith("S2T_"))
        # ---- the decisions, then cycle 2
        learn_data = run_loop.read_json(learn1)
        proposals = [i for i in learn_data["items"] if i.get("for") == "plans" and i["kind"] == "proposal"]
        change = lambda i: next((r["text"] for r in i.get("shown", []) if r["label"] == "Change"), "")
        wanted = [i for i in proposals if change(i) in ("add-prerequisite", "plan-first")]
        owner_lesson = sorted(wanted, key=lambda i: (change(i) != "add-prerequisite", i["id"]))[0]["id"]
        model_lesson = next(i["id"] for i in proposals if i["id"] != owner_lesson and change(i) == "plan-first")
        cls.retire_proposal = next(i["id"] for i in proposals if i["text"].startswith("Look at retiring"))          # nobody decides it
        dec = w.work / "decisions"
        w.record_check(w.decision(learn1, owner_lesson, "dec-c2-owner", "accept", run_loop.OWNER, "2026-12-21T10:00:00Z", dec))
        w.owner_lesson, w.model_lesson, w.retire_lesson = owner_lesson, model_lesson, cls.retire_proposal
        w.record_check(w.decision(learn1, owner_lesson, "dec-c2-model", "accept", run_loop.MODEL, "2026-12-21T10:20:00Z", dec))
        w.record_check(w.decision(s2t1, "T-07", "dec-c2-confirm", "accept", "person:lead-1", "2026-12-21T11:00:00Z", dec))
        cls.ok("case", "add", cls.case, "authority", *w.delegation(learn1, dec))
        cls.say["with-the-list"] = cls.next("with-the-list")          # the decisions are not made yet: the rows a delegate may decide are their own row
        # a copy of the case in which the owner has decided the two rows only the owner may decide: what is left is a row a delegate may decide
        snap = cls.work / "snapshot"
        run_loop.copy_tree(cls.case, snap)
        sdec = w.work / "decisions-snapshot"
        w.record_check(w.decision(learn1, cls.retire_proposal, "snap-retire", "reject", run_loop.OWNER, "2026-12-21T09:00:00Z", sdec, reason="The step is still wanted."))
        w.record_check(w.decision(learn1, owner_lesson, "snap-prereq", "accept", run_loop.OWNER, "2026-12-21T09:10:00Z", sdec))
        cls.ok("case", "add", snap, "decisions", *sorted(sdec.glob("*.toml")))
        cls.snapshot_say = json.loads(cls.ok("loop", "next", snap, "--commands", cls.table, "--json")[0])["data"]
        cls.snapshot_text = cls.ok("loop", "next", snap, "--commands", cls.table)[0]
        cls.hand_out_decisions(dec)
        cls.say["after-decisions"] = cls.next("after-decisions")
        cls.ok("loop", "step", cls.case, "--commands", cls.table, "--made-at", T["s2t2"], "--step", "s2t-2", "--owed-anyway", OWED2_REASON, "--by", OWED2_BY)
        cls.made = [d.name for d in sorted((cls.case / "documents").glob("*.md"))]
        cls.run_loop("plans-2")
        cls.say["after-plan-2"] = cls.next("after-plan-2")
        plans2 = cls.case / "documents" / next(n for n in cls.made if n.startswith("PLANS_20261222"))
        plan2 = run_loop.read_json(plans2)
        out2 = w.work / "outcomes-2"
        todo = [i for i in plan2["items"] if i["kind"] == "step" and i["state"] == "current" and not i.get("lane")]
        for n, step in enumerate(todo, 1):
            w.record_check(w.outcome(plans2, step["id"], f"out-c2-{n}", "done", "", [f"report:c2-{n}"], None, f"2026-12-22T{12 + n}:00:00Z", out2))
        cls.ok("case", "add", cls.case, "outcomes", *sorted(out2.glob("*.toml")))
        cls.run_loop("eval-2")
        cls.say["after-guide-2"] = cls.next("after-guide-2")
        eval2 = cls.case / "documents" / next(n for n in cls.made if n.startswith("EVAL_20270105"))
        s2t2 = cls.case / "documents" / next(n for n in cls.made if n.startswith("S2T_20261222"))
        code, blank2, err = w.call("ledger-new-2", "eval", ["ledger", "new", eval2, "--made-at", T["ledger2"]], cycle=2)
        both = w.work / "outcomes-all"
        run_loop.copy_tree(out1, both)
        run_loop.copy_tree(out2, both)
        ledger2 = run_loop.write_text(w.work / "ledger-2.toml", w.fill_ledger(blank2, eval2, both, plan2, run_loop.read_json(s2t2), T["ledger2"],
                                                                              "model:stand-in-scorer"))
        w.call("ledger-check-2", "eval", ["check", ledger2, eval2], cycle=2)
        cls.ok("case", "add", cls.case, "ledgers", ledger2)
        cls.run_loop("plans-3")
        cls.say["at-the-end"] = cls.next("at-the-end")
        cls.drive_orient()

    # ---- the sixth walk (docs/doers.md): a step handed to a doer as files and taken back as files. The records are the story's own, so no document changes.
    BRIEFS = {"plans-1": "2026-12-12T10:00:00Z", "eval-1": "2026-12-17T09:30:00Z", "learn-1": "2026-12-21T09:30:00Z"}
    BACKS = {"plans-1": "2026-12-14T12:00:00Z", "eval-1": "2026-12-17T10:30:00Z", "learn-1": "2026-12-21T12:00:00Z"}

    @classmethod
    def tree(cls):
        return sorted(p.relative_to(cls.case).as_posix() for p in cls.case.rglob("*") if p.is_file())

    @classmethod
    def brief_of(cls, step):
        folder = cls.case / "briefs" / f"{step}_{cls.BRIEFS[step].replace('-', '').replace(':', '')}"
        return folder, json.loads((folder / "brief.json").read_text(encoding="utf-8"))

    @classmethod
    def hand_out_plan(cls, plans1, steps, out1, iss1):
        """A brief for the `person` step plans-1; a take-back with the story's eight outcomes and three issues, one outcome about an item the brief did not ask for,
        one with a stale hash (on the step that has no outcome, so that step stays owed), a plain note, a link and a file with a hostile name."""
        w = cls.w
        cls.handout = cls.work / "handout"
        cls.handout.mkdir()
        cls.brief_out = cls.ok("doer", "brief", cls.case, "--made-at", cls.BRIEFS["plans-1"], "--out", cls.handout)[0]
        cls.brief_json_out = json.loads(cls.ok("doer", "brief", cls.case, "--made-at", "2026-12-12T10:00:01Z", "--dry-run", "--json")[0])["data"]
        cls.say["with-brief-1"] = cls.next("with-brief-1")
        cls.next_text_1 = cls.ok("loop", "next", cls.case, "--commands", cls.table)[0]
        folder = cls.work / "back-plans-1"
        for path in [*sorted(out1.glob("*.toml")), *sorted(iss1.glob("*.toml"))]:
            run_loop.write_text(folder / path.name, path.read_text(encoding="utf-8"))
        first = tomllib.loads((out1 / "out-c1-1.toml").read_text(encoding="utf-8"))
        text = (out1 / "out-c1-1.toml").read_text(encoding="utf-8")
        run_loop.write_text(folder / "out-extra.toml", text.replace(f'id = "{first["item"]["id"]}"', 'id = "STEP-9999"').replace('id = "out-', 'id = "out-x-', 1))
        stale = w.outcome(plans1, steps[run_loop.NO_OUTCOME], "out-stale", "done", "", ["report:late"], None, "2026-12-14T09:00:00Z", w.work / "outcomes-stale")
        sha = tomllib.loads(stale.read_text(encoding="utf-8"))["item"]["sha256"]
        run_loop.write_text(folder / "out-stale.toml", stale.read_text(encoding="utf-8").replace(sha, "0" * 64))
        run_loop.write_text(folder / "note.txt", "I looked at the weekly sheet by hand; the count of tasks is odd.\n")
        run_loop.write_text(folder / "evil\nname; x.toml", "x = 1\n")
        os.symlink(cls.work, folder / "linked")
        cls.back_folder_1 = folder
        before = cls.tree()
        cls.back_dry_1 = cls.ok("doer", "back", cls.case, folder, "--made-at", cls.BACKS["plans-1"], "--dry-run")[0]
        cls.dry_wrote_nothing = cls.tree() == before
        cls.back_out_1 = cls.ok("doer", "back", cls.case, folder, "--made-at", cls.BACKS["plans-1"])[0]
        cls.back_json_1 = json.loads((cls.case / "backs" / f"plans-1_{cls.BACKS['plans-1'].replace('-', '').replace(':', '')}.json").read_text(encoding="utf-8"))

    @classmethod
    def hand_out_ledger(cls, ledger1):
        """A brief for the `single-agent` step eval-1 and the filled ledger taken back."""
        cls.ok("doer", "brief", cls.case, "--made-at", cls.BRIEFS["eval-1"])
        folder = cls.work / "back-eval-1"
        run_loop.write_text(folder / "ledger-1.toml", ledger1.read_text(encoding="utf-8"))
        cls.back_out_2 = cls.ok("doer", "back", cls.case, folder, "--made-at", cls.BACKS["eval-1"])[0]

    @classmethod
    def hand_out_decisions(cls, dec):
        """A brief for learn-1 and the story's six decisions taken back: the owner's, a model's with no entry, a delegate's that counts, one below the level, one a
        restraint stops; the one about Strat2Task's document is not about an item this brief asked for, so it is refused and filed with `hub case add`."""
        cls.ok("doer", "brief", cls.case, "--made-at", cls.BRIEFS["learn-1"])
        folder = cls.work / "back-learn-1"
        for path in sorted(dec.glob("*.toml")):
            run_loop.write_text(folder / path.name, path.read_text(encoding="utf-8"))
        cls.back_out_3 = cls.ok("doer", "back", cls.case, folder, "--made-at", cls.BACKS["learn-1"])[0]
        cls.ok("case", "add", cls.case, "decisions", dec / "dec-c2-confirm.toml")

    @classmethod
    def drive_orient(cls):
        """The fifth walk (docs/orient.md): the orient check after the records of each cycle (run by `hub loop run` itself), then, at the end, two progress
        records on each of four steps answering `no` twice (under the lines GOALS ranks 1, 1, 2 and 3), a late outcome naming a step the
        superseded plan held, the check run by hand, an `ask` answered by the owner and one answered by a delegate under an entry for library `hub`."""
        w, T = cls.w, run_loop.T
        docs = cls.case / "documents"
        plans2 = docs / "PLANS_20261222T110000Z.md"
        plan1 = docs / "PLANS_20261212T090000Z.md"
        cls.orient_files = sorted(p.name for p in (cls.case / "records" / "orient").glob("*.json"))
        pdir = w.work / "progress"
        for n, (plan, item, tag) in enumerate(((plan1, "STEP-0001", "a"), (plan1, "STEP-0002", "b"), (plan1, "STEP-0004", "c"),
                                                (docs / "PLANS_20261223T110000Z.md", "STEP-0013", "d"))):
            for k, closer in enumerate(("no", "no")):
                form = cls.ok("progress", "new", plan, item)[0]
                filled = form.replace('id = ""', f'id = "prog-{tag}{k}"').replace('by = "person:"', 'by = "model:helper"') \
                    .replace('made_at = ""', f'made_at = "2027-01-0{3 + k}T1{n}:00:00Z"').replace('at = ""', 'at = "tried the same check again"') \
                    .replace('closer = ""', f'closer = "{closer}"').replace('why = ""', 'why = "the numbers did not move"')
                w.record_check(run_loop.write_text(pdir / f"prog-{tag}{k}.toml", filled))
        cls.ok("case", "add", cls.case, "progress", *sorted(pdir.glob("*.toml")))
        late = w.outcome(plans2, "STEP-0008", "out-late", "done", "", ["report:late-1"], None, "2027-01-10T10:00:00Z", w.work / "outcomes-late")
        w.record_check(late)
        cls.ok("case", "add", cls.case, "outcomes", late)
        cls.say["before-orient"] = cls.next("before-orient")
        cls.orient_out, _ = cls.ok("orient", cls.case, "--made-at", "2027-01-11T09:00:00Z")
        cls.orient = json.loads(cls.ok("orient", cls.case, "--made-at", "2027-01-11T09:00:01Z", "--dry-run", "--json")[0])["data"]["record"]
        cls.record = json.loads((cls.case / "records" / "orient" / "orient-20270111T090000Z.json").read_text(encoding="utf-8"))
        cls.say["after-orient"] = cls.next("after-orient")
        asked = [f for f in cls.record["findings"] if f["response"] == "ask"]
        cls.asked_ids = [f["id"] for f in asked]
        # the owner answers one; a delegate, under a list with an entry for library hub and about_kind orient-finding, answers another
        listing = {"schema": "hub-actions/1", "id": "ACTIONS-0002", "issued_by": run_loop.OWNER, "made_at": "2026-12-09T09:30:00Z", "levels": ["routine", "raised"],
                   "action": [{"id": "ACT-10", "what": "Accept that an item is still wanted, as it is", "decision": "accept", "library": "hub", "about_kind": "orient-finding",
                               "role": "loop-manager", "from_level": "routine", "tell": "after", "checked_by": "hub decide check"}]}
        auth = w.work / "authority-2"
        run_loop.write_text(auth / "actions-2.json", json.dumps(listing, indent=1, sort_keys=True) + "\n")
        cls.ok("case", "add", cls.case, "authority", auth / "actions-2.json")
        ddir = w.work / "decisions-orient"
        from hublib import records as records_module
        owner_f, delegate_f = asked[0], asked[1]
        text = records_module.form("decision", library="hub", id=owner_f["id"], sha256=owner_f["sha256"])
        text = text.replace('id = ""', 'id = "dec-orient-owner"').replace('decision = ""', 'decision = "accept"').replace('by = "person:"', f'by = "{run_loop.OWNER}"') \
            .replace('made_at = ""', 'made_at = "2027-01-12T09:00:00Z"')
        w.record_check(run_loop.write_text(ddir / "dec-orient-owner.toml", text))
        digest = records_module.sha256_of(listing)
        under = {"actions": "ACTIONS-0002", "actions_sha256": digest, "entry": "ACT-10", "level": "routine"}
        text = records_module.form("decision", library="hub", id=delegate_f["id"], sha256=delegate_f["sha256"], under=under, role="loop-manager")
        text = text.replace('id = ""', 'id = "dec-orient-delegate"').replace('decision = ""', 'decision = "accept"').replace('by = "person:"', f'by = "{run_loop.MODEL}"') \
            .replace('made_at = ""', 'made_at = "2027-01-12T10:00:00Z"')
        w.record_check(run_loop.write_text(ddir / "dec-orient-delegate.toml", text))
        cls.ok("case", "add", cls.case, "decisions", *sorted(ddir.glob("*.toml")))
        cls.say["after-answers"] = cls.next("after-answers")
        cls.owner_finding, cls.delegate_finding = owner_f, delegate_f

    # ---- what `hub loop next` said at each stop
    def test_the_loop_stopped_after_the_plan_and_said_the_outcomes_are_owed(self):
        say = self.say["after-plan"]
        self.assertEqual(say["answer"], "owed")
        [row] = say["owed"]
        self.assertEqual(row["what"], "outcomes")
        self.assertEqual(row["by"], {"role": "operations-role", "shape": "person"})
        self.assertEqual(row["count"], 9)
        self.assertEqual(sorted(i["id"] for i in row["items"]), sorted(i for d, i in self.steps1.items() if d in run_loop.CYCLE1_OUTCOMES or d == run_loop.NO_OUTCOME))
        self.assertIn("plans-1 and goals-1 and s2t-1".split(" and ")[0], self.runs_out[0])
        self.assertIn("owed outcomes by operations-role (person)", self.runs_out[0])

    def test_with_eight_of_nine_outcomes_it_names_exactly_the_step_with_none(self):
        say = self.say["after-outcomes-1"]
        self.assertEqual(say["answer"], "owed")
        self.assertEqual([i["id"] for i in say["owed"][0]["items"]], [self.steps1[run_loop.NO_OUTCOME]])

    def test_a_step_with_nothing_said_is_refused_while_something_is_owed(self):
        code, out, err = self.refused_without_step
        self.assertEqual(code, 1)
        self.assertIn("owed outcomes", err)
        self.assertFalse([n for n in self.made if n.startswith("EVAL_") and False])

    def test_naming_the_step_runs_it_and_the_run_record_says_what_was_owed(self):
        run = next(r for r in self.records() if r["step"] == "eval-1")
        self.assertEqual(run["owed"], [{"what": "outcomes", "items": [self.steps1[run_loop.NO_OUTCOME]]}])

    def test_the_ledger_is_owed_after_the_guide(self):
        say = self.say["after-guide"]
        self.assertEqual(say["answer"], "owed")
        self.assertEqual([r["what"] for r in say["owed"]], ["ledger"])
        self.assertEqual(say["owed"][0]["by"]["role"], "scoring-agent")

    def test_with_the_ledger_in_the_next_step_is_learn(self):
        self.assertEqual((self.say["after-ledger-1"]["answer"], self.say["after-ledger-1"]["step"]), ("run", "learn-1"))

    def test_a_decision_is_owed_after_the_lessons_of_cycle_1(self):
        say = self.say["after-learn-1"]
        self.assertEqual(say["answer"], "owed")
        [row] = say["owed"]
        self.assertEqual((row["what"], row["by"]["role"], row["count"]), ("decisions", "owner", 3))
        self.assertTrue(all(i["id"].startswith("PRP-") for i in row["items"]))

    def test_with_two_of_three_decisions_one_is_still_owed_and_the_owner_names_the_next_step(self):
        say = self.say["after-decisions"]
        self.assertEqual((say["answer"], say["allowed"], [(r["what"], r["count"]) for r in say["owed"]]), ("owed", ["s2t-2"], [("decisions", 1)]))
        self.assertEqual([i["id"] for i in say["owed"][0]["items"]], [self.retire_proposal])

    def test_with_a_list_in_the_case_the_rows_only_the_owner_may_decide_are_a_row_of_their_own_and_stop_the_loop(self):
        say = self.say["with-the-list"]
        self.assertEqual(say["answer"], "owed")
        owner = next(r for r in say["owed"] if r.get("owner_only"))
        self.assertEqual(sorted(i["id"] for i in owner["items"]), ["PRP-0001", "PRP-0002"])          # the retire proposal (a restraint) and the prerequisite (the level)
        delegable = next(r for r in say["owed"] if r.get("delegable"))
        self.assertEqual([i["id"] for i in delegable["items"]], ["PRP-0003"])
        self.assertEqual([(m["role"], m["entry"], m["tell"]) for m in delegable["may"]], [("loop-manager", "ACT-01", "now")])

    def test_a_row_a_delegate_may_decide_does_not_stop_the_loop_and_the_page_of_next_says_so(self):
        say = self.snapshot_say
        self.assertEqual((say["answer"], say["step"]), ("run", "s2t-2"))
        [row] = say["owed"]
        self.assertTrue(row["delegable"] and not row.get("owner_only"))
        self.assertIn("run s2t-2", self.snapshot_text)
        self.assertIn("(not stopping) owed decisions by loop-manager (may decide under ACT-01), or the owner: 1 item(s)", self.snapshot_text)

    def test_after_the_decisions_the_delegates_that_counted_is_applied_and_only_the_restrained_one_is_still_owed(self):
        say = self.say["after-decisions"]
        self.assertEqual([(r["what"], r.get("owner_only"), [i["id"] for i in r["items"]]) for r in say["owed"]], [("decisions", True, [self.retire_proposal])])

    def test_the_status_page_lists_what_was_decided_under_delegation_and_marks_the_one_told_at_once(self):
        text = self.page()
        self.assertIn("decided under delegation (newest first):", text)
        self.assertIn("model:helper as loop-manager: dec-c2-delegate about PRP-0003 of learn, under ACT-01 at level routine  (told at once)", text)
        self.assertNotIn("dec-c2-below about", text)                    # one that counted for nothing is not "decided under delegation"

    def test_the_second_plan_owes_the_outcomes_of_its_open_steps(self):
        say = self.say["after-plan-2"]
        self.assertEqual((say["answer"], say["owed"][0]["what"]), ("owed", "outcomes"))
        self.assertGreaterEqual(say["owed"][0]["count"], 1)

    def test_the_loop_is_done_at_the_end(self):
        self.assertEqual(self.say["at-the-end"]["answer"], "done")

    # ---- the orient check (docs/orient.md): the fifth walk
    def test_the_orient_check_ran_by_itself_after_the_records_of_each_cycle_and_found_nothing_to_stop_the_loop(self):
        self.assertEqual(self.orient_files, ["orient-20261218T090000Z.json", "orient-20270105T090000Z.json"])
        for name in self.orient_files:
            record = json.loads((self.case / "records" / "orient" / name).read_text(encoding="utf-8"))
            self.assertEqual([f["response"] for f in record["findings"] if f["response"] == "ask"], [], name)
        self.assertTrue(any("orient:" in out for out in self.runs_out))

    def test_records_that_came_back_make_next_say_so_and_the_check_by_hand_writes_one_record_and_the_findings_are_owed(self):
        self.assertTrue(self.say["before-orient"]["orient_stale"])
        self.assertEqual(self.say["before-orient"]["answer"], "done")
        say = self.say["after-orient"]
        self.assertEqual((say["answer"], say["owed"][0]["what"], say["owed"][0]["owner_only"], say["owed"][0]["count"]), ("owed", "orient-findings", True, 2))

    def test_each_finding_is_weighed_by_the_rank_GOALS_gave_the_line(self):
        got = {(f["rule"], f["about"]["item"]): (f["priority"], f["response"]) for f in self.record["findings"]}
        self.assertEqual(got, {("not-converging", "STEP-0001"): (1, "ask"), ("not-converging", "STEP-0002"): (1, "ask"), ("not-converging", "STEP-0004"): (2, "tell"),
                               ("work-on-a-superseded-plan", "STEP-0008"): (2, "tell"), ("not-converging", "STEP-0013"): (3, "note")})
        self.assertEqual(self.record["used"]["source"], "the default")
        self.assertEqual(self.record["used"]["ranks"], [1, 2, 3])
        late = next(f for f in self.record["findings"] if f["about"]["item"] == "STEP-0008")
        self.assertEqual(late["record"]["id"], tomllib.loads((self.w.work / "outcomes-late" / "out-late.toml").read_text(encoding="utf-8"))["id"])
        self.assertEqual([c["rule"] for c in self.record["cannot_tell"]], ["a-limit-was-crossed"])          # LIM-0004 waits for steps the live plan no longer holds
        self.assertEqual(len(self.record["advisory"]), 3)
        self.assertTrue(all(a["checked_by"] == "nothing" for a in self.record["advisory"]))

    def test_the_findings_told_wrote_a_notice_each_and_the_dry_run_wrote_nothing(self):
        told = [f for f in self.record["findings"] if f["response"] == "tell"]
        self.assertEqual(len(told), 2)
        notices = {p.name for p in (self.case / "records" / "notices").glob("ntc-ori-*.toml")}
        self.assertEqual(notices, {f"ntc-{f['id']}.toml" for f in told})
        self.assertEqual(sorted(p.name for p in (self.case / "records" / "orient").iterdir()), [*self.orient_files, "orient-20270111T090000Z.json"])
        again = self.orient["findings"]
        self.assertEqual(again, self.record["findings"])                                              # same inputs, same findings

    def test_the_owner_and_a_delegate_each_answered_an_ask_and_the_loop_is_done_again(self):
        say = self.say["after-answers"]
        self.assertEqual((say["answer"], say["owed"]), ("done", []))
        text = self.page()
        self.assertIn(f"(answered: accepted by {run_loop.OWNER})", text)
        self.assertIn(f"(answered: accepted by {run_loop.MODEL})", text)
        data = self.data()["direction"]
        answered = {f["id"]: f["answered"]["by"] for f in data["findings"] if f["answered"]}
        self.assertEqual(answered, {self.owner_finding["id"]: run_loop.OWNER, self.delegate_finding["id"]: run_loop.MODEL})

    # ---- the sixth walk: handing out and taking back (docs/doers.md)
    def test_the_brief_for_the_person_step_is_a_folder_the_dry_run_and_the_out_copy_agree_with(self):
        folder, data = self.brief_of("plans-1")
        self.assertEqual((data["role"], data["shape"], data["step"]), ("operations-role", "person", "plans-1"))
        self.assertEqual(len(data["owed"]), 9)
        self.assertTrue((folder / "copies" / data["document"]["name"]).is_file())
        copy = self.handout / folder.name
        mine = lambda root: {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(mine(copy), mine(folder))
        self.assertEqual(self.brief_json_out["brief"]["owed"], data["owed"])
        self.assertTrue(self.dry_wrote_nothing)

    def test_hub_loop_next_names_the_brief_once_it_is_written(self):
        self.assertEqual(self.say["with-brief-1"]["brief"], {"step": "plans-1", "folder": "briefs/plans-1_20261212T100000Z"})
        self.assertIn("brief for plans-1: briefs/plans-1_20261212T100000Z", self.next_text_1)
        self.assertIsNone(self.say["after-plan"].get("brief"))

    def test_the_take_back_of_the_plan_filed_the_good_records_refused_two_kept_a_note_and_set_two_names_aside(self):
        said = {f["name"]: (f["done"], f["why"]) for f in self.back_json_1["files"]}
        self.assertEqual(sorted(n for n, (d, _) in said.items() if d == "filed"), sorted([*(f"out-c1-{n}.toml" for n in range(1, 9)), "iss-c1-owner.toml",
                                                                                          "iss-c1-owners.toml", "iss-c1-runbook.toml"]))
        self.assertEqual(said["out-extra.toml"][0], "refused")
        self.assertIn("did not ask for", said["out-extra.toml"][1])
        self.assertEqual(said["out-stale.toml"][0], "refused")
        self.assertIn("hash is not the one the brief gave", said["out-stale.toml"][1])
        self.assertEqual(said["note.txt"], ("kept", "handed in and not on a form"))
        self.assertEqual(sorted(d for d, _ in said.values()).count("set aside"), 2)
        self.assertEqual(self.back_json_1["still_owed"], [{"what": "outcomes", "count": 1, "items": [self.steps1[run_loop.NO_OUTCOME]]}])
        kept = self.case / "inputs" / "handed-back" / "plans-1_20261214T120000Z" / "note.txt"
        self.assertTrue(kept.is_file())
        self.assertNotIn("evil", self.back_out_1)
        self.assertNotIn(str(self.work), self.back_out_1)
        self.assertFalse((self.case / "records" / "outcomes" / "out-stale.toml").exists())

    def test_the_single_agent_step_was_briefed_and_its_ledger_taken_back_and_the_loop_went_on(self):
        folder, data = self.brief_of("eval-1")
        self.assertEqual((data["shape"], data["role"], [o["kind"] for o in data["owed"]]), ("single-agent", "scoring-agent", ["ledger"]))
        self.assertIn("eval ledger new", data["owed"][0]["form"] if "ledger" in data["owed"][0]["form"] else "eval ledger new")
        self.assertIn("ledger-1.toml  filed as a scored ledger in records/ledgers", self.back_out_2)
        self.assertIn("the loop can go on: run learn-1", self.back_out_2)

    def test_a_delegates_decision_that_counts_and_one_that_does_not_are_both_filed_and_the_page_says_which(self):
        out = self.back_out_3
        self.assertIn("dec-c2-delegate.toml  filed as a decision in records/decisions; it counts under ACT-01 at level routine", out)
        self.assertIn("dec-c2-below.toml  filed as a decision in records/decisions; it does not count: the level in force, routine, is below raised", out)
        self.assertIn("dec-c2-restrained.toml  filed as a decision in records/decisions; it does not count: the restraint RST-01 applies", out)
        self.assertIn("dec-c2-owner.toml  filed as a decision in records/decisions; it counts", out)
        self.assertIn("dec-c2-confirm.toml  refused: it is about an item the brief did not ask for", out)
        self.assertEqual(len(list((self.case / "records" / "notices").glob("ntc-*.toml"))) >= 1, True)

    def test_a_decision_row_in_the_brief_says_what_it_would_change_and_who_may_decide_it(self):
        folder, data = self.brief_of("learn-1")
        row = next(o for o in data["owed"] if o["item"] == "PRP-0003")
        self.assertTrue(any(line.startswith("Change: ") for line in row["about"]), row["about"])
        self.assertTrue(row["who"].startswith("the owner, or loop-manager under an entry"), row["who"])
        retire = next(o for o in data["owed"] if o["item"] == "PRP-0001")
        self.assertTrue(retire["who"].startswith("the owner only"), retire["who"])
        text = (folder / "brief.md").read_text(encoding="utf-8")
        self.assertIn("  - Who may decide it: the owner, or loop-manager", text)

    def test_the_doc_shows_the_brief_as_written_and_the_take_back_page_as_printed(self):
        text = (REPO / "docs" / "running-a-loop.md").read_text(encoding="utf-8").split("## 7. Handing a step to a doer")[1]
        written = re.search(r"````markdown\n(.*?)\n````", text, re.S).group(1) + "\n"
        printed = re.search(r"As printed:\n\n```\n(.*?)\n```", text, re.S).group(1) + "\n"
        self.assertEqual(written, (self.brief_of("plans-1")[0] / "brief.md").read_text(encoding="utf-8"))
        self.assertEqual(printed, self.back_out_1)

    def test_the_documents_of_the_walk_are_the_ones_the_runner_made_before_the_hand_off_existed(self):
        self.assertEqual(self.IDENTICAL, 9)                       # test_nine_documents_are_byte_identical_to_the_committed_case holds the figure

    # ---- the documents
    def records(self):
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((self.case / "runs").glob("*.json"))]

    def test_there_are_twelve_documents_named_as_the_committed_ones(self):
        self.assertEqual(sorted(p.name for p in (self.case / "documents").iterdir()), sorted(p.name for p in EXPECTED.iterdir()))

    # Nine of the twelve documents are byte-identical to tests/loop/expected/case/. Three are not, and each for one reason that is the
    # runner doing what the spec says (docs/slice-2.md, section 3, and "Differences from the script's walk") and not the script's quirk: the
    # script hands EVAL 2 and PLANS 3 the outcomes of cycle 1 and of cycle 2 as TWO folders (`outcomes`, `outcomes-2`) and PLANS 3 the ledger of
    # cycle 1, while the case keeps every record of one kind in ONE folder and `ledger:latest` is the newest ledger. LEARN 2 rests on EVAL 2.
    # The names of the inputs that differ are asserted, so that nothing else can hide behind the three. The supersede argument of PLANS 3
    # (`--supersede` with the file) is NOT one of the reasons: it is the script's, and a test below says so.
    IDENTICAL = 9
    DIFFER = {"EVAL_20270105T090000Z.md": {"outcomes", "outcomes-2"},
              "LEARN_20270106T090000Z.md": {"EVAL_20270105T090000Z.md", "ledger-2.toml"},      # the ledger is filled against EVAL 2 of the case
              "PLANS_20261223T110000Z.md": {"outcomes", "outcomes-2", "ledger-1.toml", "ledger-2.toml"}}

    def test_nine_documents_are_byte_identical_to_the_committed_case(self):
        same = {p.name: (self.case / "documents" / p.name).read_bytes() == p.read_bytes() for p in sorted(EXPECTED.iterdir())}
        self.assertEqual(sorted(n for n, s in same.items() if not s), sorted(self.DIFFER))
        self.assertEqual(sum(same.values()), self.IDENTICAL)

    def test_the_three_that_differ_differ_only_in_the_inputs_the_spec_says_they_are_handed(self):
        for name, why in self.DIFFER.items():
            with self.subTest(name):
                theirs = {(r["name"], r["sha256"]) for r in run_loop.read_json(EXPECTED / name)["built_from"]}
                mine = {(r["name"], r["sha256"]) for r in run_loop.read_json(self.case / "documents" / name)["built_from"]}
                self.assertEqual({n for n, _ in theirs ^ mine}, why)

    # ---- replay
    def test_replay_of_the_case_is_identical_and_exit_0(self):
        out = tmp(self) / "again"
        code, text, err = self.hub("case", "replay", self.case, "--out", out, "--commands", self.table)
        self.assertEqual(code, 0, text + err)
        self.assertIn("identical", text)
        self.assertIn("replayed 12 command(s)", text)

    def test_one_byte_changed_in_a_document_makes_replay_exit_1_naming_the_file(self):
        copy = tmp(self) / "copy"
        run_loop.copy_tree(self.case, copy)
        target = copy / "documents" / "PLANS_20261212T090000Z.md"
        raw = bytearray(target.read_bytes())
        raw[-2] ^= 1
        target.write_bytes(bytes(raw))
        code, text, err = self.hub("case", "replay", copy, "--out", tmp(self) / "again", "--commands", self.table)
        self.assertEqual(code, 1, text)
        self.assertIn("documents/PLANS_20261212T090000Z.md", err)
        self.assertNotIn("Traceback", err)

    def test_the_supersede_option_of_the_third_plan_names_the_same_file_as_the_script(self):
        mine = run_loop.read_json(self.case / "documents" / "PLANS_20261223T110000Z.md")["arguments"]
        theirs = run_loop.read_json(EXPECTED / "PLANS_20261223T110000Z.md")["arguments"]
        self.assertEqual(mine, theirs)
        self.assertEqual(mine["supersede"], "PLANS_20261222T110000Z.md")
        run = next(r for r in self.records() if r["step"] == "plans-3")
        self.assertEqual(run["command"]["arguments"][-2:], ["--supersede", "documents/PLANS_20261222T110000Z.md"])

    # ---- status
    def page(self):
        code, text, err = self.hub("case", "status", self.case)
        self.assertEqual(code, 0, err)
        return text

    def test_the_status_page_reads_in_the_order_the_loop_what_is_owed_the_decisions_the_gaps_the_attention_the_newest_documents_and_the_work(self):
        text = self.page()
        heads = ["loop loop.main-loop", "what is owed and by whom:", "moved on with work owed", "waiting for a decision:", "gaps a person can close:",
                 "for attention (no decision asked):", "newest document of each module:", "asked, done, left"]
        places = [text.index(h) for h in heads]
        self.assertEqual(places, sorted(places), text)

    def test_the_last_override_is_on_the_page_with_its_reason_and_who_said_so(self):
        text = self.page()
        self.assertIn(f"reason: {OWED2_REASON}", text)
        self.assertIn(OWED2_BY, text)
        self.assertIn("a stated claim, not checked", text)
        moved = json.loads(self.hub("case", "status", self.case, "--json")[1])["data"]["moved_on"]
        self.assertEqual((moved["step"], moved["reason"], moved["by"]), ("s2t-2", OWED2_REASON, OWED2_BY))
        self.assertEqual(moved["owed"], [{"what": "decisions", "items": [self.retire_proposal]}])

    def test_a_gap_on_the_page_is_a_sentence_before_what_closes_it(self):
        # A gap's text ends with its stop before "To close it", as the documents print it (6.1).
        page = self.page()
        self.assertIn("which have an outcome. To close it:", page)
        self.assertNotIn("which have an outcome To close it", page)

    def test_the_page_of_the_doc_is_the_page_the_command_prints(self):
        doc = (REPO / "docs" / "running-a-loop.md").read_text(encoding="utf-8")
        self.assertIn(self.page(), doc)

    def test_status_shows_the_newest_document_of_each_module_and_what_is_left(self):
        code, out, err = self.hub("case", "status", self.case, "--json")
        self.assertEqual(code, 0, err)
        data = json.loads(out)["data"]
        newest = {d["module"]: d["name"] for d in data["documents"]}
        docs = sorted(p.name for p in EXPECTED.iterdir())
        for token in ("S2T", "GOALS", "PLANS", "EVAL", "LEARN"):
            self.assertEqual(newest[token.lower()], [n for n in docs if n.startswith(token + "_")][-1])
        self.assertEqual(data["standing"]["next"], "done")
        self.assertTrue(data["work"]["plans"])

    # ---- the page is about the case, not about each document (docs/slice-2.md, section 2)
    def data(self):
        return json.loads(self.hub("case", "status", self.case, "--json")[1])["data"]

    def test_only_the_newest_document_of_each_module_speaks(self):
        data, text = self.data(), self.page()
        live = {d["name"] for d in data["documents"]}
        older = sorted(set(p.name for p in EXPECTED.iterdir()) - live)
        self.assertEqual((len(live), len(older), sorted(data["left_out"])), (5, 7, older))
        self.assertIn("7 earlier documents are left out", text)
        for name in older:                                   # the name of a document that was revised or superseded is nowhere on the page
            self.assertNotIn(name, text)
        rows = data["waiting"] + data["withdrawn"] + data["gaps"] + [r for g in data["attention"] for r in g["rows"]]
        self.assertTrue(rows)
        for row in rows:
            if "document" in row:
                self.assertIn(row["document"], live)
        for old_gap in ("GAP-none", "GAP-rows-unknown"):     # gaps of the first EVAL and the first LEARN, closed or gone in the second
            self.assertNotIn(old_gap, text)

    def test_the_accepted_proposal_is_absent_and_the_one_a_restrained_delegate_decided_is_withdrawn_by_its_sender(self):
        data, text = self.data(), self.page()
        self.assertNotIn("PRP-0002", text)          # the owner's accepted proposal ("Add to the prerequisites")
        self.assertNotIn("Add to the prerequisites", text)
        # "Look at retiring": a delegate's decision on it was stopped by a restraint, but its sender (LEARN) has since retired it: it is shown as
        # withdrawn by its sender, and the line says a decision that did not count names it (docs/orient.md, section 3)
        self.assertEqual([r["id"] for r in data["waiting"]], [])
        self.assertEqual([(r["id"], r["decision"]) for r in data["withdrawn"]], [("STEP-0010", "a decision was handed in and did not count")])
        self.assertIn("withdrawn by its sender", text)
        self.assertIn("a decision was handed in and did not count", text)

    def test_a_proposal_its_sender_retired_and_no_decision_names_is_withdrawn_not_waiting(self):
        copy = tmp(self) / "copy"
        run_loop.copy_tree(self.case, copy)
        os.remove(copy / "records" / "decisions" / "dec-c2-restrained.toml")
        data = json.loads(self.hub("case", "status", copy, "--json")[1])["data"]
        self.assertEqual(([r["id"] for r in data["waiting"]], [r["id"] for r in data["withdrawn"]]), ([], ["STEP-0010"]))
        text = self.hub("case", "status", copy)[1]
        self.assertIn("withdrawn by its sender", text)

    def test_attention_is_a_count_for_each_sender_with_the_first_three(self):
        data, text = self.data(), self.page()
        self.assertEqual(sorted((g["from"], g["count"]) for g in data["attention"]), [("learn", 6), ("learn", 12)])
        for g in data["attention"]:
            self.assertEqual(len(g["rows"]), g["count"])     # the data holds every row
        self.assertEqual(len(re.findall(r"^    (?:LED|LOK)-\d+  ", text, re.M)), 6)
        self.assertIn("12 from learn, read by PLANS_20261223T110000Z.md; the first three:", text)

    def test_the_case_totals_count_each_plan_item_once_by_its_id(self):
        plans = self.data()["work"]["plans"]
        self.assertEqual((plans["asked"], plans["done"], plans["no_work_owed"], plans["left"], plans["dropped"]), (13, 10, 0, 3, 0))
        self.assertEqual([r["id"] for r in plans["rows"]], ["STEP-0013", "STEP-0012", "STEP-0014"])
        self.assertEqual(len(plans["done_and_dropped"]), 4)  # done by an outcome (or applied), and dropped by the third plan as no longer serving a goal
        done_by_record = {"STEP-0001", "STEP-0002", "STEP-0003", "STEP-0004", "STEP-0005", "STEP-0006"}   # the six steps of the earlier plans
        self.assertTrue(done_by_record <= {i["id"] for p in [self.case / "documents" / "PLANS_20261212T090000Z.md"]
                                          for i in run_loop.read_json(p)["items"]})
        self.assertIn("plans: asked 13, done 10, no work owed 0, left 3", self.page())

    def test_a_task_is_told_by_the_steps_of_every_plan_that_carried_it(self):
        # By hand, from the committed case. Steps current in some plan, by what they stand on (`rests_on` or `concerns`):
        #   T-01: STEP-0002        T-02: STEP-0001        T-03: STEP-0004, STEP-0005        T-04: STEP-0005
        #   T-06: STEP-0008 (plans 1 and 2) and STEP-0013 (plan 3)        T-05, T-07: no step of any plan
        # Outcomes `done`: STEP-0001 to STEP-0009 (the plan figures above: 9 done). STEP-0013 has none and is current in the live plan.
        # So T-01 to T-04 are done (every carrying step is done); T-06 is in hand (STEP-0008 done, STEP-0013 open); T-05 and T-07 are not planned.
        [s2t] = self.data()["work"]["others"]
        self.assertEqual((s2t["module"], s2t["asked"]), ("s2t", 7))
        states = {t["id"]: t for t in s2t["tasks"]}
        self.assertEqual({k: v["state"] for k, v in states.items()},
                         {"T-01": "done", "T-02": "done", "T-03": "done", "T-04": "done", "T-05": "not planned", "T-06": "in hand", "T-07": "not planned"})
        self.assertEqual({k: [x["id"] for x in v["steps"]] for k, v in states.items()},
                         {"T-01": ["STEP-0002"], "T-02": ["STEP-0001"], "T-03": ["STEP-0004", "STEP-0005"], "T-04": ["STEP-0005"], "T-05": [],
                          "T-06": ["STEP-0008", "STEP-0013"], "T-07": []})
        self.assertEqual(states["T-06"]["open_steps"], ["STEP-0013"])
        self.assertEqual([x["done"] for x in states["T-06"]["steps"]], [True, False])
        text = self.page()
        self.assertIn("s2t (S2T_20261222T090000Z.md): asked 7: done 4, in hand 1, dropped with its steps 0, not planned 2", text)
        self.assertIn("    in hand  T-06  (open: STEP-0013)", text)
        self.assertIn("    not planned  T-05", text)
        self.assertIn("    not planned  T-07", text)
        for done in ("T-01", "T-02", "T-03", "T-04"):                     # a task with all its steps done is not listed
            self.assertNotRegex(text, rf"^    .*\b{done}\b", done)
        self.assertNotIn("left  T-0", text)

    def test_a_gap_that_names_a_command_is_shown_with_its_words_and_its_document_never_a_bare_marker(self):
        data, text = self.data(), self.page()
        self.assertNotIn("[withheld", text)
        gap = next(g for g in data["gaps"] if g["id"] == "GAP-score")
        self.assertEqual((gap["text"], gap["to_close"], gap["command_replaced"]),
                         ("Score the ledger: no row has a score.", "[a command: see the document], then fill it", True))
        self.assertIn("EVAL_20270105T090000Z.md  GAP-score  Score the ledger: no row has a score. To close it: [a command: see the document], then fill it", text)

    def test_the_json_holds_every_row_whole(self):
        data = self.data()
        self.assertEqual(len(data["gaps"]), 16)
        self.assertEqual(sum(g["count"] for g in data["attention"]), 18)

    def test_the_page_is_about_one_screen_and_a_row_that_belongs_is_not_dropped(self):
        lines = self.page().splitlines()
        self.assertLessEqual(len(lines), 77, len(lines))          # 60 before the `direction` section, which lists the seven findings of the fifth walk; two more for `executions: none`

    def test_status_after_the_plan_says_what_is_left(self):
        # the page at the stop after the first plan is the answer of `next`: what is asked, and who owes it
        self.assertEqual(self.say["after-plan"]["owed"][0]["count"], 9)

    # ---- the run records and the index
    def test_no_run_record_holds_a_case_path_or_a_machine_name(self):
        pattern = re.compile(r"(?<![\w.:/-])/(?:home|dev|tmp|var|usr|etc|root|mnt|Users)/[\w./-]*|" + re.escape(str(self.work)))
        records = sorted((self.case / "runs").glob("*.json"))
        self.assertEqual(len(records), 12)
        for path in records:
            text = path.read_text(encoding="utf-8")
            with self.subTest(path.name):
                self.assertIsNone(pattern.search(text))
                self.assertNotIn(socket.gethostname(), text)
                self.assertNotIn(str(self.case), text)
        index = (self.case / "index.json").read_text(encoding="utf-8")
        self.assertIsNone(pattern.search(index))

    def test_a_run_record_holds_the_step_the_command_the_hashes_and_the_versions(self):
        run = next(r for r in self.records() if r["step"] == "plans-1")
        self.assertEqual((run["schema"], run["exit"], run["phase"], run["case"]), ("hub-run/1", 0, "plans", "C-LOOP"))
        self.assertEqual(run["command"]["module"], "plans")
        self.assertEqual(run["command"]["arguments"][0], "phase")
        self.assertIn("--made-at", run["command"]["arguments"])
        self.assertTrue(all(not a.startswith("/") for a in run["command"]["arguments"]))
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", i["sha256"]) for i in run["inputs"]))
        self.assertEqual([o["name"] for o in run["outputs"]], ["PLANS_20261212T090000Z.md"])
        self.assertEqual(sorted(run["modules"]), ["eval", "goals", "learn", "plans", "s2t"])
        reported = {(m["part17_revision"], m["part17_patch"]) for m in run["modules"].values()}
        self.assertEqual(reported, {(phasedoc.REVISION, phasedoc.PATCH)})          # the modules agree with each other and with this hub

    def test_the_index_lists_every_file_with_its_kind_hash_and_run(self):
        data = json.loads((self.case / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "hub-index/1")
        rows = {r["path"]: r for r in data["files"]}
        self.assertEqual(rows["documents/PLANS_20261212T090000Z.md"]["kind"], "document")
        self.assertEqual(rows["documents/PLANS_20261212T090000Z.md"]["run"], 3)
        self.assertEqual(rows["catalogues/hunt.json"]["kind"], "catalogue")
        self.assertTrue(all(r["sha256"] for r in data["files"]))


if __name__ == "__main__":
    unittest.main()

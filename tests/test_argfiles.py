"""A file argument from a rule (docs/slice-2.md, section 3, `argument_files`) and moving on with something owed (section 4, `--owed-anyway`).
An invented module in the test's own folder stands in for a phase module: no sibling is needed."""
import json
import os
import sys
import unittest

from hublib import case as case_module, handin, loop as loop_module
from .support import REPO, inproc, inproc_json, tmp, write
from .test_case import EXAMPLE, OPENED, REFMOD, TIMES, made

HEAD = 'schema = "loadout-record/1"\nkind = "loop"\nid = "loop.t"\n'
# Logs what the module was called with, then calls the reference module without the options it does not know. What `describe` lists for
# the phase verb is the second argument: `-` lists no phase verb, a comma list names the options (without `--`).
WRAPPER = '''import json, subprocess, sys
log, listed, ref, args = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
if args[:1] == ["describe"]:
    said = json.loads(subprocess.run([sys.executable, "-B", ref, "describe", "--json"], capture_output=True).stdout)
    said.update(part17_revision=6, part17_patch=1)
    if listed != "-":
        said["commands"] = [{"name": "phase", "arguments": [x for x in listed.split(",") if x]}]
    print(json.dumps(said))
    sys.exit(0)
if args[:1] == ["phase"]:
    with open(log, "a") as handle:
        handle.write(json.dumps(args) + "\\n")
    kept, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in ("--supersede", "--incorporate"):
            skip = True
        else:
            kept.append(a)
    args = kept
sys.exit(subprocess.run([sys.executable, "-B", ref, *args]).returncode)
'''
THREE = HEAD + '''
[[steps]]
id = "first"
phase = "notes"
hand_in = ["own-latest", "inputs:owner.txt"]

[[steps]]
id = "second"
phase = "notes"
hand_in = ["own-latest", "inputs:owner.txt"]

[[steps]]
id = "third"
phase = "notes"
hand_in = ["own-latest", "inputs:owner.txt"]
argument_files = { "--supersede" = "earlier:notes", "--incorporate" = "latest:notes" }
'''


def setup(test, loop_text=THREE, listed="-", with_input=True):
    """(case, table, log path) of a new case whose module is the logging wrapper."""
    work = tmp(test)
    store = work / "store"
    store.mkdir()
    code, doc, err = inproc_json(["case", "new", "--store", store, "--id", "C-1", "--loop", write(work, "loop.toml", loop_text), "--opened-at", OPENED])
    test.assertEqual(code, 0, err)
    case = store / "cases" / "C-1"
    if with_input:
        test.assertEqual(inproc(["case", "add", case, "inputs", EXAMPLE / "owner.txt"])[0], 0)
    log = work / "calls.log"
    wrapper = write(work, "wrapper.py", WRAPPER)
    tab = write(work, "commands.toml", f'notes = ["{sys.executable}", "{wrapper}", "{log}", "{listed}", "{REFMOD}"]\n')
    return case, tab, log


def calls(log):
    return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


def records(case):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((case / "runs").glob("*.json"))]


class Reading(unittest.TestCase):
    def read(self, text):
        return loop_module.read(write(tmp(self), "loop.toml", HEAD + text))

    def test_a_table_of_options_and_rules_is_read(self):
        loop = self.read('[[steps]]\nid = "p"\nphase = "plans"\nargument_files = { "--supersede" = "earlier:plans", "--incorporate" = "latest:plans" }\n')
        self.assertEqual(loop.steps[0].argument_files, {"--supersede": ("earlier:plans", ("earlier", "plans")),
                                                        "--incorporate": ("latest:plans", ("latest", "plans"))})
        self.assertEqual(self.read('[[steps]]\nid = "p"\nphase = "plans"\n').steps[0].argument_files, {})

    def test_the_shipped_loop_supersedes_with_the_newest_plan_named_as_a_file(self):
        step = loop_module.read(REPO / "examples" / "loops" / "main-loop.toml").by_id["plans-3"]
        self.assertEqual(step.argument_files, {"--supersede": ("latest:plans", ("latest", "plans"))})
        self.assertNotIn("--supersede", step.arguments)

    def test_each_refusal_is_one_line_and_names_the_step(self):
        bad = {"an option without --": '{ "supersede" = "latest:plans" }', "an option with a space": '{ "--a b" = "latest:plans" }',
               "an option with a path": '{ "--a/b" = "latest:plans" }', "an option the runner gives": '{ "--out" = "latest:plans" }',
               "a short option": '{ "-s" = "latest:plans" }', "a rule that is not one": '{ "--supersede" = "files:plans" }',
               "a value that is no text": '{ "--supersede" = 3 }', "a folder rule": '{ "--supersede" = "records:outcomes" }',
               "every catalogue": '{ "--supersede" = "catalogues:*" }', "the blank ledger": '{ "--supersede" = "ledger:blank" }',
               "a table of a list": '["latest:plans"]'}
        for label, table in bad.items():
            with self.subTest(label):
                with self.assertRaises(loop_module.LoopError) as raised:
                    self.read(f'[[steps]]\nid = "p"\nphase = "plans"\nargument_files = {table}\n')
                self.assertTrue(raised.exception.problems)
                self.assertTrue(all("\n" not in p and "step p" in p for p in raised.exception.problems))

    def test_an_option_cannot_be_in_arguments_as_well(self):
        with self.assertRaises(loop_module.LoopError) as raised:
            self.read('[[steps]]\nid = "p"\nphase = "plans"\narguments = ["--supersede"]\nargument_files = { "--supersede" = "latest:plans" }\n')
        self.assertIn("in arguments and in argument_files", raised.exception.problems[0])

    def test_a_bare_flag_in_arguments_is_still_read(self):
        self.assertEqual(self.read('[[steps]]\nid = "p"\nphase = "plans"\narguments = ["--supersede"]\n').steps[0].arguments, ["--supersede"])

    def test_a_loop_file_of_the_old_reading_still_reads_without_the_key(self):
        loop = loop_module.read(REPO / "examples" / "loops" / "main-loop.toml")
        self.assertTrue(all(isinstance(s.argument_files, dict) for s in loop.steps))


class Resolving(unittest.TestCase):
    def test_a_rule_gives_one_file_nothing_or_several_and_a_folder_gives_no_file(self):
        case, _, _ = setup(self, THREE.replace('{ "--supersede" = "earlier:notes", "--incorporate" = "latest:notes" }',
                                                '{ "--supersede" = "inputs:folder", "--incorporate" = "catalogues:hunt", "--criteria" = "inputs:owner.txt" }'))
        write(case, "inputs/folder/a.txt", "x")
        write(case, "catalogues/hunt.json", "{}")
        write(case, "catalogues/hunt.txt", "{}")
        c = case_module.Case.open(case)
        step = c.loop().by_id["third"]
        found = {option: paths for option, _, paths in handin.resolve_files(c, step, [])}
        self.assertEqual(found, {"--supersede": [], "--incorporate": ["catalogues/hunt.json", "catalogues/hunt.txt"], "--criteria": ["inputs/owner.txt"]})


class Running(unittest.TestCase):
    def run_three(self, case, tab, count=3):
        for time in TIMES[:count]:
            code, doc, err = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", time])
            self.assertEqual(code, 0, err + json.dumps(doc))

    def test_the_module_is_given_each_option_with_the_one_file_its_rule_names_and_the_file_is_not_handed_in_twice(self):
        case, tab, log = setup(self)
        self.run_three(case, tab)
        third = [c for c in calls(log)][-1]
        docs = sorted(os.listdir(case / "documents"))
        self.assertEqual(len(docs), 3)
        self.assertEqual(third[third.index("--supersede") + 1], f"documents/{docs[0]}")        # the document before the newest
        self.assertEqual(third[third.index("--incorporate") + 1], f"documents/{docs[1]}")      # the newest at the time
        self.assertEqual(third[:3], ["phase", f"documents/{docs[1]}", "inputs/owner.txt"])      # handed in once, by `own-latest`
        self.assertEqual(sum(a == f"documents/{docs[0]}" for a in third), 1)
        self.assertEqual(third[-4:], ["--supersede", f"documents/{docs[0]}", "--incorporate", f"documents/{docs[1]}"])
        run = records(case)[-1]
        self.assertEqual(run["command"]["arguments"][-4:], third[-4:])
        self.assertTrue(all(not a.startswith("/") for a in run["command"]["arguments"]))
        paths = [i["path"] for i in run["inputs"]]
        self.assertEqual(sorted(paths), sorted({f"documents/{docs[0]}", f"documents/{docs[1]}", "inputs/owner.txt"}))   # each file, once

    def test_the_file_of_an_option_is_laid_out_for_a_replay_and_the_replay_is_identical(self):
        case, tab, log = setup(self)
        self.run_three(case, tab)
        out = tmp(self) / "again"
        code, text, err = inproc(["case", "replay", case, "--commands", tab, "--out", out])
        self.assertEqual(code, 0, text + err)
        self.assertIn("identical", text)
        replayed = calls(log)[-1]
        self.assertEqual([a for a in replayed if a.startswith("documents/")], [a for a in calls(log)[2] if a.startswith("documents/")])

    def run_two(self, case, tab):
        for time in TIMES[:2]:
            self.assertEqual(inproc(["loop", "step", case, "--commands", tab, "--made-at", time])[0], 0)

    def test_nothing_to_name_is_a_refusal_with_the_reason(self):
        text = THREE.replace('id = "first"\nphase = "notes"', 'id = "first"\nphase = "notes"\nargument_files = { "--supersede" = "earlier:notes" }')
        case, tab, log = setup(self, text)
        code, doc, err = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0]])
        self.assertEqual(code, 1)
        self.assertIn("--supersede", doc["error"]["message"])
        self.assertIn("earlier:notes", doc["error"]["message"])
        self.assertIn("resolves to no file", doc["error"]["message"])
        self.assertEqual((os.listdir(case / "documents"), os.listdir(case / "runs"), calls(log)), ([], [], []))
        run = inproc_json(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0]])
        self.assertEqual(run[0], 1)
        self.assertNotIn("Traceback", json.dumps(run[1]) + run[2])

    def test_several_files_are_a_refusal_with_the_count(self):
        text = THREE.replace('id = "first"\nphase = "notes"', 'id = "first"\nphase = "notes"\nargument_files = { "--supersede" = "catalogues:hunt" }')
        case, tab, log = setup(self, text)
        write(case, "catalogues/hunt.json", "{}")
        write(case, "catalogues/hunt.txt", "{}")
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0]])
        self.assertEqual(code, 1)
        self.assertIn("resolves to 2 files", doc["error"]["message"])
        self.assertEqual((os.listdir(case / "documents"), os.listdir(case / "runs")), ([], []))

    def test_a_folder_is_not_a_file(self):
        text = THREE.replace('id = "first"\nphase = "notes"', 'id = "first"\nphase = "notes"\nargument_files = { "--supersede" = "inputs:folder" }')
        case, tab, _ = setup(self, text)
        write(case, "inputs/folder/a.txt", "x")
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0]])
        self.assertEqual(code, 1)
        self.assertIn("resolves to no file", doc["error"]["message"])

    def test_an_option_the_module_does_not_list_is_refused_and_one_it_lists_is_run(self):
        case, tab, log = setup(self, listed="case,made-at,incorporate")
        self.run_two(case, tab)
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[2]])
        self.assertEqual(code, 1)
        self.assertIn("does not list --supersede", doc["error"]["message"])
        self.assertEqual(len(records(case)), 2)
        case, tab, log = setup(self, listed="case,made-at,incorporate,supersede")
        self.run_three(case, tab)

    def test_a_module_that_lists_no_options_is_accepted_with_a_note(self):
        case, tab, log = setup(self, listed="-")
        self.run_three(case, tab)
        self.assertTrue(any("--supersede is not checked" in n for n in records(case)[-1]["notes"]))
        self.assertEqual(records(case)[0]["notes"], [])

    def test_the_dry_run_names_the_file_of_each_option(self):
        case, tab, _ = setup(self)
        self.run_three(case, tab, 2)
        code, doc, _ = inproc_json(["loop", "step", case, "--dry-run"])
        self.assertEqual(code, 0)
        lines = doc["data"]["lines"]
        docs = sorted(os.listdir(case / "documents"))
        self.assertIn(f"  argument --supersede documents/{docs[0]}", lines)
        self.assertIn(f"  argument --incorporate documents/{docs[1]}", lines)


class OwedAnyway(unittest.TestCase):
    def three(self):
        case, tab, _ = made(self)
        self.assertEqual(inproc(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0], "--made-at", TIMES[1]])[0], 0)
        return case, tab

    def step(self, case, tab, *more):
        return inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[2], "--step", "third", *more])

    def test_naming_a_step_while_work_is_owed_is_refused_listing_what_is_owed(self):
        case, tab = self.three()
        code, doc, err = self.step(case, tab)
        self.assertEqual((code, doc["error"]["code"]), (1, "rejected"))
        self.assertIn("--owed-anyway", doc["error"]["message"])
        self.assertTrue(any("owed outcomes by note-taker (person)" in p for p in doc["error"]["problems"]))
        self.assertEqual(len(os.listdir(case / "documents")), 2)
        self.assertEqual(len(os.listdir(case / "runs")), 2)

    def test_with_a_reason_it_runs_and_the_run_record_holds_the_reason_what_was_owed_and_who_says_so(self):
        case, tab = self.three()
        code, doc, err = self.step(case, tab, "--owed-anyway", "the notes are not needed here", "--by", "person:lead-1")
        self.assertEqual(code, 0, err)
        run = records(case)[-1]
        self.assertEqual(run["owed_anyway"], {"reason": "the notes are not needed here", "by": "person:lead-1", "by_is": "a stated claim, not checked"})
        self.assertEqual(run["owed"][0]["what"], "outcomes")
        self.assertTrue(run["owed"][0]["items"])

    def test_by_is_optional(self):
        case, tab = self.three()
        self.assertEqual(self.step(case, tab, "--owed-anyway", "go on")[0], 0)
        self.assertIsNone(records(case)[-1]["owed_anyway"]["by"])

    def test_a_reason_is_one_printable_line_of_1_to_200_characters_and_by_is_a_principal(self):
        case, tab = self.three()
        for label, more in {"empty": ["--owed-anyway", ""], "too long": ["--owed-anyway", "x" * 201], "two lines": ["--owed-anyway", "a\nb"],
                            "a tab": ["--owed-anyway", "a\tb"], "a bell": ["--owed-anyway", "a\x07b"],
                            "by that is no principal": ["--owed-anyway", "ok", "--by", "somebody"],
                            "by with no reason": ["--by", "person:lead-1"], "by that is empty": ["--owed-anyway", "ok", "--by", ""]}.items():
            with self.subTest(label):
                code, doc, err = self.step(case, tab, *more)
                self.assertEqual(code, 2, doc)
                self.assertNotIn("Traceback", err)
        self.assertEqual(len(os.listdir(case / "runs")), 2)
        self.assertEqual(self.step(case, tab, "--owed-anyway", "x" * 200)[0], 0)

    def test_a_reason_given_when_nothing_is_owed_changes_nothing(self):
        case, tab, _ = made(self)
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0], "--step", "first", "--owed-anyway", "just in case"])
        self.assertEqual(code, 0)
        run = records(case)[-1]
        self.assertEqual(run["owed"], [])
        self.assertNotIn("owed_anyway", run)

    def test_loop_run_never_overrides_and_has_no_such_option(self):
        case, tab = self.three()
        code, doc, _ = inproc_json(["loop", "run", case, "--commands", tab, "--made-at", TIMES[2], "--owed-anyway", "go"])
        self.assertEqual(code, 2)
        code, doc, _ = inproc_json(["loop", "run", case, "--commands", tab, "--made-at", TIMES[2]])
        self.assertEqual(code, 0)
        self.assertEqual(len(os.listdir(case / "runs")), 2)

    def test_the_status_page_shows_the_last_override_under_moved_on_with_work_owed(self):
        case, tab = self.three()
        self.assertNotIn("moved on with work owed", inproc(["case", "status", case])[1])
        self.assertIsNone(inproc_json(["case", "status", case])[1]["data"]["moved_on"])
        self.assertEqual(self.step(case, tab, "--owed-anyway", "the first reason", "--by", "person:lead-1")[0], 0)
        text = inproc(["case", "status", case])[1]
        self.assertIn("moved on with work owed", text)
        self.assertIn("reason: the first reason", text)
        self.assertIn("person:lead-1", text)
        self.assertIn("a stated claim, not checked", text)
        moved = inproc_json(["case", "status", case])[1]["data"]["moved_on"]
        self.assertEqual((moved["step"], moved["reason"], moved["by"]), ("third", "the first reason", "person:lead-1"))

    def test_the_status_page_reads_in_the_order_loop_owed_moved_on_rows_documents_work(self):
        case, tab = self.three()
        self.assertEqual(self.step(case, tab, "--owed-anyway", "go on")[0], 0)
        text = inproc(["case", "status", case])[1]
        heads = ["loop loop.", "what is owed and by whom", "moved on with work owed", "waiting for a decision", "gaps a person can close", "for attention", "newest document of each module",
                 "asked, done, left"]
        places = [text.index(h) for h in heads]
        self.assertEqual(places, sorted(places))


if __name__ == "__main__":
    unittest.main()

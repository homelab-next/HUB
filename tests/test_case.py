"""The case (docs/slice-2.md, section 2), the loop record (section 3) and the runner (section 4), with an invented module in the test's own
folder: no sibling is needed. The reference module `notes` stands in for a phase module; a small wrapper adds the part 17 revision and patch to
its `describe`, which the reference module (not a family module) does not say."""
import json
import os
import re
import sys
import unittest

from hublib import case as case_module, orient, phasedoc, progress, records, registry, runner
from .support import EXAMPLES, REPO, inproc, inproc_json, tmp, write

REFMOD = REPO / "tests" / "conformance" / "refmod.py"
LOOP = REPO / "examples" / "loops" / "main-loop.toml"
EXAMPLE = EXAMPLES / "case"
OPENED = "2026-12-09T09:00:00Z"
WRAPPER = '''import json, subprocess, sys
ref, args = sys.argv[1], sys.argv[2:]
if args[:1] == ["describe"]:
    said = json.loads(subprocess.run([sys.executable, "-B", ref, "describe", "--json"], capture_output=True).stdout)
    said.update(part17_revision=6, part17_patch=1)
    print(json.dumps(said))
    sys.exit(0)
sys.exit(subprocess.run([sys.executable, "-B", ref, *args]).returncode)
'''
THREE = '''schema = "loadout-record/1"
kind = "loop"
id = "loop.three-notes"
title = "Three notes documents in a row"

[[steps]]
id = "first"
name = "make the first"
phase = "notes"
hand_in = ["own-latest", "inputs:owner.txt", "records:proposals"]
doer = { role = "note-taker", shape = "person" }

[[steps]]
id = "second"
phase = "notes"
hand_in = ["own-latest", "inputs:owner.txt", "records:proposals", "records:outcomes"]
needs_back = ["outcomes"]
doer = { role = "note-taker", shape = "person" }

[[steps]]
id = "third"
phase = "notes"
hand_in = ["own-latest", "inputs:owner.txt", "records:proposals", "records:outcomes", "earlier:notes"]
'''
TIMES = ("2026-12-10T09:00:00Z", "2026-12-11T09:00:00Z", "2026-12-12T09:00:00Z")


def table(folder, extra=""):
    wrapper = write(folder, "wrapper.py", WRAPPER)
    return write(folder, "commands.toml", f'notes = ["{sys.executable}", "{wrapper}", "{REFMOD}"]\n{extra}')


def made(test, loop_text=THREE):
    """(case folder, table, store) of a new case with the three-step loop and the example owner's text and proposals handed in."""
    work = tmp(test)
    store = work / "store"
    store.mkdir()
    code, doc, err = inproc_json(["case", "new", "--store", store, "--id", "C-1", "--loop", write(work, "loop.toml", loop_text), "--opened-at", OPENED])
    test.assertEqual(code, 0, err)
    case = store / "cases" / "C-1"
    test.assertEqual(inproc_json(["case", "add", case, "inputs", EXAMPLE / "owner.txt"])[0], 0)
    test.assertEqual(inproc_json(["case", "add", case, "proposals", *sorted((EXAMPLE / "proposals").glob("*.toml"))])[0], 0)
    return case, table(work), store


class New(unittest.TestCase):
    def test_a_case_is_a_folder_with_the_files_of_section_2_and_never_overwritten(self):
        case, _, store = made(self)
        self.assertEqual(sorted(p.name for p in case.iterdir()), ["case.toml", "catalogues", "documents", "index.json", "inputs", "loop.toml", "records", "runs"])
        self.assertEqual(sorted(p.name for p in (case / "records").iterdir()), ["authority", "decisions", "issues", "ledgers", "notices", "orient", "outcomes", "progress", "proposals"])
        meta = case_module.read_small(case / "case.toml")[0]
        self.assertEqual((meta["schema"], meta["id"], meta["opened_at"], meta["loop"]["id"]), ("hub-case/1", "C-1", OPENED, "loop.three-notes"))
        self.assertEqual((meta["part17_revision"], meta["part17_patch"]), (phasedoc.REVISION, phasedoc.PATCH))
        code, doc, err = inproc_json(["case", "new", "--store", store, "--id", "C-1", "--loop", case / "loop.toml", "--opened-at", OPENED])
        self.assertEqual((code, doc["error"]["code"]), (1, "rejected"))

    def test_a_case_needs_a_time_from_the_caller_and_a_plain_id(self):
        work = tmp(self)
        for argv in (["--id", "C-2"], ["--id", "C-2", "--opened-at", "yesterday"], ["--id", "../x", "--opened-at", OPENED], ["--id", "a b", "--opened-at", OPENED]):
            with self.subTest(argv):
                code, doc, _ = inproc_json(["case", "new", "--store", work, "--loop", LOOP, *argv])
                self.assertEqual(code, 2)
        self.assertEqual(os.listdir(work), [])

    def test_the_dry_run_makes_nothing(self):
        work = tmp(self)
        code, doc, _ = inproc_json(["case", "new", "--store", work, "--id", "C-3", "--loop", LOOP, "--opened-at", OPENED, "--dry-run"])
        self.assertEqual(code, 0)
        self.assertEqual(os.listdir(work), [])


class Add(unittest.TestCase):
    def test_a_record_is_checked_first_and_nothing_is_added_when_one_fails(self):
        case, _, _ = made(self)
        bad = write(tmp(self), "outcome-bad.toml", 'schema = "phase-outcome/1"\nresult = "perhaps"\n')
        code, doc, _ = inproc_json(["case", "add", case, "outcomes", bad, EXAMPLE / "hub" / "outcome-1.toml"])
        self.assertEqual((code, doc["error"]["code"]), (1, "rejected"))
        self.assertEqual(os.listdir(case / "records" / "outcomes"), [])
        code, doc, _ = inproc_json(["case", "add", case, "outcomes", EXAMPLE / "hub" / "outcome-1.toml"])
        self.assertEqual((code, doc["data"]["added"]), (0, ["records/outcomes/outcome-1.toml"]))

    def test_a_file_that_is_there_is_never_written_over(self):
        case, _, _ = made(self)
        code, doc, _ = inproc_json(["case", "add", case, "inputs", EXAMPLE / "owner.txt"])
        self.assertEqual((code, doc["error"]["code"]), (1, "rejected"))
        self.assertIn("nothing is written over", doc["error"]["message"])

    def test_a_link_a_bad_name_and_an_unknown_kind_are_refused(self):
        case, _, _ = made(self)
        work = tmp(self)
        write(work, "real.txt", "x")
        (work / "link.txt").symlink_to(work / "real.txt")
        folder = work / "tree"
        folder.mkdir()
        (folder / "inside").symlink_to(work / "real.txt")
        write(work, "bad name.txt", "x")
        write(work, "ok.txt", "x")
        for given, kind in ((work / "link.txt", "inputs"), (folder, "inputs"), (work / "bad name.txt", "inputs"), (work / "ok.txt", "nonsense"),
                            (work / "missing.txt", "inputs")):
            with self.subTest(given.name):
                code, doc, err = inproc_json(["case", "add", case, kind, given])
                self.assertIn(code, (1, 2))
                self.assertFalse(doc["ok"])
        self.assertEqual(sorted(p.name for p in (case / "inputs").iterdir()), ["owner.txt"])

    def test_the_names_of_a_case_hold_no_path(self):
        for bad in ("..", "../x", "/etc", "a/b", ".hidden", "a..b", "", "x" * 101, "a b", "a\nb"):
            self.assertFalse(case_module.valid_name(bad), bad)
        for good in ("owner.txt", "S2T_20261210T090000Z.md", "a-b_c.d", "x@1+2"):
            self.assertTrue(case_module.valid_name(good), good)

    def test_the_index_is_derived_sorted_and_names_every_file(self):
        case, _, _ = made(self)
        code, doc, _ = inproc_json(["case", "index", case])
        self.assertEqual(code, 0)
        before = (case / "index.json").read_bytes()
        index = json.loads(before)
        paths = [r["path"] for r in index["files"]]
        self.assertEqual(paths, sorted(paths))
        self.assertIn("inputs/owner.txt", paths)
        self.assertIn("records/proposals/proposal-1.toml", paths)
        self.assertNotIn("index.json", paths)
        os.replace(case / "index.json", tmp(self) / "kept")           # the index is derived: without it the answer is the same
        self.assertEqual(inproc_json(["case", "index", case])[0], 0)
        self.assertEqual((case / "index.json").read_bytes(), before)


class Status(unittest.TestCase):
    def test_a_case_with_nothing_in_it_reads_fine(self):
        work = tmp(self)
        store = work / "store"
        store.mkdir()
        self.assertEqual(inproc(["case", "new", "--store", store, "--id", "C-E", "--loop", LOOP, "--opened-at", OPENED])[0], 0)
        code, out, err = inproc(["case", "status", store / "cases" / "C-E"])
        self.assertEqual((code, err), (0, ""))
        for words in ("none yet", "next: run s2t-1", "nothing is asked of anyone yet"):
            self.assertIn(words, out)

    def test_a_damaged_file_is_served_counted_and_noted_with_exit_0(self):
        case, tab, _ = made(self)
        self.assertEqual(inproc(["loop", "run", case, "--commands", tab, "--until", "first", "--made-at", TIMES[0]])[0], 0)
        write(case / "documents", "NOTES_20261230T090000Z.md", "this is not a document")
        write(case / "runs", "0099_junk.json", "{not json")
        write(case / "documents", "stray.txt", "x")
        code, doc, err = inproc_json(["case", "status", case])
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(doc["data"]["damaged"]["documents"]), ["NOTES_20261230T090000Z.md", "stray.txt"])
        self.assertEqual(doc["data"]["damaged"]["runs"], ["0099_junk.json"])
        self.assertTrue(any("could not be read" in n for n in doc["notes"]))
        self.assertEqual([d["module"] for d in doc["data"]["documents"]], ["notes"])
        code, out, err = inproc(["case", "status", case])
        self.assertEqual(code, 0)
        self.assertIn("could not be read", err)
        self.assertNotIn("Traceback", err)

    def test_a_case_that_is_not_one_is_exit_2_never_a_traceback(self):
        case, _, _ = made(self)
        (case / "case.toml").write_text("not [ toml", encoding="utf-8")
        for target in (case, case / "nowhere", EXAMPLE):
            with self.subTest(target.name):
                code, doc, err = inproc_json(["case", "status", target])
                self.assertEqual((code, doc["error"]["code"]), (2, "bad-input"))
                self.assertNotIn("Traceback", err)

    def test_a_changed_loop_file_is_refused_not_trusted(self):
        case, tab, _ = made(self)
        (case / "loop.toml").write_text(THREE.replace("Three notes", "Four notes"), encoding="utf-8")
        code, doc, _ = inproc_json(["loop", "next", case])
        self.assertEqual((code, doc["error"]["code"]), (1, "rejected"))
        self.assertIn("hash differs", doc["error"]["message"])
        code, out, err = inproc(["case", "status", case])
        self.assertEqual(code, 0)
        self.assertIn("could not be read", err)


class Steps(unittest.TestCase):
    def test_run_goes_on_while_next_says_run_and_stops_at_what_is_owed(self):
        case, tab, _ = made(self)
        code, doc, err = inproc_json(["loop", "run", case, "--commands", tab, *sum((["--made-at", t] for t in TIMES), [])])
        self.assertEqual(code, 0, err)
        lines = doc["data"]["lines"]
        self.assertEqual([l.split(":")[0] for l in lines[:2]], ["ran first", "ran second"])
        self.assertIn("owed outcomes by note-taker (person)", lines)
        self.assertEqual(sorted(p.name for p in (case / "documents").iterdir()), ["NOTES_20261210T090000Z.md", "NOTES_20261211T090000Z.md"])
        code, doc, _ = inproc_json(["loop", "next", case])
        self.assertEqual(doc["data"]["answer"], "owed")
        self.assertEqual(doc["data"]["owed"][0]["by"], {"role": "note-taker", "shape": "person"})
        self.assertGreaterEqual(doc["data"]["owed"][0]["count"], 1)

    def test_a_step_without_a_name_is_refused_while_something_is_owed_and_a_named_one_runs_and_says_what_was_owed(self):
        case, tab, _ = made(self)
        self.assertEqual(inproc(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0], "--made-at", TIMES[1]])[0], 0)
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[2]])
        self.assertEqual((code, doc["error"]["code"]), (1, "rejected"))
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[2], "--step", "first"])
        self.assertEqual(code, 1)
        self.assertIn("does not allow", doc["error"]["message"])
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[2], "--step", "third",
                                        "--owed-anyway", "the notes are not needed here", "--by", "person:lead-1"])
        self.assertEqual(code, 0)
        self.assertEqual(doc["data"]["owed"][0]["what"], "outcomes")
        record = json.loads(sorted((case / "runs").glob("*.json"))[-1].read_text(encoding="utf-8"))
        self.assertEqual((record["step"], record["owed"][0]["what"]), ("third", "outcomes"))

    def test_run_with_fewer_times_than_steps_stops_and_says_so_and_never_invents_one(self):
        case, tab, _ = made(self)
        code, doc, _ = inproc_json(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0]])
        self.assertEqual(code, 0)
        self.assertEqual(doc["data"]["lines"][-1], "stopped: no time was given for second")
        self.assertEqual(len(os.listdir(case / "documents")), 1)

    def test_made_at_from_a_file_and_until(self):
        case, tab, _ = made(self)
        times = write(tmp(self), "times.txt", "# the times\n" + "\n".join(TIMES) + "\n")
        code, doc, _ = inproc_json(["loop", "run", case, "--commands", tab, "--made-at-from", times, "--until", "first"])
        self.assertEqual(code, 0)
        self.assertEqual(doc["data"]["lines"][-1], "stopped: first was run")
        self.assertEqual(inproc_json(["loop", "run", case, "--commands", tab, "--made-at-from", times, "--until", "nosuch"])[0], 2)

    def test_the_documents_and_run_records_are_what_section_2_says(self):
        case, tab, _ = made(self)
        self.assertEqual(inproc(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0], "--made-at", TIMES[1]])[0], 0)
        names = sorted(p.name for p in (case / "runs").iterdir())
        self.assertEqual(names, ["0001_20261210T090000Z.json", "0002_20261211T090000Z.json"])
        record = json.loads((case / "runs" / names[1]).read_text(encoding="utf-8"))
        self.assertEqual(sorted(record), sorted(k for k in case_module.RUN_KEYS if k not in ("problem", "owed_anyway")))
        self.assertEqual(record["command"]["arguments"][:2], ["phase", "documents/NOTES_20261210T090000Z.md"])
        self.assertEqual([r["name"] for r in record["inputs"]][:3], ["NOTES_20261210T090000Z.md", "owner.txt", "proposals"])
        self.assertEqual([r["name"] for r in record["outputs"]], ["NOTES_20261211T090000Z.md"])
        self.assertEqual(record["modules"]["notes"]["part17_patch"], phasedoc.PATCH)
        index = json.loads((case / "index.json").read_text(encoding="utf-8"))
        self.assertEqual({r["path"]: r.get("run") for r in index["files"]}["documents/NOTES_20261211T090000Z.md"], 2)

    def test_replay_is_identical_and_a_changed_byte_is_exit_1_naming_the_file(self):
        case, tab, _ = made(self)
        self.assertEqual(inproc(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0], "--made-at", TIMES[1]])[0], 0)
        work = tmp(self)
        code, out, err = inproc(["case", "replay", case, "--out", work / "a", "--commands", tab])
        self.assertEqual(code, 0, err)
        self.assertIn("identical", out)
        self.assertEqual((work / "a" / "documents" / "NOTES_20261210T090000Z.md").read_bytes(), (case / "documents" / "NOTES_20261210T090000Z.md").read_bytes())
        target = case / "documents" / "NOTES_20261210T090000Z.md"
        raw = bytearray(target.read_bytes())
        raw[10] ^= 1
        target.write_bytes(bytes(raw))
        code, out, err = inproc(["case", "replay", case, "--out", work / "b", "--commands", tab])
        self.assertEqual(code, 1)
        self.assertIn("documents/NOTES_20261210T090000Z.md", err)
        self.assertEqual(inproc(["case", "replay", case, "--out", work / "b", "--commands", tab])[0], 2)         # a folder with something in it is not written over

    def test_replay_is_not_changed_by_a_record_that_came_after_the_step(self):
        case, tab, _ = made(self)
        self.assertEqual(inproc(["loop", "run", case, "--commands", tab, "--made-at", TIMES[0], "--made-at", TIMES[1]])[0], 0)
        self.assertEqual(inproc(["case", "add", case, "outcomes", EXAMPLE / "hub" / "outcome-1.toml"])[0], 0)
        self.assertEqual(inproc(["case", "replay", case, "--out", tmp(self) / "a", "--commands", tab])[0], 0)

    def test_a_command_that_fails_is_recorded_and_stops_the_run_and_a_second_failure_is_no_traceback(self):
        case, _, _ = made(self)
        work = tmp(self)
        bad = write(work, "bad.toml", f'notes = ["{sys.executable}", "-c", "import sys; print(\'oops\', file=sys.stderr); sys.exit(1)"]\n')
        code, doc, err = inproc_json(["loop", "step", case, "--commands", bad, "--made-at", TIMES[0]])
        self.assertEqual(code, 1)                      # the version check got no answer: nothing was run
        self.assertEqual(os.listdir(case / "runs"), [])
        good = table(work)
        wrapper = work / "wrapper.py"
        mixed = write(work, "mixed.toml", f'notes = ["{sys.executable}", "{write(work, "half.py", HALF)}", "{wrapper}", "{REFMOD}"]\n')
        code, doc, err = inproc_json(["loop", "step", case, "--commands", mixed, "--made-at", TIMES[0]])
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)
        record = json.loads(next((case / "runs").glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual((record["exit"], record["outputs"]), (1, []))
        self.assertEqual(os.listdir(case / "documents"), [])

    def test_a_command_that_prints_too_much_or_runs_too_long_is_stopped(self):
        work = tmp(self)
        res = runner.run_limited([sys.executable, "-c", "print('x' * 100000)"], work, os.environ, 30, 1000)
        self.assertIn("more than 1000 bytes", res.problem)
        res = runner.run_limited([sys.executable, "-c", "import time; time.sleep(30)"], work, os.environ, 1, 1000)
        self.assertIn("did not finish", res.problem)
        res = runner.run_limited(["/no/such/command"], work, os.environ, 1, 1000)
        self.assertEqual(res.problem, "the command cannot be started")

    def test_what_a_module_prints_as_its_name_is_checked(self):
        case, _, _ = made(self)
        work = tmp(self)
        wrapper = write(work, "lie.py", "import sys\nargs = sys.argv[1:]\nif args[:1] == ['describe']:\n    print('{\"library\": \"notes\", \"part17_revision\": 6, \"part17_patch\": 1}')\nelse:\n    print('../../etc/passwd')\n")
        tab = write(work, "lie.toml", f'notes = ["{sys.executable}", "{wrapper}"]\n')
        code, doc, err = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0]])
        self.assertEqual(code, 1)
        self.assertNotIn("passwd", json.dumps(doc))

    def test_ask_is_only_for_a_step_the_loop_lets_ask(self):
        case, tab, _ = made(self)
        code, doc, _ = inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0], "--ask", "path=somewhere"])
        self.assertEqual(code, 1)
        self.assertIn("does not ask path", doc["error"]["message"])
        self.assertEqual(inproc_json(["loop", "step", case, "--commands", tab, "--made-at", TIMES[0], "--ask", "nope"])[0], 2)

    def test_the_dry_run_starts_nothing_and_says_what_a_step_would_be_handed(self):
        case, _, _ = made(self)
        code, doc, _ = inproc_json(["loop", "step", case, "--dry-run"])
        self.assertEqual(code, 0)
        self.assertEqual(doc["data"]["lines"][:3], ["would run first: notes phase, handed 2 input(s)", "  inputs/owner.txt", "  records/proposals"])
        self.assertEqual(os.listdir(case / "documents"), [])
        self.assertEqual(os.listdir(case / "runs"), [])


HALF = '''import subprocess, sys
wrapper, ref, args = sys.argv[1], sys.argv[2], sys.argv[3:]
if args[:1] == ["describe"]:
    sys.exit(subprocess.run([sys.executable, wrapper, ref, *args]).returncode)
print("oops", file=sys.stderr)
sys.exit(1)
'''


class Hostile(unittest.TestCase):
    def test_no_clock_is_read_by_the_slice(self):
        for name in ("case", "loop", "handin", "owed", "runner", "status", "casecli"):
            text = (REPO / "hublib" / f"{name}.py").read_text(encoding="utf-8")
            with self.subTest(name):
                self.assertIsNone(re.search(r"^\s*(import time|from time|import datetime|from datetime)|\.now\(|utcnow|time\.time\(|monotonic", text, re.M))

    def test_the_shipped_schemas_are_in_the_registry_and_the_contract_names_every_key(self):
        reg = registry.default()
        for schema in ("hub-case/1", "hub-run/1", "hub-index/1", "hub-actions/1", "hub-level/1", "phase-notice/1", "phase-progress/1", "hub-orient/1"):
            self.assertIn(schema, reg.schemas())
        text = (REPO / "docs" / "contract.md").read_text(encoding="utf-8")
        for key in (*case_module.CASE_KEYS, *case_module.RUN_KEYS, *case_module.INDEX_KEYS, "members", "sha256", "kind", "path", "name", "version",
                    "part17_revision", "part17_patch", "role", "shape", "what", "items", *records.ACTION_KEYS, *records.RESTRAINT_KEYS, *records.UNDER_KEYS,
                    *records.KEYS[records.ACTIONS], *records.KEYS[records.LEVEL], *records.KEYS[records.NOTICE], "origin", "as_role", "under",
                    *progress.KEYS, *progress.ABOUT_KEYS, *orient.KEYS, *orient.FINDING_KEYS, "ask_at", "tell_at", "checked_by"):
            self.assertIn(f"`{key}`", text, key)
        said = inproc_json(["describe"])[1]
        names = [c["name"] for c in said["commands"]]
        for verb in ("case new", "case add", "case index", "case status", "case replay", "loop next", "loop step", "loop run"):
            self.assertIn(verb, names)
        for schema in ("hub-case/1", "hub-run/1", "hub-index/1"):
            self.assertIn(schema, said["schemas"])

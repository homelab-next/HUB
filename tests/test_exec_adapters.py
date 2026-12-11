"""Step 2 of the executor (docs/executor.md, section 11): the table of adapters and the ONE module that starts one."""

import ast
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from hublib.executor import adapters, table
from tests import support
from tests.exec import make

REPO = Path(__file__).resolve().parent.parent
GOOD = {"launch": {"agent-desk": {"command": ["python3", "x"], "seconds": 60, "pass_env": ["AGENT_DESK_HOME"]}}, "act": {"containment": {"command": ["python3", "y"]}},
        "notify": {"owner-line": {"command": ["python3", "z"]}}, "limits": {"unreviewed": 5}}


def good(**over):
    return {**json.loads(json.dumps(GOOD)), **over}


class Table(unittest.TestCase):
    def test_the_example_of_the_spec_is_read(self):
        got = table.parse(good())
        self.assertEqual([(a.kind, a.name) for a in got.adapters], [("launch", "agent-desk"), ("act", "containment"), ("notify", "owner-line")])
        self.assertEqual(got.find("act", "containment").seconds, 120)
        self.assertEqual(got.find("launch", "agent-desk").seconds, 60)
        self.assertEqual(got.find("notify", "owner-line").seconds, 60)
        self.assertEqual(got.unreviewed, 5)
        self.assertEqual(table.parse({}).unreviewed, 5)
        self.assertEqual(table.parse({"limits": {"unreviewed": 0}}).unreviewed, 0)

    def test_any_odd_key_name_or_shape_is_refused_whole(self):
        odd = [{"tool": {}}, {"launch": []}, {"launch": {"a b": {"command": ["x"]}}}, {"launch": {"": {"command": ["x"]}}}, {"launch": {"x" * 61: {"command": ["x"]}}},
               {"launch": {"a": {"command": []}}}, {"launch": {"a": {"command": "python3"}}}, {"launch": {"a": {"command": ["x"] * 9}}},
               {"launch": {"a": {"command": ["x\ny"]}}}, {"launch": {"a": {"command": ["x\x00"]}}}, {"launch": {"a": {"command": [""]}}}, {"launch": {"a": {"command": ["x" * 501]}}},
               {"launch": {"a": {"command": [1]}}}, {"launch": {"a": {"command": ["x"], "shell": "yes"}}}, {"launch": {"a": {"command": ["x"], "seconds": 0}}},
               {"launch": {"a": {"command": ["x"], "seconds": 3601}}}, {"launch": {"a": {"command": ["x"], "seconds": True}}}, {"launch": {"a": {"command": ["x"], "seconds": "5"}}},
               {"launch": {"a": {"command": ["x"], "pass_env": "HOME2"}}}, {"launch": {"a": {"command": ["x"], "pass_env": ["A B"]}}},
               {"launch": {"a": {"command": ["x"], "pass_env": [f"V{i}" for i in range(11)]}}}, {"launch": {"a": {"command": ["x"], "pass_env": ["V", "V"]}}},
               {"launch": {"a": {"command": ["x"], "pass_env": ["PATH"]}}}, {"launch": {"a": "x"}},
               {"launch": {f"a{i}": {"command": ["x"]} for i in range(21)}}, {"notify": {"a": {"command": ["x"]}, "b": {"command": ["x"]}}},
               {"limits": {"other": 1}}, {"limits": {"unreviewed": -1}}, {"limits": {"unreviewed": True}}, {"limits": {"unreviewed": "5"}}, {"limits": []}]
        for one in odd:
            with self.subTest(str(one)[:80]):
                with self.assertRaises(table.TableError) as held:
                    table.parse(one)
                self.assertEqual(len(held.exception.problems), 1)
                self.assertNotIn("\n", held.exception.problems[0])
        with self.assertRaises(table.TableError):
            table.parse([])
        table.parse({"launch": {f"a{i}": {"command": ["x"]} for i in range(20)}})

    def test_a_value_of_the_file_is_never_echoed(self):
        with self.assertRaises(table.TableError) as held:
            table.parse({"launch": {"ok": {"command": ["x"], "x‮evil": 1}}})
        self.assertNotIn("‮", held.exception.problems[0])

    def test_there_is_none_without_a_file_and_a_named_file_must_read(self):
        folder = support.tmp(self)
        self.assertTrue(table.read(None, None).empty)
        self.assertTrue(table.read(None, folder).empty)
        support.write(folder, "hub/adapters.toml", make.table_text([("act", "a", folder / "s.py", 5, [])], unreviewed=2))
        self.assertEqual(table.read(None, folder).unreviewed, 2)
        with self.assertRaises(table.TableError):
            table.read(folder / "nothing.toml")
        support.write(folder, "bad.toml", "this is = = not toml")
        with self.assertRaises(table.TableError):
            table.read(folder / "bad.toml")
        support.write(folder, "big.toml", "# " + "x" * 300000)
        with self.assertRaises(table.TableError):
            table.read(folder / "big.toml")


def list_adapters(test, entries, env=None, extra=(), dry=False):
    """(exit, parsed json answer) of `hub exec adapters --json` on a table of the stand-in; `env` is set in this process (pass_env hands it on)."""
    folder = support.tmp(test)
    text = make.table_text(entries)
    path = support.write(folder, "adapters.toml", text)
    with mock.patch.dict(os.environ, env or {}):
        code, out, err = support.inproc(["exec", "adapters", "--adapters", str(path), "--json", *(["--dry-run"] if dry else []), *extra])
    return code, json.loads(out), err


class Adapters(unittest.TestCase):
    ENV = ["STANDIN_NAME", "STANDIN_KIND", "STANDIN_ACTIONS", "STANDIN_SHAPES", "STANDIN_MODE", "STANDIN_SECRET"]

    def one(self, mode="ok", name="standin", kind="act", seconds=10, **env):
        folder, script = make.standin(self)
        values = {"STANDIN_NAME": name, "STANDIN_KIND": kind, "STANDIN_MODE": mode, "STANDIN_ACTIONS": "action.a" if kind == "act" else "",
                  "STANDIN_SHAPES": "single-agent,graph" if kind == "launch" else "", **env}
        code, said, err = list_adapters(self, [(kind, name, script, seconds, self.ENV)], values)
        return code, said, script

    def test_a_good_adapter_is_asked_once_and_listed(self):
        code, said, script = self.one()
        self.assertEqual(code, 0)
        row = said["data"]["adapters"][0]
        self.assertIs(row["usable"], True)
        self.assertEqual((row["kind"], row["name"], row["version"], row["actions"], row["verbs"]), ("act", "standin", "1.0", ["action.a"], ["describe", "do", "undo"]))
        self.assertRegex(row["describe_sha256"], "^[0-9a-f]{64}$")
        self.assertEqual(make.marks(script), ["describe nosecret"])
        code, said, script = self.one(kind="launch")
        self.assertEqual(said["data"]["adapters"][0]["shapes"], ["single-agent", "graph"])

    def test_the_describe_hash_is_of_the_canonical_json_and_the_same_every_time(self):
        a = self.one()[1]["data"]["adapters"][0]["describe_sha256"]
        self.assertEqual(a, self.one()[1]["data"]["adapters"][0]["describe_sha256"])
        self.assertNotEqual(a, self.one(STANDIN_ACTIONS="action.b")[1]["data"]["adapters"][0]["describe_sha256"])

    def test_an_adapter_that_hangs_floods_prints_nonsense_two_lines_an_unknown_key_a_missing_key_or_another_name_is_not_usable_in_one_line(self):
        for mode, seconds in (("hang", 1), ("flood", 10), ("nonsense", 10), ("twolines", 10), ("extrakey", 10), ("missingkey", 10), ("wrongname", 10)):
            with self.subTest(mode):
                code, said, script = self.one(mode, seconds=seconds)
                row = said["data"]["adapters"][0]
                self.assertEqual(code, 3, mode)
                self.assertIs(row["usable"], False)
                self.assertTrue(row["problem"])
                self.assertNotIn("\n", row["problem"])
                self.assertIsNone(row["describe_sha256"])
                self.assertEqual(row["actions"], [])
                self.assertTrue(any("not usable" in n for n in said["notes"]))
                self.assertEqual(make.marks(script), ["describe nosecret"], "asked once, not tried again")

    def test_an_adapter_that_is_not_there_is_not_usable(self):
        folder = support.tmp(self)
        path = support.write(folder, "t.toml", '[act.ghost]\ncommand = ["/no/such/program-ghost"]\n')
        code, out, _ = support.inproc(["exec", "adapters", "--adapters", str(path), "--json"])
        self.assertEqual(code, 3)
        self.assertIs(json.loads(out)["data"]["adapters"][0]["usable"], False)

    def test_pass_env_values_go_to_the_adapter_and_to_no_record_and_no_note(self):
        secret = "s3cret-" + "value-1234"
        code, said, script = self.one(STANDIN_SECRET=secret)
        self.assertEqual(code, 0)
        self.assertEqual(make.marks(script), ["describe secret"])                  # it was handed on
        text = json.dumps(said)
        self.assertNotIn(secret, text)
        self.assertIn("(hidden)", text)
        self.assertNotIn(str(script.parent), text)
        # a variable the table does not name is not handed on
        folder, other = make.standin(self)
        path = support.write(folder, "t.toml", make.table_text([("act", "standin", other, 10, [])]))
        with mock.patch.dict(os.environ, {"STANDIN_SECRET": secret, "STANDIN_NAME": "standin"}):
            support.inproc(["exec", "adapters", "--adapters", str(path), "--json"])
        self.assertEqual(make.marks(other), ["describe nosecret"])

    def test_the_command_is_never_printed(self):
        code, said, script = self.one()
        self.assertNotIn(str(script), json.dumps(said))
        self.assertNotIn(sys.executable, json.dumps(said))

    def test_two_action_adapters_for_one_action_is_exit_2_with_nothing_more_said(self):
        one, a = make.standin(self, "standin")
        two, b = make.standin(self, "standin2")
        path = support.write(one, "t.toml", make.table_text([("act", "standin", a, 10, self.ENV), ("act", "standin2", b, 10, self.ENV)]))
        with mock.patch.dict(os.environ, {"STANDIN_ACTIONS": "action.a", "STANDIN_KIND": "act"}):
            code, out, _ = support.inproc(["exec", "adapters", "--adapters", str(path), "--json"])
        self.assertEqual(code, 2)
        self.assertIn("two action adapters declare the action", out)

    def test_a_dry_run_lists_the_table_and_starts_nothing(self):
        folder, script = make.standin(self)
        code, said, _ = list_adapters(self, [("act", "standin", script, 10, self.ENV)], dry=True)
        self.assertEqual(code, 0)
        self.assertIsNone(said["data"]["adapters"][0]["usable"])
        self.assertEqual(make.marks(script), [])

    def test_a_table_with_an_odd_key_is_exit_2_and_nothing_is_started(self):
        folder, script = make.standin(self)
        path = support.write(folder, "t.toml", make.table_text([("act", "standin", script, 10, [])]) + "\n[tools]\nx = 1\n")
        code, out, _ = support.inproc(["exec", "adapters", "--adapters", str(path), "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(make.marks(script), [])

    def test_no_table_is_said_plainly(self):
        code, out, _ = support.inproc(["exec", "adapters"])
        self.assertEqual(code, 0)
        self.assertIn("nothing can be started", out)

    def test_the_answer_of_the_adapter_is_read_as_the_spec_says(self):
        base = make.answer()
        raw = lambda text: type("R", (), {"out": text, "err": b"", "code": 0, "problem": None})
        folder, script = make.standin(self)
        one = table.parse({"act": {"standin": {"command": [sys.executable, str(script)], "pass_env": self.ENV}}}).adapters[0]
        for mode, usable in (("ok", True), ("badstate", False), ("nonsense", False)):
            with self.subTest(mode), mock.patch.dict(os.environ, {"STANDIN_MODE": mode, "STANDIN_KIND": "act"}):
                got = adapters.act(one, "do", folder / "r.json", folder / "out", folder)
                self.assertIs(got.usable, usable)
                if not usable:
                    self.assertEqual(got.exit, 0)
                    self.assertTrue(got.problem)
        self.assertEqual(adapters.shown_arguments("do"), ["do", "--request", "<request>", "--out", "<out>", "--json"])
        self.assertNotIn(str(folder), " ".join(adapters.shown_arguments("start")))


class Reads(unittest.TestCase):
    """Only adapters.py and runner.py can start a process: no other module of hublib can (read from the code)."""
    STARTERS = {"Popen", "run_limited", "system", "popen", "execv", "execve", "execvp", "execl", "spawnl", "spawnv", "fork", "forkpty", "posix_spawn", "startfile"}
    ALLOWED = {"runner.py", "conformance.py", "executor/adapters.py"}               # the conformance kit (before this slice) runs the modules' commands; the runner runs phase commands

    def files(self):
        return sorted((REPO / "hublib").rglob("*.py"))

    def test_only_the_runner_the_kit_and_the_adapters_module_import_subprocess_or_call_a_starter(self):
        for path in self.files():
            relative = str(path.relative_to(REPO / "hublib"))
            tree = ast.parse(path.read_text(encoding="utf-8"))
            names = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom):
                    names |= {(node.module or "").split(".")[0]}
                    names |= {a.name for a in node.names if a.name in self.STARTERS}
                elif isinstance(node, ast.Call):
                    f = node.func
                    called = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
                    if called in self.STARTERS:
                        names.add(called)
                elif isinstance(node, ast.Attribute) and node.attr in self.STARTERS:
                    names.add(node.attr)
            started = names & ({"subprocess", "multiprocessing", "pty", "ctypes", "socket"} | self.STARTERS)
            with self.subTest(relative):
                if relative not in self.ALLOWED:
                    self.assertEqual(started, set(), f"{relative} can start a process")

    def test_only_adapters_py_calls_run_limited_outside_the_runner_and_the_gate_the_request_and_the_table_cannot_import_it(self):
        for path in (REPO / "hublib" / "executor").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imported = {(n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            asked = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
            with self.subTest(path.name):
                if path.name != "adapters.py":
                    self.assertNotIn("subprocess", imported)
                    self.assertNotIn("run_limited", asked)
                    self.assertFalse(any(isinstance(n, ast.Attribute) and n.attr == "run_limited" for n in ast.walk(tree)), path.name)
                    self.assertNotIn("adapters", asked if path.name in ("gate.py", "request.py", "table.py", "records.py", "replay.py") else set())

    def test_the_other_hublib_modules_do_not_import_the_adapters_module(self):
        for path in self.files():
            relative = str(path.relative_to(REPO / "hublib"))
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and "adapters" in ((node.module or "").split(".") + [a.name for a in node.names]):
                    with self.subTest(relative):
                        self.assertIn(relative, ("executor/cli.py", "executor/run.py", "executor/proving.py"), f"{relative} imports the module that starts an adapter")


if __name__ == "__main__":
    unittest.main()

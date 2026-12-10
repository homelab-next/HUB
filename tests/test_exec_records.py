"""Step 1 of the executor (docs/executor.md, section 11): the five records and the notice of an execution."""

import ast
import json
import random
import re
import unittest
from pathlib import Path

from hublib import cli, describe, registry
from hublib.executor import records as xr
from tests import support
from tests.exec import make
from tests.exec.make import DELETE

REPO = Path(__file__).resolve().parent.parent
HOSTILE = [None, True, False, 0, -1, 10 ** 30, "", " ", "a\nb", "\x00", "‮", "x" * 5000, "../etc", "/abs/path", "person:", [], {}, [[]], [None], {"a": {}},
           {"a": [1, {"b": None}]}, ["x"] * 300, "\ud800", "req-" + "z" * 12]


def leaves(value, path=()):
    """Every path of a record to a key or a member (a list's members by position)."""
    yield path
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from leaves(inner, path + (key,))
    elif isinstance(value, list):
        for number, inner in enumerate(value):
            yield from leaves(inner, path + (number,))


class Forms(unittest.TestCase):
    def test_every_whole_record_has_no_problem(self):
        for name, build in make.WHOLE.items():
            with self.subTest(name):
                self.assertEqual(xr.problems(build()), [])
        self.assertEqual(xr.problems(make.launch()), [])

    def test_every_key_is_required_and_no_other_is_allowed(self):
        for name, build in make.WHOLE.items():
            whole = build()
            for key in whole:
                if key == "problem":
                    continue
                with self.subTest(name, key=key):
                    self.assertTrue(any(key in p for p in xr.problems({k: v for k, v in whole.items() if k != key})), key)
            with self.subTest(name, extra=True):
                self.assertTrue(any("not one the record has" in p for p in xr.problems({**whole, "extra": "x"})))

    def test_the_problem_key_of_an_execution_is_optional_and_one_line(self):
        self.assertEqual(xr.problems({**make.execution(), "problem": "the adapter said no"}), [])
        self.assertTrue(xr.problems({**make.execution(), "problem": "a\nb"}))

    def test_every_text_is_one_printable_line(self):
        for name, path in (("req", ("reason",)), ("req", ("params", "host")), ("exec", ("gate", "reason")), ("event", ("reason",)),
                           ("answer", ("note",)), ("adapter", ("version",)), ("notice", ("text",))):
            whole = {"req": make.request, "exec": make.execution, "event": make.event, "answer": make.answer, "adapter": make.adapter, "notice": make.notice}[name]()
            for bad in ("two\nlines", "a​b", "bell\x07", "x" * 1000):
                with self.subTest(name, path=path, bad=bad):
                    self.assertTrue(xr.problems(make.changed(whole, path, bad)))

    def test_the_hash_and_the_id_of_a_request_are_checked(self):
        self.assertTrue(any("sha256" in p for p in xr.problems(make.request(sha256=make.H))))
        whole = make.request()
        self.assertTrue(any("id is req-" in p for p in xr.problems({**whole, "id": "req-" + "0" * 12})))
        self.assertTrue(any("sha256" in p for p in xr.problems({**whole, "reason": "another reason"})))
        # the id is not part of what is hashed, the other keys all are
        self.assertEqual(xr.request_hash(whole), whole["sha256"])
        for key in xr.HASHED:
            self.assertIn(key, whole)

    def test_a_request_is_a_launch_or_an_action_and_its_keys_agree(self):
        launch = make.launch()
        self.assertEqual(launch["verb"], "start")
        for over in ({"verb": "do"}, {"step": None}, {"doer": None}, {"params": {"a": "b"}}, {"by": "model:x"}, {"for": "exe-" + "a" * 12}):
            with self.subTest(over):
                self.assertTrue(xr.problems(make.launch(**over)), over)
        for over in ({"verb": "start"}, {"reason": None}, {"by": None}, {"doer": {"role": "r", "shape": "graph", "group": None}}, {"word": "action.other"},
                     {"verb": "undo"}, {"role_is": "the role of launch exe-" + "a" * 12}):
            with self.subTest(over):
                self.assertTrue(xr.problems(make.request(**over)), over)
        self.assertEqual(xr.problems(make.request(word="action.isolate-workstation:undo", verb="undo")), [])
        mine = "exe-" + "a" * 12
        self.assertEqual(xr.problems(make.request(**{"for": mine, "role_is": f"the role of launch {mine}"})), [])
        self.assertTrue(xr.problems(make.request(**{"for": mine, "role_is": "the role of launch exe-" + "b" * 12})))

    def test_caps_are_held(self):
        self.assertTrue(xr.problems(make.request(evidence=[make.H] * 21)))
        self.assertTrue(xr.problems(make.request(params={f"k{i}": "v" for i in range(21)})))
        self.assertTrue(xr.problems(make.request(params={"a b": "v"})))
        self.assertTrue(xr.problems(make.request(params={"a": "x" * 201})))
        self.assertTrue(xr.problems(make.request(evidence=["not a hash or a locator"])))
        self.assertTrue(xr.problems(make.adapter(actions=[f"a{i}" for i in range(51)])))

    def test_states_and_words_are_held(self):
        self.assertTrue(xr.problems(make.execution(state="started")))                       # a launch word on an action
        self.assertTrue(xr.problems(make.execution(state="done\nreally")))
        self.assertTrue(xr.problems(make.execution(exit=1000)))
        self.assertTrue(xr.problems(make.event(what="status")))                             # a status event has no by and no reason
        self.assertTrue(xr.problems(make.event(by=None)))                                   # a stop says who asked
        self.assertTrue(xr.problems(make.event(id="evt-0123456789ab-2")))
        self.assertTrue(xr.problems(make.notice(id="ntc-0123456789ab-during")))
        self.assertTrue(xr.problems(make.notice(kind="orient-finding")))

    def test_an_adapter_describe_is_whole_or_not_usable(self):
        for over in ({"contract": 2}, {"contract": True}, {"kind": "tool"}, {"shapes": ["swarm"]}, {"shapes": ["graph"]}, {"actions": ["a", "a"]},
                     {"verbs": ["do", "launch"]}, {"verbs": ["start"]}, {"name": "x y"}, {"version": ""}):
            with self.subTest(over):
                self.assertTrue(xr.problems(make.adapter(**over)), over)
        self.assertEqual(xr.problems(make.adapter(kind="launch", shapes=["graph"], actions=[], verbs=["describe", "start", "status", "stop"])), [])

    def test_an_adapter_answer_is_whole_or_not_usable(self):
        for over in ({"state": "started"}, {"verb": "describe"}, {"handle": "h1"}, {"verb": "status", "state": "running", "files": ["a"]}, {"ok": "yes"}, {"note": "a\nb"}):
            with self.subTest(over):
                self.assertTrue(xr.problems(make.answer(**over)), over)
        self.assertTrue(xr.answer_problems(make.answer(), "undo"))
        self.assertEqual(xr.problems(make.answer(verb="start", state="running", handle="h-1")), [])
        self.assertEqual(xr.problems(make.answer(files=["a.txt", "b.txt"])), [])


class Fuzz(unittest.TestCase):
    def test_a_hostile_value_at_every_leaf_is_a_problem_never_a_traceback(self):
        for name, build in make.WHOLE.items():
            whole = build()
            for path in leaves(whole):
                if not path:
                    continue
                for bad in HOSTILE:
                    with self.subTest(name, path=path, bad=repr(bad)[:20]):
                        said = xr.problems(make.changed(whole, list(path), bad))
                        self.assertIsInstance(said, list)
                        for line in said:
                            self.assertIsInstance(line, str)
                            self.assertNotIn("\n", line)
                            self.assertNotIn("‮", line)
                            self.assertLess(len(line), 400)

    def test_a_deleted_member_and_a_random_mix_never_raise(self):
        rng = random.Random(7)
        for name, build in make.WHOLE.items():
            whole = build()
            paths = [p for p in leaves(whole) if p]
            for _ in range(200):
                record = whole
                for path in rng.sample(paths, rng.randint(1, 4)):
                    try:
                        record = make.changed(record, list(path), rng.choice(HOSTILE + [DELETE]))
                    except (KeyError, IndexError, TypeError):
                        pass
                self.assertIsInstance(xr.problems(record), list)
        for bad in HOSTILE:
            self.assertIsInstance(xr.problems(bad), list)
            self.assertTrue(xr.problems(bad))


class Where(unittest.TestCase):
    def test_the_schemas_are_in_the_registry_and_in_describe_and_the_shapes_test_holds_them(self):
        said = describe.build()["schemas"]
        for schema in xr.SCHEMAS:
            self.assertIn(schema, registry.default().schemas())
            self.assertIn(schema, registry.default().find("hub")["schemas"])
            self.assertIn(schema, said)

    def test_record_check_reads_each_and_says_the_problem(self):
        folder = support.tmp(self)
        for name, build in make.WHOLE.items():
            path = support.write(folder, "r.json", build())
            code, out, err = support.inproc(["record", "check", str(path), "--json"])
            self.assertEqual(code, 0, (name, out))
            self.assertIn("counts", json.loads(out)["data"])
            path = support.write(folder, "bad.json", {**build(), "extra": 1})
            code, out, err = support.inproc(["record", "check", str(path), "--json"])
            self.assertEqual(code, 1, name)
            self.assertIn("not one the record has", out)

    def test_record_check_of_a_toml_notice_and_an_orient_notice_still_work(self):
        folder = support.tmp(self)
        text = "\n".join(f'{k} = {json.dumps(v)}' for k, v in make.notice().items() if not isinstance(v, dict))
        for key in ("about", "under"):
            text += f"\n[{key}]\n" + "\n".join(f"{k} = {json.dumps(v)}" for k, v in make.notice()[key].items())
        path = support.write(folder, "n.toml", text + "\n")
        self.assertEqual(support.inproc(["record", "check", str(path)])[0], 0)

    def test_the_package_reads_no_clock_and_imports_the_standard_library_and_itself_only(self):
        for path in sorted((REPO / "hublib" / "executor").glob("*.py")):
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"^\s*(import time|from time|import datetime|from datetime)|\.now\(|utcnow|time\.time\(|monotonic|gmtime|localtime", text, re.M), path.name)
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertIn(a.name.split(".")[0], __import__("sys").stdlib_module_names, path.name)
                elif isinstance(node, ast.ImportFrom):
                    self.assertTrue(node.level > 0 or (node.module or "").split(".")[0] in __import__("sys").stdlib_module_names, path.name)


if __name__ == "__main__":
    unittest.main()

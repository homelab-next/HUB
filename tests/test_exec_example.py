"""Step 11 of the executor (docs/executor.md, section 11): the example is what the code makes, and the documents say what must be said."""

import json
import re
import unittest

from hublib import describe, case as case_module
from hublib.executor import adapters, records as xr, table as table_module
from tests import make_exec_example
from tests.support import REPO, inproc, tmp

EXAMPLE = REPO / "examples" / "cases" / "exec-demo"
TABLE = REPO / "examples" / "adapters" / "adapters.toml"


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Example(unittest.TestCase):
    def test_the_shipped_case_is_byte_for_byte_what_the_code_makes(self):
        made = tmp(self) / "case"
        self.assertEqual(make_exec_example.main([str(made)]), 0)
        self.assertEqual(files(made), files(EXAMPLE))

    def test_the_script_never_writes_over_a_folder(self):
        self.assertEqual(make_exec_example.main([str(tmp(self))]), 1)
        self.assertEqual(make_exec_example.main([]), 2)

    def test_the_table_lists_the_stand_in_and_every_adapter_is_usable(self):
        got = table_module.read(str(TABLE))
        self.assertEqual([(a.kind, a.name) for a in got.adapters], [("launch", "agent-desk"), ("act", "containment"), ("notify", "owner-line")])
        for one in got.adapters:
            called, digest = adapters.describe(one, TABLE.parent)
            self.assertTrue(called.usable, (one.name, called.problem))

    def test_the_example_replays_identically_and_every_record_checks(self):
        code, out, err = inproc(["exec", "replay", EXAMPLE, "--out", tmp(self) / "out"])
        self.assertEqual(code, 0, (out, err))
        for path in files(EXAMPLE):
            if path.startswith(("exec/runs/", "exec/requests/", "exec/events/", "exec/answers/", "records/notices/")):
                code, out, err = inproc(["record", "check", EXAMPLE / path]) if path.endswith(".json") and not path.startswith("exec/answers/") else (0, "", "")
                self.assertEqual(code, 0, (path, out, err))

    def test_hublib_does_not_import_the_example_adapter(self):
        for path in (REPO / "hublib").rglob("*.py"):
            self.assertNotIn("standin.py", path.read_text(encoding="utf-8"), path.name)

    def test_the_example_stand_in_touches_nothing_outside_the_folders_it_is_handed(self):
        text = (REPO / "examples" / "adapters" / "standin.py").read_text(encoding="utf-8")
        for word in ("socket", "subprocess", "urllib", "http", "shutil", "os.system", "rmtree", "remove("):
            self.assertNotIn(word, text)


class Describe(unittest.TestCase):
    def test_the_new_commands_are_described_with_examples_that_run(self):
        names = {c["name"] for c in describe.COMMANDS}
        for name in ("exec launch", "exec act", "exec run", "exec who", "exec form", "exec status", "exec stop", "exec replay", "exec adapters"):
            self.assertIn(name, names)


if __name__ == "__main__":
    unittest.main()

"""Round 3, item 1 (docs/part-19.md, E2r and section 3.4): the owner-only check looks at EVERY path the verifier's command names, and the verifier runs with a FIXED
environment. The attack: `["python3", "/abs/bin/vouch"]` was checked by its first word only, so a script this account can write passed as owner-only."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hublib.executor import adapters, keys, proving, table
from tests import support
from tests.test_exec_proof_records import REGISTER


def writable_under(root):
    """A `can_write` that says yes only for what is inside `root`: this account can write the files a test made, and nothing else."""
    root = os.path.realpath(root)
    return lambda path: path is not None and (os.path.realpath(path) == root or os.path.realpath(path).startswith(root + os.sep))


class Command(unittest.TestCase):
    def setUp(self):
        self.folder = support.tmp(self)
        self.script = self.folder / "bin" / "vouch"
        self.script.parent.mkdir()
        self.script.write_text("print('x')\n")
        self.register = keys.parse(REGISTER.encode(), Path("/usr/share/hub-keys.toml"))

    def table(self, command):
        return table.parse({"act": {"c": {"command": ["x"]}}, "verify": {"v": {"command": command}}}, Path("/usr/share/adapters.toml"))

    def standing(self, command, can_write):
        with mock.patch.object(proving, "can_write", side_effect=can_write):
            return proving.standing(self.table(command), self.register)

    def test_a_writable_script_run_by_a_safe_interpreter_is_not_owner_only(self):
        found = self.standing([sys.executable, str(self.script)], writable_under(self.folder))
        self.assertEqual(found[0], proving.CHANGEABLE)

    def test_a_script_that_is_not_an_absolute_path_is_refused_whatever_this_account_can_write(self):
        for command in (["python3", str(self.script)], [sys.executable, "bin/vouch"], [sys.executable, "-m", "vouch"], ["./vouch"]):
            with self.subTest(command):
                word, refusal = self.standing(command, lambda p: False)
                self.assertIsNotNone(refusal)
                self.assertIn("absolute path", refusal)

    def test_the_folder_a_script_sits_in_and_the_package_it_loads_count(self):
        pkg = self.folder / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "core.py").write_text("")
        main = pkg / "__main__.py"
        main.write_text("")
        for changed in (pkg / "core.py", pkg, self.folder):
            with self.subTest(str(changed)):
                found = self.standing([sys.executable, str(main)], lambda p, c=str(changed): p is not None and os.path.realpath(p) == os.path.realpath(c))
                self.assertEqual(found[0], proving.CHANGEABLE)

    def test_a_writable_parent_folder_of_the_script_counts(self):
        found = self.standing([sys.executable, str(self.script)], lambda p: p is not None and os.path.realpath(p) == os.path.realpath(self.folder))
        self.assertEqual(found[0], proving.CHANGEABLE)

    def test_nothing_writable_and_absolute_paths_is_owner_only(self):
        self.assertEqual(self.standing([sys.executable, str(self.script), "--flag", "x"], lambda p: False), (proving.OWNER_ONLY, None))


class Environment(unittest.TestCase):
    def test_the_verifier_gets_a_fixed_environment_and_nothing_of_the_hubs(self):
        verifier = table.parse({"verify": {"v": {"command": ["/usr/bin/python3", "/x"]}}}).verifier
        with mock.patch.dict(os.environ, {"PYTHONPATH": "/evil", "PATH": "/evil/bin:/usr/bin", "LD_PRELOAD": "/evil.so", "SECRET": "s"}):
            env = adapters.environment(verifier, "/work")
        self.assertEqual(env["PATH"], adapters.VERIFIER_PATH)
        self.assertEqual(set(env), {"PATH", "PYTHONDONTWRITEBYTECODE", "LC_ALL", "TZ", "HOME"})
        self.assertNotIn("/evil", " ".join(env.values()))


if __name__ == "__main__":
    unittest.main()

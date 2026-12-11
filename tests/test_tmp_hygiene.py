"""The tests leave nothing behind: every temporary folder is made by tests.support.tmp, which removes it by its exact path."""
import ast
import os
import subprocess
import sys
import unittest

from .support import REPO, tmp

# the contract test is the family's file, copied unchanged; its own context manager removes what it makes
FAMILY_FILES = ("test_contract.py",)
FORBIDDEN = {"mkdtemp", "mkstemp", "TemporaryDirectory", "NamedTemporaryFile", "gettempdir", "mktemp", "rmtree", "unlink", "rmdir", "removedirs"}
TEMP_PLACE = r"^(/tmp|/dev/shm|/var/tmp)\b"
SLICE = ("tests.test_phasedoc", "tests.test_records", "tests.test_inputs", "tests.test_conformance")


class Hygiene(unittest.TestCase):
    def test_no_test_makes_or_removes_a_folder_except_through_the_helper(self):
        """Only tests/support.py imports tempfile or calls what makes or removes a folder; no test names a temporary place."""
        for path in sorted((REPO / "tests").rglob("*.py")):
            if path.name in FAMILY_FILES or path.name == "support.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            with self.subTest(str(path.relative_to(REPO))):
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        self.assertFalse({"tempfile", "shutil", "glob", "fnmatch"} & {a.name for a in node.names})
                    elif isinstance(node, ast.ImportFrom):
                        self.assertNotIn(node.module, ("tempfile", "shutil", "glob", "fnmatch"))
                    elif isinstance(node, ast.Attribute):
                        self.assertNotIn(node.attr, FORBIDDEN, f"line {node.lineno}")
                    elif isinstance(node, ast.Name):
                        self.assertNotIn(node.id, FORBIDDEN, f"line {node.lineno}")
                    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.assertNotRegex(node.value, TEMP_PLACE, f"line {node.lineno}")

    def test_the_library_makes_no_temporary_folder(self):
        for path in sorted((REPO / "hublib").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path.name):
                if path.name == "proving.py":                          # round 3: the one module that makes the fresh 0700 folder of a verify call, and removes exactly that folder
                    self.assertEqual(sorted(w for w in ("tempfile", "mkdtemp", "TemporaryDirectory") if w in text), ["mkdtemp", "tempfile"])
                    self.assertEqual(text.count("rmtree("), 1)
                    continue
                for word in ("tempfile", "mkdtemp", "rmtree", "TemporaryDirectory"):
                    self.assertNotIn(word, text)

    def test_the_helper_makes_one_kind_of_folder(self):
        tree = ast.parse((REPO / "tests" / "support.py").read_text(encoding="utf-8"))
        made = [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in FORBIDDEN and n.attr != "rmtree"]
        self.assertEqual(made, ["mkdtemp"])
        self.assertNotRegex((REPO / "tests" / "support.py").read_text(encoding="utf-8"), r"rmtree\([^)]*[*]|glob")

    def test_a_slice_of_the_suite_leaves_the_temporary_folder_empty(self):
        work = tmp(self)
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(REPO), "TMPDIR": str(work), "HUB_FUZZ": "3"}
        done = subprocess.run([sys.executable, "-B", "-m", "unittest", *SLICE], cwd=REPO, env=env, capture_output=True,
                              timeout=900)
        self.assertEqual(done.returncode, 0, done.stderr.decode("utf-8")[-2000:])
        self.assertEqual(os.listdir(work), [])

    def test_the_helper_removes_a_folder_when_its_test_ends(self):
        class Probe(unittest.TestCase):
            made = None

            def test_it(self):
                Probe.made = tmp(self)
                (Probe.made / "x").write_text("x", encoding="utf-8")

        result = unittest.TestResult()
        Probe("test_it").run(result)
        self.assertTrue(result.wasSuccessful())
        self.assertFalse(Probe.made.exists())


if __name__ == "__main__":
    unittest.main()

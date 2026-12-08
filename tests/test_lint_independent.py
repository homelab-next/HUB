"""The checker shares nothing with any library: the standard library only, no hublib module, no network or process
library, no eval or exec, no clock, no writing. (The tests' temporary folders are guarded by tests/test_tmp_hygiene.py.)"""
import ast
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LINT = os.path.join(REPO, "hublib", "lint.py")

FORBIDDEN_MODULES = {"socket", "socketserver", "ssl", "select", "selectors", "http", "urllib", "ftplib", "smtplib", "poplib",
                     "imaplib", "telnetlib", "xmlrpc", "asyncio", "subprocess", "multiprocessing", "ctypes", "pty", "webbrowser",
                     "signal", "threading", "concurrent", "time", "sched", "shutil", "tempfile", "random"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "import_module", "system", "popen", "spawnl", "spawnv", "execv",
                   "execl", "fork", "now", "today", "utcnow", "fromtimestamp", "mkdtemp", "mkstemp", "remove", "unlink",
                   "rmtree", "rename", "write_text", "write_bytes"}


def imported_roots(tree):
    roots = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots += [(a.name.split(".")[0], 0) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            roots.append(((node.module or "").split(".")[0], node.level))
    return roots


class Independent(unittest.TestCase):
    def setUp(self):
        with open(LINT, encoding="utf-8") as fh:
            self.tree = ast.parse(fh.read())

    def test_only_the_standard_library_is_imported(self):
        for name, level in imported_roots(self.tree):
            with self.subTest(name):
                self.assertEqual(level, 0, "a relative import")
                self.assertIn(name, sys.stdlib_module_names)
                self.assertNotEqual(name, "hublib")

    def test_no_network_process_or_clock_library(self):
        for name, _ in imported_roots(self.tree):
            self.assertNotIn(name, FORBIDDEN_MODULES)

    def test_no_eval_exec_clock_or_writing_call(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
                if name == "compile" and isinstance(fn, ast.Attribute):
                    continue  # re.compile
                self.assertNotIn(name, FORBIDDEN_CALLS)
                if name == "open":
                    mode = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == "mode"), None)
                    self.assertTrue(isinstance(mode, ast.Constant) and mode.value == "rb", "the checker only reads, in binary")

    def test_it_names_no_other_module_of_the_package(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotRegex(node.value, r"\bhublib\.(?!lint\b)\w+")

    def test_importing_it_pulls_in_no_other_hublib_module(self):
        code = ("import sys; import hublib.lint; "
                "print(sorted(m for m in sys.modules if m.startswith('hublib') and m not in ('hublib', 'hublib.lint')))")
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=REPO, capture_output=True, timeout=60,
                              env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": REPO})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode().strip(), "[]")

    def test_the_public_functions_exist(self):
        names = {n.name for n in self.tree.body if isinstance(n, ast.FunctionDef)}
        for fn in ("read_document", "canonical", "data_hash", "item_hash", "check_text", "check_file", "check_with_inputs",
                   "check_record", "main"):
            self.assertIn(fn, names)


if __name__ == "__main__":
    unittest.main()

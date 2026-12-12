"""An installed `hub` must have every subpackage of hublib: pyproject.toml lists them all (it failed with ModuleNotFoundError when `hublib.doers` and `hublib.executor` were left out)."""

import subprocess
import sys
import tomllib
import unittest
import zipfile
from pathlib import Path

from tests import support

REPO = Path(__file__).resolve().parent.parent


class Packaging(unittest.TestCase):
    def test_every_package_of_hublib_is_listed(self):
        listed = set(tomllib.loads((REPO / "pyproject.toml").read_text())["tool"]["setuptools"]["packages"])
        found = {".".join(p.parent.relative_to(REPO).parts) for p in (REPO / "hublib").rglob("__init__.py")}
        self.assertIn("hublib", found)
        self.assertEqual(found - listed, set(), "packages missing from pyproject.toml")

    def test_a_built_wheel_holds_every_package_where_setuptools_can_build_one(self):
        try:
            import setuptools  # noqa: F401
        except ImportError:
            self.skipTest("setuptools is not installed")
        out = support.tmp(self)
        source = out / "src"
        subprocess.run(["cp", "-r", str(REPO), str(source)], check=True)                 # the build writes beside the sources: a copy
        done = subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-q", "-w", str(out / "whl"), str(source)],
                              capture_output=True, text=True, timeout=300)
        if done.returncode != 0:
            self.skipTest("a wheel could not be built here: " + done.stderr[-200:])
        names = zipfile.ZipFile(next((out / "whl").glob("*.whl"))).namelist()
        for package in ("hublib/__init__.py", "hublib/doers/__init__.py", "hublib/executor/__init__.py"):
            self.assertIn(package, names)


if __name__ == "__main__":
    unittest.main()

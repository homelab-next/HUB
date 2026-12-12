"""FAMILY_PRIVATE_DIR is the fallback of `--context`, read in one place; `--context` wins; unset, everything is as it was."""
import os
import unittest
from unittest import mock

from hublib import private
from .support import EXAMPLES, REPO, inproc, run, tmp

TABLE = REPO / "examples" / "adapters" / "adapters.toml"


class Folder(unittest.TestCase):
    def test_the_argument_wins_the_variable_is_the_fallback(self):
        self.assertEqual(private.folder("a", {"FAMILY_PRIVATE_DIR": "b"}), "a")
        self.assertEqual(private.folder(None, {"FAMILY_PRIVATE_DIR": "b"}), "b")
        self.assertIsNone(private.folder(None, {}))
        self.assertIsNone(private.folder(None, {"FAMILY_PRIVATE_DIR": ""}))

    def test_the_tests_do_not_see_the_real_variable(self):
        self.assertNotIn("FAMILY_PRIVATE_DIR", os.environ)


class Reading(unittest.TestCase):
    def setUp(self):
        self.ctx, self.other = tmp(self), tmp(self)
        (self.ctx / "hub").mkdir()
        (self.ctx / "hub" / "adapters.toml").write_bytes(TABLE.read_bytes())
        self.argv = ["exec", "adapters", "--json"]

    def test_with_the_variable_unset_nothing_is_read(self):
        none = inproc(self.argv)
        self.assertEqual(inproc([*self.argv, "--context", self.other]), none)
        with mock.patch.dict(os.environ, {"FAMILY_PRIVATE_DIR": ""}):
            self.assertEqual(inproc(self.argv), none)

    def test_the_variable_reads_hub_of_the_folder_as_the_argument_does(self):
        by_argument = inproc([*self.argv, "--context", self.ctx])
        self.assertNotEqual(by_argument, inproc(self.argv))
        with mock.patch.dict(os.environ, {"FAMILY_PRIVATE_DIR": str(self.ctx)}):
            self.assertEqual(inproc(self.argv), by_argument)
            # the argument wins: a folder with no table says there is none
            self.assertEqual(inproc([*self.argv, "--context", self.other]), inproc_unset(self.argv))

    def test_a_fresh_process_takes_the_variable_too(self):
        by_argument = run([*self.argv, "--context", self.ctx])
        self.assertEqual(run(self.argv, env={"FAMILY_PRIVATE_DIR": str(self.ctx)}), by_argument)


def inproc_unset(argv):
    with mock.patch.dict(os.environ):
        os.environ.pop("FAMILY_PRIVATE_DIR", None)
        return inproc(argv)

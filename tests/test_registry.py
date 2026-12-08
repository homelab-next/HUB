import json
import os
import re
import subprocess
import sys
import unittest

from hublib import registry
from .support import REPO

SIBLINGS = REPO.parent
OWN = re.compile(r"[a-z][a-z0-9]*-[a-z0-9-]+/[1-9][0-9]*")


class Registry(unittest.TestCase):
    def setUp(self):
        self.reg = registry.load()

    def test_every_module_of_the_family(self):
        want = {"hunt", "clear", "harden", "assess", "s2t", "learn", "asq", "goals", "loadout", "detect", "publish", "plans",
                "dissect", "eval", "hub", "path", "case", "notes"}
        self.assertEqual(set(self.reg.modules), want)

    def test_strat2task_is_an_alias_of_s2t(self):
        self.assertIs(self.reg.find("strat2task"), self.reg.find("s2t"))
        self.assertEqual(self.reg.find("strat2task")["token"], "s2t")
        self.assertIn("strat2task", self.reg.find("s2t")["aliases"])

    def test_every_module_has_aliases_and_a_valid_token(self):
        for token, module in self.reg.modules.items():
            with self.subTest(token):
                self.assertIsInstance(module["aliases"], list)
                self.assertRegex(token, registry.TOKEN)
                self.assertIn(module["status"], ("built", "outline", "reference"))
                for shape in module["kinds"].values():
                    re.compile(shape)

    def test_no_name_is_held_twice(self):
        with self.assertRaises(ValueError):
            registry.Registry([{**self.reg.modules["hunt"]}, {**self.reg.modules["hunt"]}])

    def test_the_shapes(self):
        self.assertTrue(self.reg.id_shape("hunt", "plan").fullmatch("T1003.001"))
        self.assertIsNone(self.reg.id_shape("hunt", "plan").fullmatch("t1003"))
        self.assertTrue(self.reg.id_shape("strat2task", "effect").fullmatch("E-01"))
        self.assertTrue(self.reg.id_shape("eval", "row").fullmatch("ROW-plans-PLN-0001"))       # A7: eval and learn kinds
        self.assertTrue(self.reg.id_shape("learn", "lead").fullmatch("LED-0001"))
        self.assertIsNone(self.reg.id_shape("learn", "lead").fullmatch("LED-1"))
        self.assertIn("eval-ledger/1", self.reg.schemas())
        self.assertIn("improvement/1", self.reg.schemas())
        for kind in ("row", "measure-row", "objective", "word", "rule"):
            self.assertIn(kind, self.reg.find("eval")["kinds"])
        for kind in ("lead", "look", "proposal"):
            self.assertIn(kind, self.reg.find("learn")["kinds"])
        self.assertIsNone(self.reg.id_shape("nosuch", "x"))

    def test_the_languages_and_the_two_outside_python(self):
        self.assertEqual(self.reg.find("path")["language"], "typescript")
        self.assertEqual(self.reg.find("case")["language"], "typescript")
        self.assertEqual(self.reg.find("eval")["status"], "built")

    def test_the_schemas(self):
        for needed in ("library-answer/1", "phase-document/1", "phase-decision/1", "hunt-outcome/1", "s2t-tasking/2"):
            self.assertIn(needed, self.reg.schemas())

    def test_the_file_is_public_text_only(self):
        text = registry.DATA.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"https?://")


DROPPED_IN_3 = {"eval": {"found"}}
DROPPED_IN_4 = {"eval": {"before"}}


class AgreesWithTheSiblings(unittest.TestCase):
    """Where a sibling is beside the repository, its describe says what the registry says. Nothing is written there."""

    def test_each_sibling(self):
        reg = registry.load()
        ran = 0
        for token, module in sorted(reg.modules.items()):
            sibling = SIBLINGS / module["name"]
            if module["language"] != "python" or module["status"] != "built" or token in ("hub",) or not (sibling / module["package"]).is_dir():
                continue
            with self.subTest(token):
                env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
                done = subprocess.run([sys.executable, "-B", "-m", module["package"], "describe", "--json"], cwd=sibling,
                                      capture_output=True, env=env, timeout=120)
                if done.returncode != 0:
                    self.skipTest(f"{token}: describe did not run here")
                said = json.loads(done.stdout)
                ran += 1
                self.assertEqual(said["library"], token)
                own = sorted(s for s in said["schemas"] if s.startswith(token + "-") and not s.startswith("library-"))
                self.assertEqual(own, sorted(s for s in module["schemas"] if s.startswith(token + "-")))
                phase = said.get("phase")
                if isinstance(phase, dict) and phase.get("id_shape"):
                    # A7: the library's `phase` block is the source of its kinds; the registry is the family's copy of it (a library's
                    # describe may say a shape in words: the kinds are compared, and each library holds its regular expressions equal)
                    # a sibling that still follows an older revision may list a kind that revision 3 dropped (C4: EVAL's `found`)
                    left = set(phase["id_shape"]) - set(module["kinds"])
                    if said.get("part17_revision", 0) < 3:
                        left -= DROPPED_IN_3.get(token, set())
                    if said.get("part17_revision", 0) < 4:
                        left -= DROPPED_IN_4.get(token, set())      # D2: EVAL's `before`
                    self.assertEqual(left, set())
                else:
                    kinds = said.get("vocab", {}).get("kinds", [])
                    words = sorted(k["word"] if isinstance(k, dict) else k for k in kinds)
                    self.assertEqual(words, sorted(module["kinds"]))
        if not ran:
            self.skipTest("no sibling is beside this repository")


if __name__ == "__main__":
    unittest.main()

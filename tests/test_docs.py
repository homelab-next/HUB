"""Every command the README shows runs with the exit it says; the docs name what they must; no machine path in them."""
import re
import shlex
import tomllib
import unittest

from hublib import __version__, conformance, describe, lint, phasedoc
from .conformance import story
from .support import REPO, run, tmp, write


def commands():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    for block in re.findall(r"```sh\n(.*?)```", text, re.S):
        for line in block.splitlines():
            if line.startswith("hub "):
                said, _, comment = line.partition("#")
                want = re.search(r"exit (\d)", comment)
                yield shlex.split(said)[1:], int(want.group(1)) if want else 0


class Readme(unittest.TestCase):
    def test_every_command_runs_with_the_exit_it_says(self):
        found = list(commands())
        self.assertGreaterEqual(len(found), 12)
        for argv, want in found:
            with self.subTest(argv=argv):
                code, out, err = run(argv)
                self.assertEqual(code, want, err)
                self.assertNotIn("Traceback", out + err)

    def test_every_command_of_the_tool_is_in_the_readme(self):
        text = (REPO / "README.md").read_text(encoding="utf-8")
        for command in describe.COMMANDS:
            self.assertIn(f"hub {command['name']}", text, command["name"])

    def test_it_says_what_it_is_and_that_it_acts_on_nothing(self):
        first = " ".join((REPO / "README.md").read_text(encoding="utf-8").split("## Use")[0].split())
        for words in ("takes no action", "runs no loop and executes nothing", "slice 1 of 4", "docs/notes.md", "Apache-2.0"):
            self.assertIn(words, first)

    def test_five_steps(self):
        text = (REPO / "README.md").read_text(encoding="utf-8").split("five steps")[1].split("## Tests")[0]
        self.assertEqual(len(re.findall(r"^[1-5]\. ", text, re.M)), 5)


class Docs(unittest.TestCase):
    def read(self, name):
        return (REPO / "docs" / name).read_text(encoding="utf-8")

    def test_no_file_holds_a_machine_path(self):
        for name in ("README.md",):
            self.assertIsNone(re.search("/" + "home" + "/|/" + "Users" + "/|/dev" + "/shm", (REPO / name).read_text(encoding="utf-8")))
        for name in ("adopting.md", "testing.md", "notes.md"):
            self.assertIsNone(re.search("/" + "home" + "/|/" + "Users" + "/|/dev" + "/shm", self.read(name)), name)

    def test_adopting_names_every_key_every_kit_rule_and_every_describe_key(self):
        text = self.read("adopting.md")
        for key in phasedoc.KEYS:
            self.assertIn(f"`{key}`", text, key)
        for rule in conformance.RULES:
            self.assertIn(f"`{rule}`", text, rule)
        for key in describe.PHASE_KEYS:
            self.assertIn(f"`{key}`", text, key)
        for word in ("phase", "--made-at", "--out", "--case", "--json"):
            self.assertIn(word, text)

    def test_the_complete_minimal_example_is_what_the_code_makes_and_both_checkers_pass_it(self):
        text = self.read("adopting.md").split("### A complete minimal example")[1].split("## 4. What `describe")[0]
        ledger = re.search(r"```toml\n(.*?)\n```", text, re.S).group(1) + "\n"
        document = re.search(r"````markdown\n(.*?)\n````", text, re.S).group(1) + "\n"
        folder = tmp(self)
        made_ledger, made_document = story.minimal_example(folder)
        self.assertEqual((ledger, document), (made_ledger, made_document))
        for word in ("`legend: true`" if False else "How to read this", '"shown"', '"measure"', "ledger-row"):
            self.assertIn(word, document)
        for word in ('"lane"', '"for"', '"member"'):
            self.assertIn(word, document)
        path = write(folder, "NOTES_20261208T090000Z.md", document)
        reg = phasedoc.registry_module.default()
        self.assertEqual(phasedoc.check(path, [folder / "records"], registry=reg, names=[]), ([], []))
        self.assertEqual(lint.check_with_inputs(str(path), [str(folder / "records")], reg.table()), ([], []))

    def test_the_three_ways_to_continue_are_what_the_code_makes_and_both_checkers_pass_them(self):
        text = self.read("adopting.md").split("### Revise, incorporate, supersede")[1].split("## 4. What `describe")[0]
        blocks = re.findall(r"#### \w+: `(.*?)`\n\nInputs: (.*?)\.\n\n````markdown\n(.*?)\n````", text, re.S)
        folder = tmp(self)
        made = story.mode_examples(folder / "x") if (folder / "x").mkdir() is None else None
        self.assertEqual([b[0] for b in blocks], [made[m][1] for m in ("revise", "incorporate", "supersede")])
        reg = phasedoc.registry_module.default()
        for (name, inputs_, document), mode in zip(blocks, ("revise", "incorporate", "supersede")):
            with self.subTest(mode):
                self.assertEqual(document + "\n", made[mode][2])
                self.assertEqual(re.findall(r"`(.*?)`", inputs_), list(made[mode][0]))
                where = folder / mode
                paths = [write(where, n, t) for n, t in made[mode][0].items()]
                doc = write(where, name, made[mode][2])
                self.assertEqual(phasedoc.check(doc, paths, registry=reg, names=[]), ([], []))
                self.assertEqual(lint.check_with_inputs(str(doc), [str(p) for p in paths], reg.table()), ([], []))

    def test_the_notes_have_their_heading_and_one_list(self):
        text = self.read("notes.md")
        self.assertIn("Points settled while building", text)
        self.assertGreaterEqual(len(re.findall(r"^\| [BC]\d+", text, re.M)), 40)         # the one table of the two lists

    def test_testing_says_how_to_run_the_suite_and_the_fuzz(self):
        text = self.read("testing.md")
        for word in ("python3 -m unittest discover -t . -s tests", "HUB_FUZZ", "HUB_FUZZ_START", "tests/support.py", "tests/make_examples.py"):
            self.assertIn(word, text)

    def test_the_contract_is_here_in_two_files(self):
        self.assertIn("The library contract", self.read("contract.md"))
        self.assertIn("part 17: phase documents", self.read("contract-17.md"))

    def test_the_package_version_is_the_projects(self):
        with open(REPO / "pyproject.toml", "rb") as handle:
            self.assertEqual(tomllib.load(handle)["project"]["version"], __version__)


if __name__ == "__main__":
    unittest.main()

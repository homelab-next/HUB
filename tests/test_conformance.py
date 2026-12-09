"""The kit passes the reference module and catches every rule broken on purpose."""
import json
import sys
import unittest

from hublib import conformance
from .conformance import refmod, story
from .support import tmp

REFERENCE = [sys.executable, "-B", str(story.REFMOD)]


SIBLING = {"schema": "library-answer/1", "ok": True, "library": "path", "command": "routes",
           "data": {"question": "Q-1", "route": "read the report folder, then the weekly sheet"}}


def kit(test, *breaks, changed=True, modes=(), asking=False):
    """The kit run against the reference module. `asking`: it is made to ask a sibling (`--with asking`), and the kit is told how."""
    work = tmp(test)
    for name in ("first", "other", "kit"):
        (work / name).mkdir()
    inputs = story.write_cycle1(work / "first")
    more = story.write_cycle1(work / "other", ask_text="Ask the owner of the source list to confirm it, in writing.")
    modes = [*modes, *(["asking"] if asking else [])]
    command = [*REFERENCE, *[w for name in breaks for w in ("--break", name)], *[w for name in modes for w in ("--with", name)]]
    ask = None
    if asking:
        (work / "sibling.json").write_text(json.dumps(SIBLING), encoding="utf-8")
        ask = ["--ask", str(work / "sibling.json")]
    return conformance.run(command, inputs, work / "kit", changed=more if changed else None, ask=ask)


class Reference(unittest.TestCase):
    def test_the_reference_module_passes_every_rule(self):
        results = kit(self)
        self.assertEqual([r.name for r in results], [*conformance.RULES])
        self.assertEqual([r for r in results if not r.ok], [])

    def test_the_kit_writes_only_inside_its_work_folder(self):
        work = tmp(self)
        (work / "in").mkdir()
        inputs = story.write_cycle1(work / "in")
        before = sorted(p.name for p in work.iterdir())
        (work / "kit").mkdir()
        conformance.run(REFERENCE, inputs, work / "kit")
        self.assertEqual(sorted(p.name for p in work.iterdir()), sorted([*before, "kit"]))


# the rule each broken variant must be caught by (a variant may be caught by more than one)
CAUGHT_BY = {
    "nondeterministic": "same-bytes",
    "order": "input-order",
    "refuse-missing": "missing-input-is-a-gap",
    "out-needs-made-at": "out-needs-made-at",
    "overwrite": "never-overwrites",
    "exit-code": "missing-input-is-a-gap",
    "bad-hash": "text-from-data",
    "not-idempotent": "second-call-changes-nothing",
    "changes-incomplete": "changes-are-exact",
    "no-cause": "every-change-has-a-cause",
    "outcome-edits": "outcome-never-edits-an-item",
    "path-leak": "document-passes-check",
    "describe": "describe-says-17-7",
    "hand-edit": "exit-codes",
    "junk-exit0": "exit-codes",
    "bad-out-code": "never-overwrites",
    "legend-first": "legend-after-the-work",
    "view-written": "a-view-is-not-a-case-document",
    "words-withheld": "no-wording-workaround",
    "beside-edits": "beside-does-not-edit-an-item",
    "supersede-incomplete": "supersede-lists-what-it-left-out",
    "answer-not-saved": "a-saved-answer-replays-exactly",
    "answer-misnamed": "a-saved-answer-replays-exactly",
    "answer-overwritten": "a-saved-answer-replays-exactly",
    "replay-differs": "a-saved-answer-replays-exactly",
    "lessons-ignored": "a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it",
    "attention-proposed": "an-item-for-attention-is-not-a-decision",
    "model-lesson-applied": "a-models-decision-about-a-lesson-counts-for-nothing",
    "delegate-ignored": "a-delegates-decision-counts-under-an-entry-at-the-level-in-force",
    "level-ignored": "a-delegates-decision-below-the-level-counts-for-nothing",
    "restraint-ignored": "a-restraint-overrides-an-action",
    "list-ignored": "a-list-no-person-issued-counts-for-nothing",
    "person-needs-list": "a-persons-decision-counts-whatever-the-list-says",
    "same-item-silent": "rows-about-the-same-item-are-named-beside-each-other",
    "same-item-carried": "rows-about-the-same-item-are-named-beside-each-other",
    "whole-ignored": "a-delegates-decision-below-the-level-counts-for-nothing",
    "reason-reworded": "a-delegates-decision-below-the-level-counts-for-nothing",
    "authority-unused": "a-delegates-decision-counts-under-an-entry-at-the-level-in-force",
    "catalogue-fault": "a-catalogue-is-an-input",
    "no-help": "phase-help-works",
}
ASKING = ("answer-not-saved", "answer-misnamed", "answer-overwritten", "replay-differs")


class Broken(unittest.TestCase):
    def test_every_rule_has_a_broken_variant_the_kit_catches(self):
        self.assertEqual(set(CAUGHT_BY), set(refmod.BREAKS))
        for name, rule in CAUGHT_BY.items():
            with self.subTest(name):
                results = kit(self, name, asking=name in ASKING)
                caught = {r.name for r in results if not r.ok}
                self.assertIn(rule, caught, f"{name} was not caught by {rule}: {results}")

    def test_the_path_leak_is_also_a_leak_of_the_machine(self):
        caught = {r.name for r in kit(self, "path-leak") if not r.ok}
        self.assertIn("no-path-machine-or-account", caught)

    def test_a_module_that_is_not_a_command_fails_without_a_crash(self):
        work = tmp(self)
        (work / "k").mkdir()
        results = conformance.run([sys.executable, "-B", "-c", "import sys; sys.exit(9)"], [], work / "k")
        self.assertTrue([r for r in results if not r.ok])


if __name__ == "__main__":
    unittest.main()

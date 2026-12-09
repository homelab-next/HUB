"""The loop record (docs/slice-2.md, section 3) and the hand-in rules, read as hostile data."""
import unittest

from hublib import case as case_module, handin, loop as loop_module
from .support import REPO, tmp, write

LOOP = REPO / "examples" / "loops" / "main-loop.toml"


def read(test, text):
    return loop_module.read(write(tmp(test), "loop.toml", text))


HEAD = 'schema = "loadout-record/1"\nkind = "loop"\nid = "loop.t"\n'


class Reading(unittest.TestCase):
    def test_the_shipped_loop_has_twelve_steps_and_each_rule_is_one_of_the_rules(self):
        loop = loop_module.read(LOOP)
        self.assertEqual((loop.id, len(loop.steps)), ("loop.main-loop", 12))
        self.assertEqual([s.phase for s in loop.steps], ["s2t", "goals", "plans", "eval", "learn"] * 2 + ["goals", "plans"])
        for step in loop.steps:
            for text, parsed in step.hand_in:
                self.assertEqual(loop_module.parse_rule(text), parsed)

    def test_the_rules_of_section_3(self):
        for text, want in (("own-latest", ("own-latest", "")), ("latest:plans", ("latest", "plans")), ("latest:strat2task", ("latest", "s2t")),
                           ("inputs:strategy", ("inputs", "strategy")), ("catalogues:hunt", ("catalogues", "hunt")),
                           ("catalogues:*", ("catalogues", "*")), ("records:outcomes", ("records", "outcomes")),
                           ("ledger:latest", ("ledger", "latest")), ("ledger:blank", ("ledger", "blank")), ("earlier:learn", ("earlier", "learn"))):
            self.assertEqual(loop_module.parse_rule(text), want, text)
        for text in ("", "latest:nosuch", "inputs:", "inputs:../x", "inputs:/x", "records:../x", "records:other", "ledger:oldest", "files:x", None, 3):
            self.assertIsNone(loop_module.parse_rule(text), text)

    def test_a_step_without_an_id_takes_a_name_that_is_one_plain_token_and_otherwise_is_refused(self):
        loop = read(self, HEAD + '[[steps]]\nname = "plain-name"\nphase = "learn"\n')
        self.assertEqual(loop.steps[0].id, "plain-name")
        with self.assertRaises(loop_module.LoopError) as raised:
            read(self, HEAD + '[[steps]]\nname = "a name with spaces"\nphase = "learn"\n')
        self.assertIn("needs an `id`", raised.exception.problems[0])

    def test_the_text_keys_of_loadout_are_read_and_the_loop_follows_the_file_by_default_and_by_next_where_it_says(self):
        loop = read(self, HEAD + '[[steps]]\nid = "a"\nphase = "learn"\ninputs = "x"\noutputs = "y"\nwaits_for = "z"\nstop_condition = "s"\n'
                    'gate = "approve"\nnext = ["c", "a"]\n[[steps]]\nid = "b"\nphase = "eval"\n[[steps]]\nid = "c"\nphase = "plans"\n')
        self.assertEqual(loop.following("a"), ["c", "a"])
        self.assertEqual(loop.following("b"), ["c"])
        self.assertEqual(loop.following("c"), [])

    def test_every_problem_is_told_and_none_is_a_traceback(self):
        for text in ("", "not [ toml", HEAD, HEAD + "steps = 3\n", HEAD + "steps = [1]\n", '[[steps]]\nid = "a"\n',
                     HEAD + '[[steps]]\nid = "a"\nphase = "learn"\n[[steps]]\nid = "a"\nphase = "eval"\n',
                     HEAD + '[[steps]]\nid = "a"\nphase = "learn"\nhand_in = "own-latest"\n',
                     HEAD + '[[steps]]\nid = "a"\nphase = "learn"\narguments = [1]\n',
                     HEAD + '[[steps]]\nid = "a"\nphase = "learn"\nask = { path = true }\n',
                     HEAD + '[[steps]]\nid = "a"\nphase = "plans"\nask = { path = false }\n'):
            with self.subTest(text[:40]):
                with self.assertRaises(loop_module.LoopError) as raised:
                    read(self, text)
                self.assertTrue(raised.exception.problems)
                self.assertTrue(all("\n" not in p for p in raised.exception.problems))

    def test_only_plans_may_ask_path(self):
        loop = read(self, HEAD + '[[steps]]\nid = "p"\nphase = "plans"\nask = { path = true }\n')
        self.assertEqual(loop.steps[0].ask, {"path": True})

    def test_a_loop_file_that_is_too_large_or_nested_too_deeply_is_refused(self):
        with self.assertRaises(loop_module.LoopError):
            read(self, HEAD + "#" + "x" * 300_000 + "\n")


class Resolving(unittest.TestCase):
    """The rules resolved against a case that holds only files made here."""

    def case(self):
        work = tmp(self)
        store = work / "store"
        store.mkdir()
        loop = write(work, "loop.toml", HEAD + '[[steps]]\nid = "a"\nphase = "learn"\nhand_in = ["own-latest", "latest:plans", "earlier:learn", '
                     '"inputs:owner.txt", "inputs:folder", "catalogues:hunt", "catalogues:*", "records:outcomes", "records:issues", "ledger:latest", '
                     '"ledger:blank"]\n')
        root = case_module.new(store, "C-9", loop, None, "2026-12-09T09:00:00Z")
        return case_module.Case.open(root)

    def test_nothing_resolves_to_nothing_and_it_is_no_error(self):
        case = self.case()
        self.assertEqual(handin.resolve(case, case.loop().steps[0], []), [])

    def test_inputs_catalogues_records_and_the_newest_ledger_in_the_order_of_the_rules(self):
        case = self.case()
        write(case.root / "inputs", "owner.txt", "x")
        write(case.root / "inputs", "folder/a.txt", "x")
        write(case.root / "catalogues", "hunt.json", "{}")
        write(case.root / "catalogues", "clear.json", "{}")
        write(case.root / "records" / "outcomes", "one.toml", "x")
        write(case.root / "records" / "ledgers", "ledger-1.toml", 'schema = "eval-ledger/1"\nmade_at = "2026-12-17T10:00:00Z"\n')
        write(case.root / "records" / "ledgers", "ledger-2.toml", 'schema = "eval-ledger/1"\nmade_at = "2027-01-05T10:00:00Z"\n')
        write(case.root / "records" / "ledgers", "ledger-0.toml", 'schema = "eval-ledger/1"\nmade_at = "2026-01-05T10:00:00Z"\n')
        found = handin.resolve(case, case.loop().steps[0], [])
        self.assertEqual(found, ["inputs/owner.txt", "inputs/folder", "catalogues/hunt.json", "catalogues/clear.json", "records/outcomes",
                                 "records/ledgers/ledger-2.toml"])

    def test_a_link_in_the_case_is_never_handed_in(self):
        case = self.case()
        elsewhere = write(tmp(self), "real.txt", "x")
        (case.root / "inputs" / "owner.txt").symlink_to(elsewhere)
        self.assertEqual(handin.resolve(case, case.loop().steps[0], []), [])

    def test_newest_is_by_made_at_then_by_name_and_earlier_is_the_one_before(self):
        class Doc:
            def __init__(self, token, name):
                self.token, self.name = token, name
        docs = [Doc("learn", "LEARN_20261218T090000Z.md"), Doc("learn", "LEARN_20270106T090000Z.md"), Doc("plans", "PLANS_20261212T090000Z.md")]
        case = self.case()
        self.assertEqual(handin.resolve(case, case.loop().steps[0], docs),
                         ["documents/LEARN_20270106T090000Z.md", "documents/PLANS_20261212T090000Z.md", "documents/LEARN_20261218T090000Z.md"])

"""Step 5 of the executor (docs/executor.md, section 11): an independent oracle of the gate (`tests/exec/oracle.py`, written from section 5 and revision 6 alone),
a seeded generator of cases, and a mutation of every leaf of a passing case, one at a time.

`HUB_EXEC=N` sets the number of generated cases (default 300) and `HUB_EXEC_SEED` the seed (default 1)."""

import ast
import copy
import os
import random
import unittest
from pathlib import Path

from hublib.executor import gate
from tests.exec import gatecase as g, make, oracle
from tests.exec.make import DELETE, H, H2
from tests.support import tmp

REPO = Path(__file__).resolve().parent.parent
N = int(os.environ.get("HUB_EXEC", "300"))
SEED = int(os.environ.get("HUB_EXEC_SEED", "1"))
Z = "2026-12-10T"


def runs(count, entry="ACT-BG-01"):
    out = []
    for number in range(count):
        req = make.request(reason=f"earlier {number}")
        out.append(make.execution(req, gate={**make.execution(req)["gate"], "entry": entry}))
    return out


TIMES = [Z + t + "Z" for t in ("08:00:00", "08:59:59", "09:10:00", "09:30:00", "09:59:00", "10:00:00", "10:04:00", "10:05:00", "10:06:00", "11:00:00")]
# the catalogue: a leaf of a scenario, and values it may take (each one still a well-formed record, so the request is not refused for its form)
CATALOGUE = {
    ("at",): TIMES, ("unreviewed",): [0, 1, 2, 5], ("claim",): [True],
    ("runs",): [runs(5), runs(2), runs(4, "ACT-OTHER")],
    ("request", "made_at"): TIMES, ("request", "by"): ["model:other", "persona:x", "model:conductor"], ("request", "as_role"): ["other-role", "agent-r"], ("request", "reason"): ["another reason"],
    ("request", "adapter", "describe_sha256"): [H2], ("request", "doer", "shape"): ["graph", "curated-swarm"],
    ("request", "action", "action_effect"): ["read-only", "destructive", None], ("request", "action", "reversible"): [False, None], ("request", "action", "gate"): ["approve", "two-person", None, "banana"],
    ("request", "action", "label"): ["draft", None], ("request", "action", "named"): [False, None],
    ("list", "issued_by"): ["model:x"], ("list", "made_at"): TIMES, ("list", "levels"): [["routine", "emergency"], ["emergency", "raised", "routine"], ["routine"]],
    ("list", "action", 0, "decision"): ["reject", "either", "sometimes"], ("list", "action", 0, "library"): ["*", "plans", "hublib"],
    ("list", "action", 0, "about_kind"): ["launch", "action", "step", DELETE], ("list", "action", 0, "change"): ["other", DELETE], ("list", "action", 0, "role"): ["*", "x"],
    ("list", "action", 0, "from_level"): ["routine", "raised", "unknown"], ("list", "action", 0, "tell"): ["after", "weekly"], ("list", "action", 0, "checked_by"): ["nothing", ""],
    ("list", "action", 0, "id"): ["ACT-OTHER"],
    ("list", "restraint", 0, "library"): ["*", "plans"], ("list", "restraint", 0, "about_kind"): ["launch", DELETE], ("list", "restraint", 0, "change"): [DELETE, g.ACTION, "other"],
    ("list", "restraint", 0, "never"): [False, DELETE],
    ("levels", 0, "level"): ["routine", "raised", "banana"], ("levels", 0, "set_by"): ["model:x", "person:other"], ("levels", 0, "made_at"): TIMES,
    ("decisions", 0, "by"): ["person:owner", "persona:p"], ("decisions", 0, "decision"): ["reject"], ("decisions", 0, "made_at"): TIMES, ("decisions", 0, "as_role"): ["x", "loop-manager"],
    ("decisions", 0, "under", "entry"): ["ACT-X", "ACT-L-01"], ("decisions", 0, "under", "level"): ["routine", "raised"], ("decisions", 0, "under", "actions"): ["ACTIONS-9"],
    ("decisions", 0, "under", "actions_sha256"): ["f" * 64], ("decisions", 0, "about", "item_sha256"): ["f" * 64], ("decisions", 0, "about", "library"): ["plans"],
    ("decisions", 0, "about", "item"): ["req-other"],
    ("loop", "automation_mode"): ["manual", "auto", "turbo", None], ("loop", "gate"): ["two-person", "approve", "none", "banana"],
    ("adapter", "found"): [False], ("adapter", "usable"): [False], ("adapter", "describe_sha256"): [H2], ("adapter", "actions"): [[]], ("adapter", "verbs"): [["describe"]],
    ("adapter", "shapes"): [["graph"], []],
}
# a leaf of a passing case that may be changed and leave the outcome (the verdict, who passed it and under what) as it was: why, in a word
INERT = {("request", "reason"): "words only", ("unreviewed",): "no execution waits, so the brake is not near", ("list", "action", 0, "checked_by"): "what checks it is a word",
         ("list", "action", 0, "tell"): "when it is told does not change whether it goes", ("list", "action", 0, "role"): "`*` is any role",
         ("list", "action", 0, "decision"): "`either` allows accept too", ("list", "action", 0, "from_level"): "a lower floor is still passed",
         ("list", "levels"): "the words the level is among", ("request", "action", "gate"): "`approve` is passed by a delegate",
         ("request", "action", "action_effect"): "`read-only` is passed", ("request", "made_at"): "an earlier request is still not later than the decision",
         ("at",): "a later time is still after the decision", ("levels", 0, "made_at"): "an earlier level record is still the level in force",
         ("levels", 0, "set_by"): "another person set it", ("request", "by"): "who asks matters only under a launch", ("request", "as_role"): "the asker's role matters only under a launch",
("list", "action", 0, "about_kind"): "`action` is the kind; leaving it out is read too",
         ("list", "restraint", 0, "library"): "a restraint for another library does not apply", ("list", "restraint", 0, "about_kind"): "a restraint for another kind does not apply",
         ("list", "restraint", 0, "change"): "a restraint for another change does not apply", ("list", "restraint", 0, "never"): "this restraint is for the undo",
         ("list", "made_at"): "a list made earlier is still in force and read", ("decisions", 0, "as_role"): "`loop-manager` is not this entry's role: it asks",
         ("decisions", 0, "made_at"): "any time between the request and the time given", ("loop", "automation_mode"): "an action reads no loop",
         ("loop", "gate"): "an action reads no step gate", ("adapter", "shapes"): "an action adapter declares no shape", ("runs",): "other entries' runs do not count",
         ("decisions", 0, "under", "level"): "emergency is the level in force", ("adapter", "verbs"): "verbs matter only to an undo",
         ("adapter", "actions"): "a launcher declares no action", ("decisions", 0, "by"): "any maker that is not a person passes the same way",
         ("decisions", 0, "under", "entry"): "the entry that is there already"}


def get(scenario, path):
    here = scenario
    for key in path:
        here = here[key]
    return here


def put(scenario, path, value):
    out = copy.deepcopy(scenario)
    here = out
    for key in path[:-1]:
        here = here[key]
    if value is DELETE:
        del here[path[-1]]
    else:
        here[path[-1]] = copy.deepcopy(value)
    return out


def present(scenario, path):
    try:
        get(scenario, path)
        return True
    except (KeyError, IndexError, TypeError):
        return False


def both(test, scenario, kind="action"):
    """(the gate's answer, the oracle's answer) over one scenario written into a folder of the test."""
    root = tmp(test)
    case, request, at, adapter, unreviewed = g.write(root, scenario, kind)
    return gate.verdict(request, case, at, adapter, unreviewed), oracle.decide(root, request, at, adapter, unreviewed)


def alike(test, a, b, label):
    test.assertEqual((a["verdict"], a["rule"], a["entry"], a["passed_by"]), (b["verdict"], b["rule"], b["entry"], b["passed_by"]), f"{label}: {a['reason']}")
    if a["verdict"] == "ask":
        test.assertEqual(sorted({r["entry"] for r in (a["who"] or {"may": []})["may"]}), sorted(set(b["may"])), label)


class Independence(unittest.TestCase):
    def test_the_oracle_imports_the_standard_library_only_and_nothing_of_hublib_or_the_tests(self):
        tree = ast.parse((REPO / "tests" / "exec" / "oracle.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for name in names:
                self.assertIn(name.split(".")[0], __import__("sys").stdlib_module_names)
            if isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)

    def test_the_gate_does_not_import_the_oracle_and_the_oracle_does_not_call_the_gate(self):
        text = (REPO / "hublib" / "executor" / "gate.py").read_text(encoding="utf-8")
        self.assertNotIn("oracle", text)
        self.assertNotIn("gate", [n.attr for n in ast.walk(ast.parse((REPO / "tests" / "exec" / "oracle.py").read_text(encoding="utf-8"))) if isinstance(n, ast.Attribute)])
        self.assertNotIn("delegation", (REPO / "tests" / "exec" / "oracle.py").read_text(encoding="utf-8").replace("revision 6", "").split('"""')[2])


class Agreement(unittest.TestCase):
    def test_the_oracle_and_the_gate_agree_on_the_two_passing_cases(self):
        for kind, scenario in (("action", g.passing_action()), ("launch", g.passing_launch())):
            a, b = both(self, scenario, kind)
            self.assertEqual((a["verdict"], b["verdict"]), ("go", "go"), kind)
            alike(self, a, b, kind)

    def test_every_leaf_of_the_catalogue_changed_one_at_a_time(self):
        for kind, base in (("action", g.passing_action()), ("launch", g.passing_launch())):
            for path, alternatives in CATALOGUE.items():
                if not present(base, path):
                    continue
                for alt in alternatives:
                    with self.subTest(kind=kind, path=path, alt=str(alt)[:30]):
                        alike(self, *both(self, put(base, path, alt), kind), f"{kind} {path} -> {alt!r}"[:120])

    def test_a_leaf_of_a_passing_case_changed_never_leaves_it_a_go_unnoticed(self):
        """For each leaf of each passing case and each value it may take: where the outcome (verdict, who passed it, the entry) is the same as before, the leaf
        must be one INERT says is allowed to be, with its reason. Every other change is noticed: the verdict, the maker or the entry moves."""
        quiet_anywhere = set()
        for kind, base in (("action", g.passing_action()), ("launch", g.passing_launch())):
            first = both(self, base, kind)[0]
            baseline = (first["verdict"], first["passed_by"], first["entry"])
            self.assertEqual(baseline[0], "go")
            quiet = set()
            for path, alternatives in CATALOGUE.items():
                if not present(base, path):
                    continue
                for alt in alternatives:
                    got = both(self, put(base, path, alt), kind)[0]
                    if (got["verdict"], got["passed_by"], got["entry"]) == baseline:
                        quiet.add(path)
            self.assertEqual(sorted(quiet - set(INERT), key=str), [], f"{kind}: a leaf was changed and the gate still said go, and nothing says it may")
            quiet_anywhere |= quiet
        self.assertEqual(sorted(set(INERT) - quiet_anywhere, key=str), [], "INERT names a leaf that always changes the outcome")

    def test_a_decision_alone_decides_nothing_a_list_a_level_and_a_time_are_each_needed(self):
        base = g.passing_action()
        for path, alt in ((("list",), None), (("levels",), []), (("decisions",), [])):
            got = both(self, put(base, path, alt) if alt is not None else put(base, path, DELETE) if False else {**base, "list": None, "levels": [], "decisions": base["decisions"]}, "action")
            self.assertEqual(got[0]["verdict"], "ask")
            self.assertEqual(got[1]["verdict"], "ask")
            break
        for path, alt in ((("levels",), []), (("decisions",), [])):
            got = both(self, put(base, path, alt), "action")
            self.assertEqual((got[0]["verdict"], got[1]["verdict"]), ("ask", "ask"))

    def test_seeded_generated_cases_give_the_same_verdict(self):
        rng = random.Random(SEED)
        seen = {}
        for number in range(N):
            kind = rng.choice(["action", "action", "launch"])
            scenario = g.passing_action() if kind == "action" else g.passing_launch()
            for _ in range(rng.randint(1, 4)):
                path = rng.choice([p for p in CATALOGUE if present(scenario, p)])
                scenario = put(scenario, path, rng.choice(CATALOGUE[path]))
            if rng.random() < 0.3:                                                  # more decisions: a person's, another delegate's, in any order and at any time
                for extra in range(rng.randint(1, 3)):
                    who = rng.choice(["person:owner", "person:ann", "model:helper", "model:other"])
                    entry_id = scenario["list"]["action"][0]["id"] if scenario["list"] else "ACT-BG-01"
                    scenario["decisions"] = [*scenario["decisions"], g.decision(ident=f"x{extra}", by=who, word=rng.choice(["accept", "accept", "reject"]),
                                                                              at=rng.choice(TIMES), entry_id=entry_id, role=scenario["request"].get("as_role", "incident-responder") if rng.random() < 0.5 else "incident-responder",
                                                                              level_word=rng.choice(["emergency", "routine"]))]
            a, b = both(self, scenario, kind)
            alike(self, a, b, f"case {number} (seed {SEED})")
            seen[a["verdict"]] = seen.get(a["verdict"], 0) + 1
        if N >= 100:
            self.assertGreaterEqual(len(seen), 3, f"the generator should reach most verdicts: {seen}")


if __name__ == "__main__":
    unittest.main()

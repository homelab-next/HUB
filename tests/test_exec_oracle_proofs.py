"""Step 4 of part 19 (docs/part-19.md, section 7): the independent oracle (`tests/exec/oracle.py`, written again from section 4.2 alone) against the gate, on a REAL
adapter, over seeded cases; and a change of every leaf of a case that passes, one at a time: no single change of a proof, a key, a record, a list or a level leaves
a go. Every proof is made by the STAND-IN rule of tests/exec/verifier_source.py: it proves nothing, and no key, tool or network is used.

`HUB_EXEC=N` sets the number of generated cases (default 300) and `HUB_EXEC_SEED` the seed (default 1)."""

import copy
import json
import os
import random
import unittest
from pathlib import Path

from hublib.executor import gate
from tests import support
from tests.exec import gatecase as g, make, oracle, proofcase as pc

N = int(os.environ.get("HUB_EXEC", "300"))
SEED = int(os.environ.get("HUB_EXEC_SEED", "1"))
TIMES = ["2026-12-10T" + t + "Z" for t in ("09:10:00", "09:59:00", "10:00:00", "10:01:00", "10:02:00", "10:04:00")]


DEFAULT = object()


def both(test, root, kind="action", reg=DEFAULT, refusal=None):
    """(the gate's answer, the oracle's) over a folder that holds a written scenario and its proofs."""
    case = __import__("hublib.case", fromlist=["Case"]).Case(root, {"id": "demo"})
    scenario_request = test.request
    table, _, _ = pc.prove(case, scenario_request, pc.register() if reg is DEFAULT else reg)
    at, adapter, unreviewed = test.at, test.adapter, test.unreviewed
    mine = gate.verdict(scenario_request, case, at, adapter, unreviewed, real=True, proven=table, refusal=refusal)
    other = oracle.decide(str(root), scenario_request, at, adapter, unreviewed, real=True, proven=table, refusal=refusal)
    return mine, other


def alike(test, a, b, label):
    test.assertEqual((a["verdict"], a["rule"], a["entry"], a["passed_by"]), (b["verdict"], b["rule"], b["entry"], b["passed_by"]), f"{label}: {a['reason']}")
    if a["verdict"] == "ask":
        test.assertEqual(sorted({r["entry"] for r in (a["who"] or {"may": []})["may"]}), sorted(set(b["may"])), label)


class Scenes(unittest.TestCase):
    def world(self, scene, sign=True, kind="action"):
        root = support.tmp(self)
        case, self.request, self.at, self.adapter, self.unreviewed = g.write(root, scene, kind)
        if sign:
            pc.sign_all(root)
        return root

    def test_the_oracle_still_imports_the_standard_library_only(self):
        import ast
        tree = ast.parse(Path(oracle.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for name in names:
                self.assertIn(name.split(".")[0], __import__("sys").stdlib_module_names)

    def test_the_gate_and_the_oracle_agree_on_the_two_proven_cases_and_the_same_cases_unproven(self):
        for label, scene in (("person", pc.person_action()), ("delegate", pc.delegate_action())):
            for sign, want in ((True, "go"), (False, "ask")):
                root = self.world(scene, sign)
                a, b = both(self, root)
                self.assertEqual((a["verdict"], b["verdict"]), (want, want), (label, sign))
                alike(self, a, b, f"{label} signed={sign}")

    def proof_files(self, root):
        return sorted((Path(root) / "records" / "proofs").glob("*.json"))

    def mutations(self, root):
        """[(label, a function that changes the folder and returns the register or None)] of one change each, over every proof and every record signed."""
        out = []
        for path in self.proof_files(root):
            body = json.loads(path.read_text(encoding="utf-8"))
            record_path = self.record_of(root, body)
            record = json.loads(record_path.read_text(encoding="utf-8"))

            def remove(root=root, path=path):
                os.remove(path)
            out.append((f"remove {path.name}", remove))
            for label, over, key in (("another key of another person", {}, "KEY-0002"), ("another principal", {"principal": "person:ann"}, "KEY-0001"),
                                     ("a key that is not registered", {"key": "KEY-9999"}, "KEY-0001"), ("a signature that does not hold", {"signature": "bm9wZQ=="}, "KEY-0001"),
                                     ("another scheme", {"scheme": "other-scheme"}, "KEY-0001")):
                def swap(root=root, path=path, record=record, over=over, key=key):
                    os.remove(path)
                    pc.put_proof(root, record, key, **over)
                out.append((f"{path.name}: {label}", swap))

            def edit(record_path=record_path, record=record):
                changed = copy.deepcopy(record)
                changed["made_at" if "made_at" in changed else "id"] = "2026-12-10T10:00:01Z" if "made_at" in changed else changed["id"] + "x"
                record_path.write_text(json.dumps(changed), encoding="utf-8")
            out.append((f"edit {record_path.name}", edit))

            def forge(record_path=record_path, record=record):
                changed = copy.deepcopy(record)
                changed["reason" if "reason" in changed else "what" if "what" in changed else "level"] = "forged"
                record_path.write_text(json.dumps(changed), encoding="utf-8")
            out.append((f"forge {record_path.name}", forge))
        out.append(("revoke KEY-0001", lambda: "revoked"))
        out.append(("no register", lambda: "none"))
        return out

    def record_of(self, root, proof):
        for folder in ("records/decisions", "records/authority"):
            for path in sorted((Path(root) / folder).glob("*.json")):
                found = json.loads(path.read_text(encoding="utf-8"))
                if found.get("id") == proof["about"]["id"]:
                    return path
        raise AssertionError("no record")

    def test_no_single_change_of_a_proof_a_key_a_record_a_list_or_a_level_leaves_a_go(self):
        for label, scene in (("person", pc.person_action()), ("delegate", pc.delegate_action())):
            root = self.world(scene)
            self.assertEqual(both(self, root)[0]["verdict"], "go", label)
            for index in range(len(self.mutations(root))):
                root = self.world(scene)
                name, change = self.mutations(root)[index]
                result = change()
                reg = pc.register(revoked=("KEY-0001",)) if result == "revoked" else None if result == "none" else pc.register()
                a, b = both(self, root, reg=reg)
                with self.subTest(f"{label}: {name}"):
                    self.assertNotEqual(a["verdict"], "go")
                    alike(self, a, b, f"{label}: {name}")

    def test_seeded_generated_cases_give_the_same_answer_on_a_real_adapter(self):
        rng = random.Random(SEED)
        seen = {}
        for number in range(N):
            kind = rng.choice(["person", "delegate", "delegate"])
            scene = pc.person_action() if kind == "person" else pc.delegate_action()
            if kind == "person" and rng.random() < 0.4:
                scene["request"]["action"]["gate"] = rng.choice(["two-person", "approve", "none"])
            for extra in range(rng.randint(0, 3)):
                who = rng.choice(["person:owner", "person:ann", "model:helper"])
                scene["decisions"] = [*scene["decisions"], g.decision(ident=f"x{extra}", by=who, word=rng.choice(["accept", "accept", "reject"]), at=rng.choice(TIMES),
                                                                  level_word=rng.choice(["emergency", "routine"]))]
            if kind == "delegate" and rng.random() < 0.5:
                scene["levels"] = [*scene["levels"], g.level(rng.choice(["routine", "raised", "emergency"]), at=rng.choice(TIMES[:3]), ident="LEVEL-X")]
            root = self.world(scene, sign=False)
            records = []
            for folder in ("records/decisions", "records/authority"):
                records += sorted((root / folder).glob("*.json"))
            for path in records:
                if rng.random() < 0.7:
                    record = json.loads(path.read_text(encoding="utf-8"))
                    if pc.proof.signable(record)[2] is None:
                        pc.put_proof(root, record, rng.choice(["KEY-0001", "KEY-0001", "KEY-0002", "KEY-0003"]), **rng.choice([{}, {}, {}, {"scheme": "other"}, {"principal": "person:ann"}]))
            reg = pc.register(revoked=rng.choice([(), (), ("KEY-0001",), ("KEY-0002",)]))
            a, b = both(self, root, reg=reg)
            alike(self, a, b, f"case {number} (seed {SEED})")
            seen[a["verdict"]] = seen.get(a["verdict"], 0) + 1
        if N >= 100:
            self.assertGreaterEqual(len(seen), 3, f"the generator should reach most verdicts: {seen}")


if __name__ == "__main__":
    unittest.main()

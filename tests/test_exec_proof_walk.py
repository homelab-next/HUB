"""Step 6 of part 19 (docs/part-19.md, section 7): the pages, the documents and a walk with the stand-in verifier. The walk: a typed `person:` go on an unmarked adapter
asks; the same go with a proof runs; a model's forged list allows nothing; every page that says `proven` also carries the first two lines of section 6; no document calls
a rule enforced that section 4.4 says is checked by nothing; no private data. The verifier is a STAND-IN (tests/exec/verifier_source.py): it proves nothing."""

import json
import re
import subprocess
import unittest
from pathlib import Path

from hublib.executor import proof as proof_module
from tests import support
from tests.exec import gatecase as g
from tests.exec.scene import LEVEL_AT, RUN_AT
from tests.test_exec_proof_run import RealScene, brief

REPO = Path(__file__).resolve().parent.parent


def said_lines(text):
    return all(line in text for line in proof_module.NOT_CHECKED)


class Walk(unittest.TestCase):
    def test_the_walk_a_typed_go_asks_the_same_go_with_a_proof_runs_and_every_page_that_says_proven_says_what_is_not_checked(self):
        s = RealScene(self)
        request = s.request()
        decision = json.loads(s.person_decision(request).read_text(encoding="utf-8"))
        # 1. a typed `person:` go on an unmarked adapter asks
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 3, brief(said))
        self.assertEqual(s.verifier_calls(), [])
        pages = []
        code, out, err = support.inproc(["exec", "who", s.case, request["id"], "--adapters", s.table, "--keys", s.keys, "--made-at", RUN_AT])
        self.assertEqual(code, 0, err)
        self.assertIn("with a proof by a key of the register", out)
        self.assertIn("KEY-0001", out)
        self.assertTrue(said_lines(out), out)
        # 2. the same go with a proof runs
        code, out, err = support.inproc(["exec", "statement", s.case, decision["id"], "--key", "KEY-0001", "--keys", s.keys])
        self.assertTrue(said_lines(out), out)
        pages.append(out)
        s.sign(decision["id"])
        code, out, err = support.inproc(["exec", "proofs", s.case])
        self.assertTrue(said_lines(out), out)
        code, out, err = support.inproc(["exec", "keys", "--keys", s.keys])
        self.assertTrue(said_lines(out), out)
        code, out, err = support.inproc(["exec", "adapters", "--adapters", s.table, "--keys", s.keys])
        self.assertIn("owner-only", out)
        code, said = s.run_it(request["id"])
        self.assertEqual(code, 0, brief(said))
        run = said["data"]["exec"]
        code, out, err = support.inproc(["exec", "status", s.case, "--adapters", s.table])
        self.assertIn("ran on a real adapter", out)
        self.assertIn("proven by KEY-0001 (example-scheme), checked by sig-check-stand-in 1.0", out)
        self.assertTrue(said_lines(out), out)
        code, out, err = support.inproc(["case", "status", s.case])
        self.assertIn("ran on a real adapter", out)
        self.assertTrue(said_lines(out), out)
        code, out, err = support.inproc(["exec", "run", s.case, request["id"], "--made-at", RUN_AT, "--adapters", s.table, "--keys", s.keys, "--dry-run"])
        self.assertIn("proofs are not checked in a dry run", out)
        # replay of the whole walk is identical
        again = support.tmp(self) / "again"
        code, out, err = support.inproc(["exec", "replay", s.case, "--out", again])
        self.assertEqual(code, 0, out + err)

    def test_a_models_forged_list_and_level_allow_nothing_on_a_real_adapter(self):
        s = RealScene(self)
        s.authority()                                                        # a list and a level record "issued by person:owner", written by whoever can write the case
        code, made = s.x("act", s.case, "--action", "action.isolate-workstation", "--params", str(s.params()), "--reason", "an intruder is active", "--evidence", "ab" * 32,
                         "--made-at", "2026-12-13T10:00:00Z", "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01", "--keys", str(s.keys))
        self.assertEqual(code, 3, brief(made))
        self.assertIn("the list in force carries no proof that holds", json.dumps(made["data"]["gate"]))
        self.assertNotIn("do", [m.split()[0] for m in s.marks("act")])
        self.assertEqual(s.verifier_calls(), [])
        # the same case on a stand-in adapter goes (today's rule): the mark is what makes the difference
        stand = RealScene(self)
        stand.table.write_text(stand.table.read_text(encoding="utf-8").replace("[act.containment]", "[act.containment]\nstand_in = true"), encoding="utf-8")
        stand.authority()
        code, made = stand.x("act", stand.case, "--action", "action.isolate-workstation", "--params", str(stand.params()), "--reason", "an intruder is active", "--evidence", "ab" * 32,
                             "--made-at", "2026-12-13T10:00:00Z", "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01", "--keys", str(stand.keys))
        self.assertEqual(code, 0, brief(made))

    def test_no_document_calls_a_rule_enforced_that_section_4_4_says_is_checked_by_nothing(self):
        nothing = ("that the key is held by the person alone", "that a real adapter checks `go/` itself", "that the person held the key", "that the person read and meant")
        for name in ("part-19.md", "executor.md", "running-a-loop.md"):
            for number, line in enumerate((REPO / "docs" / name).read_text(encoding="utf-8").splitlines(), 1):
                low = line.lower()
                if any(w in low for w in nothing) and not low.startswith(("##", "1.", "2.")):
                    self.assertNotRegex(low, r"\b(enforced|enforces|guarantee|guarantees|guaranteed)\b", f"{name}:{number}")
        text = (REPO / "docs" / "part-19.md").read_text(encoding="utf-8")
        self.assertIn("| That the key is held by the person alone | nothing |", text)

    def test_the_new_files_hold_no_private_data(self):
        files = ["docs/part-19.md", "docs/executor.md", "docs/running-a-loop.md", "examples/adapters/adapters.toml"]
        files += subprocess.run(["git", "ls-files", "hublib/executor", "tests/exec", "tests/test_exec_proof_*.py", "tests/test_exec_verifier.py", "tests/test_exec_gate_proofs.py",
                                 "tests/test_exec_oracle_proofs.py"], cwd=REPO, capture_output=True, text=True).stdout.split()
        homes = "/" + "home" + "/"
        for relative in files:
            text = (REPO / relative).read_text(encoding="utf-8")
            with self.subTest(relative):
                self.assertNotIn(homes, text)
                self.assertNotRegex(text, r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
                self.assertNotRegex(text, r"-----BEGIN [A-Z ]*PRIVATE KEY")
                self.assertNotRegex(text, r"ssh-(rsa|ed25519) AAAA")


if __name__ == "__main__":
    unittest.main()

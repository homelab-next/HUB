"""Round 3, item 2 (docs/part-19.md, section 3.1): the signed statement of EVERY proven record names the case id, so a proven list or level copied into another
case is not proven there. The attack: the statement did not carry the case, so a proof of a `hub-actions/1` or `hub-level/1` held in any case that had the same bytes."""

import unittest

from hublib import case as case_module
from hublib.executor import proof, proven
from tests import support
from tests.exec import gatecase as g, proofcase as pc


class CaseBound(unittest.TestCase):
    def prove_in(self, root, case_id):
        root_case, request, at, adapter, unreviewed = g.write(root, pc.delegate_action())
        pc.sign_all(root)
        case = case_module.Case(root, {"id": case_id})
        table, asked, not_asked = pc.prove(case, request, pc.register())
        return table, asked, not_asked

    def test_a_proven_list_and_level_in_one_case_are_proven_there_and_not_in_a_copy_with_another_id(self):
        root = support.tmp(self)
        table, asked, _ = self.prove_in(root, "demo")
        roles = {a["role"]: a["state"] for a in asked}
        self.assertEqual((roles["list"], roles["level"]), ("holds", "holds"))
        other = support.tmp(self)
        table, asked, _ = self.prove_in(other, "other")
        # `sign` signs for the case the scene was written in (`demo`); a copy that carries another id gets a statement the proof was not made over
        self.assertEqual({a["state"] for a in asked if a["role"] in ("list", "level")}, {"does not hold"})

    def test_the_statement_names_the_case_for_a_decision_a_list_and_a_level(self):
        for record in (g.actions(), g.level(), {**g.decision(ident="dec-1", by="person:owner", word="accept"), "about": {"library": "hub", "item": "req-0123456789ab", "item_sha256": "0" * 64}}):
            text = proof.statement(record, "KEY-0001", "case-one")
            self.assertEqual(len(text.splitlines()), 6, text)
            self.assertIn(" case-one", text.splitlines()[4])
            self.assertNotEqual(text, proof.statement(record, "KEY-0001", "case-two"))

    def test_a_case_id_that_is_not_a_plain_token_cannot_be_signed(self):
        with self.assertRaises(ValueError):
            proof.statement(g.actions(), "KEY-0001", "bad id\n")


if __name__ == "__main__":
    unittest.main()

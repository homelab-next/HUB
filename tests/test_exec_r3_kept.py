"""Round 3, item 5 (docs/part-19.md, 4.3): what a brief and `hub loop next` say from the kept answers of the verifier is ADVISORY, and every `proven` it shows says
`from kept answers, not checked now`. The gate's own answer at a run (proofs asked now) says nothing of the kind."""

import unittest

from hublib.executor import gate, proven
from tests import support
from tests.exec import gatecase as g, proofcase as pc

NOTE = "from kept answers, not checked now"


class Kept(unittest.TestCase):
    def judge(self, kept):
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, pc.person_action())
        pc.sign_all(root)
        table, asked, not_asked = pc.prove(case, request, pc.register())
        if kept:
            table["kept"] = True
        return gate.verdict(request, case, at, adapter, unreviewed, real=True, proven=table)

    def test_a_proven_result_from_kept_answers_says_so_everywhere_it_shows_proven(self):
        got = self.judge(True)
        self.assertEqual(got["verdict"], "go")
        self.assertIn(NOTE, got["reason"])
        self.assertIn(NOTE, got["decisions"][0]["by_is"])

    def test_a_result_asked_now_does_not_say_it(self):
        got = self.judge(False)
        self.assertNotIn(NOTE, got["reason"])
        self.assertNotIn(NOTE, got["decisions"][0]["by_is"])
        self.assertLessEqual(len(got["decisions"][0]["by_is"]), 100)

    def test_from_kept_marks_its_table(self):
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, pc.person_action())
        self.assertTrue(proven.from_kept(case, gate.Facts(case), request)["kept"])


if __name__ == "__main__":
    unittest.main()

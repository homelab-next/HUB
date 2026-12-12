"""Step 4 of part 19 (docs/part-19.md, section 7): the gate on a real adapter, one test per line of section 4.2 with the exact reason. Every proof here is made by
the STAND-IN rule of tests/exec/verifier_source.py: a hash anyone can make. It proves nothing, and no key, tool or network is used."""

import copy
import json
import unittest
from pathlib import Path

from hublib.executor import gate, proven
from tests import support
from tests.exec import gatecase as g, make, proofcase as pc
from tests.exec.make import DELETE


class Real(unittest.TestCase):
    def person(self, extra=()):
        """A folder holding a person's accept of a request; returns (root, case, request, at, adapter, unreviewed)."""
        self.root = support.tmp(self)
        scene = pc.person_action()
        scene["decisions"] = [*scene["decisions"], *extra]
        return (self.root, *g.write(self.root, scene))

    def delegate(self):
        self.root = support.tmp(self)
        return (self.root, *g.write(self.root, pc.delegate_action()))

    def judge(self, case, request, at, adapter, unreviewed, reg=None, refusal=None, real=True):
        table, asked, not_asked = pc.prove(case, request, reg or pc.register())
        self.table = table
        return gate.verdict(request, case, at, adapter, unreviewed, real=real, proven=table, refusal=refusal)

    def test_with_real_false_nothing_of_proof_is_read_and_a_person_stays_a_stated_claim(self):
        root, case, request, at, adapter, unreviewed = self.person()
        before = gate.verdict(request, case, at, adapter, unreviewed)
        junk = {"rows": {}, "verifier": None, "keys": {}}
        self.assertEqual(before, gate.verdict(request, case, at, adapter, unreviewed, real=False, proven=junk, refusal="anything"))
        self.assertEqual((before["verdict"], before["reason"], before["decisions"][0]["by_is"]), ("go", "a person decided", gate.STATED))

    def test_e2r_a_real_adapter_is_refused_where_the_table_the_register_or_the_verifier_can_be_changed(self):
        root, case, request, at, adapter, unreviewed = self.person()
        pc.sign_all(root)
        said = "the table, the register or the verifier can be changed by the account running the hub: a real adapter is not run"
        got = self.judge(case, request, at, adapter, unreviewed, refusal=said)
        self.assertEqual((got["verdict"], got["rule"], got["reason"]), ("refuse", "E2r", said))
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "go")
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed, refusal=said, real=False)["verdict"], "go")

    def test_e5a_a_persons_accept_with_no_proof_is_not_a_go_and_says_why(self):
        root, case, request, at, adapter, unreviewed = self.person()
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual((got["verdict"], got["rule"]), ("ask", "E6"))
        self.assertIn("not proven: no proof is filed", got["decisions"][0]["reason"])
        self.assertEqual((got["decisions"][0]["passes"], got["decisions"][0]["by_is"]), (False, gate.STATED))
        self.assertIn("a person's accept is not proven", got["reason"])
        self.assertIn("no proof is filed", got["reason"])
        self.assertTrue(got["who"]["owner"])
        self.assertIn("with a proof by a key of the register", got["who"]["owner_is"])
        self.assertIn("KEY-0001", got["who"]["owner_is"])

    def test_e5a_a_proven_accept_is_a_go_by_a_person_and_names_the_key_and_the_checker(self):
        root, case, request, at, adapter, unreviewed = self.person()
        pc.sign_all(root)
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual((got["verdict"], got["passed_by"], got["reason"]), ("go", "a person", "a person decided, proven by KEY-0001"))
        self.assertEqual(got["decisions"][0]["by_is"], "proven by KEY-0001 (ssh-sig), checked by sig-check-stand-in 1.0")
        self.assertLessEqual(len(got["decisions"][0]["by_is"]), 100)

    def test_e5a_each_reason_a_proof_does_not_count(self):
        reasons = {}
        for name, change in {
            "the key is revoked": lambda root, rec: pc.put_proof(root, rec),
            "the key is not in the register": lambda root, rec: pc.put_proof(root, rec, "KEY-0001", key="KEY-9999"),
            "the key is registered to another person": lambda root, rec: pc.put_proof(root, rec, "KEY-0002", principal="person:owner"),
            "the scheme is not the key's": lambda root, rec: pc.put_proof(root, rec, scheme="other-scheme"),
            "the proof names another hash of the record": lambda root, rec: pc.put_proof(root, {**rec, "reason": "a different reason"}),
            "the proof does not hold": lambda root, rec: pc.put_proof(root, rec, signature="bm90LWEtc2lnbmF0dXJl"),
        }.items():
            root, case, request, at, adapter, unreviewed = self.person()
            rec = pc.read(root, "records/decisions/d0.json")
            change(root, rec)
            reg = pc.register(revoked=("KEY-0001",)) if name == "the key is revoked" else pc.register()
            got = self.judge(case, request, at, adapter, unreviewed, reg)
            with self.subTest(name):
                self.assertEqual(got["verdict"], "ask")
                self.assertIn(f"not proven: {name}", got["decisions"][0]["reason"])

    def test_the_scheme_the_verifier_does_not_declare_is_set_aside_with_that_reason(self):
        root, case, request, at, adapter, unreviewed = self.person()
        rec = pc.read(root, "records/decisions/d0.json")
        pc.put_proof(root, rec)
        table, asked, not_asked = proven.build(gate.Facts(case), request, case, pc.register(), {**pc.VERIFIER, "schemes": ["another"]}, pc.stand_in_ask)
        self.assertEqual(asked, [])
        self.assertEqual(not_asked[0]["why"], "the verifier does not declare the scheme")
        self.assertEqual(gate.verdict(request, case, at, adapter, unreviewed, real=True, proven=table)["verdict"], "ask")

    def test_a_revoked_key_proves_nothing_for_a_record_of_any_date(self):
        root, case, request, at, adapter, unreviewed = self.person()
        pc.sign_all(root)
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "go")
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed, pc.register(revoked=("KEY-0001",)))["verdict"], "ask")

    def test_e6_a_reject_needs_no_proof_to_stop(self):
        reject = g.decision(ident="dec-r", by="person:owner", word="reject", at="2026-12-10T10:01:00Z")
        root, case, request, at, adapter, unreviewed = self.person([reject])
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual((got["verdict"], got["rule"]), ("rejected", "E6"))
        self.assertIn("not proven: a reject needs no proof to stop", got["reason"])

    def test_e6_a_newer_unproven_reject_stops_a_proven_accept_and_a_newer_proven_accept_lifts_it(self):
        root, case, request, at, adapter, unreviewed = self.person([g.decision(ident="dec-r", by="person:owner", word="reject", at="2026-12-10T10:01:00Z")])
        pc.put_proof(root, pc.read(root, "records/decisions/d0.json"))
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "rejected")
        again = g.decision(ident="dec-a2", by="person:owner", word="accept", at="2026-12-10T10:02:00Z")
        root, case, request, at, adapter, unreviewed = self.person([g.decision(ident="dec-r", by="person:owner", word="reject", at="2026-12-10T10:01:00Z"), again])
        pc.put_proof(root, pc.read(root, "records/decisions/d0.json"))
        pc.put_proof(root, pc.read(root, "records/decisions/d2.json"))
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "go")

    def test_e6_a_proven_reject_stops(self):
        root, case, request, at, adapter, unreviewed = self.person([g.decision(ident="dec-r", by="person:owner", word="reject", at="2026-12-10T10:01:00Z")])
        pc.sign_all(root)
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual(got["verdict"], "rejected")
        self.assertNotIn("not proven", got["reason"])

    def test_e6_two_person_needs_two_proven_accepts_by_two_people_with_two_keys(self):
        two = lambda by, at, ident: g.decision(ident=ident, by=by, word="accept", at=at)
        scene = pc.person_action()
        scene["request"]["action"]["gate"] = "two-person"
        scene["decisions"] = [two("person:owner", "2026-12-10T10:00:00Z", "dec-1"), two("person:ann", "2026-12-10T10:01:00Z", "dec-2")]
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, scene)
        pc.put_proof(root, pc.read(root, "records/decisions/d0.json"), "KEY-0001")
        self.assertIn("one more person", self.judge(case, request, at, adapter, unreviewed)["reason"])
        pc.put_proof(root, pc.read(root, "records/decisions/d1.json"), "KEY-0002")
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual((got["verdict"], got["reason"]), ("go", "two people decided, proven by KEY-0002 and KEY-0001"))
        # one person registered: two-person can never pass, and the page says so
        got = self.judge(case, request, at, adapter, unreviewed, pc.register(only=("KEY-0001", "KEY-0003")))
        self.assertEqual(got["verdict"], "ask")
        self.assertIn("fewer than two people", got["reason"])
        # the same person twice, with two keys, is one person
        scene["decisions"][1] = two("person:owner", "2026-12-10T10:01:00Z", "dec-2")
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, scene)
        pc.put_proof(root, pc.read(root, "records/decisions/d0.json"), "KEY-0001")
        pc.put_proof(root, pc.read(root, "records/decisions/d1.json"), "KEY-0003")
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "ask")

    def test_e6_an_unproven_persons_accept_is_set_aside_and_the_delegates_are_read_as_if_no_person_had_decided(self):
        root, case, request, at, adapter, unreviewed = self.delegate()
        pc.sign_all(root)
        scene_root = root
        (Path(root) / "records" / "decisions" / "d1.json").write_text(json.dumps(
            json.loads(json.dumps(g.decision(ident="dec-p", by="person:owner", word="accept", at=g.DEC_AT)).replace('"REQ"', json.dumps(request["id"])).replace('"REQSHA"', json.dumps(request["sha256"])))))
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual((got["verdict"], got["passed_by"], got["entry"]), ("go", "an entry", "ACT-BG-01"))

    def test_e6_the_reason_names_an_unproven_persons_accept_as_well_as_the_delegates_refusal(self):
        root, case, request, at, adapter, unreviewed = self.delegate()
        (Path(root) / "records" / "decisions" / "d1.json").write_text(json.dumps(
            json.loads(json.dumps(g.decision(ident="dec-p", by="person:owner", word="accept", at=g.DEC_AT)).replace('"REQ"', json.dumps(request["id"])).replace('"REQSHA"', json.dumps(request["sha256"])))))
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual(got["verdict"], "ask")
        self.assertIn("the list in force carries no proof that holds", got["reason"])
        self.assertIn("a person's accept is not proven, so it is set aside", got["reason"])
        self.assertIn("no proof is filed", got["reason"])

    def test_e5i_a_delegate_goes_only_under_a_proven_list_and_a_proven_level(self):
        root, case, request, at, adapter, unreviewed = self.delegate()
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual(got["verdict"], "ask")
        self.assertIn("the list in force carries no proof that holds", got["reason"])
        listing = pc.read(root, "records/authority/list.json")
        pc.put_proof(root, listing)
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertIn("the level in force is not proven high enough", got["reason"])
        pc.put_proof(root, pc.read(root, "records/authority/level0.json"))
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual((got["verdict"], got["entry"]), ("go", "ACT-BG-01"))

    def test_e5i_a_forged_list_allows_nothing_a_forged_raise_allows_nothing_and_a_forged_lowering_still_lowers(self):
        root, case, request, at, adapter, unreviewed = self.delegate()
        pc.sign_all(root)
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "go")
        # a raise nobody signed: the proven level is `routine`; the unsigned `emergency` allows nothing
        scene = g.passing_action()
        scene["levels"] = [g.level("routine", at="2026-12-10T09:20:00Z", ident="LEVEL-0001"), g.level("emergency", at=g.LEVEL_AT, ident="LEVEL-0002")]
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, scene)
        pc.put_proof(root, pc.read(root, "records/authority/list.json"))
        pc.put_proof(root, pc.read(root, "records/authority/level0.json"))
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual(got["verdict"], "ask")
        self.assertIn("the level in force is not proven high enough", got["reason"])
        # a lowering nobody signed still lowers
        scene["levels"] = [g.level("emergency", at="2026-12-10T09:20:00Z", ident="LEVEL-0001"), g.level("routine", at=g.LEVEL_AT, ident="LEVEL-0002")]
        scene["decisions"] = [g.decision(level_word="routine")]
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, scene)
        pc.put_proof(root, pc.read(root, "records/authority/list.json"))
        pc.put_proof(root, pc.read(root, "records/authority/level0.json"))
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "ask")

    def test_e5h_on_a_real_adapter_only_a_proven_review_lifts_the_brake(self):
        scene = g.passing_action()
        scene["unreviewed"] = 1
        review_of = lambda req: make.execution(req, gate={**make.execution(req)["gate"], "entry": "ACT-BG-01"})
        earlier = make.request(reason="earlier")
        run = review_of(earlier)
        scene["runs"] = [run]
        root = support.tmp(self)
        case, request, at, adapter, unreviewed = g.write(root, scene)
        pc.sign_all(root)
        got = self.judge(case, request, at, adapter, unreviewed)
        self.assertEqual(got["verdict"], "ask")
        self.assertIn("wait for a review by a person", got["reason"])
        from hublib import records as spine
        review = {"schema": "phase-decision/1", "id": "dec-review", "decision": "accept", "by": "person:owner", "made_at": "2026-12-10T10:03:00Z", "reason": "looked",
                  "about": {"library": "hub", "item": run["id"], "item_sha256": spine.sha256_of(run)}}
        (Path(root) / "records" / "decisions" / "review.json").write_text(json.dumps(review), encoding="utf-8")
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "ask")                      # a review nobody signed
        pc.put_proof(root, review)
        self.assertEqual(self.judge(case, request, at, adapter, unreviewed)["verdict"], "go")
        real_off = gate.verdict(request, case, at, adapter, unreviewed)
        self.assertEqual(real_off["verdict"], "go")                                                                  # stand-ins: today's rule

    def test_a_dry_run_asks_no_verifier_and_says_so(self):
        root, case, request, at, adapter, unreviewed = self.person()
        got = gate.verdict(request, case, at, None, unreviewed, real=True, proven={"rows": {}, "verifier": None, "keys": {}, "dry": True})
        self.assertEqual(got["verdict"], "ask")
        self.assertIn("proofs are not checked in a dry run", got["notes"])


if __name__ == "__main__":
    unittest.main()

"""A brief and `hub loop next` judge as the gate does (docs/part-19.md, section 10): for an adapter the table does not mark `stand_in`, from the kept answers of
the verifier only, so a go on it needs a person to sign. Neither calls an adapter. For a stand-in, and with no table, they read as they always did."""

import json
import unittest

from tests import support
from tests.exec.scene import Scene
from tests.test_exec_proof_run import RealScene


def next_text(s, *more):
    code, out, err = support.inproc(["loop", "next", s.case, *more])
    assert code in (0, 3), (out, err)
    return out


class Judging(unittest.TestCase):
    def folder_bytes(self, s):
        return {p.relative_to(s.case).as_posix(): p.read_bytes() for p in sorted((s.case / "briefs").rglob("*")) if p.is_file()}

    def test_a_brief_for_a_real_adapter_says_a_person_must_sign_and_calls_nothing(self):
        s = RealScene(self, role="incident-responder")
        s.authority()
        data = s.brief("2026-12-14T10:00:00Z", "--adapters", str(s.table))["data"]["brief"]
        row = data["may_act"][0]
        self.assertTrue(row["verdict"].startswith("asks a person: a person must sign the go on a real adapter"), row)
        self.assertEqual((row["entry"], row["real"]), (None, True))
        self.assertEqual(s.verifier_calls(), [])
        self.assertEqual(s.marks("act"), [])
        self.assertIn("a person must sign", (s.case / "briefs" / "only_20261214T100000Z" / "brief.md").read_text(encoding="utf-8"))

    def test_a_brief_for_a_stand_in_is_what_it_was(self):
        s = Scene(self, role="incident-responder")
        s.authority()
        plain = s.brief("2026-12-14T10:00:00Z", "--dry-run")["data"]
        with_table = s.brief("2026-12-14T10:00:00Z", "--dry-run", "--adapters", str(s.table))["data"]
        self.assertEqual(json.dumps(plain, sort_keys=True), json.dumps(with_table, sort_keys=True))
        self.assertEqual(plain["brief"]["may_act"][0]["verdict"], "may run under ACT-BG-01")
        self.assertNotIn("real", plain["brief"]["may_act"][0])

    def test_a_real_table_changes_nothing_in_a_brief_that_has_no_kit(self):
        s = RealScene(self, role="nobody")
        s.authority()
        self.assertEqual(s.brief("2026-12-14T10:00:00Z", "--adapters", str(s.table))["data"]["brief"]["may_act"], [])

    def test_loop_next_names_the_signature_owed_for_a_real_adapter_only(self):
        r = RealScene(self)
        r.request()
        before = r.marks("act")
        plain = next_text(r)
        real = next_text(r, "--adapters", str(r.table))
        self.assertNotIn("owed executions", plain)                                    # as a stand-in the gate lets the entry pass: nothing is owed
        self.assertIn("owed executions by the owner", real)
        self.assertIn("action action.isolate-workstation asked by model:helper; real adapter: a person must sign the go", real)
        self.assertEqual(r.verifier_calls(), [])
        self.assertEqual(r.marks("act"), before)                                      # the request called describe once; `loop next` called nothing
        s = Scene(self)
        s.authority()
        s.act()
        stand = next_text(s, "--adapters", str(s.table))
        self.assertEqual([l for l in next_text(s).splitlines() if not l.startswith("launch")], [l for l in stand.splitlines() if not l.startswith("launch")])
        self.assertNotIn("a person must sign", stand)

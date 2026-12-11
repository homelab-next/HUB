"""The armoured signature of `ssh-keygen -Y sign` (docs/part-19.md, section 3.3) and the one scheme word `ssh-sig` (section 3.4). No key exists in these tests:
the armour holds made-up base64."""

import json
import unittest

from hublib.executor import proving, records as xr
from tests import support
from tests.exec import make
from tests.exec.scene import Scene
from tests.test_exec_proof_records import REGISTER

BODY = "\n".join("QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVphYmNkZWZnaGlqa2xtbm9wcXJzdHV2d3h5ejAxMjM0NTY3" for _ in range(3))
ARMOUR = f"-----BEGIN SSH SIGNATURE-----\n{BODY}\n-----END SSH SIGNATURE-----\n"


class Records(unittest.TestCase):
    def test_an_armoured_proof_is_whole_and_says_its_form(self):
        whole = make.proof(signature=ARMOUR, form="armoured")
        self.assertEqual(xr.problems(whole), [])
        self.assertTrue(xr.problems(make.proof(signature=ARMOUR)))                       # the form is stated
        self.assertTrue(xr.problems(make.proof(signature="one line", form="armoured")))  # and agrees with the signature
        self.assertTrue(xr.problems(make.proof(signature="one line", form="line")))

    def test_a_one_line_proof_stays_readable(self):
        self.assertEqual(xr.problems(make.proof()), [])

    def test_the_armour_is_bounded_ascii_with_its_two_lines(self):
        for bad in (ARMOUR.replace("-----END SSH SIGNATURE-----\n", ""), ARMOUR.rstrip("\n"), ARMOUR.replace("BEGIN", "BEGIN PGP"), ARMOUR.replace("\n", "\r\n"),
                    ARMOUR.replace("QUJD", "QUéD"), ARMOUR.replace("QUJD", "QU\tD"), ARMOUR + "x\n", "\n" + ARMOUR,
                    f"-----BEGIN SSH SIGNATURE-----\n{'A' * 9000}\n-----END SSH SIGNATURE-----\n"):
            self.assertTrue(xr.problems(make.proof(signature=bad, form="armoured")), bad[:40])

    def test_a_verifier_names_the_scheme_ssh_sig_and_no_other(self):
        self.assertEqual(xr.problems(make.verifier()), [])
        self.assertTrue(xr.problems(make.verifier(schemes=["other-scheme"])))
        self.assertTrue(xr.problems(make.verifier(schemes=["ssh-sig", "other-scheme"])))
        self.assertIn("ssh-sig", " ".join(xr.problems(make.verifier(schemes=["other-scheme"]))))


class Filing(unittest.TestCase):
    def setUp(self):
        self.s = Scene(self)
        code, said = self.s.act()
        request = said["data"]["request"]
        self.decision = json.loads(self.s.person_decision(request).read_text(encoding="utf-8"))
        self.keys = support.write(self.s.folder, "keys.toml", REGISTER)

    def file(self, text):
        path = self.s.folder / "sig.sshsig"
        path.write_bytes(text.encode("utf-8"))
        code, out, err = support.inproc(["exec", "proof", self.s.case, self.decision["id"], "--key", "KEY-0001", "--keys", self.keys, "--signature", path,
                                         "--made-at", "2026-12-13T10:20:00Z", "--json"])
        return code, json.loads(out) if out.strip() else None, err

    def test_the_armoured_file_is_kept_byte_for_byte_and_handed_on_as_it_is(self):
        code, said, err = self.file(ARMOUR)
        self.assertEqual(code, 0, (said, err))
        proof = said["data"]["proof"]
        self.assertEqual((proof["signature"], proof["form"]), (ARMOUR, "armoured"))
        kept = json.loads((self.s.case / said["data"]["wrote"]).read_text(encoding="utf-8"))
        self.assertEqual(xr.problems(kept), [])
        self.assertEqual(kept["signature"].encode("utf-8"), ARMOUR.encode("utf-8"))
        folder = support.tmp(self) / "ask"
        proving.lay_out(folder, b"s", kept["signature"].encode("utf-8"), b"p")
        self.assertEqual((folder / "signature").read_bytes(), ARMOUR.encode("utf-8"))

    def test_a_one_line_file_is_filed_as_before_with_no_form(self):
        code, said, err = self.file("c3RhbmQtaW4\n")
        self.assertEqual(code, 0, (said, err))
        self.assertEqual(said["data"]["proof"]["signature"], "c3RhbmQtaW4")
        self.assertNotIn("form", said["data"]["proof"])

    def test_a_file_that_is_neither_is_refused_and_nothing_is_written(self):
        before = self.s.snapshot()
        for bad in (ARMOUR.replace("-----END SSH SIGNATURE-----\n", ""), "a\nb\n", ARMOUR.replace("\n", "\r\n"), ARMOUR + "A" * 9000, ""):
            code, said, err = self.file(bad)
            self.assertEqual(code, 2, (bad[:30], said, err))
        self.assertEqual(self.s.snapshot(), before)

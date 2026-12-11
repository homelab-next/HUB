"""Round 3, item 3 (docs/part-19.md, 3.4): each verify call is laid out in a fresh `tempfile.mkdtemp` folder (0700), and after the call what is there is hashed again:
a changed byte is `does not hold`, and the hashes kept are those read AFTER the call. The attack: the files sat in a folder under the store, written once and read later by the
verifier, so a writer who swapped a file between the hub's write and the verifier's read changed what the verifier judged while the row kept the hash of what the hub wrote."""

import hashlib
import os
import stat
import unittest

from hublib.executor import proving, table
from tests import support
from tests.exec import make


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Toctou(unittest.TestCase):
    def setUp(self):
        self.folder, self.script, words = make.verifier_standin(self)
        self.parent = support.tmp(self) / "verify"
        self.statement, self.public = "hub-statement/1\nsix lines\n", "a public line"

    def adapter(self, mode):
        _, script, words = make.verifier_standin(self, mode)
        self.script = script
        return table.parse({"verify": {"sig-check-stand-in": {"command": words, "seconds": 5}}}).verifier

    def ask(self, mode="ok"):
        sig = make.stand_in_signature(self.statement, self.public)
        return proving.ask(self.adapter(mode), self.parent, self.statement.encode(), sig.encode(), self.public.encode(), "ssh-sig", self.folder)

    def test_a_file_changed_while_the_verifier_runs_is_does_not_hold_with_a_plain_reason_and_the_hash_read_after(self):
        for mode, name, wrote in (("swap-public", "public", b"a public line and a writer's bytes"), ("swap-statement", "statement", b"other statement\n")):
            with self.subTest(mode):
                row = self.ask(mode)
                self.assertEqual(row["state"], "does not hold")
                self.assertIn("changed", row["note"])
                self.assertNotIn("\n", row["note"])
                self.assertEqual(row[name + "_sha256"], sha(wrote))

    def test_an_unchanged_call_holds_and_keeps_the_hashes_of_what_is_there_after(self):
        row = self.ask("ok")
        self.assertEqual(row["state"], "holds")
        self.assertEqual((row["statement_sha256"], row["public_sha256"]), (sha(self.statement.encode()), sha(self.public.encode())))

    def test_the_folder_is_fresh_private_and_of_this_call_only(self):
        seen = []
        real = proving.adapters_module.verify

        def spy(adapter, statement, signature, public, *rest):
            folder = statement.parent
            seen.append((folder, stat.S_IMODE(os.stat(folder).st_mode)))
            return real(adapter, statement, signature, public, *rest)
        proving.adapters_module.verify = spy
        self.addCleanup(setattr, proving.adapters_module, "verify", real)
        self.ask("ok")
        self.ask("ok")
        self.assertEqual(len(seen), 2)
        self.assertNotEqual(seen[0][0], seen[1][0])
        self.assertEqual({mode for _, mode in seen}, {0o700})
        for folder, _ in seen:
            self.assertFalse(folder.exists())                                       # the hub made it, and removes exactly it


if __name__ == "__main__":
    unittest.main()

"""`--signature` is opened once, without following a link, and at most SIGNATURE_CAP + 17 bytes are read: a path that changes between a check and the open gets no chance."""

import os
import unittest
from unittest import mock

from hublib.executor import proofcli
from tests import support


class SignatureRead(unittest.TestCase):
    def setUp(self):
        self.root = support.tmp(self)

    def test_a_plain_one_line_file_is_read_and_a_link_a_pipe_and_a_big_file_are_not(self):
        good = self.root / "sig"
        good.write_text("AAAA\n")
        self.assertEqual(proofcli._signature(good), ("AAAA", None))
        link = self.root / "link"
        link.symlink_to(good)
        self.assertIsNone(proofcli._signature(link)[0])
        pipe = self.root / "pipe"
        os.mkfifo(pipe)
        self.assertIsNone(proofcli._signature(pipe)[0])                                  # and the call does not hang on it
        big = self.root / "big"
        big.write_text("A" * (proofcli.SIGNATURE_CAP + 100))
        self.assertIsNone(proofcli._signature(big)[0])

    def test_the_file_is_opened_without_following_a_link_and_read_up_to_the_cap_only(self):
        good = self.root / "sig"
        good.write_text("AAAA\n")
        seen = {}
        real_open = os.open

        def spy(path, flags, *rest, **kw):
            seen["flags"] = flags
            return real_open(path, flags, *rest, **kw)
        with mock.patch.object(proofcli.os, "open", side_effect=spy), mock.patch("builtins.open", side_effect=AssertionError("opened by name")):
            self.assertEqual(proofcli._signature(good), ("AAAA", None))
        self.assertTrue(seen["flags"] & os.O_NOFOLLOW)
        reads = []
        real_read = os.read
        with mock.patch.object(proofcli.os, "read", side_effect=lambda fd, n: (reads.append(n), real_read(fd, n))[1]):
            proofcli._signature(good)
        self.assertTrue(reads and max(reads) <= proofcli.SIGNATURE_CAP + 17)


if __name__ == "__main__":
    unittest.main()

"""The owner-only check judges OWNERSHIP as well as the mode bits: an account that owns a file, or a folder above it, can chmod it back, so read-only is not enough."""

import os
import unittest
from pathlib import Path
from unittest import mock

from hublib.executor import proving
from tests import support


class Ownership(unittest.TestCase):
    def setUp(self):
        self.root = support.tmp(self)
        self.addCleanup(self.unlock)                                                       # runs before the helper removes the folder

    def unlock(self):
        for here, folders, _ in os.walk(self.root):
            for name in folders:
                os.chmod(os.path.join(here, name), 0o755)
        os.chmod(self.root, 0o755)

    def readonly_file(self):
        sub = self.root / "sub"
        sub.mkdir()
        path = sub / "table.toml"
        path.write_text("x")
        os.chmod(path, 0o444)
        os.chmod(sub, 0o555)
        os.chmod(self.root, 0o555)
        return path

    @unittest.skipIf(os.geteuid() == 0, "root can write everything")
    def test_a_read_only_file_in_a_read_only_folder_this_account_owns_is_changeable(self):
        path = self.readonly_file()
        self.assertFalse(os.access(path, os.W_OK) or os.access(path.parent, os.W_OK))      # the mode bits alone say no
        self.assertTrue(proving.can_write(path))                                           # but this account owns it and can chmod it back
        self.assertTrue(proving.can_write(path.parent))                                    # owns the folder
        self.assertTrue(proving.can_write(self.root))                                      # and the one above

    @unittest.skipIf(os.geteuid() == 0, "root can write everything")
    def test_a_path_whose_folders_are_all_another_accounts_is_not_changeable(self):
        self.assertFalse(proving.can_write("/proc/version"))
        self.assertFalse(proving.can_write("/usr"))

    @unittest.skipIf(os.geteuid() == 0, "root can write everything")
    def test_the_verifier_in_a_folder_this_account_owns_is_refused_whatever_the_mode(self):
        script = self.readonly_file().parent / "vouch"
        os.chmod(script.parent, 0o755)
        script.write_text("#!/bin/sh\n")
        os.chmod(script, 0o555)
        os.chmod(script.parent, 0o555)
        verifier = mock.Mock(command=["/bin/sh", str(script)])
        self.assertIn("can change", proving.verifier_problem(verifier))

    def test_uid_0_can_change_everything(self):
        with mock.patch.object(proving.os, "geteuid", return_value=0):
            self.assertTrue(proving.can_write("/usr/bin/env"))


if __name__ == "__main__":
    unittest.main()

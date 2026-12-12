"""run_limited returns close to its limit whatever the child leaves behind, and signals only the group it made. Uses `sh` and `sleep` only."""

import os
import signal
import subprocess
import time
import unittest

from hublib import runner

ENV = {"PATH": "/usr/bin:/bin"}


def alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        with open(f"/proc/{pid}/stat") as handle:
            return handle.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


class Limits(unittest.TestCase):
    def run_it(self, script, seconds):
        start = time.monotonic()
        res = runner.run_limited(["sh", "-c", script], "/", ENV, seconds=seconds)
        return res, time.monotonic() - start

    def pid_of(self, res):
        return int(res.out.split()[0])

    def test_a_child_that_exits_but_leaves_a_grandchild_on_the_pipe_returns_at_the_limit_and_the_grandchild_is_killed(self):
        res, took = self.run_it("sleep 30 & echo $!; echo '{}'", 2)
        self.assertLess(took, 4.5)
        self.assertIn("kept its output open", res.problem or "")
        self.assertEqual(res.code, 0)
        self.assertFalse(alive(self.pid_of(res)))

    def test_a_child_that_never_exits_is_stopped_with_its_grandchildren(self):
        res, took = self.run_it("sleep 30 & echo $!; sleep 30", 1)
        self.assertLess(took, 3.5)
        self.assertIn("did not finish within 1 seconds", res.problem)
        self.assertFalse(alive(self.pid_of(res)))

    def test_too_much_output_stops_the_group(self):
        start = time.monotonic()
        res = runner.run_limited(["sh", "-c", "sleep 30 & echo $! >&2; yes"], "/", ENV, seconds=20, limit=1000)
        self.assertLess(time.monotonic() - start, 6)
        self.assertIn("printed more than", res.problem)
        self.assertFalse(alive(int(res.err.split()[0])))

    def test_a_child_that_leaves_its_group_is_not_waited_for_past_the_limit(self):
        res, took = self.run_it("setsid sleep 30 & echo $!; echo ok", 1)
        pid = self.pid_of(res)
        self.addCleanup(lambda: os.kill(pid, signal.SIGKILL) if alive(pid) else None)
        self.assertLess(took, 3.5)
        self.assertIn(b"ok", res.out)
        self.assertTrue(alive(pid))                                          # documented: what leaves the group is not stopped

    def test_a_group_that_is_not_ours_is_never_signalled(self):
        mine = subprocess.Popen(["sleep", "30"], start_new_session=False)
        try:
            self.assertIsNone(runner._group_of(mine))                       # it is in the test's own group
            runner._stop_group(mine)
            self.assertTrue(alive(mine.pid))
        finally:
            mine.kill()
            mine.wait()

    def test_a_quick_command_still_gives_its_output_and_code(self):
        res, took = self.run_it("echo hi; echo bad >&2; exit 3", 5)
        self.assertEqual((res.code, res.out, res.err, res.problem), (3, b"hi\n", b"bad\n", None))
        self.assertLess(took, 1)


if __name__ == "__main__":
    unittest.main()

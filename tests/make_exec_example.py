"""Make examples/cases/exec-demo by running the code: `python3 -m tests.make_exec_example FOLDER` (the folder must not exist). The case is the walk of
docs/executor.md, section 7, with the stand-in adapter of examples/adapters/: a launch, then an emergency action that asks at the lowest level, goes after a
person files the level record, and is told before and after. The shipped case is byte-compared with what this makes, in tests/test_exec_example.py.

The adapters run for real, but they act on nothing: the stand-in only writes into the folders the hub hands it. The work folders (outside the case) are made in a
temporary folder of this run and are not part of the example.
"""

import json
import sys
from pathlib import Path

from tests import support
from tests.exec import gatecase, scene

TABLE = "examples/adapters/adapters.toml"
LOOP_AT = "2026-12-13T09:10:00Z"
STORY = {"launch": LOOP_AT, "status": "2026-12-13T09:20:00Z", "ask": "2026-12-13T10:00:00Z", "level": "2026-12-13T10:05:00Z", "run": "2026-12-13T10:10:00Z"}


class Shim:
    """What a Scene needs of a test case: somewhere to register a cleanup and a way to compare."""

    def __init__(self):
        self.cleanups = []

    def addCleanup(self, function, *args):
        self.cleanups.append((function, args))

    def assertEqual(self, a, b, message=None):
        assert a == b, message

    def assertIn(self, a, b, message=None):
        assert a in b, message

    def finish(self):
        for function, args in reversed(self.cleanups):
            function(*args)


def hub(*argv):
    code, out, err = support.inproc([*argv])
    return code, out, err


def story(case_root):
    """Run the walk and copy the case to `case_root`. Returns the lines each command printed, for the documents."""
    shim = Shim()
    try:
        s = scene.Scene(shim, role="goals-writer", loop_mode="semi")
        s.brief()
        listing = s.launch_list()
        listing["action"] = [gatecase.entry(), *listing["action"]]
        listing["restraint"] = gatecase.actions()["restraint"]
        s.authority(listing=listing, levels=(), kit=scene.KIT)
        shown = {}
        table = ["--adapters", str(Path(support.REPO) / TABLE)]

        def go(name, *argv):
            code, out, err = hub("exec", *argv, *table)
            shown[name] = (code, out)
            assert code in (0, 3), (name, out, err)
            return out
        go("launch", "launch", s.case, "--made-at", STORY["launch"], "--by", "model:conductor", "--as-role", "loop-manager", "--entry", "ACT-L-01")
        exe = next(p.stem for p in (s.case / "exec" / "runs").iterdir())
        go("status", "status", s.case, exe, "--ask", "--made-at", STORY["status"])
        params = support.write(s.folder, "params.json", {"host": "ws-01"})
        args = ["act", s.case, "--action", scene.ACTION, "--params", params, "--reason", "an intruder is active on ws-01", "--evidence", "ticket:INC-1", "--made-at",
                STORY["ask"], "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01"]
        go("ask", *args)
        request = next(json.loads(p.read_text(encoding="utf-8")) for p in sorted((s.case / "exec" / "requests").iterdir()) if '"action"' in p.read_text(encoding="utf-8")[:400]
                       and json.loads(p.read_text(encoding="utf-8"))["kind"] == "action")
        support.write(s.case / "records" / "authority", "level-1.json", gatecase.level("emergency", at=STORY["level"], ident="LEVEL-0001"))
        go("run", "run", s.case, request["id"], "--made-at", STORY["run"], "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01")
        code, out, err = hub("case", "status", s.case)
        shown["status page"] = (code, out)
        copy(s.case, Path(case_root))
        return shown, request, exe
    finally:
        shim.finish()


def copy(source, target):
    for path in sorted(source.rglob("*")):
        if path.is_file():
            out = target / path.relative_to(source)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(path.read_bytes())


def main(argv):
    if len(argv) != 1:
        print("usage: python3 -m tests.make_exec_example FOLDER", file=sys.stderr)
        return 2
    target = Path(argv[0])
    if target.exists():
        print("the folder exists: it is never written over", file=sys.stderr)
        return 1
    story(target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

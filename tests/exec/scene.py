"""A scene for the tests that RUN the executor: a case whose loop stands at a step with a doer that is not a person, the stand-in adapter of
`examples/adapters/standin.py` listed in a table of the test's own, a list of authorized actions, a kit and levels. The stand-in acts on nothing and
leaves a mark file beside the test's table each time it is called."""

import hashlib
import json
import sys
from pathlib import Path

from tests.exec import gatecase, make
from tests.support import REPO, inproc, tmp, write
from tests.test_doers import Doing

STANDIN = REPO / "examples" / "adapters" / "standin.py"
ACTION = gatecase.ACTION
KIT = {"schema": "loadout-kit/1", "library": "loadout", "role": "role.incident-responder",
       "actions": [{"id": ACTION, "state": "approved-stated", "action_effect": "changes", "gate": "none", "reversible": "true"},
                   {"id": ACTION + ":undo", "state": "approved-stated", "action_effect": "changes", "gate": "none", "reversible": "true"}]}
LIST_AT, LEVEL_AT, REQ_AT, RUN_AT = "2026-12-13T09:00:00Z", "2026-12-13T09:30:00Z", "2026-12-13T10:00:00Z", "2026-12-13T10:30:00Z"
BY, ROLE = "model:helper", "incident-responder"


def toml_list(items):
    return "[" + ", ".join(json.dumps(i) for i in items) + "]"


class Scene(Doing):
    """A case with a launcher `agent-desk` and an action adapter `containment`, and a notifier `owner-line` where asked."""

    def __init__(self, test, shape="single-agent", role="agent-r", group=None, loop_mode="semi", notifier=False, unreviewed=None, act_mode="ok",
                 launch_mode="ok", notify_mode="ok", extra_act=(), launch_extra=None, shapes="single-agent,curated-swarm,graph"):
        super().__init__(test, role=role, shape=shape, group=group, extra=f'automation_mode = "{loop_mode}"\n' if loop_mode else "")
        self.folder = tmp(test)
        self.mark = {k: self.folder / f"mark-{k}" for k in ("launch", "act", "notify")}
        notices = self.case / "records" / "notices"
        notices.mkdir(parents=True, exist_ok=True)
        def common(kind, name, mode, **more):
            config = write(self.folder, f"{kind}.config.json", {"kind": kind, "name": name, "mode": mode, "mark": str(self.mark[kind]), "look": str(notices), **more})
            return [str(sys.executable), str(STANDIN), "--config", str(config)]
        text = [f"[launch.agent-desk]\ncommand = {toml_list(common('launch', 'agent-desk', launch_mode, shapes=shapes, note='started', **(launch_extra or {})))}\nseconds = 10\nstand_in = true\n",
                f"[act.containment]\ncommand = {toml_list(common('act', 'containment', act_mode, actions=','.join([ACTION, *extra_act])))}\nseconds = 10\nstand_in = true\n"]
        if notifier:
            text.append(f"[notify.owner-line]\ncommand = {toml_list(common('notify', 'owner-line', notify_mode))}\nseconds = 10\n")
        if unreviewed is not None:
            text.append(f"[limits]\nunreviewed = {unreviewed}\n")
        self.table = write(self.folder, "adapters.toml", "\n".join(text))

    # ---- calls
    def x(self, *argv, want=(0, 3), table=True):
        code, out, err = inproc(["exec", *argv, "--json", *(["--adapters", str(self.table)] if table else [])])
        self.test.assertIn(code, want, (out, err))
        return code, json.loads(out)

    def marks(self, kind):
        path = self.mark[kind]
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def authority(self, listing=None, levels=("emergency",), kit=KIT):
        write(self.case / "records" / "authority", "list.json", listing or gatecase.actions())
        for number, word in enumerate(levels, 1):
            write(self.case / "records" / "authority", f"level-{number}.json", gatecase.level(word, at=LEVEL_AT if number == 1 else f"2026-12-13T09:{30 + number}:00Z",
                                                                                           ident=f"LEVEL-000{number}"))
        if kit is not None:
            write(self.case / "inputs" / "loadout", "kit.json", kit)

    def params(self, **kw):
        return write(self.folder, "params.json", kw or {"host": "ws-01"})

    def act(self, *more, at=REQ_AT, by=BY, role=ROLE, entry="ACT-BG-01", want=(0, 3), **kw):
        args = ["act", self.case, "--action", ACTION, "--params", self.params(), "--reason", "an intruder is active", "--evidence", make.H, "--made-at", at]
        if by:
            args += ["--by", by, "--as-role", role]
        if entry:
            args += ["--entry", entry]
        return self.x(*args, *more, want=want)

    def files(self):
        return sorted(p.relative_to(self.case).as_posix() for p in self.case.rglob("*") if p.is_file())

    def snapshot(self):
        return {p.relative_to(self.case).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(self.case.rglob("*")) if p.is_file()}

    def record(self, relative):
        return json.loads((self.case / relative).read_text(encoding="utf-8"))

    def launch_list(self):
        """A list with one entry that lets a model of the role `loop-manager` launch through `agent-desk` from the lowest level."""
        return gatecase.actions(action=[gatecase.entry(id="ACT-L-01", about_kind="launch", change="agent-desk", from_level="routine", role="loop-manager",
                                                       what="Start the doer of a step through the launcher")], restraint=[])

    def launch(self, *more, at=REQ_AT, want=(0, 3), by="model:conductor", role="loop-manager", entry="ACT-L-01"):
        args = ["launch", self.case, "--made-at", at]
        if by:
            args += ["--by", by, "--as-role", role]
        if entry:
            args += ["--entry", entry]
        return self.x(*args, *more, want=want)

    def person_decision(self, request, word="accept", by="person:owner", at="2026-12-13T10:10:00Z", ident=None):
        body = {"schema": "phase-decision/1", "id": ident or f"dec-p-{word}-{at[11:13]}{at[14:16]}", "decision": word, "reason": "looked at it", "by": by, "made_at": at,
                "about": {"library": "hub", "item": request["id"], "item_sha256": request["sha256"]}}
        return write(self.case / "records" / "decisions", body["id"] + ".json", body)

    def work_of(self, exe):
        return self.case.parent.parent / "work" / "C-1" / exe

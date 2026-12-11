"""Builders of the records of the executor for the tests: whole records a test then changes one key of."""

import copy

from hublib.canon import sha256
from hublib.executor import records as xr

H = "ab" * 32
H2 = "cd" * 32
T = "2026-12-10T10:00:00Z"


def request(**over):
    """A whole hub-exec-request/1 for an action; `over` replaces keys, then id and sha256 are made again (give sha256= to keep a wrong one)."""
    base = {"schema": xr.REQUEST, "case": "demo", "kind": "action", "word": "action.isolate-workstation", "verb": "do", "step": None,
            "adapter": {"name": "containment", "kind": "act", "version": "1.0", "describe_sha256": H},
            "doer": None, "brief": None,
            "action": {"id": "action.isolate-workstation", "loadout": {"name": "kit.toml", "sha256": H2}, "action_effect": "changes", "reversible": True,
                       "gate": "none", "label": "approved-stated", "named": True},
            "for": None, "by": "model:helper", "as_role": "incident-responder", "role_is": "a stated claim, not checked", "reason": "an intruder is active",
            "evidence": [H], "params": {"host": "ws-01"}, "inputs": [{"name": "kit.toml", "path": "inputs/loadout/kit.toml", "kind": "loadout", "sha256": H2}],
            "made_at": T}
    base.update({k: v for k, v in over.items() if k not in ("id", "sha256")})
    return seal(base, over.get("sha256"))


def seal(record, sha=None):
    record = {k: v for k, v in record.items() if k not in ("id", "sha256")}
    digest = xr.request_hash(record)
    return {**record, "id": "req-" + digest[:12], "sha256": sha or digest}


def launch(**over):
    base = {"kind": "launch", "word": "agent-desk", "verb": "start", "step": "goals-2",
            "adapter": {"name": "agent-desk", "kind": "launch", "version": "1.0", "describe_sha256": H},
            "doer": {"role": "goals-writer", "shape": "single-agent", "group": None}, "brief": {"id": "goals-2_20261210T100000Z", "folder": "briefs/goals-2_20261210T100000Z"},
            "action": None, "for": None, "by": None, "as_role": None, "reason": None, "evidence": [], "params": {},
            "inputs": [{"name": "brief.md", "path": "briefs/goals-2_20261210T100000Z/brief.md", "kind": "brief-file", "sha256": H}]}
    base.update(over)
    return request(**base)


def adapter(**over):
    return {"schema": xr.ADAPTER, "name": "containment", "version": "1.0", "kind": "act", "contract": 1, "shapes": [], "actions": ["action.isolate-workstation"],
            "verbs": ["describe", "do", "undo"], **over}


def answer(**over):
    return {"schema": xr.ANSWER, "verb": "do", "ok": True, "state": "done", "handle": None, "note": "", "files": [], **over}


def execution(req=None, **over):
    req = req or request()
    base = {"schema": xr.EXEC, "id": "exe-" + req["id"][4:], "case": "demo", "made_at": T, "request": {"id": req["id"], "sha256": req["sha256"]},
            "kind": req["kind"], "word": req["word"], "verb": req["verb"], "step": req["step"], "adapter": req["adapter"],
            "gate": {"verdict": "go", "passed_by": "an entry", "reason": "allowed by ACT-BG-01 at level emergency",
                     "decisions": [{"id": "dec-1", "sha256": H, "by": "model:helper", "by_is": "a stated claim", "decision": "accept", "passes": True,
                                    "reason": "allowed by ACT-BG-01 at level emergency"}],
                     "entry": "ACT-BG-01", "list": {"id": "ACTIONS-0002", "sha256": H}, "level": "emergency", "level_record": {"id": "LEVEL-0002", "sha256": H2},
                     "tell": "now", "loop_mode": None,
                     "loadout": {"action_effect": "changes", "reversible": True, "gate": "none", "label": "approved-stated", "named": True}},
            "told": {"when": "now", "notices": [{"id": "ntc-" + req["id"][4:] + "-before", "sha256": H, "delivery": "no notifier is listed"}]},
            "handed": [{"name": "request.json", "sha256": H}], "command": {"adapter": "containment", "arguments": ["do", "--request", "<request>", "--out", "<out>", "--json"]},
            "exit": 0, "answer": {"file": "exec/answers/exe-x.do.json", "sha256": H, "ok": True, "state": "done", "handle": None, "note": ""},
            "outputs": {"kept": [], "set_aside": []}, "state": "done", "notes": []}
    base.update(over)
    return base


def event(**over):
    base = {"schema": xr.EVENT, "id": "evt-0123456789ab-1", "exec": {"id": "exe-0123456789ab", "sha256": H}, "case": "demo", "seq": 1, "what": "stop",
            "made_at": T, "by": "person:owner", "reason": "enough", "exit": 0,
            "answer": {"file": "exec/answers/exe-0123456789ab.stop.json", "sha256": H, "ok": True, "state": "stopped", "note": ""}, "ended": True}
    base.update(over)
    return base


def notice(**over):
    base = {"schema": "phase-notice/1", "kind": "execution", "id": "ntc-0123456789ab-before",
            "about": {"library": "hub", "item": "req-0123456789ab", "item_sha256": H}, "by": "model:helper", "as_role": "incident-responder",
            "under": {"actions": "ACTIONS-0002", "actions_sha256": H, "entry": "ACT-BG-01", "level": "emergency"}, "made_at": T,
            "text": "model:helper as incident-responder is about to run action.isolate-workstation under ACT-BG-01 at level emergency"}
    base.update(over)
    return base


def proof(**over):
    """A whole hub-proof/1 (about a decision); id and sha256 are made again unless `sha256` is given."""
    base = {"schema": xr.PROOF, "about": {"schema": "phase-decision/1", "id": "dec-1", "sha256": H}, "principal": "person:owner", "key": "KEY-0001",
            "scheme": "example-scheme", "signature": "c2lnbmF0dXJl", "made_at": T}
    base.update({k: v for k, v in over.items() if k not in ("id", "sha256")})
    digest = over.get("sha256") or xr.proof_hash(base)
    return {**base, "id": "prf-" + digest[:12], "sha256": digest}


def verifier(**over):
    return {"schema": xr.VERIFIER, "name": "sig-check-stand-in", "version": "1.0", "kind": "verify", "contract": 1, "schemes": ["example-scheme"],
            "verbs": ["describe", "verify"], **over}


def verify_answer(**over):
    return {"schema": xr.VERIFY_ANSWER, "verb": "verify", "ok": True, "state": "holds", "note": "", **over}


def verification(**over):
    row = {"record": {"schema": "phase-decision/1", "id": "dec-1", "sha256": H}, "role": "decision", "proof": "prf-0123456789ab", "key": "KEY-0001", "principal": "person:owner",
           "scheme": "example-scheme", "statement_sha256": H, "signature_sha256": H2, "public_sha256": H, "exit": 0, "state": "holds", "note": ""}
    base = {"schema": xr.VERIFY, "id": "vfy-0123456789ab", "case": "demo", "made_at": T, "exec": "exe-0123456789ab", "request": {"id": "req-0123456789ab", "sha256": H},
            "adapter_is": "real", "verifier": {"name": "sig-check-stand-in", "version": "1.0", "describe_sha256": H2}, "keys_sha256": H, "register": "owner-only",
            "asked": [row], "not_asked": [{"record": {"schema": "hub-actions/1", "id": "ACTIONS-0002", "sha256": H2}, "proof": "prf-aaaaaaaaaaaa", "why": "the key is revoked"}]}
    base.update(over)
    return base


WHOLE = {xr.REQUEST: request, xr.EXEC: execution, xr.EVENT: event, xr.ADAPTER: adapter, xr.ANSWER: answer, "notice": notice,
         xr.PROOF: proof, xr.VERIFIER: verifier, xr.VERIFY_ANSWER: verify_answer, xr.VERIFY: verification}


def changed(record, path, value):
    """A copy of a record with the leaf at `path` (a list of keys) replaced; the value `DELETE` removes the key."""
    out = copy.deepcopy(record)
    here = out
    for key in path[:-1]:
        here = here[key]
    if value is DELETE:
        del here[path[-1]]
    else:
        here[path[-1]] = value
    return out


DELETE = object()


# ---------------------------------------------------------------- the stand-in adapter and a table that lists it

import os
import sys
from pathlib import Path

from tests import support
from tests.exec.standin_source import SOURCE


def standin(test, name="standin", kind="act", **env):
    """(folder, script path, a function that gives the lines of its mark): the stand-in written into a new temp folder of the test."""
    folder = support.tmp(test)
    script = folder / f"{name}.py"
    script.write_text(SOURCE, encoding="utf-8")
    return folder, script


def table_text(entries, unreviewed=None):
    """TOML text of a table of adapters: entries are (kind, name, script, seconds, pass_env)."""
    lines = []
    for kind, name, script, seconds, env in entries:
        lines += [f"[{kind}.{name}]", f'command = ["{sys.executable}", "{script}"]', f"seconds = {seconds}", "pass_env = [" + ", ".join(f'"{e}"' for e in env) + "]",
                  *(["stand_in = true"] if kind in ("launch", "act") else []), ""]
    if unreviewed is not None:
        lines += ["[limits]", f"unreviewed = {unreviewed}", ""]
    return "\n".join(lines)


def marks(script):
    """The lines the stand-in left in its mark file (none where it was never called)."""
    path = Path(script).parent / "mark"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


# ---------------------------------------------------------------- the STAND-IN verifier (tests/exec/verifier_source.py): it proves nothing

import hashlib

from tests.exec.verifier_source import SOURCE as VERIFIER_SOURCE


def verifier_standin(test, mode="ok"):
    """(folder, script, command words) of the stand-in verifier written into a new temp folder of the test; it leaves a line in `mark` beside it per call."""
    folder = support.tmp(test)
    script = folder / "verifier.py"
    script.write_text(VERIFIER_SOURCE, encoding="utf-8")
    return folder, script, [sys.executable, str(script), "--mode", mode]


def stand_in_signature(statement, public):
    """What the stand-in verifier accepts for a statement and a public line: a hash anyone can make. NOT a signature."""
    return hashlib.sha256(statement.encode("utf-8") + public.encode("utf-8")).hexdigest()


def verifier_table(entries, verifier_words, seconds=10):
    """TOML text of a table: the entries of `table_text`, and the `[verify.sig-check-stand-in]` entry of the stand-in verifier."""
    words = ", ".join('"' + w.replace("\\", "\\\\") + '"' for w in verifier_words)
    return table_text(entries) + f"\n[verify.sig-check-stand-in]\ncommand = [{words}]\nseconds = {seconds}\n"

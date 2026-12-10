"""The request (docs/executor.md, section 4): everything that may be started is first written down. A request is a function of the case and the
arguments: same inputs, same bytes. Pure: this module reads the case and the files it is handed, writes nothing, starts nothing and reads no clock.

Everything read from a case or a file is hostile data and is held to one printable line, within the caps of `hub-exec-request/1`.
"""

import os
from pathlib import Path

from .. import case as case_module, records as spine
from ..canon import sha256_bytes
from ..doers import brief as brief_module
from ..text import TOKEN, is_one_line, safe_id
from . import records as xr, store

BRIEF_FILES_CAP = xr.CAPS["inputs"]


class RequestError(Exception):
    """A request cannot be made: `code` 1 refused, 2 input it does not know; `lines` one line each."""

    def __init__(self, code, *lines):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, list(lines)


def seal(record):
    """The record with its `sha256` and its `id` made from the other keys."""
    body = {k: v for k, v in record.items() if k not in ("id", "sha256")}
    digest = xr.request_hash(body)
    return {**body, "id": "req-" + digest[:12], "sha256": digest}


def exe_id(request):
    """The id of the execution a request would make: `exe-` and the twelve digits of the request's id."""
    return "exe-" + request["id"][4:]


def _principal(by, as_role, needed):
    """(by, as_role) of the caller, checked: given together, a model or a persona (a person files a decision instead), the role a plain token."""
    if by is None and as_role is None:
        if needed:
            raise RequestError(2, "--by and --as-role are needed: who asks, in what role (stated claims)")
        return None, None
    if by is None or as_role is None:
        raise RequestError(2, "--by and --as-role go together")
    if not (isinstance(by, str) and spine.PRINCIPAL.fullmatch(by)):
        raise RequestError(2, "--by is person:, model: or persona: and a name")
    if by.startswith("person:"):
        raise RequestError(2, "--by is a model or a persona: a person's go is a decision filed in the case (hub exec form), never a flag")
    if not (isinstance(as_role, str) and TOKEN.fullmatch(as_role)):
        raise RequestError(2, "--as-role is a plain token")
    return by, as_role


def _inputs_of_brief(case, folder):
    """[{name, path, kind, sha256}] of every file of a brief folder, in the order of their names. A name that cannot be handed on is refused."""
    root = case.root / folder
    found = []
    for here, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not (Path(here) / d).is_symlink())
        for name in sorted(names):
            path = Path(here) / name
            if path.is_symlink() or not path.is_file():
                raise RequestError(1, f"the brief folder holds {safe_id(name)}, which is not a plain file: nothing is handed over")
            rel = path.relative_to(root).as_posix()
            if not xr.RELATIVE.fullmatch(f"{folder}/{rel}") or not is_one_line(rel, 200):
                raise RequestError(1, f"a file of the brief folder has a name that cannot be handed on ({safe_id(rel)})")
            found.append({"name": rel, "path": f"{folder}/{rel}", "kind": "brief-file", "sha256": sha256_bytes(path.read_bytes())})
    if len(found) > BRIEF_FILES_CAP:
        raise RequestError(1, f"the brief folder holds more than {BRIEF_FILES_CAP} files: nothing is handed over")
    return sorted(found, key=lambda r: r["path"])


def launcher(table, name, dry):
    """The launcher of the table a launch uses, or None where there is none for a person step: `--adapter NAME`, else the only one listed. Several
    with no name given are refused, and in a dry run (no `describe`, so no shape is known) so is any table of several."""
    launchers = table.of("launch")
    if name is not None:
        found = table.find("launch", name)
        if found is None:
            raise RequestError(1, f"no launcher {safe_id(name)} is listed in the table of adapters")
        return found
    if not launchers:
        raise RequestError(1, "no launcher is listed in the table of adapters: nothing can be started")
    if len(launchers) > 1:
        raise RequestError(2, "several launchers are listed and no --adapter NAME is given: nothing is started")
    return launchers[0]


def person_step(step):
    return step.doer is None or step.doer.get("shape") == "person"


def launch_request(case, loop, step_id, adapter, by, as_role, made_at, described=None):
    """(the request, a note or None) for a launch of the step where the loop stands (or the one named). `adapter` is the Adapter of the table;
    `described` is `{version, describe_sha256}` as `describe` answered, or None in a dry run (the request is then provisional: both are null).
    Raises RequestError. A step whose doer is a person makes no request: (None, why)."""
    try:
        step, why = brief_module.stand(case, loop, step_id)
    except case_module.CaseError as error:
        raise RequestError(1, str(error))
    if step is None:
        raise RequestError(1, why)
    if person_step(step):
        return None, f"nothing to launch: the doer of {safe_id(step.id)} is a person; whoever holds the brief hands it over"
    by, as_role = _principal(by, as_role, False)
    held = brief_module.briefs(case, step.id)
    if not held:
        raise RequestError(1, f"no brief for {safe_id(step.id)} yet: `hub doer brief CASE --made-at TIME` writes one")
    name, data = held[-1]
    folder = f"{brief_module.FOLDER}/{name}"
    if not (isinstance(data.get("id"), str) and TOKEN.fullmatch(data["id"])):
        raise RequestError(1, "the brief has no usable id")
    doer = {"role": step.doer["role"], "shape": step.doer["shape"], "group": step.doer.get("group")}
    got = described or {"version": None, "describe_sha256": None}
    request = {"schema": xr.REQUEST, "case": case.meta["id"], "kind": "launch", "word": adapter.name, "verb": "start", "step": step.id,
               "adapter": {"name": adapter.name, "kind": "launch", "version": got["version"], "describe_sha256": got["describe_sha256"]},
               "doer": doer, "brief": {"id": data["id"], "folder": folder}, "action": None, "for": None, "by": by, "as_role": as_role,
               "role_is": "a stated claim, not checked", "reason": None, "evidence": [], "params": {}, "inputs": _inputs_of_brief(case, folder),
               "made_at": made_at}
    return seal(request), None


# ------------------------------------------------------------------------------------------------------------------ an action

def read_params(path):
    """The table of a params file (TOML, or JSON where the name ends in .json): at most 20 keys, plain tokens, each value one printable line of at
    most 200 characters. Raises RequestError(2)."""
    if path is None:
        return {}
    value, why = case_module.read_small(Path(path))
    if value is None:
        raise RequestError(2, f"the params file {safe_id(Path(path).name)} {why}")
    if xr._params(value):
        raise RequestError(2, "the params are a table of at most 20 keys, plain tokens, each value one printable line of at most 200 characters")
    return value


def _kit(case, role, action_id):
    """(the `action` table of a request, the inputs list) from the kit of the asker's role in `inputs/loadout/`: LOADOUT's words, read the cautious way.
    A kit is a `loadout-kit/1`; its `actions` rows say `state`, `action_effect`, `gate`, `reversible`. A role record (no rows) names the action or not. With no
    kit for the role every word is null."""
    held = brief_module.find_loadout(case, role)
    out = {"id": action_id, "loadout": None, "action_effect": None, "reversible": None, "gate": None, "label": None, "named": None}
    if held is None:
        return out, []
    out["loadout"] = {"name": held["name"], "sha256": held["sha256"]}
    inputs = [{"name": held["name"], "path": f"{brief_module.LOADOUT}/{held['name']}", "kind": "loadout", "sha256": held["sha256"]}]
    record, _ = spine.read(held["path"])
    record = record if isinstance(record, dict) else {}
    rows = record.get("actions") if isinstance(record.get("actions"), list) else []
    if record.get("schema") == "loadout-kit/1":
        row = next((r for r in rows if isinstance(r, dict) and r.get("id") == action_id), None)
        out["named"] = row is not None
        if row is not None:
            word = lambda key: row[key] if isinstance(row.get(key), str) and is_one_line(row[key], 60) and row[key] else None
            out.update(action_effect=word("action_effect"), gate=word("gate"), label=word("state"))
            out["reversible"] = True if row.get("reversible") in (True, "true") else False if row.get("reversible") in (False, "false") else None
    else:
        out["named"] = action_id in [r for r in rows if isinstance(r, str)]
    return out, inputs


def launch_roles(case, exe):
    """(the launch's request, why) for the launch an action is asked under: found by the exec id in the case."""
    run = store.run_of(case, exe)
    if run is None or run["kind"] != "launch":
        return None
    return store.request_of(case, run["request"]["id"])


def role_is(case, exe, as_role):
    """The words of `role_is`: what the hub can say of the role the asker claims, for an action asked under a launch."""
    if exe is None:
        return "a stated claim, not checked"
    launched = launch_roles(case, exe)
    doer = launched["doer"] if launched else None
    if doer is None:
        return "a stated claim, not checked"
    if as_role == doer["role"]:
        return f"the role of launch {exe}"
    if doer.get("group"):
        found = brief_module.find_group(case, doer["group"])
        if found and as_role in [m.get("ref") for m in found["data"].get("members", []) if isinstance(m, dict)]:
            return "the ref of a member of its group"
    return "a stated claim, not checked"


def action_request(case, action_id, undo, params, reason, evidence, for_exe, by, as_role, adapter, made_at, described=None):
    """The request for one action. Raises RequestError."""
    if not (isinstance(action_id, str) and TOKEN.fullmatch(action_id) and not action_id.endswith(":undo")):
        raise RequestError(2, "--action is the action's id, a plain token (no :undo: that is --undo)")
    by, as_role = _principal(by, as_role, True)
    if not (isinstance(reason, str) and is_one_line(reason, 200) and reason):
        raise RequestError(2, "--reason is one printable line of 1 to 200 characters")
    evidence = list(evidence or [])
    if len(evidence) > xr.CAPS["evidence"] or any(xr._evidence(e) for e in evidence):
        raise RequestError(2, "--evidence is at most 20 hashes or locators (scheme:rest)")
    if for_exe is not None and not xr.EXE.fullmatch(for_exe):
        raise RequestError(2, "--for is the id of a launch: exe- and twelve hex digits")
    if for_exe is not None and launch_roles(case, for_exe) is None:
        raise RequestError(1, f"no launch {safe_id(for_exe)} is recorded in this case")
    action, inputs = _kit(case, as_role, action_id)
    word = action_id + (":undo" if undo else "")
    got = described or {"version": None, "describe_sha256": None}
    request = {"schema": xr.REQUEST, "case": case.meta["id"], "kind": "action", "word": word, "verb": "undo" if undo else "do", "step": None,
               "adapter": {"name": adapter.name, "kind": "act", "version": got["version"], "describe_sha256": got["describe_sha256"]},
               "doer": None, "brief": None, "action": action, "for": for_exe, "by": by, "as_role": as_role, "role_is": role_is(case, for_exe, as_role),
               "reason": reason, "evidence": evidence, "params": params, "inputs": inputs, "made_at": made_at}
    return seal(request)


def acting(table, name):
    """The action adapter a dry run names: `--adapter NAME`, else the only one listed. (Which one declares the action is known only by `describe`.)"""
    adapters = table.of("act")
    if name is not None:
        found = table.find("act", name)
        if found is None:
            raise RequestError(1, f"no action adapter {safe_id(name)} is listed in the table of adapters")
        return found
    if not adapters:
        raise RequestError(1, "no action adapter is listed in the table of adapters: nothing can be started")
    if len(adapters) > 1:
        raise RequestError(2, "several action adapters are listed and no --adapter NAME is given: only `describe` can say which declares the action, and a dry run does not ask")
    return adapters[0]

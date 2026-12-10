"""Scenarios for the gate: a plain dict of leaves (`passing_action()`, `passing_launch()`), written into a bare case folder, so that the gate and the
independent oracle read the same files. A test changes one leaf and asks again."""

import copy
import json
from pathlib import Path

from hublib import case as case_module, records as spine
from hublib.canon import sha256
from hublib.executor import records as xr
from tests.exec import make

T0 = "2026-12-10T09:00:00Z"
LIST_AT, LEVEL_AT, REQ_AT, DEC_AT, AT = "2026-12-10T09:00:00Z", "2026-12-10T09:30:00Z", "2026-12-10T10:00:00Z", "2026-12-10T10:00:00Z", "2026-12-10T10:05:00Z"
ACTION = "action.isolate-workstation"


def entry(**over):
    base = {"id": "ACT-BG-01", "what": "Cut one workstation off the network while an intruder is active on it", "decision": "accept", "library": "hub",
            "about_kind": "action", "change": ACTION, "role": "incident-responder", "from_level": "emergency", "tell": "now", "checked_by": "hub exec gate"}
    base.update(over)
    return base


def actions(**over):
    base = {"schema": "hub-actions/1", "id": "ACTIONS-0002", "issued_by": "person:owner", "made_at": LIST_AT, "levels": ["routine", "raised", "emergency"],
            "action": [entry()],
            "restraint": [{"id": "RST-BG-01", "what": "No delegate puts a machine back on the network", "library": "hub", "about_kind": "action",
                           "change": ACTION + ":undo", "never": True, "checked_by": "hub exec gate"}]}
    base.update(over)
    return base


def level(word="emergency", by="person:owner", at=LEVEL_AT, ident="LEVEL-0002"):
    return {"schema": "hub-level/1", "id": ident, "level": word, "set_by": by, "made_at": at}


def decision(ident="dec-1", by="model:helper", word="accept", at=DEC_AT, role="incident-responder", entry_id="ACT-BG-01", level_word="emergency", sha=None, list_id="ACTIONS-0002",
             list_sha=None, reason="asked by the caller"):
    body = {"schema": "phase-decision/1", "id": ident, "decision": word, "reason": reason, "by": by, "made_at": at,
            "about": {"library": "hub", "item": "REQ", "item_sha256": sha or "REQSHA"}}
    if not by.startswith("person:"):
        body.update(origin="delegated", as_role=role, under={"actions": list_id, "actions_sha256": list_sha or "LISTSHA", "entry": entry_id, "level": level_word})
    return body


def passing_action():
    return {"at": AT, "unreviewed": 5,
            "request": {"made_at": REQ_AT, "by": "model:helper", "as_role": "incident-responder", "reason": "an intruder is active",
                        "adapter": {"name": "containment", "kind": "act", "version": "1.0", "describe_sha256": make.H},
                        "action": {"id": ACTION, "loadout": {"name": "kit.toml", "sha256": make.H2}, "action_effect": "changes", "reversible": True, "gate": "none",
                                   "label": "approved-stated", "named": True}},
            "list": actions(), "levels": [level()], "decisions": [decision()], "loop": {"automation_mode": "semi", "gate": None},
            "adapter": {"found": True, "usable": True, "describe_sha256": make.H, "shapes": [], "actions": [ACTION], "verbs": ["describe", "do", "undo"]},
            "claim": False, "runs": [], "reviews": [], "launches": []}


def passing_launch():
    s = passing_action()
    s["list"] = actions(action=[entry(about_kind="launch", change="agent-desk", from_level="routine", role="loop-manager", id="ACT-L-01")], restraint=[])
    s["levels"] = []
    s["request"] = {"made_at": REQ_AT, "kind": "launch", "word": "agent-desk", "verb": "start", "step": "only", "adapter": {"name": "agent-desk", "kind": "launch", "version": "1.0", "describe_sha256": make.H},
                    "doer": {"role": "agent-r", "shape": "single-agent", "group": None}, "brief": {"id": "brf-1", "folder": "briefs/only_20261210T100000Z"}, "action": None,
                    "by": "model:conductor", "as_role": "loop-manager", "reason": None, "evidence": [], "params": {}, "inputs": []}
    s["decisions"] = [decision(entry_id="ACT-L-01", role="loop-manager", level_word="routine")]
    s["adapter"] = {"found": True, "usable": True, "describe_sha256": make.H, "shapes": ["single-agent"], "actions": [], "verbs": ["describe", "start", "status", "stop"]}
    s["loop"] = {"automation_mode": "semi", "gate": None}
    return s


def write(root, scenario, kind="action", with_loop=True):
    """Write a scenario into the folder `root` and return (Case, request, at, adapter, unreviewed). `decisions` name the request and the list by the
    placeholders REQ, REQSHA and LISTSHA, which are filled in here."""
    root = Path(root)
    s = copy.deepcopy(scenario)
    request = make.request(**s["request"]) if kind == "action" else make.launch(**s["request"])
    listing = s["list"]
    lsha = spine.sha256_of(listing) if listing is not None else None
    if listing is not None:
        _w(root / "records/authority/list.json", listing)
    for number, record in enumerate(s["levels"]):
        _w(root / f"records/authority/level{number}.json", record)
    for number, record in enumerate(s["decisions"]):
        record = json.loads(json.dumps(record).replace('"REQSHA"', json.dumps(request["sha256"])).replace('"REQ"', json.dumps(request["id"])).replace('"LISTSHA"', json.dumps(lsha or "0" * 64)))
        if record["about"]["item"].startswith("exe-") is False and record["about"]["item"] != request["id"]:
            pass
        _w(root / f"records/decisions/d{number}.json", record)
    root.mkdir(parents=True, exist_ok=True)
    words = [f'automation_mode = "{s["loop"]["automation_mode"]}"'] if s["loop"].get("automation_mode") else []
    gate = f'gate = "{s["loop"]["gate"]}"\n' if s["loop"].get("gate") else ""
    if with_loop:
        (root / "loop.toml").write_text("\n".join(words) + f'\n[[steps]]\nid = "only"\n{gate}', encoding="utf-8")
    if s["claim"]:
        (root / "exec/claims").mkdir(parents=True, exist_ok=True)
        (root / "exec/claims" / request["id"]).write_bytes(b"")
    for run in s["runs"]:
        _w(root / f"exec/runs/{run['id']}.json", run)
    for launch in s["launches"]:
        _w(root / f"exec/requests/{launch['request']['id']}.json", launch["request"])
        _w(root / f"exec/runs/{launch['run']['id']}.json", launch["run"])
        for number, event in enumerate(launch.get("events", [])):
            _w(root / f"exec/events/{event['id']}.json", event)
    return case_module.Case(root, {"id": "demo"}), request, s["at"], s["adapter"], s["unreviewed"]


def _w(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=1), encoding="utf-8")


def set_leaf(scenario, path, value):
    """A copy of a scenario with the leaf at `path` (a list of keys and positions) replaced."""
    out = copy.deepcopy(scenario)
    here = out
    for key in path[:-1]:
        here = here[key]
    here[path[-1]] = value
    return out

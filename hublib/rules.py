"""What checks a rule (docs/orient.md, section 5). Every key of a loop step, every rule a loop record states in words, and every entry of a list of
authorized actions is shown with the name of the check of THIS hub that enforces it, or `nothing`. No page calls anything enforced unless a named
check of this hub enforces it: a rule that says `checked_by = "nothing"`, or a name this hub has no check for, is advisory.
"""

from . import loop as loop_module, records
from .text import shown

# the names of the checks this hub has, and nothing else
CHECKS = ("hub orient", "hub decide check", "hub loop next", "hub loop run", "hub loop step", "hub loop reader", "hub case replay", "hub record check", "hub doer back", "hub exec gate", "hub exec run", "hub exec replay", "hub exec review")
NOTHING = "nothing"

# what enforces each key of a loop step today
STEP = {"id": "hub loop reader", "phase": "hub loop reader", "hand_in": "hub loop reader", "arguments": "hub loop reader",
        "argument_files": "hub loop reader", "needs_back": "hub loop next", "ask": "hub loop reader", "next": "hub loop next",
        "doer.role": "hub doer back", "doer.shape": "hub exec gate", "doer.group": NOTHING,
        **{k: NOTHING for k in loop_module.LOADOUT_STEP}, "gate": "hub exec gate"}
# what a check covers where it does not cover the whole key (docs/executor.md, section 9)
SAYS = {"doer.shape": " where the hub launches; by nothing where a person hands the brief over", "gate": " (launches only)"}
LOOP_KEYS = {"automation_mode": "hub exec gate"}


def named(check):
    """(the check's name where this hub has it, else `nothing`) for a `checked_by` a record states."""
    return check if isinstance(check, str) and check in CHECKS else NOTHING


def _s(value, cap=200):
    return shown(value if isinstance(value, str) else "", cap)[0]


def of_loop(path):
    """{steps: [{id, keys: [{key, checked_by}]}], rules: [{text, checked_by, advisory}], orient} for a loop file. Raises loop.LoopError."""
    found = loop_module.read(path)
    raw, _ = records.read(path)
    steps = []
    for number, step in enumerate(raw.get("steps", []), 1):
        keys = []
        for key in step:
            if key == "doer" and isinstance(step[key], dict):
                keys += [{"key": f"doer.{k}", "checked_by": STEP[f"doer.{k}"]} for k in sorted(step[key]) if f"doer.{k}" in STEP]
            else:
                keys.append({"key": key, "checked_by": STEP.get(key, NOTHING)})
        steps.append({"id": _s(step.get("id", step.get("name")), 60), "keys": keys})
    rules = [{"text": _s(r["text"], 400), "checked_by": named(r["checked_by"]), "stated": _s(r["checked_by"], 100),
              "advisory": named(r["checked_by"]) == NOTHING} for r in found.rules]
    loop_keys = [{"key": k, "checked_by": v} for k, v in LOOP_KEYS.items() if k in raw]
    return {"loop": _s(found.id, 100), "steps": steps, "rules": rules, "orient": found.orient, **({"loop_keys": loop_keys} if loop_keys else {})}


def text_of(data):
    lines = [f"loop {data['loop']}"]
    for step in data["steps"]:
        lines.append(f"step {step['id']}")
        lines += [f"  {k['key']}: " + (f"checked by {k['checked_by']}{SAYS.get(k['key'], '')}" if k["checked_by"] != NOTHING else "advisory: checked by nothing")
                  + (" (a claim, compared with the records' makers)" if k["key"] == "doer.role" else "") for k in step["keys"]]
    for k in data.get("loop_keys", []):
        lines.append(f"{k['key']}: checked by {k['checked_by']} (launches only)")
    if data["orient"]:
        lines.append("orient: " + ", ".join(f"{k} = {v}" for k, v in sorted(data["orient"].items())) + "  (weighs findings: checked by hub orient)")
    for r in data["rules"]:
        lines.append(f"rule: {r['text']}  [" + ("advisory: checked by nothing" if r["advisory"] else f"checked by {r['checked_by']}") + "]")
    return "\n".join(lines) + "\n"


def of_actions(listing):
    """[{kind, id, text, checked_by, advisory}] for the entries of a list of authorized actions: an entry that names a check this hub has is enforced by it."""
    out = []
    for kind in ("action", "restraint"):
        for row in listing.get(kind) if isinstance(listing.get(kind), list) else []:
            if isinstance(row, dict):
                held = named(row.get("checked_by")) != NOTHING and not (kind == "restraint" and "only_within" in row)
                out.append({"kind": kind, "id": _s(row.get("id"), 60), "text": _s(row.get("what"), 200), "checked_by": named(row.get("checked_by")) if held else NOTHING,
                            "advisory": not held})
    return out

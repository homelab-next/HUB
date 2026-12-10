"""The decision a model or a persona states in the same call that would run (docs/executor.md, section 5, "How a decision gets there"). The hub decides
nothing by this: the caller did, and the gate judges it like any decision. Pure: it makes the record; filing it is the caller's."""

from .. import records as spine
from ..canon import sha256
from . import gate as gate_module


def make(request, facts, by, as_role, entry_id, at):
    """(the decision, how its entry was found) for the go a caller states, or (None, why not). The entry is the one named, else the first entry of E7
    (the entries whose accept now would pass); `under` is filled from it; the record says which in its `reason`."""
    listing = facts.list_in_force
    if listing is None:
        return None, "no list of authorized actions is in the case: there is no entry to decide under"
    word, _ = spine.level_in_force(listing.value, [f.value for f in facts.levels if f.value["made_at"] <= at], at)
    entries = [e for e in listing.value.get("action", []) if isinstance(e, dict) and isinstance(e.get("id"), str)] if isinstance(listing.value.get("action"), list) else []
    if entry_id is not None:
        if entry_id not in [e["id"] for e in entries]:
            return None, f"the list in force has no entry {entry_id[:60]}"
        how = f"under {entry_id}, named by the caller"
    else:
        may = gate_module.who({**request, "by": by, "as_role": as_role}, facts, at, gate_module.BRAKE_DEFAULT)["may"]
        if not may:
            return None, "no entry of the list in force would allow this request now: the caller named none"
        entry_id = may[0]["entry"]
        how = f"under {entry_id}, the first entry that would pass: the caller named none"
    body = {"schema": spine.DECISION, "decision": "accept", "reason": f"asked by the caller {how}", "by": by, "made_at": at, "origin": "delegated", "as_role": as_role,
            "about": {"library": "hub", "item": request["id"], "item_sha256": request["sha256"]},
            "under": {"actions": listing.value.get("id"), "actions_sha256": listing.sha256, "entry": entry_id, "level": word}}
    return {**body, "id": "dec-" + sha256(body)[:12]}, how

"""Delegated decisions in a case (docs/revision-6.md, section 6): what the hub does with the list of authorized actions and the level.

HUB is handed the list and the level and computes neither; it knows nothing about what raises a level. The one rule of whether a decision
counts is `records.counts` (read by every module and both checkers). Here it is only ASKED: for a decision about a row of a case's documents
(`verdict`), for who may decide a row that waits (`who`), and for the notice a decision that counts under an entry with `tell = "now"` writes
(`notice`). Nothing here decides anything and nothing here is delivered: a notice is a record in the case, and delivering it is not HUB's.
"""

import json

from . import inputs, phasedoc, records, registry as registry_module
from .text import one_line

FOLDER = "records/authority"
NOTICES = "records/notices"
FAR = "9999-12-31T23:59:59Z"            # a time later than every level record: "the level in force now" is the newest one handed in
ASSUMED = "the row's kind is not known yet: an entry that names one is read as fitting, and says so"


def paths(case):
    """[Path] of what the case holds under records/authority: the folder, when it holds any file."""
    return [case.root / FOLDER] if case.has_files(FOLDER) else []


def case_inputs(case, registry=None):
    """(Loaded of the authority records and every document of the case, the documents by token): what a decision is read against."""
    docs, _ = case.documents()
    held = [case.root / "inputs"] if case.has_files("inputs") else []                     # a lesson document handed in is read here too
    loaded = inputs.read_all([*paths(case), *held, *[d.path for d in docs]], registry)
    live = {}
    for doc in docs:
        live[doc.token] = doc
    return loaded, live


def _lessons(token, loaded, registry):
    return phasedoc._lessons_for(token, list(loaded._all()), registry)


def verdict(rec, loaded, live, registry=None):
    """(the module token the decision was read by or None, the answer of records.delegation) for a decision record of a case. The decision is read
    by the live document of the module it is about (an item of that module's document) or that a lesson was addressed to; where no live document
    holds it, the answer is the one given with no item (an entry that names a kind then does not fit)."""
    registry = registry or registry_module.default()
    about = rec.get("about") if isinstance(rec.get("about"), dict) else {}
    every = list(loaded._all())
    sender = (registry.find(about.get("library")) or {}).get("token")
    held = next((i for i in (live[sender].data.get("items") or []) if isinstance(i, dict) and i.get("id") == about.get("item")), None) if sender in live else None
    target = (registry.find(held.get("for")) or {}).get("token") if held and isinstance(held.get("for"), str) else None
    for token in sorted(live):
        doc = live[token]
        if token == sender and target not in (None, sender):       # a lesson is read by the module it is addressed to, not by its sender
            continue
        lessons = _lessons(token, loaded, registry)
        if registry.find(about.get("library")) is registry.find(token) or phasedoc._lesson_hit(lessons, about):
            return token, phasedoc.delegation_of(doc.data, rec, lessons, token, every)
    if target is not None and target != sender:       # a lesson whose receiving document is not here yet: what the lesson itself says (library, change)
        change = next((r.get("text") for r in held.get("shown", []) if isinstance(r, dict) and r.get("label") == "Change"), None)
        return None, records.delegation(rec, {"library": target, "kinds": [], "change": change}, every)
    return None, records.delegation(rec, {"library": sender}, every)


def _row(doc, row_id):
    """(the `proposed` row or None, the item or None) a row ID names in a document: a proposed row's ID, or an item's."""
    rows = [r for r in doc.data.get("proposed", []) if isinstance(r, dict)]
    row = next((r for r in rows if r.get("id") == row_id), None)
    item_id = (row.get("item") or row.get("id")) if row else row_id
    item = next((i for i in doc.data.get("items", []) if isinstance(i, dict) and i.get("id") == item_id), None)
    return row, item


def who(doc, row_id, loaded, live, registry=None):
    """{owner: True, may: [{role, entry, list, tell, decision, assumed}], why: [text], level} for the row that waits in `doc`: the owner always; and
    each entry of a list that would allow a delegate to decide it at the level in force (the newest level record handed in). `why` says why none
    does, where none does. The kind and the change of the row are read from the row and from the lesson it came from; where the receiving
    document does not hold the row yet, an entry that names a kind or a change is read as fitting (`assumed`)."""
    registry = registry or registry_module.default()
    lists, levels = records._authority(loaded)
    out = {"owner": True, "may": [], "why": [], "level": None}
    if not lists:
        out["why"].append("no list of authorized actions was handed in")
        return out
    row, item = _row(doc, row_id)
    every = list(loaded._all())
    target = (registry.find(item.get("for")) or {}).get("token") if item and isinstance(item.get("for"), str) else None
    if target is not None and target != doc.token:
        # an item of this document addressed to another module (a lesson): the module that receives it decides what row it becomes, and of what
        # kind; a decision about it names the item here and is read by that module
        about = {"library": doc.token, "item": item["id"], "item_sha256": item.get("sha256") or "0" * 64}
        library = target
        change = next((r.get("text") for r in item.get("shown", []) if isinstance(r, dict) and r.get("label") == "Change"), None)
        kind = None
        there = live.get(target)
        ours = {i.get("id"): i.get("kind") for i in (there.data.get("items", []) if there is not None else []) if isinstance(i, dict)}
        named = phasedoc.lesson_concerns(item, target, set(ours))                     # P1 (1): an existing item the lesson names in `concerns`
        if named:
            kind = ours[named[0]]
        for held in [] if named else there.data.get("proposed", []) if there is not None else []:
            if isinstance(held, dict) and any(isinstance(c, dict) and c.get("kind") == "lesson" and c.get("id") == item["id"]
                                              for c in [held.get("cause"), *(held.get("also") if isinstance(held.get("also"), list) else [])]):
                own = next((i for i in there.data.get("items", []) if i.get("id") == (held.get("item") or held.get("id"))), None)
                kind = own.get("kind") if own else None
    else:
        lesson = None
        cause = (row or {}).get("cause") if isinstance((row or {}).get("cause"), dict) else {}
        found = [(inp, it, lib) for inp, it, lib in _lessons(doc.token, loaded, registry) if cause.get("kind") == "lesson" and it.get("id") == cause.get("id")]
        library = doc.token
        kind = item.get("kind") if item else None
        about = {"library": doc.token, "item": (item or {}).get("id") or row_id, "item_sha256": (item or {}).get("sha256") or "0" * 64}
        change = None
        if found:
            lesson = found[0][1]
            about = {"library": found[0][2], "item": lesson["id"], "item_sha256": lesson.get("sha256") or "0" * 64}
            change = next((r.get("text") for r in lesson.get("shown", []) if isinstance(r, dict) and r.get("label") == "Change"), None)
            ours = {i.get("id"): i.get("kind") for i in doc.data.get("items", []) if isinstance(i, dict)}
            named = phasedoc.lesson_concerns(lesson, doc.token, set(ours))                  # P1 (1)
            if named:
                kind = ours[named[0]]
    for listing, digest in lists:
        word, _ = records.level_in_force(listing, levels, FAR)
        out["level"] = word
        entries = listing.get("action") if isinstance(listing.get("action"), list) else []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            guess = {"library": library, "kind": kind, "change": change}
            assumed = []
            for key, name in (("about_kind", "kind"), ("change", "change")):
                if guess[name] is None and isinstance(entry.get(key), str):
                    guess[name] = entry[key]
                    assumed.append(name)
            words = ("accept", "reject") if entry.get("decision") == "either" else (entry.get("decision"),)
            for decision in words:
                sim = {"schema": records.DECISION, "id": "who", "decision": decision, "by": "model:who", "made_at": FAR, "about": about,
                       "as_role": entry.get("role") if entry.get("role") != "*" else "any-role",
                       "under": {"actions": listing.get("id"), "actions_sha256": digest, "entry": entry.get("id"), "level": word}}
                said = records.delegation(sim, guess, every)
                if said["counts"] and said["entry"] is not None:
                    row_out = {"role": entry["role"], "entry": entry["id"], "list": listing.get("id"), "tell": entry["tell"], "decision": decision,
                               "assumed": assumed}
                    if row_out not in out["may"]:
                        out["may"].append(row_out)
                elif said["reason"] not in out["why"]:
                    out["why"].append(f"{entry.get('id')}: {said['reason']}" if isinstance(entry.get("id"), str) else said["reason"])
    if out["may"]:
        out["why"] = []
    return out


def roles(may):
    """The roles of a `who` answer in the order seen, none twice: `loop-manager`, or `any role` for `*`."""
    found = []
    for row in may:
        role = "any role" if row["role"] == "*" else row["role"]
        if role not in found:
            found.append(role)
    return found


# ---------------------------------------------------------------- notices

def notice(rec, said, sha):
    """The phase-notice/1 for a decision that counts under an entry, or None: only an entry with `tell = "now"` writes one, at once."""
    entry = said.get("entry")
    if not said.get("counts") or entry is None or entry.get("tell") != "now":
        return None
    about = rec["about"]
    role = rec.get("as_role") if isinstance(rec.get("as_role"), str) else "not stated"
    text = one_line(f"{rec['by']} as {role} decided {rec['decision']} about {about['item']} of {about['library']} under {entry['id']} at level {said['level']}",
                    400)[0]
    return {"schema": records.NOTICE, "id": "ntc-" + sha[:12], "about": {"library": about["library"], "item": about["item"], "item_sha256": about["item_sha256"]},
            "decision": rec["decision"], "by": rec["by"], "as_role": role, "under": {k: rec["under"][k] for k in records.UNDER_KEYS},
            "made_at": rec["made_at"], "text": text}


def notice_toml(note):
    """A notice as TOML text, written once."""
    q = lambda v: json.dumps(v, ensure_ascii=True)
    lines = [f"schema = {q(note['schema'])}", f"id = {q(note['id'])}", f"decision = {q(note['decision'])}", f"by = {q(note['by'])}",
             f"as_role = {q(note['as_role'])}", f"made_at = {q(note['made_at'])}", f"text = {q(note['text'])}", "", "[about]"]
    lines += [f"{k} = {q(note['about'][k])}" for k in ("library", "item", "item_sha256")]
    lines += ["", "[under]"] + [f"{k} = {q(note['under'][k])}" for k in records.UNDER_KEYS]
    return "\n".join(lines) + "\n"


def delegated(case, registry=None):
    """[{decision, by, as_role, about, entry, level, tell, made_at, told_at_once}] of the decisions of the case that count under an entry, newest
    first (by `made_at`, then ID); `told_at_once` where a notice was written for it (`tell = "now"`)."""
    registry = registry or registry_module.default()
    loaded, live = case_inputs(case, registry)
    held = {n.get("id") for _, n in loaded.records(records.NOTICE)}
    ruled = inputs.read_all([case.root / "records" / "decisions"], registry)
    notes_ = inputs.read_all([case.root / NOTICES], registry)
    told = {n.get("id") for _, n in notes_.records(records.NOTICE)} | held
    found = []
    for inp, rec in ruled.records(records.DECISION):
        if records.problems(rec):
            continue
        token, said = verdict(rec, loaded, live, registry)
        if not (said["counts"] and said["entry"] is not None):
            continue
        entry = said["entry"]
        found.append({"decision": rec["id"], "by": rec["by"], "as_role": rec.get("as_role"), "about": {k: rec["about"][k] for k in ("library", "item")},
                      "entry": entry["id"], "level": said["level"], "tell": entry["tell"], "made_at": rec["made_at"],
                      "told_at_once": entry["tell"] == "now" and "ntc-" + inp.sha256[:12] in told})
    return sorted(found, key=lambda r: (r["made_at"], r["decision"]), reverse=True)

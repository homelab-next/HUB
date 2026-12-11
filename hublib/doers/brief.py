"""`hub doer brief` (docs/doers.md, sections 2 and 5): the folder a doer is handed for the step where the loop stands, and the record of it.

Everything read from the case (a document's item text, a loop's words, a loadout file) is hostile data: held to one printable line. Nothing here
reads a clock (the time is given), runs a program or contacts anything: it reads files and writes files. Same inputs, same bytes.
"""

import os
import re
from pathlib import Path

from .. import authority, case as case_module, handin, owed as owed_module, progress, records, registry as registry_module, rules as rules_module
from ..canon import dumps, sha256, sha256_bytes
from ..case import CaseError
from ..text import TOKEN, is_time, safe_id, shown
from . import curated_swarm, graph, person, single_agent

BRIEF = "hub-brief/1"
KEYS = ("schema", "id", "case", "step", "role", "shape", "made_at", "ask", "document", "owed", "may_decide", "may_act", "restraints", "rules", "loadout", "group", "files")
# a brief.json made before `may_act`, before `group`, or when `members` was still written is still read
_BEFORE_ACT = set(KEYS) - {"may_act"}
OLDER_KEYS = tuple(base | more for base in (set(KEYS), _BEFORE_ACT) for more in (set(), {"members"})) + tuple(
    (base | {"members"}) - {"group"} for base in (set(KEYS), _BEFORE_ACT))
ACT_CAP = 50
OWED_KEYS = ("kind", "item", "item_sha256", "text", "about", "who", "form")
ABOUT_CAP = 10
FOLDER = "briefs"
LOADOUT = "inputs/loadout"
ADAPTERS = {"person": person, "single-agent": single_agent, "curated-swarm": curated_swarm, "graph": graph}
FORM_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")
ITEMS_CAP, MEMBERS_CAP, RULES_CAP, RESTRAINTS_CAP = 50, 40, 40, 20
STEP_WORDS = {"needs_back": "nothing may run after this step while what it names is owed",
              "doer.role": "the makers of the records that come back are set beside the role",
              "doer.shape": "the shape of the doer is a request: the hub checks it only where it launches (the launcher must declare it); where a person hands the brief over nothing does"}


def _s(value, cap=200):
    return shown(value if isinstance(value, str) else "", cap)[0]


def stamp(name, made_at):
    return f"{name}_{case_module.compact(made_at)}"


def stand(case, loop, want):
    """(step, None) where the loop stands (the step of the newest run), or the step named; (None, why) where no step has been run. Raises CaseError."""
    runs, _ = case.runs()
    done = [r for r in runs if r.get("exit") in (0, 3) and isinstance(r.get("step"), str) and r["step"] in loop.by_id]
    if want is None:
        if not done:
            return None, "no step has been run yet: nothing is owed to a doer"
        want = done[-1]["step"]
    if want not in loop.by_id:
        raise CaseError(f"the loop has no step {safe_id(want)}", 1)
    return loop.by_id[want], None


def document_of(case, step):
    """The Doc the newest run of the step made, or None."""
    runs, _ = case.runs()
    mine = [r for r in runs if r.get("step") == step.id and r.get("exit") in (0, 3)]
    if not mine or not isinstance(mine[-1].get("outputs"), list) or not mine[-1]["outputs"] or not isinstance(mine[-1]["outputs"][0], dict):
        return None
    docs, _ = case.documents()
    return next((d for d in docs if d.name == mine[-1]["outputs"][0].get("name")), None)


def briefs(case, step_id):
    """[(folder name, brief data)] of the briefs of a step the case holds, oldest first; a brief that cannot be read is left out."""
    found = []
    folder = case.root / FOLDER
    if folder.is_symlink() or not folder.is_dir():
        return found
    for name in sorted(os.listdir(folder)):
        if not re.fullmatch(re.escape(step_id) + r"_[0-9]{8}T[0-9]{6}Z", name):
            continue
        data, _ = case_module.read_small(folder / name / "brief.json")
        if data is not None and readable(data):
            found.append((name, data))
    return found


def readable(data):
    """Whether a brief.json read from the case has the form this module wrote (it is hostile data too)."""
    try:
        return (data.get("schema") == BRIEF and (set(data) == set(KEYS) or set(data) in OLDER_KEYS) and isinstance(data["step"], str) and isinstance(data["id"], str)
                and isinstance(data["owed"], list) and all(isinstance(o, dict) and set(o) == set(OWED_KEYS) for o in data["owed"])
                and all(all(isinstance(o[k], str) for k in OWED_KEYS if k != "about") and isinstance(o["about"], list) for o in data["owed"])
                and isinstance(data["document"], dict) and isinstance(data["role"], str) and isinstance(data["shape"], str))
    except (KeyError, TypeError):
        return False


def find_loadout(case, role):
    """{name, sha256, path} of the loadout the case holds for a role, or None. The case holds one when `inputs/loadout/` has a `loadout-kit/1`
    whose `role` is the role (or `role.` and the role), or a `loadout-record/1` of kind `role` whose `id` is."""
    wanted = (role, f"role.{role}")
    for name, path in case.plain_files(LOADOUT):
        record, _ = records.read(path)
        if record is None:
            continue
        ident = record.get("role") if record.get("schema") == "loadout-kit/1" else record.get("id") \
            if record.get("schema") == "loadout-record/1" and record.get("kind") == "role" else None
        if ident in wanted:
            return {"name": name, "sha256": case_module.file_hash(path), "path": path}
    return None


KIT_KINDS = (("actions", "action", "actions"), ("loops", "loop", "loops"), ("skills", "skill", "skills"), ("tools", "tool", "tools"),
             ("knowledge", "knowledge item", "knowledge items"), ("memories", "memory", "memories"), ("sops", "sop", "sops"))
NOT_HELD, NOT_GIVEN, HELD = "not yet in this loadout", "not handed in", "held"


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 1000 else 1


def _summary(member):
    """One printable line of what a member's kit holds, from a `loadout-group-kit/1` member; "" where it carries none."""
    kit, persona = member.get("kit"), member.get("persona")
    if isinstance(kit, dict):
        parts = [f"{len(kit[key])} {one if len(kit[key]) == 1 else many}" for key, one, many in KIT_KINDS if isinstance(kit.get(key), list) and kit[key]]
        return _s(", ".join(parts) if parts else "empty", 200)
    if isinstance(persona, dict):
        return _s(f"persona {_s(persona.get('title'), 60)}: {_s(persona.get('text'), 120)}", 200)
    return ""


def find_group(case, ident):
    """{name, sha256, path, data} of the group the case holds for `ident`, or None: a `loadout-group-kit/1` whose `group` is it (or `group.` and it), else a
    `loadout-record/1` of kind `group` whose `id` is. `data` is {id, title, type, purpose, lead, members[{ref, count, why, kit, summary}]}."""
    wanted = (ident, f"group.{ident}")
    found = []
    for name, path in case.plain_files(LOADOUT):
        record, _ = records.read(path)
        if record is None:
            continue
        kit = record.get("schema") == "loadout-group-kit/1" and record.get("group") in wanted
        if not kit and not (record.get("schema") == "loadout-record/1" and record.get("kind") == "group" and record.get("id") in wanted):
            continue
        rows = [m for m in record.get("members", []) if isinstance(m, dict) and isinstance(m.get("ref"), str) and _s(m["ref"], 100)] \
            if isinstance(record.get("members"), list) else []
        members = []
        for m in rows[:MEMBERS_CAP]:
            if not kit:
                state, summary = NOT_GIVEN, ""
            elif m.get("held") is True:
                state, summary = HELD, _summary(m)
            else:
                state, summary = (NOT_HELD if m.get("note") == NOT_HELD else NOT_GIVEN), ""
            members.append({"ref": _s(m["ref"], 100), "count": _count(m.get("count")), "why": _s(m.get("why"), 200), "kit": state, "summary": summary})
        data = {"id": _s(ident, 100), "found": True, "title": _s(record.get("title"), 100), "type": _s(record.get("type"), 60), "purpose": _s(record.get("purpose"), 300),
                "lead": _s(record.get("lead"), 100), "members": members}
        found.append((not kit, name, {"name": name, "sha256": case_module.file_hash(path), "path": path, "data": data}))
    return min(found, key=lambda f: f[:2])[2] if found else None


def _form_name(prefix, item_id):
    return f"forms/{prefix}-{item_id if FORM_NAME.fullmatch(item_id) else 'x-' + sha256_bytes(item_id.encode('utf-8', 'surrogatepass'))[:16]}.toml"


def _rows(value):
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def _about(item, doc):
    """What the document says of an item, one printable line each: its group (the goal), its `Why`, its detail, its `shown` and `beside` rows."""
    lines = []
    for label, key in (("Goal" if item.get("kind") == "step" else "Group", "group"), ("Why", "because"), ("Detail", "detail")):
        if isinstance(item.get(key), str) and item[key].strip():
            lines.append(f"{label}: {_s(item[key])}")
    for row in [*_rows(item.get("shown")), *_rows(item.get("beside"))]:
        if isinstance(row.get("label"), str) and isinstance(row.get("text"), str):
            lines.append(f"{_s(row['label'], 40)}: {_s(row['text'])}")
    return lines[:ABOUT_CAP]


def _entries(case, loop, step, doc):
    """[{kind, item, item_sha256, text}] still owed for the step, from `owed`, with the item's own hash read from the document."""
    items = {i.get("id"): i for i in doc.data.get("items", []) if isinstance(i, dict)}
    found = []
    for row in owed_module.owed(case, loop, step, doc):
        if row["what"] == owed_module.LEDGER:
            found.append({"kind": "ledger", "item": "ledger", "item_sha256": doc.sha256, "text": _s(row["items"][0]["text"]), "about": [], "who": ""})
            continue
        kind = "outcome" if row["what"] == owed_module.OUTCOMES else "decision"
        for item in row["items"]:
            held = items.get(item["id"], {})
            found.append({"kind": kind, "item": item["id"], "item_sha256": held.get("sha256") if isinstance(held.get("sha256"), str) else "0" * 64,
                          "text": _s(item["text"]), "about": _about(held, doc), "who": ""})
    return found[:ITEMS_CAP + 1]


BACKGROUND_CAP = 4 * 2 ** 20


def background(case, doc, ids):
    """{name: path} of what the step rests on and what concerns it, as the case holds it: the limits records handed in (`inputs/limits*`: the
    plan's prerequisites and limits) and the documents of LEARN that name an item the brief owes (the reasons of a lesson). Byte copies only."""
    found = {}
    for name, path in case.plain_files("inputs"):
        if name.startswith("limits") and path.stat().st_size <= BACKGROUND_CAP:
            found[name] = path
    wanted = [i for i in ids if isinstance(i, str) and i]
    docs, _ = case.documents()
    for other in docs:
        if other.token == "learn" and other.name != doc.name and other.path.stat().st_size <= BACKGROUND_CAP:
            text = other.path.read_text(encoding="utf-8", errors="replace")
            if any(re.search(r"(?<![A-Za-z0-9-])" + re.escape(i) + r"(?![A-Za-z0-9-])", text) for i in wanted):
                found.setdefault(other.name, other.path)
    return found


def _may(case, doc, role, ids):
    """(may_decide rows, restraints) for a role: what `hub decide who` reads for each owed item, kept where the entry is the role's or any role's."""
    reg = registry_module.default()
    loaded, live = authority.case_inputs(case, reg)
    lists, _ = records._authority(loaded)
    if not lists:
        return [], []
    live[doc.token] = doc
    rows = {}
    for ident in ids:
        answer = authority.who(doc, ident, loaded, live, reg)
        for m in answer["may"]:
            if m["role"] in ("*", role):
                key = (m["entry"], m["decision"])
                row = rows.setdefault(key, {"entry": _s(m["entry"], 60), "list": _s(m["list"], 60), "decision": m["decision"], "tell": m["tell"],
                                            "level": _s(answer["level"], 60) if answer["level"] else None, "items": []})
                row["items"].append(ident)
    restraints = []
    for listing, _digest in lists:
        for r in listing.get("restraint") if isinstance(listing.get("restraint"), list) else []:
            if isinstance(r, dict) and len(restraints) < RESTRAINTS_CAP:
                restraints.append({"id": _s(r.get("id"), 60), "what": _s(r.get("what")), "never": _s(r.get("never"), 100) if "never" in r else None})
    return [rows[k] for k in sorted(rows)], restraints


def _may_act(case, role, made_at, table=None, register=None):
    """[{action, action_effect, reversible, gate, verdict, entry, level, tell}] for each action of the kit of the brief's role (docs/executor.md, section 9): what
    the gate would answer the role now (`may run under <entry>`, or `asks a person: <why>`). A kit is LOADOUT's words, read the cautious way; with no kit,
    `[]`. Nothing is started and nothing is asked of an adapter: the request is a provisional one, judged at `made_at`. Where `table` (the table of adapters) lists a
    real action adapter, which one runs the action is known only by `describe`, so the cautious way is read: the action is judged as the gate judges one on a real
    adapter, from the kept answers of the verifier only, and a go on it is a person's signed go. For a stand-in, and with no table, nothing differs."""
    held = find_loadout(case, role)
    if held is None:
        return []
    from ..executor import gate as gate_module, request as request_module, table as table_module
    record, _ = records.read(held["path"])
    rows = record.get("actions") if isinstance(record, dict) and isinstance(record.get("actions"), list) else []
    ids = [r.get("id") if isinstance(r, dict) else r for r in rows]
    facts = gate_module.Facts(case)
    real = [a for a in table.of("act") if a.real] if table is not None else []
    stand = type("Stand", (), {"name": real[0].name if real else "adapter"})()
    out = []
    for ident in [i for i in ids if isinstance(i, str) and TOKEN.fullmatch(i) and not i.endswith(":undo")][:ACT_CAP]:
        try:
            request = request_module.action_request(case, ident, False, {}, "what the brief says the gate would answer", [], None, "model:brief", role, stand, made_at)
        except request_module.RequestError:
            continue
        proofs = None
        if real:
            from ..executor import proven as proven_module
            proofs = gate_module.Proofs(True, proven_module.from_kept(case, facts, request, register))
        who = gate_module.who(request, facts, made_at, gate_module.BRAKE_DEFAULT, proofs)
        may = [m for m in who["may"] if m["role"] in ("*", role) and m["decision"] == "accept"]
        action = request["action"]
        row = {"action": ident, "action_effect": action["action_effect"], "reversible": action["reversible"], "gate": action["gate"]}
        if may:
            row.update(verdict=f"may run under {_s(may[0]['entry'], 60)}" + (gate_module.KEPT_NOTE if real else ""), entry=_s(may[0]["entry"], 60), level=_s(who["level"], 60) if who["level"] else None, tell=may[0]["tell"])
        else:
            row.update(verdict="asks a person: " + ("a person must sign the go on a real adapter; " if real else "") + (_s(who["why"][0], 200) if who["why"] else "no entry of the list allows it"),
                       entry=None, level=_s(who["level"], 60) if who["level"] else None, tell=None)
        if real:
            row["real"] = True
        out.append(row)
    return out


def _who(case, doc, ident):
    """Who may decide a row that waits: the owner always, and each role an entry allows now (`hub decide who`)."""
    reg = registry_module.default()
    loaded, live = authority.case_inputs(case, reg)
    live[doc.token] = doc
    roles = authority.roles(authority.who(doc, ident, loaded, live, reg)["may"])
    return "the owner" + (", or " + ", ".join(_s(r, 60) for r in roles) + " under an entry of the list" if roles else " only: no delegate may decide it now")


def _rules(loop, step):
    found = [{"text": r["text"], "checked_by": rules_module.named(r["checked_by"]), "advisory": rules_module.named(r["checked_by"]) == rules_module.NOTHING}
             for r in loop.rules[:RULES_CAP]]
    for key in ("needs_back", "doer.role", "doer.shape"):
        by = rules_module.STEP[key]
        found.append({"text": f"{key}: {STEP_WORDS[key]}", "checked_by": by, "advisory": by == rules_module.NOTHING})
    return found


def _ask(case, step):
    """{name, waits_for}: the words the loop file gives the step (LOADOUT's `name` and `waits_for`), one line each; its `ask` key is something else."""
    raw, _ = records.read(case.root / "loop.toml")
    for row in raw.get("steps", []) if raw else []:
        if isinstance(row, dict) and row.get("id", row.get("name")) == step.id:
            return {"name": _s(row.get("name")), "waits_for": _s(row.get("waits_for"), 400)}
    return {"name": "", "waits_for": ""}


def build(case, loop, step, doc, made_at, table=None, register=None):
    """({the data of hub-brief/1, {relative name: bytes} of the folder}) for a step that owes something. Raises CaseError."""
    if step.doer is None:
        raise CaseError(f"step {step.id} names no doer: the loop must say who it is for", 1)
    role, shape = _s(step.doer["role"], 100), step.doer["shape"]
    entries = _entries(case, loop, step, doc)
    cut = len(entries) > ITEMS_CAP
    entries = entries[:ITEMS_CAP]
    held = find_loadout(case, step.doer["role"])
    ledger = next((path for _, name, path, rec in handin.ledgers(case) if rec.get("guide") == doc.sha256), None)
    lib = doc.data.get("library", "")
    files = {}
    for e in entries:
        ident, sha = e["item"], e["item_sha256"]
        kw = {"library": lib, "id": ident, "sha256": sha, "document": doc.data["sha256"], "phase": lib}
        if e["kind"] == "outcome":
            e["form"] = _form_name("outcome", ident)
            files[e["form"]] = records.form("outcome", **kw)
            files[_form_name("issue", ident)] = records.form("issue", **kw)
            files[_form_name("progress", ident)] = progress.form(lib, ident, sha)
        elif e["kind"] == "decision":
            e["form"] = _form_name("decision", ident)
            files[e["form"]] = records.form("decision", **kw)
        elif ledger is not None:
            e["form"] = "forms/ledger.toml"
            files[e["form"]] = (case.root / ledger).read_bytes()
        else:
            command = (registry_module.default().find(doc.token) or {}).get("command", doc.token)
            e["form"] = f"the module's own command prints it, and the hub does not run it: {command} ledger new copies/{doc.name} --made-at TIME"
    may, restraints = _may(case, doc, step.doer["role"], [e["item"] for e in entries if e["kind"] != "ledger"])
    for e in entries:
        if e["kind"] == "decision":
            e["who"] = _who(case, doc, e["item"])
    files[f"copies/{doc.name}"] = doc.path.read_bytes()
    for name, path in background(case, doc, [e["item"] for e in entries]).items():
        files.setdefault(f"copies/{name}", path.read_bytes())
    named = step.doer.get("group")
    group, group_copy = None, None
    if isinstance(named, str) and step.doer["shape"] in ("curated-swarm", "graph"):
        got = find_group(case, named)
        group = got["data"] if got else {"id": _s(named, 100), "found": False, "title": "", "type": "", "purpose": "", "lead": "", "members": []}
        if got:
            group_copy = got["name"]
            files[f"copies/{got['name']}"] = got["path"].read_bytes()
    if held is not None:
        files[f"copies/{held['name']}"] = held["path"].read_bytes()
    data = {"schema": BRIEF, "id": "brf-" + sha256([case.id, step.id, made_at, doc.sha256])[:12], "case": case.id, "step": step.id, "role": role, "shape": shape,
            "made_at": made_at, "ask": _ask(case, step), "document": {"name": doc.name, "sha256": doc.sha256}, "owed": entries, "may_decide": may,
            "may_act": _may_act(case, step.doer["role"], made_at, table, register), "restraints": restraints, "rules": _rules(loop, step), "loadout": {"name": held["name"], "sha256": held["sha256"]} if held else None,
            "group": group, "files": []}
    data["_also"] = sorted(n[len("copies/"):] for n in files if n.startswith("copies/") and n != f"copies/{doc.name}" and n != (f"copies/{held['name']}" if held else "")
                           and n != (f"copies/{group_copy}" if group_copy else ""))   # for the page only: not a key of the record
    files.update(ADAPTERS[shape].files(data))
    del data["_also"]
    blobs = {name: (text if isinstance(text, bytes) else text.encode("utf-8")) for name, text in files.items()}
    data["files"] = [{"name": n, "sha256": sha256_bytes(blobs[n])} for n in sorted(blobs)]
    blobs["brief.json"] = dumps(data).encode("utf-8")
    return data, blobs, cut


def make(case, loop, want, made_at, out=None, dry=False, table=None, register=None):
    """Write the brief folder of the step where the loop stands (or `want`). Returns (data or None, folder, notes). Raises CaseError."""
    if not is_time(made_at):
        raise CaseError("--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock", 2)
    step, why = stand(case, loop, want)
    if step is None:
        return None, None, [why]
    doc = document_of(case, step)
    if doc is None:
        return None, None, [f"step {step.id} has made no document yet: nothing is owed to a doer"]
    if not any(r["what"] in (owed_module.OUTCOMES, owed_module.LEDGER, owed_module.DECISIONS) for r in owed_module.owed(case, loop, step, doc)):
        return None, None, [f"nothing is owed at step {step.id}: a doer is needed where `needs_back` is owed"]
    data, blobs, cut = build(case, loop, step, doc, made_at, table, register)
    folder = f"{FOLDER}/{stamp(step.id, made_at)}"
    if out is not None:
        target = Path(out)
        if target.is_symlink() or not target.is_dir():
            raise CaseError("--out is a folder that exists", 2)
        if os.path.lexists(target / stamp(step.id, made_at)):
            raise CaseError("--out already holds a folder for this step and time: nothing is written over it", 1)
    if os.path.lexists(case.root / folder):
        raise CaseError(f"{folder} exists: nothing is written over it", 1)
    if not dry:
        for base in [case.root / folder] + ([Path(out) / stamp(step.id, made_at)] if out is not None else []):
            for name, blob in blobs.items():
                path = base / name
                os.makedirs(path.parent, exist_ok=True)
                with open(path, "xb") as handle:
                    handle.write(blob)
        case_module.write_index(case)
    return data, folder, ([f"more than {ITEMS_CAP} items are owed: the brief lists the first {ITEMS_CAP}"] if cut else [])


def handed_out(case, loop):
    """[{brief, step, role, shape, still_owed, last_back}] for each brief the loop has not moved past and that is not answered in full: the newest brief of
    the step where the loop stands, while something is still owed for it. Once a later step has run, the record of what was owed then is the run's."""
    if loop is None:
        return []
    step, _ = stand(case, loop, None)
    if step is None:
        return []
    found = briefs(case, step.id)
    doc = document_of(case, step)
    if not found or doc is None:
        return []
    name, data = found[-1]
    left = [r for r in owed_module.owed(case, loop, step, doc) if not r.get("delegable")]
    if not left:
        return []
    from . import back
    return [{"brief": _s(data["id"], 20), "folder": f"{FOLDER}/{name}", "step": step.id, "role": _s(data["role"], 100), "shape": _s(data["shape"], 20),
             "still_owed": [{"what": r["what"], "count": r["count"], "items": [i["id"] for i in r["items"][:5]]} for r in left],
             "last_back": back.last(case, data["id"])}]

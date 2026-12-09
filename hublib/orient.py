"""The orient check (docs/orient.md): after records come back, is the work still pointed at the goal? Answered by rule, with reasons, and weighed by
the rank of the line of effort the item serves. It judges no quality, changes no document and calls nothing; it reads a case and writes ONE record,
`hub-orient/1`, into `records/orient/`. The same inputs give the same bytes: no clock is read, and `made_at` is the caller's.

Every text taken from a document or a record is hostile data: one printable line, no path, no clock time echoed.
"""

import json
import re
from pathlib import Path

from . import authority, case as case_module, inputs, owed as owed_module, records, registry as registry_module
from .canon import dumps, sha256
from .text import HEX, TOKEN, is_one_line, is_time, shown

ORIENT = "hub-orient/1"
KEYS = ("schema", "id", "case", "made_at", "read", "used", "findings", "cannot_tell", "advisory", "clean", "readable_limits", "notes")
FINDING_KEYS = ("id", "rule", "about", "record", "goal", "line", "priority", "response", "why", "sha256")
RULES = ("outcome-names-an-item-the-plan-holds", "item-serves-a-current-goal", "work-on-a-superseded-plan", "a-limit-was-crossed", "not-converging")
NOT_STATED = "not stated"
FOLDER = "records/orient"
NOTICES = "records/notices"
KIND = "orient-finding"
DONE = ("done", "done-differently")
RANK = re.compile(r"([0-9]{1,6})(?:[ ,].*)?")
CAP = 200
FINDINGS_CAP = 100


def _s(value, cap=CAP):
    """One printable line, no path and no clock time (a time in a text is cut to words)."""
    line = shown(value if isinstance(value, str) else "", cap)[0]
    line = re.sub(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", "(a time)", line)
    return re.sub(r"(?<![\w.:-])/[\w.@+-]+(?:/[\w.@+-]*)+", "(a path)", line)


def _d(value):
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def _token(value):
    return value if isinstance(value, str) and TOKEN.fullmatch(value) else None


def rank_of(item):
    """(rank or None, note or None) of a line's item: the whole number the text of its `beside` row `Rank` starts with, and nothing else."""
    rows = [r for r in _d(item.get("beside")) if r.get("label") == "Rank"]
    if not rows:
        return None, None
    found = RANK.fullmatch(rows[0].get("text")) if isinstance(rows[0].get("text"), str) else None
    if not found or int(found.group(1)) < 1:
        return None, f"the Rank row of {_s(item.get('id'), 60)} does not start with a whole number of 1 or more: read as not stated"
    return int(found.group(1)), None


class Facts:
    """What the case holds, read once: documents, records, the limits record, the authority records."""

    def __init__(self, case):
        self.case = case
        self.reg = registry_module.default()
        docs, _ = case.documents()
        self.docs = docs
        self.by = {}
        for doc in docs:
            self.by.setdefault(doc.token, []).append(doc)
        self.records = []                                     # [(kind, folder file name, record, record hash)]
        for kind in ("outcomes", "issues", "progress"):
            for name, path in case.plain_files(f"records/{kind}"):
                rec, _ = records.read(path)
                if rec is not None:
                    self.records.append((kind, name, rec, records.sha256_of(rec)))
        self.limits = self._limits_record()

    def _limits_record(self):
        found = []
        for folder in ("inputs", "inputs/limits"):
            for name, path in self.case.plain_files(folder):
                rec, _ = records.read(path)
                if rec and rec.get("schema") == "plans-limits/1":
                    found.append(rec)
        return found[-1] if found else None

    def live(self, token):
        return self.by.get(token, [None])[-1]

    def folder_rows(self):
        rows = []
        for kind in ("outcomes", "issues", "progress"):
            pairs = [[name, case_module.file_hash(path)] for name, path in self.case.plain_files(f"records/{kind}")]
            rows.append({"name": f"records/{kind}", "kind": "folder", "sha256": sha256(pairs), "members": len(pairs)})
        return rows

    def item(self, doc, ident):
        return next((i for i in _d(doc.data.get("items")) if i.get("id") == ident), None) if doc is not None else None

    def goals_in_force(self, when):
        """The newest GOALS document made not later than `when` (else the live one)."""
        found = [d for d in self.by.get("goals", []) if d.made_at <= when] if is_time(when) else []
        return found[-1] if found else self.live("goals")


def _goal_of(facts, goals, item):
    """(the goal item of a document, how it was found) of an item: the goal it rests on, or itself where it is one. None where it names none."""
    if goals is None or item is None:
        return None
    held = {i.get("id"): i for i in _d(goals.data.get("items")) if i.get("kind") == "goal"}
    if item.get("kind") == "goal" and item.get("id") in held:
        return held[item["id"]]
    for ref in [r.get("id") for r in _d(item.get("rests_on"))] + [c for c in (item.get("concerns") or []) if isinstance(c, str)]:
        if ref in held:
            return held[ref]
    return None


def _named_goal(item):
    """The goal ID an item names whether or not a document holds it: a `rests_on` ID that is a goal's ID by its shape."""
    shape = registry_module.default().id_shape("goals", "goal")
    for ref in _d(item.get("rests_on")) if item else []:
        if isinstance(ref.get("id"), str) and shape is not None and shape.fullmatch(ref["id"]):
            return ref["id"]
    return None


def priority(facts, goals, goal_id, notes):
    """(line id or None, rank or NOT_STATED) of a goal of the live GOALS document: read ONLY from the `Rank` row beside its line's item."""
    if goals is None or goal_id is None:
        return None, NOT_STATED
    goal = next((i for i in _d(goals.data.get("items")) if i.get("id") == goal_id), None)
    if goal is None:
        return None, NOT_STATED
    for line_id in goal.get("under") if isinstance(goal.get("under"), list) else []:
        line = next((i for i in _d(goals.data.get("items")) if i.get("id") == line_id and i.get("kind") == "line"), None)
        if line is not None:
            rank, note = rank_of(line)
            if note and note not in notes:
                notes.append(note)
            return _token(line_id), (rank if rank is not None else NOT_STATED)
    return None, NOT_STATED


def weighing(loop, goals, notes):
    """(ask_at, tell_at, used): the response is chosen by these ranks. The loop record's `[orient]` where it states them, else the default."""
    ranks = sorted({rank_of(i)[0] for i in _d(goals.data.get("items")) if i.get("kind") == "line" and i.get("state") != "retired"
                    and rank_of(i)[0] is not None}) if goals is not None else []
    stated = dict(getattr(loop, "orient", None) or {})
    if stated:
        ask, tell = stated.get("ask_at"), stated.get("tell_at")
        if tell is not None and ask is not None and tell < ask:
            notes.append("the loop record's [orient] has tell_at more important than ask_at: the default is used")
        else:
            return ask, tell, {"source": "the loop record", "ask_at": ask, "tell_at": tell, "ranks": ranks,
                               "rule": "a finding at ask_at or more important is asked, at tell_at or more important is told, else noted; not stated is asked"}
    if len(ranks) <= 1:
        ask, tell, text = (ranks[0] if ranks else None), None, "one line (or none states a rank): asked; not stated is asked"
    else:
        ask, tell, text = ranks[0], ranks[-2], "the most important rank is asked, the least important is noted, anything between is told; not stated is asked"
    return ask, tell, {"source": "the default", "ask_at": ask, "tell_at": tell, "ranks": ranks, "rule": text}


def respond(rank, ask, tell):
    if rank == NOT_STATED:
        return "ask"
    if ask is not None and rank <= ask:
        return "ask"
    if tell is not None and rank <= tell:
        return "tell"
    return "note"


# ---------------------------------------------------------------------------------------------------------- the rules

def _plan_for(plans, when):
    found = [p for p in plans if p.made_at <= when] if is_time(when) else []
    return found[-1] if found else None


def check(case, loop, made_at, loaded=None):
    """The `hub-orient/1` record (a dict, not written) for a case."""
    facts = Facts(case)
    notes = []
    plans = facts.by.get("plans", [])
    live_plan, live_goals = facts.live("plans"), facts.live("goals")
    superseded = {}                                           # name of a plan -> the time of the plan that supersedes it
    for plan in plans:
        named = plan.data.get("supersedes")
        if isinstance(named, dict) and isinstance(named.get("name"), str):
            superseded[named["name"]] = plan.made_at
    ask, tell, used = weighing(loop, live_goals, notes)
    findings, cannot, clean = {}, {}, set(RULES)
    ran = set()

    def add(rule, library, item, item_sha, rec, goal_id, why, goals):
        line, rank = priority(facts, goals, goal_id, notes)
        about = {"library": library, "item": item, "item_sha256": item_sha}
        ident = "ori-" + sha256([rule, library, item, item_sha, rec["sha256"]])[:12]
        row = {"id": ident, "rule": rule, "about": about, "record": rec, "goal": goal_id or NOT_STATED, "line": line or NOT_STATED, "priority": rank,
               "response": respond(rank, ask, tell), "why": _s(why),
               "sha256": sha256({"rule": rule, "about": about, "record": rec})}
        findings.setdefault(ident, row)
        clean.discard(rule)

    def tell_cannot(rule, about, reason):
        cannot.setdefault((rule, about["item"]), {"rule": rule, "about": about, "reason": _s(reason)})

    outcomes_done = {}                                        # plans item ID -> the record that says it is done
    for kind, name, rec, digest in facts.records:
        item = rec.get("item") if kind != "progress" else rec.get("about")
        ident = item.get("id", item.get("item")) if isinstance(item, dict) else None
        if kind == "outcomes" and isinstance(item, dict) and rec.get("result") in DONE and registry_module.default().find(item.get("library")) is facts.reg.find("plans"):
            outcomes_done.setdefault(ident, {"schema": rec.get("schema"), "id": _token(rec.get("id")) or "by-hash", "sha256": digest})
    for kind, name, rec, digest in facts.records:
        if kind == "progress":
            continue
        item = rec.get("item")
        if not isinstance(item, dict) or facts.reg.find(item.get("library")) is not facts.reg.find("plans") or not _token(item.get("id")):
            continue
        ident, sha, when = item["id"], item.get("sha256"), rec.get("made_at")
        ref = {"schema": rec.get("schema"), "id": _token(rec.get("id")) or "by-hash", "sha256": digest}
        if not plans:
            tell_cannot(RULES[0], {"library": "plans", "item": ident}, "the case holds no plan document")
            continue
        ran.add(RULES[0])
        plan = _plan_for(plans, when)
        if plan is None:
            tell_cannot(RULES[0], {"library": "plans", "item": ident}, "the record is dated before every plan of the case")
            continue
        held = facts.item(plan, ident)
        accounted = any(r.get("item") == ident and r.get("why") == "done-by-record" for r in _d(plan.data.get("not_carried")))
        if held is not None:
            if held.get("sha256") != sha:
                add(RULES[0], "plans", ident, _hex(sha), ref, _named_goal(held), "the plan holds this item with another hash: it changed after the record was written", live_goals)
        elif not accounted:
            others = [p for p in plans if p is not plan and facts.item(p, ident) is not None]
            old = next((p for p in others if p.name in superseded and superseded[p.name] <= (when if is_time(when) else "")), None)
            guess = _named_goal(facts.item(others[-1], ident)) if others else None
            if old is not None:
                add(RULES[2], "plans", ident, _hex(sha), ref, guess,
                    "written after the plan that holds it was superseded: only the superseded plan holds this item", live_goals)
            else:
                add(RULES[0], "plans", ident, _hex(sha), ref, guess, "the plan in force when this was written does not hold this item", live_goals)
        if held is not None and held.get("kind") == "step":
            ran.add(RULES[1])
            goals = facts.goals_in_force(when)
            goal = _goal_of(facts, goals, held)
            if goals is None:
                tell_cannot(RULES[1], {"library": "plans", "item": ident}, "the case holds no GOALS document")
            elif goal is None and _named_goal(held) is None:
                tell_cannot(RULES[1], {"library": "plans", "item": ident}, "the item rests on no goal")
            elif goal is None:
                add(RULES[1], "plans", ident, _hex(sha), ref, _named_goal(held), "the goal this item serves is not in the GOALS document in force", live_goals)
            elif goal.get("state") == "retired":
                add(RULES[1], "plans", ident, _hex(sha), ref, goal["id"], "the goal this item serves is retired in the GOALS document in force", live_goals)
    if plans:
        ran.add(RULES[2])
    # ---- a limit was crossed: what a rule can read
    advisory, readable = [], []
    if live_plan is not None:
        ran.add(RULES[3])
        steps = {i.get("detail"): i for i in _d(live_plan.data.get("items")) if i.get("kind") == "step" and i.get("state") == "current"}
        plan_ref = {"schema": "phase-document/1", "id": live_plan.name, "sha256": live_plan.sha256}
        for lim in _d(live_plan.data.get("items")):
            if lim.get("kind") != "limit" or lim.get("state") != "current" or not _token(lim.get("id")):
                continue
            detail = lim.get("detail") if isinstance(lim.get("detail"), str) else ""
            about = {"library": "plans", "item": lim["id"], "item_sha256": _hex(lim.get("sha256"))}
            if detail.startswith("wait:") and ">" in detail:
                first, second = detail[5:].split(">", 1)
                a, b = steps.get(first), steps.get(second)
                if a is None or b is None:
                    tell_cannot(RULES[3], {"library": "plans", "item": lim["id"]}, "a step the wait names is not current in the live plan")
                elif a["id"] in outcomes_done and b["id"] not in outcomes_done:
                    add(RULES[3], "plans", lim["id"], about["item_sha256"], outcomes_done[a["id"]], _named_goal(a),
                        f"{_s(a['id'], 40)} is reported done while this limit says it waits for {_s(b['id'], 40)}, which no record shows done", live_goals)
                readable.append(lim["id"])
            elif detail.startswith("exclude:"):
                hit = steps.get(detail[8:])
                if hit is not None and hit["id"] in outcomes_done:
                    add(RULES[3], "plans", lim["id"], about["item_sha256"], outcomes_done[hit["id"]], _named_goal(hit),
                        f"{_s(hit['id'], 40)} is reported done although this limit excludes it", live_goals)
                readable.append(lim["id"])
            elif detail == "cap":
                if not (facts.limits and isinstance(facts.limits.get("max_steps_per_goal"), int) and not isinstance(facts.limits["max_steps_per_goal"], bool)):
                    tell_cannot(RULES[3], {"library": "plans", "item": lim["id"]}, "no limits record with max_steps_per_goal is in the case: the cap is not read")
                    advisory.append((lim, "the cap is stated in words; no limits record says its number"))
                    continue
                count = {}
                for step in steps.values():
                    if not step.get("lane"):
                        goal = _named_goal(step)
                        if goal:
                            count[goal] = count.get(goal, 0) + 1
                for goal, n in sorted(count.items()):
                    if n > facts.limits["max_steps_per_goal"]:
                        add(RULES[3], "plans", lim["id"], about["item_sha256"], plan_ref, goal,
                            f"{n} steps are current for {_s(goal, 60)}; the limits record allows {facts.limits['max_steps_per_goal']}", live_goals)
                readable.append(lim["id"])
            else:
                advisory.append((lim, "no rule of the hub can read this limit"))
    # ---- not converging
    ran.add(RULES[4])                                          # it ran: with no progress record it found nothing
    by_item = {}
    for kind, name, rec, digest in facts.records:
        about = rec.get("about")
        if kind == "progress" and isinstance(about, dict) and _token(about.get("item")) and not progress_problems(rec):
            by_item.setdefault((about.get("library"), about["item"]), []).append((rec.get("made_at"), rec.get("id"), rec, digest))
    for (library, ident), rows in sorted(by_item.items(), key=lambda kv: str(kv[0])):
        rows.sort(key=lambda r: (r[0], r[1], r[3]))
        if len(rows) >= 2 and rows[-1][2].get("closer") == "no" and rows[-2][2].get("closer") == "no":
            newest = rows[-1][2]
            holder = next((i for i in (facts.item(p, ident) for p in reversed(plans)) if i is not None), None) if library == "plans" else None
            add(RULES[4], library, ident, _hex(newest["about"].get("item_sha256")), {"schema": records_progress(), "id": newest["id"], "sha256": rows[-1][3]},
                _named_goal(holder) if holder else None, "the two newest progress records on this item both answer no", live_goals)
    for rule in RULES:
        if rule not in ran:
            clean.discard(rule)
    ordered = sorted(findings.values(), key=lambda f: ({"ask": 0, "tell": 1, "note": 2}[f["response"]], f["rule"], f["about"]["item"], f["id"]))
    if len(ordered) > FINDINGS_CAP:
        notes.append(f"{len(ordered) - FINDINGS_CAP} more finding(s) were not listed")
        ordered = ordered[:FINDINGS_CAP]
    read = [{"name": d.name, "kind": "document", "sha256": d.sha256} for token in sorted(facts.by) for d in facts.by[token][-1:]] + facts.folder_rows()
    ident = "orient-" + case_module.compact(made_at)
    return {"schema": ORIENT, "id": ident, "case": case.id, "made_at": made_at, "read": read, "used": used, "findings": ordered,
            "cannot_tell": sorted(cannot.values(), key=lambda c: (c["rule"], c["about"]["item"])),
            "advisory": [{"item": lim["id"], "text": _s(lim.get("text")), "why": why, "checked_by": "nothing"} for lim, why in advisory],
            "clean": sorted(r for r in clean if r in ran), "readable_limits": sorted(readable), "notes": sorted(set(notes))}


def records_progress():
    return "phase-progress/1"


def progress_problems(rec):
    from . import progress
    return progress.problems(rec)


def _hex(value):
    return value if isinstance(value, str) and HEX.fullmatch(value) else "0" * 64


# ---------------------------------------------------------------------------------------------------------- the record and its files

def problems(record):
    """The form problems of a `hub-orient/1` record."""
    if not isinstance(record, dict):
        return ["the record is not a table"]
    found = [f"the key {records._short(k)} is not one the record has" for k in sorted(record, key=str) if k not in KEYS]
    if record.get("schema") != ORIENT:
        found.append(f"schema is {ORIENT}")
    found += records._id(record) + records._time(record, "made_at")
    if not (isinstance(record.get("case"), str) and case_module.NAME.fullmatch(record["case"])):
        found.append("case is the case's id")
    for key in ("read", "findings", "cannot_tell", "advisory", "clean"):
        if not isinstance(record.get(key), list):
            found.append(f"{key} is a list")
    if not isinstance(record.get("used"), dict):
        found.append("used is a table: the weighing")
    for number, f in enumerate(record.get("findings", []) if isinstance(record.get("findings"), list) else [], 1):
        if not isinstance(f, dict):
            found.append(f"finding {number} is a table")
            continue
        found += [f"finding {number}: the key {records._short(k)} is not one it has" for k in f if k not in FINDING_KEYS]
        if f.get("rule") not in RULES:
            found.append(f"finding {number}: rule is one of the rules of the check")
        if f.get("response") not in ("note", "tell", "ask"):
            found.append(f"finding {number}: response is note, tell or ask")
        if not (isinstance(f.get("why"), str) and is_one_line(f["why"], CAP)):
            found.append(f"finding {number}: why is one line")
        if not (isinstance(f.get("sha256"), str) and HEX.fullmatch(f["sha256"])):
            found.append(f"finding {number}: sha256 is 64 hex digits")
    return found


def notice_problems(record):
    """The form problems of the `phase-notice/1` a `tell` finding writes (a notice about a finding, not about a decision)."""
    keys = ("schema", "id", "kind", "about", "by", "made_at", "text")
    found = [f"the key {records._short(k)} is not one the notice has" for k in sorted(record, key=str) if k not in keys]
    found += records._id(record) + records._time(record, "made_at") + records._line(record, "text")
    if record.get("kind") != KIND:
        found.append(f"kind is {KIND}")
    about = record.get("about")
    if not (isinstance(about, dict) and about.get("library") == "hub" and _token(about.get("item")) and isinstance(about.get("item_sha256"), str)
            and HEX.fullmatch(about["item_sha256"])):
        found.append("about is {library = hub, item, item_sha256}")
    return found


def _q(value):
    return json.dumps(value, ensure_ascii=True)


def notice_toml(finding, made_at):
    text = _s(f"orient: {finding['rule']} on {finding['about']['item']} of {finding['about']['library']}: {finding['why']}", 400)
    return "\n".join([f'schema = "phase-notice/1"', f"id = {_q('ntc-' + finding['id'])}", f'kind = "{KIND}"', f'by = "persona:hub-orient"', f"made_at = {_q(made_at)}",
                      f"text = {_q(text)}", "", "[about]", 'library = "hub"', f"item = {_q(finding['id'])}", f"item_sha256 = {_q(finding['sha256'])}", ""])


def write(case, record, dry=False):
    """Write the record (and the notices of the findings to be told) once; never over a file that is there. Returns (relative paths, notices)."""
    target = case.root / FOLDER / f"{record['id']}.json"
    told = [f for f in record["findings"] if f["response"] == "tell"]
    notices = [f"{NOTICES}/ntc-{f['id']}.toml" for f in told]
    if dry:
        return f"{FOLDER}/{record['id']}.json", notices
    if target.exists():
        raise case_module.CaseError(f"{FOLDER}/{record['id']}.json is already in the case: nothing is written over it", 1)
    (case.root / FOLDER).mkdir(parents=True, exist_ok=True)
    (case.root / NOTICES).mkdir(parents=True, exist_ok=True)
    with open(target, "xb") as handle:
        handle.write(dumps(record).encode("utf-8"))
    for f in told:
        path = case.root / NOTICES / f"ntc-{f['id']}.toml"
        if not path.exists():
            with open(path, "xb") as handle:
                handle.write(notice_toml(f, record["made_at"]).encode("utf-8"))
    return f"{FOLDER}/{record['id']}.json", notices


def newest(case):
    """The newest `hub-orient/1` record of the case, or None."""
    found = []
    for name, path in case.plain_files(FOLDER):
        rec, _ = case_module.read_small(path)
        if rec and rec.get("schema") == ORIENT and not problems(rec):
            found.append(rec)
    return max(found, key=lambda r: (r["made_at"], r["id"])) if found else None


def stale(case, record):
    """Whether records came back since the orient record `record` (None: none was made): the record folders differ from what it read."""
    rows = Facts(case).folder_rows()
    if record is None:
        return any(r["members"] for r in rows)
    held = {r.get("name"): r.get("sha256") for r in record.get("read", []) if isinstance(r, dict)}
    return any(held.get(r["name"]) != r["sha256"] for r in rows)


# ---------------------------------------------------------------------------------------------------------- answers

def answers(case, record):
    """{finding id: {"state": "answered"|"rejected"|"not counted"|None, "by", "decision"}} for the findings of an orient record, from the decisions of the case
    about library `hub`: a person's counts; a delegate's counts where the list has an entry for library hub and `about_kind = orient-finding` at the level."""
    reg = registry_module.default()
    loaded, _ = authority.case_inputs(case, reg)
    out = {}
    if record is None:
        return out
    want = {f["id"]: f["sha256"] for f in record["findings"]}
    for _, dec in inputs.read_all([case.root / "records" / "decisions"], reg).records(records.DECISION):
        about = dec.get("about") if isinstance(dec.get("about"), dict) else {}
        if about.get("library") != "hub" or want.get(about.get("item")) != about.get("item_sha256") or records.problems(dec):
            continue
        said = records.delegation(dec, {"library": "hub", "kind": KIND}, loaded)
        state = ("accepted" if dec["decision"] == "accept" else "rejected") if said["counts"] else "not counted"
        now = out.get(about["item"])
        if now is None or (state != "not counted" and now["state"] == "not counted") or (
                state != "not counted" and (dec["made_at"], dec["id"]) > now["_at"]):
            out[about["item"]] = {"state": state, "by": _s(dec.get("by"), 100), "decision": dec["decision"], "_at": (dec["made_at"], dec["id"])}
    return {k: {kk: vv for kk, vv in v.items() if kk != "_at"} for k, v in out.items()}


def who_may(case, finding, loaded=None):
    """The action entries that would let a delegate answer a finding now (the entry, the role, the tell word), or []."""
    loaded = loaded or authority.case_inputs(case)[0]
    lists, levels = records._authority(loaded)
    found = []
    for listing, digest in lists:
        word, _ = records.level_in_force(listing, levels, authority.FAR)
        for entry in listing.get("action") if isinstance(listing.get("action"), list) else []:
            if not isinstance(entry, dict):
                continue
            for decision in ("accept", "reject") if entry.get("decision") == "either" else (entry.get("decision"),):
                sim = {"schema": records.DECISION, "id": "who", "decision": decision, "by": "model:who", "made_at": authority.FAR,
                       "about": {"library": "hub", "item": finding["id"], "item_sha256": finding["sha256"]},
                       "as_role": entry.get("role") if entry.get("role") != "*" else "any-role",
                       "under": {"actions": listing.get("id"), "actions_sha256": digest, "entry": entry.get("id"), "level": word}}
                said = records.delegation(sim, {"library": "hub", "kind": KIND}, loaded)
                row = {"role": entry["role"], "entry": entry["id"], "tell": entry["tell"], "assumed": []}
                if said["counts"] and said["entry"] is not None and row not in found:
                    found.append(row)
    return found


def owed_rows(case, loop=None):
    """The rows of what is owed for the findings the newest orient record asks about and nobody answered: one the owner alone may answer, one a delegate may.
    [] when there is none. A rejected finding stays owed (the loop stays stopped; what happens next is the person's)."""
    record = newest(case)
    if record is None:
        return []
    said = answers(case, record)
    loaded = authority.case_inputs(case)[0]
    owner, delegate, may = [], [], []
    for f in record["findings"]:
        if f["response"] != "ask" or said.get(f["id"], {}).get("state") == "accepted":
            continue
        item = {"id": f["id"], "text": _s(f"{f['rule']} {f['about']['item']}: {f['why']}")}
        found = who_may(case, f, loaded)
        if found:
            delegate.append(item)
            may += [m for m in found if m not in may]
        else:
            owner.append(item)
    out = []
    if owner:
        out.append({"what": "orient-findings", "by": None, "items": owner[:owed_module.ROWS_CAP], "count": len(owner), "owner_only": True})
    if delegate:
        out.append({"what": "orient-findings", "by": None, "items": delegate[:owed_module.ROWS_CAP], "count": len(delegate), "delegable": True, "may": may})
    return out


# ---------------------------------------------------------------------------------------------------------- the page

def direction(case):
    """The `direction` section of the status page: the newest orient record's findings, asked first, then told, then noted."""
    record = newest(case)
    if record is None:
        return {"record": None, "stale": stale(case, None), "findings": [], "line": "direction: the orient check has not been run"}
    said = answers(case, record)
    rows = []
    for f in record["findings"]:
        rows.append({"id": f["id"], "rule": f["rule"], "item": f["about"]["item"], "library": f["about"]["library"], "priority": f["priority"],
                     "response": f["response"], "why": f["why"], "answered": said.get(f["id"])})
    line = None
    if not rows:
        n = len(record["advisory"])
        line = f"direction: nothing found by {len(record['clean'])} rule{'' if len(record['clean']) == 1 else 's'}; {n} limit{'' if n == 1 else 's'} {'is' if n == 1 else 'are'} advisory, checked by nothing"
    return {"record": record["id"], "stale": stale(case, record), "findings": rows, "line": line, "cannot_tell": len(record["cannot_tell"]),
            "advisory": len(record["advisory"]), "rules_clean": record["clean"]}


def direction_lines(data):
    lines = []
    if data["line"]:
        lines.append(data["line"])
    else:
        lines.append(f"direction (orient check {data['record']}):")
        for f in data["findings"]:
            tail = ""
            if f["answered"]:
                tail = {"accepted": f"  (answered: accepted by {f['answered']['by']})", "rejected": f"  (answered: rejected by {f['answered']['by']}; the loop stays stopped)",
                        "not counted": "  (a decision was handed in and did not count)"}[f["answered"]["state"]]
            lines.append(f"  {f['response']:4}  {f['rule']}  {f['item']}  priority {f['priority']}  {f['why']}{tail}")
    if data["stale"] and data["record"]:
        lines.append("  records came back since this check: run `hub orient CASE --made-at TIME`")
    return lines


def text_of(record):
    lines = [f"orient check {record['id']} of case {record['case']}: {len(record['findings'])} finding(s)"]
    for f in record["findings"]:
        lines.append(f"  {f['response']:4}  {f['rule']}  {f['about']['item']}  priority {f['priority']}  {f['why']}")
    for c in record["cannot_tell"]:
        lines.append(f"  cannot tell  {c['rule']}  {c['about']['item']}: {c['reason']}")
    lines.append(f"clean: {', '.join(record['clean']) or 'none'}")
    lines.append(f"{len(record['advisory'])} limit(s) are advisory, checked by nothing")
    lines += [f"note: {n}" for n in record["notes"]]
    return "\n".join(lines) + "\n"

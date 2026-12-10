"""`hub case status`: one page about a case. It reads the case and changes nothing. A case with nothing in it, and a case with a damaged file,
are served all the same: what could not be read is counted and named in a note, and the exit code is still 0.

The page is about the CASE, not about each document (docs/slice-2.md, section 2): only the newest document of each module speaks, a decided row
is not open, decisions and attention are different lists, and what was asked, done and left is counted once for each item of the plans."""

import re

from . import authority as authority_module, danger, inputs, orient as orient_module, owed as owed_module, records, registry as registry_module
from .phasedoc import stopped
from .text import one_line, shown

COMMAND = "[a command: see the document]"
_TICKED = re.compile(r"`[^`]*`")
CLOSING = ("applied", "rejected", "nothing-to-change")       # what the receiving document says of a decided row: it is taken or turned down
DONE = ("done", "done-differently")
NOT_COUNTED = "a decision was handed in and did not count"


def _s(value, cap=200):
    return shown(value if isinstance(value, str) else "", cap)[0]


def reading(value, document, cap=200):
    """(the text as this page shows it, whether a command was taken out of it). The one-line reading and the danger screen are the usual ones.
    Where the screen would withhold a text only because it names a command between backticks, the words are shown and each backticked command
    is `[a command: see the document]`; where it would still withhold, the marker is followed by the name of the document. Nothing else of the
    screen is changed."""
    text = value if isinstance(value, str) else ""
    first = shown(text, cap)[0]
    if not first.startswith("[withheld:"):
        return first, False
    line = one_line(text, 10 ** 9)[0]
    softer = _TICKED.sub(COMMAND, line)
    if softer != line:
        second = shown(softer, cap)[0]
        if not second.startswith("[withheld:"):
            return second, True
    return f"{first} (see {_s(document, 80)})", False


def _list(value):
    return value if isinstance(value, list) else []


def _dicts(value):
    return [r for r in _list(value) if isinstance(r, dict)]


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _decisions(case, reg):
    """{(module token, item id): [(record id, counts)]} for the decision records of the case."""
    found = {}
    loaded, live = authority_module.case_inputs(case, reg)
    for _, rec in inputs.read_all([case.root / "records" / "decisions"], reg).records(records.DECISION):
        about = rec.get("about") if isinstance(rec.get("about"), dict) else {}
        module = reg.find(about.get("library"))
        counted = authority_module.verdict(rec, loaded, live, reg)[1]["counts"] if not records.problems(rec) else records.counts(rec)[0]
        for key in ("item", "proposal"):
            if module is not None and isinstance(about.get(key), str):
                found.setdefault((module["token"], about[key]), []).append((rec.get("id"), counted))
    return found


def _outcomes(case, reg):
    """{(module token, item id): set of results} of the outcome records of the case."""
    found = {}
    for _, rec in inputs.read_all([case.root / "records" / "outcomes"], reg).records(records.OUTCOME):
        ref = rec.get("item") if isinstance(rec.get("item"), dict) else {}
        module = reg.find(ref.get("library"))
        if module is not None and isinstance(ref.get("id"), str) and isinstance(rec.get("result"), str):
            found.setdefault((module["token"], ref["id"]), set()).add(rec["result"])
    return found


def _sources(doc, ident):
    """The IDs a proposed row of `doc` stands on: its own, what it rests on, and the causes of the `proposed` row that made it."""
    found = {ident}
    for item in _dicts(doc.data.get("items")):
        if item.get("id") == ident:
            found |= {r.get("id") for r in _dicts(item.get("rests_on")) if isinstance(r.get("id"), str)}
    for row in _dicts(doc.data.get("proposed")):
        if row.get("id") == ident:
            for cause in [row.get("cause"), *_list(row.get("also"))]:
                if isinstance(cause, dict) and cause.get("kind") in ("lesson", "proposal", "decision") and isinstance(cause.get("id"), str):
                    found.add(cause["id"])
    return found


def _waiting(live, decisions, order):
    """([rows waiting for a decision], [rows withdrawn by their sender]) of the live documents. See docs/slice-2.md, section 2."""
    waiting, withdrawn, seen = [], [], set()
    for doc in order:
        candidates = {}
        for item in _dicts(doc.data.get("items")):
            if item.get("state") == "proposed" and item.get("legend") is not True and isinstance(item.get("id"), str):
                candidates[item["id"]] = item.get("text")
        for row in _dicts(doc.data.get("for_a_person")):
            if row.get("kind") in ("proposal", "decision") and isinstance(row.get("id"), str):
                candidates.setdefault(row["id"], row.get("text"))
        for ident, text in candidates.items():
            item = next((i for i in _dicts(doc.data.get("items")) if i.get("id") == ident), {})
            sent_to = item.get("for")
            if sent_to in live and sent_to != doc.token and any(r.get("id") == ident for r in _dicts(live[sent_to].data.get("read"))):
                continue                                       # the receiving module lists it, once
            sources = _sources(doc, ident)
            named = [d for key, found in decisions.items() for d in found if key[1] in sources and (key[0] == doc.token or key[1] != ident)]
            ids = {n[0] for n in named}
            closed = any(r.get("effect") in CLOSING and r.get("id") in sources | ids for r in _dicts(doc.data.get("read")))
            if named and closed:
                continue                                       # decided, and taken or turned down: not open
            held = next((r for r in _dicts(doc.data.get("proposed")) if r.get("id") == ident), None)
            about = held.get("item") if held and isinstance(held.get("item"), str) else ident          # the item of the document the row concerns
            row = {"document": doc.name, "id": ident, "text": _s(text, 200), "decision": None, "about": _s(about, 60)}
            sender = next((d for t, d in live.items() if t != doc.token and any(
                i.get("id") in sources - {ident} and i.get("state") == "retired" for i in _dicts(d.data.get("items")))), None)
            if named:
                counted = any(n[1] for n in named)
                effects = {r.get("effect") for r in _dicts(doc.data.get("read")) if r.get("id") in ids}
                row["decision"] = NOT_COUNTED if not counted or "counts-for-nothing" in effects else \
                    f"decided, and {doc.token} has not yet marked it applied or rejected"
                if sender is not None and row["decision"] == NOT_COUNTED:         # a decision that did not count does not keep a retired proposal waiting
                    row["sender"] = sender.name
                    if (doc.name, ident) not in seen:
                        seen.add((doc.name, ident))
                        withdrawn.append(row)
                    continue
            elif sender is not None:
                row["sender"] = sender.name
                if (doc.name, ident) not in seen:
                    seen.add((doc.name, ident))
                    withdrawn.append(row)
                continue
            waiting.append(row)
    return waiting, withdrawn


def _gaps(order):
    """The gaps of the live documents that are for a person, each once, newest document first."""
    found, seen = [], set()
    for doc in order:
        for gap in _dicts(doc.data.get("gaps")):
            if gap.get("for") != "person" or not isinstance(gap.get("id"), str):
                continue
            text, a = reading(gap.get("text"), doc.name)
            close, b = reading(gap.get("closes"), doc.name)
            if (gap["id"], text, close) in seen:
                continue
            seen.add((gap["id"], text, close))
            found.append({"document": doc.name, "id": _s(gap["id"], 60), "text": text, "to_close": close, "command_replaced": a or b,
                          "items": [_s(i, 60) for i in _list(gap.get("items")) if isinstance(i, str)]})
    return found


def _attention(docs, order):
    """The rows read as `noted` by the live documents, one group for each (sending module, receiving document). A row two live documents both
    note is listed once, under the document of the module it was sent to."""
    sent = {}
    for doc in order:
        for row in _dicts(doc.data.get("read")):
            if row.get("effect") == "noted" and isinstance(row.get("id"), str):
                sent.setdefault((row.get("from"), row["id"]), []).append((doc, row))
    groups = {}
    for (module, ident), places in sent.items():
        target = next((i.get("for") for d in reversed(docs) if d.token == module for i in _dicts(d.data.get("items")) if i.get("id") == ident), None)
        doc, row = next((p for p in places if p[0].token == target), places[0])
        groups.setdefault((module, doc.name), []).append({"id": _s(ident, 60), "text": reading(row.get("text"), doc.name)[0]})
    return [{"from": _s(m, 30), "document": d, "count": len(rows), "rows": rows}
            for (m, d), rows in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0]), reverse=True)]


def _plan_work(case, reg, docs, live, outcomes):
    """The case's plans: every `acts` item ever current in a plan counts once by its ID. {document, asked, done, no_work_owed, left, dropped, ...}."""
    plans = [d for d in docs if d.token == "plans"]
    if not plans:
        return None
    mine = live["plans"]
    ever = {}
    for doc in plans:
        for item in _dicts(doc.data.get("items")):
            if item.get("state") == "current" and item.get("legend") is not True and reg.acts("plans", item.get("kind")) is True \
                    and isinstance(item.get("id"), str):
                ever[item["id"]] = item.get("text")
    now = {i["id"]: i for i in _dicts(mine.data.get("items")) if isinstance(i.get("id"), str)}
    why = {r.get("item"): r.get("why") for r in _dicts(mine.data.get("not_carried"))}
    work = {"module": "plans", "document": mine.name, "asked": len(ever), "done": 0, "no_work_owed": 0, "left": 0, "dropped": 0,
            "done_and_dropped": [], "rows": [], "dropped_rows": []}
    for ident, text in ever.items():
        results = outcomes.get(("plans", ident), set())
        in_live = ident in now and now[ident].get("state") == "current"
        if results & set(DONE):
            work["done"] += 1
            if not in_live and why.get(ident) != "done-by-record":
                work["done_and_dropped"].append({"id": _s(ident, 60), "why": _s(why.get(ident) or "not in the live plan", 60)})
        elif "not-applicable" in results:
            work["no_work_owed"] += 1
        elif in_live:
            work["left"] += 1
            work["rows"].append({"id": _s(ident, 60), "text": _s(now[ident].get("text"), 120)})
        else:
            reason = why.get(ident) or ("retired by a later plan" if ident in now and now[ident].get("state") == "retired" else "not in the live plan")
            work["dropped"] += 1
            work["dropped_rows"].append({"id": _s(ident, 60), "text": _s(text, 120), "why": _s(reason, 60)})
    return work


def _carriers(reg, docs, live):
    """{ID: [(step ID, is it current in the live plan)]}: every `acts` step ever current in a plan document of the case, by the IDs it stands on
    (in `rests_on` the ID; in `concerns` the part after `token:`, or a bare word)."""
    now = {i.get("id") for i in _dicts(live["plans"].data.get("items")) if i.get("state") == "current"} if "plans" in live else set()
    found, seen = {}, set()
    for doc in docs:
        if doc.token != "plans":
            continue
        for item in _dicts(doc.data.get("items")):
            if item.get("state") != "current" or item.get("legend") is True or reg.acts("plans", item.get("kind")) is not True \
                    or not isinstance(item.get("id"), str):
                continue
            stands_on = {r.get("id") for r in _dicts(item.get("rests_on"))}
            stands_on |= {c.split(":", 1)[1] if ":" in c else c for c in _list(item.get("concerns")) if isinstance(c, str)}
            for ident in stands_on:
                if isinstance(ident, str) and (ident, item["id"]) not in seen:
                    seen.add((ident, item["id"]))
                    found.setdefault(ident, []).append((item["id"], item["id"] in now))
    return {k: sorted(v) for k, v in found.items()}


def _task_state(steps, done_steps):
    """(state, open step IDs): see docs/slice-2.md, section 2."""
    if not steps:
        return "not planned", []
    open_now = [s for s, in_live in steps if s not in done_steps and in_live]
    if all(s in done_steps for s, _ in steps):
        return "done", []
    if any(s in done_steps for s, _ in steps) or open_now:
        return "in hand", open_now
    return "dropped with its steps", []


def _other_work(reg, docs, live, outcomes):
    """For each live document of a module other than plans that asks work of someone: asked, done, left. When a plan of the case carries any of its
    items, each item is told by its steps instead: done, in hand, dropped with its steps, not planned."""
    carriers = _carriers(reg, docs, live)
    done_steps = {i for (token, i), results in outcomes.items() if token == "plans" and results & set(DONE)}
    found = []
    for token in sorted(live):
        if token == "plans":
            continue
        doc = live[token]
        asked = [i for i in _dicts(doc.data.get("items")) if i.get("state") == "current" and i.get("legend") is not True
                 and reg.acts(token, i.get("kind")) is True and isinstance(i.get("id"), str)]
        if not asked:
            continue
        row = {"module": token, "document": doc.name, "kind": _s(asked[0].get("kind"), 30), "asked": len(asked), "done": 0, "no_work_owed": 0,
               "left": 0, "rows": [], "by_steps": any(i["id"] in carriers for i in asked), "tasks": []}
        for item in asked:
            results = outcomes.get((token, item["id"]), set())
            if row["by_steps"]:
                steps = carriers.get(item["id"], [])
                state, open_now = _task_state(steps, done_steps)
                row["tasks"].append({"id": _s(item["id"], 60), "state": state, "open_steps": [_s(s, 60) for s in open_now],
                                     "steps": [{"id": _s(s, 60), "done": s in done_steps, "in_live_plan": in_live} for s, in_live in steps]})
            elif results & set(DONE):
                row["done"] += 1
            elif "not-applicable" in results:
                row["no_work_owed"] += 1
            else:
                row["left"] += 1
                row["rows"].append({"id": _s(item["id"], 60), "text": _s(item.get("text"), 120)})
        found.append(row)
    return found


def build(case, loop, commands=None):
    """(data, notes). `loop` is the Loop of the case, or None when it cannot be read (a note says so)."""
    reg = registry_module.default()
    docs, damaged_docs = case.documents()
    runs, damaged_runs = case.runs()
    notes = []
    if damaged_docs:
        notes.append(f"{len(damaged_docs)} file(s) in documents/ could not be read as documents: " + ", ".join(_s(n, 60) for n in damaged_docs[:5]))
    if damaged_runs:
        notes.append(f"{len(damaged_runs)} file(s) in runs/ could not be read as run records: " + ", ".join(_s(n, 60) for n in damaged_runs[:5]))
    data = {"case": {"id": case.id, "name": _s(case.meta.get("name")), "opened_at": case.meta.get("opened_at")},
            "loop": None, "standing": None, "moved_on": None, "documents": [], "left_out": [], "waiting": [], "withdrawn": [], "gaps": [],
            "attention": [], "direction": None, "work": {"plans": None, "others": []},
            "damaged": {"documents": [_s(n, 100) for n in damaged_docs], "runs": [_s(n, 100) for n in damaged_runs]},
            "runs": len(runs)}
    if loop is not None:
        data["loop"] = {"id": _s(loop.id, 100), "title": _s(loop.title), "steps": [s.id for s in loop.steps]}
        answer = owed_module.next_answer(case, loop, None)
        data["standing"] = {"last": answer["last"], "next": answer["answer"], "step": answer.get("step"), "steps": answer.get("steps", []),
                            "owed": [{**{k: r[k] for k in ("what", "by", "items", "count")}, **{k: r[k] for k in ("delegable", "owner_only", "may") if k in r}}
                                 for r in answer["owed"]]}
    else:
        notes.append("the loop of the case could not be read: where it stands is not known")
    for run in reversed(runs):
        said = run.get("owed_anyway")
        if isinstance(said, dict):
            data["moved_on"] = {"step": _s(run.get("step"), 60), "made_at": _s(run.get("made_at"), 30), "reason": _s(said.get("reason")),
                                "by": _s(said.get("by"), 100) or None, "by_is": "a stated claim, not checked",
                                "owed": [{"what": _s(o.get("what"), 30), "items": [_s(i, 60) for i in o.get("items", [])[:10]]}
                                         for o in run.get("owed", []) if isinstance(o, dict)][:5]}
            break
    # only the newest document of each module speaks: nothing is newer of its module, so nothing newer revises or supersedes it
    live = {}
    for doc in docs:
        live[doc.token] = doc
    order = sorted(live.values(), key=lambda d: (d.made_at, d.name), reverse=True)
    data["left_out"] = [d.name for d in docs if live[d.token] is not d]
    for token in sorted(live):
        doc = live[token]
        data["documents"].append({"module": token, "name": doc.name, "made_at": doc.made_at, "items": len(_list(doc.data.get("items")))})
    decisions, outcomes = _decisions(case, reg), _outcomes(case, reg)
    data["waiting"], data["withdrawn"] = _waiting(live, decisions, order)
    data["delegated"] = authority_module.delegated(case, reg)
    from .doers import brief as brief_module
    data["handed_out"] = brief_module.handed_out(case, loop)
    from .executor import view as executions_view
    data["executions"] = executions_view.build(case)
    data["direction"] = orient_module.direction(case)
    data["gaps"] = _gaps(order)
    data["attention"] = _attention(docs, order)
    data["work"] = {"plans": _plan_work(case, reg, docs, live, outcomes), "others": _other_work(reg, docs, live, outcomes)}
    return data, notes


def _step_figures(row):
    count = {k: sum(1 for t in row["tasks"] if t["state"] == k) for k in ("done", "in hand", "dropped with its steps", "not planned")}
    return f"asked {row['asked']}: " + ", ".join(f"{k} {n}" for k, n in count.items())


def _figures(row):
    parts = [f"asked {row['asked']}", f"done {row['done']}", f"no work owed {row['no_work_owed']}", f"left {row['left']}"]
    if row.get("dropped"):
        parts.append(f"dropped by a later plan {row['dropped']}")
    return ", ".join(parts)


def text_of(data):
    """The page, in this order: the loop and where it stands; what is owed and by whom; the last time work owed was moved on from; rows waiting for
    a decision; gaps a person can close; rows for attention (counts); the newest document of each module; asked, done, left for the case."""
    lines = [f"case {data['case']['id']}: {data['case']['name']} (opened {data['case']['opened_at']})"]
    loop = data["loop"]
    standing = data["standing"]
    if loop:
        lines.append(f"loop {loop['id']}: {len(loop['steps'])} steps; {data['runs']} run(s)")
    if standing:
        lines.append(f"last step: {standing['last'] or 'none yet'}")
        if standing["next"] == "run":
            lines.append(f"next: run {standing['step']}")
        elif standing["next"] == "choose":
            lines.append("next: choose " + ", ".join(standing["steps"]))
        elif standing["next"] == "done":
            lines.append("next: done")
        else:
            lines.append("next: nothing may run yet")
    if data["left_out"]:
        lines.append(f"{_plural(len(data['left_out']), 'earlier document')} {'is' if len(data['left_out']) == 1 else 'are'} left out: only the latest of each module is listed")
    lines.append("")
    lines.append("what is owed and by whom:")
    if standing and standing["owed"]:
        for row in standing["owed"]:
            lines.append("  " + owed_module.say(row) + f": {row['count']} item(s)")
            lines += [f"    {i['id']}  {i['text']}" for i in row["items"][:10]]
            if row["count"] > min(len(row["items"]), 10):
                lines.append(f"    ... and {row['count'] - min(len(row['items']), 10)} more")
    else:
        lines.append("  nothing")
    if data.get("handed_out"):
        lines.append("")
        lines.append("handed out (a brief the loop has not moved past, not yet answered in full):")
        for h in data["handed_out"]:
            lines.append(f"  {h['brief']}  step {h['step']}, for {h['role']} ({h['shape']})")
            lines += [f"    still owed: {r['what']}: {r['count']} item(s): {', '.join(r['items'])}" + (" ..." if r["count"] > len(r["items"]) else "") for r in h["still_owed"]]
            back = h["last_back"]
            lines.append("    last take-back: " + (f"{back['made_at']}: {back['filed']} filed, {back['refused']} refused, {back['kept']} kept, {back['set_aside']} set aside"
                                                  if back else "none yet"))
    if data.get("executions") is not None:
        from .executor import view as executions_view
        lines.append("")
        lines += executions_view.lines(data["executions"])
    moved = data["moved_on"]
    if moved:
        lines.append("")
        lines.append("moved on with work owed (the last time):")
        lines.append(f"  step {moved['step']}, made at {moved['made_at']}, by {moved['by'] or 'nobody named'} (a stated claim, not checked)")
        lines.append(f"  reason: {moved['reason']}")
        lines += [f"  owed then: {o['what']}: {', '.join(o['items'])}" for o in moved["owed"]]
    lines.append("")
    lines.append("waiting for a decision:")
    together = {}
    for r in data["waiting"]:
        together.setdefault((r["document"], r.get("about")), []).append(r)
    for r in data["waiting"]:
        same = together[(r["document"], r.get("about"))]
        if len(same) < 2:
            lines.append(f"  {r['document']}  {r['id']}  {r['text']}" + (f"  ({r['decision']})" if r["decision"] else ""))
        elif r is same[0]:                                              # rows that concern the same item are listed together, once
            lines.append(f"  {r['document']}  {len(same)} rows concern {r['about']} and may not all be wanted:")
            lines += [f"    {x['id']}  {x['text']}" + (f"  ({x['decision']})" if x["decision"] else "") for x in same]
    if not data["waiting"]:
        lines.append("  none")
    if data.get("delegated"):
        lines.append("")
        lines.append("decided under delegation (newest first):")
        for d in data["delegated"][:10]:
            lines.append(f"  {d['made_at']}  {d['by']} as {d['as_role'] or 'no role stated'}: {d['decision']} about {d['about']['item']} of {d['about']['library']}, "
                         f"under {d['entry']} at level {d['level']}" + ("  (told at once)" if d["told_at_once"] else "  (the owner is told afterwards)" if d["tell"] == "after" else ""))
        if len(data["delegated"]) > 10:
            lines.append(f"  ... and {len(data['delegated']) - 10} more")
    if data["withdrawn"]:
        lines.append("  withdrawn by its sender, so not waiting:")
        lines += [f"    {r['document']}  {r['id']}  {r['text']}  (withdrawn by its sender: retired in {r['sender']})"
                  + ("; a decision was handed in and did not count" if r["decision"] else "") for r in data["withdrawn"]]
    lines.append("")
    lines += orient_module.direction_lines(data["direction"])
    lines.append("")
    lines.append("gaps a person can close:")
    for g in data["gaps"]:
        lines.append(f"  {g['document']}  {g['id']}  " + (f"{stopped(g['text'])} To close it: {g['to_close']}" if g["to_close"] else g["text"]))
    if not data["gaps"]:
        lines.append("  none")
    lines.append("")
    lines.append("for attention (no decision asked):")
    for g in data["attention"]:
        lines.append(f"  {g['count']} from {g['from']}, read by {g['document']}; the first three:")
        lines += [f"    {r['id']}  {r['text']}" for r in g["rows"][:3]]
    if not data["attention"]:
        lines.append("  none")
    lines.append("")
    lines.append("newest document of each module:")
    if data["documents"]:
        lines += [f"  {d['module']:7} {d['name']}  ({d['items']} items)" for d in data["documents"]]
    else:
        lines.append("  none yet")
    lines.append("")
    lines.append("asked, done, left (for the case, each item counted once):")
    plans, others = data["work"]["plans"], data["work"]["others"]
    if plans:
        lines.append(f"  plans: {_figures(plans)}")
        lines += [f"    left  {r['id']}  {r['text']}" for r in plans["rows"]]
        if plans["dropped"]:
            lines.append("    dropped by a later plan: " + "; ".join(f"{r['id']} ({r['why']})" for r in plans["dropped_rows"]))
        if plans["done_and_dropped"]:
            lines.append(f"    {_plural(len(plans['done_and_dropped']), 'done item')} also dropped by the live plan, so not counted as dropped: "
                         + "; ".join(f"{r['id']} ({r['why']})" for r in plans["done_and_dropped"]))
    for row in others:
        if row["by_steps"]:
            lines.append(f"  {row['module']} ({row['document']}): {_step_figures(row)}")
            for t in row["tasks"]:
                if t["state"] == "in hand":
                    lines.append(f"    in hand  {t['id']}  (open: {', '.join(t['open_steps']) or 'none'})")
                elif t["state"] != "done":
                    lines.append(f"    {t['state']}  {t['id']}")
            continue
        lines.append(f"  {row['module']} ({row['document']}): {_figures(row)}")
        lines += [f"    left  {r['id']}  {r['text']}" for r in row["rows"]]
    if not (plans or others):
        lines.append("  nothing is asked of anyone yet")
    return "\n".join(lines) + "\n"

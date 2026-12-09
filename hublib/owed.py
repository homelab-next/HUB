"""What is owed before the next step may run, and what `hub loop next` answers (docs/slice-2.md, sections 3 and 4).

Read from the case alone: the last run, the loop, and what `needs_back` of the last step still lacks. Nothing here decides anything: a
module prepares, a person or an agent does the work and writes the records, and this checks that they are there and well formed.
"""

from . import handin, inputs, records, registry as registry_module
from .text import shown

OUTCOMES, LEDGER, DECISIONS = "outcomes", "ledger", "decisions"
ROWS_CAP = 50


def missing(data, record_paths, registry=None):
    """[{id, text}] of the items of a phase document an operator can act on that no outcome names (the rule of `hub missing`)."""
    reg = registry or registry_module.default()
    lib = (reg.find(data.get("library")) or {}).get("token", data.get("library"))
    named = set()
    for _, rec in inputs.read_all(record_paths, reg).records(records.OUTCOME):
        ref = rec.get("item") if isinstance(rec.get("item"), dict) else {}
        named.add(((reg.find(ref.get("library")) or {}).get("token", ref.get("library")), ref.get("id")))
    return [{"id": i["id"], "text": i.get("text", "")} for i in data.get("items", [])
            if i.get("state") == "current" and i.get("legend") is not True and reg.acts(lib, i.get("kind")) is True
            and (lib, i["id"]) not in named]


def ledger_problems(record, doc):
    """What is wrong with the form of a filled ledger written against a guide: [] when it is whole."""
    found = []
    if record.get("guide") != doc.sha256:
        found.append("it is written against another guide")
    rows = record.get("row")
    if not (isinstance(rows, list) and rows):
        return found + ["it has no rows"]
    blank = [r for r in rows if not (isinstance(r, dict) and isinstance(r.get("score"), str) and r["score"].strip())]
    if blank:
        found.append(f"{len(blank)} row(s) have no score")
    for key in ("by", "made_at"):
        if not (isinstance(record.get(key), str) and record[key]):
            found.append(f"{key} is not given")
    return found


def _line(text):
    return shown(text if isinstance(text, str) else "", 200)[0]


def owed(case, loop, step, doc, check_ledger=None):
    """[{what, by, items: [{id, text}]}] still owed after `step` made `doc` (a Doc), for each thing `step.needs_back` names.
    `check_ledger(path, doc)` is the module's own form check where one can be run: (ok, why)."""
    reg = registry_module.default()
    by = step.doer
    rows = []
    if OUTCOMES in step.needs_back:
        left = missing(doc.data, [case.root / "records" / "outcomes"], reg)
        if left:
            rows.append({"what": OUTCOMES, "by": by, "items": [{"id": i["id"], "text": _line(i["text"])} for i in left[:ROWS_CAP]],
                         "count": len(left)})
    if LEDGER in step.needs_back:
        found = [(name, path, record) for _, name, path, record in handin.ledgers(case)]
        why = []
        good = False
        for name, path, record in found:
            wrong = ledger_problems(record, doc)
            if not wrong and check_ledger is not None:
                ok, said = check_ledger(case.root / path, doc)
                wrong = [] if ok else [f"the check of the module fails it: {_line(said)}"]
            if not wrong:
                good = True
            elif record.get("guide") == doc.sha256:
                why.append(f"{name}: {'; '.join(wrong)}")
        if not good:
            text = f"a filled ledger for {doc.name}" + (f" ({'; '.join(why)})" if why else "")
            rows.append({"what": LEDGER, "by": by, "items": [{"id": "ledger", "text": _line(text)}], "count": 1})
    if DECISIONS in step.needs_back:
        named = handin.decisions_about(case, reg)
        waiting = [i for i in doc.data.get("items", []) if i.get("state") == "proposed" and isinstance(i.get("id"), str)
                   and (doc.token, i["id"]) not in named]
        if waiting:
            rows.append({"what": DECISIONS, "by": by, "items": [{"id": i["id"], "text": _line(i.get("text"))} for i in waiting[:ROWS_CAP]],
                         "count": len(waiting)})
    return rows


def say(row):
    """One line of what is owed: `owed outcomes by operator (person): 1 item(s)`."""
    by = f" by {_line(row['by']['role'])} ({row['by']['shape']})" if row.get("by") else " by nobody named"
    return f"owed {row['what']}{by}"


def next_answer(case, loop, check_ledger=None):
    """The answer of `hub loop next`: {answer: run|owed|choose|done, step?, steps?, owed?, last?, allowed}. From the case alone."""
    runs, _ = case.runs()
    done = [r for r in runs if r.get("exit") in (0, 3) and isinstance(r.get("step"), str) and r["step"] in loop.by_id]
    if not done:
        first = loop.steps[0].id
        return {"answer": "run", "step": first, "allowed": [first], "last": None, "owed": []}
    last = done[-1]
    step = loop.by_id[last["step"]]
    allowed = loop.following(step.id)
    docs, _ = case.documents()
    output = last.get("outputs", [{}])[0].get("name") if isinstance(last.get("outputs"), list) and last["outputs"] else None
    doc = next((d for d in docs if d.name == output), None)
    left = owed(case, loop, step, doc, check_ledger) if doc is not None else []
    if doc is None and step.needs_back:
        left = [{"what": "document", "by": step.doer, "items": [{"id": "document", "text": "the document of the last run is not in the case"}],
                 "count": 1}]
    base = {"allowed": allowed, "last": step.id, "owed": left}
    if left:
        return {"answer": "owed", **base}
    if not allowed:
        return {"answer": "done", **base}
    if len(allowed) == 1:
        return {"answer": "run", "step": allowed[0], **base}
    return {"answer": "choose", "steps": allowed, **base}


def text_of(answer):
    """The lines `hub loop next` prints."""
    if answer["answer"] == "run":
        return f"run {answer['step']}\n"
    if answer["answer"] == "done":
        return "done\n"
    if answer["answer"] == "choose":
        return "choose " + ", ".join(answer["steps"]) + "\n"
    lines = []
    for row in answer["owed"]:
        lines.append(say(row))
        lines += [f"  {i['id']}  {i['text']}" for i in row["items"]]
        if row["count"] > len(row["items"]):
            lines.append(f"  ... and {row['count'] - len(row['items'])} more")
    return "\n".join(lines) + "\n"

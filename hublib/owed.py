"""What is owed before the next step may run, and what `hub loop next` answers (docs/slice-2.md, sections 3 and 4).

Read from the case alone: the last run, the loop, and what `needs_back` of the last step still lacks. Nothing here decides anything: a
module prepares, a person or an agent does the work and writes the records, and this checks that they are there and well formed.
"""

from . import authority, handin, inputs, records, registry as registry_module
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
        named = _counted_items(case, reg)             # 6.1: a decision that counts for nothing leaves the row waiting, so the row stays owed
        lessons = {}                                  # an item that came from a lesson is decided by a decision about that lesson (the lesson's own ID)
        for r in doc.data.get("proposed", []):
            cause = r.get("cause") if isinstance(r, dict) and isinstance(r.get("cause"), dict) else {}
            if cause.get("kind") == "lesson" and isinstance(cause.get("id"), str):
                lessons[r.get("item") or r.get("id")] = cause["id"]
        spoken = _counted_lessons(case, reg) if lessons else set()
        waiting = [i for i in doc.data.get("items", []) if i.get("state") == "proposed" and isinstance(i.get("id"), str)
                   and (doc.token, i["id"]) not in named and lessons.get(i["id"]) not in spoken]
        if waiting:
            rows += _decision_rows(case, doc, waiting, by, reg)
    return rows


def _counted_items(case, reg):
    """{(library token, item ID)} that a decision which COUNTS names: a decision that counts for nothing (a delegate below the level, one a restraint
    stops, one under no list) does not make the row less owed."""
    loaded, live = authority.case_inputs(case, reg)
    found = set()
    for _, rec in inputs.read_all([case.root / "records" / "decisions"], reg).records(records.DECISION):
        about = rec.get("about") if isinstance(rec.get("about"), dict) else {}
        module = reg.find(about.get("library"))
        if module is not None and isinstance(about.get("item"), str) and not records.problems(rec) and authority.verdict(rec, loaded, live, reg)[1]["counts"]:
            found.add((module["token"], about["item"]))
    return found


def _counted_lessons(case, reg):
    """The IDs of the lessons a decision that COUNTS names (a person's, or a delegate's under a list at the level in force)."""
    loaded, live = authority.case_inputs(case, reg)
    found = set()
    for _, rec in inputs.read_all([case.root / "records" / "decisions"], reg).records(records.DECISION):
        about = rec.get("about") if isinstance(rec.get("about"), dict) else {}
        if isinstance(about.get("item"), str) and not records.problems(rec) and authority.verdict(rec, loaded, live, reg)[1]["counts"]:
            found.add(about["item"])
    return found


def _decision_rows(case, doc, waiting, by, reg):
    """The rows owed for the decisions that wait (revision 6). With no list of authorized actions in the case, one row, as before: every waiting row
    is the owner's. With one, the rows a delegate may decide at the level in force are a row of their own (`delegable`, with who may and under which
    entry), which does NOT stop `hub loop run`; those only the owner may decide are the other row (`owner_only`), which does."""
    def row(items, **more):
        return {"what": DECISIONS, "by": by, "items": [{"id": i["id"], "text": _line(i.get("text"))} for i in items[:ROWS_CAP]], "count": len(items), **more}
    loaded, live = authority.case_inputs(case, reg)
    if not records._authority(loaded)[0]:
        return [row(waiting)]
    live[doc.token] = doc
    owner, delegate, may = [], [], []
    for item in waiting:
        found = authority.who(doc, item["id"], loaded, live, reg)
        if found["may"]:
            delegate.append(item)
            may += [m for m in found["may"] if m not in may]
        else:
            owner.append(item)
    out = []
    if owner:
        out.append(row(owner, owner_only=True))
    if delegate:
        out.append(row(delegate, delegable=True, may=[{"role": m["role"], "entry": m["entry"], "tell": m["tell"], "assumed": m["assumed"]} for m in may]))
    return out


def _executions(case, table=None, register=None):
    """The rows for the requests of the executor that wait for a decision (docs/executor.md, section 9): none where the case holds no request. With the table
    of adapters, a request on a real adapter is judged from the kept answers of the verifier (docs/part-19.md, section 10)."""
    from .executor import view
    return view.owed_rows(case, {(a.kind, a.name) for a in table.real_adapters} if table is not None else (), register)


def say(row):
    """One line of what is owed: `owed outcomes by operator (person): 1 item(s)`. A decision a delegate may make is `owed decisions by <role> (may decide
    under <entry>), or the owner`; once a list is in the case, one only the owner may make is `owed decisions by the owner`."""
    if row.get("delegable"):
        who = ", ".join(f"{'any role' if m['role'] == '*' else _line(m['role'])} (may decide under {_line(m['entry'])})" for m in row["may"])
        return f"owed {row['what']} by {who}, or the owner"
    if row.get("owner_only"):
        return f"owed {row['what']} by the owner"
    by = f" by {_line(row['by']['role'])} ({row['by']['shape']})" if row.get("by") else " by nobody named"
    return f"owed {row['what']}{by}"


def next_answer(case, loop, check_ledger=None, table=None, register=None):
    """The answer of `hub loop next`: {answer: run|owed|choose|done, step?, steps?, owed?, last?, allowed}. From the case alone."""
    runs, _ = case.runs()
    done = [r for r in runs if r.get("exit") in (0, 3) and isinstance(r.get("step"), str) and r["step"] in loop.by_id]
    from . import orient
    if not done:
        first = loop.steps[0].id
        left = orient.owed_rows(case, loop) + _executions(case, table, register)
        return {"answer": "owed" if [r for r in left if not r.get("delegable")] else "run", "step": first, "allowed": [first], "last": None, "owed": left}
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
    from . import orient
    left = left + orient.owed_rows(case, loop) + _executions(case, table, register)      # a finding the orient check asks about, until it is answered; a request that waits
    base = {"allowed": allowed, "last": step.id, "owed": left, "orient_stale": orient.stale(case, orient.newest(case))}
    if [r for r in left if not r.get("delegable")]:                   # a row a delegate may decide does not stop the loop
        return {"answer": "owed", **base}
    if not allowed:
        return {"answer": "done", **base}
    if len(allowed) == 1:
        return {"answer": "run", "step": allowed[0], **base}
    return {"answer": "choose", "steps": allowed, **base}


def text_of(answer):
    """The lines `hub loop next` prints."""
    waiting = [r for r in answer["owed"] if r.get("delegable")] if answer["answer"] != "owed" else []
    hint = "records came back since the last orient check: run `hub orient CASE --made-at TIME`\n" if answer.get("orient_stale") else ""
    if answer["answer"] != "owed":
        head = {"run": f"run {answer.get('step')}", "done": "done", "choose": "choose " + ", ".join(answer.get("steps", []))}[answer["answer"]]
        return head + "\n" + "".join(f"(not stopping) {say(r)}: {r['count']} item(s)\n" for r in waiting) + hint
    lines = []
    for row in answer["owed"]:
        lines.append(say(row))
        lines += [f"  {i['id']}  {i['text']}" for i in row["items"]]
        if row["count"] > len(row["items"]):
            lines.append(f"  ... and {row['count'] - len(row['items'])} more")
    return "\n".join(lines) + "\n" + hint

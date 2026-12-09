"""`hub case status`: one page about a case. It reads the case and changes nothing. A case with nothing in it, and a case with a damaged file,
are served all the same: what could not be read is counted and named in a note, and the exit code is still 0."""

from . import owed as owed_module, registry as registry_module
from .text import shown

ROWS_CAP, DOCS_CAP = 40, 40


def _s(value, cap=200):
    return shown(value if isinstance(value, str) else "", cap)[0]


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
            "loop": None, "standing": None, "moved_on": None, "documents": [], "work": [], "needs_a_person": [],
            "damaged": {"documents": [_s(n, 100) for n in damaged_docs], "runs": [_s(n, 100) for n in damaged_runs]},
            "runs": len(runs)}
    if loop is not None:
        data["loop"] = {"id": _s(loop.id, 100), "title": _s(loop.title), "steps": [s.id for s in loop.steps]}
        answer = owed_module.next_answer(case, loop, None)
        data["standing"] = {"last": answer["last"], "next": answer["answer"], "step": answer.get("step"), "steps": answer.get("steps", []),
                            "owed": [{"what": r["what"], "by": r["by"], "items": r["items"], "count": r["count"]} for r in answer["owed"]]}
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
    newest = {}
    for doc in docs:
        newest[doc.token] = doc
    for token in sorted(newest):
        doc = newest[token]
        data["documents"].append({"module": token, "name": doc.name, "made_at": doc.made_at, "items": len(doc.data.get("items", []))})
        asked = [i for i in doc.data.get("items", []) if i.get("state") == "current" and i.get("legend") is not True
                 and reg.acts(token, i.get("kind")) is True]
        if asked:
            left = owed_module.missing(doc.data, [case.root / "records" / "outcomes"], reg)
            data["work"].append({"document": doc.name, "asked": len(asked), "done": len(asked) - len(left), "left": len(left),
                                 "left_items": [{"id": i["id"], "text": _s(i["text"], 120)} for i in left[:10]]})
    for doc in reversed(docs):
        for row in doc.data.get("for_a_person", []):
            if len(data["needs_a_person"]) >= ROWS_CAP:
                break
            if isinstance(row, dict):
                data["needs_a_person"].append({"document": doc.name, "id": _s(row.get("id"), 60), "kind": _s(row.get("kind"), 30),
                                               "text": _s(row.get("text"), 200)})
    return data, notes


def text_of(data):
    """The page, in this order: the loop and where it stands; what is owed and by whom; the last time work owed was moved on from; rows that
    need a person (newest document first); the newest document of each module; asked, done, left."""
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
    moved = data["moved_on"]
    if moved:
        lines.append("")
        lines.append("moved on with work owed (the last time):")
        lines.append(f"  step {moved['step']}, made at {moved['made_at']}, by {moved['by'] or 'nobody named'} (a stated claim, not checked)")
        lines.append(f"  reason: {moved['reason']}")
        lines += [f"  owed then: {o['what']}: {', '.join(o['items'])}" for o in moved["owed"]]
    lines.append("")
    lines.append("open rows that need a person, newest document first:")
    if data["needs_a_person"]:
        lines += [f"  {r['document']}  {r['id']}  {r['text']}" for r in data["needs_a_person"]]
    else:
        lines.append("  none")
    lines.append("")
    lines.append("newest document of each module:")
    if data["documents"]:
        lines += [f"  {d['module']:7} {d['name']}  ({d['items']} items)" for d in data["documents"]]
    else:
        lines.append("  none yet")
    lines.append("")
    lines.append("asked, done, left (from the newest document and the outcomes):")
    if data["work"]:
        for row in data["work"]:
            lines.append(f"  {row['document']}: asked {row['asked']}, done {row['done']}, left {row['left']}")
            lines += [f"    left  {i['id']}  {i['text']}" for i in row["left_items"]]
    else:
        lines.append("  nothing is asked of anyone yet")
    return "\n".join(lines) + "\n"

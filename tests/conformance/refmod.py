"""An invented phase module, `notes`, small enough to read in one sitting: it turns taken proposals into notes.

It is the reference the conformance kit is proved against. It reads the owner's text, proposals, decisions, issues and its own
earlier document. A line of the owner's text becomes a note only through a proposal; a proposal a person has not taken leaves
the note `proposed`. Run as `python refmod.py [--break RULE] phase|describe ...`. `--break RULE` makes the module break one rule
on purpose, so that the kit can be shown to catch it; every rule has one.
"""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from hublib import inputs, phasedoc, records  # noqa: E402
from hublib.canon import canonical, dumps  # noqa: E402
from hublib.text import is_time  # noqa: E402

TOKEN = "notes"
PATHS = []
VERSION = "0.1.0"
BREAKS = ("nondeterministic", "order", "refuse-missing", "out-needs-made-at", "overwrite", "exit-code", "bad-hash",
          "not-idempotent", "changes-incomplete", "no-cause", "outcome-edits", "path-leak", "describe", "hand-edit",
          "junk-exit0", "bad-out-code")
DESCRIBE = {
    "schema": "library-describe/1", "contract": 1, "library": TOKEN, "version": VERSION, "title": "An invented reference phase",
    "schemas": {"library-answer/1": {"private": False, "maps": []}}, "commands": [], "tools": [],
    "vocab": {"status": []},
    "phase": {
        "inputs": ["text", "record", "folder", "document"],
        "item_kinds": ["note"],
        "id_shape": {"note": "NOTE-[0-9]{3,}"},
        "same_thing": {"note": "the same ID: a proposal's own `id`, else the line of the owner's text it rests on"},
        "catalogues": [], "siblings": [],
        "reference_content": [], "case_work": ["phase-proposal/1", "phase-decision/1", "phase-outcome/1", "phase-issue/1"],
        "complete_input": "the owner's text and a proposal, taken by a person, for each line that is to become a note",
    },
}


def parse_args(argv):
    got = {"inputs": [], "case": None, "made_at": None, "out": None, "json": False}
    flags = {"--case": "case", "--made-at": "made_at", "--out": "out", "--context": "context"}
    i = 0
    while i < len(argv):
        word = argv[i]
        if word == "--json":
            got["json"] = True
        elif word in flags and i + 1 < len(argv):
            got[flags[word]] = argv[i + 1]
            i += 1
        elif word.startswith("--"):
            return None
        else:
            got["inputs"].append(word)
        i += 1
    return got


def build(loaded, case, made_at, rows, brk):
    unused = list(loaded.unused())
    if "junk-exit0" in brk:
        unused = [{**row, "fault": False} for row in unused]
    if "hand-edit" in brk:
        unused = [row for row in unused if "edited by hand" not in row["why"]]
    docs = loaded.documents_of(TOKEN)
    old_input, old = (docs[0] if docs else (None, None))
    for earlier_input, _ in docs[1:]:
        unused.append({"name": earlier_input.name, "why": "an earlier document of this module", "earlier": True})
    items = {i["id"]: dict(i) for i in old["items"]} if old else {}
    cause = {}
    gaps, read, proposed = [], [], []

    def next_id():
        number = max([int(i[5:]) for i in items if i[5:].isdigit()] + [0]) + 1
        return f"NOTE-{number:03d}"

    # proposals: a line of the owner's text becomes a note only through one
    props = []
    for inp, rec in loaded.records(records.PROPOSAL):
        found = records.problems(rec)
        if found:
            unused.append({"name": inp.name, "why": "the proposal is not whole: " + found[0], "fault": True})
            continue
        if rec["becomes"]["library"] not in (TOKEN,):
            unused.append({"name": inp.name, "why": "a proposal for another module"})
            continue
        match = inputs.match_proposal(rec, loaded)
        if match.state != "found":
            why = {"file-not-handed-in": "its file was not handed in: the note is kept as it was",
                   "line-gone": "no line of its file says it any more"}[match.state]
            unused.append({"name": inp.name, "why": why})
            continue
        props.append((inputs.norm(rec["source"]["text"]), rec["becomes"]["text"], inp, rec, match))
    for _, _, inp, rec, match in sorted(props, key=lambda p: p[:2]):
        rest = {"input": match.source.sha256, "id": match.id}
        wanted = rec["becomes"].get("id")
        same = [i for i in items.values() if rest["id"] in [r["id"] for r in i.get("rests_on", [])]]
        ident = wanted or (same[0]["id"] if same else next_id())
        before = items.get(ident)
        state = "current" if records.taken(rec) else (before["state"] if before else "proposed")
        item = phasedoc.new_item(ident, "note", rec["becomes"]["text"], state=state, rests_on=[rest])
        item["sha256"] = phasedoc.item_sha256(item)
        if before is None or {k: before.get(k) for k in item} != item:
            items[ident] = item
            cause[ident] = {"kind": "proposal", "input": inp.sha256, "id": ident, "name": inp.name}
    # the owner's file handed in again without the line retires the note; left out, it changes nothing
    for ident, item in sorted(items.items()):
        if old and ident in {i["id"] for i in old["items"]} and item["state"] != "retired" and ident not in cause:
            verdict = loaded.recheck(old, item)
            if verdict == "gone":
                names = {r["sha256"]: r["name"] for r in old["built_from"]}
                now = next(i for i in loaded.texts() if i.name == names.get(item["rests_on"][0]["input"]))
                items[ident] = {**item, "state": "retired"}
                cause[ident] = {"kind": "owner-line", "input": now.sha256, "id": item["rests_on"][0]["id"], "name": now.name}
            elif verdict == "not-handed-in":
                gaps.append({"id": f"GAP-{ident}", "text": f"{ident} could not be re-checked: its file was not handed in again.",
                             "closes": "hand the owner's file in again", "for": "hub"})
    # decisions, in the order they were made
    for inp, rec in sorted(loaded.records(records.DECISION), key=lambda p: (p[1].get("made_at", ""), p[0].sha256)):
        found = records.problems(rec)
        if found:
            unused.append({"name": inp.name, "why": "the decision is not whole: " + found[0], "fault": True})
        elif rec["about"]["library"] != TOKEN:
            unused.append({"name": inp.name, "why": "a decision about another module"})
        elif not records.counts(rec)[0]:
            unused.append({"name": inp.name, "why": "counts for nothing: " + records.counts(rec)[1]})
        elif rec["about"]["id"] not in items:
            unused.append({"name": inp.name, "why": "it names an item this document does not hold"})
        elif items[rec["about"]["id"]]["sha256"] != rec["about"]["sha256"]:
            unused.append({"name": inp.name, "why": "the item changed since it was decided: it is not applied"})
        else:
            ident = rec["about"]["id"]
            items[ident] = {**items[ident], "state": "current" if rec["decision"] == "accept" else "retired"}
            cause[ident] = {"kind": "decision", "input": inp.sha256, "id": ident, "name": inp.name}
            read.append({"kind": "decision", "input": inp.sha256, "id": ident, "done": f"set it {items[ident]['state']}",
                         "changed": True})
    # an outcome never edits an item (it goes to EVAL); an issue only suggests: a judgement waits for a decision
    for inp, rec in loaded.records(records.OUTCOME):
        unused.append({"name": inp.name, "why": "an outcome never edits an item: it goes to EVAL"})
        if "outcome-edits" in brk and rec["item"]["id"] in items:
            items[rec["item"]["id"]] = {**items[rec["item"]["id"]], "state": "retired", "detail": rec["result"]}
            cause[rec["item"]["id"]] = {"kind": "decision", "input": inp.sha256, "id": rec["item"]["id"]}
    for inp, rec in loaded.records(records.ISSUE):
        item = rec.get("item") or {}
        if rec.get("kind") in ("wrong", "unclear") and item.get("id") in items:
            proposed.append({"id": f"P-{item['id']}", "item": item["id"], "text": f"An issue says it is {rec['kind']}: look again.",
                             "cause": {"kind": "lesson", "input": inp.sha256, "id": item["id"], "name": inp.name}})
            read.append({"kind": "lesson", "input": inp.sha256, "id": item["id"], "done": "proposed a change", "changed": False})
        else:
            read.append({"kind": "lesson", "input": inp.sha256, "id": item.get("id") or "none", "done": "nothing", "changed": False})
    # gaps: what no input closed
    if not loaded.usable():
        gaps.append({"id": "GAP-input", "text": "Nothing usable was handed in.", "closes": "hand in the owner's text and proposals",
                     "for": "hub"})
    held = {r["id"] for i in items.values() for r in i.get("rests_on", [])}
    for text in loaded.texts():
        loose = [n for n, line in text.lines() if inputs.line_id(line) not in held]
        if loose:
            gaps.append({"id": f"GAP-lines-{text.name}", "text": f"{len(loose)} lines of {text.name} were not turned into notes.",
                         "closes": "write a proposal for each line that is to become a note", "for": "person"})
    count = {s: len([i for i in items.values() if i["state"] == s]) for s in phasedoc.STATES}
    headline = f"{len(items)} notes: {count['current']} current, {count['proposed']} proposed, {count['retired']} retired."
    if "nondeterministic" in brk:
        headline += f" Made at {time.time()}."
    if "path-leak" in brk and PATHS:
        headline += f" Read {os.path.abspath(PATHS[0])}"                        # a path of the machine
    if "not-idempotent" in brk and old:
        for ident in items:
            items[ident] = {**items[ident], "detail": f"seen {len(docs)} times"}
    sort_key = (lambda i: i) if "order" not in brk else (lambda i: 0)
    data = {
        "library": TOKEN, "version": VERSION, "case": case, "made_at": made_at, "headline": headline,
        "built_from": rows,
        "revised_from": {"name": old_input.name, "sha256": old["sha256"]} if old else None,
        "items": [items[i] for i in sorted(items, key=sort_key)], "assumptions": [], "gaps": sorted(gaps, key=lambda g: g["id"]),
        "changes": [], "proposed": proposed, "asked": [], "answers": [], "read": sorted(read, key=lambda r: (r["id"], r["input"])),
        "unused": sorted(unused, key=lambda r: (r["name"], r["why"])),
        "suggested_timing": [{"text": "look again after the next cycle", "label": "suggestion"}],
    }
    new, _ = phasedoc.prepare(data)
    if old:
        rows_ = []
        for row in phasedoc.diff(old, new):
            if "changes-incomplete" in brk and rows_ == []:
                rows_.append(None)                                   # the first difference is left out
                continue
            rows_.append({**row, "cause": cause.get(row["item"]) if "no-cause" not in brk else None})
        rows_ = [r for r in rows_ if r is not None]
        if "no-cause" in brk:
            rows_ = [{k: v for k, v in r.items() if k != "cause"} for r in rows_]
        data["changes"] = rows_
        new, _ = phasedoc.prepare(data)
    if "bad-hash" in brk:
        new = {**new, "sha256": "0" * 64}
    return new


def phase(argv, brk):
    args = parse_args(argv)
    if args is None:
        print("notes: the command line cannot be read", file=sys.stderr)
        return 2
    gone = inputs.missing(args["inputs"])
    if gone:
        print("notes: an input does not exist", file=sys.stderr)
        return 2
    if args["out"] and not args["made_at"] and "out-needs-made-at" not in brk:
        print("notes: --out needs --made-at", file=sys.stderr)
        return 2
    if args["made_at"] and not is_time(args["made_at"]):
        print("notes: --made-at is a UTC time", file=sys.stderr)
        return 2
    PATHS[:] = args["inputs"]
    loaded = inputs.read_all(args["inputs"])
    if "refuse-missing" in brk and not loaded.texts():
        print("notes: no owner text", file=sys.stderr)
        return 2
    rows = loaded.built_from() if "order" not in brk else [inputs.read_input(p).row() for p in args["inputs"] if inputs.read_input(p).sha256]
    data = build(loaded, args["case"], args["made_at"], rows, brk)
    text = phasedoc.render(data)
    code = phasedoc.exit_code(data)
    if "exit-code" in brk and data["gaps"]:
        code = 3
    if args["out"]:
        try:
            if "overwrite" in brk:
                name = phasedoc.file_name(TOKEN, args["made_at"])
                (Path(args["out"]) / name).write_text(text, encoding="utf-8")
            elif args["made_at"]:
                name = phasedoc.write(args["out"], TOKEN, args["made_at"], text)
            else:
                name = "NOTES_untimed.md"
                (Path(args["out"]) / name).write_text(text, encoding="utf-8")
        except FileExistsError:
            print("notes: the file exists and is never written over", file=sys.stderr)
            return 1 if "bad-out-code" not in brk else 2
        except (FileNotFoundError, ValueError):
            print("notes: the folder does not exist or the time is not one", file=sys.stderr)
            return 2
        if not args["json"]:
            print(name)
    if args["json"]:
        print(canonical(data).decode("utf-8"))
    elif not args["out"]:
        sys.stdout.write(text)
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    brk = set()
    while argv and argv[0] == "--break":
        brk.add(argv[1])
        argv = argv[2:]
    if not argv:
        return 2
    if argv[0] == "describe":
        said = dict(DESCRIBE)
        if "describe" in brk:
            said = {k: v for k, v in said.items() if k != "phase"}
        sys.stdout.write(dumps(said))
        return 0
    if argv[0] == "phase":
        return phase(argv[1:], brk)
    return 2


if __name__ == "__main__":
    sys.exit(main())

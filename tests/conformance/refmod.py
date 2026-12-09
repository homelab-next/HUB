"""An invented phase module, `notes`, small enough to read in one sitting: it turns taken proposals into notes.

It is the reference the conformance kit is proved against. It reads the owner's text, proposals, decisions, issues and its own
earlier document. A line of the owner's text becomes a note only through a proposal; a proposal a person has not taken leaves
the note `proposed`. Run as `python refmod.py [--break RULE] [--with MODE] phase|describe ...`. `--break RULE` makes the module break one rule
on purpose, so that the kit can be shown to catch it; every rule has one. `--with MODE` makes it do something more that the rules allow:
`frees-next` (an outcome handed in for a note also causes a change to the NEXT note: D5) and `long` (ninety more gaps, so the document takes more than two screens: 4.1, A2) and `lessons-none` (its `describe` says `phase.lessons: "none"`: 5.2, H2) and `asking` (it asks a sibling, read-only, as
`--ask FILE` says: the file stands for the sibling's answer; D9). By default it asks nothing, so the rule `a-saved-answer-replays-exactly`
is not run against it; with `asking` its `describe` lists `phase.asks` (and so the kit rejects it: only PLANS may ask, and only PATH).
"""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from hublib import inputs, phasedoc, records, registry  # noqa: E402
from hublib.canon import canonical, dumps, sha256  # noqa: E402
from hublib.text import is_time, one_line  # noqa: E402

TOKEN = "notes"
PATHS = []
VERSION = "0.1.0"
BREAKS = ("lessons-ignored", "model-lesson-applied", "delegate-ignored", "list-ignored", "level-ignored", "restraint-ignored", "person-needs-list", "same-item-silent", "same-item-carried", "whole-ignored", "reason-reworded", "authority-unused", "attention-proposed", "catalogue-fault", "no-help", "nondeterministic", "order", "refuse-missing", "out-needs-made-at", "overwrite", "exit-code", "bad-hash",
          "not-idempotent", "changes-incomplete", "no-cause", "outcome-edits", "path-leak", "describe", "hand-edit",
          "junk-exit0", "bad-out-code", "legend-first", "view-written", "words-withheld", "beside-edits", "supersede-incomplete",
          "answer-not-saved", "answer-misnamed", "answer-overwritten", "replay-differs")
LANE = "Already done by record"                          # D6: where a note is listed that a record says was done (E6: `done` and `done-differently`)
LANE_NA = "Not applicable by record"                     # E6: `not-applicable`: no work is owed
USAGE = "usage: refmod.py phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json] [--catalogue FILE]"
QUESTION = {"id": "Q-1", "module": "path", "question": "Where does the weekly report data live?"}
LEGEND = ("WORD-read", "A note marked proposed waits for a person: take it or leave it.")
DESCRIBE = {
    "schema": "library-describe/1", "contract": 1, "library": TOKEN, "version": VERSION, "title": "An invented reference phase",
    "schemas": {"library-answer/1": {"private": False, "maps": []}}, "commands": [], "tools": [],
    "vocab": {"status": []},
    "phase": {
        "inputs": ["text", "record", "folder", "phase-document"],
        "item_kinds": ["note", "word"],
        "kinds": [{"kind": "note", "acts": True}, {"kind": "word", "acts": False}],
        "id_shape": {"note": "NOTE-[0-9]{3,}", "word": "WORD-[a-z]+"},
        "same_thing": {"note": "the same ID: a proposal's own `id`, else the line of the owner's text it rests on",
                       "word": "the same ID: the one legend item"},
        "view": {"option": "--for", "values": ["current"]},
        "supersede": {"option": "--supersede"},
        "catalogues": [], "siblings": [],
        "reference_content": [], "case_work": ["phase-proposal/1", "phase-decision/1", "phase-outcome/1", "phase-issue/1"],
        "complete_input": "the owner's text and a proposal, taken by a person, for each line that is to become a note",
        "decisions": "delegable",
    },
}


def parse_args(argv):
    got = {"inputs": [], "case": None, "made_at": None, "out": None, "json": False, "view": None, "supersede": False, "ask": None}
    flags = {"--case": "case", "--made-at": "made_at", "--out": "out", "--context": "context", "--for": "view", "--ask": "ask"}
    i = 0
    while i < len(argv):
        word = argv[i]
        if word == "--json":
            got["json"] = True
        elif word == "--supersede":
            got["supersede"] = True
        elif word == "--catalogue" and i + 1 < len(argv):      # E8: the older spelling of a catalogue snapshot handed in as an input
            got["inputs"].append(argv[i + 1])
            i += 1
        elif word in flags and i + 1 < len(argv):
            got[flags[word]] = argv[i + 1]
            i += 1
        elif word.startswith("--"):
            return None
        else:
            got["inputs"].append(word)
        i += 1
    return got


def answer_of(loaded, asked_file, brk, modes):
    """(the answer, whether it was handed in, [problems]) for the one question, when the module asks (`asking`). An answer is matched to the
    question by its CONTENT (`data.question`), never by its file name; one handed in wins over one asked for."""
    if "asking" not in modes:
        return None, False, []
    for inp in loaded._all():
        if inp.kind == "answer" and isinstance(inp.value.get("data"), dict) and inp.value["data"].get("question") == QUESTION["id"]:
            return inp, True, []
    if asked_file is not None:
        try:
            value = phasedoc.loads(Path(asked_file).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None, False, ["the sibling's answer could not be read"]
        if isinstance(value, dict) and value.get("schema") == inputs.ANSWER and isinstance(value.get("data"), dict) \
                and value["data"].get("question") == QUESTION["id"]:
            return value, False, []
        return None, False, ["what the sibling gave is not an answer to the question"]
    return None, False, []


def decision_verdict(rec, loaded, kinds, change, brk):
    """Revision 6: does a decision count (records.delegation, the spine's one rule), as this module reads it. The broken variants each ignore one
    thing the rule says, on purpose, so that the kit can be shown to catch it."""
    said = records.delegation(rec, {"library": TOKEN, "kinds": kinds, "change": change}, loaded)
    if "person-needs-list" in brk and records.PERSON.fullmatch(str(rec.get("by"))) and any(
            i.kind == "record" and i.value.get("schema") == records.ACTIONS and i.value.get("restraint") for i in loaded._all()):
        return {**said, "counts": False, "reason": "a restraint applies (broken on purpose: a person's decision is not enough)"}
    if "delegate-ignored" in brk and not records.PERSON.fullmatch(str(rec.get("by"))):
        return {**said, "counts": False, "entry": None, "reason": "no delegate counts (broken on purpose)"}
    if said["counts"] or not (records.PERSON.fullmatch(str(rec.get("by"))) is None):
        return said
    skip = {"list-ignored": ("no list of authorized actions was handed in", "the decision names no list", "the list was not issued"),
            "level-ignored": ("the level in force", "the decision names a level"),
            "restraint-ignored": ("the restraint", "a restraint applies")}
    for word, starts in skip.items():
        if word in brk and said["reason"].startswith(starts):
            return {**said, "counts": True, "reason": "allowed (broken on purpose)", "entry": {"id": str(rec.get("under", {}).get("entry"))},
                    "level": (rec.get("under") or {}).get("level")}
    return said


def list_cause(rec, loaded):
    """The `also` row that names the list and the entry a delegate's decision was made under: {kind: record, input: the list, id: the entry}."""
    under = rec.get("under") if isinstance(rec.get("under"), dict) else {}
    for inp in loaded._all():
        if inp.kind == "record" and inp.value.get("schema") == records.ACTIONS and inp.sha256 == under.get("actions_sha256"):
            return {"kind": "record", "input": inp.sha256, "id": under.get("entry"), "name": inp.name}
    return None


def build(loaded, case, made_at, rows, brk, supersede=False, modes=(), asked_file=None):
    unused = list(loaded.unused())
    if "junk-exit0" in brk:
        unused = [{**row, "fault": False} for row in unused]
    if "hand-edit" in brk:
        unused = [row for row in unused if "edited by hand" not in row["why"]]
    if "catalogue-fault" in brk:                     # broken on purpose: a catalogue handed in as an input is a fault (E8)
        unused += [{"name": i.name, "why": "a catalogue is not wanted here", "fault": True} for i in loaded.items if i.kind == "catalogue"]
    docs = loaded.documents_of(TOKEN)
    old_input, old = (docs[0] if docs else (None, None))
    sup_input, sup_old = (old_input, old) if supersede and old else (None, None)       # C8: start fresh and replace it
    if sup_old is not None:
        old_input, old = None, None
    for earlier_input, _ in docs[1:]:
        unused.append({"name": earlier_input.rel, "why": "an earlier document of this module", "fault": False, "role": "earlier"})
    items = {i["id"]: dict(i) for i in old["items"]} if old else {}
    cause = {}
    gaps, read, rejected = [], [], set()
    applied_rows = []                                 # rows about an item that a decision applied in THIS document (revision 6: rows about the same item)
    proposed = {r["id"]: r for r in old["proposed"]} if old else {}        # a row waits until it is decided

    def next_id():
        ids = [*items, *(i["id"] for i in (sup_old or {}).get("items", []))]            # an ID of the superseded document is not reused
        number = max([int(i[5:]) for i in ids if i[5:].isdigit()] + [0]) + 1
        return f"NOTE-{number:03d}"

    # an ID two records hold is used by neither
    held = {}
    for schema in (records.PROPOSAL, records.DECISION):
        for inp, rec in loaded.records(schema):
            if isinstance(rec.get("id"), str):
                held.setdefault(rec["id"], []).append(inp)
    twice = {ident for ident, found in held.items() if len(found) > 1}
    for ident in sorted(twice):
        for inp in held[ident]:
            unused.append({"name": inp.rel, "why": "its ID is also another record's: neither is used", "fault": False})
    # proposals: a line of the owner's text becomes a note only through one
    props = []
    for inp, rec in loaded.records(records.PROPOSAL):
        found = records.problems(rec)
        if found:
            unused.append({"name": inp.rel, "why": "the proposal is not whole: " + found[0], "fault": True})
            continue
        if rec["id"] in twice:
            continue
        if rec["becomes"]["library"] not in (TOKEN,):
            unused.append({"name": inp.rel, "why": "a proposal for another module", "fault": False})
            continue
        match = inputs.match_proposal(rec, loaded)
        if match.state != "found":
            why = {"file-not-handed-in": "its file was not handed in: the note is kept as it was",
                   "line-gone": "no line of its file says it any more"}[match.state]
            unused.append({"name": inp.rel, "why": why, "fault": False})
            continue
        props.append((inputs.norm(rec["source"]["text"]), rec["becomes"]["text"], inp, rec, match))
    for _, _, inp, rec, match in sorted(props, key=lambda p: p[:2]):
        rest = {"input": match.source.sha256, "id": match.id}
        wanted = rec["becomes"].get("id")
        same = [i for i in items.values() if rest["id"] in [r["id"] for r in i.get("rests_on", [])]]
        again = [i for i in (sup_old or {}).get("items", []) if i["kind"] == "note" and rest["id"] in [r["id"] for r in i.get("rests_on", [])]]
        ident = wanted or (same[0]["id"] if same else again[0]["id"] if again else next_id())
        before = items.get(ident)
        if before is not None and before["state"] == "retired":
            unused.append({"name": inp.rel, "why": "its note is retired: an item never comes back", "fault": False})
            continue
        taken = records.taken(rec)
        state = "current" if taken else (before["state"] if before else "proposed")
        said = rec["becomes"]["text"]
        if "words-withheld" in brk:                  # a workaround for a checker that reads words: the module changes what it was given
            said = said.replace("done", "d\u00b7one")
        rests = [rest] + ([{"input": sup_input.sha256, "id": ident}] if any(i["id"] == ident for i in again) else [])
        item = phasedoc.new_item(ident, "note", said, state=state, rests_on=rests, carried=True,
                                 shown=[{"label": "From", "text": match.source.name}])
        item["sha256"] = phasedoc.item_sha256(item)
        pcause = {"kind": "proposal", "input": inp.sha256, "id": rec["id"], "name": inp.name}
        if before is None:
            items[ident] = item
            if state == "current":
                cause[ident] = pcause
            else:
                proposed[ident] = {"id": ident, "item": None, "change": "added", "text": rec["becomes"]["text"], "cause": pcause,
                                   "carried": True}
        elif item["sha256"] != before["sha256"] and not taken:
            proposed[f"P-{rec['id']}"] = {"id": f"P-{rec['id']}", "item": ident, "change": "changed",
                                          "text": rec["becomes"]["text"], "cause": pcause, "carried": True}
        elif item["sha256"] != before["sha256"] or state != before["state"]:
            items[ident] = item
            cause[ident] = pcause
        else:
            items[ident] = {**before, "rests_on": [rest]}
    if LEGEND[0] not in items:                      # the one legend item (A1): how to read the notes; no input touches it
        items[LEGEND[0]] = phasedoc.new_item(LEGEND[0], "word", LEGEND[1], legend=True)
        items[LEGEND[0]]["sha256"] = phasedoc.item_sha256(items[LEGEND[0]])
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
    # lessons (E1): an item of a handed-in document of another module that is `for` this one is read whatever its state; a lesson never
    # applies itself: it becomes this module's own `proposed` note, caused by the lesson, until a person's decision about the lesson says
    lesson_rows, lesson_for = {}, {}                  # (document hash, item id) -> the read row; (library, item id) -> (the lesson, its note ID)
    lesson_item = {}                                  # (library, item id) -> the lesson item (its `Change` row, its `concerns`)
    lesson_notes = {}                                 # the ID of the note a lesson became -> the IDs of the existing items it concerns (P1 (1))
    known_kinds = {i["id"]: i["kind"] for i in (old["items"] if old else [])}
    known_kinds.update({k: v["kind"] for k, v in items.items()})
    also = {}
    assumptions = []
    held_lessons = phasedoc._lessons_for(TOKEN, list(loaded._all()), registry.default())
    for inp, it, lib in sorted(held_lessons, key=lambda x: (x[0].sha256, x[1]["id"])):
        mark = {"kind": "lesson", "input": inp.sha256, "id": it["id"]}
        if phasedoc.asks_of(it) == "attention" and "attention-proposed" not in brk:   # 5.2 H1: read once as noted; nothing is put up for a decision
            lesson_rows[(inp.sha256, it["id"])] = {**mark, "effect": "noted", "from": lib, "text": it["text"]}
            lesson_for[(lib, it["id"], it["sha256"])] = (mark, None, inp.name, None, None)
            if "asks" not in it and not assumptions:
                assumptions.append({"id": "ASM-asks", "text": "An item addressed to this module that does not say what it asks is read as asking for attention.",
                                    "stands_for": phasedoc.NO_ASKS})
            continue
        key = f"lesson {lib} {it['id']} {it['sha256']}"
        lesson_item[(lib, it["id"])] = it
        target = None                                                    # a lesson always becomes a note of its own (a new item); what it concerns is `concerns` (6.1, P1)
        note = next((n for n in items.values() if n.get("detail") == key), None)
        if note is None and it["state"] != "retired" and "lessons-ignored" not in brk:
            ident = next_id()
            note = phasedoc.new_item(ident, "note", it["text"], state="proposed", detail=key, carried=True)
            note["sha256"] = phasedoc.item_sha256(note)
            items[ident] = note
            proposed[ident] = {"id": ident, "item": None, "change": "added", "text": it["text"], "carried": True,
                               "cause": {"kind": "lesson", "input": inp.sha256, "id": it["id"], "name": inp.name}}
            lesson_notes[ident] = phasedoc.lesson_concerns(it, TOKEN, set(known_kinds))
            effect = "proposed"
        elif note is None:
            effect = "nothing-to-change"              # a retired lesson is read as withdrawn: nothing is proposed from it
        else:
            effect = {"proposed": "proposed", "current": "nothing-to-change", "retired": "rejected"}[note["state"]]
        lesson_rows[(inp.sha256, it["id"])] = {**mark, "effect": effect}
        lesson_for[(lib, it["id"], it["sha256"])] = (mark, note["id"] if note else None, inp.name, None, None)
        if note is not None and note["id"] not in lesson_notes:
            lesson_notes[note["id"]] = phasedoc.lesson_concerns(it, TOKEN, set(known_kinds))
    held_hashes = {i.sha256 for i, _, _ in held_lessons}
    for inp in loaded._all():                         # E1 (e): a LEARN document with nothing for this module says so, once
        if inp.kind == "document" and registry.default().find(inp.value.get("library")) is registry.default().find(phasedoc.LESSON_MODULE) \
                and inp.sha256 not in held_hashes and TOKEN != phasedoc.LESSON_MODULE:
            read.append({"kind": "lesson", "input": inp.sha256, "id": inp.name, "effect": "none-for-this-module"})
    # decisions, in the order they were made
    for inp, rec in sorted(loaded.records(records.DECISION), key=lambda p: (p[1].get("made_at", ""), p[0].sha256)):
        found = [] if "whole-ignored" in brk else records.problems(rec)
        if found:
            unused.append({"name": inp.rel, "why": "the decision is not whole: " + found[0], "fault": True})
            continue
        about = rec["about"]
        lesson_hit = [(k, v) for k, v in lesson_for.items() if k[0] == about["library"] and k[1] == about["item"]]
        if lesson_hit and about["library"] != TOKEN and rec["id"] not in twice:             # E1 (c): a decision about a lesson applies here
            (_, _, lesson_sha), (mark_l, note_id, _, row_id, target) = lesson_hit[0]
            mark = {"kind": "decision", "input": inp.sha256, "id": rec["id"]}
            lesson = lesson_item.get((about["library"], about["item"]), {})
            change = next((r["text"] for r in lesson.get("shown", []) if r.get("label") == "Change"), None)
            named_ = [known_kinds[c] for c in phasedoc.lesson_concerns(lesson, TOKEN, set(known_kinds)) if c in known_kinds]          # P1 (1), else (2)
            kinds_ = named_ or ([items[note_id]["kind"]] if note_id in items else [])
            said = decision_verdict(rec, loaded, kinds_, change, brk)
            if not said["counts"] and "model-lesson-applied" not in brk:                    # E1 (d): only a decision that counts; the lesson's row stays
                unused.append({"name": inp.rel, "why": "counts for nothing: " + (said["reason"] if "reason-reworded" not in brk else "a decision counts only when a person made it"), "fault": False})
                read.append({**mark, "effect": "counts-for-nothing"})
                continue
            under = {"under": {"entry": said["entry"]["id"], "level": said["level"]}} if said["entry"] else {}
            also_list = [list_cause(rec, loaded)] if said["entry"] and list_cause(rec, loaded) else []
            note = items.get(note_id)
            if note_id is None and row_id is None and about["item_sha256"] == lesson_sha:    # 5.2 H1: an item that asks for attention is no decision
                read.append({**mark, "effect": "nothing-to-change", **under})
                continue
            if row_id is not None:                                                           # a lesson about an item: accept leaves the row, reject removes it
                if about["item_sha256"] != lesson_sha or row_id not in proposed and rec["decision"] == "accept":
                    read.append({**mark, "effect": "stale", **under})
                    continue
                if rec["decision"] == "reject":
                    proposed.pop(row_id, None)
                    lesson_rows[(mark_l["input"], mark_l["id"])]["effect"] = "rejected"
                read.append({**mark, "effect": "applied" if rec["decision"] == "reject" else "nothing-to-change", **under})
                continue
            if about["item_sha256"] != lesson_sha or note is None or (note["state"] == "retired" and rec["decision"] == "accept"):
                read.append({**mark, "effect": "stale", **under})
                continue
            before = note["state"]
            if before == "proposed":
                items[note_id] = {**note, "state": "current" if rec["decision"] == "accept" else "retired"}
                proposed.pop(note_id, None)
                cause[note_id] = {**mark, "name": inp.name}
                also[note_id] = [{**mark_l, "name": lesson_for[lesson_hit[0][0]][2]}, *also_list]
            if items[note_id]["state"] != before:
                lesson_rows[(mark_l["input"], mark_l["id"])]["effect"] = "applied" if rec["decision"] == "accept" else "rejected"
            read.append({**mark, "effect": "applied" if items[note_id]["state"] != before else "nothing-to-change", **under})
            continue
        if about["library"] != TOKEN or rec["id"] in twice:
            if about["library"] != TOKEN:
                unused.append({"name": inp.rel, "why": "a decision about another module", "fault": False})
            continue
        mark = {"kind": "decision", "input": inp.sha256, "id": rec["id"]}
        said = decision_verdict(rec, loaded, [items[about["item"]]["kind"]] if about["item"] in items else [], None, brk)
        if not said["counts"]:
            unused.append({"name": inp.rel, "why": "counts for nothing: " + (said["reason"] if "reason-reworded" not in brk else "a decision counts only when a person made it"), "fault": False})
            read.append({**mark, "effect": "counts-for-nothing"})
            continue
        under = {"under": {"entry": said["entry"]["id"], "level": said["level"]}} if said["entry"] else {}
        now = items.get(about["item"])
        row = proposed.get(about.get("proposal"))
        fits = now is not None and (about["item_sha256"] == now["sha256"] or
                                    (row is not None and row["item"] is None and row["id"] == about["item"]))
        if not fits or (now["state"] == "retired" and rec["decision"] == "accept"):
            read.append({**mark, "effect": "stale", **under})
            continue
        before = now["state"]
        if rec["decision"] == "accept":
            if row is not None and row["item"] is not None and row["change"] == "retired":
                items[about["item"]] = {**now, "state": "retired"}
            elif now["state"] == "proposed":
                items[about["item"]] = {**now, "state": "current"}
        else:
            if now["state"] != "retired" and (row is None or row["item"] is None or row["change"] == "retired"):
                items[about["item"]] = {**now, "state": "retired"}
        if row is not None and row["item"] is not None and rec["decision"] == "accept" and items[about["item"]]["state"] != before:
            applied_rows.append(row)
        if row is not None and (rec["decision"] == "reject" or items[about["item"]]["state"] != before):
            del proposed[row["id"]]
        if row is not None and rec["decision"] == "reject":
            rejected.add(row["id"])
        changed = items[about["item"]]["state"] != before or (row is not None and rec["decision"] == "reject")
        if items[about["item"]]["state"] != before:
            cause[about["item"]] = {**mark, "name": inp.name}
            if said["entry"] and list_cause(rec, loaded):
                also[about["item"]] = [list_cause(rec, loaded)]
        read.append({**mark, "effect": "applied" if changed else "nothing-to-change", **under})
    if "authority-unused" in brk:                    # broken on purpose: a list and a level are set aside, not read
        for schema in (records.ACTIONS, records.LEVEL):
            for inp, rec in loaded.records(schema):
                unused.append({"name": inp.rel, "why": "not an input this module reads (broken on purpose)", "fault": False})
    # an outcome never edits an item: what was done is handed in beside it (C1), outside its hash and never a change
    besides = {i["id"]: [dict(r) for r in i.get("beside", []) if r.get("label") != "Also about this item" or "same-item-carried" in brk] for i in (old["items"] if old else [])}
    lanes = {i["id"]: i["lane"] for i in (old["items"] if old else []) if i.get("lane")}     # D6: where a note is listed; not in its hash
    freed = []
    for inp, rec in sorted(loaded.records(records.OUTCOME), key=lambda p: (p[1].get("made_at", ""), p[0].sha256)):
        ref = rec["item"] if isinstance(rec.get("item"), dict) else {}
        if ref.get("library") != TOKEN or ref.get("id") not in items:
            unused.append({"name": inp.rel, "why": "an outcome for no item of this document: it goes to EVAL", "fault": False})
            continue
        row = {"label": "Outcome", "text": rec["result"] + (": " + rec["what"] if rec.get("what") else ""), "input": inp.sha256}
        if isinstance(rec.get("id"), str):
            row["id"] = rec["id"]
        if row not in besides.setdefault(ref["id"], []):
            besides[ref["id"]].append(row)
        if rec["result"] in ("done", "done-differently") and items[ref["id"]]["kind"] == "note":     # D6, E6: the work is done: list it apart, say which record (beside)
            lanes[ref["id"]] = LANE
            freed.append((ref["id"], inp, rec))
        elif rec["result"] == "not-applicable" and items[ref["id"]]["kind"] == "note":                 # E6: no work is owed
            lanes[ref["id"]] = LANE_NA
        if "beside-edits" in brk:                    # broken on purpose: the outcome also edits the item
            items[ref["id"]] = {**items[ref["id"]], "detail": rec["result"]}
        if "outcome-edits" in brk:
            items[ref["id"]] = {**items[ref["id"]], "state": "retired", "detail": rec["result"]}
            cause[ref["id"]] = {"kind": "lesson", "input": inp.sha256, "id": inputs.lesson_id(inp.sha256)}
    if "long" in modes:                              # 4.1 (A2): a document of more than two screens is a note, never a failure
        gaps += [{"id": f"GAP-L{n:03d}", "text": f"A filler line, number {n}.", "closes": "nothing: it only makes the document longer",
                  "for": "hub"} for n in range(90)]
    if "frees-next" in modes:                        # D5: an outcome for one note may cause a change to ANOTHER, never to the one it names
        for ident, inp, rec in sorted(freed, key=lambda f: f[0]):
            later = sorted(i for i in items if i > ident and items[i]["kind"] == "note" and items[i]["state"] == "current")
            if later and items[later[0]].get("detail") != "now next":
                items[later[0]] = {**items[later[0]], "detail": "now next"}
                cause[later[0]] = {"kind": "outcome", "input": inp.sha256, **({"id": rec["id"]} if isinstance(rec.get("id"), str) else {})}
    answer, handed, answer_faults = answer_of(loaded, asked_file, brk, modes)
    got = None
    if answer is not None:                           # D9: the answer is recorded as if it had been handed in
        got = answer.value if handed else answer
        sha = answer.sha256 if handed else sha256(answer)
        first = min((i for i in items if items[i]["kind"] == "note"), default=None)
        if first is not None:
            besides[first] = [r for r in besides.get(first, []) if r.get("label") != "Route"] + \
                [{"label": "Route", "text": one_line(str(got["data"].get("route", "")))[0] or "no route", "input": sha}]
    for ident in list(items):
        mine = besides.get(ident)
        items[ident] = {k: v for k, v in items[ident].items() if k not in ("beside", "lane")}
        if mine:
            items[ident]["beside"] = mine
        if ident in lanes:
            items[ident]["lane"] = lanes[ident]
    for inp, rec in loaded.records(records.ISSUE):
        item = rec.get("item") or {}
        lesson = inputs.lesson_id(inp.sha256)
        if rec.get("kind") in ("wrong", "unclear") and item.get("id") in items and f"P-{item['id']}" not in rejected:
            proposed[f"P-{item['id']}"] = {"id": f"P-{item['id']}", "item": item["id"], "change": "changed",
                                           "text": f"An issue says it is {rec['kind']}: look again.",
                                           "cause": {"kind": "lesson", "input": inp.sha256, "id": lesson, "name": inp.name}}
        read.append({"kind": "lesson", "input": inp.sha256, "id": lesson, "effect": "nothing-to-change"})
    asked, answers = [], []
    if "asking" in modes:
        asked = [dict(QUESTION)]
        if answer is not None:
            answers = [{"asked": QUESTION["id"], "input": sha}]
        else:
            gaps.append({"id": f"GAP-{QUESTION['id']}", "text": "PATH was not asked: " + (answer_faults[0] if answer_faults else "no answer was handed in"),
                         "closes": "hand in path's answer, or say how to ask it (--ask)", "for": "path", "question": QUESTION["id"]})
    # gaps: what no input closed
    if not loaded.usable():
        gaps.append({"id": "GAP-input", "text": "Nothing usable was handed in.", "closes": "hand in the owner's text and proposals",
                     "for": "hub"})
    rested = {r["id"] for i in items.values() for r in i.get("rests_on", [])}
    for text in loaded.texts():
        loose = [n for n, line in text.lines() if inputs.line_id(line) not in rested]
        if loose:
            gaps.append({"id": f"GAP-lines-{text.name}", "text": f"{len(loose)} lines of {text.name} were not turned into notes.",
                         "closes": "write a proposal for each line that is to become a note", "for": "person"})
    proposed = [p for p in proposed.values() if p["item"] in items and items[p["item"]]["state"] != "retired"
                or p["item"] is None and items.get(p["id"], {}).get("state") == "proposed"]
    if "same-item-silent" not in brk:                # revision 6: rows that concern the same item (waiting, or applied in THIS document: an earlier applied row is only an item) name each other on the item, and ONE gap asks a person
        about_rows = {}                              # the existing item -> the rows (of lessons and proposals, here) that concern it
        for ident, concerned in lesson_notes.items():
            row_note = items.get(ident)
            if row_note is None or row_note["state"] == "retired":
                continue
            for c in concerned:
                if c in items and c != ident:
                    about_rows.setdefault(c, []).append({"id": ident, "text": row_note["text"], "waiting": ident in {p["id"] for p in proposed}})
        for r in [*proposed, *applied_rows]:
            c = r.get("cause") or {}
            if r.get("item") in items and c.get("kind") in ("lesson", "proposal"):
                about_rows.setdefault(r["item"], []).append({"id": r["id"], "text": r["text"], "waiting": r in proposed})
        for ident, group in sorted(about_rows.items()):
            if len(group) < 2:
                continue
            group = sorted(group, key=lambda o: o["id"])
            items[ident] = {**items[ident], "beside": [*[b for b in items[ident].get("beside", []) if b.get("label") != phasedoc.SAME_ITEM_LABEL or "same-item-carried" in brk],
                                                       *[{"label": phasedoc.SAME_ITEM_LABEL, "id": o["id"], "text": one_line(o["text"])[0]} for o in group]]}
            if any(o["waiting"] for o in group):     # P4: raised only while at least one of them still waits
                gaps.append({"id": f"GAP-same-{ident}", "text": "these concern the same item and may not all be wanted",
                             "closes": "a person decides each row: deciding one does not decide the other", "for": "person",
                             "items": [o["id"] for o in group]})
    notes = [i for i in items.values() if i["kind"] == "note"]
    count = {s: len([i for i in notes if i["state"] == s]) for s in phasedoc.STATES}
    headline = f"{len(notes)} notes: {count['current']} current, {count['proposed']} proposed, {count['retired']} retired."
    if "nondeterministic" in brk:
        headline += f" Made at {time.time()}."
    if "path-leak" in brk and PATHS:
        headline += f" Read {os.path.abspath(PATHS[0])}"                        # a path of the machine
    if "replay-differs" in brk and handed:           # broken on purpose: a replay from the saved answer is not the run that asked
        headline += " (replayed)"
    if "not-idempotent" in brk and old:
        for ident in items:
            items[ident] = {**items[ident], "detail": f"seen {len(docs)} times"}
    if answer is not None:                           # D9: `answer-<asked id>.json` whether it was handed in (any file name) or asked for
        name = QUESTION["id"] if "answer-misnamed" in brk else f"answer-{QUESTION['id']}.json"
        rows = [{**r, "name": name} if (handed and r["kind"] == "answer" and r["sha256"] == sha) else r for r in rows]
        if not handed:
            rows = [*rows, {"name": name, "kind": "answer", "sha256": sha}]
        rows = sorted(rows, key=lambda r: (r["name"], r["sha256"], r["kind"]))
    sort_key = (lambda i: i) if "order" not in brk else (lambda i: 0)
    data = {
        "library": TOKEN, "version": VERSION, "case": case, "made_at": made_at, "headline": headline,
        "built_from": rows,
        "revised_from": {"name": old_input.name, "sha256": old["sha256"]} if old else None,
        "items": [items[i] for i in sorted(items, key=sort_key)], "assumptions": assumptions, "gaps": sorted(gaps, key=lambda g: g["id"]),
        "changes": [], "proposed": sorted(proposed, key=lambda p: p["id"]), "asked": asked, "answers": answers,
        "read": sorted([*read, *lesson_rows.values()], key=lambda r: (r["id"], r["input"])),
        "unused": sorted(unused, key=lambda r: (r["name"], r["why"])),
        "suggested_timing": [{"text": "look again after the next cycle", "label": "suggestion"}],
    }
    if sup_old is not None:                                  # C8: say what was left out of the old document
        rested = {r["id"] for i in items.values() for r in i.get("rests_on", []) if r.get("input") == sup_input.sha256}
        data["supersedes"] = {"name": sup_input.name, "sha256": sup_old["sha256"]}
        data["not_carried"] = [{"item": i["id"], "text": i["text"], "why": "not-re-derived"} for i in sup_old["items"]
                               if i["state"] == "current" and not i.get("legend") and i["id"] not in rested]
        if "supersede-incomplete" in brk:
            data["not_carried"] = data["not_carried"][1:]
    new, _ = phasedoc.prepare(data)
    if old:
        rows_ = []
        for row in phasedoc.diff(old, new):
            if "changes-incomplete" in brk and rows_ == []:
                rows_.append(None)                                   # the first difference is left out
                continue
            rows_.append({**row, "cause": cause.get(row["item"]) if "no-cause" not in brk
                          else {"kind": "lesson", "input": "0" * 64, "id": "none"}, **({"also": also[row["item"]]} if row["item"] in also else {})})
        rows_ = [r for r in rows_ if r is not None]
        data["changes"] = rows_
        new, _ = phasedoc.prepare(data)
    if "bad-hash" in brk:
        new = {**new, "sha256": "0" * 64}
    return new


def narrow(data, reader):
    """A view of the document for one reader (17.3, A8): the current items, the changes and proposals of the items it keeps."""
    keep = [i for i in data["items"] if i["state"] == "current"]
    ids = {i["id"] for i in keep}
    out = {k: v for k, v in data.items() if k not in ("sha256", "text_sha256", "for_a_person")}
    out["items"] = keep
    out["changes"] = [r for r in data["changes"] if r["item"] in ids]
    out["proposed"] = [r for r in data["proposed"] if r["item"] in ids]
    out["view_of"], out["view_for"] = data["sha256"], reader
    return phasedoc.prepare(out)[0]


def legend_first(data):
    """A module that renders the legend in front of the work (broken on purpose): (the file's text, its data, sealed again)."""
    text = phasedoc.render_text(data)
    head, rest = text.split("## 3. What to do\n\n", 1)
    work, tail = rest.split("\n\n" + phasedoc.LEGEND_HEADING + "\n\n", 1)
    legend, after = tail.split("\n\n## 4.", 1)
    text = head + "## 3. What to do\n\n" + phasedoc.LEGEND_HEADING + "\n\n" + legend + "\n\n" + work + "\n\n## 4." + after
    out = {k: v for k, v in data.items() if k != "sha256"}
    out["text_sha256"] = phasedoc.text_hash(text)
    out["sha256"] = phasedoc.data_hash(out)
    return text + "```" + phasedoc.LABEL + "\n" + canonical(out).decode("utf-8") + "\n```\n", out


def save_answer(out, document, value, brk):
    """D9: the answer obtained by asking, beside the document, as `<document name without .md>.answer-<asked id>.json` (canonical JSON). A file
    that is there is never written over."""
    if "answer-not-saved" in brk:
        return
    target = Path(out) / f"{document[:-3]}.answer-{QUESTION['id']}.json"
    try:
        with open(target, "w" if "answer-overwritten" in brk else "x", encoding="utf-8") as fh:
            fh.write(canonical(value).decode("utf-8") + "\n")
    except FileExistsError:
        pass


def phase(argv, brk, modes=()):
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
    data = build(loaded, args["case"], args["made_at"], rows, brk, args["supersede"], modes, args["ask"])
    if args["view"] is not None:
        if args["view"] not in DESCRIBE["phase"]["view"]["values"] or (args["out"] and "view-written" not in brk):
            print("notes: a view is printed, never written, and for one of the values the describe names", file=sys.stderr)
            return 2
        data = narrow(data, args["view"])
    text = phasedoc.render(data)
    if "legend-first" in brk:
        text, data = legend_first(data)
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
        if "asking" in modes and data.get("answers") and not any(i.kind == "answer" for i in loaded._all()) and args["ask"]:
            save_answer(args["out"], name, phasedoc.loads(Path(args["ask"]).read_text(encoding="utf-8")), brk)
        if not args["json"]:
            print(name)
    if args["json"]:
        print(canonical(data).decode("utf-8"))
    elif not args["out"]:
        sys.stdout.write(text)
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    brk, modes = set(), set()
    while argv and argv[0] in ("--break", "--with"):
        (brk if argv[0] == "--break" else modes).add(argv[1])
        argv = argv[2:]
    if not argv:
        return 2
    if argv[0] == "describe":
        said = dict(DESCRIBE)
        if "asking" in modes:                        # D1: it asks PATH, read-only (the kit rejects it: only PLANS may)
            said = {**said, "phase": {**said["phase"], "siblings": ["path"], "asks": {"path": {"option": "--ask", "form": "path=FILE", "read_only": True}}}}
        if "lessons-none" in modes:                  # 5.2 H2: no item kind of this module can be changed by a lesson
            said = {**said, "phase": {**said["phase"], "lessons": "none"}}
        if "describe" in brk:
            said = {k: v for k, v in said.items() if k != "phase"}
        sys.stdout.write(dumps(said))
        return 0
    if argv[0] == "phase":
        if ("--help" in argv[1:] or "-h" in argv[1:]) and "no-help" not in brk:        # E8: usage, exit 0, nothing else is done
            print(USAGE)
            return 0
        return phase(argv[1:], brk, modes)
    return 2


if __name__ == "__main__":
    sys.exit(main())

"""The phase document (contract 17.3): make it, render its text from the data, read it back, check it, compare two.

The data is the truth. Everything above the data block is rendered from the data, the same bytes every time; `render(data)`
gives the whole file. A hand edit of the data is a problem; a hand edit of the text is a note, and the data is still used.
No clock, no environment, no machine name is read here, except by `check`, which looks for the checking machine's own names.
Hostile input never gives a traceback: `parse` and `check` answer with notes and problems.
"""

import json
import math
import os
import re
from pathlib import Path

from . import registry as registry_module
from .canon import canonical, sha256
from .text import HEX, TEXT_CAP, is_one_line, is_time, one_line

SCHEMA = "phase-document/1"
LABEL = "json phase-document/1"
STATES = ("current", "proposed", "retired")
CHANGES = ("added", "changed", "retired", "removed")
CAUSES = ("upstream-item", "decision", "lesson", "proposal", "owner-line")
INPUT_KINDS = ("document", "record", "folder", "catalogue", "answer", "text", "unused")
NEEDS = ("gap", "proposal", "decision")
MAX_BYTES = 4_000_000
MAX_DEPTH = 24
SCREEN_LINES = 40
SCREEN_WIDTH = 120
LISTS = ("built_from", "items", "assumptions", "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read",
         "unused", "suggested_timing")
KEYS = ("schema", "library", "version", "case", "made_at", "headline", "built_from", "revised_from", "items", "assumptions",
        "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read", "unused", "suggested_timing", "sha256")
_TOP = {"schema": str, "library": str, "version": str, "headline": str, "sha256": str}
# the types of the keys a row may hold; a key that is present with another type makes the data unusable
_ROW = {
    "built_from": {"name": str, "kind": str, "sha256": str, "members": int},
    "items": {"id": str, "kind": str, "text": str, "state": str, "sha256": str, "rests_on": list, "recommended": bool,
              "because": str, "detail": str},
    "assumptions": {"id": str, "text": str, "stands_in_for": str},
    "gaps": {"id": str, "text": str, "closes": str, "for": str, "question": str},
    "for_a_person": {"kind": str, "ref": str, "text": str},
    "changes": {"item": str, "change": str, "fields": list, "cause": dict},
    "proposed": {"id": str, "item": str, "text": str, "because": str, "cause": dict},
    "asked": {"id": str, "module": str, "question": str},
    "answers": {"question": str, "sha256": str},
    "read": {"kind": str, "input": str, "id": str, "done": str, "changed": bool},
    "unused": {"name": str, "why": str, "earlier": bool, "fault": bool},
    "suggested_timing": {"text": str, "label": str},
}
_CAUSE = {"kind": str, "input": str, "id": str, "name": str}
FAMILY_NAME = re.compile(r"\b[A-Z0-9]{1,16}_[0-9]{8}T[0-9]{6}Z\.md\b")
_PATH = re.compile(r"(?<![\w:/.~@-])(?:~|\.{1,2})?/(?:[\w.@+-]+/)*[\w.@+-]+|(?<![\w])[A-Za-z]:\\[^\s]*|~/[^\s]*")
_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?Z?|(?<![0-9:])[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?![0-9:])")
_COMPACT = re.compile(r"(?<![A-Za-z0-9_])[0-9]{8}T[0-9]{6}Z")
_FENCE = re.compile(r"^(`{3,})(.*)$")


# ---------------------------------------------------------------- the pieces

def item_sha256(item):
    """The hash of an item: its kind, its text and the IDs it rests on. Not the input hashes, not its state or its own ID."""
    ids = sorted({row.get("id") for row in item.get("rests_on", []) if isinstance(row, dict) and isinstance(row.get("id"), str)})
    return sha256({"kind": item.get("kind"), "text": item.get("text"), "rests_on": ids})


def data_hash(data):
    """The DATA HASH: the SHA-256 of the canonical JSON of every key but `sha256`. The text does not enter it."""
    return sha256({key: value for key, value in data.items() if key != "sha256"})


def new_item(id, kind, text, state="current", rests_on=(), recommended=False, because=None, detail=None):
    """An item as a module builds it; `make` fills its sha256."""
    item = {"id": id, "kind": kind, "text": text, "state": state, "rests_on": [dict(row) for row in rests_on]}
    if recommended:
        item["recommended"], item["because"] = True, because or ""
    if detail:
        item["detail"] = detail
    return item


def file_name(token, made_at):
    """`<TOKEN>_<YYYYMMDDTHHMMSSZ>.md` (17.6). ValueError for a token or time that is not one."""
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9]{1,16}", token):
        raise ValueError("not a token")
    if not is_time(made_at):
        raise ValueError("--made-at must be a real UTC time, YYYY-MM-DDTHH:MM:SSZ")
    return f"{token.upper()}_{made_at.replace('-', '').replace(':', '')}.md"


def write(folder, token, made_at, text):
    """Write the document into `folder` under the name of 17.6 and return that NAME (never a path). A file that exists is
    never written over: FileExistsError. A folder that does not exist: FileNotFoundError."""
    name = file_name(token, made_at)
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError("the folder does not exist")
    with open(folder / name, "xb") as handle:
        handle.write(text.encode("utf-8"))
    return name


def exit_code(data):
    """The exit code a module ends with (17.2): 3 when an input could not be used at all or was cut, else 0."""
    return 3 if any(row.get("fault") for row in data.get("unused", [])) else 0


# ---------------------------------------------------------------- shape and preparing

def _is(value, kind):
    if kind is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, kind)


def shape_problems(data):
    """What is wrong with the shape of the data: the types of its keys and rows. Nothing about meaning."""
    if not isinstance(data, dict):
        return ["the data is not an object"]
    found = []
    for key, kind in _TOP.items():
        if key in data and not _is(data[key], kind):
            found.append(f"{key} is not a {kind.__name__}")
    for key in ("case", "made_at"):
        if data.get(key) is not None and not isinstance(data.get(key), str):
            found.append(f"{key} is not a text or null")
    if data.get("revised_from") is not None and not isinstance(data.get("revised_from"), dict):
        found.append("revised_from is not an object or null")
    for key in LISTS:
        rows = data.get(key, [])
        if not isinstance(rows, list):
            found.append(f"{key} is not a list")
            continue
        for number, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                found.append(f"{key} row {number} is not an object")
                continue
            for field, kind in _ROW[key].items():
                if field in row and not _is(row[field], kind):
                    found.append(f"{key} row {number}: {field} is not a {kind.__name__}")
            if key == "items":
                for rest in row.get("rests_on", []) if isinstance(row.get("rests_on"), list) else []:
                    if not isinstance(rest, dict) or not all(isinstance(rest.get(k), str) for k in ("input", "id")):
                        found.append(f"items row {number}: rests_on rows are {{input, id}}")
                        break
            if key in ("changes", "proposed") and isinstance(row.get("cause"), dict):
                for field, kind in _CAUSE.items():
                    if field in row["cause"] and not _is(row["cause"][field], kind):
                        found.append(f"{key} row {number}: cause {field} is not a {kind.__name__}")
            if key == "changes" and isinstance(row.get("fields"), list) and not all(isinstance(f, str) for f in row["fields"]):
                found.append(f"changes row {number}: fields are texts")
    return found


def _clean(value, cuts):
    if isinstance(value, str):
        line, cut = one_line(value, TEXT_CAP)
        if cut:
            cuts.append(line[:40])
        return line
    if isinstance(value, dict):
        return {_clean(str(key), cuts) if not isinstance(key, str) else one_line(key, 100)[0]: _clean(inner, cuts)
                for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(inner, cuts) for inner in value]
    if isinstance(value, float):
        raise ValueError("a floating-point number cannot be in a phase document")
    return value


def for_a_person(data):
    """The rows of section 2, derived: every gap for a person, every proposed item and every proposed change."""
    rows = []
    for gap in data.get("gaps", []):
        if gap.get("for") == "person":
            rows.append({"kind": "gap", "ref": gap.get("id", ""), "text": f"{gap.get('text', '')} To close it: {gap.get('closes', '')}"})
    for item in data.get("items", []):
        if item.get("state") == "proposed":
            rows.append({"kind": "proposal", "ref": item.get("id", ""), "text": f"Take or leave: {item.get('text', '')}"})
    for row in data.get("proposed", []):
        rows.append({"kind": "decision", "ref": row.get("id", ""), "text": f"Decide: {row.get('text', '')}"})
    return rows


def prepare(data):
    """(the data as it will be written, the beginnings of the texts that were cut). Every text becomes one line of at most
    400 characters; the item hashes and the data hash are set. ValueError for what no module should hand in: a float, or the
    wrong types."""
    cuts = []
    out = _clean(json.loads(json.dumps(data)), cuts) if not _has_float(data) else _clean(data, cuts)
    out["schema"] = SCHEMA
    for key in LISTS:
        out.setdefault(key, [])
    for key in ("case", "made_at", "revised_from"):
        out.setdefault(key, None)
    out.setdefault("headline", "")
    problems = shape_problems(out)
    if problems:
        raise ValueError(problems[0])
    for item in out["items"]:
        item.setdefault("rests_on", [])
        item["sha256"] = item_sha256(item)
    if "for_a_person" not in data:
        out["for_a_person"] = for_a_person(out)
    out.pop("sha256", None)
    out = {key: out[key] for key in sorted(out)}
    out["sha256"] = data_hash(out)
    return out, cuts


def _has_float(value):
    if isinstance(value, float):
        return True
    if isinstance(value, dict):
        return any(_has_float(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_float(v) for v in value)
    return False


def make(data):
    """The Markdown file for a module's data: the text of sections 1 to 8, then the block holding the canonical JSON."""
    return render(prepare(data)[0])


# ---------------------------------------------------------------- the text

def _cell(value):
    return one_line("" if value is None else str(value), 10 ** 9)[0].replace("|", "\\|")


def _table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return lines


def _cause_text(cause):
    if not isinstance(cause, dict):
        return "no cause"
    return " ".join(part for part in (cause.get("kind"), cause.get("name"), cause.get("id")) if part)


def _items_section(items):
    if not items:
        return ["Nothing is asked to be done: there are no items."]
    out, seen, number = [], set(), 0
    while number < len(items):
        kind = items[number].get("kind", "")
        run = []
        while number < len(items) and items[number].get("kind", "") == kind:
            run.append(items[number])
            number += 1
        if kind not in seen:
            seen.add(kind)
            everyone = [i for i in items if i.get("kind", "") == kind]
            states = sorted({i.get("state", "") for i in everyone})
            legend = [f"every {kind} below is {states[0]}" if len(states) == 1 else f"the state of each {kind} is shown"]
            if any(i.get("recommended") for i in everyone):
                legend.append("R marks a recommendation and gives its reason")
            out += ["", f"**{kind}** (" + "; ".join(legend) + ")", ""]
        else:
            out += [""]
        shows_state = len({i.get("state", "") for i in items if i.get("kind", "") == kind}) > 1
        shows_why = any(i.get("recommended") for i in items if i.get("kind", "") == kind)
        shows_detail = any(i.get("detail") for i in items if i.get("kind", "") == kind)
        head = ["ID", "What"] + (["State"] if shows_state else []) + (["Why"] if shows_why else []) + \
            (["Detail"] if shows_detail else [])
        rows = []
        for item in run:
            row = [item.get("id", ""), item.get("text", "")]
            if shows_state:
                row.append(item.get("state", ""))
            if shows_why:
                row.append("R: " + item.get("because", "") if item.get("recommended") else "")
            if shows_detail:
                row.append(item.get("detail", ""))
            rows.append(row)
        out += _table(head, rows)
    return out[1:] if out and out[0] == "" else out


def render(data):
    """The whole file, from the data only: sections 1 to 8 of 17.3 with `Needs a person` first after the headline, then the
    block of the data. The same data gives the same bytes."""
    g = data.get
    case = g("case") or "none given"
    made = g("made_at") or "not given"
    out = [f"# {_cell(g('headline')) or 'A phase document'}", "",
           f"Module {g('library', '')} {g('version', '')}; case {case}; made {made}.", ""]
    out += ["## 2. Needs a person", ""]
    needs = g("for_a_person", [])
    out += _table(["Kind", "Ref", "What is needed"], [[r.get("kind"), r.get("ref"), r.get("text")] for r in needs]) \
        if needs else ["Nothing waits for a person."]
    out += ["", "## 3. What to do", ""] + _items_section(g("items", []))
    out += ["", "## 4. Assumptions", ""]
    rows = g("assumptions", [])
    out += _table(["ID", "Assumed", "Stands in for"], [[r.get("id"), r.get("text"), r.get("stands_in_for")] for r in rows]) \
        if rows else ["Nothing was assumed."]
    out += ["", "## 5. Gaps", ""]
    rows = g("gaps", [])
    out += _table(["ID", "Gap", "What would close it", "For"], [[r.get("id"), r.get("text"), r.get("closes"), r.get("for")]
                                                                  for r in rows]) if rows else ["No gap."]
    out += ["", "## 6. What changed since the last one", ""]
    last = g("revised_from")
    changes, proposed = g("changes", []), g("proposed", [])
    if not last:
        out.append("This is the first of its kind here: there is nothing to compare with.")
    elif not changes and not proposed:
        out.append(f"Nothing changed since {_cell(last.get('name'))}.")
    else:
        out.append(f"Compared with {_cell(last.get('name'))}.")
        if changes:
            out += [""] + _table(["Item", "Change", "Cause"], [[r.get("item"), r.get("change"), _cause_text(r.get("cause"))]
                                                              for r in changes])
        else:
            out.append("No item changed.")
    if proposed:
        out += ["", "Proposed, not applied (each waits for a decision):", ""]
        out += _table(["ID", "Item", "Proposal", "Cause"], [[r.get("id"), r.get("item"), r.get("text"), _cause_text(r.get("cause"))]
                                                           for r in proposed])
    out += ["", "## 7. Asked of other modules", ""]
    asked = g("asked", [])
    answered = {r.get("question") for r in g("answers", [])}
    out += _table(["ID", "Module", "Question", "Answer"], [[r.get("id"), r.get("module"),
                                                            r.get("question"), "answered" if r.get("id") in answered else "no answer"]
                                                           for r in asked]) if asked else ["Nothing was asked of another module."]
    out += ["", "## 8. What it was built from", ""]
    rows = g("built_from", [])
    out += _table(["Input", "Kind", "SHA-256", "Members"], [[r.get("name"), r.get("kind"), r.get("sha256"), r.get("members", "")]
                                                           for r in rows]) if rows else ["Nothing was handed in."]
    if last:
        out += ["", f"Revised from {_cell(last.get('name'))}, data hash {last.get('sha256', '')}."]
    answers = g("answers", [])
    if answers:
        out += ["", "Answers read: " + "; ".join(f"{_cell(r.get('question'))} ({r.get('sha256', '')})" for r in answers) + "."]
    read = g("read", [])
    quiet = [r for r in read if not r.get("changed")]
    loud = [r for r in read if r.get("changed")]
    if quiet:
        out += ["", "Read and changed nothing: " + ", ".join(f"{_cell(r.get('kind'))} {_cell(r.get('id'))}" for r in quiet) + "."]
    if loud:
        out += ["", "Read and acted on:", ""] + _table(["Kind", "ID", "What was done"], [[r.get("kind"), r.get("id"), r.get("done")]
                                                                                       for r in loud])
    unused = g("unused", [])
    if unused:
        out += ["", "Not used:", ""] + _table(["What", "Why"], [[(r.get("name") or "") + (" (earlier)" if r.get("earlier") else ""), r.get("why")]
                                                               for r in unused])
    timing = g("suggested_timing", [])
    if timing:
        out += [""] + [f"Suggested timing ({_cell(r.get('label'))}): {_cell(r.get('text'))}" for r in timing]
    out += ["", "## 9. Data", "", "```" + LABEL, canonical(data).decode("utf-8"), "```", ""]
    return "\n".join(out)


def screens(text):
    """How many screens the text of sections 1 to 5 takes. A screen is 40 lines of at most 120 characters; a longer line
    counts as the number of lines it wraps to. The text counted is everything before `## 6.`; at least one screen."""
    lines = text.split("\n")
    count = 0
    for line in lines:
        if line.startswith("## 6."):
            break
        count += max(1, math.ceil(len(line) / SCREEN_WIDTH))
    return max(1, math.ceil(count / SCREEN_LINES))


# ---------------------------------------------------------------- reading

def _pairs(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("a key is given twice")
    return out


def _refuse(word):
    raise ValueError("not a plain JSON value")


def _no_float(word):
    raise ValueError("a floating-point number")


def depth_of(text):
    """The deepest nesting of brackets in a JSON text, outside its strings (a plain scan: no recursion)."""
    deepest = level = 0
    quoted = escaped = False
    for c in text:
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "[{":
            level += 1
            deepest = max(deepest, level)
        elif c in "]}":
            level -= 1
    return deepest


def loads(text, max_depth=MAX_DEPTH):
    """JSON read as hostile: a depth cap, no key twice, no float, no NaN. ValueError says why, with no value in it."""
    if depth_of(text) > max_depth:
        raise ValueError("nested too deeply")
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_refuse)
    except RecursionError:
        raise ValueError("nested too deeply") from None
    except json.JSONDecodeError:
        raise ValueError("not JSON") from None


def _blocks(lines):
    """[(info, first line of the body, last line of the body)] of the fenced blocks, and whether the last one was left open."""
    found, start, ticks, info, open_ = [], 0, 0, "", False
    for number, line in enumerate(lines):
        match = _FENCE.match(line)
        if not open_:
            if match:
                ticks, info, start, open_ = len(match.group(1)), match.group(2).strip(), number + 1, True
        elif match and not match.group(2).strip() and len(match.group(1)) >= ticks:
            found.append((info, start, number))
            open_ = False
    if open_:
        found.append((info, start, len(lines)))
    return found, open_


def _read_raw(source):
    """(text or None, [what is wrong]). A path is read with a size cap; bytes and text are taken as given."""
    if isinstance(source, (str, os.PathLike)) and not (isinstance(source, str) and ("\n" in source or "```" in source or len(source) > 4096)):
        try:
            path = Path(source)
            if not path.is_file():
                return None, ["not a file"]
            if path.stat().st_size > MAX_BYTES:
                return None, ["too large to read"]
            raw = path.read_bytes()
        except OSError:
            return None, ["cannot be read"]
    elif isinstance(source, bytes):
        raw = source
    else:
        raw = source.encode("utf-8", "surrogatepass") if isinstance(source, str) else None
    if raw is None or len(raw) > MAX_BYTES:
        return None, ["too large to read"]
    try:
        return raw.decode("utf-8"), []
    except UnicodeDecodeError:
        return None, ["not UTF-8 text"]


def read(source):
    """(text, data, faults, notes): the structure of a document, found in hostile input. `faults` are what 17.8 calls a
    problem of the file (no labelled block, the block not last, an unreadable block); `notes` are what a reader may go on
    with. data is None when no usable data block could be found."""
    text, why = _read_raw(source)
    if text is None:
        return None, None, [f"the document {why[0]}"], []
    lines = text.split("\n")
    blocks, open_ = _blocks(lines)
    labelled = [b for b in blocks if b[0] == LABEL]
    faults = []
    if not labelled:
        return text, None, [f"no block labelled {LABEL}"], []
    chosen = labelled[-1]
    if blocks[-1] is not chosen:
        faults.append("the data block is not the last fenced block")
    if open_ and blocks[-1] is chosen:
        faults.append("the data block is not closed")
    elif any(line.strip() for line in lines[chosen[2] + 1:]):
        faults.append("there is text after the data block")
    if len(labelled) > 1:
        faults.append("the document has more than one data block")
    body = "\n".join(lines[chosen[1]:chosen[2]])
    try:
        data = loads(body)
    except ValueError as error:
        return text, None, [*faults, f"the data block cannot be read: {error}"], []
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return text, None, [*faults, f"the data block is not {SCHEMA}"], []
    wrong = shape_problems(data)
    if wrong:
        return text, None, [*faults, f"the data cannot be used: {wrong[0]}"], []
    return text, data, faults, []


def parse(source):
    """(data, notes) of a path (a Path, or a one-line text that names a file) or of the text itself. Hostile input is
    expected: a size cap, a depth cap, no key twice, no float. data is None when nothing usable was found; no traceback."""
    text, data, faults, notes = read(source)
    return data, [*faults, *notes]


# ---------------------------------------------------------------- comparing

def diff(old, new):
    """The difference in `items` from `old` to `new` as rows {item, change, fields}, sorted by item then change. `added`:
    an ID that is new. `changed`: the same ID with any other key different (`fields` names them). `retired`: it became
    retired. `removed`: an ID that left (a document never drops an item: it retires it)."""
    before = {i.get("id"): i for i in old.get("items", [])}
    after = {i.get("id"): i for i in new.get("items", [])}
    rows = []
    for ident in sorted(set(before) | set(after)):
        if ident not in before:
            rows.append({"item": ident, "change": "added", "fields": []})
        elif ident not in after:
            rows.append({"item": ident, "change": "removed", "fields": []})
        elif before[ident] != after[ident]:
            fields = sorted(k for k in set(before[ident]) | set(after[ident]) if before[ident].get(k) != after[ident].get(k))
            retired = after[ident].get("state") == "retired" and before[ident].get("state") != "retired"
            rows.append({"item": ident, "change": "retired" if retired else "changed", "fields": fields})
    return rows


def verify_changes(old, new, changes):
    """The problems of a `changes` list: it must be exactly `diff(old, new)`, one row for each difference, each with a
    cause, and no item may have left."""
    problems = []
    want = {(r["item"], r["change"]): r for r in diff(old, new)}
    have = {}
    for row in changes:
        key = (row.get("item"), row.get("change"))
        if key in have:
            problems.append(f"changes names {key[0]} ({key[1]}) twice")
        have[key] = row
        if key not in want:
            problems.append(f"changes holds {key[1]} of {key[0]}, which is not a difference")
        elif row.get("fields", []) != want[key]["fields"]:
            problems.append(f"changes names the wrong keys for {key[0]}")
        if not isinstance(row.get("cause"), dict) or not row["cause"].get("kind"):
            problems.append(f"the change of {key[0]} has no cause")
    for key in want:
        if key not in have:
            problems.append(f"{key[0]} was {key[1]} but changes has no row for it")
        if key[1] == "removed":
            problems.append(f"{key[0]} left the items: an item is retired, never dropped")
    return problems


# ---------------------------------------------------------------- checking

def _strings(value, path=""):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield from _strings(inner, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for number, inner in enumerate(value):
            yield from _strings(inner, f"{path}[{number}]")


def machine_names():
    """The names of the machine and the account this process runs as: what a document must not say (17.8)."""
    import getpass
    import socket
    names = set()
    for fetch in (socket.gethostname, getpass.getuser):
        try:
            names.add(fetch())
        except Exception:
            pass
    return sorted(n for n in names if len(n) >= 3)


def _leaks(data, names, blob):
    """(problems, notes) of 17.8's 'must not appear': an absolute path, the name of the machine or the account, a clock
    time. A match that is in a handed-in text as given is allowed (`blob` is all of them); with no inputs it is a note."""
    found = []
    for path, value in _strings(data):
        if path in ("made_at", "sha256") or path.endswith(".sha256") or path.endswith(".input"):
            continue
        scrub = FAMILY_NAME.sub(" ", value)
        for match in _PATH.finditer(scrub):
            found.append((path, "an absolute path", match.group()))
        for match in _CLOCK.finditer(scrub):
            found.append((path, "a clock time", match.group()))
        for match in _COMPACT.finditer(scrub):
            found.append((path, "a clock time", match.group()))
        for name in names:
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", scrub, re.I):
                found.append((path, "the name of the machine or the account", name))
    problems, notes = [], []
    for path, what, shown in found:
        if blob is not None and shown in blob:
            continue                    # as given in a handed-in text
        if blob is None:
            notes.append(f"{path} holds {what}; it may be from a handed-in text (check it with the inputs)")
        else:
            problems.append(f"{path} holds {what} that no handed-in text holds")
    return problems, notes


def _data_problems(data, registry):
    problems = []
    if not data.get("headline"):
        problems.append("the headline is empty")
    module = registry.find(data.get("library"))
    if module is None:
        problems.append(f"library {_short(data.get('library'))} is not in the registry")
    elif module["token"] != data.get("library"):
        problems.append(f"library is an alias: the token is {module['token']}")
    if not data.get("version"):
        problems.append("version is empty")
    if data.get("made_at") is not None and not is_time(data["made_at"]):
        problems.append("made_at is not a UTC time")
    if data.get("revised_from") is not None:
        last = data["revised_from"]
        if not (isinstance(last.get("name"), str) and HEX.fullmatch(last.get("sha256", ""))):
            problems.append("revised_from needs a name and a data hash")
    for key in LISTS:
        for number, row in enumerate(data.get(key, []), 1):
            for field, value in row.items():
                if isinstance(value, str) and not is_one_line(value) and field != "sha256":
                    problems.append(f"{key} row {number}: {field} is not one line of at most {TEXT_CAP} characters")
    for number, row in enumerate(data.get("built_from", []), 1):
        name = row.get("name", "")
        if not HEX.fullmatch(row.get("sha256", "")):
            problems.append(f"built_from row {number} has no hash")
        if not name or "/" in name or "\\" in name:
            problems.append(f"built_from row {number}: the name must be a name with no folder path")
        if row.get("kind") not in INPUT_KINDS:
            problems.append(f"built_from row {number}: kind {_short(row.get('kind'))} is not one of the kinds of 17.4")
        if row.get("kind") == "folder" and not isinstance(row.get("members"), int):
            problems.append(f"built_from row {number}: a folder needs the count of its members")
    seen, kinds = set(), {}
    for item in data.get("items", []):
        ident = item.get("id", "")
        label = f"item {_short(ident)}"
        if ident in seen:
            problems.append(f"{label} is given twice")
        seen.add(ident)
        if item.get("state") not in STATES:
            problems.append(f"{label}: state is not one of {', '.join(STATES)}")
        if not item.get("kind") or not item.get("text"):
            problems.append(f"{label} needs a kind and a text")
        if item.get("sha256") != item_sha256(item):
            problems.append(f"{label}: its hash does not recompute")
        if item.get("recommended") is True and not item.get("because"):
            problems.append(f"{label} is a recommendation with no reason")
        if "recommended" in item and item["recommended"] is not True:
            problems.append(f"{label}: recommended is true or absent")
        shape = registry.id_shape(data.get("library"), item.get("kind"))
        if shape is not None and not shape.fullmatch(ident):
            problems.append(f"{label} is not of the shape of a {item.get('kind')} ID")
        for rest in item.get("rests_on", []):
            if not HEX.fullmatch(rest.get("input", "")) or not rest.get("id"):
                problems.append(f"{label}: rests_on rows are the data hash of an input and an item in it")
        kinds[ident] = item
    for number, row in enumerate(data.get("assumptions", []), 1):
        if not (row.get("id") and row.get("text") and row.get("stands_in_for")):
            problems.append(f"assumption {number} needs an id, the assumption and what it stands in for")
    gap_ids = set()
    for number, gap in enumerate(data.get("gaps", []), 1):
        label = f"gap {_short(gap.get('id', number))}"
        gap_ids.add(gap.get("id"))
        if not (gap.get("id") and gap.get("text")):
            problems.append(f"gap {number} needs an id and a text")
        if not gap.get("closes"):
            problems.append(f"{label} does not say what would close it")
        target = gap.get("for")
        if target not in ("person", "hub"):
            other = registry.find(target)
            if other is None:
                problems.append(f"{label}: for is a person, the hub or a module of the registry")
            elif other["token"] != target:
                problems.append(f"{label}: for names an alias; the token is {other['token']}")
    for number, row in enumerate(data.get("suggested_timing", []), 1):
        if row.get("label") != "suggestion":
            problems.append(f"suggested_timing row {number} is not labelled a suggestion")
    asked = {row.get("id"): row for row in data.get("asked", [])}
    for row in asked.values():
        if registry.find(row.get("module")) is None:
            problems.append(f"question {_short(row.get('id'))} asks a module that is not in the registry")
    answered = set()
    sha_in = {row.get("sha256") for row in data.get("built_from", [])}
    for row in data.get("answers", []):
        answered.add(row.get("question"))
        if row.get("question") not in asked:
            problems.append("an answer names a question that was not asked")
        if row.get("sha256") not in sha_in:
            problems.append("an answer's hash is not among what the document was built from")
    for ident, row in asked.items():
        if ident not in answered and not any(g.get("question") == ident and g.get("for") == row.get("module")
                                             for g in data.get("gaps", [])):
            problems.append(f"question {_short(ident)} has no answer and no gap saying which module would close it")
    # section 2 lists every gap and proposal that is for a person
    rows = {(r.get("kind"), r.get("ref")) for r in data.get("for_a_person", [])}
    for gap in data.get("gaps", []):
        if gap.get("for") == "person" and ("gap", gap.get("id")) not in rows:
            problems.append(f"section 2 does not list gap {_short(gap.get('id'))}")
    for item in data.get("items", []):
        if item.get("state") == "proposed" and ("proposal", item.get("id")) not in rows:
            problems.append(f"section 2 does not list the proposed item {_short(item.get('id'))}")
    for row in data.get("proposed", []):
        if ("decision", row.get("id")) not in rows:
            problems.append(f"section 2 does not list the proposed change {_short(row.get('id'))}")
        if not row.get("id") or not isinstance(row.get("cause"), dict):
            problems.append("a proposed change needs an id and a cause")
    for row in data.get("for_a_person", []):
        if row.get("kind") not in NEEDS:
            problems.append("a row of section 2 is a gap, a proposal or a decision")
        elif (row["kind"] == "gap" and row.get("ref") not in gap_ids) or \
                (row["kind"] == "proposal" and kinds.get(row.get("ref"), {}).get("state") != "proposed") or \
                (row["kind"] == "decision" and row.get("ref") not in {p.get("id") for p in data.get("proposed", [])}):
            problems.append(f"a row of section 2 points at {_short(row.get('ref'))}, which is not there")
    for row in data.get("changes", []):
        cause = row.get("cause")
        if not isinstance(cause, dict) or cause.get("kind") not in CAUSES or not HEX.fullmatch(cause.get("input", "")):
            problems.append(f"the change of {_short(row.get('item'))} has no cause of the kinds {', '.join(CAUSES)}")
        elif cause["input"] not in sha_in and not any(r.get("kind") == "folder" for r in data.get("built_from", [])):
            problems.append(f"the cause of the change of {_short(row.get('item'))} is not among what the document was built from")
        if row.get("change") not in CHANGES:
            problems.append(f"the change of {_short(row.get('item'))} is not one of {', '.join(CHANGES)}")
        if row.get("item") not in kinds and row.get("change") != "removed":
            problems.append(f"changes names {_short(row.get('item'))}, which is not an item")
    if not data.get("revised_from") and data.get("changes"):
        problems.append("changes holds rows but there is no earlier document to compare with")
    return problems


def _short(value):
    return one_line(str(value), 60)[0]


def check(path, inputs=None, registry=None, names=None):
    """(problems, notes) of a document file (17.3 and the builder side of 17.8). A problem fails the check: the data was edited
    by hand (its hash does not recompute), or a rule of 17.8 is broken. A note does not: the text was edited by hand (the data is
    still used), or something cannot be told from the file alone. `inputs`: the paths the document was built from, for the checks
    that need them. `names`: the machine and account names to look for (default: this process's own)."""
    registry = registry or registry_module.default()
    text, data, faults, notes = read(path)
    problems = list(faults)
    if data is None:
        return problems, notes
    if data.get("sha256") != data_hash(data):
        problems.append("the data was edited by hand: its hash does not recompute")
    if text != render(data):
        notes.append("the text was edited by hand: it is not what the data renders to; the data is still used")
    problems += _data_problems(data, registry)
    loaded = None
    if inputs is not None:
        from . import inputs as inputs_module
        loaded = inputs_module.read_all(inputs)
        problems_in, notes_in = _input_problems(data, loaded)
        problems += problems_in
        notes += notes_in
    blob = loaded.blob() if loaded is not None else None
    leaks = _leaks(data, machine_names() if names is None else names, blob)
    problems += leaks[0]
    notes += leaks[1]
    return problems, notes


def _input_problems(data, loaded):
    """The checks that need the inputs: 17.8, 'given the inputs as well'."""
    problems, notes = [], []
    have = {i.sha256 for i in loaded.items}
    for row in data.get("built_from", []):
        if row.get("sha256") not in have:
            problems.append(f"built_from names {_short(row.get('name'))}, whose hash is no input's")
    docs = loaded.documents()
    last = data.get("revised_from")
    old = docs.get(last.get("sha256")) if last else None
    if last and old is None:
        notes.append("the earlier document it was revised from is not handed in: carried items and changes cannot be checked")
    carried = {i.get("id"): i for i in old.get("items", [])} if old else {}
    lines = loaded.line_ids()
    for item in data.get("items", []):
        for rest in item.get("rests_on", []):
            key, ident = rest.get("input"), rest.get("id")
            if key in docs:
                if ident not in {i.get("id") for i in docs[key].get("items", [])}:
                    problems.append(f"item {_short(item.get('id'))} rests on {_short(ident)}, which its input does not hold")
            elif key in lines:
                if ident not in lines[key]:
                    problems.append(f"item {_short(item.get('id'))} rests on a line its input does not hold")
            elif key in have:
                pass                    # a record or a catalogue: the item in it is not looked for here
            elif old is not None:
                if rest not in carried.get(item.get("id"), {}).get("rests_on", []):
                    problems.append(f"item {_short(item.get('id'))} rests on something that was never handed in")
            else:
                notes.append(f"item {_short(item.get('id'))} rests on an input that is not handed in")
    if old is not None:
        problems += verify_changes(old, data, data.get("changes", []))
    known = loaded.hashes()
    for row in data.get("changes", []) + data.get("proposed", []):
        cause = row.get("cause") or {}
        if cause.get("input") and cause["input"] not in known:
            problems.append(f"the cause of {_short(row.get('item'))} is not among the inputs")
        elif cause.get("kind") == "upstream-item" and cause.get("input") in docs and \
                cause.get("id") not in {i.get("id") for i in docs[cause["input"]].get("items", [])}:
            problems.append(f"the cause of {_short(row.get('item'))} names an item its input does not hold")
    return problems, notes

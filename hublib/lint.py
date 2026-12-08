"""The independent checker of phase documents and their records (family contract, part 17).

Written from docs/contract-17.md alone. It imports the standard library only and shares no code with any library it
checks: the canonical JSON, the hashes, the reading of fenced blocks, the classification of inputs and every rule are
stated here. The oracle every phase module is tested against.

    read_document(path)               -> (data, text_above_block, problems)
    canonical(obj) / data_hash(data) / item_hash(item)
    check_text(data, text)            -> problems   (the text the data must show; see docs/notes.md for what it cannot say)
    check_file(path)                  -> (problems, notes)            17.8 "from the file alone"
    check_with_inputs(path, inputs)   -> (problems, notes)            17.8 "given the inputs" (includes check_file)
    check_record(path)                -> (problems, notes)            phase-outcome/1, -issue/1, -proposal/1, -decision/1
    python3 -m hublib.lint FILE [INPUT...] [--json]

A problem is a break of something the contract says plainly. A note is a point the contract leaves open, a thing that
cannot be told from the file, or a record that counts for nothing: nothing a person must fix. Every line starts with
the part-17 section it concerns (`17.3`), notes with `NOTE` first. Exit: 0 clean, 1 a problem, 3 only notes, 2 a file
or an input that cannot be read. Nothing here reads a clock, a network or a process.
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import datetime
import unicodedata

try:
    import tomllib
except ImportError:  # before Python 3.11
    tomllib = None

# ---- the contract's words, stated again ------------------------------------------------------------------------------

LABEL = "json phase-document/1"
SCHEMA = "phase-document/1"
CATALOGUE_SCHEMA = "library-catalogue/1"
RECORD_SCHEMAS = ("phase-outcome/1", "phase-issue/1", "phase-proposal/1", "phase-decision/1")
STATES = ("current", "proposed", "retired")
RESULTS = ("done", "done-differently", "partly", "not-done", "not-applicable")
ISSUE_KINDS = ("blocked", "missing", "wrong", "unclear", "slow", "other")
DECISIONS = ("accept", "reject")
CHANGE_WORDS = ("added", "changed", "retired")
CAUSE_KINDS = ("upstream-item", "decision", "lesson", "taken-proposal", "owner-line")
INPUT_KINDS = ("phase-document", "family-record", "folder", "catalogue", "answer", "text")
KIND_ALIASES = {"phase-document": "phase-document", "document": "phase-document", "family-record": "family-record",
                "record": "family-record", "folder": "folder", "folder-of-records": "folder", "catalogue": "catalogue",
                "library-catalogue": "catalogue", "catalogue-snapshot": "catalogue", "answer": "answer",
                "text": "text", "owner-text": "text", "owners-text": "text"}
SECTIONS = ("Needs a person", "What to do", "Assumptions", "Gaps", "What changed since the last one",
            "Asked of other modules", "What it was built from", "Data")
TOP_KEYS = ("schema", "library", "version", "case", "made_at", "headline", "built_from", "revised_from", "items",
            "assumptions", "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read", "unused",
            "suggested_timing", "sha256")
EXTRA_TOP_KEYS = ("text_sha256",)       # this checker's reading of what the contract needs (docs/notes.md)
ITEM_KEYS = ("id", "kind", "text", "state", "sha256", "rests_on", "recommended", "because", "detail")
OUTCOME_WORDS = ("done", "done-differently", "partly", "not-done", "not-applicable", "unknown")
SOFT_OUTCOME_WORDS = ("completed", "finished", "executed", "implemented", "failed", "skipped", "succeeded", "abandoned")
OUTCOME_KEYS = ("outcome", "outcomes", "result", "results", "done", "status", "progress")
MAX_BYTES = 4 << 20
MAX_RECORD_BYTES = 1 << 20
MAX_LINE = 100000
MAX_DEPTH = 40
SCREEN_LINES = 40
SCREEN_WIDTH = 120

HEX64 = re.compile(r"[0-9a-f]{64}\Z")
WHEN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9]{1,15}\Z")
FILE_NAME = re.compile(r"([A-Za-z][A-Za-z0-9]{1,15})_(\d{8}T\d{6}Z)\.md\Z")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*(.*?)[ \t]*$")
HEADING = re.compile(r"^#{1,6}[ \t]*(.*?)[ \t]*#*[ \t]*$")

_ROOTS = ("home|usr|etc|var|tmp|opt|root|mnt|srv|dev|proc|sys|bin|sbin|lib|lib64|run|Users|private|media|boot|Volumes"
          "|Applications")
PATH_HARD = (re.compile(r"(?<![\w.:~/-])/(?:%s)(?![\w-])[\w./-]*" % _ROOTS), re.compile(r"(?<![\w])[A-Za-z]:[\\/]"),
             re.compile(r"\\\\[\w.-]+\\"), re.compile(r"(?<![\w])~/"), re.compile(r"file://"))
PATH_SOFT = re.compile(r"(?<![\w:/.~<-])/[\w.-]+(?:/[\w.-]+){2,}")
CLOCK = re.compile(r"(?<![\w:.])(?:\d{4}-\d{2}-\d{2}[T ])?\d{1,2}:\d{2}(?::\d{2})?(?![\w:])|\b\d{8}T\d{6}Z\b")
NAME_STOPLIST = ("root", "user", "admin", "test", "host", "localhost", "case", "demo", "data")
MARKER = re.compile(r"proposed|proposal|awaiting|not (?:yet )?applied|waits|waiting|suggested|pending", re.I)
APPLIED = re.compile(r"\b(?:applied|adopted|accepted|done)\b", re.I)


# ---- small things ----------------------------------------------------------------------------------------------------

class _Rep:
    def __init__(self):
        self.p, self.n = set(), set()

    def hard(self, rule, msg):
        self.p.add(f"{rule} {msg}")

    def note(self, rule, msg):
        self.n.add(f"NOTE {rule} {msg}")

    def out(self):
        return sorted(self.p), sorted(self.n)


def _isstr(x):
    return isinstance(x, str)


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _hex(x):
    return _isstr(x) and bool(HEX64.match(x))


def _line(x):
    """One non-empty line of printable text."""
    return _isstr(x) and x.strip() != "" and not any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in x)


def _when(x):
    if not (_isstr(x) and WHEN.match(x)):
        return False
    try:
        datetime.datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def _compact(when):
    return when.replace("-", "").replace(":", "") if _when(when) else None


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _principal(x):
    """'person', 'model', 'persona' or None for a value that is no principal."""
    if _isstr(x):
        for word in ("person", "model", "persona"):
            if x.startswith(word + ":") and x[len(word) + 1:].strip():
                return word
    return None


def _nofolder(name):
    return _line(name) and "/" not in name and "\\" not in name and name not in (".", "..") and not re.match(r"[A-Za-z]:", name)


def _dicts(rep, rule, value, where):
    """The dict rows of a list; a value that is not a list, or a row that is not an object, is a problem."""
    if not isinstance(value, list):
        rep.hard(rule, f"{where} is not a list")
        return []
    out = []
    for i, row in enumerate(value):
        if isinstance(row, dict):
            out.append(row)
        else:
            rep.hard(rule, f"{where}[{i}] is not an object")
    return out


def _walk(value, path=""):
    stack = [(value, path)]
    while stack:
        x, p = stack.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                stack.append((k, f"{p}.<key>"))
                stack.append((v, f"{p}.{k}" if p else str(k)))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                stack.append((v, f"{p}[{i}]"))
        else:
            yield p, x


def _strings(value):
    return [(p, s) for p, s in _walk(value) if _isstr(s)]


def _depth(value):
    best, stack = 0, [(value, 1)]
    while stack:
        x, d = stack.pop()
        best = max(best, d)
        if isinstance(x, dict):
            stack.extend((y, d + 1) for y in x.values())
        elif isinstance(x, list):
            stack.extend((y, d + 1) for y in x)
    return best


# ---- canonical JSON and the three hashes -----------------------------------------------------------------------------

def _no_floats(obj):
    for _, v in _walk(obj):
        if isinstance(v, float):
            raise ValueError("a floating-point number (the contract's canonical JSON has none)")


def canonical(obj):
    """Keys sorted, separators `,` and `:`, UTF-8, no floats, no NaN."""
    _no_floats(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def data_hash(data):
    """SHA-256 of the canonical JSON of every key but `sha256` (17.3)."""
    return _sha(canonical({k: v for k, v in data.items() if k != "sha256"}))


def _ids_of(item):
    rows = item.get("rests_on") if isinstance(item, dict) else None
    return [r.get("id") for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def item_hash(item):
    """Over the item's kind, text and the IDs it rests on, and nothing else: not the input hashes, not the state (17.3).
    The IDs are taken as a sorted set. A document that lists them in the order stored is also accepted (docs/notes.md)."""
    ids = sorted({i for i in _ids_of(item) if _isstr(i)})
    return _sha(canonical({"kind": item.get("kind"), "text": item.get("text"), "rests_on": ids}))


def _item_hashes(item):
    ids = [i for i in _ids_of(item) if _isstr(i)]
    alt = _sha(canonical({"kind": item.get("kind"), "text": item.get("text"), "rests_on": ids}))
    return {item_hash(item), alt}


# ---- reading ----------------------------------------------------------------------------------------------------------

def _no_float_hook(text):
    raise ValueError("a floating-point number")


def _no_constant(text):
    raise ValueError("NaN or Infinity")


def _pairs(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise ValueError("a key twice: " + str(k)[:40])
        seen[k] = v
    return seen


def _parse(text, floats=False):
    kw = {"object_pairs_hook": _pairs, "parse_constant": _no_constant}
    if not floats:
        kw["parse_float"] = _no_float_hook
    return json.loads(text, **kw)


def _read_text(path, cap):
    """(text, error). Never raises."""
    try:
        if not os.path.isfile(path):
            return None, "not a file or does not exist"
        if os.path.getsize(path) > cap:
            return None, f"larger than {cap} bytes"
        with open(path, "rb") as fh:
            raw = fh.read(cap + 1)
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, "not UTF-8 text"
    except (OSError, ValueError) as e:
        return None, e.__class__.__name__


def _blocks(lines):
    """Every fenced block: dicts with start, end (None when never closed), info."""
    out, cur = [], None
    for i, ln in enumerate(lines):
        m = FENCE.match(ln)
        if cur is None:
            if m:
                cur = {"start": i, "end": None, "info": m.group(2), "ch": m.group(1)[0], "n": len(m.group(1))}
                out.append(cur)
        elif m and m.group(1)[0] == cur["ch"] and len(m.group(1)) >= cur["n"] and not m.group(2):
            cur["end"] = i
            cur = None
    return out


def read_document(path):
    """Find the LAST fenced block of a Markdown file and read it as a phase document: (data, text_above_block, problems).
    Bounded in size, depth and line length. Never raises. `data` is None when the block cannot be read as an object."""
    problems = []
    try:
        text, err = _read_text(path, MAX_BYTES)
        if err:
            return None, "", [f"UNREADABLE the file cannot be read: {err}"]
        if text.startswith("﻿"):
            problems.append("17.3 the file starts with a byte-order mark")
        lines = text.split("\n")
        if any(len(x) > MAX_LINE for x in lines):
            return None, "", problems + [f"17.3 a line is longer than {MAX_LINE} characters"]
        blocks = _blocks(lines)
        if not blocks:
            return None, text, problems + ["17.3 there is no fenced block: the data block is missing"]
        last = blocks[-1]
        above = "\n".join(lines[:last["start"]]).rstrip()
        if last["end"] is None:
            return None, above, problems + ["17.3 the last fenced block is never closed"]
        if any(x.strip() for x in lines[last["end"] + 1:]):
            problems.append("17.3 the data block is not last: text follows it")
        if last["info"] != LABEL:
            problems.append(f"17.3 the last fenced block is labelled {last['info']!r}, not {LABEL!r}")
        body = "\n".join(lines[last["start"] + 1:last["end"]])
        try:
            data = _parse(body)
        except (ValueError, RecursionError) as e:
            return None, above, problems + ["17.3 the data block is not readable JSON: " + _short(e)]
        if not isinstance(data, dict):
            return None, above, problems + ["17.3 the data block is not a JSON object"]
        if _depth(data) > MAX_DEPTH:
            return None, above, problems + [f"17.3 the data block is nested deeper than {MAX_DEPTH}"]
        return data, above, problems
    except Exception as e:  # never raises
        return None, "", [f"UNREADABLE the file could not be read: {e.__class__.__name__}"]


def _short(e):
    return " ".join((e.__class__.__name__ + " " + str(e)).split())[:120]


def _open_doc(path):
    """A Markdown phase document, or the bare data block `--json` prints (no text above it)."""
    text, err = _read_text(path, MAX_BYTES)
    if err:
        return None, None, [f"UNREADABLE the file cannot be read: {err}"], False
    if text.lstrip().startswith("{"):
        try:
            data = _parse(text)
        except (ValueError, RecursionError) as e:
            return None, None, ["17.3 the file is not readable JSON: " + _short(e)], True
        if not isinstance(data, dict) or _depth(data) > MAX_DEPTH:
            return None, None, ["17.3 the file is not a JSON object within the depth bound"], True
        return data, None, [], True
    data, above, problems = read_document(path)
    return data, above, problems, False


# ---- one document: its shape ------------------------------------------------------------------------------------------

def _scan_hashes(data):
    return {s for _, s in _strings(data) if HEX64.match(s)}


def _check_shape(data, rep):
    r = "17.3"
    for k in TOP_KEYS:
        if k not in data:
            rep.hard(r, f"required key {k!r} is missing")
    for k in data:
        if k not in TOP_KEYS and k not in EXTRA_TOP_KEYS:
            rep.note(r, f"key {k!r} is not in the contract's table")
    if data.get("schema") != SCHEMA:
        rep.hard(r, f"schema is not {SCHEMA}")
    if not (_isstr(data.get("library")) and TOKEN.match(data.get("library", ""))):
        rep.hard(r, "library is not a token")
    if not _line(data.get("version")):
        rep.hard(r, "version is not a line of text")
    case = data.get("case", None)
    if case is not None and not (_line(case) or _isint(case)):
        rep.hard(r, "case is neither null nor a name or number")
    if _isint(case):
        rep.note(r, "case is a number, not a string: the contract says `a name or number`")
    if data.get("made_at") is not None and not _when(data.get("made_at")):
        rep.hard(r, "made_at is neither null nor UTC YYYY-MM-DDTHH:MM:SSZ")
    head = data.get("headline")
    if not _isstr(head) or not head.strip():
        rep.hard(r, "headline is not text")
    elif len([x for x in head.split("\n") if x.strip()]) > 2:
        rep.hard(r, "headline is longer than two lines")
    elif any(unicodedata.category(c) in ("Cc", "Cf") and c != "\n" for c in head):
        rep.hard(r, "headline holds a control character")
    if not _hex(data.get("sha256")):
        rep.hard(r, "sha256 is not 64 lower-case hex digits")
    elif "sha256" in data:
        try:
            if data_hash(data) != data["sha256"]:
                rep.hard(r, "the data hash does not recompute: the data was changed or the hash is wrong")
        except ValueError as e:
            rep.hard(r, "the data cannot be hashed: " + _short(e))
    if "text_sha256" in data and not _hex(data["text_sha256"]):
        rep.hard(r, "text_sha256 is not 64 lower-case hex digits")

    built = _check_built_from(data, rep)
    _check_revised(data, built, rep)
    items = _check_items(data, rep)
    gaps = _check_gaps_assumptions(data, rep)
    _check_rows(data, items, gaps, built, rep)
    return built


def _check_built_from(data, rep):
    r = "17.3"
    hashes = set()
    seen = set()
    for i, row in enumerate(_dicts(rep, r, data.get("built_from", []), "built_from")):
        where = f"built_from[{i}]"
        if not _nofolder(row.get("name")):
            rep.hard(r, f"{where} needs a name with no folder path")
        if not _line(row.get("kind")):
            rep.hard(r, f"{where} needs a kind")
        elif row["kind"] not in KIND_ALIASES:
            rep.note(r, f"{where} kind {row['kind']!r} is not one of this checker's readings of 17.4")
        if not _hex(row.get("sha256")):
            rep.hard(r, f"{where} needs a 64-hex sha256")
        else:
            if row["sha256"] in seen:
                rep.note(r, f"{where} repeats a hash already in built_from")
            seen.add(row["sha256"])
            hashes.add(row["sha256"])
        folder = KIND_ALIASES.get(row.get("kind")) == "folder"
        if folder and not (_isint(row.get("members")) and row["members"] >= 0):
            rep.hard(r, f"{where} is a folder and needs the count of members read")
        if not folder and "members" in row:
            rep.note(r, f"{where} has a count of members but is not a folder")
        for k in row:
            if k not in ("name", "kind", "sha256", "members"):
                rep.note(r, f"{where} has key {k!r}, not in the contract")
    return hashes


def _check_revised(data, built, rep):
    r = "17.3"
    rev = data.get("revised_from")
    if rev is None:
        return
    if not isinstance(rev, dict):
        rep.hard(r, "revised_from is neither null nor an object")
        return
    if not _nofolder(rev.get("name")):
        rep.hard(r, "revised_from needs a name with no folder path")
    if not _hex(rev.get("sha256")):
        rep.hard(r, "revised_from needs the 64-hex data hash of the earlier document")
    elif rev["sha256"] not in built:
        rep.hard(r, "revised_from is not among the inputs listed in built_from (it is `among the inputs`)")
    for k in rev:
        if k not in ("name", "sha256"):
            rep.note(r, f"revised_from has key {k!r}, not in the contract")


def _outcome_word(s):
    toks = re.findall(r"[a-z]+(?:-[a-z]+)*", s.lower())
    return [t for t in toks if t in OUTCOME_WORDS], [t for t in toks if t in SOFT_OUTCOME_WORDS]


def _check_items(data, rep):
    r = "17.3"
    out = {}
    lib = data.get("library")
    rows = _dicts(rep, r, data.get("items", []), "items")
    for i, it in enumerate(rows):
        where = f"items[{i}]"
        iid = it.get("id")
        if not (_line(iid) and len(iid) <= 100 and not re.search(r"\s", iid)):
            rep.hard(r, f"{where} needs an id (one word)")
        elif iid in out:
            rep.hard(r, f"{where} repeats the id {iid!r}: an id is never reused")
        else:
            out[iid] = it
        if not _line(it.get("kind")):
            rep.hard(r, f"{where} needs a kind")
        if not _line(it.get("text")):
            rep.hard(r, f"{where} needs a one-line text")
        st = it.get("state")
        if st not in STATES:
            rep.hard(r, f"{where} state {st!r} is not one of current, proposed, retired")
        if _isstr(st):
            words, _ = _outcome_word(st)
            if words:
                rep.hard("17.3", f"{where} state is an outcome word: what was done is never part of an item")
        if "detail" in it:
            d = it["detail"]
            if not _line(d):
                rep.hard(r, f"{where} detail is not a one-line word")
            else:
                words, soft = _outcome_word(d)
                if words:
                    rep.hard(r, f"{where} detail holds an outcome word ({words[0]}): what was done is never part of an item")
                elif soft:
                    rep.note(r, f"{where} detail holds {soft[0]!r}, which reads like an outcome")
        for k in it:
            if k not in ITEM_KEYS:
                if k in OUTCOME_KEYS:
                    rep.hard(r, f"{where} has the key {k!r}: outcomes live in outcome records (17.9), never on an item")
                elif k in ("done_looks_like", "success", "success_looks_like", "looks_like") and str(lib).casefold() != "eval":
                    rep.hard("17.9", f"{where} has a `{k}` line: only EVAL says what success looks like")
                else:
                    rep.note(r, f"{where} has key {k!r}, not in the contract")
        if _isstr(it.get("text")) and re.match(r"\s*(done|success) looks like\b", it["text"], re.I) and str(lib).casefold() != "eval":
            rep.hard("17.9", f"{where} text is a `done looks like` line: only EVAL says what success looks like")
        h = it.get("sha256")
        if not _hex(h):
            rep.hard(r, f"{where} needs a 64-hex sha256")
        elif _line(it.get("kind")) and _line(it.get("text")) and isinstance(it.get("rests_on"), list):
            try:
                if h not in _item_hashes(it):
                    rep.hard(r, f"{where} sha256 does not recompute over its kind, text and the IDs it rests on")
            except (ValueError, TypeError):
                rep.hard(r, f"{where} cannot be hashed")
        ro = it.get("rests_on")
        if not isinstance(ro, list):
            rep.hard(r, f"{where} needs rests_on as a list")
        else:
            keys = set()
            for j, row in enumerate(ro):
                if not (isinstance(row, dict) and _hex(row.get("input")) and _line(row.get("id"))):
                    rep.hard(r, f"{where}.rests_on[{j}] needs {{input: 64-hex, id}}")
                else:
                    if (row["input"], row["id"]) in keys:
                        rep.note(r, f"{where}.rests_on[{j}] repeats a row")
                    keys.add((row["input"], row["id"]))
                    for k in row:
                        if k not in ("input", "id"):
                            rep.note(r, f"{where}.rests_on[{j}] has key {k!r}, not in the contract")
        if "recommended" in it or "because" in it:
            if it.get("recommended") is not True and "recommended" in it:
                rep.hard(r, f"{where} recommended must be true when present")
            if it.get("recommended") is True and not _line(it.get("because")):
                rep.hard(r, f"{where} is a recommendation and needs a one-line because")
            if it.get("recommended") is not True and "because" in it:
                rep.note(r, f"{where} has a because but is not marked recommended: true")
    return out


def _check_gaps_assumptions(data, rep):
    r = "17.3"
    gaps, seen = {}, set()
    for i, a in enumerate(_dicts(rep, r, data.get("assumptions", []), "assumptions")):
        where = f"assumptions[{i}]"
        if not (_line(a.get("id")) and a["id"] not in seen):
            rep.hard(r, f"{where} needs a unique id")
        else:
            seen.add(a["id"])
        if not _line(a.get("text")):
            rep.hard(r, f"{where} needs the assumption in one line (key `text`)")
        if not _line(a.get("stands_in_for")):
            rep.hard(r, f"{where} needs what it stands in for (key `stands_in_for`)")
        for k in a:
            if k not in ("id", "text", "stands_in_for"):
                rep.note(r, f"{where} has key {k!r}, not in the contract")
    for i, g in enumerate(_dicts(rep, r, data.get("gaps", []), "gaps")):
        where = f"gaps[{i}]"
        if not _line(g.get("id")):
            rep.hard(r, f"{where} needs an id")
        elif g["id"] in gaps:
            rep.hard(r, f"{where} repeats the id {g['id']!r}")
        else:
            gaps[g["id"]] = g
        if not _line(g.get("text")):
            rep.hard(r, f"{where} needs the gap in one line (key `text`)")
        if not _line(g.get("closes")):
            rep.hard(r, f"{where} says nothing of what would close it (`closes`): every gap says")
        fr = g.get("for")
        if not _line(fr):
            rep.hard(r, f"{where} needs `for`: a person, the hub, or a named module")
        elif not (_for_person(fr) or fr.casefold() == "hub" or TOKEN.match(fr)):
            rep.hard(r, f"{where} `for` {fr!r} is neither a person, the hub nor a module token")
        for k in g:
            if k not in ("id", "text", "closes", "for"):
                rep.note(r, f"{where} has key {k!r}, not in the contract")
    return gaps


def _for_person(fr):
    return _isstr(fr) and (fr.casefold() in ("person", "a person") or fr.casefold().startswith("person:"))


def _check_rows(data, items, gaps, built, rep):
    r = "17.3"
    # proposed
    proposed = {}
    for i, p in enumerate(_dicts(rep, r, data.get("proposed", []), "proposed")):
        where = f"proposed[{i}]"
        if not _line(p.get("id")):
            rep.note(r, f"{where} has no id (the contract names no keys for these rows: this checker reads id, item, change)")
        elif p["id"] in proposed:
            rep.hard(r, f"{where} repeats the id {p['id']!r}")
        else:
            proposed[p["id"]] = p
        if not _line(p.get("item")):
            rep.note(r, f"{where} names no item")
        elif p["item"] not in items:
            rep.note(r, f"{where} names an item that is not in items")
        if p.get("change") not in CHANGE_WORDS:
            rep.note(r, f"{where} change is not one of added, changed, retired")
        if not _line(p.get("because")):
            rep.note(r, f"{where} says no because")
        _check_cause(where, p.get("cause"), built, rep, soft=True)
    # for_a_person
    pointed = set()
    for i, row in enumerate(_dicts(rep, r, data.get("for_a_person", []), "for_a_person")):
        where = f"for_a_person[{i}]"
        kind, rid = row.get("kind"), row.get("id")
        if kind not in ("gap", "proposal", "decision") or not _line(rid):
            rep.hard(r, f"{where} must point at a gap, a proposal or a decision: {{kind, id, line}}")
        else:
            pointed.add((kind, rid))
            if kind == "gap" and rid not in gaps:
                rep.hard(r, f"{where} points at a gap that is not in gaps")
            if kind == "proposal" and rid not in proposed:
                rep.hard(r, f"{where} points at a proposal that is not in proposed")
            if kind == "decision" and rid not in items and rid not in proposed:
                rep.note(r, f"{where} points at a decision on {rid!r}, which is no item or proposal here")
            if kind == "gap" and rid in gaps and not _for_person(gaps[rid].get("for")):
                rep.note(r, f"{where} lists a gap that is not for a person")
        if not _line(row.get("line")):
            rep.hard(r, f"{where} needs its one line")
    for gid, g in gaps.items():
        if _for_person(g.get("for")) and ("gap", gid) not in pointed:
            rep.hard("17.8", f"gap {gid!r} is for a person and is not in for_a_person (section 2)")
    for pid in proposed:
        if ("proposal", pid) not in pointed:
            rep.hard("17.8", f"proposed {pid!r} is not in for_a_person (section 2)")
    # changes
    rev = data.get("revised_from")
    seen = {}
    for i, c in enumerate(_dicts(rep, r, data.get("changes", []), "changes")):
        where = f"changes[{i}]"
        cid = c.get("id")
        if not _line(cid) or cid not in items:
            rep.hard("17.5", f"{where} names no item of this document")
        if c.get("change") not in CHANGE_WORDS:
            rep.hard("17.5", f"{where} change is not one of added, changed, retired")
        _check_cause(where, c.get("cause"), built, rep)
        if _line(cid):
            if cid in seen:
                rep.note("17.5", f"{where} is a second row for {cid!r}")
            seen[cid] = c
            if any(p.get("item") == cid for p in proposed.values()):
                rep.hard("17.5", f"{where}: {cid!r} is in proposed and in changes: a proposal is not applied")
            it = items.get(cid)
            if it and c.get("change") == "retired" and it.get("state") != "retired":
                rep.hard("17.5", f"{where} says retired but the item's state is {it.get('state')!r}")
            if it and it.get("state") == "proposed":
                rep.hard("17.5", f"{where}: {cid!r} is only proposed and is printed as applied")
        if rev is None and c.get("change") in ("changed", "retired"):
            rep.hard("17.5", f"{where} changes an item but there is no revised_from to change it from")
        if rev is None and c.get("change") == "added":
            rep.note("17.5", f"{where} is an `added` row with no revised_from: the contract does not say whether a first document lists its items as added")
    # asked / answers
    asked = {}
    for i, q in enumerate(_dicts(rep, r, data.get("asked", []), "asked")):
        where = f"asked[{i}]"
        if not _line(q.get("id")):
            rep.hard(r, f"{where} needs an id")
        elif q["id"] in asked:
            rep.hard(r, f"{where} repeats the id {q['id']!r}")
        else:
            asked[q["id"]] = q
        if not _line(q.get("module")):
            rep.hard(r, f"{where} needs the module asked")
        if not _line(q.get("question")):
            rep.hard(r, f"{where} needs the question")
    answered = set()
    for i, a in enumerate(_dicts(rep, r, data.get("answers", []), "answers")):
        where = f"answers[{i}]"
        if not (_line(a.get("asked")) and a["asked"] in asked):
            rep.hard(r, f"{where} names no asked id of this document (key `asked`)")
        else:
            answered.add(a["asked"])
        if not _hex(a.get("sha256")):
            rep.hard(r, f"{where} needs the 64-hex hash of what came back")
        elif a["sha256"] not in built:
            rep.note("17.10", f"{where} hash is not among built_from: the answer's hash is part of what the document was built from")
    gap_for = {str(g.get("for")).casefold() for g in gaps.values()}
    for qid, q in asked.items():
        if qid not in answered and _line(q.get("module")) and str(q["module"]).casefold() not in gap_for:
            rep.hard("17.10", f"asked {qid!r} has no answer and no gap says that {q['module']!r} would close it")
    # read, unused, suggested_timing
    for i, x in enumerate(_dicts(rep, r, data.get("read", []), "read")):
        if x.get("kind") not in ("decision", "lesson") or not _line(x.get("ref")) or not _line(x.get("done")):
            rep.note(r, f"read[{i}] should be {{kind: decision|lesson, ref, done}} (the contract names no keys)")
    for i, x in enumerate(_dicts(rep, r, data.get("unused", []), "unused")):
        if not _line(x.get("name")) or not _line(x.get("why")):
            rep.note(r, f"unused[{i}] should be {{name, why}} (the contract names no keys)")
        if "earlier" in x and x["earlier"] is not True:
            rep.note(r, f"unused[{i}] earlier should be true")
    for i, x in enumerate(_dicts(rep, r, data.get("suggested_timing", []), "suggested_timing")):
        if x.get("label") != "suggestion":
            rep.hard(r, f"suggested_timing[{i}] is not labelled a suggestion (label: \"suggestion\")")
        if not _line(x.get("text")):
            rep.note(r, f"suggested_timing[{i}] needs a text")


def _check_cause(where, cause, built, rep, soft=False):
    """A change's cause. For a proposed row (`soft`) the contract asks for none, so every finding is a note."""
    r = "17.5"
    hard = rep.note if soft else rep.hard
    if cause is None or cause == "" or cause == {} or cause == []:
        hard(r, f"{where} names no cause" + ("" if soft else ": every change has one"))
        return
    if _isstr(cause):
        if _line(cause):
            rep.note(r, f"{where} cause is plain text: it cannot be matched to an input (a cause is {{kind, input, ref}})")
        else:
            hard(r, f"{where} names no cause")
        return
    if not isinstance(cause, dict):
        hard(r, f"{where} cause is not an object {{kind, input, ref}}")
        return
    if cause.get("kind") not in CAUSE_KINDS:
        hard(r, f"{where} cause kind is not one of {', '.join(CAUSE_KINDS)}")
    if not _hex(cause.get("input")):
        hard(r, f"{where} cause names no input by its 64-hex hash")
    elif cause["input"] not in built:
        hard(r, f"{where} cause is not among the inputs: its input is not in built_from")
    if not _line(cause.get("ref")):
        hard(r, f"{where} cause names nothing in its input (ref)")
    for k in cause:
        if k not in ("kind", "input", "ref"):
            rep.note(r, f"{where} cause has key {k!r}, not in the contract")


# ---- one document: its text -------------------------------------------------------------------------------------------

def _norm(s):
    return " ".join(str(s).replace("\\|", "|").split())


def _has(section, s):
    return _norm(s) in _norm(section)


def _has_id(section, iid):
    return re.search(r"(?<![\w.-])" + re.escape(str(iid)) + r"(?![\w.-])", section) is not None


def _headings(lines):
    """{section index: line index}, the first heading of each section's name; and the order problem if any."""
    found = {}
    for i, ln in enumerate(lines):
        m = HEADING.match(ln)
        if not m:
            continue
        title = re.sub(r"^\d+[.)]?\s+", "", m.group(1)).rstrip(":").strip().casefold()
        for k, name in enumerate(SECTIONS):
            if title == name.casefold() and k not in found:
                found[k] = i
    return found


def _text_checks(data, text, rep):
    r = "17.3"
    lines = text.split("\n")
    found = _headings(lines)
    present = [(k, found[k]) for k in sorted(found)]
    if [p[1] for p in present] != sorted(p[1] for p in present):
        rep.hard(r, "the section headings are not in the contract's order")
    content = {0: bool(data.get("for_a_person")), 1: bool(data.get("items")), 2: bool(data.get("assumptions")),
               3: bool(data.get("gaps")), 4: bool(data.get("changes") or data.get("proposed")),
               5: bool(data.get("asked") or data.get("answers")),
               6: bool(data.get("built_from") or data.get("read") or data.get("unused") or data.get("suggested_timing")
                       or data.get("revised_from")), 7: True}
    for k, name in enumerate(SECTIONS):
        if k not in found:
            if content[k]:
                rep.hard(r, f"the heading {name!r} is missing from the text")
            else:
                rep.note(r, f"the heading {name!r} is absent (its section is empty: the contract does not say whether an empty section is printed)")
    if 0 in found and 1 in found and found[0] > found[1]:
        rep.hard(r, "`Needs a person` must come before `What to do`")
    starts = sorted((found[k], k) for k in found)
    body = {}
    for n, (at, k) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        body[k] = "\n".join(lines[at + 1:end])
    first = starts[0][0] if starts else len(lines)
    head = "\n".join(lines[:first]).replace("#", " ")
    for ln in str(data.get("headline", "")).split("\n"):
        if ln.strip() and not _has(head, ln):
            rep.hard(r, "the headline is not what the text opens with")
    # section 2
    for row in data.get("for_a_person") or []:
        if isinstance(row, dict) and _isstr(row.get("line")) and 0 in body and not _has(body[0], row["line"]):
            rep.hard(r, f"for_a_person row {row.get('id')!r} is not in `Needs a person`")
    # sections 3 to 5
    items = [i for i in data.get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))]
    order = []
    for it in items:
        sec3 = body.get(1, "")
        m = re.search(r"(?<![\w.-])" + re.escape(it["id"]) + r"(?![\w.-])", sec3)
        if not m:
            if it.get("state") == "retired" and _has_id(body.get(4, ""), it["id"]):
                continue
            rep.hard(r, f"item {it['id']!r} is not in `What to do`" + (" nor in `What changed`" if it.get("state") == "retired" else ""))
            continue
        order.append(m.start())
        if _isstr(it.get("text")) and not _has(sec3, it["text"]):
            rep.note(r, f"the text of item {it['id']!r} is not in `What to do`")
        if it.get("recommended") is True and _isstr(it.get("because")):
            if not (_has(sec3, it["because"]) and re.search(r"recommend", sec3, re.I)):
                rep.hard(r, f"recommendation {it['id']!r} is not marked as one with its because")
    if order != sorted(order):
        rep.note(r, "the items of `What to do` are not in the order of `items` (items about one thing may be grouped)")
    for a in data.get("assumptions") or []:
        if isinstance(a, dict) and _isstr(a.get("id")) and 2 in body:
            if not _has_id(body[2], a["id"]):
                rep.hard(r, f"assumption {a['id']!r} is not in `Assumptions`")
            else:
                for k in ("text", "stands_in_for"):
                    if _isstr(a.get(k)) and not _has(body[2], a[k]):
                        rep.note(r, f"the {k} of assumption {a['id']!r} is not in `Assumptions`")
    for g in data.get("gaps") or []:
        if isinstance(g, dict) and _isstr(g.get("id")) and 3 in body:
            if not _has_id(body[3], g["id"]):
                rep.hard(r, f"gap {g['id']!r} is not in `Gaps`")
            else:
                if _isstr(g.get("closes")) and not _has(body[3], g["closes"]):
                    rep.hard(r, f"what would close gap {g['id']!r} is not in `Gaps`")
                if _isstr(g.get("text")) and not _has(body[3], g["text"]):
                    rep.note(r, f"the text of gap {g['id']!r} is not in `Gaps`")
    # sections 6 to 8: what the data holds, shown
    if 4 in body:
        for c in data.get("changes") or []:
            if isinstance(c, dict) and _isstr(c.get("id")) and not _has_id(body[4], c["id"]):
                rep.hard(r, f"change of {c['id']!r} is not in `What changed since the last one`")
        for p in data.get("proposed") or []:
            if isinstance(p, dict) and _isstr(p.get("id")):
                if not _has_id(body[4], p["id"]):
                    rep.hard(r, f"proposed {p['id']!r} is not in `What changed since the last one`")
                else:
                    for k in ("item", "because"):
                        if _isstr(p.get(k)) and not _has(body[4], p[k]):
                            rep.note(r, f"the {k} of proposed {p['id']!r} is not in `What changed since the last one`")
    if 5 in body:
        for q in data.get("asked") or []:
            if isinstance(q, dict) and _isstr(q.get("id")) and not _has_id(body[5], q["id"]):
                rep.hard(r, f"asked {q['id']!r} is not in `Asked of other modules`")
            elif isinstance(q, dict):
                for k in ("question", "module"):
                    if _isstr(q.get(k)) and not _has(body[5], q[k]):
                        rep.note(r, f"the {k} of asked {q.get('id')!r} is not in `Asked of other modules`")
    if 6 in body:
        for key, label, why in (("read", "ref", "done"), ("unused", "name", "why")):
            for x in data.get(key) or []:
                if isinstance(x, dict):
                    for k in (label, why):
                        if _isstr(x.get(k)) and not _has(body[6], x[k]):
                            rep.note(r, f"{key} row {x.get(label)!r} ({k}) is not in `What it was built from`")
        for row in data.get("suggested_timing") or []:
            if isinstance(row, dict) and _isstr(row.get("text")):
                if not _has(body[6], row["text"]):
                    rep.note(r, "a suggested timing is not in `What it was built from`")
                elif not re.search(r"suggest", body[6], re.I):
                    rep.hard(r, "suggested timing is printed without being called a suggestion")
    # no hash above section 8
    cut = found.get(6, found.get(7, len(lines)))
    above8 = "\n".join(lines[:cut])
    known = {h.lower() for h in _scan_hashes(data)}
    if _hex(data.get("sha256")):
        known.add(data["sha256"])
    for m in re.finditer(r"(?<![0-9A-Fa-f])[0-9a-fA-F]{7,}(?![0-9A-Fa-f])", above8):
        tok = m.group(0).lower()
        if len(tok) >= 32 or any(h.startswith(tok) for h in known):
            rep.hard(r, "a hash or hash prefix is printed above `What it was built from`")
            break
    # proposed things are shown as proposed, never as applied
    watch = {p["id"] for p in data.get("proposed") or [] if isinstance(p, dict) and _isstr(p.get("id"))}
    watch |= {i["id"] for i in items if i.get("state") == "proposed"}
    for k in (1, 2, 3, 4, 5):
        sec = body.get(k)
        if not sec:
            continue
        sl = sec.split("\n")
        for n, ln in enumerate(sl):
            for pid in watch:
                if not _has_id(ln, pid):
                    continue
                if not (MARKER.search(ln) or _context_marker(sl, n)):
                    rep.hard(r, f"{pid!r} is proposed but is not marked as proposed where it is printed")
                elif APPLIED.search(re.sub(r"not (?:yet )?applied", "", ln, flags=re.I)):
                    rep.hard(r, f"{pid!r} is proposed but its line reads as applied")
    # two screens
    stop = found.get(4, found.get(5, found.get(6, len(lines))))
    shown = lines[:stop]
    while shown and not shown[-1].strip():
        shown.pop()
    used = sum(max(1, math.ceil(len(x) / SCREEN_WIDTH)) for x in shown)
    if used > 2 * SCREEN_LINES:
        rep.hard(r, f"sections 1 to 5 take {used} screen lines: more than two screens of {SCREEN_LINES} lines of {SCREEN_WIDTH} characters")
    # the text changed by hand
    if "text_sha256" in data and _hex(data.get("text_sha256")):
        if data["text_sha256"] not in (_sha(text.rstrip().encode("utf-8")), _sha(text.encode("utf-8"))):
            rep.hard(r, "the text was changed by hand: it does not match text_sha256")
    elif "text_sha256" not in data:
        rep.note(r, "the data has no text_sha256: whether the text was changed by hand cannot be told without re-rendering it")
    _leaks(text, "the text", rep)


def _context_marker(sl, n):
    """A marker in the nearest heading above, or in the header row of the table the line sits in."""
    if sl[n].lstrip().startswith("|"):
        a = n
        while a > 0 and sl[a - 1].lstrip().startswith("|"):
            a -= 1
        if MARKER.search(sl[a]):
            return True
    for a in range(n - 1, -1, -1):
        if HEADING.match(sl[a]):
            return bool(MARKER.search(sl[a]))
    return False


def check_text(data, text):
    """What the text above the block must show of the data. Problems only."""
    rep = _Rep()
    if not isinstance(data, dict):
        return ["17.3 there is no data to check the text against"]
    try:
        _text_checks(data, text, rep)
    except Exception as e:  # a hostile shape must not raise
        rep.hard("17.3", "the text could not be checked: " + e.__class__.__name__)
    return rep.out()[0]


# ---- what must not appear ---------------------------------------------------------------------------------------------

def _machine_names():
    names = set()
    for k in ("USER", "LOGNAME", "USERNAME"):
        v = os.environ.get(k)
        if v:
            names.add(v)
    try:
        names.add(os.uname().nodename)
    except (AttributeError, OSError):
        pass
    return {n for n in names if len(n) >= 4 and n.casefold() not in NAME_STOPLIST}


def _leaks(text, where, rep, carried=None):
    """An absolute path, the name of this machine or account. `carried` holds the text of the inputs, when known."""
    r = "17.8"
    for pat in PATH_HARD:
        m = pat.search(text)
        if m:
            if carried is not None and any(m.group(0) in c for c in carried):
                rep.note(r, f"{where} shows a path that an input holds: a quotation cannot be told from a leak")
            else:
                rep.hard(r, f"{where} holds an absolute path ({m.group(0)[:30]!r})")
            break
    else:
        if PATH_SOFT.search(text):
            rep.note(r, f"{where} holds something shaped like a path: only a known root, a drive or `~/` is told for sure")
    for n in _machine_names():
        if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", text, re.I):
            rep.hard(r, f"{where} names the machine or the account this checker runs on")


def _clock_check(data, text, rep, raw_inputs):
    """A clock time the module read for itself. Cannot be told from a time inside a handed-in line, except when the
    inputs are at hand."""
    r = "17.8"
    made = data.get("made_at")
    allowed = {made, _compact(made)} if made else set()
    exempt_keys = ("built_from", "revised_from", "unused")
    carried = lambda p: any(p.startswith(k) for k in exempt_keys)
    seen = []
    for p, s in _strings(data):
        if p == "made_at" or carried(p):
            continue
        for m in CLOCK.finditer(s):
            if m.group(0) not in allowed and not (made and m.group(0) in made):
                seen.append((p, m.group(0)))
    if text:
        for m in CLOCK.finditer(text):
            if m.group(0) not in allowed and not (made and m.group(0) in made):
                if not any(m.group(0) == t for _, t in seen):
                    seen.append(("the text", m.group(0)))
    for p, t in seen:
        if raw_inputs is None:
            rep.note(r, f"{p} holds the time {t!r}: it is allowed only inside a handed-in record or line, which the file alone cannot show")
        elif not any(t in raw for raw in raw_inputs):
            rep.hard(r, f"{p} holds the time {t!r}, which is not made_at and is in no input: a time the module read for itself")


def _name_check(path, data, rep):
    base = os.path.basename(path)
    m = FILE_NAME.match(base)
    if not m:
        return
    r = "17.6"
    lib = data.get("library")
    if _isstr(lib) and m.group(1).casefold() != lib.casefold():
        rep.hard(r, f"the file name's token {m.group(1)!r} is not the library {lib!r}")
    made = data.get("made_at")
    if made is None:
        rep.hard(r, "the file is named for a time but made_at is null")
    elif _compact(made) != m.group(2):
        rep.hard(r, f"the file name's time {m.group(2)} is not made_at {made!r}")


# ---- check_file ------------------------------------------------------------------------------------------------------

def _file_checks(path, raw_inputs=None):
    rep = _Rep()
    data, above, problems, bare = _open_doc(path)
    rep.p.update(problems)
    if data is None:
        return rep, None, above
    _check_shape(data, rep)
    if bare:
        rep.note("17.3", "only the data block was given: the text cannot be checked")
    else:
        _text_checks(data, above, rep)
    _name_check(path, data, rep)
    strings = _strings(data)
    for p, s in strings:
        if p.endswith("name") and (p.startswith("built_from") or p.startswith("unused") or p.startswith("revised_from")):
            continue
        _leaks(s, p or "the data", rep, raw_inputs)
    _clock_check(data, above, rep, raw_inputs)
    return rep, data, above


def check_file(path):
    """17.8 from the file alone. Returns (problems, notes), sorted lists of lines."""
    try:
        rep = _file_checks(path)[0]
    except Exception as e:  # never raises
        return [f"UNREADABLE the file could not be checked: {e.__class__.__name__}"], []
    return rep.out()


# ---- inputs -----------------------------------------------------------------------------------------------------------

class _Input:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(os.path.normpath(path))
        self.kind = "unusable"
        self.reason = None
        self.hashes = set()
        self.ids = set()
        self.doc = None
        self.records = []
        self.lines = []
        self.raw = ""
        self.members = None
        self.missing = False


def _load_records(path, text):
    """A JSON or TOML family record, or None."""
    try:
        if path.endswith(".toml"):
            if tomllib is None:
                return None
            rec = tomllib.loads(text)
        else:
            if not text.lstrip().startswith("{"):
                return None
            rec = _parse(text, floats=True)
    except Exception:
        return None
    return rec if isinstance(rec, dict) and _isstr(rec.get("schema")) else None


def _load_input(path):
    inp = _Input(path)
    if os.path.isdir(path):
        recs, listing = [], []
        for base, dirs, files in os.walk(path):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(base, f)
                text, err = _read_text(full, MAX_RECORD_BYTES)
                if err:
                    continue
                rec = _load_records(full, text)
                if rec is not None:
                    recs.append(rec)
                    listing.append([os.path.relpath(full, path).replace(os.sep, "/"), _sha(text.encode("utf-8"))])
        inp.kind, inp.records, inp.members = "folder", recs, len(recs)
        inp.hashes = {_sha(canonical(sorted(listing)))}
        inp.ids = {r["id"] for r in recs if _isstr(r.get("id"))}
        return inp
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        inp.missing = True
        inp.reason = "does not exist or cannot be read"
        return inp
    if len(raw) > MAX_BYTES:
        inp.reason = "too large"
        return inp
    inp.hashes = {_sha(raw)}
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        inp.reason = "not text"
        return inp
    if "\x00" in text:
        inp.reason = "not text"
        return inp
    inp.raw = text
    doc, _above, problems = read_document(path) if not text.lstrip().startswith("{") else (None, "", ["x"])
    if doc is not None and not problems and doc.get("schema") == SCHEMA:
        try:
            inp.hashes.add(data_hash(doc))
        except ValueError:
            pass
        inp.kind, inp.doc = "phase-document", doc
        for key in ("items", "gaps", "assumptions", "asked"):
            inp.ids |= {x["id"] for x in doc.get(key) or [] if isinstance(x, dict) and _isstr(x.get("id"))}
        return inp
    rec = _load_records(path, text)
    if rec is not None:
        try:
            inp.hashes.add(_sha(canonical(rec)))
        except ValueError:
            pass
        if rec.get("schema") == CATALOGUE_SCHEMA:
            inp.kind = "catalogue"
            inp.ids = {x["id"] for x in rec.get("items") or [] if isinstance(x, dict) and _isstr(x.get("id"))}
        else:
            inp.kind, inp.records = "family-record", [rec]
            inp.ids = {rec["id"]} if _isstr(rec.get("id")) else set()
        return inp
    inp.kind = "text"
    inp.lines = text.splitlines()
    return inp


def _recs(inp, schema):
    return [r for r in inp.records if r.get("schema") == schema]


def _about(rec):
    a = rec.get("about")
    return a if isinstance(a, dict) else {}


def _person_accepts(inputs, item_id):
    out = []
    for inp in inputs:
        for d in _recs(inp, "phase-decision/1"):
            if _about(d).get("id") == item_id and d.get("decision") == "accept" and _principal(d.get("by")) == "person":
                out.append(d)
    return out


def _norm_item(it):
    d = {k: v for k, v in it.items() if k != "rests_on"}
    d["rests_on"] = sorted(str(i) for i in _ids_of(it))
    return json.dumps(d, sort_keys=True, default=str)


def check_with_inputs(path, input_paths):
    """17.8 given the inputs. Includes everything check_file says. Returns (problems, notes)."""
    try:
        inputs = [_load_input(p) for p in input_paths]
        raws = [i.raw for i in inputs]
        for i in inputs:
            for r in i.records:
                raws.append(json.dumps(r, ensure_ascii=False, default=str))
        rep, data, _ = _file_checks(path, raws)
        for inp in inputs:
            if inp.missing:
                rep.p.add(f"UNREADABLE the input {inp.name!r} does not exist or cannot be read")
        if data is not None:
            _with_inputs(data, inputs, rep)
        return rep.out()
    except Exception as e:  # never raises
        return [f"UNREADABLE the file could not be checked against its inputs: {e.__class__.__name__}"], []


def _with_inputs(data, inputs, rep):
    r = "17.8"
    inputs = [i for i in inputs if not i.missing]
    built = [b for b in data.get("built_from") or [] if isinstance(b, dict)]
    by_hash = {}
    for inp in inputs:
        for h in inp.hashes:
            by_hash.setdefault(h, inp)
    matched = set()
    for b in built:
        inp = by_hash.get(b.get("sha256"))
        if inp is None and KIND_ALIASES.get(b.get("kind")) == "folder":
            inp = next((i for i in inputs if i.kind == "folder" and i.name == b.get("name")), None)
            if inp is not None:
                rep.note(r, f"the hash of folder {b.get('name')!r} cannot be matched: the contract does not say what a folder's hash covers")
                by_hash.setdefault(b.get("sha256"), inp)
        if inp is None:
            rep.hard(r, f"built_from {b.get('name')!r} has a hash that matches no input")
            continue
        matched.add(id(inp))
        if b.get("name") != inp.name:
            rep.note(r, f"built_from names {b.get('name')!r} but the input is {inp.name!r}")
        want = KIND_ALIASES.get(b.get("kind"))
        if want and want != inp.kind and not (want == "answer" and inp.kind in ("text", "family-record", "phase-document")):
            rep.note(r, f"built_from {b.get('name')!r} is called {b.get('kind')!r} but reads as {inp.kind!r} here")
        if inp.kind == "folder" and _isint(b.get("members")) and b["members"] != inp.members:
            rep.note(r, f"built_from {b.get('name')!r} counts {b['members']} members, {inp.members} were read (the contract does not say what a member is)")
    unused_names = {u.get("name") for u in data.get("unused") or [] if isinstance(u, dict)}
    for inp in inputs:
        if id(inp) not in matched:
            rep.hard(r, f"the input {inp.name!r} is not in built_from: one row per input")
        if inp.kind == "unusable" and inp.name not in unused_names:
            rep.hard("17.4", f"the input {inp.name!r} cannot be used ({inp.reason}) and is not listed under unused")
    lib = data.get("library")
    # the earlier document
    docs = [i for i in inputs if i.kind == "phase-document" and str(i.doc.get("library")).casefold() == str(lib).casefold()
            and _isstr(i.doc.get("made_at")) and (not data.get("made_at") or i.doc["made_at"] < data["made_at"])]
    rev = data.get("revised_from")
    earlier = None
    if isinstance(rev, dict):
        cand = by_hash.get(rev.get("sha256"))
        if cand is None or cand.kind != "phase-document":
            rep.hard("17.4", "revised_from is not a phase document among the inputs")
        else:
            earlier = cand.doc
            if str(earlier.get("library")).casefold() != str(lib).casefold():
                rep.hard("17.4", "revised_from is not an earlier document of this same module")
            if rev.get("name") != cand.name:
                rep.note("17.3", f"revised_from names {rev.get('name')!r} but the input is {cand.name!r}")
            newest = max((d.doc["made_at"] for d in docs), default=None)
            if newest and isinstance(earlier.get("made_at"), str) and earlier["made_at"] < newest:
                rep.hard("17.4", "revised_from is not the newest earlier document of this module among the inputs (by made_at)")
            for d in docs:
                if d is not cand and d.name not in unused_names:
                    rep.note("17.4", f"the older document {d.name!r} should be marked `earlier` under unused")
    elif docs:
        rep.hard("17.4", "an earlier document of this same module is among the inputs but revised_from is null")
    new_items = {i["id"]: i for i in data.get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))}
    old_items = {i["id"]: i for i in (earlier or {}).get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))}
    old_rows = {(x.get("input"), x.get("id")) for i in old_items.values() for x in (i.get("rests_on") or []) if isinstance(x, dict)}
    # rests_on
    for iid, it in new_items.items():
        for x in it.get("rests_on") or []:
            if not isinstance(x, dict):
                continue
            inp = by_hash.get(x.get("input"))
            if inp is not None:
                if x.get("id") not in inp.ids:
                    rep.hard(r, f"item {iid!r} rests on {x.get('id')!r}, which its input {inp.name!r} does not hold")
            elif (x.get("input"), x.get("id")) not in old_rows:
                rep.hard(r, f"item {iid!r} rests on {x.get('id')!r} of an input never handed in (and not carried from revised_from)")
    # changes: exactly the difference
    rows = {}
    for c in data.get("changes") or []:
        if isinstance(c, dict) and _isstr(c.get("id")):
            rows.setdefault(c["id"], c)
    proposed_items = {p.get("item") for p in data.get("proposed") or [] if isinstance(p, dict)}
    expected = {}
    if isinstance(rev, dict) and earlier is not None:
        for iid, it in new_items.items():
            old = old_items.get(iid)
            if old is None:
                if it.get("state") == "proposed":
                    if iid not in proposed_items:
                        rep.hard("17.5", f"the new item {iid!r} is proposed and is not in proposed")
                else:
                    expected[iid] = "added"
            elif _norm_item(old) != _norm_item(it):
                if it.get("state") == "proposed":
                    if iid not in proposed_items:
                        rep.hard("17.5", f"item {iid!r} changed into a proposal and is not in proposed")
                elif it.get("state") == "retired" and old.get("state") != "retired":
                    expected[iid] = "retired"
                else:
                    expected[iid] = "changed"
                    if old.get("state") == "retired":
                        rep.hard("17.4", f"item {iid!r} was retired and is back: an id is never reused")
        for iid in old_items:
            if iid not in new_items:
                rep.hard("17.5", f"item {iid!r} of revised_from is gone: items are retired, never dropped")
        for iid, word in sorted(expected.items()):
            if iid not in rows:
                rep.hard("17.5", f"{iid!r} differs from revised_from ({word}) and has no row in changes (carry-forward: an item no input touches keeps its sha256)")
            elif rows[iid].get("change") != word:
                (rep.hard if word == "added" or rows[iid].get("change") == "added" else rep.note)(
                    "17.5", f"the row for {iid!r} says {rows[iid].get('change')!r}, the difference is {word!r}")
        for iid in rows:
            if iid not in expected and iid in new_items:
                rep.hard("17.5", f"the row for {iid!r} in changes is not a real difference from revised_from")
    for pr in data.get("proposed") or []:
        cause = pr.get("cause") if isinstance(pr, dict) else None
        if isinstance(cause, dict):
            inp = by_hash.get(cause.get("input"))
            if inp is None:
                rep.note("17.5", f"the cause of proposed {pr.get('id')!r} is not among the inputs")
            elif cause.get("kind") in ("lesson", "upstream-item") and cause.get("ref") not in inp.ids:
                rep.note("17.5", f"the cause of proposed {pr.get('id')!r} names {cause.get('ref')!r}, which {inp.name!r} does not hold")
            elif cause.get("kind") not in ("lesson", "upstream-item", "decision", "taken-proposal", "owner-line"):
                rep.note("17.5", f"the cause of proposed {pr.get('id')!r} has an unknown kind")
    # causes
    for iid, c in rows.items():
        cause = c.get("cause")
        if isinstance(cause, dict) and iid in new_items:
            _cause_with_inputs(iid, c, cause, new_items[iid], old_items.get(iid), by_hash, inputs, rep)
    # decisions of the inputs
    for inp in inputs:
        for d in _recs(inp, "phase-decision/1"):
            ab = _about(d)
            if _principal(d.get("by")) in ("model", "persona") and inp.name not in unused_names:
                rep.note("17.4", f"a decision by {d.get('by')!r} counts for nothing and should be listed under unused ({inp.name!r})")
            if ab.get("library") == lib and ab.get("id") in new_items and _principal(d.get("by")) == "person":
                if not any(isinstance(x, dict) and x.get("ref") == ab.get("id") for x in data.get("read") or []):
                    rep.note("17.4", f"the decision about {ab.get('id')!r} in {inp.name!r} is not under read")
                sha_now = {new_items[ab["id"]].get("sha256"), (old_items.get(ab["id"]) or {}).get("sha256")}
                if ab.get("sha256") not in sha_now:
                    rep.note("17.4", f"the decision about {ab.get('id')!r} names an item hash this document does not hold: it is stale")
    for a in data.get("answers") or []:
        if isinstance(a, dict) and _hex(a.get("sha256")) and a["sha256"] not in by_hash:
            rep.note("17.10", "an answer's hash matches no input: it may have been asked directly")


def _cause_with_inputs(iid, row, cause, item, old, by_hash, inputs, rep):
    r = "17.5"
    inp = by_hash.get(cause.get("input"))
    kind, ref, change = cause.get("kind"), cause.get("ref"), row.get("change")
    if inp is None:
        rep.hard(r, f"the cause of {iid!r} is not among the inputs")
        return
    if kind == "upstream-item":
        holds = ref in inp.ids
        if change == "retired":
            if holds:
                rep.hard(r, f"{iid!r} is retired because its input no longer holds {ref!r}, but {inp.name!r} still does")
            elif ref not in set(_ids_of(old or item)):
                rep.hard(r, f"{iid!r} is retired for {ref!r}, which it did not rest on: no reason to retire")
        else:
            if not holds:
                rep.hard(r, f"the cause of {iid!r} names {ref!r}, which {inp.name!r} does not hold")
            elif ref not in set(_ids_of(item)):
                rep.note(r, f"the cause of {iid!r} is {ref!r}, which the item does not rest on")
    elif kind == "decision":
        ds = [d for d in _recs(inp, "phase-decision/1") if _about(d).get("id") == ref]
        if not ds:
            rep.hard(r, f"the cause of {iid!r} is a decision about {ref!r}, which {inp.name!r} does not hold")
        else:
            good = [d for d in ds if d.get("decision") == "accept" and _principal(d.get("by")) == "person"]
            if not good:
                if any(_principal(d.get("by")) != "person" for d in ds):
                    rep.hard(r, f"{iid!r} follows a decision that is not a person's: a model's decision changed nothing")
                else:
                    rep.hard(r, f"{iid!r} follows a decision that rejects: a rejection changes nothing")
            if ref != iid:
                rep.hard(r, f"the decision cited for {iid!r} is about {ref!r}")
            elif good and _about(good[0]).get("sha256") not in {item.get("sha256"), (old or {}).get("sha256")}:
                rep.note(r, f"the decision cited for {iid!r} names an item hash that is neither the old nor the new one")
    elif kind == "taken-proposal":
        ps = [p for p in _recs(inp, "phase-proposal/1") if isinstance(p.get("becomes"), dict) and p["becomes"].get("id") == ref]
        if not ps:
            rep.hard(r, f"the cause of {iid!r} is a proposal for {ref!r}, which {inp.name!r} does not hold")
        elif not any(_principal(p.get("taken_by")) == "person" for p in ps):
            rep.hard(r, f"{iid!r} follows a proposal that no person took: it stays proposed")
        if ref != iid:
            rep.hard(r, f"the proposal cited for {iid!r} is for {ref!r}")
        if change == "retired":
            rep.hard(r, f"a taken proposal makes an item: it is no reason to retire {iid!r}")
    elif kind == "lesson":
        if ref not in inp.ids:
            rep.hard(r, f"the lesson {ref!r} cited for {iid!r} is not in {inp.name!r}")
        if not _person_accepts(inputs, iid):
            rep.hard(r, f"{iid!r} changed on a lesson with no `person:` decision among the inputs: a judgement is only proposed")
    elif kind == "owner-line":
        if inp.kind != "text" or str(ref).strip() not in {x.strip() for x in inp.lines}:
            rep.hard(r, f"the cause of {iid!r} is a line that {inp.name!r} does not hold")
        taken = [p for i2 in inputs for p in _recs(i2, "phase-proposal/1")
                 if _isstr((p.get("source") or {}).get("text")) and p["source"]["text"].strip() == str(ref).strip()
                 and _principal(p.get("taken_by")) == "person"]
        if not taken:
            rep.hard("17.4", f"{iid!r} comes from a line of text with no proposal a person took")
        if change == "retired":
            rep.hard(r, f"a line of text is no reason to retire {iid!r}")


# ---- records ----------------------------------------------------------------------------------------------------------

def _record_text(path, rep):
    text, err = _read_text(path, MAX_RECORD_BYTES)
    if err:
        rep.p.add(f"UNREADABLE the file cannot be read: {err}")
        return None
    try:
        if path.endswith(".toml"):
            if tomllib is None:
                rep.p.add("UNREADABLE TOML needs Python 3.11 or later")
                return None
            rec = tomllib.loads(text)
        else:
            rec = _parse(text, floats=True)
    except (ValueError, RecursionError) as e:
        rep.hard("17.4", "the record is not readable: " + _short(e))
        return None
    if not isinstance(rec, dict):
        rep.hard("17.4", "the record is not an object")
        return None
    if _depth(rec) > MAX_DEPTH:
        rep.hard("17.4", "the record is nested too deeply")
        return None
    return rec


def _item_ref(rep, rule, ref, where, nullable=False):
    if ref is None and nullable:
        return
    if not isinstance(ref, dict):
        rep.hard(rule, f"{where} must name the library, the item's id and its sha256")
        return
    if not (_isstr(ref.get("library")) and TOKEN.match(ref.get("library", ""))):
        rep.hard(rule, f"{where} needs the library token")
    if not _line(ref.get("id")):
        rep.hard(rule, f"{where} needs the item's id")
    if not _hex(ref.get("sha256")):
        rep.hard(rule, f"{where} needs the item's own 64-hex sha256")
    for k in ref:
        if k not in ("library", "id", "sha256"):
            rep.note(rule, f"{where} has key {k!r}, not in the contract")


def _by_when(rep, rule, rec, person_only=False):
    p = _principal(rec.get("by"))
    if not _isstr(rec.get("by")) or not rec.get("by").strip():
        rep.hard(rule, "`by` is missing")
    elif p is None:
        if person_only:
            rep.hard(rule, "`by` is not a principal (`person:`, `model:` or `persona:`)")
        else:
            rep.note(rule, "`by` is not written as a principal (`person:`, `model:` or `persona:`)")
    if not _when(rec.get("made_at")):
        rep.hard(rule, "made_at is not UTC YYYY-MM-DDTHH:MM:SSZ")
    return p


def _evidence(rep, value):
    r = "17.9"
    if not isinstance(value, list):
        rep.hard(r, "evidence is not a list")
        return
    for i, e in enumerate(value):
        vals = []
        if _isstr(e):
            vals = [e]
        elif isinstance(e, dict):
            vals = [v for v in e.values()]
            for k in e:
                if k not in ("sha256", "hash", "locator", "name"):
                    rep.hard(r, f"evidence[{i}] has key {k!r}: only hashes and locators")
        else:
            rep.hard(r, f"evidence[{i}] is neither a hash nor a locator")
            continue
        for v in vals:
            if not _isstr(v) or not v.strip():
                rep.hard(r, f"evidence[{i}] holds something that is not a hash or a locator")
            elif re.search(r"\s", v):
                rep.hard(r, f"evidence[{i}] holds prose (white space): evidence is hashes and locators only (this checker reads a single token of at most 300 characters as a locator)")
            elif len(v) > 300:
                rep.hard(r, f"evidence[{i}] is longer than a locator (300 characters)")
            elif re.match(r"[0-9a-f]{40,}", v) and not HEX64.match(v):
                rep.hard(r, f"evidence[{i}] reads as a hash but is not 64 lower-case hex digits")


def _check_outcome(rec, rep):
    r = "17.9"
    _item_ref(rep, r, rec.get("item"), "item")
    if not _hex(rec.get("document")):
        rep.hard(r, "document must be the 64-hex data hash of the document acted on")
    res = rec.get("result")
    if res not in RESULTS:
        rep.hard(r, f"result {res!r} is not one of {', '.join(RESULTS)}")
    if res in ("done-differently", "partly"):
        if not _line(rec.get("what")):
            rep.hard(r, f"`what` is required, in one line, for {res}")
    elif "what" in rec and not _line(rec.get("what")):
        rep.hard(r, "`what` is not one line")
    vals = rec.get("values")
    if not isinstance(vals, list):
        rep.hard(r, "values is not a list of {measure, value, unit, how}")
    else:
        seen = set()
        for i, v in enumerate(vals):
            where = f"values[{i}]"
            if not isinstance(v, dict):
                rep.hard(r, f"{where} is not an object")
                continue
            if not _line(v.get("measure")):
                rep.hard(r, f"{where} needs a measure")
            elif v["measure"] in seen:
                rep.note(r, f"{where} repeats the measure {v['measure']!r}: a value is written once")
            else:
                seen.add(v["measure"])
            val = v.get("value")
            if not (_isint(val) or isinstance(val, float) or (_isstr(val) and val.strip())):
                rep.hard(r, f"{where} needs a value")
            for k in ("unit", "how"):
                if not _isstr(v.get(k)):
                    rep.hard(r, f"{where} needs `{k}` (a string, possibly empty)")
            for k in v:
                if k not in ("measure", "value", "unit", "how"):
                    rep.note(r, f"{where} has key {k!r}, not in the contract")
    _evidence(rep, rec.get("evidence"))
    _by_when(rep, r, rec)
    _only(rec, ("schema", "item", "document", "result", "what", "values", "evidence", "by", "made_at"), rep, r)


def _check_issue(rec, rep):
    r = "17.9"
    _item_ref(rep, r, rec.get("item"), "item", nullable=True)
    if not (_isstr(rec.get("phase")) and TOKEN.match(rec.get("phase", ""))):
        rep.hard(r, "phase must be the module's token")
    if rec.get("kind") not in ISSUE_KINDS:
        rep.hard(r, f"kind {rec.get('kind')!r} is not one of {', '.join(ISSUE_KINDS)}")
    if not _line(rec.get("what")):
        rep.hard(r, "`what` is required, in one line")
    elif len(rec["what"]) > 500:
        rep.note(r, "`what` is long for a note made on the spot with no analysis")
    _by_when(rep, r, rec)
    _only(rec, ("schema", "item", "phase", "kind", "what", "by", "made_at"), rep, r)


def _check_proposal(rec, rep):
    r = "17.4"
    src = rec.get("source")
    if not isinstance(src, dict):
        rep.hard(r, "source must give the file's name and the line's own text")
    else:
        if not _nofolder(src.get("name")):
            rep.hard(r, "source needs the file's name with no folder path")
        if not _line(src.get("text")):
            rep.hard(r, "source needs the line's own text (key `text`)")
        if "sha256" in src and not _hex(src["sha256"]):
            rep.hard(r, "source sha256 (a hint) is not 64 lower-case hex digits")
        if "line" in src and not (_isint(src["line"]) and src["line"] >= 1):
            rep.hard(r, "source line (a hint) is not a line number")
        for k in src:
            if k not in ("name", "text", "sha256", "line"):
                rep.note(r, f"source has key {k!r}, not in the contract")
    bec = rec.get("becomes")
    if not (isinstance(bec, dict) and bec):
        rep.hard(r, "becomes must be the item it would become, in the library's schema")
    elif not _line(bec.get("id")):
        rep.note(r, "becomes has no id: a cause can only name a taken proposal by the id of the item it makes")
    if not _isstr(rec.get("by")) or _principal(rec.get("by")) is None:
        rep.hard(r, "`by` must be a principal: `person:`, `model:` or `persona:`")
    if "taken_by" not in rec:
        rep.hard(r, "taken_by is missing (a person, or null)")
    else:
        tb = rec["taken_by"]
        if tb is not None and not _isstr(tb):
            rep.hard(r, "taken_by is neither null nor a principal")
        elif _isstr(tb) and _principal(tb) != "person":
            rep.note(r, "taken_by is not a `person:`: it counts for nothing and the item stays proposed")
    _only(rec, ("schema", "source", "becomes", "by", "taken_by"), rep, r)


def _check_decision(rec, rep):
    r = "17.4"
    _item_ref(rep, r, rec.get("about"), "about")
    dec = rec.get("decision")
    if dec not in DECISIONS:
        rep.hard(r, "decision must be accept or reject")
    if "reason" in rec and not (rec["reason"] is None or _line(rec["reason"])):
        rep.hard(r, "reason is not one line")
    if dec == "reject" and not _line(rec.get("reason")):
        rep.hard(r, "a reason, in one line, is required for reject")
    p = _by_when(rep, r, rec, person_only=True)
    if p in ("model", "persona"):
        rep.note(r, f"the decision is by a {p}: it counts for nothing and is listed under unused")
    _only(rec, ("schema", "about", "decision", "reason", "by", "made_at"), rep, r)


def _only(rec, keys, rep, rule):
    for k in keys:
        if k not in rec and not (k in ("what", "reason")):
            rep.hard(rule, f"required key {k!r} is missing")
    for k in rec:
        if k not in keys:
            rep.note(rule, f"key {k!r} is not in the contract's table")


def check_record(path):
    """Form only: phase-outcome/1, phase-issue/1, phase-proposal/1, phase-decision/1 (17.4, 17.9)."""
    rep = _Rep()
    try:
        rec = _record_text(path, rep)
        if rec is not None:
            sch = rec.get("schema")
            fn = {"phase-outcome/1": _check_outcome, "phase-issue/1": _check_issue, "phase-proposal/1": _check_proposal,
                  "phase-decision/1": _check_decision}.get(sch)
            if fn is None:
                rep.hard("17.4", f"schema {sch!r} is not one of {', '.join(RECORD_SCHEMAS)}")
            else:
                fn(rec, rep)
                for p, s in _strings(rec):
                    _leaks(s, p, rep)
    except Exception as e:  # never raises
        return [f"UNREADABLE the record could not be checked: {e.__class__.__name__}"], []
    return rep.out()


# ---- the command line -------------------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m hublib.lint", description="Check a phase document or record "
                                     "against part 17 of the family contract.")
    parser.add_argument("file", metavar="FILE")
    parser.add_argument("inputs", nargs="*", metavar="INPUT")
    parser.add_argument("--json", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    kind = _kind_of(args.file)
    if kind == "record":
        problems, notes = check_record(args.file)
    elif args.inputs:
        problems, notes = check_with_inputs(args.file, args.inputs)
    else:
        problems, notes = check_file(args.file)
    code = 2 if any(p.startswith("UNREADABLE") for p in problems) else (1 if problems else (3 if notes else 0))
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems, "notes": notes}, sort_keys=True, indent=1))
    else:
        for p in problems:
            print("problem: " + p)
        for n in notes:
            print("note: " + n)
        print(f"{len(problems)} problems, {len(notes)} notes")
    return code


def _kind_of(path):
    text, err = _read_text(path, MAX_BYTES)
    if err or text is None:
        return "document"
    rec = _load_records(path, text)
    if rec is not None and rec.get("schema") != SCHEMA:
        return "record"
    return "document"


if __name__ == "__main__":
    sys.exit(main())

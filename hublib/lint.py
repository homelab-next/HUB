"""The independent checker of phase documents and their records (family contract, part 17).

Written from docs/contract-17.md alone. It imports the standard library only and shares no code with any library it
checks: the canonical JSON, the hashes, the reading of fenced blocks, the classification of inputs and every rule are
stated here. The oracle every phase module is tested against.

    read_document(path)               -> (data, text_above_block, problems)
    canonical(obj) / data_hash(data) / item_hash(item)
    check_text(data, text)            -> problems   (the text the data must show)
    check_file(path, registry=None)                -> (problems, notes)   17.8 "from the file alone"
    check_with_inputs(path, inputs, registry=None) -> (problems, notes)   17.8 "given the inputs" (includes check_file)
    check_record(path, registry=None)              -> (problems, notes)   the four records of 17.4 and 17.9
    python3 -m hublib.lint FILE [INPUT...] [--registry FILE] [--json]

`registry` is a path to a registry file (hublib/data/registry.toml), or its table already read: it is read as DATA, and
without it the shape of an ID, a module token and a record schema are not checked (a note says so).

A problem is a break of something the contract says plainly. A note is a point that cannot be told from the file, a text
changed by hand, a document of more than two screens, or a record that counts for nothing: nothing a person must fix.
Every line starts with the part-17 section it concerns (`17.3`), notes with `NOTE` first. Exit: 0 clean, 1 a problem,
3 only notes, 2 a file or an input that cannot be read. Nothing here reads a clock, a network or a process.
"""
import argparse
import datetime
import getpass
import hashlib
import json
import math
import os
import re
import sys
import unicodedata

try:
    import tomllib
except ImportError:  # before Python 3.11
    tomllib = None

# ---- the contract's words, stated again ------------------------------------------------------------------------------

LABEL = "json phase-document/1"
SCHEMA = "phase-document/1"
CATALOGUE_SCHEMA = "library-catalogue/1"
ANSWER_SCHEMA = "library-answer/1"
SHARED_SCHEMAS = (ANSWER_SCHEMA, CATALOGUE_SCHEMA, "library-describe/1")
OUTCOME, ISSUE, PROPOSAL, DECISION = "phase-outcome/1", "phase-issue/1", "phase-proposal/1", "phase-decision/1"
ACTIONS, LEVEL, NOTICE = "hub-actions/1", "hub-level/1", "phase-notice/1"          # revision 6 (docs/revision-6.md, sections 2 to 4)
RECORD_SCHEMAS = (OUTCOME, ISSUE, PROPOSAL, DECISION, ACTIONS, LEVEL, NOTICE)
ORIGIN_WORDS = ("directed", "recommended-approved", "recommended-modified", "recommended-rejected", "delegated")
ACTION_DECISION_WORDS = ("accept", "reject", "either")
TELL_WORDS = ("after", "now")
UNDER_KEYS = ("actions", "actions_sha256", "entry", "level")
ACTION_ENTRY_KEYS = ("id", "what", "decision", "library", "about_kind", "change", "role", "from_level", "tell", "checked_by")
RESTRAINT_ENTRY_KEYS = ("id", "what", "library", "about_kind", "change", "never", "only_within", "checked_by")
STATES = ("current", "proposed", "retired")
RESULTS = ("done", "done-differently", "partly", "not-done", "not-applicable")
ISSUE_KINDS = ("blocked", "missing", "wrong", "unclear", "slow", "other")
DECISIONS = ("accept", "reject")
CHANGE_WORDS = ("added", "changed", "retired")
CAUSE_KINDS = ("upstream-item", "decision", "lesson", "proposal", "owner-line", "answer", "outcome", "issue", "ledger-row", "record", "argument")
RECORD_CAUSES = ("outcome", "issue", "ledger-row", "record")     # 17.5 (A4): a cause that names a handed-in record
MEASURE_KINDS = ("mop", "moe")
MEASURE_OPS = ("at-least", "at-most", "equals")
LEGEND_HEADING = "### How to read this"
PROPOSED_HEADING = "### Proposed, not applied"
SHOWN_RESERVED = ("ID", "Kind", "What", "State", "Why", "Concerns")     # `Concerns` is the column of an item's `concerns` (C12)
NOT_ARGUMENTS = ("case", "made_at", "out", "json", "context")           # C15: what is never in `arguments`
ARGUMENT_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}\Z")
SHOWN_LABEL_CAP = 40
INPUT_KINDS = ("phase-document", "record", "folder", "catalogue", "answer", "text", "unusable")
NEEDS = ("gap", "proposal", "decision")
ATTENTION = "attention"                                              # 5.2 H1: a row of section 2 that is read, not decided
ASKS = ("change", "attention")                                       # 5.2 H1
ATTENTION_HEADING = "### For your attention"
NO_ASKS = "an item that is for this module and does not say what it asks"    # 5.2 H1: the `stands_for` of the assumption that reads it as attention
OPAQUE_NOTE = "some items rest on a file of a folder that is neither a family record nor a phase document: only that the folder holds a file with that hash was checked"
READ_KINDS = ("decision", "lesson")
EFFECTS = ("applied", "nothing-to-change", "stale", "counts-for-nothing", "proposed", "rejected", "none-for-this-module", "noted")     # revision 5, E1; 5.2 `noted`
LESSON_ONLY = ("proposed", "rejected", "none-for-this-module", "noted")        # effects that only a row of kind `lesson` may have
LESSON_MODULE = "learn"                                              # E1 (e): the module whose documents hold lessons
NAMES_SHOWN = 5                                                      # E5 (a): an `unused` row for several inputs names the first five
MAX_DEPTH_TREE = 4                                                   # E4: a folder is read to this many levels
SAME_CASE = "a document of this module is handed in for another case"
STALE = "a decision no longer matches what it was made about"
HEADINGS = ("## 2. Needs a person", "## 3. What to do", "## 4. Assumptions", "## 5. Gaps",
            "## 6. What changed since the last one", "## 7. Asked of other modules", "## 8. What it was built from", "## 9. Data")
TOP_KEYS = ("schema", "library", "version", "case", "made_at", "headline", "built_from", "revised_from", "items",
            "assumptions", "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read", "unused",
            "suggested_timing", "text_sha256", "sha256")
VIEW_KEYS = ("view_of", "view_for")               # present together, only in a view (17.3, A8)
OPTIONAL_KEYS = VIEW_KEYS + ("supersedes", "incorporates", "not_carried", "not_taken_in", "arguments")      # then C8, C15: one plan replacing or taking in another
WHY_NOT_CARRIED = ("no-longer-serves-a-goal", "done-by-record", "replaced", "superseded-by-decision", "not-re-derived")
WHY_NOT_TAKEN_IN = ("serves-no-goal", "done-by-record", "no-longer-in-the-catalogue", "replaced", "not-re-derived")      # D10
BY_NEEDED = ("replaced", "done-by-record", "superseded-by-decision")
FROM_LABEL = "From"
NOT_CARRIED_HEADING = "### Not carried from"
NOT_TAKEN_HEADING = "### Not taken in from"
MIB = 1024 * 1024
# 17.4 "Size limits by kind" (D4): the most a file of each kind may hold, in bytes. The checker's own copy; a test holds it equal to the library's.
SIZE_LIMITS = {"catalogue": 16 * MIB, "phase-document": 4 * MIB, "record": 200_000, "text": 1 * MIB}
MAX_BYTES = SIZE_LIMITS["phase-document"]
MAX_RECORD_BYTES = SIZE_LIMITS["record"]
MAX_DEPTH = 24
MAX_MEMBERS = 1000
TEXT_CAP = 400
GROUP_CAP = 160            # 4.1 (A3): a `group` heading is at most this long; a `lane` heading, LANE_CAP
LANE_CAP = 60
SCREEN_LINES = 40
SCREEN_WIDTH = 120
BESIDE_CUT = 200            # C1: a `beside` text is printed cut at this many characters, with a counted note

_N = type(None)
# 17.3 "Rows": field -> (python types, required). A key that is not listed, a missing required key or another type is a problem.
SPECS = {
    "built_from": {"name": (str, 1), "kind": (str, 1), "sha256": (str, 1), "members": (int, 0), "view_of": (str, 0)},
    "revised_from": {"name": (str, 1), "sha256": (str, 1)},
    "items": {"id": (str, 1), "kind": (str, 1), "text": (str, 1), "state": (str, 1), "detail": (str, 0), "group": (str, 0),
              "rests_on": (list, 1), "recommended": (bool, 0), "because": (str, 0), "legend": (bool, 0), "shown": (list, 0),
              "measure": (dict, 0), "beside": (list, 0), "concerns": (list, 0), "under": (list, 0), "lane": (str, 0), "for": (str, 0),
              "asks": (str, 0), "sha256": (str, 1), "carried": (bool, 0)},
    "rests_on": {"input": (str, 1), "id": (str, 1), "member": (str, 0)},
    "supersedes": {"name": (str, 1), "sha256": (str, 1)},
    "incorporates": {"name": (str, 1), "sha256": (str, 1)},
    "not_carried": {"item": (str, 1), "text": (str, 1), "why": (str, 1), "by": (str, 0)},
    "not_taken_in": {"from": (str, 1), "item": (str, 1), "text": (str, 1), "why": (str, 1)},
    "shown": {"label": (str, 1), "text": (str, 1)},
    "beside": {"label": (str, 1), "text": (str, 1), "input": (str, 0), "id": (str, 0)},          # `input` is required but on `Also about this item` (6.1, P3)
    "measure": {"id": (str, 1), "kind": ((str, _N), 1), "indicator": (str, 1), "target": ((int, bool, dict, _N), 1),
                "target_in_words": ((str, _N), 1)},
    "target": {"op": (str, 1), "value": (int, 1)},
    "assumptions": {"id": (str, 1), "text": (str, 1), "stands_for": (str, 1), "carried": (bool, 0)},
    "gaps": {"id": (str, 1), "text": (str, 1), "closes": (str, 1), "for": (str, 1), "question": (str, 0), "items": (list, 0), "carried": (bool, 0)},
    "for_a_person": {"kind": (str, 1), "id": (str, 1), "text": (str, 1), "items": (list, 0), "carried": (bool, 0), "from": (str, 0)},
    "changes": {"item": (str, 1), "change": (str, 1), "cause": (dict, 1), "also": (list, 0)},
    "proposed": {"id": (str, 1), "item": ((str, _N), 1), "change": (str, 1), "text": (str, 1), "cause": (dict, 1),
                 "also": (list, 0), "carried": (bool, 0)},
    "cause": {"kind": (str, 1), "input": (str, 0), "id": (str, 0), "name": (str, 0)},       # `input` is needed for every kind but `argument`
    "asked": {"id": (str, 1), "module": (str, 1), "question": (str, 1)},
    "answers": {"asked": (str, 1), "input": (str, 1)},
    "read": {"kind": (str, 1), "input": (str, 1), "id": (str, 1), "effect": (str, 1), "from": (str, 0), "text": (str, 0), "under": (dict, 0)},
    "unused": {"name": (str, 1), "why": (str, 1), "fault": (bool, 1), "role": (str, 0), "count": (int, 0), "names": (list, 0)},
    "suggested_timing": {"text": (str, 1), "label": (str, 1), "carried": (bool, 0)},
}

HEX64 = re.compile(r"[0-9a-f]{64}\Z")
WHEN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
ID_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,99}\Z")
MODULE_TOKEN = re.compile(r"[a-z][a-z0-9]{1,15}\Z")
FILE_NAME = re.compile(r"([A-Za-z0-9]{1,16})_(\d{8}T\d{6}Z)\.md\Z")
FAMILY_NAME = re.compile(r"\b[A-Z0-9]{1,16}_[0-9]{8}T[0-9]{6}Z\.md\b")
FENCE = re.compile(r"^(`{3,})(.*)$")
PRINCIPAL = re.compile(r"(person|model|persona):[A-Za-z0-9][A-Za-z0-9 ._@-]{0,98}\Z")
LOCATOR = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{0,30}:[^\s]{1,200}\Z")
# 17.12.12 (A9): a path STARTS a token with `/`, a segment and another `/` or a file-like name; or is `~/`, a drive letter path, a UNC path, `file://`
PATH = re.compile(r"(?<![^\s(\[{<\"'`,;])(?:/(?:[\w.@+-]+/|(?=[\w.@+-]*\.[\w@+-])[\w.@+-]+)|~/)|(?<![\w])[A-Za-z]:[\\/]|file://|\\\\[\w.-]+\\")
HASHLIKE = re.compile(r"(?<![0-9A-Fa-f])(?=[0-9a-fA-F]*[0-9])[0-9a-fA-F]{7,}(?![0-9A-Fa-f])")
CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?Z?|(?<![0-9:])[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?![0-9:])")
COMPACT = re.compile(r"(?<![A-Za-z0-9_])[0-9]{8}T[0-9]{6}Z")
NAME_STOPLIST = ("root", "user", "admin", "test", "host", "localhost", "case", "demo", "data")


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

    def demote(self):
        """Every problem found so far becomes a note (the text was changed by hand: what it shows is the editor's)."""
        self.n |= {"NOTE " + p for p in self.p}
        self.p = set()


def _isstr(x):
    return isinstance(x, str)


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _hex(x):
    return _isstr(x) and bool(HEX64.match(x))


def _one(x):
    """A text of the contract: one line of at most 400 characters, NFKC, no format or control character, white space folded."""
    return (_isstr(x) and len(x) <= TEXT_CAP and x == unicodedata.normalize("NFKC", x) and " ".join(x.split()) == x
            and not any(unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") for c in x))


def _line(x):
    return _one(x) and x != ""


def _token(x):
    return _isstr(x) and bool(ID_TOKEN.match(x))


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
    return x.split(":", 1)[0] if _isstr(x) and PRINCIPAL.match(x) else None


def _nofolder(name):
    return _line(name) and "/" not in name and "\\" not in name


def _short(e):
    return " ".join((e.__class__.__name__ + " " + str(e)).split())[:120]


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


def _isinst(value, types):
    types = types if isinstance(types, tuple) else (types,)
    if isinstance(value, bool):
        return bool in types
    if isinstance(value, int):
        return int in types
    return isinstance(value, types)


def _tname(types):
    types = types if isinstance(types, tuple) else (types,)
    return " or ".join("null" if t is _N else t.__name__ for t in types)


def _spec(rep, rule, where, row, name):
    """The keys, required keys and types of a row against its table in 17.3. False when the row is not an object."""
    if not isinstance(row, dict):
        rep.hard(rule, f"{where} is not an object")
        return False
    spec = SPECS[name]
    for k in row:
        if k not in spec:
            rep.hard(rule, f"{where} has the key {k!r}, which the contract does not give it")
    for k, (types, required) in spec.items():
        if k not in row:
            if required:
                rep.hard(rule, f"{where} lacks the key {k!r}")
        elif not _isinst(row[k], types):
            rep.hard(rule, f"{where}.{k} is not a {_tname(types)}")
    return True


def _rows(rep, rule, data, key):
    """The rows of a list of the data, each checked against its table; only the well-formed rows are returned."""
    value = data.get(key)
    if not isinstance(value, list):
        if key in data:
            rep.hard(rule, f"{key} is not a list")
        return []
    return [r for i, r in enumerate(value) if _spec(rep, rule, f"{key}[{i}]", r, key) and
            all(_isinst(r.get(k), t) for k, (t, req) in SPECS[key].items() if k in r)]


# ---- the registry, read as data --------------------------------------------------------------------------------------

class _Reg:
    def __init__(self, table):
        self.mods, self.alias = {}, {}
        for m in table.get("module", []) if isinstance(table, dict) else []:
            if isinstance(m, dict) and _isstr(m.get("token")):
                self.mods[m["token"]] = m
                for word in [m["token"], *[a for a in m.get("aliases", []) if _isstr(a)]]:
                    self.alias[word] = m["token"]
        self.schemas = set(SHARED_SCHEMAS) | {s for m in self.mods.values() for s in m.get("schemas", []) if _isstr(s)}

    def find(self, word):
        return self.mods.get(self.alias.get(word)) if _isstr(word) else None

    def citable(self, schema):
        """[(list key, id key)] of the lists of a record of this schema whose rows may be cited (17.4)."""
        out = []
        for m in self.mods.values():
            for row in m.get("citable") if isinstance(m.get("citable"), list) else []:
                if isinstance(row, dict) and row.get("schema") == schema and _isstr(row.get("list")) and _isstr(row.get("id")):
                    out.append((row["list"], row["id"]))
        return out

    def shape(self, token, kind):
        m = self.find(token)
        kinds = m.get("kinds") if m else None
        pattern = kinds.get(kind) if isinstance(kinds, dict) and _isstr(kind) else None
        try:
            return re.compile(pattern) if pattern else None
        except re.error:
            return None


def _registry(arg):
    """(_Reg or None, problem or None) from a path, a table already read, or None."""
    if arg is None:
        return None, None
    if isinstance(arg, dict):
        return _Reg(arg), None
    try:
        if tomllib is None:
            return None, "UNREADABLE a registry file needs Python 3.11 or later"
        with open(arg, "rb") as fh:
            return _Reg(tomllib.loads(fh.read(MAX_BYTES).decode("utf-8"))), None
    except Exception as e:
        return None, f"UNREADABLE the registry cannot be read: {e.__class__.__name__}"


# ---- canonical JSON and the hashes -----------------------------------------------------------------------------------

def _no_floats(obj):
    for _, v in _walk(obj):
        if isinstance(v, float):
            raise ValueError("a floating-point number (the contract's canonical JSON has none)")


def canonical(obj):
    """Keys sorted, separators `,` and `:`, UTF-8, no floats, no NaN."""
    _no_floats(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def data_hash(data):
    """SHA-256 of the canonical JSON of every key but `sha256` (17.3). It covers `text_sha256`."""
    return _sha(canonical({k: v for k, v in data.items() if k != "sha256"}))


def _ids_of(item):
    rows = item.get("rests_on") if isinstance(item, dict) else None
    return [r.get("id") for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def item_hash(item):
    """17.3, the item hash: the canonical JSON of exactly id, kind, text, detail, group, rests_on (the sorted list of the IDs
    only), recommended (false when absent), because, legend (false when absent), shown and measure; an absent key is null. Not the
    state; not the input hashes."""
    pre = {"id": item.get("id"), "kind": item.get("kind"), "text": item.get("text"),
           "detail": item.get("detail"), "group": item.get("group"),
           "rests_on": sorted(i for i in _ids_of(item) if _isstr(i)),
           "recommended": item.get("recommended") is True, "because": item.get("because"),
           "legend": item.get("legend") is True, "shown": item.get("shown"), "measure": item.get("measure")}
    for key in ("concerns", "under"):               # C12, C13: in the preimage, sorted, only where the item has them
        if isinstance(item.get(key), list) and all(_isstr(x) for x in item[key]):
            pre[key] = sorted(item[key])
    if _isstr(item.get("for")):                     # D7: the module the item is addressed to; `lane` (D6) is not in the preimage
        pre["for"] = item["for"]
    if _isstr(item.get("asks")):                    # 5.2 H1: what the item asks of that module, in the preimage only where present
        pre["asks"] = item["asks"]
    return _sha(canonical(pre))


def fold(line):
    """A line of the owner's text as 17.12 folds it: NFKC, format characters out, white space folded, control characters out,
    folded again, case folded."""
    x = unicodedata.normalize("NFKC", line)
    x = " ".join("".join(c for c in x if unicodedata.category(c) != "Cf").split())
    return " ".join("".join(c for c in x if unicodedata.category(c) not in ("Cc", "Cs")).split()).casefold()


def _lesson_id(record_hash):
    """The lesson ID of a phase-issue/1 (17.12): `iss-` and the first 12 hex digits of the SHA-256 of `iss:` and the record's hash."""
    return "iss-" + _sha(("iss:" + record_hash).encode("utf-8"))[:12]


def line_id(line):
    """The ID of a line of the owner's text (17.12): `ln-` and the first 12 hex digits of the SHA-256 of its folded text."""
    return "ln-" + _sha(fold(line).encode("utf-8"))[:12]


# ---- reading ---------------------------------------------------------------------------------------------------------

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


def _parse(text):
    if _depth_text(text) > MAX_DEPTH:
        raise ValueError("nested too deeply")
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_no_constant, parse_float=_no_float_hook)


def _depth_text(text):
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


def _read_bytes(path, cap):
    """(bytes, error). Never raises."""
    try:
        if not os.path.isfile(path):
            return None, "not a file or does not exist"
        if os.path.getsize(path) > cap:
            return None, f"larger than {cap} bytes"
        with open(path, "rb") as fh:
            return fh.read(cap + 1), None
    except (OSError, ValueError) as e:
        return None, e.__class__.__name__


def _read_text(path, cap):
    raw, err = _read_bytes(path, cap)
    if err:
        return None, err
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, "not UTF-8 text"


def _blocks(lines):
    """Every fenced block: dicts with start (the opening fence line), end (None when never closed) and info."""
    out, cur = [], None
    for i, ln in enumerate(lines):
        m = FENCE.match(ln)
        if cur is None:
            if m:
                cur = {"start": i, "end": None, "info": m.group(2).strip(), "n": len(m.group(1))}
                out.append(cur)
        elif m and not m.group(2).strip() and len(m.group(1)) >= cur["n"]:
            cur["end"] = i
            cur = None
    return out


def _above(lines, block):
    """The text above the data block (R2): every line before the opening fence, each with its line end."""
    return "".join(x + "\n" for x in lines[:block["start"]])


def _read_doc_text(text):
    """(data, above, problems) of the text of a Markdown phase document."""
    problems = []
    if text.startswith("\ufeff"):
        problems.append("17.3 the file starts with a byte-order mark")
    lines = text.split("\n")
    blocks = _blocks(lines)
    if not blocks:
        return None, text, problems + ["17.3 there is no fenced block: the data block is missing"]
    labelled = [b for b in blocks if b["info"] == LABEL]
    last = labelled[-1] if labelled else blocks[-1]
    above = _above(lines, last)
    if last["end"] is None:
        return None, above, problems + ["17.3 the data block is never closed"]
    if last is not blocks[-1]:
        problems.append("17.3 the data block is not the last fenced block")
    elif any(x.strip() for x in lines[last["end"] + 1:]):
        problems.append("17.3 the data block is not last: text follows it")
    if not labelled:
        problems.append(f"17.3 the last fenced block is labelled {last['info']!r}, not {LABEL!r}")
    if len(labelled) > 1:
        problems.append("17.3 the document has more than one data block")
    try:
        data = _parse("\n".join(lines[last["start"] + 1:last["end"]]))
    except (ValueError, RecursionError) as e:
        return None, above, problems + ["17.3 the data block is not readable JSON: " + _short(e)]
    if not isinstance(data, dict):
        return None, above, problems + ["17.3 the data block is not a JSON object"]
    return data, above, problems


def read_document(path):
    """Find the LAST fenced block of a Markdown file and read it as a phase document: (data, text_above_block, problems).
    Bounded in size and depth. Never raises. `data` is None when the block cannot be read as an object."""
    try:
        text, err = _read_text(path, MAX_BYTES)
        if err:
            return None, "", [f"UNREADABLE the file cannot be read: {err}"]
        return _read_doc_text(text)
    except Exception as e:  # never raises
        return None, "", [f"UNREADABLE the file could not be read: {e.__class__.__name__}"]


def _open_doc(path):
    """A Markdown phase document, or the bare data block `--json` prints (no text above it): (data, above, problems, bare)."""
    text, err = _read_text(path, MAX_BYTES)
    if err:
        return None, None, [f"UNREADABLE the file cannot be read: {err}"], False
    if text.lstrip().startswith("{"):
        try:
            data = _parse(text)
        except (ValueError, RecursionError) as e:
            return None, None, ["17.3 the file is not readable JSON: " + _short(e)], True
        if not isinstance(data, dict):
            return None, None, ["17.3 the file is not a JSON object"], True
        return data, None, [], True
    data, above, problems = _read_doc_text(text)
    return data, above, problems, False


# ---- one document: its data -------------------------------------------------------------------------------------------

def _module_check(rep, reg, word, where, rule="17.3"):
    """A module named in the data: a token, and with a registry one the registry lists, not by an alias."""
    if reg is None:
        if not (_isstr(word) and MODULE_TOKEN.match(word)):
            rep.hard(rule, f"{where} is not a module token")
        return
    m = reg.find(word)
    if m is None:
        rep.hard(rule, f"{where} {word!r} is not a module of the registry")
    elif m["token"] != word:
        rep.hard(rule, f"{where} {word!r} is an alias: the token is {m['token']!r}")


def _check_data(data, reg, rep, fname=None):
    """Every rule of 17.3 that the data alone can show. Returns what the other checks need."""
    r = "17.3"
    for k in TOP_KEYS:
        if k not in data:
            rep.hard(r, f"required key {k!r} is missing")
    for k in data:
        if k not in TOP_KEYS and k not in OPTIONAL_KEYS:
            rep.hard(r, f"the key {k!r} is not one the document has")
    if ("view_of" in data) != ("view_for" in data):
        rep.hard(r, "view_of and view_for are present together or not at all")
    if (data.get("supersedes") is not None) != ("not_carried" in data):
        rep.hard(r, "not_carried is present exactly when supersedes names a document")
    if bool(data.get("incorporates")) != ("not_taken_in" in data):
        rep.hard(r, "not_taken_in is present exactly when incorporates names a document")
    if "view_of" in data and not _hex(data["view_of"]):
        rep.hard(r, "view_of is not the 64-digit data hash of the full document")
    if "view_for" in data and not _line(data["view_for"]):
        rep.hard(r, "view_for is not one line of text")
    if data.get("schema") != SCHEMA:
        rep.hard(r, f"schema is not {SCHEMA}")
    _module_check(rep, reg, data.get("library"), "library")
    for k in ("version", "headline"):
        if not _line(data.get(k)):
            rep.hard(r, f"{k} is not one line of text")
    if data.get("case") is not None and not _line(data.get("case")):
        rep.hard(r, "case is neither null nor a name or number written as one line of text")
    if data.get("made_at") is not None and not _when(data.get("made_at")):
        rep.hard(r, "made_at is neither null nor UTC YYYY-MM-DDTHH:MM:SSZ")
    if not _hex(data.get("sha256")):
        rep.hard(r, "sha256 is not 64 lower-case hex digits")
    elif "sha256" in data:
        try:
            if data_hash(data) != data["sha256"]:
                rep.hard(r, "the data hash does not recompute: the data was changed or the hash is wrong")
        except ValueError as e:
            rep.hard(r, "the data cannot be hashed: " + _short(e))
    if not _hex(data.get("text_sha256")):
        rep.hard(r, "text_sha256 is absent or not 64 lower-case hex digits: the text cannot be shown to be unedited (R2)")
    for key in ("built_from", "items", "assumptions", "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read",
                "unused", "suggested_timing"):
        if key in data and isinstance(data[key], list):
            for i, row in enumerate(data[key]):
                if isinstance(row, dict):
                    for k, v in row.items():
                        if _isstr(v) and k not in ("sha256", "input") and not _one(v):
                            rep.hard(r, f"{key}[{i}].{k} is not one line of at most {TEXT_CAP} characters")
    if fname is not None and FILE_NAME.match(fname):
        token, stamp = FILE_NAME.match(fname).groups()
        if _isstr(data.get("library")) and token.casefold() != data["library"].casefold():
            rep.hard("17.6", f"the file name's token {token!r} is not the library {data['library']!r}")
        if data.get("made_at") is None:
            rep.hard("17.6", "the file is named for a time but made_at is null")
        elif _compact(data["made_at"]) != stamp:
            rep.hard("17.6", f"the file name's time {stamp} is not made_at {data['made_at']!r}")
    built = _check_built_from(data, rep)
    folders = any(isinstance(b, dict) and b.get("kind") == "folder" for b in data.get("built_from", []) if isinstance(data.get("built_from"), list))
    _check_revised(data, built, folders, rep)
    items = _check_items(data, reg, rep)
    _check_modes(data, items, built, folders, rep)
    _check_arguments(data, rep)
    for iid, it in items.items():
        for u in it.get("under") if isinstance(it.get("under"), list) else []:
            if u == iid or u not in items:
                rep.hard("17.3", f"item {iid!r}: under names {u!r}, which is not another item of this document")
        if isinstance(it.get("under"), list) and it["under"] and _isstr(it.get("group")) and it["group"] in items and it["group"] not in it["under"]:
            rep.hard("17.3", f"item {iid!r}: group is an item ID and not one of under")
    gaps = _check_gaps_assumptions(data, reg, rep)
    _check_rows(data, items, gaps, built, folders, reg, rep)
    return built


def _check_built_from(data, rep):
    r = "17.3"
    hashes, seen = set(), set()
    for i, row in enumerate(_rows(rep, r, data, "built_from")):
        where = f"built_from[{i}]"
        if not _nofolder(row.get("name")):
            rep.hard(r, f"{where} needs a name with no folder path")
        if row.get("kind") not in INPUT_KINDS:
            rep.hard(r, f"{where} kind {row.get('kind')!r} is not one of {', '.join(INPUT_KINDS)}")
        if not _hex(row.get("sha256")):
            rep.hard(r, f"{where} needs a 64-hex sha256")
        else:
            hashes.add(row["sha256"])
            if (row.get("name"), row["sha256"]) in seen:
                rep.hard(r, f"{where} repeats {row.get('name')!r}: one row per input")
            seen.add((row.get("name"), row["sha256"]))
        if (row.get("kind") == "folder") != ("members" in row):
            rep.hard(r, f"{where}: a folder, and only a folder, has the count of members")
        elif "members" in row and row["members"] < 0:
            rep.hard(r, f"{where} counts a negative number of members")
        if "view_of" in row and (row.get("kind") != "phase-document" or not _hex(row["view_of"])):
            rep.hard(r, f"{where}: view_of is the data hash of the full document, and only a phase document is a view")
    return hashes


def _check_revised(data, built, folders, rep):
    r = "17.3"
    rev = data.get("revised_from")
    if rev is None:
        return
    if not _spec(rep, r, "revised_from", rev, "revised_from"):
        return
    if not _line(rev.get("name")):
        rep.hard(r, "revised_from needs a name")
    if not _hex(rev.get("sha256")):
        rep.hard(r, "revised_from needs the 64-hex data hash of the earlier document")
    elif rev["sha256"] not in built and not folders:
        rep.hard(r, "revised_from is not among the inputs listed in built_from")


def _beside_shown(text):
    """A `beside` text as it is printed (C1): at most 200 characters, and a counted note of the characters cut."""
    return text if len(text) <= BESIDE_CUT else f"{text[:BESIDE_CUT]} [{len(text) - BESIDE_CUT} more characters]"


def _beside_part(b):
    """One `beside` row as printed: `<label>: <text>`, and `<label>: <ID>: <text>` for an `Also about this item` row (6.1)."""
    shown = _beside_shown(str(b.get("text")))
    return f"{b.get('label')}: {b['id']}: {shown}" if b.get("label") == SAME_ITEM_LABEL and _isstr(b.get("id")) else f"{b.get('label')}: {shown}"


def _beside_line(it):
    """The line printed under the tables of a group for an item with `beside` rows (C1): `<ID>: <label>: <text>; <label>: <text>`."""
    rows = [r for r in it.get("beside") or [] if isinstance(r, dict)]
    return f"{it.get('id')}: " + "; ".join(_beside_part(r) for r in rows)


SAME_ITEM_LABEL = "Also about this item"


def _check_beside(it, where, rep, row_ids=()):
    r = "17.3"
    rows = it.get("beside")
    if rows is None:
        return
    if not rows:
        rep.hard(r, f"{where}.beside is present only with at least one row")
    for j, row in enumerate(rows):
        if not _spec(rep, r, f"{where}.beside[{j}]", row, "beside"):
            continue
        if not _line(row.get("label")) or len(row["label"]) > SHOWN_LABEL_CAP:
            rep.hard(r, f"{where}.beside[{j}] needs a label of 1 to {SHOWN_LABEL_CAP} characters")
        if not _line(row.get("text")):
            rep.hard(r, f"{where}.beside[{j}] needs its text in one line")
        if row.get("label") == SAME_ITEM_LABEL:               # 6.1 P3: a row of THIS document: an id, a text, no input
            if "input" in row:
                rep.hard(r, f"{where}.beside[{j}] ({SAME_ITEM_LABEL}) names a row of this document and has no input")
            if row.get("id") not in row_ids:
                rep.hard(r, f"{where}.beside[{j}] ({SAME_ITEM_LABEL}) names {row.get('id')!r}, which is not a row of this document")
            continue
        if not _hex(row.get("input")):
            rep.hard(r, f"{where}.beside[{j}] names its input by the 64-hex hash")
        if "id" in row and not _line(row["id"]):
            rep.hard(r, f"{where}.beside[{j}].id is one line, not empty")


def _check_concerns_under(it, where, rep):
    """C12, C13 (the ID checks of `under` are made once all items are known, in _check_data)."""
    r = "17.3"
    c = it.get("concerns")
    if c is not None:
        if not isinstance(c, list) or not c:
            rep.hard(r, f"{where}.concerns is present only with at least one entry")
        else:
            for x in c:
                if not (_token(x) and (re.fullmatch(r"[A-Za-z0-9-]+", x) or re.fullmatch(r"[a-z][a-z0-9]{1,15}:\S+", x))):
                    rep.hard(r, f"{where}: a concern is one token: a `<token>:<id>` reference or a subject word of letters, digits and hyphens")
            if len(set(map(str, c))) != len(c):
                rep.hard(r, f"{where}.concerns repeats an entry")
    u = it.get("under")
    if u is not None and (not isinstance(u, list) or not u):
        rep.hard(r, f"{where}.under is present only with at least one ID")
    elif isinstance(u, list) and len(set(map(str, u))) != len(u):
        rep.hard(r, f"{where}.under repeats an item")


def _check_arguments(data, rep):
    """C15: names without dashes (never case, made_at, out, json, context); one-line texts, whole numbers, booleans, or lists of those."""
    r = "17.3"
    args = data.get("arguments")
    if not isinstance(args, dict):
        if "arguments" in data:
            rep.hard(r, "arguments is not an object")
        return
    if not args:
        rep.hard(r, "arguments is present only with at least one argument")
    for name, value in args.items():
        if not (_isstr(name) and ARGUMENT_NAME.match(name)) or name in NOT_ARGUMENTS:
            rep.hard(r, f"argument {name!r} is a name without dashes, and not one the hub gives (case, made_at, out, json, context)")
        if isinstance(value, list) and not value:
            rep.hard(r, f"argument {name!r} is a list with something in it")
        for one in value if isinstance(value, list) else [value]:
            if not (isinstance(one, bool) or _isint(one) or _one(one)):
                rep.hard(r, f"argument {name!r} is a one-line text, a whole number, a boolean, or a list of those")


def _check_modes(data, items, built, folders, rep):
    """C8: a document that supersedes one, and one that incorporates others: what the data alone shows."""
    r = "17.3"
    sup, rev, view = data.get("supersedes"), data.get("revised_from"), "view_of" in data
    if isinstance(sup, dict) and _spec(rep, r, "supersedes", sup, "supersedes"):
        if not (_line(sup.get("name")) and _hex(sup.get("sha256"))):
            rep.hard(r, "supersedes needs a name and a 64-hex data hash")
        elif sup["sha256"] not in built and not folders:
            rep.hard(r, "supersedes is not among the inputs listed in built_from")
        if rev is not None:
            rep.hard(r, "a document revises one earlier document or supersedes one, never both")
        if data.get("changes") and not view:
            rep.hard(r, "a document that supersedes starts fresh: its changes are empty")
    seen = set()
    for i, row in enumerate(_rows(rep, r, data, "not_carried")):
        where = f"not_carried[{i}]"
        if not _token(row.get("item")) or row["item"] in seen:
            rep.hard(r, f"{where} needs the id of an item of the superseded document, once")
        seen.add(row.get("item"))
        if not _line(row.get("text")):
            rep.hard(r, f"{where} needs the old item's text in one line")
        why = row.get("why")
        if why not in WHY_NOT_CARRIED:
            rep.hard(r, f"{where}.why is one of {', '.join(WHY_NOT_CARRIED)}")
        if "by" in row and not _line(row["by"]):
            rep.hard(r, f"{where}.by is one line, not empty")
        if why in BY_NEEDED and "by" not in row:
            rep.hard(r, f"{where}: {why} names what settled the item (`by`)")
        if why == "replaced" and "by" in row and row["by"] not in items:
            rep.hard(r, f"{where}: replaced names, in `by`, the id of the new item")
    named = set()
    for i, row in enumerate(_rows(rep, r, data, "incorporates")):
        where = f"incorporates[{i}]"
        if not (_line(row.get("name")) and _hex(row.get("sha256"))):
            rep.hard(r, f"{where} needs a name and a 64-hex data hash")
            continue
        if (row["name"], row["sha256"]) in named:
            rep.hard(r, f"{where} repeats a document")
        named.add((row["name"], row["sha256"]))
        if row["sha256"] in [(sup or {}).get("sha256") if isinstance(sup, dict) else None, (rev or {}).get("sha256") if isinstance(rev, dict) else None]:
            rep.hard(r, f"{where} names the document this one revises or supersedes")
        users = [it for it in items.values() if any(isinstance(x, dict) and x.get("input") == row["sha256"] for x in it.get("rests_on") or [])]
        if not users:
            rep.hard(r, f"{where}: no item rests on {row['name']!r}")
        for it in users:
            if not any(isinstance(x, dict) and x.get("label") == FROM_LABEL and x.get("text") == row["name"] for x in it.get("shown") or []):
                rep.hard(r, f"item {it.get('id')!r} is taken in from {row['name']!r}: it carries a shown row {FROM_LABEL} naming it")
    shas = {x.get("sha256") for x in data.get("incorporates") or [] if isinstance(x, dict)} if isinstance(data.get("incorporates"), list) else set()
    seen = set()
    for i, row in enumerate(_rows(rep, r, data, "not_taken_in")):                      # D10
        where = f"not_taken_in[{i}]"
        if row.get("from") not in shas:
            rep.hard(r, f"{where}.from is the data hash of an incorporated document")
        if not _token(row.get("item")) or (row.get("from"), row["item"]) in seen:
            rep.hard(r, f"{where} needs the id of an item of the incorporated document, once")
        seen.add((row.get("from"), row.get("item")))
        if not _line(row.get("text")):
            rep.hard(r, f"{where} needs the old item's text in one line")
        if row.get("why") not in WHY_NOT_TAKEN_IN:
            rep.hard(r, f"{where}.why is one of {', '.join(WHY_NOT_TAKEN_IN)}")


def _check_shown_measure(it, where, rep):
    """`shown` and `measure` (17.3 Rows): the labels, the texts, the hash-like runs of a row that is not carried, the measure's words."""
    r = "17.3"
    seen = set()
    for j, row in enumerate(it.get("shown") if isinstance(it.get("shown"), list) else []):
        if not isinstance(row, dict):
            continue
        label = row.get("label")
        if not _line(label) or len(label) > SHOWN_LABEL_CAP or label in SHOWN_RESERVED:
            rep.hard(r, f"{where}.shown[{j}] needs a label of 1 to {SHOWN_LABEL_CAP} characters that no fixed column has")
        elif label in seen:
            rep.hard(r, f"{where}.shown[{j}] repeats the label {label!r}")
        seen.add(label)
        if not _line(row.get("text")):
            rep.hard(r, f"{where}.shown[{j}] needs its text in one line")
        elif it.get("carried") is not True and HASHLIKE.search(row["text"]):
            rep.hard(r, f"{where}.shown[{j}] holds a hash-like run: that is shown only in a carried row")
    m = it.get("measure")
    if not isinstance(m, dict):
        return
    if not _token(m.get("id")):
        rep.hard(r, f"{where}.measure.id is a plain token")
    if m.get("kind") is not None and m.get("kind") not in MEASURE_KINDS:
        rep.hard(r, f"{where}.measure.kind is one of {', '.join(MEASURE_KINDS)}, or null")
    if not _line(m.get("indicator")):
        rep.hard(r, f"{where}.measure needs its indicator in one line")
    if _isstr(m.get("target_in_words")) and not _line(m["target_in_words"]):
        rep.hard(r, f"{where}.measure.target_in_words is one line or null")
    t = m.get("target")
    if isinstance(t, dict):
        if t.get("op") not in MEASURE_OPS:
            rep.hard(r, f"{where}.measure.target.op is one of {', '.join(MEASURE_OPS)}")
        if isinstance(t.get("value"), bool):
            rep.hard(r, f"{where}.measure.target.value is a whole number")


def _check_items(data, reg, rep):
    r = "17.3"
    out, groups = {}, {}
    lib = data.get("library")
    for i, it in enumerate(_rows(rep, r, data, "items")):
        where = f"items[{i}]"
        iid = it.get("id")
        if not _token(iid):
            rep.hard(r, f"{where} needs an id: a plain token")
        elif iid in out:
            rep.hard(r, f"{where} repeats the id {iid!r}: an id is never reused")
        else:
            out[iid] = it
        if not _line(it.get("kind")):
            rep.hard(r, f"{where} needs a kind")
        if not _line(it.get("text")):
            rep.hard(r, f"{where} needs a one-line text")
        if it.get("state") not in STATES:
            rep.hard(r, f"{where} state {it.get('state')!r} is not one of current, proposed, retired")
        if "detail" in it and not _line(it["detail"]):
            rep.hard(r, f"{where} detail is not one line")         # its words are never read (A2)
        if "legend" in it and it["legend"] is not True:
            rep.hard(r, f"{where} legend must be true when present")
        _check_shown_measure(it, where, rep)
        _check_beside(it, where, rep, {x.get('id') for x in data.get('proposed') or [] if isinstance(x, dict)}
                      | {x.get('item') for x in data.get('changes') or [] if isinstance(x, dict)})
        _check_concerns_under(it, where, rep)
        if "lane" in it:                                              # D6
            if not _line(it["lane"]) or len(it["lane"]) > LANE_CAP:
                rep.hard(r, f"{where}.lane is a short heading: one line of at most {LANE_CAP} characters")
            if _isstr(it.get("group")) and it["group"] != iid and it["group"] in {x.get("id") for x in data.get("items") or [] if isinstance(x, dict)}:
                rep.hard(r, f"{where}: an item grouped under another item takes that item's lane and carries none of its own")
        if "for" in it:                                               # D7
            _module_check(rep, reg, it["for"], f"{where}.for")
        if "asks" in it:                                              # 5.2 H1
            if it["asks"] not in ASKS:
                rep.hard(r, f"{where}.asks is `change` or `attention`")
            if "for" not in it:
                rep.hard(r, f"{where}.asks is only for an item that is `for` a module")
        if "recommended" in it and it["recommended"] is not True:
            rep.hard(r, f"{where} recommended must be true when present")
        if (it.get("recommended") is True) != ("because" in it):
            rep.hard(r, f"{where}: a recommendation, and only a recommendation, has a `because`")
        elif "because" in it and not _line(it["because"]):
            rep.hard(r, f"{where} is a recommendation and needs a one-line because")
        if "group" in it:
            g = it["group"]
            if not _line(g) or len(g) > GROUP_CAP:
                rep.hard(r, f"{where} group is neither the id of another item nor a short heading")
            elif g == iid:
                rep.hard(r, f"{where} is grouped under itself")
            elif _token(iid):
                groups[iid] = g
        if _hex(it.get("sha256")):
            try:
                if it["sha256"] != item_hash(it):
                    rep.hard(r, f"{where} sha256 does not recompute over id, kind, text, detail, group, the IDs it rests on, recommended, because, legend, shown and measure")
            except (ValueError, TypeError):
                rep.hard(r, f"{where} cannot be hashed")
        else:
            rep.hard(r, f"{where} needs a 64-hex sha256")
        if reg is not None and _isstr(iid):
            shape = reg.shape(lib, it.get("kind"))
            if shape is not None and not shape.fullmatch(iid):
                rep.hard(r, f"{where} id {iid!r} is not of the shape of a {it.get('kind')} ID")
        for j, row in enumerate(it.get("shown") if isinstance(it.get("shown"), list) else []):
            _spec(rep, r, f"{where}.shown[{j}]", row, "shown")
        if isinstance(it.get("measure"), dict):
            _spec(rep, r, f"{where}.measure", it["measure"], "measure")
            if isinstance(it["measure"].get("target"), dict):
                _spec(rep, r, f"{where}.measure.target", it["measure"]["target"], "target")
        seen = set()
        for j, row in enumerate(it.get("rests_on") if isinstance(it.get("rests_on"), list) else []):
            if not _spec(rep, r, f"{where}.rests_on[{j}]", row, "rests_on"):
                continue
            if not (_hex(row.get("input")) and _line(row.get("id"))):
                rep.hard(r, f"{where}.rests_on[{j}] needs {{input: 64-hex, id}}")
            if "member" in row and not _hex(row["member"]):
                rep.hard(r, f"{where}.rests_on[{j}].member is the 64-hex hash of the folder member")
            if (row.get("input"), row.get("id"), row.get("member")) in seen:
                rep.hard(r, f"{where}.rests_on[{j}] repeats a row")
            seen.add((row.get("input"), row.get("id"), row.get("member")))
    for iid, g in groups.items():
        if g in out and (out[iid].get("legend") is True) != (out[g].get("legend") is True):
            rep.hard(r, f"item {iid!r} is grouped under {g!r}: both are legend items or neither is")
    for iid, g in groups.items():
        at, seen = g, {iid}
        while at in groups and at in out:
            if at in seen:
                rep.hard(r, f"item {iid!r} is in a cycle of groups")
                break
            seen.add(at)
            at = groups[at]
    return out


def _check_gaps_assumptions(data, reg, rep):
    r = "17.3"
    gaps, seen = {}, set()
    for i, a in enumerate(_rows(rep, r, data, "assumptions")):
        where = f"assumptions[{i}]"
        if not _token(a.get("id")) or a["id"] in seen:
            rep.hard(r, f"{where} needs an id: a plain token, used once")
        seen.add(a.get("id"))
        for k in ("text", "stands_for"):
            if not _line(a.get(k)):
                rep.hard(r, f"{where} needs `{k}` in one line")
    asked = {q.get("id") for q in data.get("asked", []) if isinstance(q, dict)} if isinstance(data.get("asked"), list) else set()
    for i, g in enumerate(_rows(rep, r, data, "gaps")):
        where = f"gaps[{i}]"
        if not _token(g.get("id")):
            rep.hard(r, f"{where} needs an id: a plain token")
        elif g["id"] in gaps:
            rep.hard(r, f"{where} repeats the id {g['id']!r}")
        else:
            gaps[g["id"]] = g
        if not _line(g.get("text")):
            rep.hard(r, f"{where} needs the gap in one line (`text`)")
        if not _line(g.get("closes")):
            rep.hard(r, f"{where} says nothing of what would close it (`closes`): every gap says")
        if g.get("for") not in ("person", "hub"):
            _module_check(rep, reg, g.get("for"), f"{where} `for`: it is `person`, `hub` or a module token; ")
        if "question" in g and g["question"] not in asked:
            rep.hard(r, f"{where} names a question that was not asked")
        if "items" in g and not _ids_list(g["items"]):
            rep.hard(r, f"{where} `items` is a list of plain-token IDs, none twice, at least one")
    return gaps


def _ids_list(value):
    return isinstance(value, list) and bool(value) and all(_token(x) for x in value) and len(set(value)) == len(value)


def _with_items(text, items):
    """A row's text with the IDs it is about after it (E5): `<text>: M-01, M-02`."""
    return f"{text}: {', '.join(items)}" if isinstance(items, list) and items else text


def _unused_name(row):
    """The name of an `unused` row as the text prints it (E5)."""
    name = str(row.get("name")) + (" (earlier)" if row.get("role") == "earlier" else "")
    if isinstance(row.get("count"), int) and isinstance(row.get("names"), list):
        name += f" ({row['count']} inputs: {', '.join(map(str, row['names']))}{', ...' if row['count'] > len(row['names']) else ''})"
    return name


def _derived_section_2(data, gaps):
    """The rows section 2 must hold: {(kind, id): row text or None}."""
    want = {}
    for gid, g in gaps.items():
        if g.get("for") == "person":
            want[("gap", gid, None)] = None
    for p in data.get("proposed", []) if isinstance(data.get("proposed"), list) else []:
        if isinstance(p, dict) and _isstr(p.get("id")):
            want[("proposal" if p.get("item") is None else "decision", p["id"], None)] = None
    for x in data.get("read", []) if isinstance(data.get("read"), list) else []:
        if isinstance(x, dict) and x.get("effect") == "stale" and _isstr(x.get("id")):
            want[("decision", x["id"], None)] = STALE
    for x in data.get("read", []) if isinstance(data.get("read"), list) else []:         # 5.2 H1: what asks for attention, read once as noted
        if isinstance(x, dict) and x.get("kind") == "lesson" and x.get("effect") == "noted" and _isstr(x.get("id")):
            want[(ATTENTION, x["id"], x.get("from"))] = x.get("text")
    return want


def _check_cause(where, cause, built, folders, asked, rep, need_built, args=None):
    r = "17.5"
    if not _spec(rep, r, f"{where} cause", cause, "cause"):
        return
    if cause.get("kind") not in CAUSE_KINDS:
        rep.hard(r, f"{where} cause kind is not one of {', '.join(CAUSE_KINDS)}")
    if cause.get("kind") == "argument":                  # C15: no input, no id; it names an argument that is in `arguments`
        if set(cause) != {"kind", "name"} or cause.get("name") not in (args if isinstance(args, dict) else {}):
            rep.hard(r, f"{where} cause is an argument: {{kind, name}} naming one of `arguments`")
        return
    if not _hex(cause.get("input")):
        rep.hard(r, f"{where} cause names no input by its 64-hex hash")
    elif need_built and cause["input"] not in built and not folders:
        rep.hard(r, f"{where} cause is not among the inputs: its input is not in built_from")
    if cause.get("kind") not in ("answer", "outcome", "issue", "record") and not _line(cause.get("id")):
        rep.hard(r, f"{where} cause names nothing in its input (`id`)")
    if cause.get("kind") == "answer" and cause.get("id") not in asked:
        rep.hard(r, f"{where} cause is an answer to a question that was not asked")
    for k in ("id", "name"):
        if k in cause and not _one(cause[k]):
            rep.hard(r, f"{where} cause {k} is not one line")


def _check_causes(where, row, built, folders, asked, rep, need_built, args=None):
    """The cause of a `changes` or `proposed` row and every further cause of its `also` (17.5, C3)."""
    _check_cause(where, row.get("cause"), built, folders, asked, rep, need_built, args)
    if "also" in row:
        more = row["also"]
        if not isinstance(more, list) or not more:
            rep.hard("17.5", f"{where} has `also` with no cause: it is present only with at least one")
        else:
            for j, c in enumerate(more):
                _check_cause(f"{where}.also[{j}]", c, built, folders, asked, rep, need_built, args)


def _check_rows(data, items, gaps, built, folders, reg, rep):
    r = "17.3"
    asked = {}
    for i, q in enumerate(_rows(rep, r, data, "asked")):
        where = f"asked[{i}]"
        if not _token(q.get("id")) or q["id"] in asked:
            rep.hard(r, f"{where} needs an id: a plain token, used once")
        asked[q.get("id")] = q
        _module_check(rep, reg, q.get("module"), f"{where} module")
        if not _line(q.get("question")):
            rep.hard(r, f"{where} needs the question")
    answered = set()
    for i, a in enumerate(_rows(rep, r, data, "answers")):
        where = f"answers[{i}]"
        if a.get("asked") not in asked:
            rep.hard(r, f"{where} names no asked id of this document (`asked`)")
        answered.add(a.get("asked"))
        if not _hex(a.get("input")):
            rep.hard(r, f"{where} needs the 64-hex hash of what came back (`input`)")
        elif a["input"] not in built and not folders:
            rep.hard("17.10", f"{where} hash is not among built_from: the answer's hash is part of what the document was built from")
    for qid, q in asked.items():
        if qid not in answered and not any(g.get("question") == qid and g.get("for") == q.get("module") for g in gaps.values()):
            rep.hard("17.10", f"asked {qid!r} has no answer and no gap that names it and says {q.get('module')!r} would close it")
    # proposed
    proposed = {}
    for i, p in enumerate(_rows(rep, r, data, "proposed")):
        where = f"proposed[{i}]"
        pid, item = p.get("id"), p.get("item")
        if not _token(pid) or pid in proposed:
            rep.hard(r, f"{where} needs an id: a plain token, used once")
        proposed[pid] = p
        if p.get("change") not in CHANGE_WORDS:
            rep.hard(r, f"{where} change is not one of added, changed, retired")
        if not _line(p.get("text")):
            rep.hard(r, f"{where} needs its text in one line")
        if item is None:
            if (items.get(pid) or {}).get("state") != "proposed":
                rep.hard(r, f"{where} is a new item (`item` is null): its id is that of an item in state proposed")
        elif item not in items:
            rep.hard(r, f"{where} names an item that is not in items")
        elif pid in items:
            rep.hard(r, f"{where} changes an item: its id may not be an item's id")
        _check_causes(where, p, built, folders, asked, rep, need_built=False, args=data.get("arguments"))
    for iid, it in items.items():
        if it.get("state") == "proposed" and not (iid in proposed and proposed[iid].get("item") is None):
            rep.hard(r, f"item {iid!r} is proposed and no row of `proposed` with a null `item` says so")
    # for_a_person: exactly what section 2 must hold
    want = _derived_section_2(data, gaps)
    have = {}
    for i, row in enumerate(_rows(rep, r, data, "for_a_person")):
        where = f"for_a_person[{i}]"
        key = (row.get("kind"), row.get("id"), row.get("from") if row.get("kind") == ATTENTION else None)
        if "items" in row and not _ids_list(row["items"]):
            rep.hard(r, f"{where} `items` is a list of plain-token IDs, none twice, at least one")
        if row.get("kind") not in NEEDS + (ATTENTION,):
            rep.hard(r, f"{where} must point at a gap, a proposal, a decision or something that asks for attention")
        elif key not in want:
            rep.hard(r, f"{where} points at {row.get('id')!r}, which is not for a person")
        if key in have:
            rep.hard(r, f"{where} repeats {key}")
        have[key] = row
        if not _line(row.get("text")):
            rep.hard(r, f"{where} needs its one line")
        elif want.get(key) == STALE and row["text"] != STALE:
            rep.hard(r, f"{where}: a stale decision's row says exactly: {STALE}")
        elif row.get("kind") == ATTENTION and key in want and row["text"] != want[key]:
            rep.hard(r, f"{where}: a row for attention says what the read row says")
    for key in want:
        if key not in have:
            rep.hard("17.8", f"section 2 (`for_a_person`) does not list {key[0]} {key[1]!r}")
    for gid, g in gaps.items():            # E5: the row of a gap for a person lists the gap's items
        row = have.get(("gap", gid, None))
        if g.get("for") == "person" and row is not None and row.get("items") != g.get("items"):
            rep.hard(r, f"the row of section 2 for gap {gid!r} lists the same items as the gap")
    for gid, g in gaps.items():            # C5: the row of a gap for a person holds the gap and what closes it
        row = have.get(("gap", gid, None))
        if g.get("for") == "person" and row is not None and _isstr(row.get("text")) and \
                not (_norm(g.get("text", "")) in _norm(row["text"]) and _norm(g.get("closes", "")) in _norm(row["text"])):
            rep.hard(r, f"the row of section 2 for gap {gid!r} holds the gap and what would close it")
    # changes (a view holds fewer items than the document it views: nothing is checked about its changes, A8)
    view = "view_of" in data
    rev = data.get("revised_from")
    seen = set()
    rows_changes = _rows(rep, r, data, "changes")
    for ident in sorted({p_ for p_ in proposed} & {c.get("item") for c in rows_changes} if not view else []):
        rep.hard("17.5", f"changes names {ident!r}, which is only proposed")
    for i, c in enumerate([] if view else rows_changes):
        where = f"changes[{i}]"
        cid, word = c.get("item"), c.get("change")
        it = items.get(cid)
        if it is None:
            rep.hard("17.5", f"{where} names no item of this document")
        if word not in CHANGE_WORDS:
            rep.hard("17.5", f"{where} change is not one of added, changed, retired")
        elif it is not None and (it.get("state") == "proposed" or (word == "retired") != (it.get("state") == "retired")):
            rep.hard("17.5", f"{where} says {word!r} of an item whose state is {it.get('state')!r}")
        if cid in seen:
            rep.hard("17.5", f"{where} is a second row for {cid!r}")
        seen.add(cid)
        _check_causes(where, c, built, folders, asked, rep, need_built=True, args=data.get("arguments"))
    if rev is None and data.get("changes") and not view:
        rep.hard("17.5", "changes holds rows but there is no revised_from to compare with: a first document has none")
    # read, unused, suggested_timing
    for i, x in enumerate(_rows(rep, r, data, "read")):
        if x.get("kind") not in READ_KINDS or x.get("effect") not in EFFECTS or not _hex(x.get("input")) or not _line(x.get("id")):
            rep.hard(r, f"read[{i}] is {{kind: decision|lesson, input: a hash, id, effect: {', '.join(EFFECTS)}}}")
        elif x["kind"] == "decision" and x["effect"] in LESSON_ONLY:
            rep.hard(r, f"read[{i}] is a decision with the effect {x['effect']!r}, which only a lesson has")
        elif (x.get("effect") == "noted") != ("from" in x) or ("from" in x) != ("text" in x):
            rep.hard(r, f"read[{i}]: `from` (the sending module) and `text` come together, and only with the effect noted (5.2 H1)")
        elif x.get("effect") == "noted" and not (_line(x["from"]) and _line(x["text"])):
            rep.hard(r, f"read[{i}]: from and text are one line")
        elif "under" in x and not (x["kind"] == "decision" and sorted(x["under"]) == ["entry", "level"] and _line(x["under"].get("entry"))
                                   and _line(x["under"].get("level"))):
            rep.hard(r, f"read[{i}]: `under` is {{entry, level}}, and only a row of a decision has it (revision 6)")
    for i, x in enumerate(_rows(rep, r, data, "unused")):
        if not _line(x.get("name")) or not _line(x.get("why")):
            rep.hard(r, f"unused[{i}] needs a name and a why")
        if ("count" in x) != ("names" in x):
            rep.hard(r, f"unused[{i}] has count and names together or neither")
        elif "count" in x:
            nm = x["names"]
            if not (isinstance(nm, list) and nm and all(_line(y) for y in nm) and _isint(x["count"]) and x["count"] >= len(nm)
                    and len(nm) == min(x["count"], NAMES_SHOWN)):
                rep.hard(r, f"unused[{i}] `names` is the first {NAMES_SHOWN} names (all when fewer) and `count` the total")
        if x.get("role", "earlier") != "earlier":
            rep.hard(r, f"unused[{i}] role is `earlier` or absent")
    for i, x in enumerate(_rows(rep, r, data, "suggested_timing")):
        if x.get("label") != "suggestion":
            rep.hard(r, f"suggested_timing[{i}] is not labelled a suggestion (label: \"suggestion\")")
        if not _line(x.get("text")):
            rep.hard(r, f"suggested_timing[{i}] needs a text")


# ---- one document: its text -------------------------------------------------------------------------------------------

def _norm(s):
    return " ".join(str(s).replace("\\|", "|").split())


def _has(section, s):
    return _norm(s) in _norm(section)


ID_AFTER = r"(?![\w-]|\.\w)"


def _has_id(section, iid):
    return re.search(r"(?<![\w.-])" + re.escape(str(iid)) + ID_AFTER, section) is not None


def _module_line(data):
    g = data.get
    sup = g("supersedes")
    return (f"Module {g('library')} {g('version')}. Case {g('case') or 'none'}. Made {g('made_at') or 'time not given'}."
            + (f" Supersedes {sup.get('name')}." if isinstance(sup, dict) else ""))


def _cells(line):
    """The cells of a table row of the text: stripped, `\\|` read as `|`; empty for a line that is not a row."""
    if not line.lstrip().startswith("|"):
        return []
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def _row_at(lines, ident):
    """The index of the first table row whose first cell (without the arrows that mark a child) is `ident`; None when there is none."""
    for n, ln in enumerate(lines):
        c = _cells(ln)
        if c and c[0].lstrip("\u21b3 ") == ident:
            return n
    return None


def _scan_hashes(data):
    return {s for _, s in _walk(data) if _isstr(s) and HEX64.match(s)}


FIXED_HEADS = ("ID", "What", "Kind", "State", "Concerns")
COLUMNS = 4               # D11: at most this many `shown` labels are columns of a table


def _header_cells(work, at):
    """The header cells of the table that the row at index `at` of `work` is in (the nearest line above that starts `| ID | What`)."""
    for n in range(at, -1, -1):
        c = _cells(work[n])
        if c[:2] == ["ID", "What"]:
            return c
    return None


def _proposal_kids(items):
    """4.1 (A5): {parent ID: [proposed children]}. A child is an item in state `proposed` whose `group` is the ID of another item of the same
    part (work or legend); it is no row of its own, and its parent's line under the table ends with `Proposals: <ID>, <ID>`. Not a child:
    a proposed item that is a parent itself, or whose parent is one of these proposed children."""
    out = {}
    for flag in (False, True):
        part = [i for i in items if (i.get("legend") is True) == flag]
        ids = {i["id"] for i in part}
        cands = [i for i in part if i.get("state") == "proposed" and _isstr(i.get("group")) and i["group"] in ids and i["group"] != i["id"]]
        cand_ids = {i["id"] for i in cands}
        parents = {i["group"] for i in part if _isstr(i.get("group"))}
        for i in cands:
            if i["group"] not in cand_ids and i["id"] not in parents:
                out.setdefault(i["group"], []).append(i)
    return out


def _item_line_checks(it, work, rep, kids=()):
    """D11, C1: each `shown` row is a cell of the item's row under the column of its label, or is on the line `<ID>: ...` under the table;
    an item with `beside` rows or a recommendation has such a line and it ENDS with `Why: <because>` (a recommendation) and the `beside`
    rows, each `label: text` with its text cut as in 17.3, all joined by `; `; what comes before is `shown` rows of the item, in order."""
    r = "17.3"
    iid = it["id"]
    shown = [f"{x.get('label')}: {x.get('text')}" for x in it.get("shown") or [] if isinstance(x, dict)] \
        if isinstance(it.get("shown"), list) else []
    tail = []
    if it.get("recommended") is True and _isstr(it.get("because")):
        tail.append("Why: " + it["because"])
    if isinstance(it.get("beside"), list) and all(isinstance(b, dict) for b in it["beside"]):
        tail += [_beside_part(b) for b in it["beside"]]
    base = list(tail)
    if kids:
        tail.append("Proposals: " + ", ".join(f"{k['id']}: {_beside_shown(str(k.get('text')))}" for k in kids))
    row_ = _row_at(work, iid)          # 4.1 (A4): the line is under the table of the item's row: before the next heading, lane or table
    stop = next((n for n in range(row_ + 1, len(work)) if work[n].startswith("*") or work[n] == LEGEND_HEADING), len(work)) if row_ is not None else len(work)
    mine = [x for x in work[(row_ + 1 if row_ is not None else 0):stop] if x.startswith(f"{iid}: ") and not x.lstrip().startswith("|")]
    if tail:
        ends = ["; ".join(tail)]
        if kids:                                            # 5.2 H3: a line of 5.1, with the bare IDs, is still read
            ends.append("; ".join([*base, "Proposals: " + ", ".join(k["id"] for k in kids)]))
        ok = []
        for x in mine:
            end = next((e for e in ends if x.endswith(e)), None)
            if end is None:
                continue
            rest = x[len(iid) + 2:len(x) - len(end)]
            for piece in shown:
                if rest.startswith(piece + "; "):
                    rest = rest[len(piece) + 2:]
            if rest == "":
                ok.append(x)
        if not ok:
            rep.hard(r, f"item {iid!r} has beside rows or is a recommendation: `What to do` has no line `ID: label: text; ...` directly under its table, ending with its Why, beside rows and proposals")
        else:
            mine = ok
    at = _row_at(work, iid)
    head = _header_cells(work, at) if at is not None else None
    for x in it.get("shown") or [] if isinstance(it.get("shown"), list) else []:
        if not isinstance(x, dict) or at is None or not _isstr(x.get("label")) or not _isstr(x.get("text")):
            continue
        cells = _cells(work[at])
        col = head.index(x["label"]) if head and x["label"] in head else None
        if col is not None and col < len(cells) and cells[col] == x["text"]:
            continue
        if head is None and x["text"] in cells:                      # a table whose header is not `| ID | What |`: the layout is the module's own
            continue
        if not any(f"{x['label']}: {x['text']}" in line for line in mine):
            rep.hard(r, f"the shown row {x['label']!r} of item {iid!r} is neither a column of its table nor on the line under the table")


def _table_and_lane_checks(items, work, rep):
    """D11: no table has more than four columns of `shown` labels. D6: a lane is a line `*<lane>*`; an item with a lane is listed under the
    last such line above its row, an item with none is not under one (a group heading `**..**` or the legend heading ends a lane; an item
    grouped under another item is listed with it)."""
    r = "17.3"
    for ln in work:
        c = _cells(ln)
        if c[:2] == ["ID", "What"] and sum(1 for h in c if h not in FIXED_HEADS) > COLUMNS:
            rep.hard(r, f"a table has more than {COLUMNS} columns of `shown` labels: the others go on the line under the table")
    ids = {i["id"] for i in items}
    lanes = {i["lane"] for i in items if _isstr(i.get("lane"))}
    heads = {i["group"] for i in items if _isstr(i.get("group")) and i["group"] not in ids}
    marks = []
    for n, ln in enumerate(work):
        if ln == LEGEND_HEADING or (ln.startswith("**") and ln.endswith("**") and ln[2:-2] in heads):
            marks.append((n, None))
        elif len(ln) > 2 and ln[0] == "*" and ln[-1] == "*" and ln[1] != "*" and ln[1:-1] in lanes:
            marks.append((n, ln[1:-1]))
    for it in items:
        if _isstr(it.get("group")) and it["group"] in ids and it["group"] != it["id"]:
            continue
        n = _row_at(work, it["id"])
        if n is None:
            continue
        above = [m for m in marks if m[0] < n]
        under = above[-1][1] if above else None
        want = it.get("lane") if _isstr(it.get("lane")) else None
        if under != want:
            rep.hard(r, f"item {it['id']!r} is " + (f"not listed under its lane `*{want}*`" if want else "listed under a lane though it has none"))


def _text_checks(data, text, rep, skip=None):
    """What the text above the block must show of the data (17.3, R14). Problems only, in `rep`."""
    r = "17.3"
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    # the first line and the module line
    if not lines or lines[0] != "# " + str(data.get("headline")):
        rep.hard(r, "the first line of the text is not `# ` and the headline")
    if len(lines) < 3 or lines[1] != "" or lines[2] != _module_line(data):
        rep.hard(r, "the second paragraph is not `Module <token> <version>. Case <case or none>. Made <made_at or time not given>.`")
    # the headings: each exactly once, in order
    at = {}
    for k, h in enumerate(HEADINGS):
        found = [i for i, ln in enumerate(lines) if ln == h]
        if not found:
            rep.hard(r, f"the heading {h!r} is missing from the text")
        elif len(found) > 1:
            rep.hard(r, f"the heading {h!r} is printed more than once")
        else:
            at[k] = found[0]
    ordered = [at[k] for k in sorted(at)]
    if ordered != sorted(ordered):
        rep.hard(r, "the section headings are not in the contract's order")
    starts = sorted((at[k], k) for k in at)
    body = {}
    for n, (pos, k) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        body[k] = "\n".join(lines[pos + 1:end])
    # section 2
    attention = [x for x in data.get("for_a_person") or [] if isinstance(x, dict) and x.get("kind") == ATTENTION]
    if 0 in body:
        sec2 = body[0].split("\n")
        marks = [n for n, x in enumerate(sec2) if x == ATTENTION_HEADING]
        if len(marks) > 1 or bool(marks) != bool(attention):
            rep.hard(r, f"`{ATTENTION_HEADING}` is printed once when something asks for attention, and not otherwise")
        elif marks and [x for x in sec2[marks[0] + 1:] if x != ""] != [f"{x.get('from')} {x.get('id')}: {x.get('text')}" for x in attention]:
            rep.hard(r, f"under `{ATTENTION_HEADING}` there is one line `<module> <ID>: <text>` for each row for attention, and nothing else")
    for row in data.get("for_a_person") or []:
        if isinstance(row, dict) and row.get("kind") != ATTENTION and _isstr(row.get("text")) and 0 in body:
            if not _has(body[0], _with_items(row["text"], row.get("items"))) or not _has_id(body[0], row.get("id")):
                rep.hard(r, f"for_a_person row {row.get('id')!r} is not in `Needs a person`" + (" with its items after its text" if row.get("items") else ""))
    # section 3
    items = [i for i in data.get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))]
    sec3 = body.get(1, "")
    where = {}
    kids_of = _proposal_kids(items)
    kid_ids = {k["id"] for ks in kids_of.values() for k in ks}
    for it in items:
        m = re.search(r"(?<![\w.-])" + re.escape(it["id"]) + ID_AFTER, sec3)
        if not m:
            if it.get("state") == "retired" and 4 in body and _has_id(body[4], it["id"]):
                continue
            rep.hard(r, f"item {it['id']!r} is not in `What to do`" + (" nor in `What changed since the last one`" if it.get("state") == "retired" else ""))
            continue
        where[it["id"]] = m.start()
        if it["id"] in kid_ids:                       # 4.1 (A5): named on its parent's line, nothing more is printed of it in section 3
            if not any(x.startswith(f"{g}: ") and "Proposals: " in x and _has_id(x.split("Proposals: ")[-1], it["id"])
                       for g in [it["group"]] for x in sec3.split("\n")):
                rep.hard(r, f"the proposed item {it['id']!r} is not named on the `Proposals:` part of the line of the item {it['group']!r} it is grouped under")
            continue
        if _isstr(it.get("text")) and not _has(sec3, it["text"]):
            rep.hard(r, f"the text of item {it['id']!r} is not in `What to do`")
        if isinstance(it.get("concerns"), list) and it["concerns"] and all(_isstr(x) for x in it["concerns"]):      # C12
            at_row = _row_at(sec3.split("\n"), it["id"])
            if at_row is None or ", ".join(it["concerns"]) not in _cells(sec3.split("\n")[at_row]):
                rep.hard(r, f"the concerns of item {it['id']!r} are not the cell `Concerns` of its row")
        for row in it.get("shown") if isinstance(it.get("shown"), list) else []:
            if isinstance(row, dict) and _isstr(row.get("text")) and _isstr(row.get("label")) and not (_has(sec3, row["text"]) and _has(sec3, row["label"])):
                rep.hard(r, f"the shown row {row['label']!r} of item {it['id']!r} is not in `What to do`")
        _item_line_checks(it, sec3.split("\n"), rep, kids_of.get(it["id"], ()))
        g = it.get("group")
        if _isstr(g) and g != it["id"]:
            if g in {i["id"] for i in items}:
                if g in where and where[g] > m.start():
                    rep.hard(r, f"item {it['id']!r} is not printed under the item {g!r} it is grouped under")
            elif not _has(sec3, g):
                rep.hard(r, f"the group {g!r} of item {it['id']!r} is not shown in `What to do`")
    _table_and_lane_checks(items, sec3.split("\n"), rep)
    for a in data.get("assumptions") or []:
        if isinstance(a, dict) and _isstr(a.get("id")) and 2 in body:
            if not _has_id(body[2], a["id"]):
                rep.hard(r, f"assumption {a['id']!r} is not in `Assumptions`")
            else:
                for k in ("text", "stands_for"):
                    if _isstr(a.get(k)) and not _has(body[2], a[k]):
                        rep.hard(r, f"the {k} of assumption {a['id']!r} is not in `Assumptions`")
    if 3 in body:                       # C5: a gap is printed once; those for a person are in section 2, and a last line counts them
        sec5 = body[3].split("\n")
        person = [g for g in data.get("gaps") or [] if isinstance(g, dict) and g.get("for") == "person"]
        for g in person:
            if _isstr(g.get("id")) and _row_at(sec5, g["id"]) is not None:
                rep.hard(r, f"gap {g['id']!r} is for a person: it is printed in `Needs a person` and not again in `Gaps`")
        line = f'{len(person)} gap(s) for a person are listed under "Needs a person".'
        if [x for x in sec5 if re.fullmatch(r'[0-9]+ gap\(s\) for a person are listed under "Needs a person"\.', x)] != ([line] if person else []):
            rep.hard(r, "the last line of `Gaps` says how many gaps for a person are listed under `Needs a person`, exactly when there are any")
    for g in data.get("gaps") or []:
        if isinstance(g, dict) and _isstr(g.get("id")) and 3 in body and g.get("for") != "person":
            if not _has_id(body[3], g["id"]):
                rep.hard(r, f"gap {g['id']!r} is not in `Gaps`")
            else:
                for k in ("closes", "text"):
                    if _isstr(g.get(k)) and not _has(body[3], g[k]):
                        rep.hard(r, f"the {k} of gap {g['id']!r} is not in `Gaps`")
                if _isstr(g.get("text")) and _ids_list(g.get("items")) and not _has(body[3], _with_items(g["text"], g["items"])):
                    rep.hard(r, f"the items of gap {g['id']!r} are not printed after its text in `Gaps`")
    # sections 6 to 8: what the data holds, shown
    if 4 in body:
        for c in data.get("changes") or []:
            if isinstance(c, dict) and _isstr(c.get("item")) and not _has_id(body[4], c["item"]):
                rep.hard(r, f"the change of {c['item']!r} is not in `What changed since the last one`")
        for p in data.get("proposed") or []:
            if isinstance(p, dict) and _isstr(p.get("id")):
                if not _has_id(body[4], p["id"]):
                    rep.hard(r, f"proposed {p['id']!r} is not in `What changed since the last one`")
                elif _isstr(p.get("text")) and not _has(body[4], p["text"]):
                    rep.hard(r, f"the text of proposed {p['id']!r} is not in `What changed since the last one`")
    if 5 in body:
        for q in data.get("asked") or []:
            if isinstance(q, dict) and _isstr(q.get("id")):
                if not _has_id(body[5], q["id"]):
                    rep.hard(r, f"asked {q['id']!r} is not in `Asked of other modules`")
                else:
                    for k in ("question", "module"):
                        if _isstr(q.get(k)) and not _has(body[5], q[k]):
                            rep.hard(r, f"the {k} of asked {q['id']!r} is not in `Asked of other modules`")
    if 6 in body:
        for x in data.get("read") or []:
            if isinstance(x, dict) and _isstr(x.get("id")):
                if not _has_id(body[6], x["id"]):
                    rep.hard(r, f"the read row {x['id']!r} is not in `What it was built from`")
                elif _isstr(x.get("effect")) and not _has(body[6], x["effect"]) and x["effect"] != "nothing-to-change":
                    rep.note(r, f"the effect of read row {x['id']!r} is not in `What it was built from`")
        for x in data.get("unused") or []:
            if isinstance(x, dict) and _isstr(x.get("name")):
                if not _has(body[6], x["name"]):
                    rep.hard(r, f"the unused input {x['name']!r} is not in `What it was built from`")
                elif _isstr(x.get("why")) and not _has(body[6], x["why"]):
                    rep.hard(r, f"why {x['name']!r} was not used is not in `What it was built from`")
                elif "count" in x and not _has(body[6], _unused_name(x)):
                    rep.hard(r, f"the count and the names of the unused row {x['name']!r} are not in `What it was built from`")
        for row in data.get("suggested_timing") or []:
            if isinstance(row, dict) and _isstr(row.get("text")):
                if not _has(body[6], row["text"]):
                    rep.hard(r, "a suggested timing is not in `What it was built from`")
                elif _isstr(row.get("label")) and _norm(row["label"]).lower() not in _norm(body[6]).lower():
                    rep.hard(r, "a suggested timing is printed without its label")
        for b in data.get("built_from") or []:
            if isinstance(b, dict) and _isstr(b.get("name")) and not _has(body[6], b["name"]):
                rep.hard(r, f"the input {b['name']!r} is not in `What it was built from`")
    if 6 in body:                                     # C15: the arguments are recorded in section 8 as one line
        args = data.get("arguments")
        sec8 = body[6].split("\n")
        if isinstance(args, dict) and args:
            def shown_(v):
                return ("true" if v else "false") if isinstance(v, bool) else ", ".join(shown_(x) for x in v) if isinstance(v, list) else str(v)
            line = "Arguments: " + "; ".join(f"{k}: {shown_(args[k])}" for k in sorted(args)) + "."
            if line not in sec8:
                rep.hard(r, "`What it was built from` records the arguments as the line `Arguments: name: value; ...`")
        elif any(x.startswith("Arguments: ") for x in sec8):
            rep.hard(r, "`What it was built from` records arguments that the data does not hold")
    # no hash above section 8 (the strings of a carried row are exempt: 17.8)
    cut = at.get(6, at.get(7, len(lines)))
    above8 = "\n".join(lines[:cut])
    for string in sorted(skip or (), key=len, reverse=True):
        above8 = above8.replace(string, "\x00").replace(string.replace("|", "\\|"), "\x00")
    known = {h.lower() for h in _scan_hashes(data)}
    for m in re.finditer(r"(?<![0-9A-Fa-f])[0-9a-fA-F]{7,}(?![0-9A-Fa-f])", above8):
        tok = m.group(0).lower()
        if len(tok) >= 32 or any(h.startswith(tok) for h in known):
            rep.hard(r, "a hash or hash prefix is printed above `What it was built from`")
            break
    # the legend goes after the work (17.3, A1): structure only
    legend_ids = {i["id"] for i in items if i.get("legend") is True}
    work = sec3.split("\n")
    marks = [n for n, ln in enumerate(work) if ln == LEGEND_HEADING]
    if len(marks) > 1 or bool(marks) != bool(legend_ids):
        rep.hard(r, f"`{LEGEND_HEADING}` is printed once when there are legend items, and not otherwise")
    elif marks:
        for it in items:
            row = _row_at(work, it["id"])
            if row is not None and (it["id"] in legend_ids) != (row > marks[0]):
                rep.hard(r, f"the legend is printed after the work: {it['id']!r} is on the wrong side of `{LEGEND_HEADING}`")
    # proposed things are under the sub-heading for proposals, never among the changes or as applied (17.8, A2): structure only
    changed = body.get(4, "").split("\n")
    sup = data.get("supersedes")                      # C8: the heading of what was not carried, and a row for each item
    nc_marks = [n for n, ln in enumerate(changed) if ln.startswith(NOT_CARRIED_HEADING)]
    if 4 in body:
        if not isinstance(sup, dict):
            if nc_marks:
                rep.hard(r, f"`{NOT_CARRIED_HEADING}` is printed only by a document that supersedes one")
        elif len(nc_marks) != 1 or changed[nc_marks[0]] != f"{NOT_CARRIED_HEADING} {sup.get('name')}":
            rep.hard(r, f"`{NOT_CARRIED_HEADING} <name>` is printed once in `What changed since the last one` by a document that supersedes one")
        else:
            block = changed[nc_marks[0] + 1:]
            block = block[:next((n for n, ln in enumerate(block) if ln.startswith("### ")), len(block))]
            for x in data.get("not_carried") or []:
                if isinstance(x, dict) and _isstr(x.get("item")) and _row_at(block, x["item"]) is None:
                    rep.hard(r, f"{x['item']!r} is not carried and is not a row under `{NOT_CARRIED_HEADING}`")
        docs_ = [x for x in data.get("incorporates") or [] if isinstance(x, dict)] if isinstance(data.get("incorporates"), list) else []
        t_marks = [(n, ln) for n, ln in enumerate(changed) if ln.startswith(NOT_TAKEN_HEADING)]          # D10
        if [ln for _, ln in t_marks] != [f"{NOT_TAKEN_HEADING} {x.get('name')}" for x in docs_]:
            rep.hard(r, f"`{NOT_TAKEN_HEADING} <name>` is printed once in `What changed since the last one` for each incorporated document, and not otherwise")
        else:
            for (n, _), x in zip(t_marks, docs_):
                block = changed[n + 1:]
                block = block[:next((k for k, ln in enumerate(block) if ln.startswith("### ")), len(block))]
                for y in data.get("not_taken_in") or []:
                    if isinstance(y, dict) and y.get("from") == x.get("sha256") and _isstr(y.get("item")) and _row_at(block, y["item"]) is None:
                        rep.hard(r, f"{y['item']!r} was not taken in and is not a row under `{NOT_TAKEN_HEADING} {x.get('name')}`")
        inside = False                                # the block of old items is not a list of changes or proposals
        for n, ln in enumerate(changed):
            if ln.startswith(NOT_CARRIED_HEADING) or ln.startswith(NOT_TAKEN_HEADING):
                inside = True
            elif ln.startswith("### "):
                inside = False
            if inside:
                changed[n] = ""
    proposed_rows = [p for p in data.get("proposed") or [] if isinstance(p, dict) and _isstr(p.get("id"))]
    pmarks = [n for n, ln in enumerate(changed) if ln == PROPOSED_HEADING]
    if 4 in body:
        if len(pmarks) > 1 or bool(pmarks) != bool(proposed_rows):
            rep.hard(r, f"`{PROPOSED_HEADING}` is printed once when something is proposed, and not otherwise")
        elif pmarks:
            for p in proposed_rows:
                row = _row_at(changed, p["id"])
                if row is None or row < pmarks[0]:
                    rep.hard(r, f"proposed {p['id']!r} is not under `{PROPOSED_HEADING}` in `What changed since the last one`")
            held = {p["id"] for p in proposed_rows} | {i["id"] for i in items if i.get("state") == "proposed"}
            for ident in sorted(held):
                row = _row_at(changed, ident)
                if row is not None and row < pmarks[0]:
                    rep.hard(r, f"{ident!r} is only proposed but is printed among the changes")
    for it in items:
        if it.get("state") == "proposed":
            row = _row_at(work, it["id"])
            if row is not None and "proposed" not in _cells(work[row]):
                rep.hard(r, f"item {it['id']!r} is proposed but its row does not say so")
    # two screens: a note, never a problem (R12); the legend is not counted (A1)
    stop = at.get(4, len(lines))
    shown = lines[:stop]
    while shown and not shown[-1].strip():
        shown.pop()
    used, skipped, inside = 0, 0, False
    for k, x in enumerate(shown):
        if x == LEGEND_HEADING:
            inside = True
        if k == at.get(2):
            inside = False
        n = max(1, math.ceil(len(x) / SCREEN_WIDTH))
        if inside:
            skipped += n
        else:
            used += n
    if used > 2 * SCREEN_LINES:
        rep.note(r, f"sections 1 to 5 take {used} screen lines: more than two screens of {SCREEN_LINES} lines of {SCREEN_WIDTH} characters"
                 + (f" (the legend, {skipped} lines, is not counted)" if skipped else ""))


def check_text(data, text):
    """What the text above the block must show of the data. Problems only."""
    rep = _Rep()
    if not isinstance(data, dict):
        return ["17.3 there is no data to check the text against"]
    try:
        skip = set()
        _scannable(data, "", skip)
        _text_checks(data, text, rep, skip)
        _text_leaks(data, text, rep, _machine_names(), skip)
    except Exception as e:  # a hostile shape must not raise
        rep.hard("17.3", "the text could not be checked: " + e.__class__.__name__)
    return rep.out()[0]


# ---- what must not appear ---------------------------------------------------------------------------------------------

def _machine_names():
    names = set()
    try:
        names.add(getpass.getuser())
    except Exception:
        pass
    try:
        names.add(os.uname().nodename)
    except (AttributeError, OSError):
        pass
    return {n for n in names if len(n) >= 4 and n.casefold() not in NAME_STOPLIST}


def _scannable(value, path, skip):
    """(path, string) of every string 17.8 scans: not `made_at`, the hashes, an input's `name`, nor anything in a row that
    carries `carried: true` (R8); those strings go into `skip`."""
    found = []
    if isinstance(value, dict):
        if value.get("carried") is True:
            skip.update(s for _, s in _walk(value) if _isstr(s))
            return found
        for k, v in value.items():
            if k in ("made_at", "sha256", "text_sha256", "input"):
                continue
            if k == "name":
                skip.update(s for _, s in _walk(v) if _isstr(s))
                continue
            if k in ("not_carried", "not_taken_in") and isinstance(v, list):          # C8, D10: the old item's own words, carried
                for row in v:
                    skip.update(s for _, s in _walk(row) if _isstr(s))
                continue
            if k == "beside" and isinstance(v, list):               # C1: handed-in text: carried, as given and as printed
                for row in v:
                    skip.update(s for _, s in _walk(row) if _isstr(s))
                    if isinstance(row, dict) and _isstr(row.get("text")):
                        skip.add(_beside_shown(row["text"]))
                continue
            found += _scannable(v, f"{path}.{k}" if path else k, skip)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            found += _scannable(v, f"{path}[{i}]", skip)
    elif _isstr(value):
        found.append((path, value))
    return found


def _leaks(pairs, made_at, names, rep, clock=True):
    r = "17.8"
    for where, value in pairs:
        scrub = FAMILY_NAME.sub(" ", value)
        if made_at:
            scrub = scrub.replace(made_at, " ").replace(_compact(made_at) or made_at, " ")
        if PATH.search(scrub):
            rep.hard(r, f"{where} holds an absolute path")
        if clock and (CLOCK.search(scrub) or COMPACT.search(scrub)):
            rep.hard(r, f"{where} holds a clock time that is not made_at")
        for n in names:
            if re.search(r"(?<![A-Za-z0-9])" + re.escape(n) + r"(?![A-Za-z0-9])", scrub, re.I):
                rep.hard(r, f"{where} names the machine or the account this checker runs on")


def _data_leaks(data, rep, names):
    skip = set()
    pairs = _scannable(data, "", skip)
    _leaks(pairs, data.get("made_at"), names, rep)
    return skip


def _text_leaks(data, text, rep, names, skip=None):
    if skip is None:
        skip = set()
        _scannable(data, "", skip)
    made = data.get("made_at")                            # each is replaced by a character that joins no token (17.12.24), but never inside made_at (Q1)
    keep = [k for k in (made, (_compact(made) or made) if made else None) if isinstance(k, str) and k]
    pieces = re.split("(" + "|".join(re.escape(k) for k in sorted(set(keep), key=len, reverse=True)) + ")", text) if keep else [text]
    for n in range(0, len(pieces), 2):
        for s in sorted(skip, key=len, reverse=True):
            pieces[n] = pieces[n].replace(s, "\x00").replace(s.replace("|", "\\|"), "\x00")
    text = "".join(pieces)
    _leaks([("the text", text)], data.get("made_at"), names, rep)


# ---- check_file ------------------------------------------------------------------------------------------------------

def _file_checks(path, reg):
    rep = _Rep()
    data, above, problems, bare = _open_doc(path)
    rep.p.update(problems)
    if data is None:
        return rep, None
    _check_data(data, reg, rep, os.path.basename(path))
    names = _machine_names()
    skip = _data_leaks(data, rep, names)
    if bare:
        rep.note("17.3", "only the data block was given: the text cannot be checked")
    else:
        trep = _Rep()
        _text_checks(data, above, trep, skip)
        _text_leaks(data, above, trep, names, skip)
        if _hex(data.get("text_sha256")) and _sha(above.encode("utf-8")) != data["text_sha256"]:
            trep.demote()
            rep.note("17.3", "the text was changed by hand: it does not match text_sha256; the data is still used")
        rep.p |= trep.p
        rep.n |= trep.n
    if reg is not None and isinstance(data.get("items"), list):
        for lib_kind in sorted({(str(data.get("library")), str(i.get("kind"))) for i in data["items"] if isinstance(i, dict) and i.get("legend") is not True}):
            if reg.shape(*lib_kind) is None:
                rep.note("17.7", f"the kind {lib_kind[1]!r} of {lib_kind[0]!r} has no ID shape in the registry: its IDs were not shape-checked")
    if reg is None and data.get("items"):
        rep.note("17.3", "no registry was given: the shape of an ID, a module token and a record's schema were not checked")
    return rep, data


def check_file(path, registry=None):
    """17.8 from the file alone. Returns (problems, notes), sorted lists of lines."""
    try:
        reg, bad = _registry(registry)
        if bad:
            return [bad], []
        return _file_checks(path, reg)[0].out()
    except Exception as e:  # never raises
        return [f"UNREADABLE the file could not be checked: {e.__class__.__name__}"], []


# ---- inputs -----------------------------------------------------------------------------------------------------------

class _Input:
    """One input as this checker reads it. kind is one of INPUT_KINDS; `leaf` is the kind a member of a folder is."""

    def __init__(self, name, path=None):
        self.name, self.path = name, path
        self.rel = name         # E4: a member of a folder is named by its path relative to the folder, `/` between the parts
        self.kind, self.hash = "unusable", None
        self.value = None       # the record, the catalogue, the answer or the data of a document
        self.lines = []         # the lines of a text
        self.members = []       # the family records of a folder: its whole tree, to depth 4 (E4)
        self.files = []         # a folder: [relative name, file hash] of EVERY regular file under it (5.1)
        self.edited = False     # a document whose text was changed by hand
        self.fault = False      # a folder cut at a limit or holding a record that cannot be read
        self.missing = False

    def row(self):
        out = {"name": self.name, "kind": self.kind, "sha256": self.hash}
        if self.kind == "folder":
            out["members"] = len(self.files)
        if self.is_view():
            out["view_of"] = self.value["view_of"]
        return out

    def is_view(self):
        return self.kind == "phase-document" and isinstance(self.value, dict) and "view_of" in self.value


def _plain(value):
    """A TOML value as JSON types only: a float becomes its text, a date or time its ISO text."""
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def _load_file(path, reg):
    """One file as an input. A record is recognised by its suffix, `.json` or `.toml`; any other text is the owner's text."""
    inp = _Input(os.path.basename(os.path.normpath(path)), path)
    cap = SIZE_LIMITS["catalogue"] if path.lower().endswith((".json", ".toml")) else SIZE_LIMITS["phase-document"]
    raw, err = _read_bytes(path, cap)
    if raw is None:
        inp.missing = err == "not a file or does not exist"
        return inp
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        inp.hash = _sha(raw)
        return inp
    if "\x00" in text:
        inp.hash = _sha(raw)
        return inp
    unusable = _sha(raw)
    low = inp.name.lower()
    if low.endswith((".json", ".toml")):
        try:
            if low.endswith(".json"):
                rec = _parse(text)
            elif tomllib is None or _depth_text(text) > MAX_DEPTH:
                raise ValueError("unreadable")
            else:
                rec = _plain(tomllib.loads(text))
        except Exception:
            inp.hash = unusable
            return inp
        schema = rec.get("schema") if isinstance(rec, dict) else None
        if not _isstr(schema) or schema == SCHEMA or (reg is not None and schema not in reg.schemas):
            inp.hash = unusable
            return inp
        try:
            inp.hash = _sha(canonical(rec))
        except ValueError:
            inp.hash = unusable
            return inp
        inp.kind = "catalogue" if schema == CATALOGUE_SCHEMA else "answer" if schema == ANSWER_SCHEMA else "record"
        if len(raw) > MAX_RECORD_BYTES and inp.kind != "catalogue":          # D4: only a catalogue may be larger than a record
            inp.kind = "unusable"
            inp.hash = unusable
            return inp
        inp.value = rec
        return inp
    data, above, problems = _read_doc_text(text)
    labelled = any(b["info"] == LABEL for b in _blocks(text.split("\n")))
    problems = problems
    if data is not None and data.get("schema") == SCHEMA:
        try:
            ok = data_hash(data) == data.get("sha256") and not _shape_bad(data)
        except ValueError:
            ok = False
        if ok:
            inp.kind, inp.hash, inp.value = "phase-document", data["sha256"], data
            inp.edited = _sha(above.encode("utf-8")) != data.get("text_sha256")
            return inp
        inp.hash = unusable
        return inp
    if labelled:                      # a labelled block that did not give a whole phase document: not a document, not text (C10)
        inp.hash = unusable
        return inp
    if len(raw) > SIZE_LIMITS["text"]:
        inp.hash = unusable
        return inp
    inp.kind, inp.hash = "text", unusable
    inp.lines = text.split("\n")
    return inp


def _shape_bad(data):
    """Whether the data of a document handed in cannot be used: a key, a type or a row of 17.3 that is wrong."""
    rep = _Rep()
    for k in TOP_KEYS:
        if k not in data:
            return True
    if any(k not in TOP_KEYS and k not in OPTIONAL_KEYS for k in data):
        return True
    if ("view_of" in data) != ("view_for" in data) or any(k in data and not _isstr(data[k]) for k in VIEW_KEYS):
        return True
    if (data.get("supersedes") is not None) != ("not_carried" in data) or ("arguments" in data and not isinstance(data["arguments"], dict)):
        return True
    if bool(data.get("incorporates")) != ("not_taken_in" in data):
        return True
    for k in ("incorporates", "not_carried", "not_taken_in"):
        if k in data and (not isinstance(data[k], list) or any(not _spec(rep, "x", k, row, k) for row in data[k])):
            return True
    if data.get("supersedes") is not None and not _spec(rep, "x", "supersedes", data["supersedes"], "supersedes"):
        return True
    for key in SPECS:
        if key in ("revised_from", "supersedes", "rests_on", "cause") or key not in data:
            continue
        if not isinstance(data[key], list):
            return True
        for row in data[key]:
            _spec(rep, "x", key, row, key)
    for c in [*data.get("changes", []), *data.get("proposed", [])]:
        if isinstance(c, dict):
            _spec(rep, "x", "cause", c.get("cause"), "cause")
            for more in c.get("also") if isinstance(c.get("also"), list) else []:
                _spec(rep, "x", "cause", more, "cause")
    for it in data.get("items", []):
        if isinstance(it, dict) and isinstance(it.get("rests_on"), list):
            for row in it["rests_on"]:
                _spec(rep, "x", "rests_on", row, "rests_on")
        if isinstance(it, dict):
            for row in it.get("shown") if isinstance(it.get("shown"), list) else []:
                _spec(rep, "x", "shown", row, "shown")
            for row in it.get("beside") if isinstance(it.get("beside"), list) else []:
                _spec(rep, "x", "beside", row, "beside")
            if isinstance(it.get("measure"), dict):
                _spec(rep, "x", "measure", it["measure"], "measure")
                if isinstance(it["measure"].get("target"), dict):
                    _spec(rep, "x", "target", it["measure"]["target"], "target")
    if data.get("revised_from") is not None:
        _spec(rep, "x", "revised_from", data["revised_from"], "revised_from")
    for k, types in (("schema", str), ("library", str), ("version", str), ("headline", str), ("text_sha256", str), ("sha256", str)):
        if k in data and not _isinst(data[k], types):
            return True
    for k in ("case", "made_at"):
        if k in data and data[k] is not None and not _isstr(data[k]):
            return True
    return bool(rep.p)


def _left(name):
    """Names a version-control or editor tool leaves: they start with `.`, or are a `__pycache__` folder. Skipped, never counted (17.4, 5.1)."""
    return name.startswith(".") or name == "__pycache__"


def _tree(path):
    """([relative names with `/`, sorted], the number of files deeper than the limit) of the regular files under a folder. A link is neither read
    nor entered; a file directly in the folder is at level 1."""
    names, deep = [], 0
    todo = [(path, "", 1)]
    while todo:
        here, prefix, level = todo.pop()
        try:
            listing = sorted(os.listdir(here))
        except OSError:
            continue
        for entry in listing:
            full = os.path.join(here, entry)
            if _left(entry) or os.path.islink(full):
                continue
            if os.path.isdir(full):
                if level < MAX_DEPTH_TREE:
                    todo.append((full, prefix + entry + "/", level + 1))
                else:
                    deep += sum(1 for _, ds, fs in os.walk(full) for f in fs if not _left(f) and not any(_left(d) for d in ds))
            elif os.path.isfile(full):
                names.append(prefix + entry)
    return sorted(names), deep


def _load_input(path, reg):
    if os.path.isdir(path):
        inp = _Input(os.path.basename(os.path.normpath(path)), path)
        if not os.access(path, os.R_OK | os.X_OK):
            inp.missing = True
            return inp
        names, deep = _tree(path)
        if len(names) > MAX_MEMBERS or deep:
            inp.fault = True
        listing = []
        for member in names[:MAX_MEMBERS]:
            child = _load_file(os.path.join(path, member), reg)
            child.rel = member
            if child.hash is None:                      # not read at all: too large, or unreadable
                inp.fault = True
                continue
            listing.append([member, child.hash])
            if child.kind in ("phase-document", "record", "catalogue", "answer"):
                inp.members.append(child)
        inp.kind, inp.hash, inp.files = "folder", _sha(canonical(sorted(listing))), sorted(listing)
        return inp
    return _load_file(path, reg)


def _leaves(inputs):
    for inp in inputs:
        yield inp
        yield from inp.members


def _line_ids(inp):
    return {line_id(x) for x in inp.lines if x.strip()}


def _row_ids(rec, reg=None):
    """The citable IDs of the rows a record holds (17.4): for each list the registry names for the record's schema, the text of each
    row's ID key, and `<row>#<key>` where the row has a `key`. Given no registry, the list `row` and its key `row`."""
    out = set()
    if not isinstance(rec, dict):
        return out
    for list_key, id_key in (reg.citable(rec.get("schema")) if reg is not None else [("row", "row")]):
        rows = rec.get(list_key)
        for x in rows if isinstance(rows, list) else []:
            if isinstance(x, dict) and _isstr(x.get(id_key)):
                key = x.get("key")
                out.add(f"{x[id_key]}#{key}" if _isstr(key) and key else x[id_key])
    return out


def _held_ids(inp, reg=None):
    """The IDs an input holds: the items of a document, the line IDs of a text, the items of a catalogue, the `id` of a record
    (a phase-issue/1 also `iss-` and 12 hex digits of its hash); for a folder those of its members."""
    if inp.kind == "folder":
        out = set()
        for m in inp.members:
            out |= _held_ids(m, reg)
        return out
    if inp.kind == "phase-document":
        return {i["id"] for i in inp.value.get("items", []) if isinstance(i, dict) and _isstr(i.get("id"))}
    if inp.kind == "text":
        return _line_ids(inp)
    if inp.kind == "catalogue":
        return {i["id"] for i in inp.value.get("items", []) if isinstance(i, dict) and _isstr(i.get("id"))}
    out = {inp.value["id"]} if isinstance(inp.value, dict) and _isstr(inp.value.get("id")) else set()
    out |= _row_ids(inp.value, reg)
    if isinstance(inp.value, dict) and inp.value.get("schema") == ISSUE:
        out.add(_lesson_id(inp.hash))
    return out


def _recs(inp, schema):
    return [x for x in _leaves([inp]) if x.kind == "record" and x.value.get("schema") == schema]


def _about(rec):
    a = rec.get("about")
    return a if isinstance(a, dict) else {}


def _token_of(reg, word):
    mod = reg.find(word) if reg is not None and isinstance(word, str) else None
    return mod["token"] if mod else word


def _lessons_for(token, leaves, reg):
    """E1 (a): [(input, item, the document's library token)]: every item, whatever its state, of a handed-in phase document of ANOTHER module that
    carries `for` = this module's token (or an alias)."""
    out = []
    for i in leaves:
        if i.kind == "phase-document" and isinstance(i.value, dict):
            lib = _token_of(reg, i.value.get("library"))
            if lib != token:
                out += [(i, it, lib) for it in i.value.get("items") or []
                        if isinstance(it, dict) and _isstr(it.get("for")) and _token_of(reg, it["for"]) == token]
    return out


def _asks_of(item):
    """5.2 H1: what an item that is `for` a module asks of it: `change`, else `attention`."""
    return "change" if item.get("asks") == "change" else "attention"


# ---- does a decision count (revision 6, docs/revision-6.md section 4), written here from that text alone ----------------------------

def _authority(leaves):
    """([(list record, its hash)], [level record]) among the inputs."""
    lists, levels = [], []
    for x in leaves:
        if x.kind == "record" and isinstance(x.value, dict):
            if x.value.get("schema") == ACTIONS:
                lists.append((x.value, x.hash))
            elif x.value.get("schema") == LEVEL:
                levels.append(x.value)
    return lists, levels


def _level_in_force(listing, levels, when):
    """The level word in force at `when` (the decision's made_at): the newest level record not later than it; none, a word the list does not hold,
    or no usable time: the list's lowest."""
    words = [w for w in listing.get("levels") if _isstr(w)] if isinstance(listing.get("levels"), list) else []
    if not words:
        return None
    if not _when(when):
        return words[0]
    earlier = [lv for lv in levels if _when(lv.get("made_at")) and lv["made_at"] <= when]
    if not earlier:
        return words[0]
    pick = sorted(earlier, key=lambda lv: (lv["made_at"], _sha(canonical(lv))))[-1]
    return pick["level"] if _isstr(pick.get("level")) and pick["level"] in words else words[0]


def _entry_fits(entry, lib, kind, change, reg, restraint):
    """Whether an entry's keys (library, about_kind, change) fit an item. A restraint is the cautious one: where what it asks cannot be told
    (the item's kind or change is not known) it applies; an action is the other way round: it does not."""
    want = entry.get("library", "*")
    if want != "*":
        a, b = reg.find(want) if reg is not None and _isstr(want) else None, reg.find(lib) if reg is not None and _isstr(lib) else None
        if not (restraint and (a is None or b is None)) and (a is None or a is not b):
            return False
    for key, have in (("about_kind", kind), ("change", change)):
        if key in entry:
            if restraint and (have is None or not _isstr(entry[key])):
                continue
            if not _isstr(entry[key]) or entry[key] != have:
                return False
    return True


def _entry_usable(entry, words, reg):
    return (isinstance(entry, dict) and _token(entry.get("id")) and entry.get("decision") in ACTION_DECISION_WORDS
            and entry.get("tell") in TELL_WORDS and entry.get("from_level") in words
            and (entry.get("library") == "*" or (_isstr(entry.get("library")) and reg is not None and reg.find(entry["library"]) is not None))
            and _isstr(entry.get("role")) and (entry["role"] == "*" or _token(entry["role"]))
            and all(k not in entry or (_line(entry[k]) and len(entry[k]) <= 100) for k in ("about_kind", "change"))
            and _line(entry.get("checked_by")))


_PLAIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+-]{0,39}")


def _decision_faults(rec, reg):
    """The faults of a decision record as a record (the checks of `check_record`), a list; empty when it is whole."""
    rep = _Rep()
    _check_decision(rec, rep, reg)
    return sorted(rep.p)


def _say(word):
    """A level word or an id as a reason shows it: itself where it is plain; None where it is not (the reason is then not compared word for word)."""
    return word if _isstr(word) and _PLAIN.fullmatch(word) else None


def _delegation(rec, lib, kinds, change, leaves, reg):
    """(whether the decision counts, the action entry that allows it or None, the level in force or None, the reason or None where it holds a word the
    checker does not repeat): the nine steps, in order. `kinds`: the kinds of the items the row concerns (6.1, P1), a list."""
    if _principal(rec.get("by")) == "person":
        return True, None, None, "a person decided"
    lists, levels = _authority(leaves)
    if not lists:
        return False, None, None, "no list of authorized actions was handed in"
    under = rec.get("under") if isinstance(rec.get("under"), dict) else {}
    named = [lst for lst, digest in lists if _isstr(under.get("actions")) and lst.get("id") == under["actions"] and under.get("actions_sha256") == digest]
    if not named:
        return False, None, None, "the decision names no list among the inputs: it has no `under`, or the list's id or hash is not one handed in"
    listing = named[0]
    if _principal(listing.get("issued_by")) != "person":
        return False, None, None, "the list was not issued by a person: it counts for nothing"
    words = [w for w in listing.get("levels") if _isstr(w)] if isinstance(listing.get("levels"), list) else []
    for rst in listing.get("restraint") if isinstance(listing.get("restraint"), list) else []:
        if not isinstance(rst, dict):
            return False, None, None, "a restraint applies that only a person can read (it is not a table)"
        if any(_entry_fits(rst, lib, k, change, reg, True) for k in (kinds or [None])):
            rid = _say(rst.get("id")) if _token(rst.get("id")) else "?"
            if rid is None:
                return False, None, None, None
            return False, None, None, (f"the restraint {rid} applies: never" if rst.get("never") is True
                                       else f"a restraint applies that only a person can read ({rid})")
    entry = next((e for e in listing.get("action") if isinstance(e, dict) and e.get("id") == under.get("entry")), None) \
        if isinstance(listing.get("action"), list) else None
    if entry is None:
        return False, None, None, "the entry the decision names is not in the list"
    if not _entry_usable(entry, words, reg):
        return False, None, None, None
    eid = _say(entry.get("id"))
    if entry["decision"] not in ("either", rec.get("decision")):
        return False, None, None, f"the entry {eid} does not match: decision" if eid else None
    if "about_kind" in entry and not kinds:
        return False, None, None, f"the entry {eid} does not match: about_kind (the item the row concerns could not be told)" if eid else None
    for k in kinds or [None]:
        if not _entry_fits(entry, lib, k, change, reg, False):
            for key, have in (("library", None), ("about_kind", k), ("change", change)):
                if key == "library":
                    if not _entry_fits({"library": entry.get("library", "*")}, lib, None, None, reg, False):
                        return False, None, None, f"the entry {eid} does not match: library" if eid else None
                elif key in entry and entry[key] != have:
                    return False, None, None, f"the entry {eid} does not match: {key}" if eid else None
            return False, None, None, None
    if entry["role"] != "*" and entry["role"] != rec.get("as_role"):
        return False, None, None, f"the entry {eid} does not match: role" if eid else None
    level = _level_in_force(listing, levels, rec.get("made_at"))
    if level is None or words.index(level) < words.index(entry["from_level"]):
        lw, fw = _say(level), _say(entry["from_level"])
        return False, None, None, (f"the level in force, {lw}, is below {fw}, the lowest level the entry {eid} allows" if lw and fw and eid else None)
    if under.get("level") != level:
        return False, None, None, "the decision names a level that was not in force"
    return True, entry, level, (f"allowed by {eid} at level {_say(level)}" if eid and _say(level) else None)


def _known_items(data, token, leaves, reg):
    """{ID: kind} of the items of this document and of the documents of this module among the inputs."""
    known = {}
    for leaf in leaves:
        if leaf.kind == "phase-document" and isinstance(leaf.value, dict) and reg is not None and reg.find(leaf.value.get("library")) is reg.find(token):
            known.update({i.get("id"): i.get("kind") for i in leaf.value.get("items") or [] if isinstance(i, dict)})
    known.update({i.get("id"): i.get("kind") for i in data.get("items") or [] if isinstance(i, dict)})
    return known


def _concerned(data, rec, lessons, token, known):
    """The IDs of the EXISTING items the row a decision is about concerns (6.1, P1): a decision about an item of this module: that item. About a lesson:
    (1) each entry `<token>:<ID>` of its `concerns` that names a known item; else (2) the item of the row the lesson became here."""
    ab = _about(rec)
    if ab.get("library") == token:
        return [ab["item"]] if ab.get("item") in known else []
    lesson = next((it for _, it, lib in lessons if ab.get("library") == lib and ab.get("item") == it.get("id")), None)
    if lesson is None:
        return []
    found = []
    for c in lesson.get("concerns") if isinstance(lesson.get("concerns"), list) else []:
        if _isstr(c) and ":" in c:
            head, ident = c.split(":", 1)
            if head == token and ident in known and ident not in found:
                found.append(ident)
    if found:
        return found
    for row in data.get("changes") or []:
        if isinstance(row, dict) and any(isinstance(c, dict) and c.get("kind") == "decision" and c.get("id") == rec.get("id")
                                         for c in [row.get("cause"), *(row.get("also") if isinstance(row.get("also"), list) else [])]):
            return [row["item"]] if row.get("item") in known else []
    for row in data.get("proposed") or []:
        if isinstance(row, dict) and any(isinstance(c, dict) and c.get("kind") == "lesson" and c.get("id") == lesson.get("id")
                                         for c in [row.get("cause"), *(row.get("also") if isinstance(row.get("also"), list) else [])]):
            ident = row.get("item") or row.get("id")
            return [ident] if ident in known else []
    return []


def _counted(data, rec, lessons, token, leaves, reg, item_id=False):
    """(counts, entry, level, reason) for a decision read by this document. `item_id` is accepted and ignored: the items are found as P1 says."""
    known = _known_items(data, token, leaves, reg)
    kinds = [known[i] for i in _concerned(data, rec, lessons, token, known) if _isstr(known.get(i))]
    lesson = next((it for _, it, lib in lessons if _about(rec).get("library") == lib and _about(rec).get("item") == it.get("id")), None)
    change = next((r.get("text") for r in (lesson or {}).get("shown") or [] if isinstance(r, dict) and r.get("label") == "Change"), None) \
        if isinstance((lesson or {}).get("shown"), list) else None
    return _delegation(rec, token, kinds, change, leaves, reg)


def _lesson_hit(lessons, about):
    """E1 (c): a decision's `about` names a lesson item addressed to this module: the lesson's library and the item's ID."""
    return any(about.get("library") == lib and about.get("item") == it.get("id") for _, it, lib in lessons)


def check_with_inputs(path, input_paths, registry=None):
    """17.8 given the inputs. Includes everything check_file says. Returns (problems, notes)."""
    try:
        reg, bad = _registry(registry)
        if bad:
            return [bad], []
        inputs = []
        seen = set()
        for p in input_paths:
            one = _load_input(p, reg)
            if one.missing:
                continue
            key = (one.name, one.hash, one.kind)
            if key not in seen:
                seen.add(key)
                inputs.append(one)
        inputs.sort(key=lambda i: (i.name, i.hash or "", i.kind))
        rep, data = _file_checks(path, reg)
        for p in input_paths:
            if not os.path.exists(p):
                rep.p.add(f"UNREADABLE the input {os.path.basename(os.path.normpath(p))!r} does not exist or cannot be read")
        if data is not None and isinstance(data.get("items"), list):
            _with_inputs(data, inputs, reg, rep)
        return rep.out()
    except Exception as e:  # never raises
        return [f"UNREADABLE the file could not be checked against its inputs: {e.__class__.__name__}"], []


def _lesson_reads(data, token, reg, lessons, leaves, rep):
    """E1 (e): every lesson addressed to this module has a `read` row (kind lesson, the document's hash, the item's ID); a LEARN document handed
    in that holds nothing for it has ONE row `none-for-this-module`; no other read row names a handed-in document."""
    if "view_of" in data:
        return
    held = {}
    for x in data.get("read") or []:
        if isinstance(x, dict) and x.get("kind") == "lesson":
            held.setdefault((x.get("input"), x.get("id")), []).append(x)
    for inp, it, lib in lessons:
        if (inp.hash, it.get("id")) not in held:
            rep.hard("17.4", f"the lesson {it.get('id')!r} of {inp.name!r} is addressed to this module and is not under read")
        elif _asks_of(it) == "attention":                      # 5.2 H1: read once as noted; nothing is put up for a decision
            row = held[(inp.hash, it.get("id"))][0]
            if row.get("effect") != "noted" or row.get("from") != lib or row.get("text") != it.get("text"):
                rep.hard("17.4", f"the lesson {it.get('id')!r} of {inp.name!r} asks for attention: it is read once with the effect noted, with its sender and its text")
        elif any(x.get("effect") == "noted" for x in held[(inp.hash, it.get("id"))]):
            rep.hard("17.4", f"the lesson {it.get('id')!r} of {inp.name!r} asks for a change: it is not only noted")
    if any("asks" not in it for _, it, _ in lessons) and not any(isinstance(a, dict) and a.get("stands_for") == NO_ASKS for a in data.get("assumptions") or []):
        rep.hard("17.4", "an item for this module says nothing of what it asks, and no assumption says it was read as attention (5.2 H1)")
    addressed = {(i.hash, it.get("id")) for i, it, _ in lessons}
    addressed_docs = {i.hash for i, _, _ in lessons}
    docs = {i.hash: i for i in leaves if i.kind == "phase-document" and isinstance(i.value, dict) and i.hash}
    for h, inp in sorted(docs.items()):
        none = [x for (k, _), rows in held.items() if k == h for x in rows if x.get("effect") == "none-for-this-module"]
        if _token_of(reg, inp.value.get("library")) == LESSON_MODULE != token and h not in addressed_docs:
            if len(none) != 1:
                rep.hard("17.4", f"{inp.name!r} holds nothing for this module: ONE read row with the effect none-for-this-module says so")
        elif none:
            rep.hard("17.4", f"{inp.name!r} has a read row none-for-this-module, and is not a document of {LESSON_MODULE} that holds nothing for this module")
    for (k, ident), rows in held.items():
        if k in docs and (k, ident) not in addressed and any(x.get("effect") != "none-for-this-module" for x in rows):
            rep.hard("17.4", f"the read row {ident!r} names an item of {docs[k].name!r} that is not addressed to this module")


def _with_inputs(data, inputs, reg, rep):
    r = "17.8"
    leaves = list(_leaves(inputs))
    lib = data.get("library")
    token = (reg.find(lib) or {}).get("token", lib) if reg is not None else lib
    by_hash = {}
    for i in leaves:
        if i.hash:
            by_hash.setdefault(i.hash, i)
    built = [b for b in data.get("built_from") or [] if isinstance(b, dict)]
    asked = {q.get("id") for q in data.get("asked") or [] if isinstance(q, dict)}
    view = "view_of" in data
    key = lambda b: (b.get("name"), b.get("kind"), b.get("sha256"), b.get("members"), b.get("view_of"))
    # D9: an answer is recorded as `answer-<asked id>.json` whether it was handed in (a file of any name) or asked for directly (no file)
    answer_rows = {b.get("sha256") for b in built if b.get("kind") == "answer"}
    answer_files = {i.hash for i in inputs if i.kind == "answer" and i.hash}
    have = {key(b) for b in built}
    want = {key(i.row()) for i in inputs if i.hash}
    for k in sorted(want - have, key=str):
        if not (k[1] == "answer" and k[2] in answer_rows):
            rep.hard(r, f"the input {k[0]!r} has no row in built_from: one row per input (name, kind, sha256, members)")
    answered = {(a.get("asked"), a.get("input")) for a in data.get("answers") or [] if isinstance(a, dict)}
    for k in sorted({key(b) for b in built} - want, key=str):
        m = re.fullmatch(r"answer-(.+)\.json", k[0]) if _isstr(k[0]) else None
        if k[1] == "answer" and m and m.group(1) in asked:
            if (m.group(1), k[2]) not in answered:
                rep.hard(r, f"built_from names {k[0]!r}, an answer to a question, and `answers` has no row for it")
        elif not (k[1] == "answer" and k[2] in answer_files):
            rep.hard(r, f"built_from names {k[0]!r}, which matches no input handed in")
    # the earlier document: the newest of this module among the inputs
    incorporated = {x.get("sha256") for x in data.get("incorporates") or [] if isinstance(x, dict)} if isinstance(data.get("incorporates"), list) else set()
    docs = sorted((i for i in leaves if i.kind == "phase-document" and not i.is_view() and i.hash not in incorporated and
                   ((reg.find(i.value.get("library")) or {}).get("token", i.value.get("library")) if reg is not None
                    else i.value.get("library")) == token),
                  key=lambda i: (i.value.get("made_at") or "", i.hash), reverse=True)
    rev = data.get("revised_from")
    sup = data.get("supersedes")
    old = None
    superseded, others = None, docs[1:]
    if isinstance(sup, dict):                           # C8: the superseded document is read, not revised; the others are earlier
        hit = [d for d in docs if (d.hash, d.name) == (sup.get("sha256"), sup.get("name"))]
        if not hit:
            rep.hard("17.4", "supersedes is not a document of this module among the inputs")
        else:
            superseded, others = hit[0], [d for d in docs if d is not hit[0]]
    elif docs and rev is None:
        rep.hard("17.4", "an earlier document of this same module is among the inputs but revised_from is null")
    elif docs:
        if isinstance(rev, dict) and (rev.get("sha256"), rev.get("name")) != (docs[0].hash, docs[0].name):
            rep.hard("17.4", "revised_from is not the newest document of this module among the inputs (by made_at)")
        else:
            old = docs[0].value
    elif rev is not None:
        rep.hard("17.4", "revised_from is not a document of this module among the inputs")
    for earlier in [x for x in (old, superseded.value if superseded is not None else None) if x is not None]:        # E10: a document of another case
        if _isstr(data.get("case")) and _isstr(earlier.get("case")) and data["case"] != earlier["case"] \
                and not any(isinstance(g, dict) and g.get("for") == "hub" for g in data.get("gaps") or []):
            rep.note("17.4", SAME_CASE + ", and no gap for the hub says so")
    named = {}
    for u in data.get("unused") or []:
        if isinstance(u, dict):
            named.setdefault(u.get("name"), []).append(u)

    several = [u for u in data.get("unused") or [] if isinstance(u, dict) and isinstance(u.get("names"), list) and _isint(u.get("count"))]
    lessons = _lessons_for(token, leaves, reg)

    def listed(name, fault, why, role=None):
        if not any(bool(u.get("fault")) == fault and (role is None or u.get("role") == role) for u in named.get(name, [])) and \
                not any(bool(u.get("fault")) == fault and (role is None or u.get("role") == role) and (name in u["names"] or u["count"] > len(u["names"]))
                        for u in several):                 # E5 (a): one row may stand for several inputs
            rep.hard("17.4", f"{name!r} ({why}) is not listed under unused with fault: {str(fault).lower()}")

    beside_inputs = {b.get("input") for it in data.get("items") or [] if isinstance(it, dict) and isinstance(it.get("beside"), list)
                     for b in it["beside"] if isinstance(b, dict)}
    for d in others:
        listed(d.rel, False, "an earlier document of this module", "earlier")
    for i in leaves:
        if i.kind == "unusable" or i.edited or (i.kind == "folder" and i.fault):
            listed(i.rel, True, "it could not be used, was cut at a limit or had its text changed by hand")
        if i.kind == "record":
            schema = i.value.get("schema")
            if schema == OUTCOME and token != "eval" and i.hash not in beside_inputs and not view:
                listed(i.rel, False, "an outcome goes to EVAL")
            if schema == DECISION and (_about(i.value).get("library") == token or _lesson_hit(lessons, _about(i.value))):
                if _decision_faults(i.value, reg):                       # 6.1 P6: not asked of the rule: unused with fault: true; no read row
                    listed(i.rel, True, "a decision that is not well formed")
                    if any(isinstance(x, dict) and x.get("kind") == "decision" and x.get("id") == i.value.get("id") for x in data.get("read") or []):
                        rep.hard("17.4", f"the decision {i.value.get('id')!r} is not well formed and has a read row")
                else:
                    ok_, _e, _l, why_ = _counted(data, i.value, lessons, token, leaves, reg)
                    if not ok_:
                        listed(i.rel, False, "a decision that counts for nothing")
                        if why_ is not None and not any(isinstance(u, dict) and not u.get("fault") and u.get("why") == "counts for nothing: " + why_
                                                        for u in named.get(i.rel, [])):          # 6.1 P5: the reason, word for word
                            rep.hard("17.4", f"{i.rel!r} counts for nothing and its unused row does not carry the reason: {why_}")
    twice = {}
    for i in leaves:
        if i.kind == "record" and i.value.get("schema") in (PROPOSAL, DECISION):
            if not _token(i.value.get("id")):
                listed(i.rel, True, "its id is empty or not a plain token: it is reported and not used")
            else:
                twice.setdefault(i.value["id"], []).append(i)
    for ident, holders in twice.items():
        if len(holders) > 1:
            for i in holders:
                listed(i.rel, False, "its id is also another record's: neither is used")
    reads = {(x.get("kind"), x.get("id")) for x in data.get("read") or [] if isinstance(x, dict)}
    for i in leaves:
        if i.kind == "record" and i.value.get("schema") == DECISION and _decision_faults(i.value, reg):
            continue
        if i.kind == "record" and i.value.get("schema") == DECISION and _token(i.value.get("id")) and \
                (_about(i.value).get("library") == token or _lesson_hit(lessons, _about(i.value))) and len(twice.get(i.value["id"], [])) == 1 \
                and ("decision", i.value["id"]) not in reads:
            rep.hard("17.4", f"the decision {i.value['id']!r} is not under read")
        elif i.kind == "record" and i.value.get("schema") == DECISION and _token(i.value.get("id")) and not view and \
                (_about(i.value).get("library") == token or _lesson_hit(lessons, _about(i.value))) and len(twice.get(i.value["id"], [])) == 1:
            ok, entry, level, why = _counted(data, i.value, lessons, token, leaves, reg)      # revision 6: counts, and carries `under` when it is under an entry
            row = next(x for x in data.get("read") or [] if isinstance(x, dict) and x.get("kind") == "decision" and x.get("id") == i.value["id"])
            if ok == (row.get("effect") == "counts-for-nothing"):
                rep.hard("17.4", f"the decision {i.value['id']!r} " + ("counts and is read as counting for nothing" if ok else "counts for nothing and is not read so"))
            if row.get("under") != ({"entry": entry["id"], "level": level} if entry else None):
                rep.hard("17.4", f"the read row of the decision {i.value['id']!r} carries `under` (the entry and the level) exactly when it counts under an entry")
    _lesson_reads(data, token, reg, lessons, leaves, rep)                      # E1 (e): a read row for each lesson addressed to this module
    # rests_on
    held = {}
    for i in leaves:
        if i.hash:
            held.setdefault(i.hash, set()).update(_held_ids(i, reg))
    old_items = {i["id"]: i for i in (old or {}).get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))}
    new_items = {i["id"]: i for i in data.get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))}
    opaque = {h for i in by_hash.values() if i.kind == "folder" for _, h in i.files if h not in held}      # 5.2 H4: a file this checker cannot read
    said = []
    for iid, it in new_items.items():
        for x in it.get("rests_on") or []:
            if not isinstance(x, dict):
                continue
            if "member" in x and x.get("input") in held:            # D8: the input is the folder, the member a record of it that holds the id
                folder = by_hash.get(x["input"])
                if folder is None or folder.kind != "folder" or x["member"] not in {h for _, h in folder.files}:
                    rep.hard(r, f"item {iid!r} rests on a member that is not a record of the folder its input names")
                elif x["member"] in opaque:                         # 5.2 H4: only that the folder holds a file with that hash is checked
                    if not said:
                        rep.note(r, OPAQUE_NOTE)
                        said.append(1)
                    continue
                elif x.get("id") not in held.get(x["member"], set()):
                    rep.hard(r, f"item {iid!r} rests on {x.get('id')!r}, which the member it names does not hold")
            if x.get("input") in held:
                if x.get("id") not in held[x["input"]]:
                    rep.hard(r, f"item {iid!r} rests on {x.get('id')!r}, which its input does not hold")
                up = by_hash.get(x["input"])
                if up is not None and up.kind == "phase-document" and it.get("state") != "proposed":
                    row = next((u for u in up.value.get("items", []) if isinstance(u, dict) and u.get("id") == x.get("id")), None)
                    if row is not None and row.get("state") == "proposed":
                        rep.hard(r, f"item {iid!r} rests on {x.get('id')!r}, which is only proposed there: never relied on")
            elif old is not None:
                if x not in ((old_items.get(iid) or {}).get("rests_on") or []):
                    rep.hard(r, f"item {iid!r} rests on {x.get('id')!r} of an input never handed in (and not carried from revised_from)")
            else:
                rep.note(r, f"item {iid!r} rests on an input that is not handed in, and revised_from is not among the inputs")
    if superseded is not None:                          # C8: not_carried is exactly the current items of the old document nothing rests on
        rested = {x.get("id") for it in new_items.values() for x in it.get("rests_on") or [] if isinstance(x, dict) and x.get("input") == sup.get("sha256")}
        want = {i["id"]: i for i in superseded.value.get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))
                and i.get("state") == "current" and i.get("legend") is not True and i["id"] not in rested
                and i["id"] not in new_items}                 # E7: an item that appears again under the same ID is carried, whatever its hash
        have = {x.get("item"): x for x in data.get("not_carried") or [] if isinstance(x, dict)}
        for iid in sorted(want):
            if iid not in have:
                rep.hard("17.8", f"{iid!r} was current in the superseded document and nothing rests on it: not_carried has no row for it")
            elif have[iid].get("text") != want[iid].get("text"):
                rep.hard("17.8", f"the text of not_carried {iid!r} is the old item's text")
        for iid in sorted(i for i in have if _isstr(i)):
            if iid not in want:
                rep.hard("17.8", f"not_carried holds {iid!r}, which is not a current item of the superseded document that nothing rests on"
                         + (" and does not appear again under the same ID" if iid in new_items else ""))
        every_id = set().union(*held.values()) if held else set()
        for x in have.values():
            if x.get("why") in ("done-by-record", "superseded-by-decision") and x.get("by") not in every_id:
                rep.hard("17.8", f"not_carried {x.get('item')!r} names, in `by`, a record or decision that was not handed in")
    for x in data.get("incorporates") or []:            # C8: an incorporated document was handed in (or is carried from revised_from)
        if not isinstance(x, dict):
            continue
        hit = by_hash.get(x.get("sha256"))
        if hit is not None:
            if hit.kind != "phase-document" or hit.name != x.get("name"):
                rep.hard("17.8", f"incorporates names {x.get('name')!r}, which is not the phase document handed in with that name and hash")
        elif old is None or x not in (old.get("incorporates") or []):
            rep.hard("17.8", f"incorporates names {x.get('name')!r}, which was never handed in (and is not carried from revised_from)")
        if hit is not None and hit.kind == "phase-document":      # D10: built from and used, never `unused`; not_taken_in is exactly what nothing rests on
            if any(isinstance(u, dict) and u.get("name") == hit.name and u.get("role") == "earlier" for u in data.get("unused") or []):
                rep.hard("17.8", f"{hit.name!r} is incorporated: it is not listed under unused")
            rested = {y.get("id") for it in new_items.values() for y in it.get("rests_on") or [] if isinstance(y, dict) and y.get("input") == x.get("sha256")}
            want = {i["id"]: i for i in hit.value.get("items") or [] if isinstance(i, dict) and _isstr(i.get("id"))
                    and i.get("state") == "current" and i.get("legend") is not True and i["id"] not in rested}
            have = {y.get("item"): y for y in data.get("not_taken_in") or [] if isinstance(y, dict) and y.get("from") == x.get("sha256")}
            for iid in sorted(want):
                if iid not in have:
                    rep.hard("17.8", f"{iid!r} is current in {x.get('name')!r} and nothing rests on it: not_taken_in has no row for it")
                elif have[iid].get("text") != want[iid].get("text"):
                    rep.hard("17.8", f"the text of not_taken_in {iid!r} is the old item's text")
            for iid in sorted(i for i in have if _isstr(i)):
                if iid not in want:
                    rep.hard("17.8", f"not_taken_in holds {iid!r}, which is not a current item of {x.get('name')!r} that nothing rests on")
    # beside (C1): what a row names was handed in, or is carried from revised_from
    for iid, it in new_items.items():
        for b in it.get("beside") if isinstance(it.get("beside"), list) else []:
            if not isinstance(b, dict) or b.get("label") == SAME_ITEM_LABEL:                 # 6.1 P3: checked with the document
                continue
            if b.get("input") in held:
                if "id" in b and b["id"] not in held[b["input"]]:
                    rep.hard(r, f"item {iid!r} has a beside row for {b['id']!r}, which its input does not hold")
            elif b.get("input") in answer_rows:                    # D9: an answer asked for directly is named by its row of built_from
                pass
            elif old is None or b not in ((old_items.get(iid) or {}).get("beside") or []):
                rep.hard(r, f"item {iid!r} has a beside row whose input was never handed in (and is not carried from revised_from)")
    # changes: exactly the difference
    rows = {}
    for c in [] if view else data.get("changes") or []:
        if isinstance(c, dict) and _isstr(c.get("item")):
            rows.setdefault(c["item"], c.get("change"))
    if old is not None and not view:
        expected = {}
        for iid in old_items:
            if iid not in new_items:
                rep.hard("17.5", f"item {iid!r} of revised_from is gone: items are retired, never dropped")
        for iid, it in new_items.items():
            was = old_items.get(iid)
            if it.get("state") == "proposed":
                if was is not None and was.get("state") != "proposed":
                    rep.hard("17.5", f"item {iid!r} was {was.get('state')} and is proposed again: a proposal leaves an item untouched")
            elif was is None:
                expected[iid] = "retired" if it.get("state") == "retired" else "added"
            elif was.get("state") == "retired" and it.get("state") != "retired":
                rep.hard("17.4", f"item {iid!r} was retired and is back: an id is never reused")
            elif was.get("sha256") != it.get("sha256") or was.get("state") != it.get("state"):
                if it.get("state") == "retired" and was.get("state") != "retired":
                    expected[iid] = "retired"
                elif was.get("state") == "proposed":
                    expected[iid] = "added"
                else:
                    expected[iid] = "changed"
        for iid, word in sorted(expected.items()):
            if iid not in rows:
                rep.hard("17.5", f"{iid!r} differs from revised_from ({word}) and has no row in changes")
            elif rows[iid] != word:
                rep.hard("17.5", f"the row for {iid!r} says {rows[iid]!r}, the difference is {word!r}")
        for iid in rows:
            if iid not in expected and iid in new_items:
                rep.hard("17.5", f"the row for {iid!r} in changes is not a real difference from revised_from")
    # causes
    decisions_in = [a.value for a in leaves if a.kind == "record" and a.value.get("schema") == DECISION]
    ctx = (data, leaves)
    old_proposed = [p for p in (old or {}).get("proposed") or []]
    for table in ("changes", "proposed"):
        for row in [] if (view and table == "changes") else data.get(table) or []:
            if not isinstance(row, dict):
                continue
            iid = row.get("item") if table == "changes" else (row.get("item") or row.get("id"))
            more = row.get("also") if isinstance(row.get("also"), list) else []
            for cause in [row.get("cause"), *more]:
                if not isinstance(cause, dict) or not isinstance(cause.get("kind"), str) or cause.get("kind") == "argument":
                    continue
                holder = by_hash.get(cause.get("input"))
                holders = [holder, *holder.members] if holder is not None else []
                if not holders and cause.get("input") in opaque:     # 5.2 H4: a file of a folder this checker cannot read
                    if not said:
                        rep.note(r, OPAQUE_NOTE)
                        said.append(1)
                    continue
                if not holders:
                    if not (table == "proposed" and old is not None and row in old_proposed):
                        rep.hard("17.5", f"the cause of {iid!r} is not among the inputs")
                    continue
                _cause_with_inputs(iid, row, cause, table == "changes", holders, token, old_items, decisions_in, asked, rep, reg, new_items, lessons, ctx)


def _cause_with_inputs(iid, row, cause, applied, holders, token, old_items, decisions_in, asked, rep, reg=None, new_items=None, lessons=(), ctx=None):
    r = "17.5"
    data_, leaves_ = ctx
    kind, ref, change = cause.get("kind"), cause.get("id"), row.get("change")
    docs = [h for h in holders if h.kind == "phase-document"]
    if kind == "upstream-item":
        holds = any(ref in _held_ids(h, reg) for h in docs)
        states = [u.get("state") for h in docs for u in h.value.get("items", []) if isinstance(u, dict) and u.get("id") == ref]
        mine = {x.get("id") for x in (new_items.get(iid) or {}).get("rests_on") or [] if isinstance(x, dict)} if new_items else set()
        if change == "retired" and states and all(st == "retired" for st in states):
            if ref not in mine and ref not in {x.get("id") for x in (old_items.get(iid) or {}).get("rests_on") or [] if isinstance(x, dict)}:
                rep.hard(r, f"{iid!r} is retired for {ref!r}, which it did not rest on")      # C14: a retired upstream item is a cause
        elif change == "retired" and applied:
            if holds:
                rep.hard(r, f"{iid!r} is retired because its input no longer holds {ref!r}, but it still does")
            elif ref not in {x.get("id") for x in (old_items.get(iid) or {}).get("rests_on") or [] if isinstance(x, dict)}:
                rep.hard(r, f"{iid!r} is retired for {ref!r}, which it did not rest on")
        elif not holds:
            rep.hard(r, f"the cause of {iid!r} names {ref!r}, which its input does not hold")
    elif kind == "decision":
        recs = [h.value for h in holders if h.kind == "record" and h.value.get("schema") == DECISION and h.value.get("id") == ref]
        if not recs:
            rep.hard(r, f"the cause of {iid!r} is a decision its input does not hold")
        else:
            if (_about(recs[0]).get("item") != iid or _about(recs[0]).get("library") != token) and not _lesson_hit(lessons, _about(recs[0])):
                rep.hard(r, f"the decision cited for {iid!r} is about another item")
            ok, entry, level, _why = _counted(data_, recs[0], lessons, token, leaves_, reg, iid)
            if applied and not ok:
                rep.hard(r, f"{iid!r} follows a decision that does not count: it counts for nothing")
            elif applied and entry is not None:                 # revision 6: the list and the entry are named in `also`
                under = recs[0].get("under") if isinstance(recs[0].get("under"), dict) else {}
                if not any(isinstance(c, dict) and c.get("kind") == "record" and c.get("input") == under.get("actions_sha256")
                           and c.get("id") == entry["id"] for c in (row.get("also") if isinstance(row.get("also"), list) else [])):
                    rep.hard(r, f"{iid!r} follows a decision made under {entry['id']!r}: `also` names the list and the entry")
    elif kind == "proposal":
        recs = [h.value for h in holders if h.kind == "record" and h.value.get("schema") == PROPOSAL and h.value.get("id") == ref]
        if not recs:
            rep.hard(r, f"the cause of {iid!r} is a proposal its input does not hold")
        else:
            becomes = recs[0].get("becomes") if isinstance(recs[0].get("becomes"), dict) else {}
            if applied and _principal(recs[0].get("taken_by")) != "person":
                rep.hard(r, f"{iid!r} follows a proposal that no person took: it stays proposed")
            if applied and change == "retired":
                rep.hard(r, f"a taken proposal makes an item: it is no reason to retire {iid!r}")
            if becomes.get("library") != token or (becomes.get("id") and becomes["id"] != iid and applied):
                rep.hard(r, f"the proposal cited for {iid!r} is for another item")
    elif kind == "lesson":
        if any(it.get("id") == ref and inp.hash == cause.get("input") and _asks_of(it) == "attention" for inp, it, _ in lessons):
            rep.hard(r, f"{iid!r} is made from a lesson that asks only for attention: nothing is proposed or changed from it (5.2 H1)")
        if not any(ref in _held_ids(h, reg) for h in holders if h.kind == "record") and not any(
                h.hash == inp.hash and ref == it.get("id") for h in holders for inp, it, _ in lessons):
            rep.hard(r, f"the lesson {ref!r} cited for {iid!r} is not in its input")
        if applied and not any(                                  # E1 (c), revision 6: a decision that COUNTS accepts the item, or decides the lesson
                (_about(d).get("item") == iid and d.get("decision") == "accept" and _about(d).get("library") == token
                 or _about(d).get("item") == ref and d.get("decision") in DECISIONS and _lesson_hit(lessons, _about(d)))
                and _counted(data_, d, lessons, token, leaves_, reg, iid)[0] for d in decisions_in):
            rep.hard(r, f"{iid!r} changed on a lesson with no decision that counts among the inputs: a judgement is only proposed")
    elif kind == "owner-line":
        texts = [h for h in holders if h.kind == "text"]
        if applied and change != "retired":
            rep.hard(r, f"a line of the owner's text is no reason to change {iid!r}: only a retirement; a person's proposal makes items")
        if not texts:
            rep.hard(r, f"the cause of {iid!r} is a line of something that is not the owner's text")
        elif applied and (ref in _line_ids(texts[0]) or ref not in {x.get("id") for x in (old_items.get(iid) or {}).get("rests_on") or [] if isinstance(x, dict)}):
            rep.hard(r, f"{iid!r} is retired for a line its text still holds, or one it never rested on")
    elif kind == "answer":
        if not any(h.kind == "answer" for h in holders):
            rep.hard(r, f"the cause of {iid!r} is an answer that its input is not")
    elif kind in RECORD_CAUSES:
        found = [h for h in holders if h.kind in ("record", "catalogue", "answer")]
        schema = {"outcome": OUTCOME, "issue": ISSUE}.get(kind)
        if schema:
            found = [h for h in found if h.value.get("schema") == schema]
        if kind == "ledger-row":
            found = [h for h in found if ref in _row_ids(h.value, reg)]
        if not found:
            rep.hard(r, f"the cause of {iid!r} names a record its input does not hold ({kind})")
        elif kind != "ledger-row":
            own = found[0].value.get("id")
            if (ref or None) != (own if _isstr(own) else None) and not (kind == "record" and found[0].value.get("schema") == ACTIONS
                                                                       and ref in _row_ids(found[0].value, reg)):       # revision 6: an entry of a list
                rep.hard(r, f"the cause of {iid!r} names {ref!r}: a {kind} cause names the record's own id, or none where it has none")


# ---- records ----------------------------------------------------------------------------------------------------------

def _record_text(path, rep):
    raw, err = _read_bytes(path, MAX_RECORD_BYTES)
    if err:
        rep.p.add(f"UNREADABLE the file cannot be read: {err}")
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        rep.hard("17.4", "the record is not UTF-8 text")
        return None
    if "\x00" in text:
        rep.hard("17.4", "the record is not text")
        return None
    try:
        if _depth_text(text) > MAX_DEPTH:
            raise ValueError("nested too deeply")
        if text.lstrip().startswith("{"):
            rec = _parse(text)
        elif tomllib is None:
            rep.p.add("UNREADABLE TOML needs Python 3.11 or later")
            return None
        else:
            rec = tomllib.loads(text)
    except (ValueError, RecursionError) as e:
        rep.hard("17.4", "the record is not readable: " + _short(e))
        return None
    if not isinstance(rec, dict):
        rep.hard("17.4", "the record is not a table")
        return None
    return _plain(rec)


def _item_ref(rep, rule, ref, where, reg, nullable=False):
    if (ref is None or ref == {}) and nullable:
        return
    if not isinstance(ref, dict):
        rep.hard(rule, f"{where} must name the library, the item's id and its sha256")
        return
    _module_check(rep, reg, ref.get("library"), f"{where}.library", rule)
    if not _token(ref.get("id")):
        rep.hard(rule, f"{where} needs the item's id")
    if not _hex(ref.get("sha256")):
        rep.hard(rule, f"{where} needs the item's own 64-hex sha256")
    for k in ref:
        if k not in ("library", "id", "sha256"):
            rep.hard(rule, f"{where} has the key {k!r}, which the contract does not give it")


def _by_when(rep, rule, rec):
    if _principal(rec.get("by")) is None:
        rep.hard(rule, "`by` is not a principal: `person:`, `model:` or `persona:` and a name")
    if not _when(rec.get("made_at")):
        rep.hard(rule, "made_at is not UTC YYYY-MM-DDTHH:MM:SSZ")


def _evidence(rep, value):
    r = "17.9"
    if not isinstance(value, list):
        rep.hard(r, "evidence is not a list")
        return
    for i, e in enumerate(value):
        if not _isstr(e) or not (HEX64.match(e) or LOCATOR.match(e)) or PATH.search(e) or re.search(r":[/~\\]", e):
            rep.hard(r, f"evidence[{i}] is not a hash or a locator (`name:place`: no white space, no path)")


def _text_key(rep, rule, rec, key, required=True, where=""):
    v = rec.get(key)
    if v is None or v == "":
        if required:
            rep.hard(rule, f"{where}{key} is required")
    elif not _line(v):
        rep.hard(rule, f"{where}{key} is not one line of at most {TEXT_CAP} characters")


def _only(rec, keys, required, rep, rule):
    for k in required:
        if k not in rec:
            rep.hard(rule, f"required key {k!r} is missing")
    for k in rec:
        if k not in keys:
            rep.hard(rule, f"the key {k!r} is not one the record has")


def _check_outcome(rec, rep, reg):
    r = "17.9"
    _item_ref(rep, r, rec.get("item"), "item", reg)
    if rec.get("document") not in (None, "") and not _hex(rec.get("document")):
        rep.hard(r, "document is the 64-hex data hash of the document acted on, or left out")
    res = rec.get("result")
    if res not in RESULTS:
        rep.hard(r, f"result {res!r} is not one of {', '.join(RESULTS)}")
    _text_key(rep, r, rec, "what", required=res in ("done-differently", "partly"))
    vals = rec.get("values", [])
    if not isinstance(vals, list):
        rep.hard(r, "values is not a list of {measure, value, unit, how}")
    else:
        seen = set()
        for i, v in enumerate(vals):
            where = f"values[{i}]"
            if not isinstance(v, dict):
                rep.hard(r, f"{where} is not an object")
                continue
            for k in v:
                if k not in ("measure", "value", "unit", "how"):
                    rep.hard(r, f"{where} has the key {k!r}, which the contract does not give it")
            _text_key(rep, r, v, "measure", where=where + ".")
            _text_key(rep, r, v, "how", where=where + ".")
            _text_key(rep, r, v, "unit", required=False, where=where + ".")
            if _line(v.get("measure")):
                if v["measure"] in seen:
                    rep.note(r, f"{where} repeats the measure {v['measure']!r}: a value is written once")
                seen.add(v["measure"])
            val = v.get("value")
            if not (_isint(val) or (_isstr(val) and _line(val))):
                rep.hard(r, f"{where}.value is a whole number or a text (a decimal is written as text)")
    _evidence(rep, rec.get("evidence", []))
    _by_when(rep, r, rec)
    if "id" in rec and not _token(rec["id"]):
        rep.hard(r, "id, where there is one, is a plain token")
    _only(rec, ("schema", "id", "item", "document", "result", "what", "values", "evidence", "by", "made_at"),
          ("item", "result", "by", "made_at"), rep, r)


def _check_issue(rec, rep, reg):
    r = "17.9"
    _item_ref(rep, r, rec.get("item"), "item", reg, nullable=True)
    _module_check(rep, reg, rec.get("phase"), "phase", r)
    if rec.get("kind") not in ISSUE_KINDS:
        rep.hard(r, f"kind {rec.get('kind')!r} is not one of {', '.join(ISSUE_KINDS)}")
    _text_key(rep, r, rec, "what")
    _by_when(rep, r, rec)
    if "id" in rec and not _token(rec["id"]):
        rep.hard(r, "id, where there is one, is a plain token")
    _only(rec, ("schema", "id", "item", "phase", "kind", "what", "by", "made_at"), ("phase", "kind", "what", "by", "made_at"), rep, r)


def _check_proposal(rec, rep, reg):
    r = "17.4"
    if not _token(rec.get("id")):
        rep.hard(r, "id is a plain token the writer chooses")
    src = rec.get("source")
    if not isinstance(src, dict):
        rep.hard(r, "source must give the file's name and the line's own text")
    else:
        if not (_nofolder(src.get("file")) and len(src["file"]) <= 200):
            rep.hard(r, "source.file is a file's name with no folder path")
        _text_key(rep, r, src, "text", where="source.")
        if src.get("sha256") not in (None, "") and not _hex(src.get("sha256")):
            rep.hard(r, "source.sha256 (a hint) is 64 lower-case hex digits, or left out")
        if "line" in src and not (_isint(src["line"]) and src["line"] >= 0):
            rep.hard(r, "source.line (a hint) is a whole number, or left out")
        for k in src:
            if k not in ("file", "text", "sha256", "line"):
                rep.hard(r, f"source has the key {k!r}, which the contract does not give it")
    bec = rec.get("becomes")
    if not isinstance(bec, dict):
        rep.hard(r, "becomes must be the item it would become, in the library's schema")
    else:
        _module_check(rep, reg, bec.get("library"), "becomes.library", r)
        mod = reg.find(bec.get("library")) if reg is not None else None
        if mod is not None and isinstance(mod.get("kinds"), dict) and mod["kinds"] and bec.get("kind") not in mod["kinds"]:
            rep.hard(r, f"becomes.kind is not an item kind of {mod['token']}")
        elif not _line(bec.get("kind")):
            rep.hard(r, "becomes.kind is one line")
        if bec.get("id") not in (None, "") and not _token(bec["id"]):
            rep.hard(r, "becomes.id is a plain token")
        if mod is not None and bec.get("id") and _isstr(bec.get("kind")):
            shape = reg.shape(mod["token"], bec["kind"])
            if shape is not None and not (_isstr(bec["id"]) and shape.fullmatch(bec["id"])):
                rep.hard(r, f"becomes.id is not of the shape of a {bec['kind']} ID")
        _text_key(rep, r, bec, "text", where="becomes.")
    if _principal(rec.get("by")) is None:
        rep.hard(r, "`by` must be a principal: `person:`, `model:` or `persona:` and a name")
    tb = rec.get("taken_by")
    if tb not in (None, ""):
        if _principal(tb) is None:
            rep.hard(r, "taken_by is a principal, or left empty")
        elif _principal(tb) != "person":
            rep.note(r, "taken_by is not a `person:`: it counts for nothing and the item stays proposed")
    _only(rec, ("schema", "id", "source", "becomes", "by", "taken_by"), ("id", "source", "becomes", "by"), rep, r)


def _check_decision(rec, rep, reg):
    r = "17.4"
    if not _token(rec.get("id")):
        rep.hard(r, "id is a plain token the writer chooses")
    ab = rec.get("about")
    if not isinstance(ab, dict):
        rep.hard(r, "about must name the library, the item, the item's sha256 and, where there is one, the proposal")
    else:
        _module_check(rep, reg, ab.get("library"), "about.library", r)
        if not _token(ab.get("item")):
            rep.hard(r, "about.item is the item's own id")
        if not _hex(ab.get("item_sha256")):
            rep.hard(r, "about.item_sha256 is the item's own 64-hex hash")
        if "proposal" in ab and not _token(ab["proposal"]):
            rep.hard(r, "about.proposal is the id of a proposed row")
        for k in ab:
            if k not in ("library", "item", "item_sha256", "proposal"):
                rep.hard(r, f"about has the key {k!r}, which the contract does not give it")
    dec = rec.get("decision")
    if dec not in DECISIONS:
        rep.hard(r, "decision must be accept or reject")
    _text_key(rep, r, rec, "reason", required=dec == "reject")
    _by_when(rep, r, rec)
    p = _principal(rec.get("by"))
    if p in ("model", "persona"):
        rep.note(r, f"the decision is by a {p}: it counts for nothing and is listed under unused")
    _only(rec, ("schema", "id", "about", "decision", "reason", "by", "made_at", "origin", "as_role", "under"), ("id", "about", "decision", "by", "made_at"), rep, r)
    if "origin" in rec and rec["origin"] not in ORIGIN_WORDS:
        rep.hard(r, f"origin is one of {', '.join(ORIGIN_WORDS)}, or left out")
    if "as_role" in rec and not _token(rec["as_role"]):
        rep.hard(r, "as_role is the role the maker claims: a plain token, or left out")
    if "under" in rec:
        _check_under(rec["under"], rep, r)


def _check_under(under, rep, r):
    if not isinstance(under, dict):
        rep.hard(r, "under is {actions, actions_sha256, entry, level}")
        return
    for k in under:
        if k not in UNDER_KEYS:
            rep.hard(r, f"under has the key {k!r}, which is not one of {', '.join(UNDER_KEYS)}")
    for k in ("actions", "entry"):
        if not _token(under.get(k)):
            rep.hard(r, f"under.{k} is a plain token")
    if not _hex(under.get("actions_sha256")):
        rep.hard(r, "under.actions_sha256 is the list's own 64-hex hash")
    if not (_line(under.get("level")) and len(under["level"]) <= 60):
        rep.hard(r, "under.level is one line: a level word of the list")


def _check_actions(rec, rep, reg):
    """hub-actions/1: form only. What an entry's words mean is read when a decision is counted; an entry with a word this does not know is not
    refused here, it never allows anything. A key it does not know is kept and noted."""
    r = "17.4"
    if not _token(rec.get("id")):
        rep.hard(r, "id is a plain token")
    if _principal(rec.get("issued_by")) is None:
        rep.hard(r, "issued_by is a principal; the list counts for something only when it is a person's")
    _by_when(rep, r, {"by": rec.get("issued_by"), "made_at": rec.get("made_at")})
    lv = rec.get("levels")
    if not (isinstance(lv, list) and 1 <= len(lv) <= 20 and all(_line(w) and len(w) <= 60 for w in lv) and len(set(lv)) == len(lv)):
        rep.hard(r, "levels is a list of one to 20 different level words, lowest first, each one line")
    seen = set()
    for key in ("action", "restraint"):
        rows = rec.get(key, [])
        if not (isinstance(rows, list) and len(rows) <= 200):
            rep.hard(r, f"{key} is a list of at most 200 tables")
            continue
        for n, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                rep.hard(r, f"{key} {n} is a table")
                continue
            if not _token(row.get("id")) or row["id"] in seen:
                rep.hard(r, f"{key} {n}: id is a plain token, held by one entry")
            else:
                seen.add(row["id"])
            for need in ("what", "checked_by"):
                if not _line(row.get(need)):
                    rep.hard(r, f"{key} {n}: {need} is required, one line")
            for k in row:
                if k not in (ACTION_ENTRY_KEYS if key == "action" else RESTRAINT_ENTRY_KEYS):
                    rep.note(r, f"{key} {n}: the key {k!r} is kept and read by nobody")
    for k in rec:
        if k not in ("schema", "id", "issued_by", "made_at", "levels", "action", "restraint"):
            rep.note(r, f"the key {k!r} is not one the record has: it is kept and read by nobody")


def _check_level(rec, rep, reg):
    r = "17.4"
    if not _token(rec.get("id")):
        rep.hard(r, "id is a plain token")
    if not _line(rec.get("level")):
        rep.hard(r, "level is one line: a level word")
    _by_when(rep, r, {"by": rec.get("set_by"), "made_at": rec.get("made_at")})
    if "reason" in rec and not _one(rec["reason"]):
        rep.hard(r, "reason is one line")
    for k in rec:
        if k not in ("schema", "id", "level", "set_by", "made_at", "reason"):
            rep.note(r, f"the key {k!r} is not one the record has: it is kept and read by nobody")


def _check_notice(rec, rep, reg):
    r = "17.4"
    _only(rec, ("schema", "id", "about", "decision", "by", "as_role", "under", "made_at", "text"), ("id", "about", "decision", "by", "made_at", "under", "text"), rep, r)
    if not _token(rec.get("id")):
        rep.hard(r, "id is a plain token")
    ab = rec.get("about")
    if not (isinstance(ab, dict) and _token(ab.get("item")) and _hex(ab.get("item_sha256")) and (reg is None or reg.find(ab.get("library")) is not None)):
        rep.hard(r, "about is {library, item, item_sha256}")
    if rec.get("decision") not in DECISIONS:
        rep.hard(r, "decision must be accept or reject")
    if "as_role" in rec and not _token(rec["as_role"]):
        rep.hard(r, "as_role is a plain token")
    _check_under(rec.get("under"), rep, r)
    if not _line(rec.get("text")):
        rep.hard(r, "text is one line")
    _by_when(rep, r, rec)


def check_record(path, registry=None):
    """Form only: phase-outcome/1, phase-issue/1, phase-proposal/1, phase-decision/1 (17.4, 17.9)."""
    rep = _Rep()
    try:
        reg, bad = _registry(registry)
        if bad:
            return [bad], []
        rec = _record_text(path, rep)
        if rec is not None:
            sch = rec.get("schema")
            fn = {OUTCOME: _check_outcome, ISSUE: _check_issue, PROPOSAL: _check_proposal, DECISION: _check_decision,
                  ACTIONS: _check_actions, LEVEL: _check_level, NOTICE: _check_notice}.get(sch)
            if fn is None:
                rep.hard("17.4", f"schema {sch!r} is not one of {', '.join(RECORD_SCHEMAS)}")
            else:
                fn(rec, rep, reg)
                names = _machine_names()
                _leaks([(p, s) for p, s in _walk(rec) if _isstr(s) and p not in ("schema", "made_at")], None, names, rep, clock=False)
        if reg is None and rec is not None:
            rep.note("17.4", "no registry was given: a module token and the shape of an ID were not checked")
    except Exception as e:  # never raises
        return [f"UNREADABLE the record could not be checked: {e.__class__.__name__}"], []
    return rep.out()


# ---- the command line -------------------------------------------------------------------------------------------------

def _kind_of(path):
    raw, err = _read_bytes(path, MAX_BYTES)
    if raw is None:
        return "document"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return "document"
    try:
        head = text.lstrip()
        if head.startswith("{"):
            rec = _parse(text) if len(raw) <= MAX_BYTES else None
        elif path.endswith(".toml") and tomllib is not None:
            rec = tomllib.loads(text)
        else:
            rec = None
    except Exception:
        rec = None
    return "record" if isinstance(rec, dict) and _isstr(rec.get("schema")) and rec.get("schema") != SCHEMA else "document"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m hublib.lint", description="Check a phase document or record "
                                     "against part 17 of the family contract.")
    parser.add_argument("file", metavar="FILE")
    parser.add_argument("inputs", nargs="*", metavar="INPUT")
    parser.add_argument("--registry", metavar="FILE", help="the registry file, read as data: shapes of IDs, module tokens, schemas")
    parser.add_argument("--json", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    kind = _kind_of(args.file)
    if kind == "record":
        problems, notes = check_record(args.file, args.registry)
    elif args.inputs:
        problems, notes = check_with_inputs(args.file, args.inputs, args.registry)
    else:
        problems, notes = check_file(args.file, args.registry)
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


if __name__ == "__main__":
    sys.exit(main())

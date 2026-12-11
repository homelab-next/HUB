"""An independent oracle of the gate, written from docs/executor.md section 5 and docs/revision-6.md section 4 alone.

It imports the standard library only: nothing of `hublib`. It reads the case's files itself (JSON or TOML), hashes with its own canonical JSON, and states
the nine steps of revision 6 again; so a mistake in `hublib/executor/gate.py` or in `records.delegation` is not shared. A test (`tests/test_exec_oracle.py`)
reads this file's code to prove it. It covers a launch without a `group`.

    decide(root, request, at, adapter, unreviewed, real=False, proven=None, refusal=None) -> {verdict, rule, entry, passed_by, reason, may}

Part 19 (docs/part-19.md, section 4.2): with `real` true, `proven` says which records (by the canonical hash) a verifier said hold, and `refusal` is the one
line of why a real adapter is not run (E2r). The oracle verifies nothing itself: it takes the table, as the gate does, and applies E2r, E5a, E5i, E6 and the
brake of section 4.2 from its own reading of the files.
"""
import hashlib
import json
import os
import re
import tomllib
from datetime import datetime

REQUEST_KEYS = ("schema", "id", "case", "kind", "word", "verb", "step", "adapter", "doer", "brief", "action", "for", "by", "as_role", "role_is", "reason",
                "evidence", "params", "inputs", "made_at", "sha256")
PERSON = re.compile(r"person:[A-Za-z0-9][A-Za-z0-9 ._@-]{0,98}")
PRINCIPAL = re.compile(r"(person|model|persona):[A-Za-z0-9][A-Za-z0-9 ._@-]{0,98}")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,99}")
HEX = re.compile(r"[0-9a-f]{64}")
TELLS, DECIDES = ("after", "now"), ("accept", "reject", "either")
ORIGINS = ("directed", "recommended-approved", "recommended-modified", "recommended-rejected", "delegated")


def canon_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def is_time(value):
    if not (isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value)):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def one_line(value, cap):
    return isinstance(value, str) and value == " ".join(value.split()) and len(value) <= cap and value.isprintable()


def read_folder(root, relative):
    """[(parsed table, canonical hash)] of the regular files of a folder, in name order; a file that cannot be read is left out."""
    folder = os.path.join(root, relative)
    found = []
    if os.path.islink(folder) or not os.path.isdir(folder):
        return found
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name.startswith(".") or os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as handle:
                text = handle.read().decode("utf-8")
            value = json.loads(text) if text.lstrip().startswith("{") else tomllib.loads(text)
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        if isinstance(value, dict):
            found.append((value, canon_hash(value)))
    return found


def newest(rows):
    return max(rows, key=lambda r: (r[0]["made_at"], r[1])) if rows else None


# ---------------------------------------------------------------- revision 6, section 4: does a decision count

def level_word(listing, levels, when):
    words = [w for w in listing.get("levels", []) if isinstance(w, str) and w] if isinstance(listing.get("levels"), list) else []
    if not words:
        return None
    if not is_time(when):
        return words[0]
    held = [r for r, h in levels if is_time(r.get("made_at")) and r["made_at"] <= when]
    if not held:
        return words[0]
    latest = max(held, key=lambda r: (r["made_at"], canon_hash(r)))
    return latest.get("level") if latest.get("level") in words else words[0]


def usable(entry, words):
    if not isinstance(entry, dict) or not (isinstance(entry.get("id"), str) and TOKEN.fullmatch(entry["id"])):
        return False
    if entry.get("decision") not in DECIDES or entry.get("tell") not in TELLS or entry.get("from_level") not in words:
        return False
    if entry.get("library") not in ("*", "hub", "hublib"):
        return False
    role = entry.get("role")
    if not (isinstance(role, str) and (role == "*" or TOKEN.fullmatch(role))):
        return False
    for key in ("about_kind", "change"):
        if key in entry and not (isinstance(entry[key], str) and entry[key] and one_line(entry[key], 100)):
            return False
    return isinstance(entry.get("checked_by"), str) and entry["checked_by"] != ""


def fits(entry, kind, change, cautious):
    """Whether an entry's matching keys fit a request of this kind and change; a restraint (`cautious`) that cannot tell applies."""
    if entry.get("library", "*") not in ("*", "hub", "hublib"):
        return False
    for key, have in (("about_kind", kind), ("change", change)):
        if key in entry and (not isinstance(entry[key], str) or entry[key] != have):
            if cautious and not isinstance(entry[key], str):
                continue
            return False
    return True


def counts(decision, kind, change, listing, listing_hash, levels):
    """(counts, reason, entry): the nine steps, in order."""
    if PERSON.fullmatch(decision.get("by", "")):
        return True, "a person decided", None
    if listing is None:
        return False, "no list of authorized actions was handed in", None
    under = decision.get("under") if isinstance(decision.get("under"), dict) else {}
    if not (under.get("actions") == listing.get("id") and under.get("actions_sha256") == listing_hash):
        return False, "the decision names no list among the inputs", None
    if not (isinstance(listing.get("issued_by"), str) and PERSON.fullmatch(listing["issued_by"])):
        return False, "the list was not issued by a person", None
    words = [w for w in listing.get("levels", []) if isinstance(w, str)] if isinstance(listing.get("levels"), list) else []
    for restraint in listing.get("restraint", []) if isinstance(listing.get("restraint"), list) else []:
        if not isinstance(restraint, dict) or fits(restraint, kind, change, True):
            return False, "a restraint applies", None
    entry = next((e for e in listing.get("action", []) if isinstance(e, dict) and e.get("id") == under.get("entry")), None) if isinstance(listing.get("action"), list) else None
    if entry is None or not usable(entry, words):
        return False, "the entry is not usable", None
    if entry["decision"] not in ("either", decision.get("decision")) or not fits(entry, kind, change, False):
        return False, "the entry does not match", None
    if entry["role"] != "*" and entry["role"] != decision.get("as_role"):
        return False, "the entry does not match: role", None
    word = level_word(listing, levels, decision.get("made_at"))
    if words.index(word) < words.index(entry["from_level"]):
        return False, "below the level", None
    if under.get("level") != word:
        return False, "the decision names a level that was not in force", None
    return True, "allowed", entry


# ---------------------------------------------------------------- the gate: docs/executor.md, section 5

def decision_whole(d):
    """The form of a decision (revision 3 and 6), as far as the gate needs it."""
    if not (isinstance(d, dict) and d.get("schema") == "phase-decision/1" and isinstance(d.get("id"), str) and TOKEN.fullmatch(d["id"])):
        return False
    if d.get("decision") not in ("accept", "reject") or not isinstance(d.get("by"), str) or not PRINCIPAL.fullmatch(d["by"]) or not is_time(d.get("made_at")):
        return False
    if d["decision"] == "reject" and not (isinstance(d.get("reason"), str) and d["reason"]):
        return False
    about = d.get("about")
    if not (isinstance(about, dict) and isinstance(about.get("library"), str) and isinstance(about.get("item"), str) and TOKEN.fullmatch(about["item"])
            and isinstance(about.get("item_sha256"), str) and HEX.fullmatch(about["item_sha256"])):
        return False
    if "origin" in d and d["origin"] not in ORIGINS:
        return False
    if "as_role" in d and not (isinstance(d["as_role"], str) and TOKEN.fullmatch(d["as_role"])):
        return False
    if not PERSON.fullmatch(d["by"]):
        under = d.get("under")
        if not (isinstance(under, dict) and set(under) == {"actions", "actions_sha256", "entry", "level"}):
            return False
    return True


class Case:
    def __init__(self, root):
        self.root = str(root)
        authority = read_folder(self.root, "records/authority")
        self.lists = [(r, h) for r, h in authority if r.get("schema") == "hub-actions/1" and is_time(r.get("made_at"))]
        self.levels, self.ignored = [], []
        for r, h in authority:
            if r.get("schema") == "hub-level/1" and is_time(r.get("made_at")):
                if isinstance(r.get("set_by"), str) and PERSON.fullmatch(r["set_by"]) and isinstance(r.get("level"), str):
                    self.levels.append((r, h))
                else:
                    self.ignored.append(r.get("id"))
        self.listing = newest(self.lists)
        self.level_record = newest(self.levels) if self.listing else None
        self.decisions = [(d, h) for d, h in read_folder(self.root, "records/decisions") if decision_whole(d) and d["about"]["library"] == "hub"]
        try:
            with open(os.path.join(self.root, "loop.toml"), encoding="utf-8") as handle:
                self.loop = tomllib.loads(handle.read())
        except (OSError, ValueError):
            self.loop = {}
        self.runs = [r for r, _ in read_folder(self.root, "exec/runs") if r.get("schema") == "hub-exec/1"]
        self.requests = [r for r, _ in read_folder(self.root, "exec/requests") if r.get("schema") == "hub-exec-request/1"]
        self.events = [r for r, _ in read_folder(self.root, "exec/events") if r.get("schema") == "hub-exec-event/1"]
        self.claims = os.listdir(os.path.join(self.root, "exec/claims")) if os.path.isdir(os.path.join(self.root, "exec/claims")) else []

    def mode_and_gate(self, step):
        mode = self.loop.get("automation_mode")
        row = next((s for s in self.loop.get("steps", []) if isinstance(s, dict) and s.get("id", s.get("name")) == step), {})
        return (mode if isinstance(mode, str) else None), (row.get("gate") if isinstance(row.get("gate"), str) else None)


def loadout_ok(a):
    if a["named"] is not True or a["label"] != "approved-stated":
        return False
    if a["action_effect"] == "changes":
        if a["reversible"] is not True:
            return False
    elif a["action_effect"] != "read-only":
        return False
    return a["gate"] in ("none", "approve")


def holds(real, proven, h):
    """Whether a proof of the record with hash `h` holds: always, where the adapter is not real."""
    return (not real) or bool(h is not None and proven and proven["rows"].get(h, {}).get("proven"))


def passes(case, d, request, at, unreviewed, h=None, real=False, proven=None):
    """(passes, entry or None) of a decision: E5 a to i."""
    if PERSON.fullmatch(d["by"]):
        return holds(real, proven, h), None
    levels = [(r, h_) for r, h_ in case.levels if r["made_at"] <= at]
    held = case.listing
    ok, _, entry = counts(d, request["kind"], request["word"], held[0] if held else None, held[1] if held else None, levels)
    if not ok:
        return False, None
    if not (entry.get("library") == "hub" and isinstance(entry.get("about_kind"), str) and isinstance(entry.get("change"), str)):
        return False, entry
    if real:                                                                                                                          # E5i
        if held is None or not holds(real, proven, held[1]):
            return False, entry
        words = [w for w in held[0].get("levels", []) if isinstance(w, str)]
        raised = level_word(held[0], [(r, h_) for r, h_ in levels if holds(real, proven, h_)], d["made_at"])
        if raised not in words or words.index(raised) < words.index(entry["from_level"]):
            return False, entry
    floor = request["made_at"] if case.level_record is None else max(request["made_at"], case.level_record[0]["made_at"])
    if d["made_at"] < floor or d["made_at"] > at:
        return False, entry
    if request["kind"] == "launch":
        mode, gate = case.mode_and_gate(request["step"])
        if mode not in ("semi", "auto") or gate not in (None, "none", "approve"):
            return False, entry
    elif not loadout_ok(request["action"]):
        return False, entry
    if request["for"] is not None and d["by"] == request["by"]:
        run = next((r for r in case.runs if r["id"] == request["for"] and r["kind"] == "launch"), None)
        launched = next((r for r in case.requests if run and r["id"] == run["request"]["id"]), None)
        if launched is None or d.get("as_role") != launched["doer"]["role"]:
            return False, entry
        if run["state"] != "started" or any(e["exec"]["id"] == run["id"] and e["ended"] is True for e in case.events):
            return False, entry
    if unreviewed:
        reviewed = {(x["about"]["item"], x["about"]["item_sha256"]) for x, xh in case.decisions if PERSON.fullmatch(x["by"]) and holds(real, proven, xh)}
        waiting = [r for r in case.runs if r["gate"]["passed_by"] == "an entry" and r["gate"]["entry"] == entry["id"] and (r["id"], canon_hash(r)) not in reviewed]
        if len(waiting) >= unreviewed:
            return False, entry
    return True, entry


def two_needed(case, request):
    word = request["action"]["gate"] if request["kind"] == "action" else case.mode_and_gate(request["step"])[1]
    if request["kind"] == "launch" and word is None:
        return False
    return word not in ("none", "approve")


def may_decide(case, request, at, unreviewed, real=False, proven=None):
    """The ids of the entries whose accept, made now, would pass."""
    held = case.listing
    if held is None:
        return []
    word = level_word(held[0], [(r, h) for r, h in case.levels if r["made_at"] <= at], at)
    found = []
    for entry in held[0].get("action", []) if isinstance(held[0].get("action"), list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        for wanted in (("accept", "reject") if entry.get("decision") == "either" else (entry.get("decision"),)):
            role = entry["role"] if isinstance(entry.get("role"), str) and entry["role"] != "*" else (request["as_role"] or "any-role")
            sim = {"decision": wanted, "by": request["by"] or "model:who", "made_at": at, "as_role": role,
                   "under": {"actions": held[0].get("id"), "actions_sha256": held[1], "entry": entry["id"], "level": word}}
            if passes(case, sim, request, at, unreviewed, None, real, proven)[0] and entry["id"] not in found:
                found.append(entry["id"])
    return found


def decide(root, request, at, adapter, unreviewed, real=False, proven=None, refusal=None):
    case = Case(root)
    out = {"verdict": None, "rule": None, "entry": None, "passed_by": None, "may": []}

    def end(verdict, rule, **more):
        out.update(verdict=verdict, rule=rule, **more)
        return out
    body = {k: v for k, v in request.items() if k not in ("id", "sha256")} if isinstance(request, dict) else {}
    if not isinstance(request, dict) or set(request) != set(REQUEST_KEYS) or request["sha256"] != canon_hash(body):                      # E1
        return end("refuse", "E1")
    if adapter is not None and (request["adapter"]["describe_sha256"] is None or request["adapter"]["version"] is None):
        return end("refuse", "E1")
    if adapter is not None:                                                                                                             # E2
        if not adapter["found"] or not adapter["usable"] or adapter["describe_sha256"] != request["adapter"]["describe_sha256"]:
            return end("refuse", "E2")
        if request["kind"] == "launch" and request["doer"]["shape"] not in adapter["shapes"]:
            return end("refuse", "E2")
        if request["kind"] == "action" and (request["action"]["id"] not in adapter["actions"] or (request["verb"] == "undo" and "undo" not in adapter["verbs"])):
            return end("refuse", "E2")
        if real and refusal:                                                                                                            # E2r
            return end("refuse", "E2r")
    if request["id"] in case.claims:                                                                                                    # E3
        return end("refuse", "E3")
    held = case.listing
    if at < request["made_at"] or (held and at < held[0]["made_at"]) or (case.level_record and at < case.level_record[0]["made_at"]):   # E4
        return end("refuse", "E4")
    persons, delegates = [], []
    for d, h in case.decisions:                                                                                                         # E5
        if d["about"]["item"] != request["id"] or d["about"]["item_sha256"] != request["sha256"]:
            continue
        ok, entry = passes(case, d, request, at, unreviewed, h, real, proven)
        (persons if PERSON.fullmatch(d["by"]) else delegates).append((d, h, ok, entry))
    pick = lambda rows: max(rows, key=lambda r: (r[0]["made_at"], r[1]))                                                                 # E6
    mine = [r for r in persons if r[2]]                                                          # proven (every person's, where the adapter is not real)
    voices = persons if not real else [*mine, *[r for r in persons if not r[2] and r[0]["decision"] == "reject"]]
    if voices:
        d, h, ok_, _ = pick(voices)
        if d["decision"] == "reject":
            return end("rejected", "E6")
        if two_needed(case, request):
            top = sorted(mine, key=lambda r: (r[0]["made_at"], r[1]), reverse=True)[:2]
            keys = [proven["rows"][r[1]]["key"] for r in top] if real and len(top) == 2 else []
            if len(top) < 2 or any(r[0]["decision"] != "accept" for r in top) or top[0][0]["by"] == top[1][0]["by"] or (real and keys[0] == keys[1]):
                return end("ask", "E6", may=may_decide(case, request, at, unreviewed, real, proven))
        return end("go", "E6", passed_by="a person")
    good = [r for r in delegates if r[2]]
    if good:
        d, h, _, entry = pick(good)
        return end("rejected" if d["decision"] == "reject" else "go", "E6", entry=entry["id"], passed_by="an entry")
    return end("ask", "E6", may=may_decide(case, request, at, unreviewed, real, proven))

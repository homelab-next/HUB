"""The five records of the executor and the notice of an execution (docs/executor.md, sections 3, 4 and 6): their keys, their form problems and their
readers. HUB's own records, in a module of their own: the spine (`records.py`) is held byte-equal by the five libraries and does not know them.

Every record read from a file is hostile data. A problem names a key and never echoes a value; nothing here raises for a hostile value, reads a clock,
or touches a file other than the one handed to `read`. `hub record check` and `hub case add` call `problems`.
"""

import re

from .. import records as spine
from ..canon import sha256
from ..text import HEX, TOKEN, is_one_line, is_time

REQUEST, EXEC, EVENT = "hub-exec-request/1", "hub-exec/1", "hub-exec-event/1"
ADAPTER, ANSWER = "hub-adapter/1", "hub-adapter-answer/1"
PROOF, VERIFY, VERIFIER, VERIFY_ANSWER = "hub-proof/1", "hub-verify/1", "hub-verifier/1", "hub-verify-answer/1"        # part 19 (docs/part-19.md)
SCHEMAS = (REQUEST, EXEC, EVENT, ADAPTER, ANSWER, PROOF, VERIFY, VERIFIER, VERIFY_ANSWER)
KIND = "execution"                                       # the `kind` of the phase-notice/1 an execution writes

KINDS, VERBS_OF = ("launch", "act", "notify"), {"launch": ("describe", "start", "status", "stop"), "act": ("describe", "do", "undo"),
                                                "notify": ("describe", "send")}
SHAPES = ("single-agent", "curated-swarm", "graph")
LOOP_SHAPES = ("person",) + SHAPES
STATES = {"start": ("running", "finished", "failed", "refused"), "status": ("running", "finished", "failed", "stopped", "unknown"),
          "stop": ("stopped", "finished", "failed", "unknown"), "do": ("done", "refused", "failed"), "undo": ("done", "refused", "failed"),
          "send": ("delivered", "failed")}
EXEC_STATES = {"action": ("done", "refused by the adapter", "failed", "not started", "not known: the adapter may have run"),
               "launch": ("started", "finished", "failed", "refused by the adapter", "not started", "not known: the adapter may have run")}
NOT_KNOWN = "not known: the adapter may have run"
ROLE_IS = ("the ref of a member of its group", "a stated claim, not checked")
ROLE_OF_LAUNCH = re.compile(r"the role of launch exe-[0-9a-f]{12}")
EXE, REQ, EVT = re.compile(r"exe-[0-9a-f]{12}"), re.compile(r"req-[0-9a-f]{12}"), re.compile(r"evt-[0-9a-f]{12}-[1-9][0-9]{0,5}")
NOTICE_ID = re.compile(r"ntc-[0-9a-f]{12}-(before|after)")
RELATIVE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+ -]{0,99}(/[A-Za-z0-9][A-Za-z0-9._@+ -]{0,99}){0,7}")
HASHED = ("schema", "case", "kind", "word", "verb", "step", "adapter", "doer", "brief", "action", "for", "by", "as_role", "role_is", "reason", "evidence",
          "params", "inputs", "made_at")
REQUEST_KEYS = ("schema", "id", *HASHED[1:], "sha256")
CAPS = {"evidence": 20, "params": 20, "inputs": 200, "decisions": 50, "notices": 4, "handed": 200, "notes": 5, "files": 20, "actions": 50}


# ------------------------------------------------------------------------------------------------------------------ small checks
# A check is `check(value) -> [what is wrong, as the end of a sentence]`; `_all` puts the name of the key in front of each.

def _tok(cap=100):
    return lambda v: [] if isinstance(v, str) and len(v) <= cap and TOKEN.fullmatch(v) else [f"is a plain token of at most {cap} characters"]


def _line(lo=0, cap=200):
    return lambda v: [] if isinstance(v, str) and lo <= len(v) <= cap and is_one_line(v, cap) else [f"is one printable line of {lo} to {cap} characters"]


def _hex(v):
    return [] if isinstance(v, str) and HEX.fullmatch(v) else ["is 64 hex digits"]


def _time(v):
    return [] if is_time(v) else ["is a UTC time: YYYY-MM-DDTHH:MM:SSZ"]


def _bool(v):
    return [] if isinstance(v, bool) else ["is true or false"]


def _int(lo, hi):
    return lambda v: [] if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else [f"is a whole number of {lo} to {hi}"]


def _words(*words):
    return lambda v: [] if isinstance(v, str) and v in words else [f"is one of: {', '.join(words)}"]


def _pat(pattern, what):
    return lambda v: [] if isinstance(v, str) and pattern.fullmatch(v) else [f"is {what}"]


def _null(check):
    return lambda v: [] if v is None else check(v)


def _list(check, cap):
    def run(v):
        if not isinstance(v, list) or len(v) > cap:
            return [f"is a list of at most {cap}"]
        found = []
        for number, one in enumerate(v, 1):
            found += [f"member {number} {m}" for m in check(one)]
        return found[:5]
    return run


def _table(spec, optional=()):
    """A table with exactly these keys (and the optional ones may be left out): each key has its own check."""
    def run(v):
        if not isinstance(v, dict):
            return ["is a table"]
        found = [f"has the key {spine._short(k)}, which is not one it has" for k in sorted(v, key=str) if k not in spec]
        for key, check in spec.items():
            if key not in v:
                if key not in optional:
                    found.append(f"has no {key}")
            else:
                found += [f"{key} {m}" for m in check(v[key])]
        return found[:8]
    return run


def _all(record, spec, optional=()):
    if not isinstance(record, dict):
        return ["the record is not a table"]
    found = [f"the key {spine._short(k)} is not one the record has" for k in sorted(record, key=str) if k not in spec]
    for key, check in spec.items():
        if key not in record:
            if key not in optional:
                found.append(f"{key} is missing")
        else:
            found += [f"{key} {m}" for m in check(record[key])]
    return found


def _principal(v):
    return [] if isinstance(v, str) and spine.PRINCIPAL.fullmatch(v) else ["is a principal: person:<name>, model:<name> or persona:<name>"]


def _params(v):
    if not isinstance(v, dict) or len(v) > CAPS["params"]:
        return [f"is a table of at most {CAPS['params']} keys"]
    return [] if all(isinstance(k, str) and TOKEN.fullmatch(k) and isinstance(x, str) and is_one_line(x, 200) for k, x in v.items()) \
        else ["has a key that is not a plain token or a value that is not one printable line of at most 200 characters"]


def _evidence(v):
    return [] if isinstance(v, str) and (HEX.fullmatch(v) or spine.LOCATOR.fullmatch(v)) else ["is a hash or a locator"]


def _under(v):
    return _table({"actions": _tok(), "actions_sha256": _hex, "entry": _tok(), "level": _line(1, 100)})(v)


def _ref(v):
    return _table({"id": _tok(), "sha256": _hex})(v)


ADAPTER_REF = _table({"name": _tok(60), "kind": _words("launch", "act"), "version": _null(_line(0, 60)), "describe_sha256": _null(_hex)})
DOER = _table({"role": _line(1, 100), "shape": _words(*LOOP_SHAPES), "group": _null(_line(1, 100))})
BRIEF = _table({"id": _tok(), "folder": _pat(RELATIVE, "a folder of the case")})
ACTION = _table({"id": _tok(), "loadout": _null(_table({"name": _tok(), "sha256": _hex})), "action_effect": _null(_line(1, 60)), "reversible": _null(_bool),
                 "gate": _null(_line(1, 60)), "label": _null(_line(1, 60)), "named": _null(_bool)})
INPUT = _table({"name": _line(1, 200), "path": _pat(RELATIVE, "a path inside the case"), "kind": _tok(60), "sha256": _hex})


# ------------------------------------------------------------------------------------------------------------------ hub-exec-request/1

def request_hash(record):
    """The hash a decision names: of the canonical JSON of every key of a request except `id` (made from it) and `sha256`."""
    return sha256({k: v for k, v in record.items() if k not in ("id", "sha256")})


def request_problems(record):
    spec = {"schema": _words(REQUEST), "id": _pat(REQ, "req- and twelve hex digits"), "case": _tok(), "kind": _words("launch", "action"),
            "word": _tok(), "verb": _words("start", "do", "undo"), "step": _null(_tok()), "adapter": ADAPTER_REF, "doer": _null(DOER),
            "brief": _null(BRIEF), "action": _null(ACTION), "for": _null(_pat(EXE, "an exe- id")), "by": _null(_principal), "as_role": _null(_tok()),
            "role_is": lambda v: [] if isinstance(v, str) and (v in ROLE_IS or ROLE_OF_LAUNCH.fullmatch(v)) else ["is one of the three phrases of the spec"],
            "reason": _null(_line(1, 200)), "evidence": _list(_evidence, CAPS["evidence"]), "params": _params, "inputs": _list(INPUT, CAPS["inputs"]),
            "made_at": _time, "sha256": _hex}
    found = _all(record, spec)
    if found or not isinstance(record, dict):
        return found
    found += _same(record)
    if record["sha256"] != request_hash(record):
        found.append("sha256 is the hash of the other keys")
    elif record["id"] != "req-" + record["sha256"][:12]:
        found.append("id is req- and the first twelve digits of sha256")
    return found


def _same(r):
    """What the keys say of each other: launch or action."""
    found = []
    launch = r["kind"] == "launch"
    if launch != (r["verb"] == "start") or (r["verb"] == "undo") != r["word"].endswith(":undo"):
        found.append("verb goes with kind and word: a launch starts, an action does, an undo ends its word with :undo")
    if r["adapter"].get("kind") != ("launch" if launch else "act"):
        found.append("adapter.kind goes with the kind of the request")
    if launch:
        if r["step"] is None or r["doer"] is None or r["brief"] is None or r["action"] is not None or r["for"] is not None or r["params"]:
            found.append("a launch names its step, its doer and its brief, and has no action, no for and no params")
        if (r["by"] is None) != (r["as_role"] is None):
            found.append("by and as_role are both given or both null")
    else:
        if r["doer"] is not None or r["brief"] is not None or r["action"] is None or r["by"] is None or r["as_role"] is None or r["reason"] is None:
            found.append("an action has an action, a maker, a role and a reason, and no doer and no brief")
        elif r["action"].get("id") != r["word"].removesuffix(":undo"):
            found.append("word is the action's id (and :undo for an undo)")
    named = r["role_is"].startswith("the role of launch")
    if named and r["role_is"] != f"the role of launch {r['for']}" or (r["for"] is None and r["role_is"] != "a stated claim, not checked"):
        found.append("role_is names the launch that for names, and is a stated claim where for is null")
    return found


# ------------------------------------------------------------------------------------------------------------------ hub-exec/1

GATE = _table({"verdict": _words("go"), "passed_by": _words("a person", "an entry"), "reason": _line(1, 400),
               "decisions": _list(_table({"id": _tok(), "sha256": _hex, "by": _principal, "by_is": _line(1, 100), "decision": _words("accept", "reject"),
                                          "passes": _bool, "reason": _line(1, 400)}), CAPS["decisions"]),
               "entry": _null(_tok()), "list": _null(_ref), "level": _null(_line(1, 100)), "level_record": _null(_ref), "tell": _null(_words("now", "after")),
               "loop_mode": _null(_line(1, 100)),
               "loadout": _null(_table({"action_effect": _null(_line(1, 60)), "reversible": _null(_bool), "gate": _null(_line(1, 60)),
                                        "label": _null(_line(1, 60)), "named": _null(_bool)}))})
TOLD = _table({"when": _words("now", "after", "not told: a person decided"),
               "notices": _list(_table({"id": _pat(NOTICE_ID, "ntc- and twelve hex digits and -before or -after"), "sha256": _hex,
                                        "delivery": lambda v: [] if isinstance(v, str) and (v in ("delivered", "no notifier is listed") or (
                                            v.startswith("not delivered: ") and is_one_line(v, 260))) else ["is delivered, not delivered: one line, or no notifier is listed"]}),
                               CAPS["notices"])})
OUTPUTS = _table({"kept": _list(_table({"name": _tok(), "path": _pat(RELATIVE, "a path inside the case"), "sha256": _hex}), CAPS["files"]),
                  "set_aside": _list(_table({"name": _line(1, 100), "why": _line(1, 200)}), 100)})
KEPT_ANSWER = _table({"file": _null(_pat(RELATIVE, "a path inside the case")), "sha256": _null(_hex), "ok": _null(_bool),
                      "state": _null(_line(1, 40)), "handle": _null(_tok()), "note": _null(_line(0, 200))})


def exec_problems(record):
    spec = {"schema": _words(EXEC), "id": _pat(EXE, "exe- and twelve hex digits"), "case": _tok(), "made_at": _time,
            "request": _ref, "kind": _words("launch", "action"), "word": _tok(), "verb": _words("start", "do", "undo"), "step": _null(_tok()),
            "adapter": ADAPTER_REF, "gate": GATE, "told": TOLD, "handed": _list(_table({"name": _line(1, 200), "sha256": _hex}), CAPS["handed"]),
            "command": _table({"adapter": _tok(60), "arguments": _list(_line(1, 200), 20)}), "exit": _int(-1, 255), "answer": KEPT_ANSWER,
            "outputs": OUTPUTS, "state": _line(1, 60), "notes": _list(_line(0, 200), CAPS["notes"]), "problem": _line(1, 200)}
    found = _all(record, spec, optional=("problem",))
    if not found and isinstance(record, dict):
        if record["kind"] not in EXEC_STATES or record["state"] not in EXEC_STATES[record["kind"]]:
            found.append("state is one of the states of its kind")
        if record["id"] != "exe-" + record["request"]["id"][4:] or not REQ.fullmatch(record["request"]["id"]):
            found.append("id is exe- and the twelve digits of its request's id")
    return found


# ------------------------------------------------------------------------------------------------------------------ hub-exec-event/1

def event_problems(record):
    spec = {"schema": _words(EVENT), "id": _pat(EVT, "evt-, twelve hex digits, - and a number"), "exec": _ref, "case": _tok(), "seq": _int(1, 999999),
            "what": _words("status", "stop"), "made_at": _time, "by": _null(_principal), "reason": _null(_line(1, 200)), "exit": _int(-1, 255),
            "answer": _table({"file": _pat(RELATIVE, "a path inside the case"), "sha256": _hex, "ok": _null(_bool), "state": _null(_line(1, 40)),
                              "note": _null(_line(0, 200))}),
            "ended": _bool}
    found = _all(record, spec)
    if not found and isinstance(record, dict):
        if record["what"] == "status" and (record["by"] is not None or record["reason"] is not None):
            found.append("a status event has no by and no reason")
        if record["what"] == "stop" and record["by"] is None:
            found.append("a stop event says who asked")
        if record["id"] != "evt-" + record["exec"]["id"][4:] + f"-{record['seq']}":
            found.append("id is evt-, the twelve digits of the exec id, - and seq")
    return found


# ------------------------------------------------------------------------------------------------------------------ what an adapter says

def adapter_problems(record):
    """The problems of what `describe` answered (`hub-adapter/1`): it must be whole, or the adapter is not usable."""
    spec = {"schema": _words(ADAPTER), "name": _tok(60), "version": _line(1, 60), "kind": _words(*KINDS), "contract": lambda v: [] if type(v) is int and v == 1 else ["is the whole number 1"],
            "shapes": _list(_words(*SHAPES), 3), "actions": _list(_tok(), CAPS["actions"]), "verbs": _list(_words(*sorted({v for vs in VERBS_OF.values() for v in vs})), 8)}
    found = _all(record, spec)
    if not found and isinstance(record, dict):
        if record["shapes"] and record["kind"] != "launch" or record["actions"] and record["kind"] != "act":
            found.append("shapes belong to a launcher and actions to an action adapter")
        if len(set(record["actions"])) != len(record["actions"]) or len(set(record["shapes"])) != len(record["shapes"]):
            found.append("no shape or action is listed twice")
        if not set(record["verbs"]) <= set(VERBS_OF[record["kind"]]):
            found.append("verbs are the verbs of its kind")
    return found


def answer_problems(record, verb=None):
    """The problems of an answer to a verb other than `describe` (`hub-adapter-answer/1`); `verb` is the verb that was called, where known."""
    spec = {"schema": _words(ANSWER), "verb": _words(*STATES), "ok": _bool, "state": _line(1, 40), "handle": _null(_tok()), "note": _line(0, 200),
            "files": _list(_tok(), CAPS["files"])}
    found = _all(record, spec)
    if not found and isinstance(record, dict):
        if verb is not None and record["verb"] != verb:
            found.append("verb is the verb that was called")
        if record["state"] not in STATES[record["verb"]]:
            found.append("state is a word of its verb")
        if record["handle"] is not None and record["verb"] != "start":
            found.append("handle is for start only")
        if record["files"] and record["verb"] not in ("do", "undo"):
            found.append("files are for do and undo only")
        if len(set(record["files"])) != len(record["files"]):
            found.append("no file is named twice")
    return found


# ------------------------------------------------------------------------------------------------------------------ the notice of an execution

def notice_problems(record):
    """A `phase-notice/1` with `kind = "execution"` (checked by `hub record check`)."""
    spec = {"schema": _words(spine.NOTICE), "kind": _words(KIND), "id": _pat(NOTICE_ID, "ntc-, twelve hex digits and -before or -after"),
            "about": _table({"library": _words("hub"), "item": _pat(REQ, "a request's id"), "item_sha256": _hex}), "by": _principal, "as_role": _tok(),
            "under": _under, "made_at": _time, "text": _line(1, 400)}
    return _all(record, spec)


# ------------------------------------------------------------------------------------------------------------------ part 19: proof that a person decided

SIGNABLE = ("phase-decision/1", "hub-actions/1", "hub-level/1")
ROLES = ("decision", "list", "level")
VERIFY_STATES = ("holds", "does not hold")
ANSWER_STATES = ("holds", "does not hold", "failed")
PROOF_ID, VERIFY_ID = re.compile(r"prf-[0-9a-f]{12}"), re.compile(r"vfy-[0-9a-f]{12}")
NOT_ASKED = ("the key is not in the register", "the key is revoked", "the key is registered to another person", "the scheme is not the key's",
             "the verifier does not declare the scheme", "the proof names another hash of the record")
SCHEME = "ssh-sig"                                       # the one scheme word handed to a verifier as `--scheme` (docs/part-19.md, 3.4)
ARMOUR_BEGIN, ARMOUR_END = "-----BEGIN SSH SIGNATURE-----", "-----END SSH SIGNATURE-----"
PROOF_CAPS = {"signature": 8192, "scheme": 40, "key": 60, "schemes": 10, "public": 4096, "keys": 50, "asked": 200}
PERSON_ONLY = lambda v: [] if isinstance(v, str) and spine.PERSON.fullmatch(v) else ["is a person: person:<name>"]
SIGNED = _table({"schema": _words(*SIGNABLE), "id": _tok(), "sha256": _hex})


def is_armour(text, cap=None):
    """Whether `text` is an armoured signature as `ssh-keygen -Y sign` writes it: printable ASCII lines and line feeds only, the first line the BEGIN line, the last
    the END line, a line feed after it, at most `cap` characters."""
    cap = cap or PROOF_CAPS["signature"]
    if not (isinstance(text, str) and 0 < len(text) <= cap and text.endswith("\n") and text.isascii()):
        return False
    lines = text[:-1].split("\n")
    return len(lines) >= 3 and lines[0] == ARMOUR_BEGIN and lines[-1] == ARMOUR_END and all(l and all(32 <= ord(c) < 127 for c in l) for l in lines)


def _signature(v):
    return [] if is_armour(v) or _line(1, PROOF_CAPS["signature"])(v) == [] else \
        ["is one printable line of 1 to 8192 characters, or the armoured file of `ssh-keygen -Y sign` (BEGIN and END SSH SIGNATURE lines, printable ASCII)"]


def proof_hash(record):
    """The hash of a proof: of the canonical JSON of every key but `id` (made from it) and `sha256`."""
    return sha256({k: v for k, v in record.items() if k not in ("id", "sha256")})


def proof_problems(record):
    spec = {"schema": _words(PROOF), "id": _pat(PROOF_ID, "prf- and twelve hex digits"), "about": SIGNED, "principal": PERSON_ONLY, "key": _tok(PROOF_CAPS["key"]),
            "scheme": _tok(PROOF_CAPS["scheme"]), "signature": _signature, "form": lambda v: [] if v == "armoured" else ["is armoured, or left out for one line"],
            "made_at": _time, "sha256": _hex}
    found = _all(record, spec, optional=("form",))
    if not found and isinstance(record, dict) and is_armour(record["signature"]) != ("form" in record):
        found.append("form is armoured where the signature is the armoured file, and is left out where it is one line")
    if not found and isinstance(record, dict):
        if record["sha256"] != proof_hash(record):
            found.append("sha256 is the hash of the other keys")
        elif record["id"] != "prf-" + record["sha256"][:12]:
            found.append("id is prf- and the first twelve digits of sha256")
    return found


def verifier_problems(record):
    """The problems of what a verifier's `describe` answered (`hub-verifier/1`)."""
    spec = {"schema": _words(VERIFIER), "name": _tok(60), "version": _line(1, 60), "kind": _words("verify"),
            "contract": lambda v: [] if type(v) is int and v == 1 else ["is the whole number 1"],
            "schemes": lambda v: [] if v == [SCHEME] else [f"is [{SCHEME}]: the one scheme the hub hands a verifier is {SCHEME}, and a verifier that names another is refused"], "verbs": lambda v: [] if v == ["describe", "verify"] else ["is describe and verify"]}
    found = _all(record, spec)
    if not found and len(set(record["schemes"])) != len(record["schemes"]):
        found.append("no scheme is listed twice")
    return found


def verify_answer_problems(record, verb=None):
    """The problems of a verifier's answer to `verify` (`hub-verify-answer/1`): not usable is read as `does not hold`."""
    spec = {"schema": _words(VERIFY_ANSWER), "verb": _words("verify"), "ok": _bool, "state": _words(*ANSWER_STATES), "note": _line(0, 200)}
    return _all(record, spec)


_ASKED = _table({"record": SIGNED, "role": _words(*ROLES), "proof": _pat(PROOF_ID, "a prf- id"), "key": _tok(PROOF_CAPS["key"]), "principal": PERSON_ONLY,
                 "scheme": _tok(PROOF_CAPS["scheme"]), "statement_sha256": _hex, "signature_sha256": _hex, "public_sha256": _hex, "exit": _int(-1, 255),
                 "state": _words(*VERIFY_STATES), "note": _line(0, 200)})
_NOT_ASKED = _table({"record": SIGNED, "proof": _pat(PROOF_ID, "a prf- id"), "why": _words(*NOT_ASKED)})


def verify_problems(record):
    spec = {"schema": _words(VERIFY), "id": _pat(VERIFY_ID, "vfy- and twelve hex digits"), "case": _tok(), "made_at": _time, "exec": _pat(EXE, "an exe- id"),
            "request": _ref, "adapter_is": _words("real"), "verifier": _table({"name": _tok(60), "version": _line(1, 60), "describe_sha256": _hex}),
            "keys_sha256": _hex, "register": _line(1, 200), "asked": _list(_ASKED, PROOF_CAPS["asked"]), "not_asked": _list(_NOT_ASKED, PROOF_CAPS["asked"])}
    found = _all(record, spec)
    if not found and record["id"] != "vfy-" + record["exec"][4:]:
        found.append("id is vfy- and the twelve digits of the execution's id")
    return found


def problems(record):
    """The form problems of any of the records here (by its schema); [] when it is whole."""
    if not isinstance(record, dict):
        return ["the record is not a table"]
    schema = record.get("schema")
    if not isinstance(schema, str):
        return ["schema is one of: " + ", ".join(SCHEMAS)]
    if schema == spine.NOTICE:
        return notice_problems(record)
    work = {REQUEST: request_problems, EXEC: exec_problems, EVENT: event_problems, ADAPTER: adapter_problems, ANSWER: answer_problems,
            PROOF: proof_problems, VERIFY: verify_problems, VERIFIER: verifier_problems, VERIFY_ANSWER: verify_answer_problems}.get(schema)
    return work(record) if work else ["schema is one of: " + ", ".join(SCHEMAS)]


def own(record):
    """Whether a record read from a file is one of these (so `hub record check` asks this module)."""
    return isinstance(record, dict) and isinstance(record.get("schema"), str) and (record.get("schema") in SCHEMAS or (record.get("schema") == spine.NOTICE and record.get("kind") == KIND))


def read(path):
    """(record, notes): a record read as hostile data, as every record is."""
    return spine.read(path)

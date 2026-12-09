"""The loop record (docs/slice-2.md, section 3): a `loadout-record/1` of kind `loop`, read as hostile data.

LOADOUT defines the record; this reads it and no second format. A step carries LOADOUT's own keys (name, action, sop, item, inputs, outputs,
waits_for, stop_condition, gate) and, for HUB, `id`, `phase`, `hand_in`, `arguments`, `argument_files`, `doer`, `needs_back`, `ask` and `next`. A loop file
never names a command: a key that looks like one, and any key this does not know, is a refusal (unknown is read as the most cautious).
"""

import re
from pathlib import Path

from . import records, registry as registry_module
from .canon import sha256
from .text import is_one_line, safe_id

SCHEMA, KIND = "loadout-record/1", "loop"
TOP_KEYS = {"schema", "id", "kind", "title", "version", "replaces", "tags", "defaults", "gap_notes", "created", "content_hash", "review_date",
            "reference_checks", "trigger", "automation_mode", "steps", "orient", "rule"}
LOADOUT_STEP = ("name", "action", "sop", "item", "inputs", "outputs", "waits_for", "stop_condition", "gate")
HUB_STEP = ("id", "phase", "hand_in", "arguments", "argument_files", "doer", "needs_back", "ask", "next")
COMMANDISH = {"command", "cmd", "exec", "execute", "run", "shell", "argv", "executable", "script", "program", "args", "env"}
SHAPES = ("person", "single-agent", "curated-swarm", "graph")
NEEDS = ("outcomes", "ledger", "decisions")
STEP_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}")
SLOT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+-]{0,99}")
RUNNER_OWNED = {"--case", "--made-at", "--out", "--context", "--json", "--ask", "--help", "-h"}
STEPS_CAP, RULES_CAP, ARGS_CAP, FILES_CAP = 50, 40, 40, 10
OPTION = re.compile(r"--[A-Za-z0-9][A-Za-z0-9-]{0,39}")
RULES = ("own-latest", "latest", "inputs", "catalogues", "records", "ledger", "earlier", "authority")


class LoopError(Exception):
    def __init__(self, problems):
        super().__init__("; ".join(problems))
        self.problems = list(problems)


class Step:
    def __init__(self, ident, phase, hand_in, arguments, doer, needs_back, ask, follow, argument_files=None):
        self.id, self.phase, self.hand_in, self.arguments = ident, phase, hand_in, arguments
        self.argument_files = argument_files or {}          # {option: (rule text, parsed rule)}
        self.doer, self.needs_back, self.ask, self.next = doer, needs_back, ask, follow


class Loop:
    def __init__(self, ident, title, steps, digest, orient=None, rules=None):
        self.id, self.title, self.steps, self.hash = ident, title, steps, digest
        self.orient, self.rules = orient or {}, rules or []          # `[orient]` (ask_at, tell_at) and `[[rule]]` (text, checked_by): see docs/orient.md
        self.by_id = {s.id: s for s in steps}

    def following(self, step_id):
        """The ids allowed after a step: its `next` list, else the step after it in the file, else none (the loop is done)."""
        step = self.by_id[step_id]
        if step.next is not None:
            return list(step.next)
        index = self.steps.index(step)
        return [self.steps[index + 1].id] if index + 1 < len(self.steps) else []


def parse_rule(text):
    """(kind, argument) of a hand_in rule, or None when it is not one of the rules of section 3."""
    if not isinstance(text, str):
        return None
    if text in ("own-latest", "ledger:latest", "ledger:blank", "catalogues:*", "authority:actions", "authority:level"):
        return tuple(text.split(":")) if ":" in text else (text, "")
    kind, _, argument = text.partition(":")
    reg = registry_module.default()
    if kind in ("latest", "earlier") and reg.find(argument):
        return kind, reg.find(argument)["token"]
    if kind == "inputs" and SLOT.fullmatch(argument) and ".." not in argument:
        return kind, argument
    if kind == "catalogues" and SLOT.fullmatch(argument) and ".." not in argument:
        return kind, argument
    if kind == "records" and argument in ("outcomes", "issues", "decisions", "proposals", "notices", "ledgers"):
        return kind, argument
    return None


def _text(value, cap=200):
    return isinstance(value, str) and is_one_line(value, cap)


def _step(raw, number, problems):
    where = f"step {number}"
    if not isinstance(raw, dict):
        problems.append(f"{where} is not a table")
        return None
    for key in raw:
        if not isinstance(key, str) or key.lower() in COMMANDISH:
            problems.append(f"{where} names a command ({safe_id(key)}): a loop file never names one")
        elif key not in LOADOUT_STEP + HUB_STEP:
            problems.append(f"{where} has the key {safe_id(key)}, which this runner does not know")
    for key in LOADOUT_STEP:
        if key in raw and not (isinstance(raw[key], str) or (raw[key] is None and key != "name")):
            problems.append(f"{where}: {key} is a text")
    ident = raw.get("id", raw.get("name"))
    if not (isinstance(ident, str) and STEP_ID.fullmatch(ident)):
        problems.append(f"{where} needs an `id`: one plain token of at most 60 characters")
        return None
    where = f"step {ident}"
    reg = registry_module.default()
    module = reg.find(raw.get("phase")) if isinstance(raw.get("phase"), str) else None
    if module is None:
        problems.append(f"{where}: phase is not a module of the registry ({safe_id(raw.get('phase'))})")
    hand_in = raw.get("hand_in", [])
    rules = []
    if not (isinstance(hand_in, list) and len(hand_in) <= RULES_CAP):
        problems.append(f"{where}: hand_in is a list of at most {RULES_CAP} rules")
    else:
        for rule in hand_in:
            parsed = parse_rule(rule)
            if parsed is None:
                problems.append(f"{where}: {safe_id(rule)} is not a hand_in rule")
            else:
                rules.append((rule, parsed))
    arguments = raw.get("arguments", [])
    if not (isinstance(arguments, list) and len(arguments) <= ARGS_CAP):
        problems.append(f"{where}: arguments is a list of at most {ARGS_CAP} texts")
        arguments = []
    else:
        for argument in arguments:
            if not _text(argument) or "/" in argument or "\\" in argument or argument.startswith("~") or argument.split("=")[0] in RUNNER_OWNED:
                problems.append(f"{where}: an argument is one line, holds no path, and is not one the runner gives itself ({safe_id(argument)})")
    files = {}
    given = raw.get("argument_files", {})
    if not (isinstance(given, dict) and len(given) <= FILES_CAP):
        problems.append(f"{where}: argument_files is a table of at most {FILES_CAP} options, each with one hand_in rule")
    else:
        fixed = {a.split("=")[0] for a in arguments if isinstance(a, str)}
        for option, rule in given.items():
            parsed = parse_rule(rule)
            if not (isinstance(option, str) and OPTION.fullmatch(option) and option not in RUNNER_OWNED):
                problems.append(f"{where}: {safe_id(option)} is not an option name for argument_files: `--` and a plain token, not one the runner gives itself")
            elif option in fixed:
                problems.append(f"{where}: {option} is in arguments and in argument_files")
            elif parsed is None:
                problems.append(f"{where}: {option}: {safe_id(rule)} is not a hand_in rule")
            elif parsed[0] == "records" or parsed in (("catalogues", "*"), ("ledger", "blank")):
                problems.append(f"{where}: {option}: {rule} cannot resolve to one file; name a document, an input, a catalogue or ledger:latest")
            else:
                files[option] = (rule, parsed)
    doer = raw.get("doer")
    if doer is not None:
        if not (isinstance(doer, dict) and {"role", "shape"} <= set(doer) <= {"role", "shape", "group"} and _text(doer["role"], 100) and doer["shape"] in SHAPES
                and ("group" not in doer or _text(doer["group"], 100))):
            problems.append(f"{where}: doer is {{role, shape}} with a shape of: {', '.join(SHAPES)}, and may add group, the id of a group record")
            doer = None
    needs = raw.get("needs_back", [])
    if not (isinstance(needs, list) and all(n in NEEDS for n in needs) and len(set(needs)) == len(needs)):
        problems.append(f"{where}: needs_back is a list of: {', '.join(NEEDS)}")
        needs = []
    ask = raw.get("ask", {})
    if not (isinstance(ask, dict) and all(k == "path" and v is True for k, v in ask.items())):
        problems.append(f"{where}: ask is {{path = true}} or left out")
        ask = {}
    elif ask and module is not None and module["token"] != "plans":
        problems.append(f"{where}: only plans may ask path (17.10)")
        ask = {}
    follow = raw.get("next")
    if follow is not None and not (isinstance(follow, list) and all(isinstance(x, str) and STEP_ID.fullmatch(x) for x in follow)):
        problems.append(f"{where}: next is a list of step ids")
        follow = None
    return Step(ident, module["token"] if module else None, rules, list(arguments) if isinstance(arguments, list) else [], doer, list(needs),
                dict(ask), follow, files)


def _orient(raw, problems):
    """`[orient]`: `ask_at` and `tell_at`, whole numbers of 1 or more (ranks). {} where the loop states none."""
    if raw is None:
        return {}
    if not (isinstance(raw, dict) and set(raw) <= {"ask_at", "tell_at"}):
        problems.append("orient is a table of ask_at and tell_at only")
        return {}
    for key, value in raw.items():
        if not (isinstance(value, int) and not isinstance(value, bool) and value >= 1):
            problems.append(f"orient.{key} is a whole number of 1 or more (a rank)")
    if isinstance(raw.get("ask_at"), int) and isinstance(raw.get("tell_at"), int) and raw["tell_at"] < raw["ask_at"]:
        problems.append("orient.tell_at is not more important than orient.ask_at")
    return dict(raw)


def _rules(raw, problems):
    """`[[rule]]`: rules in words, each `text` and `checked_by` (one line each). A list of {text, checked_by}."""
    if raw is None:
        return []
    if not (isinstance(raw, list) and len(raw) <= RULES_CAP and all(isinstance(r, dict) and set(r) == {"text", "checked_by"} for r in raw)):
        problems.append(f"rule is a list of at most {RULES_CAP} tables, each with text and checked_by")
        return []
    found = []
    for number, row in enumerate(raw, 1):
        if _text(row["text"], 400) and row["text"] and _text(row["checked_by"], 100) and row["checked_by"]:
            found.append({"text": row["text"], "checked_by": row["checked_by"]})
        else:
            problems.append(f"rule {number}: text and checked_by are one line each")
    return found


def read(source):
    """The Loop of a file (a Path). Raises LoopError with every problem found, each one line."""
    record, notes = records.read(Path(source))
    if record is None:
        raise LoopError([f"the loop file: {notes[0] if notes else 'cannot be read'}"])
    problems = []
    for key in record:
        if key.lower() in COMMANDISH:
            problems.append(f"the loop names a command ({safe_id(key)}): a loop file never names one")
        elif key not in TOP_KEYS:
            problems.append(f"the loop has the key {safe_id(key)}, which this runner does not know")
    if record.get("schema") != SCHEMA:
        problems.append(f"schema is {SCHEMA}")
    if record.get("kind") != KIND:
        problems.append(f"kind is {KIND}")
    if not _text(record.get("id"), 100):
        problems.append("id is one line")
    for key in ("title", "trigger", "automation_mode"):
        if key in record and not _text(record[key], 400):
            problems.append(f"{key} is one line")
    raw_steps = record.get("steps")
    steps = []
    if not (isinstance(raw_steps, list) and 0 < len(raw_steps) <= STEPS_CAP):
        problems.append(f"steps is a list of one to {STEPS_CAP} tables")
    else:
        for number, raw in enumerate(raw_steps, 1):
            step = _step(raw, number, problems)
            if step is not None:
                steps.append(step)
        ids = [s.id for s in steps]
        for ident in sorted({i for i in ids if ids.count(i) > 1}):
            problems.append(f"two steps are called {safe_id(ident)}")
        for step in steps:
            for target in step.next or []:
                if target not in ids:
                    problems.append(f"step {step.id}: next names {safe_id(target)}, which is no step")
    orient, rules = _orient(record.get("orient"), problems), _rules(record.get("rule"), problems)
    if problems:
        raise LoopError(problems)
    return Loop(record["id"], record.get("title", ""), steps, sha256(record), orient, rules)

"""The loop record (docs/slice-2.md, section 3): a `loadout-record/1` of kind `loop`, read as hostile data.

LOADOUT defines the record; this reads it and no second format. A step carries LOADOUT's own keys (name, action, sop, item, inputs, outputs,
waits_for, stop_condition, gate) and, for HUB, `id`, `phase`, `hand_in`, `arguments`, `doer`, `needs_back`, `ask` and `next`. A loop file
never names a command: a key that looks like one, and any key this does not know, is a refusal (unknown is read as the most cautious).
"""

import re
from pathlib import Path

from . import records, registry as registry_module
from .canon import sha256
from .text import is_one_line, safe_id

SCHEMA, KIND = "loadout-record/1", "loop"
TOP_KEYS = {"schema", "id", "kind", "title", "version", "replaces", "tags", "defaults", "gap_notes", "created", "content_hash", "review_date",
            "reference_checks", "trigger", "automation_mode", "steps"}
LOADOUT_STEP = ("name", "action", "sop", "item", "inputs", "outputs", "waits_for", "stop_condition", "gate")
HUB_STEP = ("id", "phase", "hand_in", "arguments", "doer", "needs_back", "ask", "next")
COMMANDISH = {"command", "cmd", "exec", "execute", "run", "shell", "argv", "executable", "script", "program", "args", "env"}
SHAPES = ("person", "single-agent", "curated-swarm", "graph")
NEEDS = ("outcomes", "ledger", "decisions")
STEP_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}")
SLOT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+-]{0,99}")
RUNNER_OWNED = {"--case", "--made-at", "--out", "--context", "--json", "--ask", "--help", "-h"}
STEPS_CAP, RULES_CAP, ARGS_CAP = 50, 40, 40
RULES = ("own-latest", "latest", "inputs", "catalogues", "records", "ledger", "earlier")


class LoopError(Exception):
    def __init__(self, problems):
        super().__init__("; ".join(problems))
        self.problems = list(problems)


class Step:
    def __init__(self, ident, phase, hand_in, arguments, doer, needs_back, ask, follow):
        self.id, self.phase, self.hand_in, self.arguments = ident, phase, hand_in, arguments
        self.doer, self.needs_back, self.ask, self.next = doer, needs_back, ask, follow


class Loop:
    def __init__(self, ident, title, steps, digest):
        self.id, self.title, self.steps, self.hash = ident, title, steps, digest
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
    if text in ("own-latest", "ledger:latest", "ledger:blank", "catalogues:*"):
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
    doer = raw.get("doer")
    if doer is not None:
        if not (isinstance(doer, dict) and set(doer) == {"role", "shape"} and _text(doer["role"], 100) and doer["shape"] in SHAPES):
            problems.append(f"{where}: doer is {{role, shape}} with a shape of: {', '.join(SHAPES)}")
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
                dict(ask), follow)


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
    if problems:
        raise LoopError(problems)
    return Loop(record["id"], record.get("title", ""), steps, sha256(record))

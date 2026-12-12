"""`hub describe --json`: library-describe/1 (contract part 14), and what a phase module's own describe must say (17.7)."""

from . import __version__, case as case_module, phasedoc, records
from .contract import DESCRIBE, TOKEN
from .executor import records as executor_records

EXAMPLE = "hublib/data/examples/case"
DOC = EXAMPLE + "/NOTES_20261215T090000Z.md"
OWNER = EXAMPLE + "/owner.txt"
RECORD = EXAMPLE + "/hub/outcome-1.toml"
DEMO_CASE = "examples/cases/demo"
CASE_LOOP = "examples/loops/main-loop.toml"

# what `describe --json` of a phase module says under `phase` (17.7): key -> what it is
PHASE_KEYS = {
    "inputs": "the input kinds it understands (of the kinds of 17.4)",
    "item_kinds": "its item kinds",
    "kinds": "per item kind, `{kind, acts}`: whether an operator can do an item of that kind and write an outcome against it (17.9, revision 5 E2)",
    "id_shape": "per item kind, the shape of its IDs (a regular expression)",
    "same_thing": "per item kind, what makes two items the same",
    "catalogues": "the catalogues of other libraries it draws on",
    "siblings": "the siblings it may ask, read-only (17.10)",
    "reference_content": "which of its records are reference content",
    "case_work": "which of its records are case work",
    "complete_input": "the input that, when complete, lets it answer with no gaps",
    "decisions": "`delegable`: it calls `records.counts` for every decision it reads, so a decision counts when a person made it or when a list of authorized actions allows it (revision 6)",
}

# an optional key (17.3, A8): a module that prints a view of its document for one reader says how to ask for one
VIEW_KEY = "view"
# an optional key (17.3, C8): a module that can start fresh and replace its newest earlier document says which option asks for it
SUPERSEDE_KEY = "supersede"
# an optional key (17.10, D1): the siblings a module asks directly. Only PLANS may, and only PATH.
ASKS_KEY = "asks"
# an optional key (5.2 H2): a module no item kind of which a lesson can change says `lessons: "none"`; the kit then asks only that a lesson is read and listed
LESSONS_KEY = "lessons"
ASKS_ALLOWED = {"plans": ("path",)}


def phase_problems(said):
    """What a module's describe lacks of 17.7: [] when the `phase` key says everything."""
    phase = said.get("phase") if isinstance(said, dict) else None
    if not isinstance(phase, dict):
        return ["describe has no `phase` key"]
    found = [f"phase.{key} is missing" for key in PHASE_KEYS if key not in phase]
    for key in ("inputs", "item_kinds", "catalogues", "siblings", "reference_content", "case_work"):
        if key in phase and not (isinstance(phase[key], list) and all(isinstance(x, str) for x in phase[key])):
            found.append(f"phase.{key} is a list of texts")
    for key in ("id_shape", "same_thing"):
        if key in phase and not (isinstance(phase[key], dict) and all(isinstance(v, str) for v in phase[key].values())):
            found.append(f"phase.{key} is a table of texts, one per item kind")
    if "complete_input" in phase and not (isinstance(phase["complete_input"], str) and phase["complete_input"]):
        found.append("phase.complete_input is a text")
    if "decisions" in phase and phase["decisions"] != "delegable":
        found.append('phase.decisions is "delegable": the module calls records.counts for every decision it reads')
    if "kinds" in phase:
        rows = phase["kinds"]
        if not (isinstance(rows, list) and all(isinstance(r, dict) and set(r) == {"kind", "acts"} and isinstance(r["kind"], str)
                                               and isinstance(r["acts"], bool) for r in rows)):
            found.append("phase.kinds is a list of {kind, acts}: acts is true or false")
        elif isinstance(phase.get("item_kinds"), list) and sorted(r["kind"] for r in rows) != sorted(phase["item_kinds"]):
            found.append("phase.kinds has a row for each item kind and no other")
    if isinstance(phase.get("item_kinds"), list):
        for key in ("id_shape", "same_thing"):
            if isinstance(phase.get(key), dict) and set(phase["item_kinds"]) != set(phase[key]):
                found.append(f"phase.{key} has an entry for each item kind and no other")
    if VIEW_KEY in phase:
        view = phase[VIEW_KEY]
        if not (isinstance(view, dict) and set(view) == {"option", "values"} and isinstance(view["option"], str)
                and view["option"].startswith("--") and isinstance(view["values"], list) and view["values"]
                and all(isinstance(v, str) and v for v in view["values"])):
            found.append("phase.view is {option: `--...`, values: a list of the values to try}")
    if SUPERSEDE_KEY in phase:
        sup = phase[SUPERSEDE_KEY]
        if not (isinstance(sup, dict) and set(sup) == {"option"} and isinstance(sup["option"], str) and sup["option"].startswith("--")):
            found.append("phase.supersede is {option: `--...`}: the option, taking no value, that makes it supersede its newest earlier document")
    if LESSONS_KEY in phase and phase[LESSONS_KEY] != "none":
        found.append('phase.lessons is "none" where no item kind of the module can be changed by a lesson, and is left out otherwise')
    if ASKS_KEY in phase:
        asks = phase[ASKS_KEY]
        listed = list(asks) if isinstance(asks, (dict, list)) else None
        if listed is None or not all(isinstance(x, str) and phasedoc.TOKEN_WORD.fullmatch(x) for x in listed):
            found.append("phase.asks is an object whose keys are module tokens, or a list of them")
        else:
            for sibling in listed:
                if sibling not in ASKS_ALLOWED.get(said.get("library"), ()):
                    found.append(f"phase.asks lists {sibling}: no phase module calls another, and the one exception is PLANS asking PATH (17.10)")
            if isinstance(phase.get("siblings"), list):
                found += [f"phase.asks lists {x}, which phase.siblings does not" for x in listed if x not in phase["siblings"]]
    if isinstance(phase.get("inputs"), list):
        found += [f"phase.inputs names {x}, which is not a kind of 17.4" for x in phase["inputs"] if x not in phasedoc.INPUT_KINDS]
    return found


def _command(name, emits, arguments, example, unknown=None):
    row = {"name": name, "emits": emits, "arguments": arguments, "example": example}
    if unknown:
        row["unknown"] = unknown
    return row


EXEC_CASE = "examples/cases/exec-demo"
EXEC_TABLE = "examples/adapters/adapters.toml"
ANSWER = "library-answer/1"
COMMANDS = (
    _command("check", ANSWER, ["file", "inputs", "json"], ["check", DOC, "--json"], ["check", "no-such-file.md", "--json"]),
    _command("show", ANSWER, ["file", "json"], ["show", DOC, "--json"], ["show", "no-such-file.md", "--json"]),
    _command("outcome new", ANSWER, ["document", "item", "json"], ["outcome", "new", DOC, "NOTE-001", "--json"],
             ["outcome", "new", DOC, "NOTE-999", "--json"]),
    _command("issue new", ANSWER, ["document", "item", "json"], ["issue", "new", DOC, "NOTE-001", "--json"],
             ["issue", "new", DOC, "NOTE-999", "--json"]),
    _command("missing", ANSWER, ["document", "records", "json"], ["missing", DOC, EXAMPLE + "/hub", "--json"],
             ["missing", "no-such-file.md", "--json"]),
    _command("proposal new", ANSWER, ["file", "line", "library", "json"], ["proposal", "new", OWNER, "2", "--json"],
             ["proposal", "new", OWNER, "999", "--json"]),
    _command("decision new", ANSWER, ["document", "item", "under", "entry", "level-from", "json"], ["decision", "new", DOC, "NOTE-001", "--json"],
             ["decision", "new", DOC, "NOTE-999", "--json"]),
    _command("decide check", ANSWER, ["decision", "document", "inputs", "json"], ["decide", "check", EXAMPLE + "/hub/decision-2.toml", DOC, "--json"],
             ["decide", "check", "no-such-file.toml", DOC, "--json"]),
    _command("decide who", ANSWER, ["document", "row", "inputs", "json"], ["decide", "who", DOC, "NOTE-001", "--json"],
             ["decide", "who", DOC, "NOTE-999", "--json"]),
    _command("record check", ANSWER, ["file", "json"], ["record", "check", RECORD, "--json"],
             ["record", "check", "no-such-file.toml", "--json"]),
    _command("registry", ANSWER, ["token", "json"], ["registry", "--json"], ["registry", "nosuch", "--json"]),
    _command("describe", DESCRIBE, ["json"], ["describe", "--json"]),
    # slice 2: the case and the loop. Each one that writes also answers `--dry-run`, which says what it would do and changes nothing; the
    # example of each is that dry run on the invented case in examples/
    _command("case new", ANSWER, ["store", "id", "loop", "name", "opened-at", "dry-run", "json"],
             ["case", "new", "--store", "examples", "--id", "demo-2", "--loop", CASE_LOOP, "--opened-at", "2026-12-09T09:00:00Z", "--dry-run", "--json"],
             ["case", "new", "--store", "examples", "--id", "demo-2", "--loop", "no-such-loop.toml", "--opened-at", "2026-12-09T09:00:00Z", "--json"]),
    _command("case add", ANSWER, ["case", "kind", "files", "dry-run", "json"],
             ["case", "add", DEMO_CASE, "inputs", "examples/loops", "--dry-run", "--json"], ["case", "add", "no-such-case", "inputs", "x", "--json"]),
    _command("case index", ANSWER, ["case", "dry-run", "json"], ["case", "index", DEMO_CASE, "--dry-run", "--json"],
             ["case", "index", "no-such-case", "--json"]),
    _command("case status", ANSWER, ["case", "json"], ["case", "status", DEMO_CASE, "--json"], ["case", "status", "no-such-case", "--json"]),
    _command("case replay", ANSWER, ["case", "out", "commands", "context", "dry-run", "json"],
             ["case", "replay", DEMO_CASE, "--out", "replay-out", "--dry-run", "--json"], ["case", "replay", "no-such-case", "--out", "x", "--json"]),
    _command("loop next", ANSWER, ["case", "commands", "context", "json"], ["loop", "next", DEMO_CASE, "--json"],
             ["loop", "next", "no-such-case", "--json"]),
    _command("loop step", ANSWER, ["case", "made-at", "step", "ask", "owed-anyway", "by", "commands", "context", "dry-run", "json"],
             ["loop", "step", DEMO_CASE, "--dry-run", "--json"], ["loop", "step", "no-such-case", "--json"]),
    _command("loop run", ANSWER, ["case", "made-at", "made-at-from", "until", "ask", "commands", "context", "dry-run", "json"],
             ["loop", "run", DEMO_CASE, "--dry-run", "--json"], ["loop", "run", "no-such-case", "--json"]),
    # the orient check (docs/orient.md): is the work still pointed at the goal; the progress form; what checks each rule of a loop
    _command("orient", ANSWER, ["case", "made-at", "dry-run", "json"], ["orient", DEMO_CASE, "--made-at", "2026-12-09T09:00:00Z", "--dry-run", "--json"],
             ["orient", "no-such-case", "--made-at", "2026-12-09T09:00:00Z", "--json"]),
    _command("progress new", ANSWER, ["document", "item", "json"], ["progress", "new", DOC, "NOTE-001", "--json"],
             ["progress", "new", DOC, "NOTE-999", "--json"]),
    # handing a step to a doer and taking the work back (docs/doers.md): files in, files out; nothing is launched
    _command("doer brief", ANSWER, ["case", "step", "made-at", "out", "adapters", "dry-run", "json"],
             ["doer", "brief", DEMO_CASE, "--made-at", "2026-12-09T09:00:00Z", "--adapters", EXEC_TABLE, "--dry-run", "--json"],
             ["doer", "brief", "no-such-case", "--made-at", "2026-12-09T09:00:00Z", "--json"]),
    _command("doer back", ANSWER, ["case", "folder", "step", "made-at", "dry-run", "json"],
             ["doer", "back", DEMO_CASE, "examples/loops", "--made-at", "2026-12-09T09:00:00Z", "--dry-run", "--json"],
             ["doer", "back", "no-such-case", "x", "--made-at", "2026-12-09T09:00:00Z", "--json"]),
    # the executor (docs/executor.md): what may be started is only what the hub's own table lists
    _command("exec adapters", ANSWER, ["adapters", "context", "dry-run", "json"], ["exec", "adapters", "--json"],
             ["exec", "adapters", "--adapters", "no-such-table.toml", "--json"]),
    # the executor (docs/executor.md): one call of an adapter per verb; every example below is a dry run or a reading, so nothing is started
    _command("exec launch", ANSWER, ["case", "step", "adapter", "adapters", "context", "made-at", "by", "as-role", "entry", "dry-run", "json"],
             ["exec", "launch", EXEC_CASE, "--made-at", "2026-12-13T12:00:00Z", "--adapters", EXEC_TABLE, "--dry-run", "--json"],
             ["exec", "launch", "no-such-case", "--made-at", "2026-12-13T12:00:00Z", "--dry-run", "--json"]),
    _command("exec act", ANSWER, ["case", "action", "undo", "params", "reason", "evidence", "adapter", "adapters", "context", "made-at", "by", "as-role", "entry", "dry-run", "json"],
             ["exec", "act", EXEC_CASE, "--action", "action.isolate-workstation", "--params", "examples/adapters/launcher.json", "--reason", "an intruder is active",
              "--made-at", "2026-12-13T12:00:00Z", "--by", "model:helper", "--as-role", "incident-responder", "--entry", "ACT-BG-01", "--adapters", EXEC_TABLE, "--dry-run", "--json"],
             ["exec", "act", "no-such-case", "--action", "action.isolate-workstation", "--made-at", "2026-12-13T12:00:00Z", "--dry-run", "--json"]),
    _command("exec run", ANSWER, ["case", "request", "copy-out", "adapters", "context", "made-at", "by", "as-role", "entry", "dry-run", "json"],
             ["exec", "run", EXEC_CASE, "req-bfe0d2f79cb0", "--made-at", "2026-12-13T12:00:00Z", "--adapters", EXEC_TABLE, "--dry-run", "--json"],
             ["exec", "run", "no-such-case", "req-bfe0d2f79cb0", "--made-at", "2026-12-13T12:00:00Z", "--dry-run", "--json"]),
    _command("exec status", ANSWER, ["case", "exe", "ask", "made-at", "adapters", "context", "dry-run", "json"], ["exec", "status", EXEC_CASE, "exe-8c18522afdbe", "--json"],
             ["exec", "status", "no-such-case", "--json"]),
    _command("exec stop", ANSWER, ["case", "exe", "made-at", "by", "reason", "adapters", "context", "dry-run", "json"],
             ["exec", "stop", EXEC_CASE, "exe-8c18522afdbe", "--made-at", "2026-12-13T12:00:00Z", "--by", "person:owner", "--adapters", EXEC_TABLE, "--dry-run", "--json"],
             ["exec", "stop", "no-such-case", "exe-8c18522afdbe", "--made-at", "2026-12-13T12:00:00Z", "--by", "person:owner", "--dry-run", "--json"]),
    _command("exec who", ANSWER, ["case", "request", "made-at", "adapters", "keys", "context", "json"], ["exec", "who", EXEC_CASE, "req-bfe0d2f79cb0", "--json"],
             ["exec", "who", "no-such-case", "req-bfe0d2f79cb0", "--json"]),
    _command("exec form", ANSWER, ["case", "request", "entry", "made-at", "adapters", "keys", "context", "json"], ["exec", "form", EXEC_CASE, "req-bfe0d2f79cb0", "--json"],
             ["exec", "form", "no-such-case", "req-bfe0d2f79cb0", "--json"]),
    _command("exec replay", ANSWER, ["case", "out", "dry-run", "json"], ["exec", "replay", EXEC_CASE, "--dry-run", "--json"], ["exec", "replay", "no-such-case", "--dry-run", "--json"]),
    _command("loop rules", ANSWER, ["loop", "json"], ["loop", "rules", CASE_LOOP, "--json"], ["loop", "rules", "no-such-loop.toml", "--json"]),
)


def build():
    return {
        "schema": DESCRIBE, "contract": 1, "library": TOKEN, "version": __version__,
        "title": "Human-agent Unified Broker, slice 2: the phase-document contract, the registry, the conformance kit, the case, the loop and the runner",
        "schemas": {
            "library-answer/1": {"private": False, "maps": []},
            DESCRIBE: {"private": False, "maps": []},
            phasedoc.SCHEMA: {"private": True, "form": "markdown", "maps": [], "hash": {"field": "sha256", "without": ["sha256"]}},
            **{schema: {"private": True, "form": "toml", "maps": [], "hash": None} for schema in sorted(records.KEYS)},
            case_module.CASE: {"private": True, "form": "toml", "maps": [], "hash": None},
            case_module.RUN: {"private": True, "form": "json", "maps": [], "hash": None},
            case_module.INDEX: {"private": True, "form": "json", "maps": [], "hash": None},
            "hub-orient/1": {"private": True, "form": "json", "maps": [], "hash": None},
            "phase-progress/1": {"private": True, "form": "toml", "maps": [], "hash": None},
            "hub-brief/1": {"private": True, "form": "json", "maps": [], "hash": None},
            "hub-back/1": {"private": True, "form": "json", "maps": [], "hash": None},
            **{schema: {"private": True, "form": "json", "maps": [], "hash": None} for schema in executor_records.SCHEMAS},
        },
        "commands": [dict(c) for c in COMMANDS],
        "tools": [],
        "vocab": {
            "status": [], "status_scope": None, "sections": [], "kinds": [], "action_effect": ["read-only"], "gates": [],
            "dispositions": list(records.DECISIONS),
            "item_states": list(phasedoc.STATES), "input_kinds": list(phasedoc.INPUT_KINDS),
            "change_words": list(phasedoc.CHANGES), "cause_kinds": list(phasedoc.CAUSES),
            "outcome_results": list(records.RESULTS), "issue_kinds": list(records.ISSUE_KINDS),
            "decision_origins": list(records.ORIGINS), "action_decisions": list(records.DECIDES), "action_tells": list(records.TELLS),
        },
        "phase": None,
        "part17_revision": phasedoc.REVISION,
        "part17_patch": phasedoc.PATCH,
        "phase_describe_keys": dict(PHASE_KEYS),
        "private_inputs": ["--context", "FAMILY_PRIVATE_DIR"],      # `--context DIR`, else FAMILY_PRIVATE_DIR; only <dir>/hub/ is read
        "exit": {"0": "done", "1": "refused or a failed check", "2": "input it does not know", "3": "served, with a note"},
        "limits": {"text": phasedoc.TEXT_CAP if hasattr(phasedoc, "TEXT_CAP") else 400, "document_bytes": phasedoc.MAX_BYTES,
                   "screen": f"{phasedoc.SCREEN_LINES} lines of at most {phasedoc.SCREEN_WIDTH} characters"},
    }

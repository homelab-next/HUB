"""What an execution is made of, as pure functions (docs/executor.md, section 6): the reading of an adapter's answer, the state a call comes to, the gate's
part of the record and the record itself. `run.py` calls them after ONE call of an adapter; `replay.py` calls the same ones on what the case kept, so the same
request, decisions and adapter answer give the same bytes. Nothing here starts a process, reads a clock or writes a file.
"""

from .. import records as spine
from ..canon import dumps, sha256_bytes
from ..text import shown
from . import records as xr, request as request_module

LIMIT = 64 * 1024
ENDED = ("finished", "failed", "stopped")


class RunError(Exception):
    """The call ends here with `code` (1 refused, 2 input it does not know) and one line."""

    def __init__(self, code, *lines):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, list(lines)


def read_answer(raw):
    """(the object, None) of what was printed, or (None, why in one line): one line of JSON and nothing else."""
    if len(raw) > LIMIT:
        return None, f"the answer is more than {LIMIT} bytes"
    body = raw[:-1] if raw.endswith(b"\n") else raw
    if not body or b"\n" in body or b"\r" in body or not body.startswith(b"{"):
        return None, "the answer is not one line of JSON"
    record, notes = spine.read(body)
    if record is None:
        return None, "the answer " + (notes[0] if notes else "cannot be read").removeprefix("the record ")
    return record, None


def shown_arguments(verb):
    """The arguments of a verb as they are recorded: `<request>`, `<in>`, `<back>`, `<out>`, `<case>`, `<notice>` in place of every path, and
    `<handle>` for a handle; the command itself is never recorded."""
    table = {"start": ["start", "--request", "<request>", "--in", "<in>", "--back", "<back>", "--case", "<case>", "--json"],
             "status": ["status", "--handle", "<handle>", "--json"], "stop": ["stop", "--handle", "<handle>", "--json"],
             "do": ["do", "--request", "<request>", "--out", "<out>", "--json"], "undo": ["undo", "--request", "<request>", "--out", "<out>", "--json"],
             "send": ["send", "--notice", "<notice>", "--json"], "describe": ["describe", "--json"]}
    return list(table[verb])


def handed(request):
    """[{name, sha256}] of what is handed over in the work folder: `request.json` and, for a launch, each file of the brief under `in/`."""
    rows = [{"name": "request.json", "sha256": sha256_bytes(dumps(request).encode("utf-8"))}]
    if request["kind"] == "launch":
        rows += [{"name": f"in/{r['name']}", "sha256": r["sha256"]} for r in request["inputs"]]
    return rows


def answer_info(called, relative, raw):
    """`{file, sha256, ok, state, handle, note}` of a kept answer; ok, state and handle are null where the answer is not usable."""
    if called is not None and called.usable:
        a = called.answer
        return {"file": relative, "sha256": sha256_bytes(raw), "ok": a["ok"], "state": a["state"], "handle": a["handle"], "note": shown(a["note"], 200)[0]}
    return {"file": relative, "sha256": sha256_bytes(raw) if raw else None, "ok": None, "state": None, "handle": None, "note": None}


def info_of_file(case, relative, verb):
    """(`answer_info`, the raw bytes or None) read again from a kept answer file (a replay): what the answer comes to, as it came to then."""
    path = case.root / relative if relative else None
    if path is None or path.is_symlink() or not path.is_file():
        return {"file": relative, "sha256": None, "ok": None, "state": None, "handle": None, "note": None}, None
    raw = path.read_bytes()
    record, why = read_answer(raw)
    usable = record is not None and not xr.answer_problems(record, verb)

    class Seen:
        pass
    seen = Seen()
    seen.usable, seen.answer = usable, record if usable else None
    return answer_info(seen, relative, raw), raw


def exec_state(kind, answer, problem):
    """The state of an execution, in the words of the spec."""
    word = answer["state"]
    if word is None:
        return "not started" if problem == "the adapter cannot be started" else xr.NOT_KNOWN
    if word == "refused":
        return "refused by the adapter"
    if kind == "launch":
        return {"running": "started", "finished": "finished", "failed": "failed"}[word]
    return word


def succeeded(answer, state):
    return answer["ok"] is True and state in ("done", "started", "finished")


def gate_part(answer):
    return {"verdict": "go", "passed_by": answer["passed_by"], "reason": shown(answer["reason"], 400)[0],
            "decisions": [{k: d[k] for k in ("id", "sha256", "by", "by_is", "decision", "passes", "reason")} for d in answer["decisions"]][:xr.CAPS["decisions"]],
            "entry": answer["entry"], "list": answer["list"], "level": answer["level"], "level_record": answer["level_record"], "tell": answer["tell"],
            "loop_mode": answer["loop_mode"], "loadout": answer["loadout"]}


def told_when(answer):
    if answer["passed_by"] == "a person":
        return "not told: a person decided"
    return "now" if answer["tell"] == "now" else "after"


def make_record(request, at, adapter_ref, answer, notices, exit_code, info, outputs, notes, problem, handed_rows):
    """The hub-exec/1 of an execution: a function of what it is handed, so that the same request, decisions and adapter answer give the same bytes."""
    state = exec_state(request["kind"], info, problem)
    record = {"schema": xr.EXEC, "id": request_module.exe_id(request), "case": request["case"], "made_at": at,
              "request": {"id": request["id"], "sha256": request["sha256"]}, "kind": request["kind"], "word": request["word"], "verb": request["verb"],
              "step": request["step"], "adapter": adapter_ref, "gate": gate_part(answer), "told": {"when": told_when(answer), "notices": notices},
              "handed": handed_rows, "command": {"adapter": request["adapter"]["name"], "arguments": shown_arguments(request["verb"])},
              "exit": exit_code, "answer": info, "outputs": outputs, "state": state, "notes": notes}
    why = problem_of_state(problem, info, state)
    if why:
        record["problem"] = why
    return record


def problem_of_state(problem, info, state):
    """The one line of why a call failed: the call's own problem, or what the adapter said."""
    if problem:
        return shown(problem, 200)[0]
    if state in ("failed", "refused by the adapter"):
        return shown(f"the adapter answered {info['state']}" + (f": {info['note']}" if info["note"] else ""), 200)[0]
    return None


# ------------------------------------------------------------------------------------------------------------------ run

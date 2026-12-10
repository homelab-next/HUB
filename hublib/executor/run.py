"""Running a request (docs/executor.md, sections 5 and 6): the gate, the claim, the notice before, the work folder, ONE call of the adapter's verb, the
kept answer, the files it handed back, the notice after and the execution record. The hub never waits for an adapter, never polls one and never
tries one again: it makes one call per verb and writes what it learned.

This module starts nothing itself: it calls `adapters.py`. What an adapter prints or writes is hostile data: read as data, capped, kept, never run,
imported or followed. No clock is read; every time is given. No path of this machine goes into any record.
"""

import os
import stat
from pathlib import Path

from .. import case as case_module, records as spine
from ..canon import dumps, sha256_bytes
from ..text import TOKEN, is_one_line, safe_id, shown
from . import adapters as adapters_module, delegate, gate as gate_module, records as xr, request as request_module, store, table as table_module, tell

FILE_CAP = 1024 * 1024


class RunError(Exception):
    """The call ends here with `code` (1 refused, 2 input it does not know) and one line."""

    def __init__(self, code, *lines):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, list(lines)


def _new(path, raw):
    """Write a file that must not be there; True when written, False when it already was."""
    os.makedirs(path.parent, exist_ok=True)
    try:
        with open(path, "xb") as handle:
            handle.write(raw)
    except FileExistsError:
        return False
    return True


def handed(request):
    """[{name, sha256}] of what is handed over in the work folder: `request.json` and, for a launch, each file of the brief under `in/`."""
    rows = [{"name": "request.json", "sha256": sha256_bytes(dumps(request).encode("utf-8"))}]
    if request["kind"] == "launch":
        rows += [{"name": f"in/{r['name']}", "sha256": r["sha256"]} for r in request["inputs"]]
    return rows


def describe_dir(table):
    return Path(table.source).resolve().parent if table.source else Path.cwd()


def places_of(case):
    return [str(case.root), str(store.store_root(case))]


def adapter_facts(table, request, cwd, case):
    """(the facts the gate asks of the adapter, the Called of `describe` or None): `describe` is called once; an adapter not in the table is not asked."""
    one = table.find(request["adapter"]["kind"], request["adapter"]["name"])
    if one is None:
        return {"found": False}, None, None
    got, digest = adapters_module.describe(one, cwd, places_of(case))
    if not got.usable:
        return {"found": True, "usable": False}, got, one
    a = got.answer
    return {"found": True, "usable": True, "describe_sha256": digest, "version": a["version"], "shapes": a["shapes"], "actions": a["actions"], "verbs": a["verbs"]}, got, one


def file_request(case, request):
    """Write the request into `exec/requests/` once (the same inputs make the same bytes, so a request that is there is left as it is)."""
    _new(case.root / "exec" / "requests" / f"{request['id']}.json", dumps(request).encode("utf-8"))
    return f"exec/requests/{request['id']}.json"


def file_decision(case, decision):
    """Write a decision the caller stated into `records/decisions/` once."""
    _new(case.root / "records" / "decisions" / f"{decision['id']}.json", dumps(decision).encode("utf-8"))
    return f"records/decisions/{decision['id']}.json"


def check_inputs(case, request):
    """Why what the request hashed is no longer what the case holds (nothing is then handed over), or None."""
    try:
        if request["kind"] == "launch":
            now = request_module._inputs_of_brief(case, request["brief"]["folder"])
            if now != request["inputs"]:
                return "the brief folder is no longer what the request hashed"
            return None
    except request_module.RequestError as error:
        return error.lines[0]
    for row in request["inputs"]:
        path = case.root / row["path"]
        if path.is_symlink() or not path.is_file() or case_module.file_hash(path) != row["sha256"]:
            return f"{safe_id(row['name'])} is no longer what the request hashed"
    return None


def lay_out(case, request, work):
    """Make the work folder new and put in it what is handed: `request.json`, `in/` (the brief, byte for byte), `back/` and `out/` (empty)."""
    os.makedirs(work.parent, exist_ok=True)
    os.mkdir(work)
    _new(work / "request.json", dumps(request).encode("utf-8"))
    if request["kind"] == "launch":
        os.mkdir(work / "in")
        os.mkdir(work / "back")
        for row in request["inputs"]:
            _new(work / "in" / row["name"], (case.root / row["path"]).read_bytes())
    else:
        os.mkdir(work / "out")


# ------------------------------------------------------------------------------------------------------------------ what an answer comes to

def kept(case, exe, verb, raw, suffix=""):
    """The kept answer of a call: written byte for byte under `exec/answers/` (nothing is kept where nothing was printed). Returns the relative path or None."""
    if not raw:
        return None
    relative = f"exec/answers/{exe}.{verb}{suffix}.json"
    if not _new(case.root / relative, raw):
        if (case.root / relative).read_bytes() != raw:
            raise RunError(1, f"{relative} exists and is not what the adapter printed: nothing is written over it")
    return relative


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
    record, why = adapters_module._read(raw)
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


# ------------------------------------------------------------------------------------------------------------------ what comes back

def take_outputs(case, exe, out):
    """({kept: [{name, path, sha256}], set_aside: [{name, why}]}): at most 20 files of `out/`, each a plain-token name of at most 1 MiB, copied to
    `exec/out/<exe id>/`; a link, a device, a folder, a larger file or another name is set aside and named. Nothing is run, imported or followed."""
    keep, aside = [], []
    try:
        names = sorted(os.listdir(out))
    except OSError:
        return {"kept": [], "set_aside": [{"name": "out", "why": "the folder cannot be read"}]}
    for name in names:
        label = shown(name, 100)[0] if is_one_line(name, 100) and name else safe_id(name)
        full = Path(out) / name
        try:
            mode = os.lstat(full).st_mode
        except OSError:
            aside.append({"name": label, "why": "cannot be read"})
            continue
        if not TOKEN.fullmatch(name) or len(name) > 100:
            aside.append({"name": safe_id(name), "why": "its name is not one plain token"})
        elif stat.S_ISLNK(mode):
            aside.append({"name": label, "why": "is a link: a link is never followed"})
        elif stat.S_ISDIR(mode):
            aside.append({"name": label, "why": "is a folder"})
        elif not stat.S_ISREG(mode):
            aside.append({"name": label, "why": "is neither a file nor a folder"})
        elif os.stat(full).st_size > FILE_CAP:
            aside.append({"name": label, "why": f"is larger than {FILE_CAP} bytes"})
        elif len(keep) >= xr.CAPS["files"]:
            aside.append({"name": label, "why": f"is past the {xr.CAPS['files']} files that are kept"})
        else:
            try:
                raw = full.read_bytes()
            except OSError:
                aside.append({"name": label, "why": "cannot be read"})
                continue
            relative = f"exec/out/{exe}/{name}"
            if not _new(case.root / relative, raw):
                aside.append({"name": label, "why": "a file of that name is already kept: nothing is written over it"})
                continue
            keep.append({"name": name, "path": relative, "sha256": sha256_bytes(raw)})
    return {"kept": keep, "set_aside": aside[:100]}


def copy_out(case, rows, folder):
    """A copy of the kept files into a folder the caller names (not recorded); returns how many were copied."""
    target = Path(folder)
    if target.is_symlink() or not target.is_dir():
        raise RunError(2, "--copy-out is a folder that exists")
    count = 0
    for row in rows:
        if _new(target / row["name"], (case.root / row["path"]).read_bytes()):
            count += 1
    return count


# ------------------------------------------------------------------------------------------------------------------ the record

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
              "handed": handed_rows, "command": {"adapter": request["adapter"]["name"], "arguments": adapters_module.shown_arguments(request["verb"])},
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

class Outcome:
    """What `run` came to: `code` (0 ran and the adapter said ok, 1 refused, rejected or failed, 3 asks), `lines`, `data`."""

    def __init__(self, code, lines, data):
        self.code, self.lines, self.data = code, lines, data


def decide(case, request, args, table, at):
    """The decision the caller states in the same call (`--by`, `--as-role`, `--entry`): made, filed, and read by the gate like any other. Returns
    (the decision or None, a note, the relative path filed or None). Nothing is decided by the hub: the caller did."""
    by, role, entry = getattr(args, "by", None), getattr(args, "as_role", None), getattr(args, "entry", None)
    if by is None and role is None:
        if entry:
            return None, "--entry goes with --by and --as-role", None
        return None, None, None
    if by is None or role is None:
        raise RunError(2, "--by and --as-role go together")
    try:
        request_module._principal(by, role, True)
    except request_module.RequestError as error:
        raise RunError(2, *error.lines)
    facts = gate_module.Facts(case)
    decision, note = delegate.make(request, facts, by, role, entry, at)
    if decision is None:
        return None, note, None
    return decision, note, file_decision(case, decision)


def run(case, request, table, args, at, copy_to=None):
    """Judge a request and, on `go`, run it: ONE call of the adapter's verb. Returns an Outcome. Raises RunError."""
    if not case_module.is_time(at):
        raise RunError(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock")
    cwd = describe_dir(table)
    file_request(case, request)
    decision, note, filed = decide(case, request, args, table, at)
    facts = gate_module.Facts(case)
    info, described, one = adapter_facts(table, request, cwd, case)
    answer = gate_module.verdict(request, case, at, adapter=info, unreviewed=table.unreviewed, facts=facts)
    base = {"request": request, "decision": decision, "decision_note": note, "decision_file": filed, "gate": answer}
    lines = [f"request {request['id']}: {request['kind']} {request['word']}"]
    if filed:
        lines.append(f"filed {filed}: {note}")
    elif note:
        lines.append(f"no decision filed: {note}")
    if answer["verdict"] != "go":
        from . import cli as cli_module
        lines += cli_module.gate_lines(answer)
        case_module.write_index(case)
        code = 3 if answer["verdict"] == "ask" else 1
        lines.append("nothing was started" + (": the request stays filed and is owed" if code == 3 else ""))
        return Outcome(code, lines, {**base, "started": False, "exec": None})
    exe = request_module.exe_id(request)
    work = store.work_folder(case, exe)
    if os.path.lexists(work):
        raise RunError(1, f"the work folder of {exe} exists: nothing is written over it, and nothing was started")
    why = check_inputs(case, request)
    if why:
        raise RunError(1, why + ": nothing was started")
    # the claim: from here the request is never run again
    if not _new(case.root / "exec" / "claims" / request["id"], (request["sha256"] + "\n").encode("utf-8")):
        raise RunError(1, "this request was already run, or is being run")
    notices = []
    told = told_when(answer)
    passed = _decision_named(facts, answer)
    place = describe_dir(table)
    if told == "now" and passed is not None:
        before = tell.notice(request, passed, "before", at)
        path = _write_notice(case, before)
        notices.append({"id": before["id"], "sha256": spine.sha256_of(before), "delivery": send(table, case.root / path, place, places_of(case))})
    lay_out(case, request, work)
    handed_rows = handed(request)
    places = [*places_of(case), str(work)]
    if request["kind"] == "launch":
        called = adapters_module.start(one, work / "request.json", work / "in", work / "back", case.root, work, places)
    else:
        called = adapters_module.act(one, request["verb"], work / "request.json", work / "out", work, places)
    relative = kept(case, exe, request["verb"], called.raw)
    info_ = answer_info(called, relative, called.raw)
    state = exec_state(request["kind"], info_, called.problem)
    outputs = {"kept": [], "set_aside": []}
    if request["kind"] == "action":
        outputs = take_outputs(case, exe, work / "out")
        if copy_to is not None and outputs["kept"]:
            copy_out(case, outputs["kept"], copy_to)
    if told == "now" and passed is not None:
        after = tell.notice(request, passed, "after", at, state, info_["note"] or "")
        path = _write_notice(case, after)
        notices.append({"id": after["id"], "sha256": spine.sha256_of(after), "delivery": send(table, case.root / path, place, places_of(case))})
    ref = {"name": request["adapter"]["name"], "kind": request["adapter"]["kind"], "version": info.get("version"), "describe_sha256": info.get("describe_sha256")}
    code = called.exit if -1 <= called.exit <= 255 else -1
    record = make_record(request, at, ref, answer, notices, code, info_, outputs, called.notes, called.problem, handed_rows)
    problems = xr.exec_problems(record)
    if problems:
        raise RunError(1, "the record of the execution is not whole (" + problems[0] + "): the adapter ran and the claim stands")
    _new(case.root / "exec" / "runs" / f"{exe}.json", dumps(record).encode("utf-8"))
    case_module.write_index(case)
    ok = succeeded(info_, state)
    lines += [f"gate: go: {answer['reason']}", f"{request['verb']} called once: {state}" + (f": {info_['note']}" if info_["note"] else ""), f"execution {exe} recorded"]
    for row in notices:
        lines.append(f"notice {row['id']}: {row['delivery']}")
    for row in outputs["kept"]:
        lines.append(f"kept {row['path']}")
    for row in outputs["set_aside"]:
        lines.append(f"set aside {row['name']}: {row['why']}")
    if record.get("problem"):
        lines.append(f"problem: {record['problem']}")
    return Outcome(0 if ok else 1, lines, {**base, "started": True, "exec": record})


def send(table, notice_path, cwd, places=()):
    """The delivery of a notice written at `notice_path`: one call of the notifier's `send`, or `no notifier is listed`."""
    notifiers = table.of("notify")
    if not notifiers:
        return "no notifier is listed"
    return tell.delivery(adapters_module.send(notifiers[0], notice_path, cwd, places))


def _decision_named(facts, answer):
    """The newest decision that passed, by the gate's own list of the decisions it read (for the notice of a go a filed decision made)."""
    ids = [d["id"] for d in answer["decisions"] if d["passes"]]
    found = [rec for rec, _ in facts.decisions if rec["id"] in ids]
    found.sort(key=lambda r: (r["made_at"], r["id"]))
    return found[-1] if found else None


def _write_notice(case, note):
    relative = tell.file_name(note)
    _new(case.root / relative, tell.render(note))
    return relative


# ------------------------------------------------------------------------------------------------------------------ events: status and stop

ENDED = ("finished", "failed", "stopped")


def launch_of(case, exe):
    """(the record of a launch, its request) or a RunError."""
    if not xr.EXE.fullmatch(exe or ""):
        raise RunError(2, "the execution is an exe- id: exe- and twelve hex digits")
    found = store.run_of(case, exe)
    if found is None or found["kind"] != "launch":
        raise RunError(1, f"no launch {safe_id(exe)} is recorded in this case")
    return found, store.request_of(case, found["request"]["id"])


def event(case, table, exe, what, at, by=None, reason=None, dry=False):
    """ONE call of a launcher's `status` or `stop` on a recorded launch, and one event written about it. The hub never asks twice in a call and never
    asks on its own. Returns (the event or None, lines); in a dry run nothing is called and nothing is written. Raises RunError."""
    if not case_module.is_time(at):
        raise RunError(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock")
    if what == "stop":
        if not (isinstance(by, str) and spine.PRINCIPAL.fullmatch(by)):
            raise RunError(2, "--by is person:, model: or persona: and a name (who asked: a stated claim)")
        if reason is not None and not (is_one_line(reason, 200) and reason):
            raise RunError(2, "--reason is one printable line of 1 to 200 characters")
    launch, request = launch_of(case, exe)
    adapter = table.find("launch", launch["adapter"]["name"])
    if adapter is None:
        raise RunError(1, f"the launcher {safe_id(launch['adapter']['name'])} is not in the table of adapters: nothing is called")
    handle = launch["answer"]["handle"]
    if handle is None:
        raise RunError(1, f"{exe} has no handle (the adapter gave none): there is nothing to ask about")
    seq = len(store.events_of(case, exe)) + 1
    if dry:
        return None, [f"dry run: {what} would be called ONCE on {exe} through {adapter.name} (at most {adapter.seconds} seconds)",
                      f"it would write exec/events/{exe}.{seq}.json and exec/answers/{exe}.{what}.{seq}.json", "nothing was started and nothing was written"]
    work = store.work_folder(case, exe)
    cwd = work if work.is_dir() else describe_dir(table)
    called = (adapters_module.status if what == "status" else adapters_module.stop)(adapter, handle, cwd, [*places_of(case), str(work)])
    relative = f"exec/answers/{exe}.{what}.{seq}.json"
    if not _new(case.root / relative, called.raw):
        raise RunError(1, f"{relative} exists: nothing is written over it")
    info = answer_info(called, relative, called.raw)
    code = called.exit if -1 <= called.exit <= 255 else -1
    note = {"file": relative, "sha256": info["sha256"], "ok": info["ok"], "state": info["state"], "note": info["note"]}
    record = {"schema": xr.EVENT, "id": f"evt-{exe[4:]}-{seq}", "exec": {"id": exe, "sha256": spine.sha256_of(launch)}, "case": case.meta["id"], "seq": seq,
              "what": what, "made_at": at, "by": by if what == "stop" else None, "reason": reason if what == "stop" else None, "exit": code, "answer": note,
              "ended": info["state"] in ENDED}
    problems = xr.event_problems(record)
    if problems:
        raise RunError(1, "the event is not whole (" + problems[0] + ")")
    if not _new(case.root / "exec" / "events" / f"{exe}.{seq}.json", dumps(record).encode("utf-8")):
        raise RunError(1, "an event of that number exists: nothing is written over it")
    case_module.write_index(case)
    words = {"running": "it is still running", "finished": "it finished", "failed": "it failed", "stopped": "it is stopped", "unknown": "the adapter does not know"}
    lines = [f"{what} called once on {exe}: " + (words[info["state"]] if info["state"] else "no usable answer") + (f": {info['note']}" if info["note"] else "")]
    if what == "stop" and info["state"] not in ("stopped", "finished", "failed"):
        lines.append("stop asked, not confirmed")
    if called.problem:
        lines.append(f"problem: {shown(called.problem, 200)[0]}")
    lines.append(f"event {record['id']} written")
    return record, lines

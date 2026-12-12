"""The runner (docs/slice-2.md, section 4): calls each module's own `phase` command as a fresh process, hands it what the loop says, files the
document, writes the run record (hub-run/1) and rebuilds the index. It imports no sibling library: it runs their commands.

How a module's command is found: the registry's token and, beside it, the hub's own table (`--commands FILE`, or `hub/commands.toml` in the
private overlay). No command comes from a loop file or a document. A process is run with an argument list (no shell), a time limit and an
output size limit; what it prints is hostile data. No clock is read here: every time is handed in.
"""

import os
import re
import signal
import socket
import subprocess
import threading
from pathlib import Path

from . import case as case_module, handin, owed as owed_module, phasedoc, records, registry as registry_module
from .canon import dumps
from .text import is_one_line, is_time, one_line, shown, safe_id

SECONDS = 120
PHASE_OUT, DESCRIBE_OUT = 64 * 1024, 1024 * 1024
COMMAND_CAP = 8
PATHLIKE = re.compile(r"(?<![\w.:-])/[\w.@+-]+(?:/[\w.@+ -]*)+")


class Stop(Exception):
    """The call ends here: `code` is the exit code, `lines` what is told (one line each, already screened)."""

    def __init__(self, code, *lines):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, list(lines)


# ---------------------------------------------------------------------------------------------------------- processes

class Result:
    def __init__(self, code, out, err, problem=None):
        self.code, self.out, self.err, self.problem = code, out, err, problem


def _drain(stream, box, limit, stop):
    """Read `stream` into box["chunks"] as it comes (so what was read is there even if the reader is left behind); `stop()` ends the child's group."""
    size = 0
    box["chunks"] = chunks = []
    try:
        while True:
            block = stream.read1(4096)
            if not block:
                break
            size += len(block)
            if size > limit:
                box["over"] = True
                stop()
                break
            chunks.append(block)
    except (OSError, ValueError):
        pass


JOIN_GRACE = 1.0


def _group_of(proc):
    """The process group of `proc` where it is ours: the child was started as the leader of its own session, so its group id is its pid. None where that is not so."""
    try:
        group = os.getpgid(proc.pid)
    except OSError:
        return None
    return group if group == proc.pid and group != os.getpgrp() else None


def _stop_group(proc):
    """Kill every process in the child's own group. Only a group this call made and whose leader has not been reaped (so the id cannot have been given to another process)."""
    group = _group_of(proc) if proc.returncode is None else None
    if group is not None:
        try:
            os.killpg(group, signal.SIGKILL)
        except OSError:
            pass


def run_limited(argv, cwd, env, seconds=SECONDS, limit=PHASE_OUT):
    """Run a command as a fresh process: an argument list, no shell, a time limit, an output size limit. Never raises.

    The child is the leader of a new session and group. When the time is up (one timer; no clock is read), when it prints too much, or when it has exited but something it
    started still holds its output open at the limit, the whole group is killed with SIGKILL, so the call returns within about `seconds` plus a second. A process that
    leaves the group (it calls `setsid` or `setpgid` itself) is not killed and may still hold the output: the call does not wait for it (its reader is left behind and
    what was read is kept)."""
    try:
        proc = subprocess.Popen(argv, cwd=str(cwd), env=env, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, start_new_session=True)
    except (OSError, ValueError):
        return Result(-1, b"", b"", "the command cannot be started")
    state, lock, settled = {"exited": False, "open": 2, "expired": False}, threading.Lock(), threading.Event()

    def check():
        if state["exited"] and state["open"] == 0:
            settled.set()

    def reader(stream, box):
        _drain(stream, box, limit, lambda: _stop_group(proc))
        with lock:
            state["open"] -= 1
            check()

    def waiter():
        try:                                          # blocks until the child has exited WITHOUT reaping it: its pid, which is its group id, stays ours
            os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT)
        except (ChildProcessError, OSError):
            pass
        with lock:
            state["exited"] = True
            check()

    def expire():
        with lock:
            state["expired"] = True
        settled.set()

    boxes = ({}, {})
    readers = [threading.Thread(target=reader, args=(stream, box), daemon=True) for stream, box in ((proc.stdout, boxes[0]), (proc.stderr, boxes[1]))]
    watcher = threading.Thread(target=waiter, daemon=True)
    timer = threading.Timer(seconds, expire)
    timer.daemon = True
    for thread in (*readers, watcher):
        thread.start()
    timer.start()
    settled.wait()
    timer.cancel()
    with lock:
        exited, open_, expired = state["exited"], state["open"], state["expired"]
    problem = None
    if not exited:
        problem = f"the command did not finish within {seconds} seconds"
    elif open_ and expired:
        problem = f"a process the command started kept its output open past {seconds} seconds and was stopped"
    _stop_group(proc)
    proc.wait()
    for thread in (*readers, watcher):
        thread.join(JOIN_GRACE)
    if not any(t.is_alive() for t in readers):
        proc.stdout.close()
        proc.stderr.close()
    if boxes[0].get("over") or boxes[1].get("over"):
        problem = problem or f"the command printed more than {limit} bytes"
    return Result(proc.returncode, b"".join(boxes[0].get("chunks", [])), b"".join(boxes[1].get("chunks", [])), problem)


def environment(root):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1", "LC_ALL": "C", "TZ": "UTC", "HOME": str(root)}
    if os.environ.get("PYTHONPATH"):
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return env


# ---------------------------------------------------------------------------------------------------------- the commands

def load_commands(path=None, context=None):
    """{token: argument list}: from `--commands FILE`, else `hub/commands.toml` in the overlay, else nothing. Raises Stop(2)."""
    source = Path(path) if path else (Path(context) / "hub" / "commands.toml" if context else None)
    if source is None:
        return {}
    table, why = case_module.read_small(source)
    if table is None:
        raise Stop(2, f"the table of commands {safe_id(source.name)} {why}")
    reg = registry_module.default()
    found = {}
    for key, value in table.items():
        module = reg.find(key)
        if module is None:
            raise Stop(2, f"the table of commands names {safe_id(key)}, which is no module of the registry")
        if not (isinstance(value, list) and 0 < len(value) <= COMMAND_CAP and all(isinstance(a, str) and a and "\n" not in a and "\x00" not in a
                                                                                     and len(a) <= 500 for a in value)):
            raise Stop(2, f"the command of {module['token']} is a list of one to {COMMAND_CAP} texts")
        found[module["token"]] = list(value)
    return found


def need(commands, token):
    if token not in commands:
        raise Stop(2, f"no command is known for {token}: name it in the table of commands (--commands FILE)")
    return commands[token]


def check_versions(commands, tokens, root):
    """({token: {version, part17_revision, part17_patch}}, [problems]): `describe --json` of each module against this spine, which they must equal in
    revision and patch. Nothing a caller passes or sets changes what is expected."""
    found, problems = {}, []
    expected = (phasedoc.REVISION, phasedoc.PATCH)
    reg = registry_module.default()
    for token in sorted(tokens):
        argv = need(commands, token) + ["describe", "--json"]
        res = run_limited(argv, root, environment(root), 60, DESCRIBE_OUT)
        said = None
        if not res.problem and res.code in (0, 3):
            try:
                said = phasedoc.loads(res.out.decode("utf-8"))
            except (ValueError, UnicodeDecodeError, RecursionError):
                said = None
        if not isinstance(said, dict):
            problems.append(f"{token}: describe --json gave no usable answer" + (f" ({res.problem})" if res.problem else ""))
            continue
        revision, patch = said.get("part17_revision"), said.get("part17_patch")
        version = one_line(said.get("version"), 60)[0] if isinstance(said.get("version"), str) else ""
        found[token] = {"version": version, "part17_revision": revision if isinstance(revision, int) else None,
                        "part17_patch": patch if isinstance(patch, int) else None}
        who = said.get("library")
        if isinstance(who, str) and reg.find(who) is not reg.find(token):
            problems.append(f"{token}: the command says it is {safe_id(who)}")
        elif (revision, patch) != expected:
            problems.append(f"{token}: reports part 17 revision {shown(str(revision), 20)[0]} patch {shown(str(patch), 20)[0]}"
                            f" (this hub: revision {expected[0]} patch {expected[1]})")
    return found, problems


def phase_options(commands, token, root):
    """The set of option names (`--x`) the module's `describe --json` lists for its `phase` verb, or None when it lists none or says nothing."""
    res = run_limited(need(commands, token) + ["describe", "--json"], root, environment(root), 60, DESCRIBE_OUT)
    try:
        said = phasedoc.loads(res.out.decode("utf-8")) if not res.problem and res.code in (0, 3) else None
    except (ValueError, UnicodeDecodeError, RecursionError):
        said = None
    verbs = said.get("commands") if isinstance(said, dict) and isinstance(said.get("commands"), list) else []
    for verb in verbs:
        if isinstance(verb, dict) and verb.get("name") == "phase" and isinstance(verb.get("arguments"), list):
            names = {"--" + a for a in verb["arguments"] if isinstance(a, str)}
            return names or None
    return None


def argument_files(case, step, docs, commands):
    """([option, relative path] pairs, [notes]) for the `argument_files` of a step. Raises Stop(1) when a rule resolves to nothing or to
    several files, or names an option the module's describe does not list for its phase verb."""
    if not step.argument_files:
        return [], []
    pairs, notes = [], []
    listed = phase_options(commands, step.phase, case.root)
    for option, rule, paths in handin.resolve_files(case, step, docs):
        if len(paths) != 1:
            raise Stop(1, f"step {step.id}: {option} is given by the rule {rule}, which resolves to " +
                       ("no file" if not paths else f"{len(paths)} files") + ": one file is needed, so the step was not run")
        if listed is None:
            notes.append(f"{option} is not checked: {step.phase} lists no options for its phase verb")
        elif option not in listed:
            raise Stop(1, f"step {step.id}: {step.phase} does not list {option} for its phase verb: the step was not run")
        pairs.append((option, paths[0]))
    return pairs, notes


def version_stop(problems):
    return Stop(1, "the modules are not on the same part 17 revision and patch: nothing was run", *problems)


# ---------------------------------------------------------------------------------------------------------- one step

def _scrub(case, text):
    """A line of what a module printed, one line, with no place on this machine: a path or this machine's name becomes words."""
    line = shown(text, 200)[0]
    for place in (str(case.root), str(case.root.parent.parent), socket.gethostname()):
        if place and place in line:
            line = line.replace(place, "(here)")
    return PATHLIKE.sub("(a path)", line)


def _ledger_check(commands, case):
    def check(path, doc):
        if doc.token not in commands:
            return True, ""
        argv = commands[doc.token] + ["check", Path(path).relative_to(case.root).as_posix(), f"documents/{doc.name}"]
        res = run_limited(argv, case.root, environment(case.root), 60, PHASE_OUT)
        if res.problem or res.code not in (0, 3):
            return False, res.problem or (res.err.decode("utf-8", "replace").strip().splitlines() or ["it refused the ledger"])[0]
        return True, ""
    return check


def next_of(case, loop, commands=None, table=None, register=None):
    return owed_module.next_answer(case, loop, _ledger_check(commands, case) if commands else None, table, register)


def _outputs(case, step, made_at, res, before):
    """(Doc or None, [extra output names], problem or None) of what a phase command made."""
    lines = [l.strip() for l in res.out.decode("utf-8", "replace").splitlines() if l.strip()]
    name = lines[-1] if lines else ""
    made = case_module.DOCUMENT.fullmatch(name)
    reg = registry_module.default()
    if not (made and reg.find(made.group(1).lower()) is reg.find(step.phase) and made.group(2) == case_module.compact(made_at)):
        return None, [], f"the command printed {safe_id(name)}, not the name of a document for {step.phase} made at that time"
    docs, _ = case.documents()
    doc = next((d for d in docs if d.name == name), None)
    if doc is None:
        return None, [], "the document it named is not in documents/ or cannot be read"
    if doc.data.get("made_at") != made_at:
        return None, [], "the document does not say it was made at the time it was given"
    stem = name[:-3] + ".answer-"
    extra, odd = [], []
    for other in sorted(set(os.listdir(case.root / "documents")) - before - {name}):
        (extra if other.startswith(stem) and other.endswith(".json") and case_module.valid_name(other) else odd).append(other)
    if odd:
        return None, [], f"the command also made {safe_id(odd[0])} in documents/, which is not an answer it asked for"
    return doc, extra, None


def do_step(case, loop, commands, made_at, want=None, ask=None, context=None, modules=None, owed_anyway=None, by=None):
    """Run one step. Returns the result {step, document, exit, run, notes, owed}. Raises Stop for a refusal (1) or a bad argument (2)."""
    if not is_time(made_at):
        raise Stop(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock")
    if owed_anyway is not None and not (is_one_line(owed_anyway, 200) and owed_anyway):
        raise Stop(2, "--owed-anyway REASON: the reason is one printable line of 1 to 200 characters")
    if by is not None and not (owed_anyway is not None and isinstance(by, str) and records.PRINCIPAL.fullmatch(by)):
        raise Stop(2, "--by PRINCIPAL goes with --owed-anyway and is person:, model: or persona: and a name")
    answer = next_of(case, loop, commands)
    if want is None:
        if answer["answer"] != "run":
            raise Stop(1, "nothing is to be run now: " + owed_module.text_of(answer).strip().replace("\n", "; "))
        step = loop.by_id[answer["step"]]
        bypassed = []
    else:
        if want not in loop.by_id:
            raise Stop(1, f"the loop has no step {safe_id(want)}")
        if want not in answer["allowed"]:
            raise Stop(1, f"the loop does not allow {safe_id(want)} from where the case stands: " +
                       (("the allowed steps are " + ", ".join(answer["allowed"])) if answer["allowed"] else "the loop is done"))
        step = loop.by_id[want]
        bypassed = [{"what": r["what"], "items": [i["id"] for i in r["items"]]} for r in answer["owed"] if not r.get("delegable")]
        if bypassed and owed_anyway is None:
            raise Stop(1, f"{step.id} was not run: work is still owed; do it, or move on with --owed-anyway REASON",
                       *owed_module.text_of(answer).splitlines())
    if ask is not None and not step.ask.get("path"):
        raise Stop(1, f"step {step.id} does not ask path: the loop does not allow --ask here")
    if ask is not None and not (isinstance(ask, str) and ask and is_one_line(ask, 500)):
        raise Stop(2, "--ask path=COMMAND: the command is one line")
    argv0 = need(commands, step.phase)
    if modules is None:
        modules, problems = check_versions(commands, {s.phase for s in loop.steps}, case.root)
        if problems:
            raise version_stop(problems)
    docs, _ = case.documents()
    inputs = handin.resolve(case, step, docs)
    given, option_notes = argument_files(case, step, docs, commands)
    arguments = ["phase", *inputs, "--case", case.id, "--made-at", made_at, "--out", "documents", *step.arguments,
                 *[word for option, path in given for word in (option, path)]]
    actual = [*arguments]
    if ask is not None:
        actual += ["--ask", "path=" + ask]
    if context is not None:
        actual += ["--context", str(context)]
    for folder in ("documents", "runs"):
        os.makedirs(case.root / folder, exist_ok=True)
    before = set(os.listdir(case.root / "documents"))
    res = run_limited([*argv0, *actual], case.root, environment(case.root))
    doc, extra, problem = (None, [], res.problem)
    if not problem and res.code in (0, 3):
        doc, extra, problem = _outputs(case, step, made_at, res, before)
    runs, damaged = case.runs()
    seq = max([r["seq"] for r in runs] + [0]) + 1
    record = {"schema": case_module.RUN, "case": case.id, "seq": seq, "step": step.id, "phase": step.phase, "made_at": made_at,
              "command": {"module": step.phase, "arguments": arguments}, "exit": res.code, "asked": ["path"] if ask is not None else [],
              "inputs": [], "outputs": [], "modules": modules, "doer": step.doer, "owed": bypassed,
              "notes": (option_notes + [_scrub(case, l) for l in res.err.decode("utf-8", "replace").splitlines() if l.strip()])[:5]}
    if bypassed:
        record["owed_anyway"] = {"reason": owed_anyway, "by": by, "by_is": "a stated claim, not checked"}
    for relative in dict.fromkeys([*inputs, *[path for _, path in given]]):
        kind, digest, members = case_module.hash_of(case.root / relative)
        row = {"name": Path(relative).name, "path": relative, "kind": kind, "sha256": digest}
        if kind == "folder":
            row["members"] = members
        record["inputs"].append(row)
    if doc is not None:
        record["outputs"].append({"name": doc.name, "path": f"documents/{doc.name}", "sha256": doc.sha256})
        for name in extra:
            record["outputs"].append({"name": name, "path": f"documents/{name}", "sha256": case_module.file_hash(case.root / "documents" / name)})
    if problem:
        record["problem"] = problem
    target = case.root / "runs" / f"{seq:04d}_{case_module.compact(made_at)}.json"
    with open(target, "xb") as handle:
        handle.write(dumps(record).encode("utf-8"))
    case_module.write_index(case)
    if problem or res.code not in (0, 3):
        raise Stop(1, f"step {step.id} failed: " + (problem or f"the phase command exited {res.code}"), *record["notes"][:3])
    return {"step": step.id, "document": doc.name, "exit": res.code, "run": target.name, "notes": record["notes"], "owed": bypassed}


# ---------------------------------------------------------------------------------------------------------- run

def read_times(given, path):
    """The times for `run`: the --made-at values, then the lines of the file. Raises Stop(2)."""
    times = list(given or [])
    if path:
        text, why = None, None
        try:
            file = Path(path)
            if file.is_symlink() or not file.is_file() or file.stat().st_size > 100_000:
                why = "is not a small plain file"
            else:
                text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            why = "cannot be read"
        if text is None:
            raise Stop(2, f"the file of times {why}")
        times += [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
    if not times:
        raise Stop(2, "--made-at is needed: a file name needs a time, and nothing here reads a clock")
    for each in times:
        if not is_time(each):
            raise Stop(2, f"{safe_id(each)} is not a real UTC time YYYY-MM-DDTHH:MM:SSZ")
    return times


def _done(report, used, code, lines):
    if report is not None:
        report["used"] = used
    return code, lines


def run_steps(case, loop, commands, times, until=None, ask=None, context=None, report=None):
    """Repeat `step` while `next` says run. Returns (exit code, lines). Stops at the first thing owed, with exit 0. `report`, a dict, gets `used`: how many of the times were used."""
    if until is not None and until not in loop.by_id:
        raise Stop(2, f"the loop has no step {safe_id(until)}")
    modules, problems = check_versions(commands, {s.phase for s in loop.steps}, case.root)
    if problems:
        raise version_stop(problems)
    lines, used = [], 0
    if report is not None:
        report["used"] = 0
    from . import orient
    while True:
        if orient.stale(case, orient.newest(case)):                    # records came back since the last orient check: ask the one question now
            if used < len(times):
                record = orient.check(case, loop, times[used])
                if not (case.root / orient.FOLDER / f"{record['id']}.json").exists():
                    path, _ = orient.write(case, record)
                    case_module.write_index(case)
                    lines.append(f"orient: {len(record['findings'])} finding(s), written to {path}")
            else:
                lines.append("orient: records came back and no time was given for the check: run `hub orient`")
        answer = next_of(case, loop, commands)
        if answer["answer"] != "run":
            lines += owed_module.text_of(answer).splitlines()
            return _done(report, used, 0, lines)
        if used >= len(times):
            lines.append(f"stopped: no time was given for {answer['step']}")
            return _done(report, used, 0, lines)
        try:
            got = do_step(case, loop, commands, times[used], None, ask, context, modules)
        except Stop as stop:
            return _done(report, used, stop.code, lines + stop.lines)
        used += 1
        lines.append(f"ran {got['step']}: {got['document']}" + (f" (exit {got['exit']}: {'; '.join(got['notes'][:1])})" if got["exit"] else ""))
        if until == got["step"]:
            lines.append(f"stopped: {until} was run")
            return _done(report, used, 0, lines)


# ---------------------------------------------------------------------------------------------------------- replay

def _copy(source, target):
    os.makedirs(target.parent, exist_ok=True)
    with open(target, "xb") as handle:
        handle.write(source.read_bytes())


def _stage(case, out, work, record, problems):
    """Lay out for one recorded step exactly what it was handed, from the files of the case (a document: the one the replay made), by the names
    and hashes the run record holds. A file that is not what was recorded is a difference; it is still laid out, so the step is run."""
    for row in record.get("inputs", []) if isinstance(record.get("inputs"), list) else []:
        path = row.get("path") if isinstance(row, dict) else None
        parts = path.split("/") if isinstance(path, str) else []
        if not (parts and parts[0] in ("documents", "inputs", "catalogues", "records") and all(case_module.valid_name(x) for x in parts)):
            problems.append(f"{record['_file']}: an input names a place outside the case")
            continue
        source = (out / "documents" / parts[1]) if parts[0] == "documents" and len(parts) == 2 else case.root.joinpath(*parts)
        members = row.get("members") if row.get("kind") == "folder" else None
        if members is None:
            wanted = [(None, row.get("sha256"))]
        elif isinstance(members, list) and all(isinstance(m, list) and len(m) == 2 and isinstance(m[0], str) for m in members):
            wanted = [(m[0], m[1]) for m in members]
            work.joinpath(*parts).mkdir(parents=True, exist_ok=True)
        else:
            problems.append(f"{record['_file']}: the members of {path} are not recorded in a form that can be read")
            continue
        for relative, digest in wanted:
            bits = [] if relative is None else relative.split("/")
            label = "/".join(parts + bits)
            if not all(case_module.valid_name(x) for x in bits):
                problems.append(f"{record['_file']}: a member of {path} names a place outside the case")
                continue
            there = source.joinpath(*bits)
            if there.is_symlink() or not there.is_file():
                problems.append(f"{label}: it is not in the case")
                continue
            if case_module.file_hash(there) != digest:
                problems.append(f"{label}: it is not what step {safe_id(record.get('step'))} was handed")
            _copy(there, work.joinpath(*parts, *bits))


def replay(case, out, commands, context=None):
    """Run every recorded phase command again, in order, into `out`; compare bytes with the case. Returns (exit, lines). Reads the run records
    and the files they name, nothing else: each step is laid out from the names and hashes it was handed, so a record that came later changes
    nothing."""
    out = Path(out)
    if out.is_symlink() or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
        raise Stop(2, "--out is a new or empty folder: nothing is written over")
    runs, bad = case.runs()
    mods = {r["phase"] for r in runs if isinstance(r.get("phase"), str) and registry_module.default().find(r["phase"])}
    out.mkdir(parents=True, exist_ok=True)
    (out / "documents").mkdir()
    (out / "work").mkdir()
    problems = []
    if mods:
        _, found = check_versions(commands, mods, out)
        if found:
            raise version_stop(found)
    for name in bad:
        problems.append(f"runs/{safe_id(name)} is not a usable run record")
    count = 0
    for record in runs:
        ok = isinstance(record.get("command"), dict) and isinstance(record["command"].get("arguments"), list) \
            and all(isinstance(a, str) for a in record["command"]["arguments"]) and registry_module.default().find(record.get("phase"))
        if not ok:
            problems.append(f"{record['_file']}: the command is not recorded in a form that can be run again")
            continue
        arguments = list(record["command"]["arguments"])
        if any(a.startswith("/") or ".." in a.split("/") for a in arguments):
            problems.append(f"{record['_file']}: the command names a path outside the case")
            continue
        work = out / "work" / f"{record['seq']:04d}"
        (work / "documents").mkdir(parents=True)
        _stage(case, out, work, record, problems)
        if record.get("asked"):
            for row in record.get("outputs", []):
                if isinstance(row, dict) and isinstance(row.get("name"), str) and ".answer-" in row["name"] and case_module.valid_name(row["name"]):
                    _copy(case.root / "documents" / row["name"], work / "documents" / row["name"])
                    arguments.append(f"documents/{row['name']}")
        phase = registry_module.default().find(record["phase"])["token"]
        res = run_limited([*need(commands, phase), *arguments, *(["--context", str(context)] if context else [])], work, environment(work))
        count += 1
        if res.problem or res.code != record.get("exit"):
            problems.append(f"{record['_file']}: the command now " + (res.problem or f"exits {res.code}, it exited {record.get('exit')}"))
        for row in record.get("outputs", []) if isinstance(record.get("outputs"), list) else []:
            name = row.get("name") if isinstance(row, dict) else None
            if not (isinstance(name, str) and case_module.valid_name(name)):
                problems.append(f"{record['_file']}: an output has no usable name")
                continue
            mine, theirs = case.root / "documents" / name, work / "documents" / name
            if theirs.is_file() and not theirs.is_symlink() and not (out / "documents" / name).exists():
                _copy(theirs, out / "documents" / name)
            if not mine.is_file() or mine.is_symlink():
                problems.append(f"documents/{name}: it is not in the case")
            elif not theirs.is_file():
                problems.append(f"documents/{name}: the replay did not make it")
            elif mine.read_bytes() != theirs.read_bytes():
                problems.append(f"documents/{name}: it differs from what the replay made")
    lines = [f"replayed {count} command(s)"] + problems
    lines.append("identical" if not problems else f"{len(problems)} difference(s)")
    return (0 if not problems else 1), lines


# ---------------------------------------------------------------------------------------------------------- dry run

def dry_run(case, verb, want, ask):
    """What `step`, `run` or `replay` would do, said and not done: no process is started. Raises Stop for a refusal."""
    if verb == "case replay":
        runs, bad = case.runs()
        lines = [f"would run {len(runs)} recorded command(s) again, in order, into --out"]
        lines += [f"  {r['seq']:04d} {safe_id(r.get('step'))}: {safe_id(r.get('phase'))} " + " ".join(safe_id(a) for a in
                  (r.get("command", {}).get("arguments", []) if isinstance(r.get("command"), dict) else [])[:12]) for r in runs]
        return lines + [f"{len(bad)} file(s) in runs/ are not usable run records" for _ in bad[:1]]
    loop = case.loop()
    answer = owed_module.next_answer(case, loop, None)
    if want is None:
        if answer["answer"] != "run":
            return ["nothing would be run now: " + owed_module.text_of(answer).strip().replace("\n", "; ")]
        step = loop.by_id[answer["step"]]
    else:
        if want not in loop.by_id or want not in answer["allowed"]:
            raise Stop(1, f"the loop does not allow {safe_id(want)} from where the case stands")
        step = loop.by_id[want]
    if ask is not None and not step.ask.get("path"):
        raise Stop(1, f"step {step.id} does not ask path: the loop does not allow --ask here")
    docs, _ = case.documents()
    given = handin.resolve(case, step, docs)
    lines = [f"would run {step.id}: {step.phase} phase, handed {len(given)} input(s)"] + [f"  {path}" for path in given]
    lines += [f"  argument {a}" for a in step.arguments]
    for option, rule, paths in handin.resolve_files(case, step, docs):
        lines.append(f"  argument {option} {paths[0]}" if len(paths) == 1 else
                     f"  argument {option}: the rule {rule} resolves to " + ("no file" if not paths else f"{len(paths)} files") + ": the step would be refused")
    if want is not None and answer["owed"]:
        lines += [f"  owed and not yet there: {r['what']}" for r in answer["owed"]]
    return lines

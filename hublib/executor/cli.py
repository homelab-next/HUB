"""The verbs `hub exec ...` (docs/executor.md, section 6): the glue between the command line and the executor. A refusal or a bad argument is an
answer with an exit code, never a traceback."""

from pathlib import Path

from .. import case as case_module
from ..canon import dumps, sha256_bytes
from ..text import safe_id
from .. import records as spine
from . import adapters as adapters_module, delegate, proof as proof_module, gate as gate_module, request as request_module, made, replay as replay_module, run as run_module, store, table as table_module


def add_parsers(sub, common, Parser):
    """Add `exec` and its verbs to the top-level subparsers."""
    table = Parser(add_help=False)
    table.add_argument("--adapters", help="the hub's table of adapters: a TOML file (else hub/adapters.toml in the overlay)")
    table.add_argument("--context", help="the private overlay: its hub/adapters.toml holds the table of adapters (and hub/keys.toml the register of keys)")
    table.add_argument("--keys", metavar="FILE", help="the register of public keys, outside every case (needed where a real adapter is listed)")
    dry = Parser(add_help=False)
    dry.add_argument("--dry-run", action="store_true", help="say what would be done: nothing is started and nothing is written")
    group = sub.add_parser("exec", parents=[common], help="the executor: adapters, requests, the gate").add_subparsers(dest="verb", parser_class=Parser, required=True)
    asker = Parser(add_help=False)
    asker.add_argument("--by", metavar="PRINCIPAL", help="a model or a persona that asks, and whose go the gate judges (a person files a decision instead)")
    asker.add_argument("--as-role", metavar="ROLE", help="the role the asker claims (a stated claim)")
    asker.add_argument("--entry", metavar="ACT-ID", help="the entry of the list of authorized actions the asker's go is made under")
    launch = group.add_parser("launch", parents=[common, table, dry, asker], help="start the doer of a step through a launcher of the table: ONE call of its `start`")
    launch.add_argument("case")
    launch.add_argument("--step")
    launch.add_argument("--adapter", metavar="NAME", help="the launcher to use, where several are listed")
    launch.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    act = group.add_parser("act", parents=[common, table, dry, asker], help="do one action of an action adapter: ONE call of its `do` (or `undo`)")
    act.add_argument("case")
    act.add_argument("--action", required=True, metavar="ID")
    act.add_argument("--undo", action="store_true")
    act.add_argument("--params", metavar="FILE", help="a table of parameters: at most 20 keys, each value one line")
    act.add_argument("--reason", required=True)
    act.add_argument("--evidence", action="append", default=[], metavar="E", help="a hash or a locator (repeat)")
    act.add_argument("--for", dest="for_exe", metavar="EXE", help="the launch the asker works under")
    act.add_argument("--adapter", metavar="NAME", help="the action adapter; in a dry run the one that is asked (with several listed)")
    act.add_argument("--copy-out", metavar="DIR", help="a folder that exists: the files the adapter handed back are copied there too")
    act.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    run = group.add_parser("run", parents=[common, table, dry, asker], help="judge a request that is filed and, on a go, run it: ONE call of the adapter's verb")
    run.add_argument("case")
    run.add_argument("request", help="a request's id in the case")
    run.add_argument("--copy-out", metavar="DIR", help="a folder that exists: the files the adapter handed back are copied there too")
    run.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    status = group.add_parser("status", parents=[common, table, dry], help="the executions of a case; with --ask, ONE call of a launcher's `status` and one event")
    status.add_argument("case")
    status.add_argument("exe", nargs="?", help="a launch's id")
    status.add_argument("--ask", action="store_true", help="call `status` once (without it nothing is called)")
    status.add_argument("--made-at", help="a real UTC time, given by the caller (needed with --ask)")
    stop = group.add_parser("stop", parents=[common, table, dry], help="ask a launcher to stop a launch: ONE call of `stop` and one event; no decision is needed")
    stop.add_argument("case")
    stop.add_argument("exe")
    stop.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    stop.add_argument("--by", required=True, metavar="PRINCIPAL", help="who asked (a stated claim)")
    stop.add_argument("--reason", help="one line")
    who = group.add_parser("who", parents=[common, table], help="who may decide a request now: the owner always, and each entry that would allow a delegate")
    who.add_argument("case")
    who.add_argument("request", help="a request's id in the case, or a request file")
    who.add_argument("--made-at", help="the time to ask at (default: the newest time any record of the case holds)")
    form = group.add_parser("form", parents=[common, table], help="print the decision form for a request (or the review of an execution), filled in")
    form.add_argument("case")
    form.add_argument("request", help="a request's id or file, or an execution's id (a review)")
    form.add_argument("--entry", metavar="ACT-ID", help="fill `under` for a decision a delegate makes under this entry")
    form.add_argument("--made-at", help="the time the level in force is read at (default: the newest time any record of the case holds)")
    again = group.add_parser("replay", parents=[common, dry], help="make every record of the executor again from the case and compare byte for byte; no adapter is called")
    again.add_argument("case")
    again.add_argument("--out", metavar="DIR", help="a new or empty folder the records made again are written into (with --dry-run: none is written)")
    from . import proofcli
    proofcli.add_parsers(group, common, Parser)
    group.add_parser("adapters", parents=[common, table, dry], help="the table of adapters and what each says it is (calls `describe` of each, once)")


def load(args):
    """The Table of the call. Raises table.TableError."""
    return table_module.read(getattr(args, "adapters", None), getattr(args, "context", None))


def describe_all(table, dry=False):
    """[{adapter, called, hash}] for every adapter of the table, in the order kind, name. Nothing is started in a dry run. Raises TableError where two
    action adapters declare the same action."""
    cwd = Path(table.source).resolve().parent if table.source else Path.cwd()
    rows, held = [], {}
    for one in sorted(table.adapters, key=lambda a: (table_module.KINDS.index(a.kind), a.name)):
        got, digest = (None, None) if dry else adapters_module.describe(one, cwd)
        rows.append({"adapter": one, "called": got, "hash": digest})
        for action in got.answer.get("actions", []) if got is not None and got.usable else []:
            if one.kind == "act" and held.setdefault(action, one.name) != one.name:
                raise table_module.TableError(f"two action adapters declare the action {safe_id(action)}: {safe_id(held[action])} and {safe_id(one.name)}")
    return rows


def _row(entry):
    one, got = entry["adapter"], entry["called"]
    row = {**one.shown(), "usable": None, "version": None, "shapes": [], "actions": [], "verbs": [], "describe_sha256": None, "problem": None, "notes": [],
           "real": one.real if one.kind in ("launch", "act") else None}
    if got is not None:
        row["usable"] = got.usable
        row["notes"] = got.notes
        if got.usable:
            row.update(version=got.answer["version"], shapes=got.answer.get("shapes", []), actions=got.answer.get("actions", []), verbs=got.answer["verbs"],
                       describe_sha256=entry["hash"])
            if one.kind == "verify":
                row["schemes"] = got.answer["schemes"]
        else:
            row["problem"] = got.problem
    return row


def _line(row):
    head = f"{row['kind']} {row['name']}" + ("" if row["real"] is None else " (real)" if row["real"] else " (stand-in)") + ": "
    if row["usable"] is None:
        return head + f"listed ({row['seconds']} s); not asked in a dry run"
    if not row["usable"]:
        return head + f"not usable: {row['problem']}; the state recorded would be: not known: the adapter may have run"
    more = (f", shapes {' '.join(row['shapes'])}" if row["shapes"] else "") + (f", {len(row['actions'])} action(s)" if row["actions"] else "")
    return head + f"usable, version {row['version']}{more}, describe sha256 {row['describe_sha256']}"


def real_facts(table, args):
    """{lines, data} for a table that lists a real adapter (docs/part-19.md, 4.1): whether a verifier is listed, whether a register is found, and whether the
    table, the register and the verifier's program can be written by this account. A table of stand-ins says nothing more."""
    if not table.real_adapters:
        return {"lines": [], "data": None}
    from . import keys as keys_module, proving
    try:
        register = keys_module.read(getattr(args, "keys", None), getattr(args, "context", None))
        problem = None
    except keys_module.KeysError as error:
        register, problem = None, error.problems[0]
    word, refusal = proving.standing(table, register)
    verifier = table.verifier
    lines = [f"real adapters are listed: {', '.join(a.name for a in table.real_adapters)}",
             "verifier: " + (f"{verifier.name} ({verifier.seconds} s)" if verifier else "none is listed"),
             "register of keys: " + (f"found, sha256 {register.sha256}, {len(register.keys)} key(s)" if register else problem or "none is found"),
             "owner-only (table, register, verifier's program): " + ("yes" if refusal is None else "no: " + refusal)]
    return {"lines": lines, "data": {"adapters": [a.name for a in table.real_adapters], "verifier": verifier.name if verifier else None, "register": register.sha256 if register else None,
                                     "owner_only": refusal is None, "standing": word}}


def _handed(request, work):
    """[{name, sha256}] of what would be handed over in the work folder, and the empty folders, as lines."""
    rows = [{"name": "request.json", "sha256": sha256_bytes(dumps(request).encode("utf-8"))}]
    if request["kind"] == "launch":
        rows += [{"name": f"in/{r['name']}", "sha256": r["sha256"]} for r in request["inputs"]]
    return rows


def told_words(answer):
    """What a go would tell, in words."""
    if answer["verdict"] != "go":
        return "nothing would be told: nothing would run"
    if answer["passed_by"] == "a person":
        return "not told: a person decided"
    return {"now": "a notice before and after the adapter is called (sent where a notifier is listed)", "after": "no notice: the status page lists it"}.get(answer["tell"], "not told")


def gate_lines(answer):
    lines = [f"gate ({answer['rule']}): {answer['verdict']}: {answer['reason']}"]
    for note in answer["notes"]:
        lines.append(f"gate note: {note}")
    who = answer.get("who")
    if who is not None:
        lines += who_lines(who)
    lines.append("would be told: " + told_words(answer))
    if _says_proven(answer):
        lines += [f"  {n}" for n in proof_module.NOT_CHECKED]
    return lines


def _says_proven(answer):
    """Whether a gate answer says `proven` anywhere a person reads it: a decision proven by a key, or the owner's keys named."""
    return any("proven" in str(d.get("by_is", "")) or "proven" in str(d.get("reason", "")) for d in answer.get("decisions", [])) or "proven" in str(answer.get("reason", "")) \
        or bool((answer.get("who") or {}).get("owner_is"))


def who_lines(who):
    lines = ["owner: always"]
    if who.get("owner_is"):
        lines += [who["owner_is"], *[f"  {n}" for n in proof_module.NOT_CHECKED]]
    for row in who["may"]:
        role = "any role" if row["role"] == "*" else row["role"]
        lines.append(f"{role}: may {row['decision']} under {row['entry']} at level {who['level']} (tell: {row['tell']})")
    if not who["may"]:
        lines.append("no delegate may decide it now" + (": " + "; ".join(who["why"][:3]) if who["why"] else ""))
    return lines


def judge(case, request, args, table, adapter=None):
    """(the gate's answer, the delegate's decision or None, a note) for a request in a dry run: a decision the caller states (`--by`, `--as-role`,
    `--entry`) is made in memory, as the hub would file it, and the gate judges it; nothing is written."""
    facts = gate_module.Facts(case)
    decision, note = None, None
    if request["by"] is not None:
        decision, note = delegate.make(request, facts, request["by"], request["as_role"], getattr(args, "entry", None), args.made_at)
        if decision is not None:
            facts.decisions.append((decision, spine.sha256_of(decision)))
    elif getattr(args, "entry", None):
        note = "--entry goes with --by and --as-role"
    one = table.find(request["adapter"]["kind"], request["adapter"]["name"])
    real = bool(one is not None and one.real)                                                       # part 19: a dry run asks no verifier, so nothing is proven in it
    proven = {"rows": {}, "verifier": None, "keys": {}, "dry": True} if real else None
    return gate_module.verdict(request, case, args.made_at, adapter=adapter, unreviewed=table.unreviewed, facts=facts, real=real, proven=proven), decision, note


def dry_run(case, request, adapter, full, answer=None, decision=None, note=None):
    """(data, lines) of what a dry run says of a request: nothing is started, nothing is written, not even `describe`."""
    handed = _handed(request, None)
    empty = ["back/ (empty)"] if request["kind"] == "launch" else ["out/ (empty)"]
    exe = request_module.exe_id(request)
    lines = [f"dry run: {request['kind']} {request['word']} by {request['by'] or 'a person (a decision filed in the case)'}",
             f"request {request['id']} sha256 {request['sha256']} made at {request['made_at']}",
             f"adapter {adapter.name} ({adapter.kind}), verb {request['verb']}, at most {adapter.seconds} seconds; not asked in a dry run: describe is not called and E2 is not checked",
             f"work folder (outside the case): work/{case.meta['id']}/{exe}/"]
    lines += [f"would hand over {h['name']} {h['sha256']}" for h in handed] + [f"would hand over {e}" for e in empty]
    if note:
        lines.append(f"decision: none made: {note}" if decision is None else f"decision made in memory for this dry run: {note}")
    if answer is not None:
        lines += gate_lines(answer)
    if adapter.real:
        from . import proofcli
        filed = proofcli.proofs_of(case)
        lines.append(f"proofs are not checked in a dry run; {len(filed)} filed" + "".join(f"; {r['id']} about {r['about']['id']}: {r['record']}" for r in filed if r["whole"])[:600])
    return {"dry_run": True, "request": request, "exec": exe, "adapter": adapter.shown(), "verb": request["verb"], "handed": handed, "empty": empty,
            "work": f"work/{case.meta['id']}/{exe}", "gate": answer, "decision": decision, "decision_note": note}, lines


def find_request(case, word):
    """The request a word names: an id in the case, or a request file. Raises RequestError."""
    from pathlib import Path
    if isinstance(word, str) and xr_req(word):
        found = store.request_of(case, word)
        if found is not None:
            return found
    path = Path(word)
    if path.is_file():
        value, why = case_module.read_small(path)
        from . import records as xr
        if value is not None and not xr.request_problems(value):
            return value
        raise request_module.RequestError(2, f"{safe_id(path.name)} is not a whole hub-exec-request/1")
    raise request_module.RequestError(1, f"no request {safe_id(word)} is filed in this case (give a request file, or run with --dry-run to see one)")


def xr_req(word):
    from . import records as xr
    return bool(xr.REQ.fullmatch(word))


def case_time(case, request, facts):
    """The newest time any record this rests on holds: what `now` is where no time is given and no clock is read."""
    times = [request["made_at"], *[f.value["made_at"] for f in facts.lists + facts.levels], *[r["made_at"] for r, _ in facts.decisions]]
    return max(times)


def _described(table, adapter, case):
    """{version, describe_sha256} of what `describe` answered, once; RequestError where it is not usable (a request is made from what it says)."""
    got, digest = adapters_module.describe(adapter, run_module.describe_dir(table), run_module.places_of(case))
    if not got.usable:
        raise request_module.RequestError(1, f"the adapter {safe_id(adapter.name)} is not usable: {got.problem}", "nothing was started")
    return {"version": got.answer["version"], "describe_sha256": digest}, got.answer


def _actor(table, args, case):
    """The action adapter of a real run: `--adapter NAME`, the only one listed, or the one of several that declares the action (`describe` of each, once)."""
    if args.adapter is not None or len(table.of("act")) <= 1:
        return request_module.acting(table, args.adapter)
    found = []
    for one in table.of("act"):
        got, _ = adapters_module.describe(one, run_module.describe_dir(table), run_module.places_of(case))
        if got.usable and args.action in got.answer["actions"]:
            found.append(one)
    if len(found) != 1:
        raise request_module.RequestError(1 if not found else 2, f"{'no' if not found else 'more than one'} listed action adapter declares {safe_id(args.action)}: nothing is started")
    return found[0]


def make(args, full, table):
    """(case, request, adapter, note): the request this call makes, or the note that says why there is none. In a real run `describe` is called once
    and the request names what it said. Raises RequestError."""
    case = case_module.Case.open(args.case)
    if not case_module.is_time(args.made_at):
        raise request_module.RequestError(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock")
    if full == "exec launch":
        loop = case.loop()
        step, why = request_module.brief_module.stand(case, loop, args.step)
        if step is not None and request_module.person_step(step):
            return case, None, None, f"nothing to launch: the doer of {safe_id(step.id)} is a person; whoever holds the brief hands it over"
        adapter = request_module.launcher(table, args.adapter, args.dry_run)
        described = None if args.dry_run else _described(table, adapter, case)[0]
        request, note = request_module.launch_request(case, loop, args.step, adapter, args.by, args.as_role, args.made_at, described)
        return case, request, adapter, note
    adapter = request_module.acting(table, args.adapter) if args.dry_run else _actor(table, args, case)
    described = None if args.dry_run else _described(table, adapter, case)[0]
    request = request_module.action_request(case, args.action, args.undo, request_module.read_params(args.params), args.reason, args.evidence, args.for_exe,
                                            args.by, args.as_role, adapter, args.made_at, described)
    return case, request, adapter, None


def real(case, request, table, args, full, as_json, fail, done):
    """Judge the request and, on a go, run it. The exit code: 0 the adapter said ok, 1 refused or failed, 3 the request asks a person."""
    try:
        outcome = run_module.run(case, request, table, args, args.made_at, getattr(args, "copy_out", None))
    except run_module.RunError as error:
        return fail(full, "rejected" if error.code == 1 else "bad-input", error.lines[0], as_json, problems=error.lines[1:])
    text = "".join(f"{l}\n" for l in outcome.lines)
    if outcome.code == 1:
        said = outcome.data["exec"]["problem"] if outcome.data.get("exec") and outcome.data["exec"].get("problem") else outcome.data["gate"]["reason"]
        return fail(full, "rejected", f"not run or not done: {said}", as_json, problems=outcome.lines)
    return done(full, {**outcome.data, "exit": outcome.code}, text, as_json, incomplete=outcome.code == 3)


def run(args, full, as_json, fail, done):
    try:
        return _run(args, full, as_json, fail, done)
    except case_module.CaseError as error:
        return fail(full, "rejected" if error.code == 1 else "bad-input", str(error), as_json, problems=error.problems)


def _run(args, full, as_json, fail, done):
    try:
        if full in ("exec statement", "exec proof", "exec keys", "exec proofs"):
            from . import proofcli
            return proofcli.run(args, full, as_json, fail, done)
        table = load(args) if full not in ("exec who", "exec form", "exec replay") else (load(args) if full != "exec replay" and (args.adapters or args.context) else table_module.NONE)
        if full in ("exec launch", "exec act"):
            try:
                case, request, adapter, note = make(args, full, table)
            except case_module.CaseError as error:
                return fail(full, "rejected" if error.code == 1 else "bad-input", str(error), as_json, problems=error.problems)
            except request_module.RequestError as error:
                return fail(full, "rejected" if error.code == 1 else "bad-input", error.lines[0], as_json, problems=error.lines[1:])
            if request is None:
                return done(full, {"request": None, "started": False, "why": note}, note + "\nnothing was started and nothing was written\n", as_json, incomplete=True)
            if not args.dry_run:
                return real(case, request, table, args, full, as_json, fail, done)
            answer, decision, dnote = judge(case, request, args, table)
            data, lines = dry_run(case, request, adapter, full, answer, decision, dnote)
            return done(full, data, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)
        if full in ("exec status", "exec stop"):
            case = case_module.Case.open(args.case)
            return status_or_stop(case, table, args, full, as_json, fail, done)
        if full == "exec run":
            case = case_module.Case.open(args.case)
            try:
                found = find_request(case, args.request)
                if args.dry_run:
                    return dry_of_request(case, found, table, args, full, as_json, done)
                return real(case, found, table, args, full, as_json, fail, done)
            except request_module.RequestError as error:
                return fail(full, "rejected" if error.code == 1 else "bad-input", error.lines[0], as_json, problems=error.lines[1:])
        if full == "exec replay":
            case = case_module.Case.open(args.case)
            if not args.out and not args.dry_run:
                return fail(full, "bad-input", "--out DIR is needed (or --dry-run, which writes nothing)", as_json)
            try:
                code, lines = replay_module.replay(case, None if args.dry_run else args.out)
            except made.RunError as error:
                return fail(full, "bad-input", error.lines[0], as_json)
            return done(full, {"identical": code == 0, "lines": lines}, "".join(f"{l}\n" for l in lines), as_json, incomplete=False) if code == 0 else fail(full, "rejected", lines[-1], as_json, problems=lines[:-1])
        if full in ("exec who", "exec form"):
            case = case_module.Case.open(args.case)
            try:
                return who_or_form(case, args, full, as_json, fail, done, table)
            except request_module.RequestError as error:
                return fail(full, "rejected" if error.code == 1 else "bad-input", error.lines[0], as_json, problems=error.lines[1:])
        if full == "exec adapters":
            rows = [_row(e) for e in describe_all(table, args.dry_run)]
            lines = [_line(r) for r in rows] if rows else ["no table of adapters: nothing can be started"]
            lines.append(f"limits.unreviewed = {table.unreviewed}")
            proof = real_facts(table, args)
            lines += proof["lines"]
            notes = [f"{r['kind']} {r['name']}: not usable: {r['problem']}" for r in rows if r["usable"] is False]
            return done(full, {"table": not table.empty, "adapters": rows, "unreviewed": table.unreviewed, "dry_run": args.dry_run,
                               **({"real": proof["data"]} if proof["data"] else {})},
                        "".join(f"{l}\n" for l in lines), as_json, notes=notes)
    except table_module.TableError as error:
        return fail(full, "bad-input", error.problems[0], as_json, problems=error.problems[1:])
    raise ValueError(full)


def status_or_stop(case, table, args, full, as_json, fail, done):
    """`hub exec status CASE [EXE] [--ask --made-at TIME]` and `hub exec stop CASE EXE --made-at TIME --by P [--reason TEXT]`."""
    from . import view
    try:
        if full == "exec status" and not args.ask:
            if args.exe is not None:
                run_module.launch_of(case, args.exe)
            data = view.build(case, table)
            lines = view.lines(data, args.exe)
            return done(full, {"executions": data, "asked": False}, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)
        if full == "exec status" and (args.exe is None or args.made_at is None):
            return fail(full, "bad-input", "--ask needs a launch (EXE) and --made-at TIME", as_json, problems=[])
        record, lines = run_module.event(case, table, args.exe, "status" if full == "exec status" else "stop", args.made_at,
                                         getattr(args, "by", None), getattr(args, "reason", None), args.dry_run)
    except run_module.RunError as error:
        return fail(full, "rejected" if error.code == 1 else "bad-input", error.lines[0], as_json, problems=error.lines[1:])
    code = 0 if record is None or record["answer"]["ok"] else 1
    if code == 1:
        return fail(full, "rejected", lines[0], as_json, problems=lines[1:])
    return done(full, {"event": record, "dry_run": record is None}, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)


def dry_of_request(case, request, table, args, full, as_json, done):
    """`hub exec run CASE REQ --dry-run`: the verdict and what would be handed; nothing is started and nothing is written, not even `describe`."""
    adapter = table.find(request["adapter"]["kind"], request["adapter"]["name"])
    if adapter is None:
        return done(full, {"dry_run": True, "request": request, "gate": None, "started": False}, f"dry run: the adapter {safe_id(request['adapter']['name'])} is not in the table of adapters: nothing could be started\n", as_json, incomplete=True)
    if not case_module.is_time(args.made_at):
        raise request_module.RequestError(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller")
    answer, decision, dnote = judge(case, request, args, table)
    data, lines = dry_run(case, request, adapter, full, answer, decision, dnote)
    return done(full, data, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)


def _keys_by_person(args):
    """{person: [ids of the keys in use]} of the register, or {} where there is none or it is not whole."""
    from . import keys as keys_module
    try:
        register = keys_module.read(getattr(args, "keys", None), getattr(args, "context", None))
    except keys_module.KeysError:
        return {}
    found = {}
    for key in register.keys if register else []:
        if not key.revoked:
            found.setdefault(key.principal, []).append(key.id)
    return found


def who_or_form(case, args, full, as_json, fail, done, table=None):
    """`hub exec who CASE REQ` and `hub exec form CASE REQ|EXE [--entry ID]`."""
    from . import records as xr
    facts = gate_module.Facts(case)
    if args.made_at is not None and not case_module.is_time(args.made_at):
        raise request_module.RequestError(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ")
    if full == "exec form" and xr.EXE.fullmatch(args.request):                                    # the review of an execution
        run_ = store.run_of(case, args.request)
        if run_ is None:
            raise request_module.RequestError(1, f"no execution {safe_id(args.request)} is recorded in this case")
        text = spine.form("decision", library="hub", id=run_["id"], sha256=spine.sha256_of(run_))
        return done(full, {"schema": spine.DECISION, "text": text}, text, as_json, incomplete=False)
    request = find_request(case, args.request)
    at = args.made_at or case_time(case, request, facts)
    if full == "exec who":
        one = table.find(request["adapter"]["kind"], request["adapter"]["name"]) if table is not None else None
        real = bool(one is not None and one.real)                                              # E7: for a real adapter, the owner's keys are named
        proven = {"rows": {}, "verifier": None, "keys": _keys_by_person(args), "dry": True} if real else None
        answer = gate_module.verdict(request, case, at, adapter=None, facts=facts, real=real, proven=proven)
        who = answer["who"] or gate_module.who(request, facts, at, gate_module.BRAKE_DEFAULT, gate_module.Proofs(real, proven))
        lines = [f"request {request['id']} at {at}: the gate says {answer['verdict']} ({answer['rule']}): {answer['reason']}", *who_lines(who)]
        return done(full, {"request": request["id"], "at": at, "verdict": answer["verdict"], "rule": answer["rule"], "reason": answer["reason"], "who": who},
                    "".join(f"{l}\n" for l in lines), as_json, incomplete=False)
    under, role = None, ""
    if args.entry:
        listing = facts.list_in_force
        entry = next((e for e in (listing.value.get("action") if listing and isinstance(listing.value.get("action"), list) else []) if isinstance(e, dict) and e.get("id") == args.entry), None)
        if entry is None:
            return fail(full, "unknown-id", f"the list in force has no entry {safe_id(args.entry)}", as_json, problems=[])
        word, _ = spine.level_in_force(listing.value, [f.value for f in facts.levels if f.value["made_at"] <= at], at)
        under = {"actions": listing.value.get("id"), "actions_sha256": listing.sha256, "entry": args.entry, "level": word}
        role = entry.get("role") if isinstance(entry.get("role"), str) and entry["role"] != "*" else request["as_role"] or ""
    text = spine.form("decision", library="hub", id=request["id"], sha256=request["sha256"], under=under, role=role)
    return done(full, {"schema": spine.DECISION, "text": text}, text, as_json, incomplete=False)

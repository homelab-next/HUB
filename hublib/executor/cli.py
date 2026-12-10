"""The verbs `hub exec ...` (docs/executor.md, section 6): the glue between the command line and the executor. A refusal or a bad argument is an
answer with an exit code, never a traceback."""

from pathlib import Path

from .. import case as case_module
from ..canon import dumps, sha256_bytes
from ..text import safe_id
from . import adapters as adapters_module, request as request_module, table as table_module


def add_parsers(sub, common, Parser):
    """Add `exec` and its verbs to the top-level subparsers."""
    table = Parser(add_help=False)
    table.add_argument("--adapters", help="the hub's table of adapters: a TOML file (else hub/adapters.toml in the overlay)")
    table.add_argument("--context", help="the private overlay: its hub/adapters.toml holds the table of adapters")
    dry = Parser(add_help=False)
    dry.add_argument("--dry-run", action="store_true", help="say what would be done: nothing is started and nothing is written")
    group = sub.add_parser("exec", parents=[common], help="the executor: adapters, requests, the gate").add_subparsers(dest="verb", parser_class=Parser, required=True)
    asker = Parser(add_help=False)
    asker.add_argument("--by", metavar="PRINCIPAL", help="a model or a persona that asks, and whose go the gate judges (a person files a decision instead)")
    asker.add_argument("--as-role", metavar="ROLE", help="the role the asker claims (a stated claim)")
    asker.add_argument("--entry", metavar="ACT-ID", help="the entry of the list of authorized actions the asker's go is made under")
    launch = group.add_parser("launch", parents=[common, table, dry, asker], help="start the doer of a step through a launcher of the table (so far: --dry-run only)")
    launch.add_argument("case")
    launch.add_argument("--step")
    launch.add_argument("--adapter", metavar="NAME", help="the launcher to use, where several are listed")
    launch.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    act = group.add_parser("act", parents=[common, table, dry, asker], help="do one action of an action adapter (so far: --dry-run only)")
    act.add_argument("case")
    act.add_argument("--action", required=True, metavar="ID")
    act.add_argument("--undo", action="store_true")
    act.add_argument("--params", metavar="FILE", help="a table of parameters: at most 20 keys, each value one line")
    act.add_argument("--reason", required=True)
    act.add_argument("--evidence", action="append", default=[], metavar="E", help="a hash or a locator (repeat)")
    act.add_argument("--for", dest="for_exe", metavar="EXE", help="the launch the asker works under")
    act.add_argument("--adapter", metavar="NAME", help="the action adapter; in a dry run the one that is asked (with several listed)")
    act.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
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
        for action in got.answer["actions"] if got is not None and got.usable else []:
            if one.kind == "act" and held.setdefault(action, one.name) != one.name:
                raise table_module.TableError(f"two action adapters declare the action {safe_id(action)}: {safe_id(held[action])} and {safe_id(one.name)}")
    return rows


def _row(entry):
    one, got = entry["adapter"], entry["called"]
    row = {**one.shown(), "usable": None, "version": None, "shapes": [], "actions": [], "verbs": [], "describe_sha256": None, "problem": None, "notes": []}
    if got is not None:
        row["usable"] = got.usable
        row["notes"] = got.notes
        if got.usable:
            row.update(version=got.answer["version"], shapes=got.answer["shapes"], actions=got.answer["actions"], verbs=got.answer["verbs"],
                       describe_sha256=entry["hash"])
        else:
            row["problem"] = got.problem
    return row


def _line(row):
    head = f"{row['kind']} {row['name']}: "
    if row["usable"] is None:
        return head + f"listed ({row['seconds']} s); not asked in a dry run"
    if not row["usable"]:
        return head + f"not usable: {row['problem']}; the state recorded would be: not known: the adapter may have run"
    more = (f", shapes {' '.join(row['shapes'])}" if row["shapes"] else "") + (f", {len(row['actions'])} action(s)" if row["actions"] else "")
    return head + f"usable, version {row['version']}{more}, describe sha256 {row['describe_sha256']}"


def _handed(request, work):
    """[{name, sha256}] of what would be handed over in the work folder, and the empty folders, as lines."""
    rows = [{"name": "request.json", "sha256": sha256_bytes(dumps(request).encode("utf-8"))}]
    if request["kind"] == "launch":
        rows += [{"name": f"in/{r['name']}", "sha256": r["sha256"]} for r in request["inputs"]]
    return rows


def dry_run(case, request, adapter, full):
    """(data, lines) of what a dry run says of a request: nothing is started, nothing is written, not even `describe`."""
    handed = _handed(request, None)
    empty = ["back/ (empty)"] if request["kind"] == "launch" else ["out/ (empty)"]
    exe = request_module.exe_id(request)
    lines = [f"dry run: {request['kind']} {request['word']} by {request['by'] or 'a person (a decision filed in the case)'}",
             f"request {request['id']} sha256 {request['sha256']} made at {request['made_at']}",
             f"adapter {adapter.name} ({adapter.kind}), verb {request['verb']}, at most {adapter.seconds} seconds; not asked in a dry run: describe is not called and E2 is not checked",
             f"work folder (outside the case): work/{case.meta['id']}/{exe}/"]
    lines += [f"would hand over {h['name']} {h['sha256']}" for h in handed] + [f"would hand over {e}" for e in empty]
    return {"dry_run": True, "request": request, "exec": exe, "adapter": adapter.shown(), "verb": request["verb"], "handed": handed, "empty": empty,
            "work": f"work/{case.meta['id']}/{exe}"}, lines


def make(args, full, table):
    """(case, request, adapter, note): the request this call makes, or the note that says why there is none. Raises RequestError."""
    case = case_module.Case.open(args.case)
    if not case_module.is_time(args.made_at):
        raise request_module.RequestError(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock")
    if full == "exec launch":
        loop = case.loop()
        step, why = request_module.brief_module.stand(case, loop, args.step)
        if step is not None and request_module.person_step(step):
            return case, None, None, f"nothing to launch: the doer of {safe_id(step.id)} is a person; whoever holds the brief hands it over"
        adapter = request_module.launcher(table, args.adapter, args.dry_run)
        request, note = request_module.launch_request(case, loop, args.step, adapter, args.by, args.as_role, args.made_at)
        return case, request, adapter, note
    adapter = request_module.acting(table, args.adapter)
    request = request_module.action_request(case, args.action, args.undo, request_module.read_params(args.params), args.reason, args.evidence, args.for_exe,
                                            args.by, args.as_role, adapter, args.made_at)
    return case, request, adapter, None


def run(args, full, as_json, fail, done):
    try:
        table = load(args)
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
                return fail(full, "bad-input", "this build starts nothing: give --dry-run (running is not built yet)", as_json)
            data, lines = dry_run(case, request, adapter, full)
            return done(full, data, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)
        if full == "exec adapters":
            rows = [_row(e) for e in describe_all(table, args.dry_run)]
            lines = [_line(r) for r in rows] if rows else ["no table of adapters: nothing can be started"]
            lines.append(f"limits.unreviewed = {table.unreviewed}")
            notes = [f"{r['kind']} {r['name']}: not usable: {r['problem']}" for r in rows if r["usable"] is False]
            return done(full, {"table": not table.empty, "adapters": rows, "unreviewed": table.unreviewed, "dry_run": args.dry_run},
                        "".join(f"{l}\n" for l in lines), as_json, notes=notes)
    except table_module.TableError as error:
        return fail(full, "bad-input", error.problems[0], as_json, problems=error.problems[1:])
    raise ValueError(full)

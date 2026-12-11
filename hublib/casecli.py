"""The verbs `hub case ...` and `hub loop ...` (docs/slice-2.md, sections 2 and 4): the glue between the command line and the case, the loop and
the runner. A refusal or a bad argument is an answer with an exit code, never a traceback."""

from pathlib import Path

from . import loop as loop_module

from . import authority, case as case_module, inputs as inputs_module, orient as orient_module, owed as owed_module, phasedoc, records, registry as registry_module, \
    rules as rules_module, runner, status as status_module
from .case import Case, CaseError
from .text import safe_id

CODES = {1: "rejected", 2: "bad-input"}


def _executions_line(case):
    """One line where the case holds executions: the commands of a replay never call an adapter; `hub exec replay` checks their records."""
    from .executor import store as executions
    held = len(executions.runs(case))
    return [f"{held} execution(s) are not run again: hub exec replay checks their records"] if held else []


def add_parsers(sub, common, Parser):
    """Add `case` and `loop` and their verbs to the top-level subparsers."""
    commands = Parser(add_help=False)
    commands.add_argument("--commands", help="the hub's table of commands: a TOML file, a module's token and its command as a list")
    commands.add_argument("--context", help="the private overlay: its hub/commands.toml holds the table of commands; passed on to the phase")
    dry = Parser(add_help=False)
    dry.add_argument("--dry-run", action="store_true", help="say what would be done and change nothing")
    group = sub.add_parser("case", parents=[common], help="the case: a named folder of documents and records").add_subparsers(
        dest="verb", parser_class=Parser, required=True)
    new = group.add_parser("new", parents=[common, dry], help="make a case folder under STORE/cases/ID")
    new.add_argument("--store", required=True)
    new.add_argument("--id", required=True)
    new.add_argument("--loop", required=True, help="a loop file (a loadout-record/1 of kind loop)")
    new.add_argument("--name")
    new.add_argument("--opened-at", help="a real UTC time, given by the caller")
    add = group.add_parser("add", parents=[common, dry], help="copy files or folders into the case, checked first")
    add.add_argument("case")
    add.add_argument("kind")
    add.add_argument("files", nargs="+")
    group.add_parser("index", parents=[common, dry], help="rebuild index.json").add_argument("case")
    decide = sub.add_parser("decide", parents=[common], help="delegated decisions: does a decision count, and who may decide a row").add_subparsers(
        dest="verb", parser_class=Parser, required=True)
    check = decide.add_parser("check", parents=[common], help="does a decision count (exit 0 yes, 1 no): the check `checked_by` names")
    check.add_argument("decision")
    check.add_argument("document")
    check.add_argument("inputs", nargs="*", help="the list of authorized actions, the level records and any lesson document: files or folders")
    who = decide.add_parser("who", parents=[common], help="who may decide a row that waits: the owner always, and each entry that allows a delegate now")
    who.add_argument("document")
    who.add_argument("row")
    who.add_argument("inputs", nargs="*", help="the list of authorized actions, the level records and any lesson document: files or folders")
    group.add_parser("status", parents=[common], help="one page about the case").add_argument("case")
    orient = sub.add_parser("orient", parents=[common, dry], help="is the work still pointed at the goal? writes one hub-orient/1 record into the case")
    orient.add_argument("case")
    orient.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    rules = decide.add_parser("rules", parents=[common], help="what checks each entry of a list of authorized actions")
    rules.add_argument("actions")
    replay = group.add_parser("replay", parents=[common, commands, dry], help="run every recorded phase command again into DIR and compare")
    replay.add_argument("case")
    replay.add_argument("--out", required=True)
    doer = sub.add_parser("doer", parents=[common], help="hand a step to a doer as files, and take what comes back: nothing is launched").add_subparsers(
        dest="verb", parser_class=Parser, required=True)
    brief = doer.add_parser("brief", parents=[common, dry], help="write the brief folder for the step where the loop stands")
    brief.add_argument("case")
    brief.add_argument("--step")
    brief.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    brief.add_argument("--out", help="a folder that exists: a copy of the brief folder is written there too, to hand over whole")
    brief.add_argument("--adapters", help="the hub's table of adapters: where it lists a real action adapter, `may_act` is judged as the gate judges it (nothing is started or asked)")
    back = doer.add_parser("back", parents=[common, dry], help="take a folder of what came back, file by file")
    back.add_argument("case")
    back.add_argument("folder", nargs="?", help="a folder of what came back (or --launch)")
    back.add_argument("--launch", metavar="EXE", help="in place of FOLDER: take the back/ folder of a launch of `hub exec launch` (writes no event; may be called more than once)")
    back.add_argument("--step")
    back.add_argument("--made-at", required=True, help="a real UTC time, given by the caller")
    loop = sub.add_parser("loop", parents=[common], help="run a loop over a case").add_subparsers(dest="verb", parser_class=Parser,
                                                                                                  required=True)
    loop.add_parser("rules", parents=[common], help="what enforces each key of each step of a loop record").add_argument("loop")
    nxt = loop.add_parser("next", parents=[common, commands], help="what is owed next and by whom; changes nothing")
    nxt.add_argument("case")
    nxt.add_argument("--adapters", help="the hub's table of adapters, to say which launcher could start the doer (nothing is started)")
    step = loop.add_parser("step", parents=[common, commands, dry], help="run one step")
    step.add_argument("case")
    step.add_argument("--made-at", action="append")
    step.add_argument("--step")
    step.add_argument("--ask", help="path=COMMAND: the command that is PATH's planner (plans only)")
    step.add_argument("--owed-anyway", metavar="REASON", help="with --step: run it although work is owed; the reason (one line, 1 to 200 characters) is recorded")
    step.add_argument("--by", metavar="PRINCIPAL", help="with --owed-anyway: who says so (person:, model: or persona: and a name); recorded as a claim")
    run = loop.add_parser("run", parents=[common, commands, dry], help="repeat step while next says run")
    run.add_argument("case")
    run.add_argument("--made-at", action="append")
    run.add_argument("--made-at-from")
    run.add_argument("--until")
    run.add_argument("--ask")
    run.add_argument("--launch", action="store_true", help="at the stop, start the doer of the step through the launcher of the table (one start; it never waits and never takes back)")
    run.add_argument("--adapters", help="with --launch: the hub's table of adapters")
    run.add_argument("--by", metavar="PRINCIPAL", help="with --launch: the model or persona that asks (a stated claim)")
    run.add_argument("--as-role", metavar="ROLE", help="with --launch: the role the asker claims")
    run.add_argument("--entry", metavar="ACT-ID", help="with --launch: the entry of the list of authorized actions the go is made under")


def _open(path):
    case = Case.open(path)
    return case


def _ask(value):
    if value is None:
        return None
    if not value.startswith("path=") or len(value) == 5:
        raise runner.Stop(2, "--ask is path=COMMAND")
    return value[5:]


def run(args, as_json, fail, done):
    """Run one verb. `fail(command, code, message, as_json, problems)` and `done(command, data, text, as_json, notes)` answer and return the
    exit code."""
    full = args.command if args.command == "orient" else f"{args.command} {args.verb}"

    def stop(error):
        lines = error.lines or [str(error)]
        return fail(full, CODES.get(error.code, "rejected"), lines[0], as_json, problems=lines[1:])

    try:
        if full == "case new":
            case_module.new(args.store, args.id, args.loop, args.name, args.opened_at, dry=args.dry_run)
            word = "would make" if args.dry_run else "made"
            return done(full, {"id": args.id, "folder": f"cases/{args.id}", "dry_run": args.dry_run}, f"{word} case {args.id}\n", as_json)
        if full == "loop rules":
            if not Path(args.loop).is_file():
                return fail(full, "bad-input", f"there is no loop file {safe_id(Path(args.loop).name)}", as_json, problems=[])
            try:
                data = rules_module.of_loop(args.loop)
            except loop_module.LoopError as error:
                return fail(full, "rejected", "the loop file is refused", as_json, problems=error.problems)
            return done(full, data, rules_module.text_of(data), as_json, incomplete=False)
        if args.command == "decide" and args.verb == "rules":
            found, _ = records.read(Path(args.actions))
            if found is None or found.get("schema") != records.ACTIONS:
                return fail(full, "bad-input", "the file is not a hub-actions/1 list", as_json, problems=[])
            rows = rules_module.of_actions(found)
            text = "".join(f"{r['kind']} {r['id']}: {r['text']}  [" + ("advisory: checked by nothing" if r["advisory"] else f"checked by {r['checked_by']}") + "]\n" for r in rows)
            return done(full, {"entries": rows}, text, as_json, incomplete=False)
        if args.command == "decide":
            return decide_run(args, as_json, fail, done)
        case = _open(args.case)
        if full == "orient":
            if not case_module.is_time(args.made_at):
                raise runner.Stop(2, "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock")
            try:
                loop = case.loop()
            except CaseError:
                loop = None
            record = orient_module.check(case, loop, args.made_at)
            path, notices = orient_module.write(case, record, dry=args.dry_run)
            if not args.dry_run:
                case_module.write_index(case)
            word = "would write" if args.dry_run else "wrote"
            text = orient_module.text_of(record) + f"{word} {path}\n" + "".join(f"{word} {n}\n" for n in notices)
            return done(full, {"record": record, "wrote": path, "notices": notices, "dry_run": args.dry_run}, text, as_json, incomplete=False)
        if args.command == "doer":
            from .doers import cli as doer_cli
            return doer_cli.run(case, args, full, as_json, done)
        if full == "case add":
            made = case_module.add(case, args.kind, args.files, dry=args.dry_run)
            told = [] if args.dry_run or args.kind != "decisions" else tell_now(case, made)
            if not args.dry_run:
                case_module.write_index(case)
            word = "would add" if args.dry_run else "added"
            text = "".join(f"{word} {m}\n" for m in made) + "".join(f"wrote {t}: told at once\n" for t in told)
            return done(full, {"added": made, "notices": told, "dry_run": args.dry_run}, text, as_json, notes=case_module.authority_notes(args.kind, args.files), incomplete=False)
        if full == "case index":
            data = case_module.index_data(case) if args.dry_run else case_module.write_index(case)
            word = "would write" if args.dry_run else "wrote"
            return done(full, {"files": len(data["files"]), "dry_run": args.dry_run}, f"{word} index.json: {len(data['files'])} file(s)\n", as_json)
        if full == "case status":
            try:
                loop = case.loop()
            except CaseError:
                loop = None
            data, notes = status_module.build(case, loop)
            return done(full, data, status_module.text_of(data), as_json, notes=notes, incomplete=False)
        if getattr(args, "dry_run", False) and full in ("case replay", "loop step", "loop run"):
            lines = runner.dry_run(case, full, getattr(args, "step", None) if full == "loop step" else None, _ask(getattr(args, "ask", None)))
            lines += _executions_line(case) if full == "case replay" else []
            if full == "loop run" and getattr(args, "launch", False):
                from .executor import launching
                lines += launching.after_stop(case, case.loop(), runner.load_commands(getattr(args, "commands", None), getattr(args, "context", None)),
                                              runner.read_times(args.made_at, args.made_at_from), 0, args, dry=True)
            return done(full, {"lines": lines, "dry_run": True}, "".join(f"{l}\n" for l in lines), as_json)
        commands = runner.load_commands(getattr(args, "commands", None), getattr(args, "context", None))
        if full == "case replay":
            try:
                code, lines = runner.replay(case, args.out, commands, getattr(args, "context", None))
            except runner.Stop as error:                                                # the line is told when the replay could not run too
                raise runner.Stop(error.code, *(error.lines or [str(error)]), *_executions_line(case))
            lines = [*lines, *_executions_line(case)]
            return _lines(full, code, lines, as_json, fail, done)
        loop = case.loop()
        if full == "loop next":
            from .executor import view as executions_view
            table, register = executions_view.table_and_register(getattr(args, "adapters", None), getattr(args, "context", None))
            answer = runner.next_of(case, loop, commands, table, register)
            from .doers import cli as doer_cli
            hint = doer_cli.next_hint(case, answer)
            launch = executions_view.next_line(case, loop, answer, getattr(args, "adapters", None), getattr(args, "context", None))
            return done(full, {**answer, "brief": hint[0], **({"launch": launch} if launch else {})},
                        owed_module.text_of(answer) + hint[1] + (launch + "\n" if launch else ""), as_json)
        if full == "loop step":
            if not args.made_at or len(args.made_at) != 1:
                raise runner.Stop(2, "--made-at is needed once: a file name needs a time, and nothing here reads a clock")
            got = runner.do_step(case, loop, commands, args.made_at[0], args.step, _ask(args.ask), args.context, None, args.owed_anyway, args.by)
            text = f"ran {got['step']}: {got['document']}\n" + "".join(f"owed when it was run: {o['what']}\n" for o in got["owed"])
            return done(full, got, text, as_json)
        if full == "loop run":
            times = runner.read_times(args.made_at, args.made_at_from)
            report = {}
            code, lines = runner.run_steps(case, loop, commands, times, args.until, _ask(args.ask), args.context, report)
            if code == 0 and getattr(args, "launch", False):
                from .executor import launching
                lines = [*lines, *launching.after_stop(case, loop, commands, times, report.get("used", 0), args)]
            return _lines(full, code, lines, as_json, fail, done)
    except CaseError as error:
        return fail(full, CODES.get(error.code, "rejected"), str(error), as_json, problems=error.problems)
    except runner.Stop as error:
        return stop(error)
    raise ValueError(full)


def _lines(full, code, lines, as_json, fail, done):
    if code == 0:
        return done(full, {"lines": lines}, "".join(f"{l}\n" for l in lines), as_json)
    return fail(full, CODES.get(code, "rejected"), lines[0] if lines else "refused", as_json, problems=lines[1:])


def tell_now(case, made):
    """The notices a `hub case add CASE decisions` wrote at once: for each decision filed that counts under an entry with `tell = "now"`, a
    phase-notice/1 in records/notices/ (never over one that is there). `tell = "after"` writes nothing now. Returns the relative paths written."""
    registry = registry_module.default()
    loaded, live = authority.case_inputs(case, registry)
    wrote = []
    for name in made:
        for found, rec in inputs_module.read_all([case.root / name], registry).records(records.DECISION):
            if records.problems(rec):
                continue
            _, said = authority.verdict(rec, loaded, live, registry)
            note = authority.notice(rec, said, found.sha256)
            if note is None:
                continue
            target = case.root / authority.NOTICES / f"{note['id']}.toml"
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "xb") as handle:
                handle.write(authority.notice_toml(note).encode("utf-8"))
            wrote.append(f"{authority.NOTICES}/{note['id']}.toml")
    return wrote


def _document(path):
    """(Doc, None) of a phase document file, or (None, why)."""
    path = Path(path)
    if not path.is_file():
        return None, f"there is no file {safe_id(path.name)}"
    data, notes = phasedoc.parse(path)
    reg = registry_module.default()
    module = reg.find(data.get("library")) if data else None
    if data is None or module is None or data.get("sha256") != phasedoc.data_hash(data):
        return None, "the file holds no usable phase document"
    return case_module.Doc(path.name, module["token"], data, path), None


def decide_run(args, as_json, fail, done):
    """`hub decide check DECISION DOCUMENT [INPUT...]` and `hub decide who DOCUMENT ROW [INPUT...]` (docs/revision-6.md, section 6)."""
    full = f"decide {args.verb}"
    reg = registry_module.default()
    gone = inputs_module.missing(args.inputs)
    if gone:
        return fail(full, "bad-input", f"there is no input {safe_id(Path(gone[0]).name)}", as_json, problems=[])
    doc, why = _document(args.document)
    if doc is None:
        return fail(full, "bad-input", why, as_json, problems=[])
    loaded = inputs_module.read_all([*args.inputs, doc.path], reg)
    every = list(loaded._all())
    if args.verb == "check":
        rec, found = records.read(Path(args.decision)) if Path(args.decision).is_file() else (None, ["there is no such decision file"])
        if rec is None:
            return fail(full, "bad-input", found[0], as_json, problems=[])
        if rec.get("schema") != records.DECISION:
            return fail(full, "rejected", f"the file is not a {records.DECISION}", as_json, problems=[])
        problems = records.problems(rec)
        if problems:
            return fail(full, "rejected", "the decision fails its checks", as_json, problems=problems)
        lessons = phasedoc._lessons_for(doc.token, every, reg)
        about = rec["about"]
        if reg.find(about.get("library")) is reg.find(doc.token) or phasedoc._lesson_hit(lessons, about):
            said = phasedoc.delegation_of(doc.data, rec, lessons, doc.token, every)
        else:
            said = records.delegation(rec, {"library": (reg.find(about.get("library")) or {}).get("token")}, every)
        entry = said["entry"]
        data = {"counts": said["counts"], "reason": said["reason"], "entry": entry["id"] if entry else None, "level": said["level"],
                "tell": entry["tell"] if entry else None, "notes": said["notes"]}
        if not said["counts"]:
            return fail(full, "rejected", f"does not count: {said['reason']}", as_json, problems=said["notes"])
        return done(full, data, f"counts: {said['reason']}" + (f" (tell: {entry['tell']})" if entry else "") + "\n", as_json, notes=said["notes"],
                    incomplete=False)
    live = {doc.token: doc}
    answer = authority.who(doc, args.row, loaded, live, reg)
    ids = {r.get("id") for r in doc.data.get("proposed", []) if isinstance(r, dict)} | {i.get("id") for i in doc.data.get("items", []) if isinstance(i, dict)}
    if args.row not in ids:
        return fail(full, "unknown-id", f"the document has no row or item {safe_id(args.row)}", as_json, problems=[], nearest=sorted(i for i in ids if isinstance(i, str))[:20])
    lines = ["owner: always"]
    for row in answer["may"]:
        role = "any role" if row["role"] == "*" else row["role"]
        lines.append(f"{role}: may {row['decision']} under {row['entry']} at level {answer['level']} (tell: {row['tell']})"
                     + (f"; {' and '.join(row['assumed'])} not known yet, read as the entry says" if row["assumed"] else ""))
    if not answer["may"]:
        lines.append("no delegate may decide it now" + (": " + "; ".join(answer["why"][:3]) if answer["why"] else ""))
    return done(full, answer, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)

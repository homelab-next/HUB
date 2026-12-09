"""The verbs `hub case ...` and `hub loop ...` (docs/slice-2.md, sections 2 and 4): the glue between the command line and the case, the loop and
the runner. A refusal or a bad argument is an answer with an exit code, never a traceback."""

from . import case as case_module, owed as owed_module, runner, status as status_module
from .case import Case, CaseError

CODES = {1: "rejected", 2: "bad-input"}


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
    group.add_parser("status", parents=[common], help="one page about the case").add_argument("case")
    replay = group.add_parser("replay", parents=[common, commands, dry], help="run every recorded phase command again into DIR and compare")
    replay.add_argument("case")
    replay.add_argument("--out", required=True)
    loop = sub.add_parser("loop", parents=[common], help="run a loop over a case").add_subparsers(dest="verb", parser_class=Parser,
                                                                                                  required=True)
    loop.add_parser("next", parents=[common, commands], help="what is owed next and by whom; changes nothing").add_argument("case")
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
    full = f"{args.command} {args.verb}"

    def stop(error):
        lines = error.lines or [str(error)]
        return fail(full, CODES.get(error.code, "rejected"), lines[0], as_json, problems=lines[1:])

    try:
        if full == "case new":
            case_module.new(args.store, args.id, args.loop, args.name, args.opened_at, dry=args.dry_run)
            word = "would make" if args.dry_run else "made"
            return done(full, {"id": args.id, "folder": f"cases/{args.id}", "dry_run": args.dry_run}, f"{word} case {args.id}\n", as_json)
        case = _open(args.case)
        if full == "case add":
            made = case_module.add(case, args.kind, args.files, dry=args.dry_run)
            if not args.dry_run:
                case_module.write_index(case)
            word = "would add" if args.dry_run else "added"
            return done(full, {"added": made, "dry_run": args.dry_run}, "".join(f"{word} {m}\n" for m in made), as_json)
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
            return done(full, {"lines": lines, "dry_run": True}, "".join(f"{l}\n" for l in lines), as_json)
        commands = runner.load_commands(getattr(args, "commands", None), getattr(args, "context", None))
        if full == "case replay":
            code, lines = runner.replay(case, args.out, commands, getattr(args, "context", None))
            return _lines(full, code, lines, as_json, fail, done)
        loop = case.loop()
        if full == "loop next":
            answer = runner.next_of(case, loop, commands)
            return done(full, answer, owed_module.text_of(answer), as_json)
        if full == "loop step":
            if not args.made_at or len(args.made_at) != 1:
                raise runner.Stop(2, "--made-at is needed once: a file name needs a time, and nothing here reads a clock")
            got = runner.do_step(case, loop, commands, args.made_at[0], args.step, _ask(args.ask), args.context, None, args.owed_anyway, args.by)
            text = f"ran {got['step']}: {got['document']}\n" + "".join(f"owed when it was run: {o['what']}\n" for o in got["owed"])
            return done(full, got, text, as_json)
        if full == "loop run":
            times = runner.read_times(args.made_at, args.made_at_from)
            code, lines = runner.run_steps(case, loop, commands, times, args.until, _ask(args.ask), args.context)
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

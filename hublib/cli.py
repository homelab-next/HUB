"""The hub command: check a phase document, show it, print the blank forms of the four records, check a filled one, and print the
registry. Nothing here acts: it reads files and prints; no command writes a file.

With --json a command prints one library-answer/1 (or the describe document) and nothing else; a command line that cannot be read is
then answered with the error unknown-argument. Exit 0 done; 3 done with a note; 1 refused or a failed check; 2 input it does not know.
"""

import argparse
import re
import sys
import traceback
from pathlib import Path

from . import contract, describe, inputs, owed, phasedoc, private, records, registry as registry_module
from .canon import dumps
from .contract import TOKEN
from .text import safe_id, shown

COMMANDS = ("check", "show", "outcome", "issue", "proposal", "decision", "record", "registry", "describe", "missing", "case", "loop", "decide", "progress", "orient", "doer", "exec")


class Unreadable(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def __init__(self, **kw):
        super().__init__(allow_abbrev=False, **kw)

    def error(self, message):
        raise Unreadable(message)


def parser():
    top = Parser(prog=TOKEN, description="The spine of the phase modules: documents, records, the registry. Nothing here acts.")
    common = Parser(add_help=False)
    common.add_argument("--json", action="store_true", help="print the library-answer/1 document")
    sub = top.add_subparsers(dest="command", parser_class=Parser, required=True)
    one = sub.add_parser("check", parents=[common], help="check a phase document: problems and notes")
    one.add_argument("file")
    one.add_argument("inputs", nargs="*", help="what it was built from, for the checks that need it")
    sub.add_parser("show", parents=[common], help="print the text of a document, screened").add_argument("file")
    miss = sub.add_parser("missing", parents=[common], help="the items of a document an operator can act on that no outcome names (exit 3 when there are some)")
    miss.add_argument("document")
    miss.add_argument("records", nargs="*", help="outcomes: files or folders")
    for name, args in (("outcome", ("document", "item")), ("issue", ("document?", "item?")), ("decision", ("document", "item"))):
        group = sub.add_parser(name, parents=[common], help=f"the {name} form").add_subparsers(dest="verb", parser_class=Parser,
                                                                                                required=True)
        new = group.add_parser("new", parents=[common], help=f"print a blank {name} form")
        for arg in args:
            if arg.endswith("?"):
                new.add_argument(arg[:-1], nargs="?")
            else:
                new.add_argument(arg)
        if name == "decision":
            new.add_argument("--under", metavar="ACTIONS-FILE", help="a decision made under a list of authorized actions: fills `under`, `origin` and `as_role`")
            new.add_argument("--entry", metavar="ACT-ID", help="with --under: the entry of the list the decision is made under")
            new.add_argument("--level-from", metavar="FILE", action="append", default=[], help="with --under: a level record (repeat); the newest sets `level`")
    group = sub.add_parser("progress", parents=[common], help="the progress form (phase-progress/1)").add_subparsers(dest="verb", parser_class=Parser, required=True)
    new = group.add_parser("new", parents=[common], help="print a blank progress form with the item filled in")
    new.add_argument("document")
    new.add_argument("item")
    group = sub.add_parser("proposal", parents=[common], help="the proposal form").add_subparsers(dest="verb", parser_class=Parser,
                                                                                                   required=True)
    new = group.add_parser("new", parents=[common], help="print a blank proposal form for a line of the owner's text")
    new.add_argument("file")
    new.add_argument("line")
    new.add_argument("--library", help="the module the item is for: filled into the form")
    group = sub.add_parser("record", parents=[common], help="check a filled record").add_subparsers(dest="verb", parser_class=Parser,
                                                                                                    required=True)
    group.add_parser("check", parents=[common], help="the form problems of a filled record").add_argument("file")
    reg = sub.add_parser("registry", parents=[common], help="the modules of the family")
    reg.add_argument("token", nargs="?")
    sub.add_parser("describe", parents=[common], help="what the library emits")
    from . import casecli
    casecli.add_parsers(sub, common, Parser)
    from .executor import cli as executor_cli
    executor_cli.add_parsers(sub, common, Parser)
    return top


def _emit(out):
    sys.stdout.flush()
    sys.stdout.buffer.write(out.encode("utf-8"))
    sys.stdout.buffer.flush()


def _fail(command, code, message, as_json, problems=(), nearest=()):
    document = contract.failure(command, code, message, problems=problems, nearest=nearest)
    if as_json:
        _emit(dumps(document))
    else:
        print(f"{TOKEN}: {message}", file=sys.stderr)
        for said in problems:
            print(f"{TOKEN}: {said}", file=sys.stderr)
    return contract.exit_of(document)


def _done(command, data, text, as_json, notes=(), incomplete=None):
    document = contract.answer(command, data, notes=notes)
    if as_json:
        _emit(dumps(document))
    else:
        _emit(text)
        for note in notes:
            print(f"{TOKEN}: note: {note}", file=sys.stderr)
    return contract.exit_of(document, incomplete=bool(notes) if incomplete is None else incomplete)


def _document(command, path, as_json):
    """(data, None) of a phase document file, or (None, an exit code) after the failure has been answered."""
    if not Path(path).is_file():
        return None, _fail(command, "bad-input", f"there is no file {safe_id(Path(path).name)}", as_json)
    data, notes = phasedoc.parse(path)
    if data is None:
        return None, _fail(command, "rejected", "the file holds no usable phase document", as_json, problems=notes)
    if data.get("sha256") != phasedoc.data_hash(data):
        return None, _fail(command, "rejected", "the data of the document was edited by hand", as_json,
                           problems=["its hash does not recompute: run `hub check` on it"])
    return data, None


def _screen_line(line):
    if line.startswith("|"):
        cells = re.split(r"(?<!\\)\|", line)
        return "|".join(shown(c, 10 ** 6)[0] if c.strip() else c for c in cells)
    return shown(line, 10 ** 6)[0]


def _run(args, as_json):
    command = args.command
    if command == "describe":
        _emit(dumps(describe.build()) if as_json else _describe_text(describe.build()))
        return 0
    if command == "registry":
        reg = registry_module.default()
        if args.token:
            module = reg.find(args.token)
            if module is None:
                return _fail("registry", "unknown-id", f"no module {safe_id(args.token)}; the tokens are: " + ", ".join(reg.tokens()),
                             as_json, nearest=reg.tokens())
            text = "".join(f"{key}: {module[key]}\n" for key in ("token", "name", "package", "command", "language", "status", "title")) \
                + f"aliases: {', '.join(module['aliases']) or '-'}\nschemas: {', '.join(module['schemas']) or '-'}\n" \
                + "".join(f"kind {kind}: {shape or '(shape not known)'}; acts: {str(module.get('acts', {}).get(kind)).lower()}\n"
                          for kind, shape in module["kinds"].items())
            return _done("registry", {"module": registry_module.listed(module)}, text, as_json)
        rows = [reg.modules[t] for t in reg.tokens()]
        text = "".join(f"{m['token']:9}{m['name']:12}{m['language']:11}{m['status']:10}{m['command'] or '-'}\n" for m in rows)
        return _done("registry", {"modules": [registry_module.listed(m) for m in rows], "schemas": reg.schemas()}, text, as_json)
    if command == "check":
        full = " ".join(("check",))
        if not Path(args.file).is_file():
            return _fail(full, "bad-input", f"there is no file {safe_id(Path(args.file).name)}", as_json)
        gone = inputs.missing(args.inputs)
        if gone:
            return _fail(full, "bad-input", f"there is no input {safe_id(Path(gone[0]).name)}", as_json)
        problems, notes = phasedoc.check(args.file, args.inputs if args.inputs else None)
        if problems:
            return _fail(full, "rejected", "the document fails its checks", as_json, problems=problems)
        data, _ = phasedoc.parse(args.file)
        return _done(full, {"library": data["library"], "sha256": data["sha256"], "items": len(data.get("items", [])), "problems": [],
                            "notes": notes}, "ok\n", as_json, notes=notes)
    if command == "show":
        data, stop = _document("show", args.file, as_json)
        if stop is not None:
            return stop
        notes = []
        text_in_file = Path(args.file).read_text(encoding="utf-8")
        text = phasedoc.render(data)
        if text != text_in_file:
            notes.append("the text in the file was edited by hand: this is what the data renders to")
        body = text.split("## 9. Data")[0].rstrip("\n")
        out = "\n".join(_screen_line(line) for line in body.split("\n")) + "\n"
        return _done("show", {"text": out, "screens": phasedoc.screens(text)}, out, as_json, notes=notes)
    if command == "missing":
        full = "missing"
        data, stop = _document(full, args.document, as_json)
        if stop is not None:
            return stop
        gone = inputs.missing(args.records)
        if gone:
            return _fail(full, "bad-input", f"there is no input {safe_id(Path(gone[0]).name)}", as_json)
        rows = owed.missing(data, args.records)
        lib = (registry_module.default().find(data.get("library")) or {}).get("token", data.get("library"))
        text = "".join(f"{row['id']}  {row['text']}\n" for row in rows)
        notes = [f"{len(rows)} item(s) have no outcome"] if rows else []
        return _done(full, {"library": lib, "count": len(rows), "missing": rows}, text, as_json, notes=notes)
    if command in ("outcome", "issue", "decision"):
        full = f"{command} new"
        ident = getattr(args, "item", None)
        data = None
        if getattr(args, "document", None):
            data, stop = _document(full, args.document, as_json)
            if stop is not None:
                return stop
        item = None
        if ident:
            if data is None:
                return _fail(full, "bad-input", "an item is named in a document: give the document", as_json)
            item = next((i for i in data.get("items", []) if i.get("id") == ident), None)
            if item is None:
                return _fail(full, "unknown-id", f"the document has no item {safe_id(ident)}", as_json,
                             nearest=[i["id"] for i in data.get("items", []) if isinstance(i.get("id"), str)][:20])
        kw = {"library": data.get("library", ""), "id": item["id"], "sha256": item.get("sha256", "")} if item else {}
        if item and registry_module.default().acts(data.get("library"), item.get("kind")) is False:
            kw["acts"] = False                                  # E2, E9: an outcome is not written against this kind of item
        if data is not None:
            kw.update(document=data["sha256"], phase=data.get("library", ""))
        if command == "decision" and (args.under or args.entry or args.level_from):
            made = _under(args, kw)
            if isinstance(made, int):
                return made
            kw.update(made)
        text = records.form(command, **kw)
        return _done(full, {"schema": records.SCHEMAS[command], "text": text}, text, as_json)
    if command == "proposal":
        full = "proposal new"
        path = Path(args.file)
        if not path.is_file():
            return _fail(full, "bad-input", f"there is no file {safe_id(path.name)}", as_json)
        found = inputs.read_input(path)
        if found.kind != "text":
            return _fail(full, "bad-input", "the file is not the owner's text", as_json)
        if not (args.line.isascii() and args.line.isdigit()):
            return _fail(full, "bad-input", "the line is a number", as_json)
        number = int(args.line)
        line = dict(found.lines()).get(number)
        if line is None:
            return _fail(full, "unknown-id", f"the file has no line {number}", as_json)
        if args.library and registry_module.default().find(args.library) is None:
            return _fail(full, "unknown-id", f"no module {safe_id(args.library)}", as_json)
        text = records.form("proposal", file=path.name, text=line, line=number, file_sha256=found.sha256,
                            library=registry_module.default().find(args.library)["token"] if args.library else "")
        return _done(full, {"schema": records.PROPOSAL, "text": text}, text, as_json)
    if command == "record":
        full = "record check"
        if not Path(args.file).is_file():
            return _fail(full, "bad-input", f"there is no file {safe_id(Path(args.file).name)}", as_json)
        record, notes = records.read(Path(args.file))
        if record is None:
            return _fail(full, "rejected", "the file holds no readable record", as_json, problems=notes)
        from . import orient, progress
        from .executor import records as executor_records
        own = {progress.PROGRESS: progress.problems, orient.ORIENT: orient.problems}
        if executor_records.own(record):
            problems = executor_records.problems(record)
            if problems:
                return _fail(full, "rejected", "the record fails its checks", as_json, problems=problems)
            return _done(full, {"schema": record["schema"], "sha256": records.sha256_of(record), "counts": None, "problems": []}, "ok\n", as_json)
        if record.get("schema") in own or (record.get("schema") == records.NOTICE and record.get("kind") == orient.KIND):
            problems = (own.get(record.get("schema")) or orient.notice_problems)(record)
            if problems:
                return _fail(full, "rejected", "the record fails its checks", as_json, problems=problems)
            return _done(full, {"schema": record["schema"], "sha256": records.sha256_of(record), "counts": None, "problems": []}, "ok\n", as_json)
        problems = records.problems(record)
        if problems:
            return _fail(full, "rejected", "the record fails its checks", as_json, problems=problems)
        counts, why, _ = records.counts(record)
        said = {"schema": record["schema"], "sha256": records.sha256_of(record), "counts": counts, "problems": []}
        if why:
            said["counts_not_because"] = why
        return _done(full, said, "ok" + ("" if counts else f" (counts for nothing: {why})") + "\n", as_json)
    if command == "progress":
        full = "progress new"
        data, stop = _document(full, args.document, as_json)
        if stop is not None:
            return stop
        item = next((i for i in data.get("items", []) if i.get("id") == args.item), None)
        if item is None:
            return _fail(full, "unknown-id", f"the document has no item {safe_id(args.item)}", as_json,
                         nearest=[i["id"] for i in data.get("items", []) if isinstance(i.get("id"), str)][:20])
        from . import progress
        text = progress.form(data.get("library", ""), item["id"], item.get("sha256", ""))
        return _done(full, {"schema": progress.PROGRESS, "text": text}, text, as_json)
    if command == "exec":
        from .executor import cli as executor_cli
        return executor_cli.run(args, f"exec {args.verb}", as_json, _fail, _done)
    if command in ("case", "loop", "decide", "orient", "doer"):
        from . import casecli
        return casecli.run(args, as_json, _fail, _done)
    raise Unreadable(command)


def _under(args, kw):
    """The keyword arguments that make a decision form `delegated` (`--under ACTIONS-FILE --entry ACT-ID [--level-from FILE...]`), or an exit code
    after the failure has been answered. The level is the newest level record's, read now; the maker fills `made_at`, and the rule checks it."""
    full = "decision new"
    as_json = args.json
    if not (args.under and args.entry):
        return _fail(full, "bad-input", "--under ACTIONS-FILE and --entry ACT-ID go together", as_json)
    found = inputs.read_input(Path(args.under)) if Path(args.under).is_file() else None
    listing = found.value if found is not None and found.kind == "record" and found.value.get("schema") == records.ACTIONS else None
    if listing is None:
        return _fail(full, "bad-input", "the file is not a hub-actions/1 list", as_json)
    entry = next((e for e in listing.get("action", []) if isinstance(e, dict) and e.get("id") == args.entry), None) if isinstance(listing.get("action"), list) else None
    if entry is None:
        return _fail(full, "unknown-id", f"the list has no entry {safe_id(args.entry)}", as_json,
                     nearest=[e["id"] for e in listing.get("action", []) if isinstance(e, dict) and isinstance(e.get("id"), str)][:20] if isinstance(listing.get("action"), list) else [])
    levels = []
    for path in args.level_from:
        got = inputs.read_input(Path(path)) if Path(path).is_file() else None
        if got is None or got.kind != "record" or got.value.get("schema") != records.LEVEL:
            return _fail(full, "bad-input", f"{safe_id(Path(path).name)} is not a hub-level/1 record", as_json)
        levels.append(got.value)
    word = records.level_in_force(listing, levels, "9999-12-31T23:59:59Z")[0] or ""
    role = entry.get("role") if isinstance(entry.get("role"), str) and entry["role"] != "*" else ""
    return {"under": {"actions": listing.get("id"), "actions_sha256": found.sha256, "entry": args.entry, "level": word}, "role": role}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    try:
        args = parser().parse_args(argv)
    except Unreadable:
        made_out = next((word for word in argv if word in COMMANDS), "unknown")
        return _fail(made_out, "unknown-argument", f"the command line cannot be read: see {TOKEN} --help", as_json)
    except SystemExit as stop:
        return stop.code or 0
    if getattr(args, "context", 0) is None:
        args.context = private.folder(None)
    try:
        return _run(args, args.json)
    except BrokenPipeError:
        return 0
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return _fail(args.command, "internal", "an internal fault; the detail is on standard error", args.json)


def _describe_text(found):
    lines = [f"{found['library']} {found['version']}: {found['title']}", "commands:"]
    lines += [f"  {TOKEN} {' '.join(c['example'])}" for c in found["commands"]]
    return "\n".join(lines) + "\n"

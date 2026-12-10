"""The verbs `hub exec ...` (docs/executor.md, section 6): the glue between the command line and the executor. A refusal or a bad argument is an
answer with an exit code, never a traceback."""

from pathlib import Path

from ..text import safe_id
from . import adapters as adapters_module, table as table_module


def add_parsers(sub, common, Parser):
    """Add `exec` and its verbs to the top-level subparsers."""
    table = Parser(add_help=False)
    table.add_argument("--adapters", help="the hub's table of adapters: a TOML file (else hub/adapters.toml in the overlay)")
    table.add_argument("--context", help="the private overlay: its hub/adapters.toml holds the table of adapters")
    dry = Parser(add_help=False)
    dry.add_argument("--dry-run", action="store_true", help="say what would be done: nothing is started and nothing is written")
    group = sub.add_parser("exec", parents=[common], help="the executor: adapters, requests, the gate").add_subparsers(dest="verb", parser_class=Parser, required=True)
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


def run(args, full, as_json, fail, done):
    try:
        table = load(args)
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

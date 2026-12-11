"""The verbs `hub doer brief` and `hub doer back`, and the line `hub loop next` adds at a stop (docs/doers.md, sections 2, 3 and 5)."""

from .. import owed as owed_module
from ..case import CaseError
from . import back as back_module, brief as brief_module
from ..text import safe_id

ASKED = (owed_module.OUTCOMES, owed_module.LEDGER, owed_module.DECISIONS)


def next_hint(case, answer):
    """(the brief of the step where the loop stands: {step, folder} or None, the line `hub loop next` prints) at a stop where a doer is needed."""
    if answer.get("answer") != "owed" or not any(r["what"] in ASKED for r in answer["owed"]) or not answer.get("last"):
        return None, ""
    found = brief_module.briefs(case, answer["last"])
    if found:
        folder = f"{brief_module.FOLDER}/{found[-1][0]}"
        return {"step": answer["last"], "folder": folder}, f"brief for {answer['last']}: {folder}\n"
    return None, f"no brief for {answer['last']} yet: `hub doer brief CASE --made-at TIME` writes one\n"


def run(case, args, full, as_json, done):
    loop = case.loop()
    if full == "doer brief":
        from ..executor import view
        table, register = view.table_and_register(getattr(args, "adapters", None), getattr(args, "context", None))
        data, folder, notes = brief_module.make(case, loop, args.step, args.made_at, args.out, dry=args.dry_run, table=table, register=register)
        if data is None:
            return done(full, {"brief": None, "folder": None, "dry_run": args.dry_run}, f"no brief written: {notes[0]}\n", as_json, notes=notes)
        word = "would write" if args.dry_run else "wrote"
        text = f"{word} {folder}: {len(data['files']) + 1} file(s) for {data['role']} ({data['shape']})\n" \
               + "".join(f"  owed {o['kind']} {o['item']}\n" for o in data["owed"][:20])
        return done(full, {"brief": data, "folder": folder, "dry_run": args.dry_run}, text, as_json, notes=notes, incomplete=False)
    folder, step, launch = args.folder, args.step, None
    if args.launch is not None:
        from ..executor import run as run_module, store
        if folder is not None:
            raise CaseError("give a FOLDER or --launch EXE, not both", 2)
        try:
            found, _ = run_module.launch_of(case, args.launch)
        except run_module.RunError as error:
            raise CaseError(error.lines[0], error.code)
        folder, launch, step = str(store.work_folder(case, args.launch) / "back"), args.launch, step or found["step"]
    elif folder is None:
        raise CaseError("give a FOLDER of what came back, or --launch EXE", 2)
    data, notes = back_module.take(case, loop, step, folder, args.made_at, dry=args.dry_run, launch=launch)
    if data is None:
        return done(full, {"back": None, "dry_run": args.dry_run}, f"nothing taken back: {notes[0]}\n", as_json, notes=notes)
    lines = data.pop("lines")
    return done(full, {"back": data, "dry_run": data.pop("dry_run")}, "".join(f"{l}\n" for l in lines), as_json, notes=notes, incomplete=False)

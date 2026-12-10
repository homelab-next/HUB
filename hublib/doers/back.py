"""`hub doer back` (docs/doers.md, section 3): takes a folder of what came back and says, file by file, what it did with it.

Nothing in the folder is executed, imported or followed. A file's name and every text in it are hostile data: a name that is not one plain token, a
link, a device and a file over the size cap are set aside (named by a plain token or by a hash of the name, never followed, never kept); a record on a
form is checked as `hub record check` does and filed as `hub case add` would, or refused with the reason; a file on no form is never refused: it is
kept in the case and listed for a person to place. No clock is read and no path is echoed.
"""

import os
import re
import stat
from pathlib import Path

from .. import authority, case as case_module, owed as owed_module, progress, records, registry as registry_module
from ..canon import dumps, sha256, sha256_bytes
from ..case import CaseError
from ..text import is_one_line, is_time, safe_id, shown
from . import brief as brief_module

BACK = "hub-back/1"
KEYS = ("schema", "id", "case", "step", "brief", "made_at", "files", "still_owed")
FILE_KEYS = ("name", "sha256", "done", "why", "by")
DONE = ("filed", "refused", "kept", "set aside")
FOLDER = "backs"
KEPT = "inputs/handed-back"
LEDGER = "eval-ledger/1"
FOLDERS = {records.OUTCOME: "outcomes", records.ISSUE: "issues", records.DECISION: "decisions", progress.PROGRESS: "progress", LEDGER: "ledgers"}
WORDS = {"outcomes": "an outcome", "issues": "an issue", "decisions": "a decision", "progress": "a progress check", "ledgers": "a scored ledger"}


def _s(value, cap=200):
    return shown(value if isinstance(value, str) else "", cap)[0]


def last(case, brief_id):
    """{name, made_at, filed, refused, kept, set_aside} of the newest take-back that names a brief, or None."""
    found = []
    for name, path in case.plain_files(FOLDER):
        record, _ = case_module.read_small(path)
        if record and record.get("schema") == BACK and record.get("brief") == brief_id and isinstance(record.get("files"), list) and is_time(record.get("made_at")):
            found.append((record["made_at"], name, record))
    if not found:
        return None
    made_at, name, record = sorted(found, key=lambda r: (r[0], r[1]))[-1]
    count = lambda word: sum(1 for f in record["files"] if isinstance(f, dict) and f.get("done") == word)
    return {"name": _s(name, 100), "made_at": made_at, "filed": count("filed"), "refused": count("refused"), "kept": count("kept"), "set_aside": count("set aside")}


# ---------------------------------------------------------------------------------------------------------- the folder

def scan(folder):
    """([(display name, parts, Path or None, reason it is set aside or None)] in name order, [lines about what was not read]) for a folder handed back.
    Nothing is followed: a link, a device and a name that is not one plain token are set aside; a folder is entered only up to the depth of a case."""
    rows, notes = [], []
    stack = [(Path(folder), (), 1)]
    while stack:
        here, parts, depth = stack.pop()
        try:
            names = sorted(os.listdir(here))
        except OSError:
            rows.append(("/".join(safe_id(p) for p in parts) or "the folder", parts, None, "cannot be read"))
            continue
        pending = []
        for name in names:
            shown_as = "/".join(safe_id(p) for p in (*parts, name))
            if len(rows) + len(pending) >= case_module.MAX_FILES:
                notes.append(f"more than {case_module.MAX_FILES} entries: the rest were not read")
                names = []
                break
            full = here / name
            try:
                mode = os.lstat(full).st_mode
            except OSError:
                pending.append((shown_as, (*parts, name), None, "cannot be read"))
                continue
            if name.startswith(".") or not case_module.valid_name(name):
                pending.append((shown_as, (*parts, name), None, "its name is not one plain token (a hidden name, a separator or `..` is never accepted)"))
            elif stat.S_ISLNK(mode):
                pending.append((shown_as, (*parts, name), None, "is a link: a link is never followed"))
            elif stat.S_ISDIR(mode):
                if depth >= case_module.MAX_DEPTH:
                    pending.append((shown_as, (*parts, name), None, f"is nested more than {case_module.MAX_DEPTH} levels"))
                else:
                    stack.append((full, (*parts, name), depth + 1))
            elif not stat.S_ISREG(mode):
                pending.append((shown_as, (*parts, name), None, "is neither a file nor a folder"))
            elif mode and os.stat(full).st_size > case_module.MAX_FILE:
                pending.append((shown_as, (*parts, name), None, f"is larger than {case_module.MAX_FILE} bytes"))
            else:
                pending.append((shown_as, (*parts, name), full, None))
        rows += pending
    return sorted(rows, key=lambda r: r[1]), sorted(set(notes))


def _item_problem(rec, brief, doc, reg):
    """Why a record is not about an item the brief asked for, or None."""
    if rec["schema"] == records.ISSUE and "item" not in rec:
        return None if reg.find(rec.get("phase")) is reg.find(doc.token) else "the issue names no item and is not about the phase of the document"
    ref = rec.get("about") if rec["schema"] in (records.DECISION, progress.PROGRESS) else rec.get("item")
    ref = ref if isinstance(ref, dict) else {}
    item = ref.get("item") if rec["schema"] in (records.DECISION, progress.PROGRESS) else ref.get("id")
    sha = ref.get("item_sha256") if rec["schema"] in (records.DECISION, progress.PROGRESS) else ref.get("sha256")
    kinds = ("outcome",) if rec["schema"] == records.OUTCOME else ("decision",) if rec["schema"] == records.DECISION else ("outcome", "decision")
    asked = {o["item"]: o["item_sha256"] for o in brief["owed"] if o["kind"] in kinds}
    if reg.find(ref.get("library")) is not reg.find(doc.token) or not isinstance(item, str) or item not in asked:
        return "it is about an item the brief did not ask for"
    if asked[item] != sha:
        return "the item's hash is not the one the brief gave: the record is stale or about another version of the item"
    return None


def _check(raw, brief, doc, case, loaded, live, reg):
    """(what, folder, why, by, record) for a file read: what is `filed`, `refused` or `kept`; folder where it would be filed."""
    rec, _ = records.read(raw)
    schema = rec.get("schema") if rec is not None else None
    if not isinstance(schema, str) or schema not in (*FOLDERS, records.PROPOSAL):
        return "kept", None, "handed in and not on a form", None, None
    by = rec.get("by") if isinstance(rec.get("by"), str) and is_one_line(rec["by"], 120) else None
    if schema == records.PROPOSAL:
        return "refused", None, "the brief asked for no proposal", by, rec
    if schema == LEDGER:
        wanted = [o for o in brief["owed"] if o["kind"] == "ledger"]
        if not wanted:
            return "refused", None, "the brief asked for no ledger", by, rec
        wrong = owed_module.ledger_problems(rec, doc)
        return ("refused", None, "the ledger fails its form: " + "; ".join(_s(w, 100) for w in wrong[:3]), by, rec) if wrong else ("filed", "ledgers", "", by, rec)
    wrong = progress.problems(rec) if schema == progress.PROGRESS else records.problems(rec)
    if wrong:
        return "refused", None, "the record fails its checks: " + "; ".join(_s(w, 100) for w in wrong[:3]), by, rec
    why = _item_problem(rec, brief, doc, reg)
    if why:
        return "refused", None, why, by, rec
    folder = FOLDERS[schema]
    if schema == records.DECISION:
        _, said = authority.verdict(rec, loaded, live, reg)
        entry = said["entry"]
        count = (f"it counts under {_s(entry['id'], 60)} at level {_s(said['level'], 60)}" if entry is not None else "it counts") if said["counts"] \
            else f"it does not count: {_s(said['reason'].replace('`', chr(39)), 160)}"
        extra = ""
        if isinstance(rec.get("as_role"), str) and rec["as_role"] != brief["role"]:
            extra = f"; its `as_role` is not the role of the brief ({_s(brief['role'], 60)})"
        return "filed", folder, count + extra, by, rec
    return "filed", folder, "", by, rec


# ---------------------------------------------------------------------------------------------------------- the take-back

def _still(case, loop, step, doc, covered):
    """[{what, count, items}] still owed for the step, the case as it stands less what a dry run says would be filed (`covered`: {what: set of ids})."""
    rows = []
    for row in owed_module.owed(case, loop, step, doc):
        if row.get("delegable"):
            continue
        gone = covered.get(row["what"], set())
        ids = [i["id"] for i in row["items"] if i["id"] not in gone and not (row["what"] == owed_module.LEDGER and "ledger" in gone)]
        if ids:
            rows.append({"what": row["what"], "count": row["count"] - (len(row["items"]) - len(ids)), "items": ids})
    return rows


def take(case, loop, want, folder, made_at, dry=False, launch=None):
    """Returns (data or None, notes): `data` is the hub-back/1 record with `lines` (the page) and `still_owed`. Raises CaseError."""
    if not is_time(made_at):
        raise CaseError("--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock", 2)
    step, why = brief_module.stand(case, loop, want)
    if step is None:
        return None, [why]
    doc = brief_module.document_of(case, step)
    if doc is None:
        return None, [f"step {step.id} has made no document yet: nothing is owed to a doer"]
    owed_now = [r for r in owed_module.owed(case, loop, step, doc) if r["what"] in (owed_module.OUTCOMES, owed_module.LEDGER, owed_module.DECISIONS)]
    found = brief_module.briefs(case, step.id)
    if not found:
        if not owed_now:
            return None, [f"nothing is owed at step {step.id} and no brief was written: nothing is taken back"]
        raise CaseError(f"no brief was written for step {step.id}: write one first with `hub doer brief CASE --made-at TIME`", 1)
    source = Path(folder)
    if source.is_symlink() or not source.is_dir():
        raise CaseError(f"{safe_id(source.name)} is not a folder (a link is never followed)", 2)
    name, brief = found[-1]
    stamped = brief_module.stamp(step.id, made_at)
    for taken in (case.root / KEPT / stamped, case.root / FOLDER / f"{stamped}.json"):
        if os.path.lexists(taken):
            raise CaseError(f"a take-back for step {step.id} at that time exists: nothing is written over it", 1)
    reg = registry_module.default()
    loaded, live = authority.case_inputs(case, reg)
    rows, notes = scan(source)
    results, writes, total, seen = [], [], 0, set()
    for shown_as, parts, path, reason in rows:
        item = {"name": shown_as, "sha256": None, "done": "set aside", "why": reason, "by": None}
        if path is not None:
            try:
                raw = path.read_bytes()
            except OSError:
                raw, item["why"] = None, "cannot be read"
            else:
                total += len(raw)
                item["sha256"] = sha256_bytes(raw)
                if total > case_module.MAX_TOTAL:
                    item["why"], raw = f"is past the {case_module.MAX_TOTAL} bytes a take-back may hold", None
            if raw is not None:
                done, folder_, said, by, rec = _check(raw, brief, doc, case, loaded, live, reg)
                if done == "filed":
                    relative = f"records/{folder_}/{parts[-1]}"
                    if relative in seen or os.path.lexists(case.root / relative):
                        done, said = "refused", f"{relative.rsplit('/', 1)[0]} already holds a file of that name: nothing is written over it"
                    else:
                        seen.add(relative)
                        writes.append((relative, raw))
                if done == "kept":
                    writes.append((f"{KEPT}/{stamped}/" + "/".join(parts), raw))
                item.update(done=done, why=said, by=by)
                item["_rec"], item["_folder"] = rec, folder_
        results.append(item)
    covered = {}
    for item in results:
        rec = item.get("_rec")
        if item["done"] != "filed" or rec is None:
            continue
        if rec["schema"] == records.OUTCOME:
            covered.setdefault(owed_module.OUTCOMES, set()).add(rec["item"]["id"])
        elif rec["schema"] == LEDGER:
            covered.setdefault(owed_module.LEDGER, set()).add("ledger")
        elif rec["schema"] == records.DECISION and "does not count" not in item["why"]:
            covered.setdefault(owed_module.DECISIONS, set()).add(rec["about"]["item"])
    told = []
    if not dry:
        for relative, raw in writes:
            target = case.root / relative
            os.makedirs(target.parent, exist_ok=True)
            with open(target, "xb") as handle:
                handle.write(raw)
        from .. import casecli
        decided = [relative for relative, _ in writes if relative.startswith("records/decisions/")]
        told = casecli.tell_now(case, decided) if decided else []
    clean = [{k: item[k] for k in FILE_KEYS} for item in results]
    still = _still(case, loop, step, doc, {} if not dry else covered)
    record = {"schema": BACK, "id": "bak-" + sha256([case.id, step.id, brief["id"], made_at, [[f["name"], f["sha256"], f["done"]] for f in clean]])[:12],
              "case": case.id, "step": step.id, "brief": brief["id"], "made_at": made_at, "files": clean, "still_owed": still}
    if launch is not None:                                       # taken from the back/ folder of a launch (docs/executor.md, section 9)
        record["launch"] = launch
    if not dry:
        target = case.root / FOLDER / f"{stamped}.json"
        os.makedirs(target.parent, exist_ok=True)
        with open(target, "xb") as handle:
            handle.write(dumps(record).encode("utf-8"))
        case_module.write_index(case)
    follow = loop.following(step.id)
    other = [r for r in owed_module.next_answer(case, loop)["owed"] if not r.get("delegable") and r["what"] not in (owed_module.OUTCOMES, owed_module.LEDGER, owed_module.DECISIONS)]
    record_with = {**record, "lines": _lines(record, results, stamped, still, other, follow, dry), "notices": told, "dry_run": dry}
    return record_with, notes


def _lines(record, results, stamped, still, other, follow, dry):
    lines = [f"take-back for {record['step']}, brief {record['brief']}" + (" (a dry run: nothing was written)" if dry else "")]
    for item in results:
        by = f"  (by {item['by']})" if item["by"] else ""
        if item["done"] == "filed":
            lines.append(f"  {item['name']}  filed as {WORDS[item['_folder']]} in records/{item['_folder']}" + (f"; {item['why']}" if item["why"] else "") + by)
        elif item["done"] == "refused":
            lines.append(f"  {item['name']}  refused: {item['why']}" + by)
        elif item["done"] == "kept":
            lines.append(f"  {item['name']}  handed in and not on a form: kept in {KEPT}/{stamped}, for a person to place")
        else:
            lines.append(f"  {item['name']}  set aside: {item['why']}")
    if not results:
        lines.append("  the folder holds nothing")
    if still:
        for row in still:
            lines.append(f"still owed for {record['step']}: {row['what']}: {row['count']} item(s): " + ", ".join(row["items"][:10]) + (" ..." if len(row["items"]) > 10 else ""))
    else:
        lines.append(f"nothing is still owed for {record['step']}")
    if still or other:
        lines.append("the loop cannot go on yet" + (": " + ", ".join(r["what"] for r in other) + " owed" if other and not still else ""))
    elif not follow:
        lines.append("the loop is done")
    else:
        lines.append("the loop can go on: " + ("run " + follow[0] if len(follow) == 1 else "choose " + ", ".join(follow)))
    return lines

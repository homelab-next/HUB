"""The case: a named folder of documents, records, inputs and run records (docs/slice-2.md, section 2).

    <store>/cases/<id>/   case.toml (hub-case/1), loop.toml, documents/, records/<kind>/, inputs/, catalogues/, runs/, index.json (hub-index/1)

Everything read from a case is hostile data: a name is one plain token, no path leaves the case folder (no `..`, no absolute path, no
link is followed), a file is read up to a size limit, and an unreadable file is counted and named, never a traceback. Nothing here reads a
clock: a time comes from the caller. Nothing here acts on a system; it copies files in and writes records.
"""

import json
import os
import re
import tomllib
from pathlib import Path

from . import loop as loop_module, phasedoc, registry as registry_module
from .canon import plain, sha256_bytes
from .text import is_one_line, is_time, safe_id  # noqa: F401

CASE, INDEX, RUN = "hub-case/1", "hub-index/1", "hub-run/1"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+-]{0,99}")
DOCUMENT = re.compile(r"([A-Z0-9]{2,16})_([0-9]{8}T[0-9]{6}Z)\.md")
# every key each schema holds (docs/contract.md says each one; a test holds the two together)
CASE_KEYS = ("schema", "id", "name", "opened_at", "part17_revision", "part17_patch", "loop")
RUN_KEYS = ("schema", "case", "seq", "step", "phase", "made_at", "command", "exit", "asked", "inputs", "outputs", "modules", "doer", "owed", "owed_anyway",
            "notes", "problem")
INDEX_KEYS = ("schema", "case", "files", "cut")
RECORD_FOLDERS = ("outcomes", "issues", "decisions", "proposals", "notices", "ledgers", "authority", "progress")
ADD_KINDS = {"inputs": "inputs", "catalogues": "catalogues", **{k: f"records/{k}" for k in RECORD_FOLDERS}, "proofs": "records/proofs"}   # proofs: part 19, made on first use
FOLDERS = ("documents", "inputs", "catalogues", "runs", *(f"records/{k}" for k in RECORD_FOLDERS), "records/orient")
MAX_FILE, MAX_FILES, MAX_TOTAL, MAX_DEPTH = 16 * 2 ** 20, 1000, 64 * 2 ** 20, 6
MAX_SMALL = 200_000                                  # the most a case.toml, a run record or a record read from the case holds
INDEX_CAP = 5000


class CaseError(Exception):
    """The case cannot be used: the caller says exit 2 (unreadable) or 1 (refused)."""

    def __init__(self, message, code=2, problems=()):
        super().__init__(message)
        self.code, self.problems = code, list(problems)


def valid_name(name):
    return isinstance(name, str) and bool(NAME.fullmatch(name)) and ".." not in name


def compact(made_at):
    """`2026-12-10T09:00:00Z` as `20261210T090000Z`."""
    return made_at.replace("-", "").replace(":", "")


def _toml_text(value):
    return json.dumps(value, ensure_ascii=True)


def read_small(path):
    """(the parsed TOML or JSON table, None) of a small file in a case, or (None, why). Never raises."""
    try:
        if path.is_symlink() or not path.is_file():
            return None, "is not a plain file"
        if path.stat().st_size > MAX_SMALL:
            return None, "is too large to read"
        text = path.read_bytes().decode("utf-8")
        if "\x00" in text:
            return None, "is not text"
        if phasedoc.depth_of(text) > phasedoc.MAX_DEPTH:
            return None, "is nested too deeply"
        value = phasedoc.loads(text) if path.suffix == ".json" else tomllib.loads(text)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        return None, "cannot be read"
    return (plain(value), None) if isinstance(value, dict) else (None, "is not a table")


class Case:
    """An opened case: its folder, its id, its loop. `Case.open(path)` raises CaseError for a folder that is no case."""

    def __init__(self, root, meta):
        self.root, self.meta = root, meta
        self.id = meta["id"]

    @classmethod
    def open(cls, path):
        root = Path(path)
        if root.is_symlink() or not root.is_dir():
            raise CaseError("the case is not a folder")
        meta, why = read_small(root / "case.toml")
        if meta is None:
            raise CaseError(f"the case has no usable case.toml: it {why}")
        problems = meta_problems(meta)
        if problems:
            raise CaseError("case.toml cannot be used", problems=problems)
        return cls(root, meta)

    def path(self, relative):
        return self.root / relative

    def loop(self):
        """The loop of the case: read from the copy kept in the case; its hash must be the one case.toml names."""
        path = self.root / "loop.toml"
        try:
            found = loop_module.read(path)
        except loop_module.LoopError as error:
            raise CaseError("the loop of the case cannot be used", 1, error.problems)
        if found.hash != self.meta["loop"]["hash"]:
            raise CaseError("the loop file is not the one the case was opened with: its hash differs from case.toml", 1)
        return found

    # ---- what is in it ----------------------------------------------------------------------------------------------------
    def plain_files(self, relative):
        """The regular files of a folder of the case, sorted by name, links and hidden names left out: [(name, Path)]."""
        folder = self.root / relative
        if folder.is_symlink() or not folder.is_dir():
            return []
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            return []
        return [(n, folder / n) for n in names if not n.startswith(".") and (folder / n).is_file() and not (folder / n).is_symlink()]

    def has_files(self, relative):
        """Whether a folder holds any regular file anywhere under it (links are not entered)."""
        folder = self.root / relative
        if folder.is_symlink() or not folder.is_dir():
            return False
        for here, dirs, names in os.walk(folder):
            dirs[:] = [d for d in dirs if not d.startswith(".") and not (Path(here) / d).is_symlink()]
            if any(not n.startswith(".") and (Path(here) / n).is_file() and not (Path(here) / n).is_symlink() for n in names):
                return True
        return False

    def documents(self):
        """([Doc], [damaged names]): the phase documents in documents/, oldest first by made_at then name. A file there that is no usable
        document is named in `damaged` and nothing else is done with it."""
        found, damaged = [], []
        for name, path in self.plain_files("documents"):
            made = DOCUMENT.fullmatch(name)
            if not made:
                if not re.search(r"\.answer-[A-Za-z0-9._-]+\.json", name):
                    damaged.append(name)
                continue
            try:
                data, _ = phasedoc.parse(path)
            except Exception:
                data = None
            module = registry_module.default().find(made.group(1).lower())
            if data is None or module is None or registry_module.default().find(data.get("library")) is not module \
                    or data.get("sha256") != phasedoc.data_hash(data):
                damaged.append(name)
                continue
            found.append(Doc(name, module["token"], data, path))
        return sorted(found, key=lambda d: (d.made_at, d.name)), sorted(damaged)

    def runs(self):
        """([run record], [damaged names]) in order of `seq`."""
        found, damaged = [], []
        for name, path in self.plain_files("runs"):
            record, _ = read_small(path)
            if not (name.endswith(".json") and record and record.get("schema") == RUN and isinstance(record.get("seq"), int)):
                damaged.append(name)
                continue
            record["_file"] = name
            found.append(record)
        return sorted(found, key=lambda r: (r["seq"], r["_file"])), sorted(damaged)


class Doc:
    def __init__(self, name, token, data, path):
        self.name, self.token, self.data, self.path = name, token, data, path
        self.made_at = data.get("made_at") if is_time(data.get("made_at")) else ""
        self.sha256 = data["sha256"]


def meta_problems(meta):
    found = []
    if meta.get("schema") != CASE:
        found.append(f"schema is {CASE}")
    if not (isinstance(meta.get("id"), str) and NAME.fullmatch(meta["id"])):
        found.append("id is one plain token")
    if not (isinstance(meta.get("name"), str) and is_one_line(meta["name"])):
        found.append("name is one line")
    if not is_time(meta.get("opened_at")):
        found.append("opened_at is a real UTC time")
    loop = meta.get("loop")
    if not (isinstance(loop, dict) and isinstance(loop.get("id"), str) and is_one_line(loop["id"]) and isinstance(loop.get("hash"), str)
            and re.fullmatch(r"[0-9a-f]{64}", loop["hash"])):
        found.append("loop is {id, hash}")
    for key in ("part17_revision", "part17_patch"):
        if not isinstance(meta.get(key), int) or isinstance(meta.get(key), bool):
            found.append(f"{key} is a whole number")
    return found


# ------------------------------------------------------------------------------------------------------------ new

def new(store, ident, loop_file, name, opened_at, dry=False):
    """Make `<store>/cases/<ident>/`. Refuses an id that exists. Returns the case folder."""
    if not (isinstance(ident, str) and NAME.fullmatch(ident)):
        raise CaseError("the id is one plain token (letters, digits, `.`, `_`, `-`; at most 100)", 2)
    if not is_time(opened_at):
        raise CaseError("--opened-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock", 2)
    name = ident if name is None else name
    if not is_one_line(name, 200):
        raise CaseError("--name is one line of at most 200 characters", 2)
    source = Path(loop_file)
    if source.is_symlink() or not source.is_file():
        raise CaseError(f"there is no loop file {safe_id(source.name)}", 2)
    try:
        found = loop_module.read(source)
        raw = source.read_bytes()
    except loop_module.LoopError as error:
        raise CaseError("the loop file is refused", 1, error.problems)
    except OSError:
        raise CaseError(f"the loop file {safe_id(source.name)} cannot be read", 2)
    store = Path(store)
    if not store.is_dir():
        raise CaseError("there is no store folder", 2)
    root = store / "cases" / ident
    if os.path.lexists(root):
        raise CaseError(f"the case {ident} exists: nothing is written over it", 1)
    if dry:
        return root
    os.makedirs(root)
    for folder in FOLDERS:
        os.makedirs(root / folder)
    with open(root / "loop.toml", "xb") as handle:
        handle.write(raw)
    text = "\n".join([f'schema = "{CASE}"', f"id = {_toml_text(ident)}", f"name = {_toml_text(name)}", f"opened_at = {_toml_text(opened_at)}",
                      f"part17_revision = {phasedoc.REVISION}", f"part17_patch = {phasedoc.PATCH}", "", "[loop]",
                      f"id = {_toml_text(found.id)}", f"hash = {_toml_text(found.hash)}", ""])
    with open(root / "case.toml", "xb") as handle:
        handle.write(text.encode("utf-8"))
    return root


# ------------------------------------------------------------------------------------------------------------ add

def _plan(source, name):
    """The files a copy would make: [(relative path under the destination, source Path, size)], after every check. Raises CaseError."""
    if source.is_symlink():
        raise CaseError(f"{safe_id(source.name)} is a link: a link is never followed", 1)
    if not valid_name(name):
        raise CaseError(f"the name {safe_id(source.name)} is not one plain token (letters, digits, `.`, `_`, `@`, `+`, `-`)", 1)
    rows, total = [], 0
    if source.is_file():
        rows.append((name, source, source.stat().st_size))
    elif source.is_dir():
        stack = [(source, name, 1)]
        while stack:
            here, prefix, depth = stack.pop()
            if depth > MAX_DEPTH:
                raise CaseError(f"{safe_id(source.name)} is nested more than {MAX_DEPTH} levels", 1)
            for entry in sorted(os.listdir(here)):
                full = here / entry
                if entry.startswith(".") or entry == "__pycache__":
                    continue
                if full.is_symlink():
                    raise CaseError(f"{safe_id(entry)} in {safe_id(source.name)} is a link: a link is never followed", 1)
                if not valid_name(entry):
                    raise CaseError(f"the name {safe_id(entry)} in {safe_id(source.name)} is not one plain token", 1)
                if full.is_dir():
                    stack.append((full, f"{prefix}/{entry}", depth + 1))
                elif full.is_file():
                    rows.append((f"{prefix}/{entry}", full, full.stat().st_size))
                else:
                    raise CaseError(f"{safe_id(entry)} is neither a file nor a folder", 1)
                if len(rows) > MAX_FILES:
                    raise CaseError(f"{safe_id(source.name)} holds more than {MAX_FILES} files", 1)
    else:
        raise CaseError(f"there is no file or folder {safe_id(source.name)}", 2)
    for relative, path, size in rows:
        total += size
        if size > MAX_FILE:
            raise CaseError(f"{safe_id(path.name)} is larger than {MAX_FILE} bytes", 1)
    if total > MAX_TOTAL:
        raise CaseError(f"{safe_id(source.name)} is larger than {MAX_TOTAL} bytes in all", 1)
    return rows


def _checked(kind, rows):
    """The form problems of the records a copy would add, where a checker exists: [(file name, problem)]."""
    from . import records
    wrong = []
    if kind in ("outcomes", "issues", "decisions", "proposals"):
        schema = {"outcomes": records.OUTCOME, "issues": records.ISSUE, "decisions": records.DECISION, "proposals": records.PROPOSAL}[kind]
        for relative, path, _ in rows:
            record, notes = records.read(path)
            if record is None:
                wrong.append((relative, notes[0] if notes else "the file holds no readable record"))
                continue
            if record.get("schema") != schema:
                wrong.append((relative, f"the schema is not {schema}"))
                continue
            for problem in records.problems(record)[:3]:
                wrong.append((relative, problem))
    elif kind == "authority":                                  # revision 6: the list of authorized actions and the level in force
        for relative, path, _ in rows:
            record, notes = records.read(path)
            if record is None:
                wrong.append((relative, notes[0] if notes else "the file holds no readable record"))
            elif record.get("schema") not in (records.ACTIONS, records.LEVEL):
                wrong.append((relative, f"the schema is not {records.ACTIONS} or {records.LEVEL}"))
            else:
                wrong += [(relative, problem) for problem in records.problems(record)[:3]]
    elif kind == "proofs":                                     # part 19: a proof made elsewhere is checked for form only; nothing is verified
        from .executor import records as executor_records
        for relative, path, _ in rows:
            record, notes = records.read(path)
            if record is None:
                wrong.append((relative, notes[0] if notes else "the file holds no readable record"))
            elif record.get("schema") != executor_records.PROOF:
                wrong.append((relative, f"the schema is not {executor_records.PROOF}"))
            else:
                wrong += [(relative, problem) for problem in executor_records.problems(record)[:3]]
    elif kind == "progress":                                   # phase-progress/1: the form is checked by the hub's own module, not the spine
        from . import progress
        for relative, path, _ in rows:
            record, notes = records.read(path)
            if record is None:
                wrong.append((relative, notes[0] if notes else "the file holds no readable record"))
            else:
                wrong += [(relative, problem) for problem in progress.problems(record)[:3]]
    elif kind == "catalogues":
        from . import inputs
        for relative, path, _ in rows:
            found = inputs.read_file(path)
            if found.kind != "catalogue":
                wrong.append((relative, "the file is not a library-catalogue/1 snapshot"))
    return wrong


def add(case, kind, files, dry=False):
    """Copy files or folders into the case, checked first where a checker exists; never over a file that is there. All or nothing for the
    checks; returns [relative path of each top-level thing added]."""
    if kind not in ADD_KINDS:
        raise CaseError("the kind is one of: " + ", ".join(sorted(ADD_KINDS)), 2)
    if not files:
        raise CaseError("name at least one file or folder", 2)
    planned, seen = [], set()
    for given in files:
        source = Path(given)
        if not os.path.lexists(source):
            raise CaseError(f"there is no file or folder {safe_id(source.name)}", 2)
        name = source.name
        rows = _plan(source, name)
        if name in seen:
            raise CaseError(f"{safe_id(name)} is named twice", 1)
        seen.add(name)
        if os.path.lexists(case.root / ADD_KINDS[kind] / name):
            raise CaseError(f"{safe_id(name)} is already in {ADD_KINDS[kind]}: nothing is written over it", 1)
        planned.append((name, rows))
    wrong = _checked(kind, [row for _, rows in planned for row in rows])
    if wrong:
        raise CaseError("the files fail their checks: nothing was added", 1, [f"{safe_id(n)}: {p}" for n, p in wrong])
    made = [f"{ADD_KINDS[kind]}/{name}" for name, _ in planned]
    if dry:
        return made
    for name, rows in planned:
        for relative, path, _ in rows:
            target = case.root / ADD_KINDS[kind] / relative
            os.makedirs(target.parent, exist_ok=True)
            with open(target, "xb") as handle:
                handle.write(path.read_bytes())
    return made


# ------------------------------------------------------------------------------------------------------------ index

def file_hash(path):
    from . import inputs
    found = inputs.read_file(path)
    return found.sha256 or sha256_bytes(path.read_bytes())


def kind_of(relative):
    parts = relative.split("/")
    if relative in ("case.toml", "loop.toml", "index.json"):
        return {"case.toml": "case", "loop.toml": "loop", "index.json": "index"}[relative]
    if parts[0] == "documents":
        return "answer" if relative.endswith(".json") else "document"
    if parts[0] == "records" and len(parts) > 2:
        return "proof" if parts[1] == "proofs" else "record:" + parts[1]
    if parts[0] == "exec" and len(parts) > 2:
        return {"requests": "exec-request", "claims": "exec-claim", "runs": "exec", "answers": "exec-answer", "verified": "exec-verify", "out": "exec-out", "events": "exec-event"}.get(parts[1], "other")
    return {"inputs": "input", "catalogues": "catalogue", "runs": "run", "briefs": "brief", "backs": "back"}.get(parts[0], "other")


def index_data(case):
    """The derived index (hub-index/1): every file, its kind, its hash (the reader's own, 17.4) and the run that made it. Sorted."""
    made = {}
    for run in case.runs()[0]:
        for out in run.get("outputs", []) if isinstance(run.get("outputs"), list) else []:
            if isinstance(out, dict) and isinstance(out.get("path"), str):
                made[out["path"]] = run["seq"]
    rows, cut = [], False
    for here, dirs, names in os.walk(case.root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (Path(here) / d).is_symlink())
        for name in sorted(names):
            full = Path(here) / name
            relative = full.relative_to(case.root).as_posix()
            if name.startswith(".") or relative == "index.json" or full.is_symlink() or not full.is_file():
                continue
            if len(rows) >= INDEX_CAP:
                cut = True
                continue
            try:
                digest = file_hash(full)
            except OSError:
                digest = None
            row = {"path": relative, "kind": kind_of(relative), "sha256": digest}
            if relative in made:
                row["run"] = made[relative]
            rows.append(row)
    rows.sort(key=lambda r: r["path"])
    return {"schema": INDEX, "case": case.id, "files": rows, "cut": cut}


def write_index(case):
    """Rebuild index.json (the one file this replaces: it is derived and deleting it loses nothing)."""
    from .canon import dumps
    data = index_data(case)
    tmp_name = case.root / ".index.json.new"
    with open(tmp_name, "wb") as handle:
        handle.write(dumps(data).encode("utf-8"))
    os.replace(tmp_name, case.root / "index.json")
    return data


def hash_of(path):
    """The (kind, sha256) of an input of a step as the run record names it: a folder is its whole tree (17.4)."""
    from . import inputs
    found = inputs.read_input(path)
    return found.kind, found.sha256, [list(pair) for pair in found.files] if found.kind == "folder" else None


def authority_notes(kind, files):
    """[note] for the files of `hub case add CASE authority`: what a list or a level record keeps and nobody reads, and a list no person issued."""
    from . import records
    found = []
    for given in files if kind == "authority" else []:
        record, _ = records.read(Path(given))
        if record is None:
            continue
        found += [f"{safe_id(Path(given).name)}: {note}" for note in records.notes(record)]
        if record.get("schema") == records.ACTIONS and not (isinstance(record.get("issued_by"), str) and records.PERSON.fullmatch(record["issued_by"])):
            found.append(f"{safe_id(Path(given).name)}: the list was not issued by a person: it counts for nothing")
    return found

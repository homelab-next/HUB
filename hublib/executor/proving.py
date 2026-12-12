"""Asking the verifier (docs/part-19.md, sections 3.4, 4.3 and 5): the three files of one question, the call, what the call comes to, and the check that
the table, the register and the verifier's program cannot be changed by the account that runs the hub.

This module starts nothing itself: it calls `adapters.py`, the one module that starts a process. It reads no clock. What the verifier prints is hostile
data: only `holds` with `ok: true` and exit 0 counts, everything else is `does not hold` with the reason in one line.
"""

import os
import shutil
import tempfile
from pathlib import Path

from .. import case as case_module, records as spine
from ..canon import sha256_bytes
from ..text import safe_id, shown
from . import adapters as adapters_module, made, records as xr, store

OWNER_ONLY = "owner-only"
CHANGEABLE = "the table, the register or the verifier can be changed by the account running the hub: a real adapter is not run"


def _owned(path):
    """Whether this account owns `path` (so it can chmod it, whatever the mode says). A path that is not there is not owned."""
    try:
        return os.stat(path).st_uid == os.geteuid()
    except OSError:
        return False


def can_write(path):
    """Whether this account could change the file or the folder it is in: it can write there (os.access), or it OWNS the file or the folder (an owner can chmod it back,
    so a read-only mode proves nothing), or it is uid 0 (which can change any file). Called for the file and for every folder above it. This account, now: an
    administrator's account, another machine that mounts the folder and a change of ownership a minute later are not seen. The one seam a test patches, so that a table
    it wrote itself passes."""
    if path is None:
        return False
    if os.geteuid() == 0:
        return True
    target = os.path.abspath(path)
    folder = os.path.dirname(target)
    return bool(os.access(target, os.W_OK) or os.access(folder, os.W_OK) or _owned(target) or _owned(folder))


def program_of(verifier):
    """The file the first word of the verifier's command names (a bare word is looked up on PATH), or None where it cannot be found."""
    word = verifier.command[0]
    found = word if os.sep in word else shutil.which(word)
    return found if found and os.path.exists(found) else None


PACKAGE_FILES_CAP = 2000


def _package_files(folder):
    """The `.py` files and the folders of the package that starts at `folder` (every folder below it that has an `__init__.py`), at most PACKAGE_FILES_CAP names."""
    found = []
    for here, folders, files in os.walk(folder):
        folders[:] = sorted(d for d in folders if os.path.isfile(os.path.join(here, d, "__init__.py")))
        found += [here] + [os.path.join(here, f) for f in sorted(files) if f.endswith(".py")]
        if len(found) > PACKAGE_FILES_CAP:
            break
    return found[:PACKAGE_FILES_CAP]


def named_paths(verifier):
    """([every path the verifier's command names that it loads], None) or ([], why in one line). The program (first word) and the script (the first word after it that does
    not start with `-`) must be absolute paths: `python3` or `-m module` or `bin/x` is looked up or found where the hub happens to be, and is refused. Every later argument that is
    an absolute path to something that exists is named too. For a script, its folder and the folders and `.py` files of every package beside it or above it count, and of
    the folder above its folder (a `bin/` script that imports its sibling package)."""
    command = list(verifier.command)
    if not os.path.isabs(command[0]):
        return [], "the verifier's program is not an absolute path"
    paths = [command[0]]
    script = next((w for w in command[1:] if not w.startswith("-")), None)
    if script is not None and not os.path.isabs(script):
        return [], "the verifier's script is not an absolute path"
    for word in command[1:]:
        if os.path.isabs(word) and os.path.exists(word):
            paths.append(word)
    if script is not None and os.path.isfile(script):
        here = os.path.dirname(os.path.realpath(script))
        for folder in {here, os.path.dirname(here)}:
            try:
                names = sorted(os.listdir(folder))
            except OSError:
                continue
            paths += [os.path.join(folder, n) for n in names if n.endswith(".py")]
            for n in names:
                if os.path.isfile(os.path.join(folder, n, "__init__.py")):
                    paths += _package_files(os.path.join(folder, n))
        top = here
        while os.path.isfile(os.path.join(top, "__init__.py")) and os.path.dirname(top) != top:
            paths.append(top)
            top = os.path.dirname(top)
    return paths, None


def _ancestors(path):
    found, here = [], os.path.dirname(os.path.realpath(path))
    while True:
        found.append(here)
        if os.path.dirname(here) == here:
            return found
        here = os.path.dirname(here)


def verifier_problem(verifier):
    """None, or one line: the command is not made of absolute paths, or this account can write or owns a path it names or a folder above one."""
    paths, why = named_paths(verifier)
    if why:
        return why
    seen = set()
    for path in paths:
        for one in [path, *_ancestors(path)]:
            if one not in seen:
                seen.add(one)
                if can_write(one):
                    return "this account can change " + shown(os.path.basename(one) or one, 60)[0]
    return None


def changeable(table, register):
    """[what this account could change], one line each: the table, the register, and the verifier's program (every path its command names, and the folders above them). Empty where none can be."""
    found = []
    if table.source is None or can_write(table.source):
        found.append("the table of adapters")
    if register is None or register.source is None or can_write(register.source):
        found.append("the register of keys")
    verifier = table.verifier
    if verifier is None or verifier_problem(verifier):
        found.append("the verifier's program")
    return found


def standing(table, register):
    """(register word, refusal or None) for a table that lists a real adapter: `owner-only`, or why a real adapter is not run (E2r)."""
    verifier = table.verifier
    if verifier is None:
        return "no verifier", "no verifier is listed: a real adapter is not run"
    if register is None:
        return "no register", "no register of keys is found: a real adapter is not run"
    found = changeable(table, register)
    named = named_paths(verifier)[1]
    if named:
        return "not absolute", f"{named}: a real adapter is not run"
    if found:
        return CHANGEABLE, CHANGEABLE
    return OWNER_ONLY, None


def verify_parent(case):
    """The folder under which every verify call of the case makes its own fresh folder (outside the case's records)."""
    return store.store_root(case) / "work" / case.meta["id"] / "verify"


NAMES = ("statement", "signature", "public")


def lay_out(parent, statement, signature, public):
    """Make a FRESH folder (`tempfile.mkdtemp`, mode 0700) under `parent` and write the three files of ONE call into it (0600). Returns the folder; the caller removes it."""
    os.makedirs(parent, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="ask-", dir=parent))
    os.chmod(folder, 0o700)
    for name, raw in zip(NAMES, (statement, signature, public)):
        fd = os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
    return folder


def read_back(folder):
    """({name: bytes read now}, whether the folder holds exactly the three plain files): what is there after the call."""
    found, whole = {}, True
    try:
        whole = sorted(os.listdir(folder)) == sorted(NAMES)
    except OSError:
        return {n: b"" for n in NAMES}, False
    for name in NAMES:
        path = Path(folder) / name
        try:
            if path.is_symlink() or not path.is_file():
                raise OSError
            found[name] = path.read_bytes()
        except OSError:
            found[name], whole = b"", False
    return found, whole


def describe(verifier, cwd, places=()):
    """(the facts of the verifier's `describe`, the Called): `{usable, name, version, describe_sha256, schemes}`."""
    got, digest = adapters_module.describe(verifier, cwd, places)
    if not got.usable:
        return {"usable": False, "problem": got.problem}, got
    a = got.answer
    return {"usable": True, "name": a["name"], "version": a["version"], "describe_sha256": digest, "schemes": list(a["schemes"])}, got


def ask(verifier, parent, statement, signature, public, scheme, cwd, places=()):
    """ONE call of `verify` over the three files, laid out in a fresh folder under `parent` that is removed after the call. Returns {exit, state, note, statement_sha256,
    signature_sha256, public_sha256}: the hashes are of the bytes READ AFTER the call, and a byte that changed since the hub wrote them makes the answer `does not hold`.
    `state` is `holds` only for an answer that is whole, says `ok: true` and `holds`, exits 0 and left the three files as they were."""
    folder = lay_out(parent, statement, signature, public)
    try:
        called = adapters_module.verify(verifier, folder / "statement", folder / "signature", folder / "public", scheme, cwd, places)
        after, whole = read_back(folder)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    row = {"exit": called.exit if -1 <= called.exit <= 255 else -1, "state": "does not hold", "note": "", "statement_sha256": sha256_bytes(after["statement"]),
           "signature_sha256": sha256_bytes(after["signature"]), "public_sha256": sha256_bytes(after["public"])}
    if not whole or after != {"statement": statement, "signature": signature, "public": public}:
        row["note"] = "the files handed to the verifier were changed while it ran: it does not hold"
    elif not called.usable:
        row["note"] = shown(called.problem or "no usable answer", 200)[0]
    elif called.exit != 0:
        row["note"] = "the verifier exited with a failure code"
    elif called.answer["ok"] is True and called.answer["state"] == "holds":
        row["state"], row["note"] = "holds", shown(called.answer["note"], 200)[0]
    else:
        row["note"] = shown(called.answer["note"] or f"the verifier said {called.answer['state']}", 200)[0]
    return row


# ------------------------------------------------------------------------------------------------------------------ a run on a real adapter

class Learned:
    """What `hub exec run` learned by asking the verifier BEFORE the gate (docs/part-19.md, 4.3): handed to the gate as `proven` and `refusal`, and kept as
    `hub-verify/1` where the run goes on."""

    def __init__(self):
        self.proven, self.refusal, self.register, self.verifier, self.asked, self.not_asked = None, None, None, None, [], []
        self.keys_sha256, self.statements = None, {}


def learn(case, request, table, args, facts, cwd, places):
    """Read the register, check E2r, call the verifier's `describe` once and ask `verify` once for each proof the go may rest on. Never raises for a verifier that
    answers badly (that is `does not hold`)."""
    from . import keys as keys_module, proven as proven_module
    out = Learned()
    problem = None
    try:
        out.register = keys_module.read(getattr(args, "keys", None), getattr(args, "context", None))
    except keys_module.KeysError as error:
        problem = f"the register of keys is not whole ({error.problems[0]}): a real adapter is not run"
    word, refusal = standing(table, out.register)
    out.refusal = problem or refusal
    if out.refusal is None:
        facts_of, _ = describe(table.verifier, cwd, places)
        if not facts_of["usable"]:
            out.refusal = f"the verifier is not usable ({shown(facts_of['problem'] or 'its describe is not whole', 120)[0]}): a real adapter is not run"
        else:
            out.verifier = facts_of
    if out.refusal is not None:
        out.proven = {"rows": {}, "verifier": None, "keys": {}}
        return out
    out.keys_sha256 = out.register.sha256

    def ask_one(item):
        out.statements[item["proof"]] = item["statement"]
        return ask(table.verifier, verify_parent(case), item["statement"], item["signature"], item["public"], item["scheme"], cwd, places)
    out.proven, out.asked, out.not_asked = proven_module.build(facts, request, case, out.register, out.verifier, ask_one)
    return out


def verification(case, request, exe, at, learned):
    """The hub-verify/1 of an execution on a real adapter."""
    return {"schema": xr.VERIFY, "id": "vfy-" + exe[4:], "case": case.meta["id"], "made_at": at, "exec": exe, "request": {"id": request["id"], "sha256": request["sha256"]},
            "adapter_is": "real", "verifier": {k: learned.verifier[k] for k in ("name", "version", "describe_sha256")}, "keys_sha256": learned.keys_sha256,
            "register": OWNER_ONLY, "asked": learned.asked, "not_asked": learned.not_asked}


def rested_on(case, request, facts, answer, learned, at):
    """The proofs a go rested on, for the folder `go/` handed to a real adapter: [(name, bytes)] of the records the go named (the decisions that passed, the list and
    the proven level records where an entry decided), each proof that held and the statement it was a proof of. Byte for byte from the case and the verify folder."""
    from . import gate as gate_module
    passing = {d["sha256"] for d in answer["decisions"] if d["passes"] and d["by"].startswith("person:")}
    newest = sorted(((rec["made_at"], digest) for rec, digest in facts.decisions if digest in passing), reverse=True)
    wanted = {digest for _, digest in newest[:2 if gate_module.needs_two(request, facts) else 1]} if answer["passed_by"] == "a person" else set()
    if answer["passed_by"] == "an entry":
        wanted |= {answer["list"]["sha256"]} if answer["list"] else set()
        wanted |= {a["record"]["sha256"] for a in learned.asked if a["role"] == "level"}
    files, seen = [], set()
    for row in learned.asked:
        if row["state"] != "holds" or row["record"]["sha256"] not in wanted:
            continue
        for folder in ("records/decisions", "records/authority"):
            for name, path in case.plain_files(folder):
                value, _ = case_module.read_small(path)
                if isinstance(value, dict) and value.get("id") == row["record"]["id"] and spine.sha256_of(value) == row["record"]["sha256"] and ("r", row["record"]["id"]) not in seen:
                    seen.add(("r", row["record"]["id"]))
                    files.append((f"record-{safe_id(row['record']['id'])}.json", path.read_bytes()))
        for name, path in case.plain_files("records/proofs"):
            if name == f"{row['proof']}.json":
                files.append((f"proof-{row['proof']}.json", path.read_bytes()))
        statement = learned.statements.get(row["proof"])
        if statement is not None and sha256_bytes(statement) == row["statement_sha256"]:
            files.append((f"statement-{row['proof']}.txt", statement))
    return files

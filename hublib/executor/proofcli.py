"""`hub exec statement`, `hub exec proof`, `hub exec keys` and `hub exec proofs` (docs/part-19.md, sections 3.1 to 3.6): they print the statement a person signs,
file a proof made elsewhere, show the register of keys and list the proofs of a case. No hub command signs, and none writes the register. Filing a proof verifies
nothing, and says so. This module starts no process and reads no clock.
"""

import os

from .. import case as case_module, records as spine
from ..canon import dumps
from ..text import safe_id, is_one_line
from . import keys as keys_module, proof as proof_module, records as xr

NOT_CHECKED = "filing verifies nothing: the proof is checked only when a request is run on a real adapter"
SIGNATURE_CAP = 8192


def add_parsers(group, common, Parser):
    ask = Parser(add_help=False)
    ask.add_argument("--keys", metavar="FILE", help="the register of public keys: a TOML file outside every case (else hub/keys.toml in the overlay)")
    ask.add_argument("--context", help="the private overlay: its hub/keys.toml is the register of keys")
    statement = group.add_parser("statement", parents=[common, ask], help="print the statement a person signs for a record (and what the record says), built by the hub")
    statement.add_argument("case")
    statement.add_argument("record", metavar="RECORD-ID", help="the id of a decision, a list or a level record of the case")
    statement.add_argument("--key", required=True, metavar="KEY-ID", help="the id of the signer's key in the register")
    filing = group.add_parser("proof", parents=[common, ask], help="file a proof (a signature made elsewhere) beside its record: verifies nothing")
    filing.add_argument("case")
    filing.add_argument("record", metavar="RECORD-ID")
    filing.add_argument("--key", required=True, metavar="KEY-ID")
    filing.add_argument("--signature", required=True, metavar="FILE", help="a file holding the signature on ONE line")
    filing.add_argument("--made-at", required=True, help="the time the proof is filed, given by the caller (a stated claim)")
    group.add_parser("keys", parents=[common, ask], help="the register of public keys and whether this account could write it")
    listing = group.add_parser("proofs", parents=[common, ask], help="the proofs of a case and what each is about")
    listing.add_argument("case")


def _register(args):
    """The Register of the call, or a (code, message) when there is none or it is not whole."""
    try:
        found = keys_module.read(getattr(args, "keys", None), getattr(args, "context", None))
    except keys_module.KeysError as error:
        return None, error
    return found, None


def _record(case, ident):
    """(record, relative path) of the record of that id in `records/decisions` or `records/authority`. Raises case.CaseError."""
    found = []
    for folder in ("records/decisions", "records/authority"):
        for name, path in case.plain_files(folder):
            value, _ = case_module.read_small(path)
            if isinstance(value, dict) and value.get("id") == ident:
                found.append((value, f"{folder}/{name}"))
    if not found:
        raise case_module.CaseError(f"no record {safe_id(ident)} is in the decisions or the authority of this case", 1)
    if len(found) > 1:
        raise case_module.CaseError(f"more than one record is named {safe_id(ident)}: nothing is signed that is not one", 1)
    return found[0]


def _key_of(register, key_id, principal):
    """(the Key, None) or (None, why): the key must be in the register and be that person's."""
    if register is None:
        return None, "no register of keys is found (--keys FILE, or hub/keys.toml in the overlay): no proof can hold"
    key = register.find(key_id)
    if key is None:
        return None, f"the key {safe_id(key_id)} is not in the register"
    if key.principal != principal:
        return None, f"the key {safe_id(key_id)} is registered to another person than the one who made the record"
    return key, None


def writable(source):
    """Whether this account could write the file or the folder it is in (os.access: this account, now)."""
    if source is None:
        return None
    return bool(os.access(source, os.W_OK) or os.access(os.path.dirname(os.path.abspath(source)), os.W_OK))


def run(args, full, as_json, fail, done):
    try:
        return _run(args, full, as_json, fail, done)
    except case_module.CaseError as error:
        return fail(full, "rejected" if error.code == 1 else "bad-input", str(error), as_json, problems=error.problems)


def _run(args, full, as_json, fail, done):
    if full == "exec keys":
        register, error = _register(args)
        if error is not None:
            return fail(full, "bad-input", error.problems[0], as_json, problems=error.problems[1:])
        if register is None:
            return done(full, {"register": None, "keys": []}, "no register of keys is found: no proof can hold\n", as_json, incomplete=True)
        rows = [{**k.shown(), "in_use": not k.revoked} for k in register.keys]
        could = writable(register.source)
        lines = [f"register {safe_id(register.source.name)} sha256 {register.sha256}: {len(rows)} key(s)"]
        lines += [f"{r['id']}: {r['principal']}, scheme {r['scheme']}, public sha256 {r['public_sha256'][:12]}, {'in use' if r['in_use'] else 'revoked'}" for r in rows]
        lines.append("this account could write the register: " + ("yes: a real adapter is not run" if could else "no"))
        return done(full, {"register": {"sha256": register.sha256}, "keys": rows, "writable_by_this_account": could}, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)
    case = case_module.Case.open(args.case)
    if full == "exec proofs":
        rows = proofs_of(case)
        lines = [f"{len(rows)} proof(s) in this case; none is checked here"]
        for r in rows:
            lines.append(f"{r['file']}: " + (f"{r['id']} by {r['key']} about {r['about']['schema']} {safe_id(r['about']['id'])}: {r['record']}" if r["whole"] else f"not whole, listed, not used: {r['problem']}"))
        return done(full, {"proofs": rows, "checked": False}, "".join(f"{l}\n" for l in lines), as_json, incomplete=False)
    record, relative = _record(case, args.record)
    role, principal, why = proof_module.signable(record)
    if why:
        return fail(full, "bad-input", why, as_json, problems=[])
    register, error = _register(args)
    if error is not None:
        return fail(full, "bad-input", error.problems[0], as_json, problems=error.problems[1:])
    key, why = _key_of(register, args.key, principal)
    if key is None:
        return fail(full, "rejected" if register is not None else "bad-input", why, as_json, problems=[])
    if full == "exec statement":
        text = proof_module.statement(record, key.id)
        lines = ["the hub's own reading of the record (not signed: the hash is):", *[f"  {l}" for l in proof_module.reading(record)], "the statement (sign these bytes):", text.rstrip("\n")]
        notes = [f"the key {key.id} is revoked: a proof by it holds for nothing"] if key.revoked else []
        return done(full, {"record": relative, "statement": text, "reading": proof_module.reading(record), "key": key.id, "revoked": key.revoked},
                    "".join(f"{l}\n" for l in lines), as_json, notes=notes, incomplete=False)
    if not case_module.is_time(args.made_at):
        return fail(full, "bad-input", "--made-at is a real UTC time YYYY-MM-DDTHH:MM:SSZ, given by the caller: nothing here reads a clock", as_json)
    signature, why = _signature(args.signature)
    if signature is None:
        return fail(full, "bad-input", why, as_json)
    body = {"schema": xr.PROOF, "about": proof_module.ref(record), "principal": principal, "key": key.id, "scheme": key.scheme, "signature": signature, "made_at": args.made_at}
    digest = xr.proof_hash(body)
    made = {**body, "id": "prf-" + digest[:12], "sha256": digest}
    problems = xr.problems(made)
    if problems:
        return fail(full, "rejected", "the proof is not whole: " + problems[0], as_json)
    target = case.root / "records" / "proofs" / f"{made['id']}.json"
    os.makedirs(target.parent, exist_ok=True)
    try:
        with open(target, "xb") as handle:
            handle.write(dumps(made).encode("utf-8"))
    except FileExistsError:
        return fail(full, "rejected", f"records/proofs/{made['id']}.json exists: nothing is written over it", as_json)
    case_module.write_index(case)
    notes = [NOT_CHECKED] + ([f"the key {key.id} is revoked: this proof holds for nothing"] if key.revoked else [])
    return done(full, {"proof": made, "wrote": f"records/proofs/{made['id']}.json", "checked": False}, f"filed records/proofs/{made['id']}.json: {NOT_CHECKED}\n", as_json, notes=notes, incomplete=False)


def _signature(path):
    """(the signature as one line, None) or (None, why): a file of at most 8192 characters, one printable line (a final line feed is dropped)."""
    try:
        if os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path) > SIGNATURE_CAP + 16:
            return None, "--signature is a plain file holding the signature on one line"
        text = open(path, "rb").read().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None, "--signature is a plain file holding the signature on one line"
    text = text[:-1] if text.endswith("\n") else text
    if not text or len(text) > SIGNATURE_CAP or not is_one_line(text, SIGNATURE_CAP):
        return None, f"the signature is one printable line of 1 to {SIGNATURE_CAP} characters"
    return text, None


def proofs_of(case):
    """[{file, id, whole, problem, key, about, record}] for each file of `records/proofs/`, in name order: `record` says whether the record it names is in the
    case with the hash that was signed."""
    held = {}
    for folder in ("records/decisions", "records/authority"):
        for _, path in case.plain_files(folder):
            value, _ = case_module.read_small(path)
            if isinstance(value, dict) and isinstance(value.get("id"), str):
                held.setdefault((value.get("schema"), value["id"]), set()).add(spine.sha256_of(value))
    rows = []
    for name, path in case.plain_files("records/proofs"):
        value, _ = case_module.read_small(path)
        problems = xr.problems(value) if isinstance(value, dict) and value.get("schema") == xr.PROOF else ["it is not a hub-proof/1"]
        row = {"file": f"records/proofs/{safe_id(name)}", "whole": not problems, "problem": problems[0] if problems else None}
        if not problems:
            about = value["about"]
            shas = held.get((about["schema"], about["id"]))
            row.update(id=value["id"], key=value["key"], about=about, principal=value["principal"],
                       record="the record is not in the case" if shas is None else "the record is in the case with the hash signed" if about["sha256"] in shas
                       else "the record in the case has another hash")
        rows.append(row)
    return rows

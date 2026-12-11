"""Scenes for the gate on a REAL adapter (docs/part-19.md, 4.2): a case written as `gatecase` writes it, a register of keys, and proofs made by the STAND-IN rule of
`tests/exec/verifier_source.py` (a signature is a hash anyone can make; it proves nothing and no key, tool or network exists anywhere). `prove` asks the verifier
by calling `hublib.executor.proven.build` with a function that applies the stand-in rule in this process, so a scene is fast and the gate and the oracle read
the same table."""

import copy
import hashlib
import json
from pathlib import Path

from hublib import case as case_module, records as spine
from hublib.executor import gate, keys as keys_module, proof, proven
from tests.exec import gatecase as g, make

VERIFIER = {"name": "sig-check-stand-in", "version": "1.0", "describe_sha256": make.H2, "schemes": ["ssh-sig"]}
PUBLIC = {"KEY-0001": "public line of key one", "KEY-0002": "public line of key two", "KEY-0003": "public line of key three"}
PRINCIPAL = {"KEY-0001": "person:owner", "KEY-0002": "person:ann", "KEY-0003": "person:owner"}


def register_text(revoked=(), principals=None, only=None):
    rows = ['schema = "hub-keys/1"', ""]
    for ident in (only or sorted(PUBLIC)):
        who = (principals or {}).get(ident, PRINCIPAL[ident])
        rows += ["[[key]]", f'id = "{ident}"', f'principal = "{who}"', 'scheme = "ssh-sig"', f'public = "{PUBLIC[ident]}"', f"revoked = {'true' if ident in revoked else 'false'}", ""]
    return "\n".join(rows)


def register(**kw):
    return keys_module.parse(register_text(**kw).encode("utf-8"))


def sign(record, key_id="KEY-0001", case_id="demo", **over):
    """A whole hub-proof/1 about a record, by the stand-in rule."""
    statement = proof.statement(record, key_id, case_id)
    body = {"about": proof.ref(record), "principal": PRINCIPAL[key_id], "key": key_id, "signature": make.stand_in_signature(statement, PUBLIC[key_id])}
    body.update(over)
    return make.proof(**body)


def stand_in_ask(item):
    """The stand-in verifier's rule, in this process: the answer the verifier adapter would have printed."""
    good = item["scheme"] == "ssh-sig" and item["signature"].decode() == hashlib.sha256(item["statement"] + item["public"]).hexdigest()
    return {"exit": 0, "state": "holds" if good else "does not hold", "note": "", "statement_sha256": hashlib.sha256(item["statement"]).hexdigest(),
            "signature_sha256": hashlib.sha256(item["signature"]).hexdigest(), "public_sha256": hashlib.sha256(item["public"]).hexdigest()}


def prove(case, request, reg, verifier=VERIFIER):
    """(proven, asked, not_asked) as `hub exec run` would learn them, with the stand-in rule asked in this process."""
    return proven.build(gate.Facts(case), request, case, reg, verifier, stand_in_ask)


def person_action():
    """A passing action whose go is a PERSON's accept (gate `none`: one person is enough), and no list or level."""
    s = g.passing_action()
    s["decisions"] = [g.decision(ident="dec-p", by="person:owner", word="accept", at=g.DEC_AT)]
    s["list"], s["levels"] = None, []
    return s


def delegate_action():
    """The passing action of the gate tests: a delegate's go under a list and a level record, both made by a person."""
    return g.passing_action()


def put_proof(root, record, key_id="KEY-0001", **over):
    made = sign(record, key_id, **over)
    path = Path(root) / "records" / "proofs" / f"{made['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(made, sort_keys=True, indent=1), encoding="utf-8")
    return made, path


def read(root, relative):
    return json.loads((Path(root) / relative).read_text(encoding="utf-8"))


def sign_all(root, authority=True, decisions=True, key_id="KEY-0001"):
    """A proof by `key_id` for every record of the folders named that a person made."""
    made = []
    for folder, wanted in (("records/decisions", decisions), ("records/authority", authority)):
        for path in sorted((Path(root) / folder).glob("*.json")) if wanted else []:
            record = json.loads(path.read_text(encoding="utf-8"))
            if proof.signable(record)[2] is None:
                made.append(put_proof(root, record, key_id)[0])
    return made

"""Which records of a case a go may rest on, which proofs are filed about them, and what the verifier's answers come to (docs/part-19.md, 4.2 and 4.3).

PURE: it starts no process and reads no clock. The verifier is a function the caller hands in (`ask`), so that `run.py` can hand one that calls the verifier
adapter, and a replay can hand one that gives back the answers kept in `hub-verify/1`. The statement is built here, by the hub, from the record in the
case; the public line comes from the register; nothing of either is taken from a proof.
"""

from .. import case as case_module, records as spine
from ..text import shown
from . import proof as proof_module, records as xr, store

REVIEWS_CAP = 50
WHY_OF = {"the key is not in the register": "the key is not in the register", "the key is revoked": "the key is revoked",
          "the key is registered to another person": "the key is registered to another person", "the scheme is not the key's": "the scheme is not the key's",
          "the verifier does not declare the scheme": "the verifier does not declare the scheme", "the proof names another hash of the record": "the proof names another hash of the record"}


def candidates(facts, request):
    """[(record, sha256, role)]: the person decisions about this request (not stale), the list in force, the person-set level records, and the person's reviews of executions."""
    found, reviews = [], 0
    for record, digest in facts.decisions:
        if not spine.PERSON.fullmatch(record["by"]):
            continue
        item = record["about"].get("item")
        if item == request["id"] and record["about"].get("item_sha256") == request["sha256"]:
            found.append((record, digest, "decision"))
        elif isinstance(item, str) and xr.EXE.fullmatch(item) and reviews < REVIEWS_CAP:
            reviews += 1
            found.append((record, digest, "decision"))
    if facts.list_in_force is not None:
        found.append((facts.list_in_force.value, facts.list_in_force.sha256, "list"))
    found += [(f.value, f.sha256, "level") for f in facts.levels]
    return found


def read_proofs(case):
    """[hub-proof/1 records] of `records/proofs/`, in name order; one that is not whole is left out (it is listed by `hub exec proofs`, never used)."""
    found = []
    for name, path in case.plain_files("records/proofs"):
        value, _ = case_module.read_small(path)
        if isinstance(value, dict) and value.get("schema") == xr.PROOF and not xr.problems(value):
            found.append(value)
    return found


def _ref(record, digest):
    return {"schema": record["schema"], "id": record["id"], "sha256": digest}


def plan(cands, proofs, register, schemes, case_id):
    """(asks, not_asked): for every proof about a candidate (same schema and id), either a row `not_asked` with its reason, or an ask to put to the verifier."""
    asks, set_aside = [], []
    for record, digest, role in sorted(cands, key=lambda c: (c[0]["id"], c[1])):
        maker = proof_module.maker_of(record)[0]
        for proof in sorted((p for p in proofs if p["about"]["schema"] == record["schema"] and p["about"]["id"] == record["id"]), key=lambda p: p["id"]):
            ref, why = _ref(record, digest), None
            key = register.find(proof["key"]) if register is not None else None
            if proof["about"]["sha256"] != digest:
                why = "the proof names another hash of the record"
            elif key is None:
                why = "the key is not in the register"
            elif key.revoked:
                why = "the key is revoked"
            elif not (key.principal == proof["principal"] == maker):
                why = "the key is registered to another person"
            elif key.scheme != proof["scheme"]:
                why = "the scheme is not the key's"
            elif proof["scheme"] not in schemes:
                why = "the verifier does not declare the scheme"
            if why:
                set_aside.append({"record": ref, "proof": proof["id"], "why": why})
                continue
            asks.append({"record": ref, "role": role, "proof": proof["id"], "key": key.id, "principal": proof["principal"], "scheme": proof["scheme"],
                         "statement": proof_module.statement(record, key.id, case_id).encode("utf-8"), "signature": proof["signature"].encode("utf-8"), "public": key.public.encode("utf-8")})
    return asks, set_aside


def build(facts, request, case, register, verifier, ask, proofs=None):
    """(proven, asked, not_asked, why_not): `proven` is the table the gate reads (see gate.Proofs); `asked` and `not_asked` are the rows of `hub-verify/1`.
    `verifier` is `{name, version, describe_sha256, schemes}` or None; `ask(item)` answers one question: {exit, state, note, statement_sha256, signature_sha256, public_sha256}."""
    cands = candidates(facts, request)
    schemes = verifier["schemes"] if verifier else []
    asks, not_asked = plan(cands, read_proofs(case) if proofs is None else proofs, register, schemes, case.meta["id"])
    asked = []
    for item in asks:
        got = ask(item)
        asked.append({"record": item["record"], "role": item["role"], "proof": item["proof"], "key": item["key"], "principal": item["principal"], "scheme": item["scheme"],
                      **{k: got[k] for k in ("statement_sha256", "signature_sha256", "public_sha256", "exit", "state", "note")}})
    return table(cands, asked, not_asked, verifier, register), asked, not_asked


def table(cands, asked, not_asked, verifier, register=None):
    """The `proven` table of the gate from the rows of a verification (the same function judges a run and a replay)."""
    rows = {}
    for record, digest, role in cands:
        mine = [a for a in asked if a["record"]["sha256"] == digest and a["record"]["id"] == record["id"]]
        held = [a for a in mine if a["state"] == "holds"]
        if held:
            rows[digest] = {"proven": True, "key": held[0]["key"], "scheme": held[0]["scheme"], "why": ""}
            continue
        reasons = ["the proof does not hold" for _ in mine] + [n["why"] for n in not_asked if n["record"]["sha256"] == digest and n["record"]["id"] == record["id"]]
        rows[digest] = {"proven": False, "key": None, "scheme": None, "why": reasons[0] if reasons else "no proof is filed"}
    keys = {}
    if register is not None:
        for key in register.keys:
            if not key.revoked:
                keys.setdefault(key.principal, []).append(key.id)
    return {"rows": rows, "verifier": {"name": verifier["name"], "version": verifier["version"]} if verifier else None, "keys": keys}


def from_kept(case, facts, request, register=None):
    """The `proven` table the gate reads, from the KEPT answers of the verifier only (`exec/verified/`): nothing is asked of an adapter and no process is
    started, so a brief and `hub loop next` judge a request as the gate does at a run, with what an earlier run kept. With none kept, nothing is proven."""
    kept = [v for _, v in sorted(store.verified(case), key=lambda r: (r[1]["made_at"], r[0]))]
    asked = [a for v in kept for a in v["asked"]]
    not_asked = [n for v in kept for n in v["not_asked"]]
    got = table(candidates(facts, request), asked, not_asked, kept[-1]["verifier"] if kept else None, register)
    got["kept"] = True                                                           # advisory: the gate words every `proven` of it as `from kept answers, not checked now`
    return got

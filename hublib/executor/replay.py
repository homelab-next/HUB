"""`hub exec replay` (docs/executor.md, section 8): makes again, from the case alone, everything the executor wrote, and compares bytes.

It calls NO adapter and cannot: this module does not import `adapters.py`, and it reads no clock. An effect on a real system cannot be replayed; what can is
every record the hub wrote. For each request, in the order of `made_at` then `id`, it makes again into a new folder: the request (from the brief or the
loadout record its `inputs` name, by hash), the gate's verdict at the execution's `made_at` (from the decisions, the list and the level record the
execution names, by id and hash), the execution record (from those and the kept answer and output files; `exit`, `notes`, `problem`, `command` and each
`delivery` are taken as recorded), the notices and the events. A difference is named, one line each.

The brake (E5h) depends on reviews filed later, so a replay judges without it; what the brake did is in the order the executions were made.
"""

import os
from pathlib import Path

from .. import case as case_module, records as spine
from ..canon import dumps, sha256_bytes
from ..text import safe_id, shown
from . import gate as gate_module, made, proof as proof_module, proven as proven_module, records as xr, request as request_module, store, tell


class Replay:
    def __init__(self, case, out):
        self.case, self.out = case, Path(out) if out else None
        self.differences, self.count = [], 0

    def differ(self, text):
        line = shown(text, 300)[0]
        if line not in self.differences:
            self.differences.append(line)

    def put(self, relative, raw):
        if self.out is None:
            return
        target = self.out / relative
        os.makedirs(target.parent, exist_ok=True)
        with open(target, "xb") as handle:
            handle.write(raw)

    def same(self, relative, raw, what):
        """Compare the bytes a replay made with the file the case holds (a file that is not there is a difference)."""
        mine = self.case.root / relative
        if mine.is_symlink() or not mine.is_file():
            self.differ(f"{relative}: {what} is not in the case")
        elif mine.read_bytes() != raw:
            self.differ(f"{relative}: {what} differs from what a replay makes")
        self.put(relative, raw)


def _request_again(replay, recorded):
    """The request made again: its `inputs` re-hashed from the files of the case they name. A file that is no longer what was hashed is named."""
    case = replay.case
    again = dict(recorded)
    now = []
    for row in recorded["inputs"]:
        path = case.root / row["path"]
        if path.is_symlink() or not path.is_file():
            replay.differ(f"{row['path']}: a file the request {recorded['id']} was made from is not in the case")
            now.append(row)
            continue
        digest = case_module.file_hash(path) if row["kind"] == "loadout" else sha256_bytes(path.read_bytes())
        if digest != row["sha256"]:
            replay.differ(f"{row['path']}: {'a brief file' if row['kind'] == 'brief-file' else 'a file'} changed since the request {recorded['id']} was made")
        now.append({**row, "sha256": digest})
    if recorded["kind"] == "launch" and recorded["brief"]:
        try:
            held = {r["path"] for r in request_module._inputs_of_brief(case, recorded["brief"]["folder"])}
        except request_module.RequestError as error:
            replay.differ(f"{recorded['brief']['folder']}: {error.lines[0]}")
            held = {r["path"] for r in recorded["inputs"]}
        if held != {r["path"] for r in recorded["inputs"]}:
            replay.differ(f"{recorded['brief']['folder']}: the brief folder holds other files than the request {recorded['id']} names")
    again["inputs"] = now
    return request_module.seal(again)


def _facts_as_then(case, run, replay):
    """The facts of the gate restricted to what the execution names: the decisions, the list and the level record, each by id and hash. What is named and
    gone, or not what was hashed, is a difference."""
    facts = gate_module.Facts(case)
    gate = run["gate"]
    named = {(d["id"], d["sha256"]) for d in gate["decisions"]}
    held = {(rec["id"], digest) for rec, digest in facts.decisions}
    for ident, digest in sorted(named):
        if (ident, digest) not in held:
            replay.differ(f"{run['id']}: the decision {safe_id(ident)} the execution names is not in the case as it was hashed (removed or changed)")
    facts.decisions = [(rec, digest) for rec, digest in facts.decisions if (rec["id"], digest) in named]
    if gate["list"] is not None:
        mine = [f for f in facts.lists if (gate_gate_ref(f)) == (gate["list"]["id"], gate["list"]["sha256"])]
        if not mine:
            replay.differ(f"{run['id']}: the list {safe_id(gate['list']['id'])} the execution names is not in the case as it was hashed (removed or changed)")
        facts.lists = mine
    else:
        facts.lists = []
    if gate["level_record"] is not None:
        key = (gate["level_record"]["id"], gate["level_record"]["sha256"])
        found = [i for i, f in enumerate(facts.levels) if gate_gate_ref(f) == key]
        if not found:
            replay.differ(f"{run['id']}: the level record {safe_id(key[0])} the execution names is not in the case as it was hashed (removed or changed)")
            facts.levels = []
        else:
            facts.levels = facts.levels[:found[0] + 1]
    else:
        facts.levels = []
    return facts


def gate_gate_ref(found):
    return (gate_module._line(found.value.get("id"), 100), found.sha256)


def _adapter_facts(request, run):
    """What `describe` said then, from the record: nothing is asked of an adapter in a replay."""
    a = run["adapter"]
    shapes = [request["doer"]["shape"]] if request["kind"] == "launch" else []
    actions = [request["action"]["id"]] if request["kind"] == "action" else []
    return {"found": True, "usable": True, "describe_sha256": a["describe_sha256"], "shapes": shapes, "actions": actions, "verbs": ["describe", "do", "undo"]}


def _find(case, schema, ident):
    """The record of this schema and id in the decisions or the authority of the case, or None."""
    for folder in ("records/decisions", "records/authority"):
        for _, path in case.plain_files(folder):
            value, _ = case_module.read_small(path)
            if isinstance(value, dict) and value.get("schema") == schema and value.get("id") == ident:
                return value
    return None


def _verification(replay, run, verify, facts):
    """(the `proven` table, whether it is whole) of an execution on a real adapter, from the answers KEPT in its hub-verify/1: the statement of each row is built
    again from the record in the case and its hash compared, and so are the hashes of the proof's signature; the state, exit and note of each row are taken as
    recorded, as an adapter's kept answer is. No verifier is called and no register is read."""
    case = replay.case
    held = {p["id"]: p for p in proven_module.read_proofs(case)}
    for row in verify["asked"]:
        name, ref = row["proof"], row["record"]
        record = _find(case, ref["schema"], ref["id"])
        if record is None:
            replay.differ(f"{run['id']}: the record {safe_id(ref['id'])} a proof rested on is not in the case")
        elif spine.sha256_of(record) != ref["sha256"]:
            replay.differ(f"{run['id']}: the record {safe_id(ref['id'])} no longer has the hash that was signed")
        else:
            try:
                if sha256_bytes(proof_module.statement(record, row["key"], case.meta["id"]).encode("utf-8")) != row["statement_sha256"]:
                    replay.differ(f"{run['id']}: the statement of {name} made again is not the one that was asked")
            except ValueError:
                replay.differ(f"{run['id']}: the statement of {name} cannot be made again")
        found = held.get(name)
        if found is None:
            replay.differ(f"{run['id']}: the proof {name} was removed from the case or is not whole")
        elif sha256_bytes(found["signature"].encode("utf-8")) != row["signature_sha256"]:
            replay.differ(f"{run['id']}: the proof {name} changed: its signature is not the one that was asked")
    cands = proven_module.candidates(facts, request_of(run))
    return proven_module.table(cands, verify["asked"], verify["not_asked"], verify["verifier"])


def request_of(run):
    """The part of a request `candidates` reads, from the run: its id and hash."""
    return {"id": run["request"]["id"], "sha256": run["request"]["sha256"]}


def _verify_again(replay, run, verify):
    """The hub-verify/1 made again from the execution and what it kept, and compared with the file (a replay changes nothing it was not given)."""
    again = {"schema": xr.VERIFY, "id": "vfy-" + run["id"][4:], "case": run["case"], "made_at": run["made_at"], "exec": run["id"], "request": dict(run["request"]),
             "adapter_is": "real", "verifier": verify["verifier"], "keys_sha256": verify["keys_sha256"], "register": verify["register"], "asked": verify["asked"],
             "not_asked": verify["not_asked"]}
    replay.same(f"exec/verified/{run['id']}.json", dumps(again).encode("utf-8"), "the kept verification")


def _execution(replay, recorded, request, run):
    """Make the execution record again; returns it (None where the gate no longer says go)."""
    case = replay.case
    facts = _facts_as_then(case, run, replay)
    verify = store.verified_of(case, run["id"])                                  # an execution with a hub-verify/1 is judged as real, one with none as a stand-in
    table = _verification(replay, run, verify, facts) if verify is not None else None
    if verify is not None:
        _verify_again(replay, run, verify)
    answer = gate_module.verdict(request, case, run["made_at"], adapter=_adapter_facts(request, run), unreviewed=0, facts=facts, claims=[],
                                 real=verify is not None, proven=table)
    if answer["verdict"] != "go":
        replay.differ(f"{run['id']}: the gate no longer says go: {answer['verdict']}: {shown(answer['reason'], 200)[0]}")
        return None, answer
    now = made.gate_part(answer)
    if now != run["gate"]:
        for key in sorted(now):
            if now[key] != run["gate"].get(key):
                replay.differ(f"{run['id']}: the gate's {key} is not what was recorded")
    info, raw = made.info_of_file(case, run["answer"]["file"], request["verb"])
    if raw is None and run["answer"]["file"]:
        replay.differ(f"{run['id']}: the kept answer {run['answer']['file']} is not in the case")
    elif info["sha256"] != run["answer"]["sha256"]:
        replay.differ(f"{run['id']}: the kept answer changed: its hash is not the recorded one")
    if info["state"] is None and run["answer"]["state"] is not None and raw is not None:
        replay.differ(f"{run['id']}: the kept answer can no longer be read as an answer")
    outputs = {"kept": [], "set_aside": run["outputs"]["set_aside"]}
    for row in run["outputs"]["kept"]:
        path = case.root / row["path"]
        if path.is_symlink() or not path.is_file():
            replay.differ(f"{row['path']}: a kept output is not in the case")
        elif sha256_bytes(path.read_bytes()) != row["sha256"]:
            replay.differ(f"{row['path']}: a kept output changed")
        outputs["kept"].append(row)
    sent = []
    decision = next((rec for rec, _ in facts.decisions if rec["id"] in {d["id"] for d in answer["decisions"] if d["passes"]}), None)
    notices, told = [], []
    if made.told_when(answer) == "now" and decision is not None:
        state = made.exec_state(request["kind"], info, run.get("problem") if info["state"] is None else None)
        for when in ("before", "after"):
            note = tell.notice(request, decision, when, run["made_at"], *( (state, info["note"] or "") if when == "after" else ()))
            sent.append(note)
            replay.same(tell.file_name(note), tell.render(note), f"the notice {when}")
        told = [n for n in run["told"]["notices"]]
        for note, row in zip(sent, told):
            notices.append({"id": note["id"], "sha256": spine.sha256_of(note), "delivery": row["delivery"]})
        if len(told) != len(sent):
            replay.differ(f"{run['id']}: the execution records {len(told)} notice(s) and a replay makes {len(sent)}")
    elif run["told"]["notices"]:
        replay.differ(f"{run['id']}: the execution records notices and a replay makes none")
    ref = run["adapter"]
    problem = run.get("problem") if info["state"] is None else None
    record = made.make_record(request, run["made_at"], ref, answer, notices, run["exit"], info, outputs, run["notes"], problem, made.handed(request))
    if info["state"] is not None and "problem" in run:
        record["problem"] = run["problem"]
    return record, answer


def _events(replay, run, request):
    case = replay.case
    for name, recorded in store.events_of(case, run["id"]):
        info, raw = made.info_of_file(case, recorded["answer"]["file"], recorded["what"])
        if raw is None:
            replay.differ(f"{recorded['answer']['file']}: the kept answer of an event is not in the case")
        elif info["sha256"] != recorded["answer"]["sha256"]:
            replay.differ(f"{recorded['answer']['file']}: the kept answer of an event changed")
        again = {**recorded, "answer": {"file": recorded["answer"]["file"], "sha256": info["sha256"], "ok": info["ok"], "state": info["state"], "note": info["note"]},
                 "ended": info["state"] in made.ENDED, "exec": {"id": run["id"], "sha256": spine.sha256_of(run)}}
        replay.same(f"exec/events/{run['id']}.{recorded['seq']}.json", dumps(again).encode("utf-8"), "an event")


def replay(case, out):
    """(exit code, lines): every record of the executor made again into `out`, compared byte for byte. Raises made.RunError for an `out` that is not new."""
    folder = Path(out) if out else None
    if folder is not None:
        if folder.is_symlink() or (folder.exists() and (not folder.is_dir() or any(folder.iterdir()))):
            raise made.RunError(2, "--out is a new or empty folder: nothing is written over")
        folder.mkdir(parents=True, exist_ok=True)
    r = Replay(case, folder)
    runs = {rec["request"]["id"]: rec for _, rec in store.runs(case)}
    claims = set(store.claims(case))
    for _, recorded in sorted(store.requests(case), key=lambda row: (row[1]["made_at"], row[1]["id"])):
        r.count += 1
        again = _request_again(r, recorded)
        if again["id"] == recorded["id"]:
            r.same(f"exec/requests/{recorded['id']}.json", dumps(again).encode("utf-8"), "the request")
        else:
            r.differ(f"{recorded['id']}: the request cannot be made again: what it was made from changed")
            r.put(f"exec/requests/{recorded['id']}.json", dumps(recorded).encode("utf-8"))
        run = runs.get(recorded["id"])
        if run is None:
            if recorded["id"] in claims:
                r.differ(f"{recorded['id']}: a claim with no record: the adapter may or may not have run")
            continue
        if recorded["id"] not in claims:
            r.differ(f"{run['id']}: a record with no claim")
        record, _ = _execution(r, recorded, recorded, run)
        if record is not None:
            r.same(f"exec/runs/{run['id']}.json", dumps(record).encode("utf-8"), "the execution record")
        _events(r, run, recorded)
    for _, verify in store.verified(case):
        if verify["exec"] not in {run["id"] for run in runs.values()}:
            r.differ(f"exec/verified/{verify['exec']}.json: a kept verification of an execution that is not in the case")
    known = {rec["id"] for _, rec in store.requests(case)}
    for claim in sorted(claims - known):
        r.differ(f"{claim}: a claim for a request that is not in the case")
    for rid, run in runs.items():
        if rid not in known:
            r.differ(f"{run['id']}: an execution whose request is not in the case")
    lines = [f"replayed {r.count} request(s); no adapter was called"] + r.differences
    lines.append("identical" if not r.differences else f"{len(r.differences)} difference(s)")
    return (0 if not r.differences else 1), lines

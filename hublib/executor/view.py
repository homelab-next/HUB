"""What a case says of its executions (docs/executor.md, sections 6, 7 and 9): the section of `hub case status`, the lines of `hub exec status`, the owed
rows of `hub loop next` and the line it adds at a stop. Reading only: nothing here starts anything or writes anything, and no clock is read (the time a
request is judged at is the newest time any record it rests on holds).

Everything read from the case is hostile data and is shown as one printable line.
"""

from .. import records as spine
from ..text import shown
from . import gate as gate_module, proof as proof_module, proven as proven_module, request as request_module, store, table as table_module

NOT_ENDED = "not known to have ended"
REVIEW_WORDS = ("waiting", "accepted", "rejected")


def _s(value, cap=200):
    return shown(value if isinstance(value, str) else "", cap)[0]


def now(case, request, facts):
    """The newest time any record the request rests on holds: what `now` is where no time is given and no clock is read."""
    times = [request["made_at"], *[f.value["made_at"] for f in facts.lists + facts.levels], *[r["made_at"] for r, _ in facts.decisions]]
    return max(times)


def who_words(who):
    """`owed by the owner (why)` or `owed by <role> (may decide under <entry>), or the owner`."""
    if who and who["may"]:
        roles = ", ".join(f"{'any role' if m['role'] == '*' else _s(m['role'], 60)} (may decide under {_s(m['entry'], 60)})" for m in who["may"])
        return f"owed by {roles}, or the owner"
    why = f" ({_s('; '.join(who['why'][:2]), 200)})" if who and who["why"] else ""
    return "owed by the owner" + why


def waiting(case, facts, unreviewed, real=(), kept=None):
    """[{request, kind, word, by, as_role, reason, who, made_at}] of the requests filed that no claim and no execution answers and that the gate
    would answer `ask` now, in the order of `made_at` then `id`. For a request on an adapter in `real`, `kept` (a register, or True for none) says to judge it from
    the kept answers of the verifier (nothing is asked); else nothing is proven and the row says that proofs are checked when it is run."""
    ran = {r["request"]["id"] for _, r in store.runs(case)} | set(store.claims(case))
    found = []
    for _, request in sorted(store.requests(case), key=lambda r: (r[1]["made_at"], r[1]["id"])):
        if request["id"] in ran:
            continue
        is_real = (request["adapter"]["kind"], request["adapter"]["name"]) in real
        proven = None
        if is_real:
            proven = {"rows": {}, "verifier": None, "keys": {}, "dry": True} if kept is None else proven_module.from_kept(case, facts, request, None if kept is True else kept)
        answer = gate_module.verdict(request, case, now(case, request, facts), adapter=None, unreviewed=unreviewed, facts=facts, real=is_real, proven=proven)
        if answer["verdict"] != "ask":
            continue
        found.append({"request": request["id"], "kind": request["kind"], "word": request["word"], "by": request["by"], "as_role": request["as_role"],
                      "reason": answer["reason"] + ("; proofs are checked when it is run" if is_real and kept is None else ""), "who": answer["who"],
                      "made_at": request["made_at"], "step": request["step"], **({"real": True} if is_real and kept is not None else {})})
    return found


def _reviews(facts):
    """{(item, item_sha256): [(made_at, sha, decision)]} of the reviews by a person: only a person's review counts."""
    found = {}
    for decision, digest in facts.decisions:
        if spine.PERSON.fullmatch(decision["by"]):
            found.setdefault((decision["about"].get("item"), decision["about"].get("item_sha256")), []).append((decision["made_at"], digest, decision))
    return found


def restraint_text(run):
    """The restraint a person may file to stop the entry that allowed an execution: one line, as TOML, for the person to put in a newer list."""
    kind = "launch" if run["kind"] == "launch" else "action"
    entry = run["gate"]["entry"] or "ENTRY"
    return (f'[[restraint]] id = "RST-{_s(entry, 40)}-NEW" what = "Stop {_s(run["word"], 80)} after a review said it should not have been done" '
            f'library = "hub" about_kind = "{kind}" change = "{_s(run["word"], 100)}" never = true checked_by = "hub exec gate"')


def build(case, table=None):
    """The executions of a case: {launched, waiting, delegated, claims}, each a list of plain rows (see `lines`)."""
    unreviewed = table.unreviewed if table is not None else gate_module.BRAKE_DEFAULT
    facts = gate_module.Facts(case)
    runs = store.runs(case)
    requests = {r["id"]: r for _, r in store.requests(case)}
    out = {"launched": [], "waiting": [], "delegated": [], "claims": []}
    for _, run in sorted(runs, key=lambda r: (r[1]["made_at"], r[1]["id"])):
        if run["kind"] == "launch" and not store.ended(case, run):
            doer = (requests.get(run["request"]["id"]) or {}).get("doer") or {}
            stops = [e for _, e in store.events_of(case, run["id"]) if e["what"] == "stop" and not e["ended"]]
            out["launched"].append({"exec": run["id"], "step": run["step"], "adapter": run["adapter"]["name"], "role": _s(doer.get("role"), 100) or "?",
                                    "shape": _s(doer.get("shape"), 20) or "?", "made_at": run["made_at"], "state": run["state"], "stop_asked": bool(stops)})
    real = {(a.kind, a.name) for a in table.real_adapters} if table is not None else set()
    out["waiting"] = waiting(case, facts, unreviewed, real)
    held = _reviews(facts)
    for _, run in runs:
        gate = run["gate"]
        if gate["passed_by"] != "an entry":
            continue
        digest = spine.sha256_of(run)
        reviews = sorted(held.get((run["id"], digest), []), key=lambda r: (r[0], r[1]))
        review = {"state": "waiting", "by": None}
        if reviews:
            decision = reviews[-1][2]
            review = {"state": "accepted" if decision["decision"] == "accept" else "rejected", "by": decision["by"]}
        maker = next((d for d in gate["decisions"] if d["passes"]), None) or {"by": "?"}
        notices = run["told"]["notices"]
        failed = [n for n in notices if n["delivery"].startswith("not delivered")]
        how = "not delivered" if failed else {"now": "told at once", "after": "listed here"}.get(run["told"]["when"], "listed here")
        as_role = (requests.get(run["request"]["id"]) or {}).get("as_role") or "?"
        row = {"exec": run["id"], "made_at": run["made_at"], "word": run["word"], "kind": run["kind"], "state": run["state"], "by": maker["by"], "as_role": _s(as_role, 100),
               "entry": gate["entry"], "level": gate["level"], "told": how, "tell": run["told"]["when"], "review": review,
               "reason": _s((requests.get(run["request"]["id"]) or {}).get("reason"), 200) or None,
               "evidence": list((requests.get(run["request"]["id"]) or {}).get("evidence") or [])[:20], "notices": [{"id": n["id"], "delivery": n["delivery"]} for n in notices]}
        if review["state"] == "rejected":
            row["restraint"] = restraint_text(run)
        out["delegated"].append(row)
    out["delegated"].sort(key=lambda r: (r["made_at"], r["exec"]), reverse=True)                 # newest first, then the stable sort below
    out["delegated"].sort(key=lambda r: (0 if r["told"] == "not delivered" else 1, 0 if r["review"]["state"] == "waiting" else 1,
                                         0 if r["tell"] == "now" else 1))
    proven_runs = []                                                                                  # part 19: the runs on a real adapter, and what proved each go
    for _, run in sorted(runs, key=lambda r: (r[1]["made_at"], r[1]["id"])):
        kept = store.verified_of(case, run["id"])
        if kept is None:
            continue
        held = [a for a in kept["asked"] if a["state"] == "holds"]
        who_ = next((d for d in run["gate"]["decisions"] if d["passes"] and d["by"].startswith("person:")), None)
        proven_runs.append({"exec": run["id"], "made_at": run["made_at"], "word": run["word"], "state": run["state"], "by": who_["by"] if who_ else None,
                            "by_is": who_["by_is"] if who_ else None, "keys": sorted({a["key"] for a in held}), "verifier": kept["verifier"]["name"] + " " + kept["verifier"]["version"],
                            "asked": len(kept["asked"]), "not_asked": len(kept["not_asked"])})
    if proven_runs:
        out["real"] = proven_runs
    done = {r["request"]["id"] for _, r in runs}
    out["claims"] = [c for c in store.claims(case) if c not in done]
    return out


def empty(data):
    return not any(data.get(k) for k in ("launched", "waiting", "delegated", "claims", "real"))


def lines(data, only=None):
    """The section of the page, as lines (`executions: none` where there is nothing)."""
    if empty(data):
        return ["executions: none"]
    out = ["executions:"]
    for row in data["launched"]:
        if only and row["exec"] != only:
            continue
        out.append(f"  launched  {row['exec']}  {_s(row['step'], 60)} by {_s(row['adapter'], 60)} for {row['role']} ({row['shape']}), {row['made_at']}, {NOT_ENDED}"
                   + ("; stop asked, not confirmed" if row["stop_asked"] else ""))
    for row in [] if only else data["waiting"]:
        asker = f"asked by {row['by']} as {_s(row['as_role'], 60)}" if row["by"] else "asked by nobody named"
        out.append(f"  waiting   {row['request']}  {row['kind']} {_s(row['word'], 100)} {asker}: {who_words(row['who'])}"
                   + (f" ({_s(row['reason'], 160)})" if row["who"] and row["who"]["may"] else ""))
    mine = [r for r in data["delegated"] if not only or r["exec"] == only]
    if mine:
        out.append("  ran under delegation:")
        for row in mine:
            review = {"waiting": "waiting", "accepted": f"accepted by {_s(row['review']['by'], 100)}", "rejected": f"rejected by {_s(row['review']['by'], 100)}"}[row["review"]["state"]]
            out.append(f"    {row['made_at']}  {row['exec']}  {_s(row['word'], 100)}  {_s(row['state'], 60)}  {row['by']} as {row['as_role']} under {_s(row['entry'], 60)} "
                       f"at level {_s(row['level'], 60)}  ({row['told']})  review: {review}")
            if row["reason"]:
                out.append(f"      reason: {row['reason']}" + (f"; evidence: {', '.join(_s(e, 70) for e in row['evidence'][:3])}" if row["evidence"] else ""))
            for n in row["notices"]:
                if n["delivery"].startswith("not delivered"):
                    out.append(f"      notice {n['id']}: {_s(n['delivery'], 260)}")
            if row.get("restraint"):
                out.append(f"      a person rejected it: to stop this entry, file a newer list with this restraint: {row['restraint']}")
    mine = [r for r in data.get("real", []) if not only or r["exec"] == only]
    if mine:
        out.append("  ran on a real adapter:")
        for row in mine:
            out.append(f"    {row['made_at']}  {row['exec']}  {_s(row['word'], 100)}  {_s(row['state'], 60)}  " + (f"{row['by']}: {_s(row['by_is'], 100)}" if row["by"] else "decided by an entry")
                       + f"  (the verifier was asked {row['asked']} time(s), {row['not_asked']} proof(s) set aside; checked by {_s(row['verifier'], 100)})")
        out += [f"    {n}" for n in proof_module.NOT_CHECKED]
    for claim in [] if only else data["claims"]:
        out.append(f"  claimed, no record  {claim}: the adapter may or may not have run; a person looks")
    return out


def view_events(case, exe):
    """The lines of the events of one launch."""
    return [f"  event {e['id']} {e['what']} at {e['made_at']}: {_s(e['answer']['state'], 40) or 'no usable answer'}" + (" (ended)" if e["ended"] else "")
            for _, e in store.events_of(case, exe)]


# ------------------------------------------------------------------------------------------------------------------ owed rows and the line of `loop next`

def table_and_register(adapters=None, context=None):
    """(the table of adapters or None, the register of keys or None) for a command that starts nothing: a table or register that cannot be read is None here
    (`hub exec adapters` says why), and with no table given nothing is read from the case's own words."""
    if not adapters and not context:
        return None, None
    try:
        table = table_module.read(adapters, context)
    except table_module.TableError:
        return None, None
    if not table.real_adapters:
        return table, None
    from . import keys as keys_module
    try:
        return table, keys_module.read(None, context)
    except keys_module.KeysError:
        return table, None


SIGN = "real adapter: a person must sign the go (judged from the kept answers of the verifier only; none is asked)"


def owed_rows(case, real=(), register=None):
    """The owed rows `what = "executions"` for the requests that wait: those only the owner may decide stop the loop (`owner_only`); those an entry
    would let a delegate decide do not (`delegable`, with who may), as for decisions. Read the way `hub exec who` reads them; the brake is the default one.
    A request on an adapter in `real` ((kind, name) pairs of the table) is judged as the gate judges it, from the kept answers of the verifier only: a go on it
    is a person's signed go, so the row says so (and a stand-in's request that an entry would let pass is not owed, as before)."""
    if not case.plain_files("exec/requests"):
        return []
    rows = waiting(case, gate_module.Facts(case), gate_module.BRAKE_DEFAULT, real, (register or True) if real else None)
    owner, delegate, may = [], [], []
    for row in rows:
        item = {"id": row["request"], "text": _s(f"{row['kind']} {row['word']} asked by {row['by'] or 'nobody named'}", 200) + (f"; {SIGN}" if row.get("real") else "")}
        if row["who"] and row["who"]["may"]:
            delegate.append(item)
            may += [{"role": m["role"], "entry": m["entry"], "tell": m["tell"], "assumed": []} for m in row["who"]["may"] if not any(x["entry"] == m["entry"] for x in may)]
        else:
            owner.append(item)
    out = []
    if owner:
        out.append({"what": "executions", "by": None, "items": owner[:50], "count": len(owner), "owner_only": True})
    if delegate:
        out.append({"what": "executions", "by": None, "items": delegate[:50], "count": len(delegate), "delegable": True, "may": may})
    return out


def next_line(case, loop, answer, adapters=None, context=None):
    """The line `hub loop next` adds after the brief line at a stop where a doer is needed, or None."""
    from ..doers import cli as doers_cli
    if answer.get("answer") != "owed" or not any(r["what"] in doers_cli.ASKED for r in answer["owed"]) or not answer.get("last"):
        return None
    step = loop.by_id.get(answer["last"])
    if step is None or step.doer is None:
        return None
    if request_module.person_step(step):
        return "launch: nothing to launch: the doer is a person"
    runs = [r for _, r in store.runs(case) if r["kind"] == "launch" and r["step"] == step.id]
    live = [r for r in runs if not store.ended(case, r)]
    if live:
        run = sorted(live, key=lambda r: (r["made_at"], r["id"]))[-1]
        return f"launched: {run['id']} by {_s(run['adapter']['name'], 60)} at {run['made_at']}, {NOT_ENDED}"
    try:
        table = table_module.read(adapters, context)
    except table_module.TableError as error:
        return f"launch: the table of adapters cannot be used: {_s(error.problems[0], 160)}"
    launchers = table.of("launch")
    if not launchers:
        return f"launch: no launcher is listed for {step.doer['shape']}"
    return "launch: hub exec launch CASE --made-at TIME (" + " or ".join(a.name for a in launchers) + ")"

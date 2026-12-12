"""The gate (docs/executor.md, section 5): ONE pure function, `verdict(request, case, at, ...)`, named `hub exec gate` wherever a rule names its check. It
answers `go`, `ask`, `rejected` or `refuse` with the reason, and for `ask` who may decide. It starts no process, writes no file and reads no clock: `at` is
the time given to the call that would start something.

The rule of revision 6 is not copied here: `records.delegation` is CALLED, unchanged, for every decision whose maker is not a person, with the list in
force and the level records a person set. What this module adds is the conditions of section 5 (E1 to E7). A person's decision is a stated claim like every
principal until part 19. Every text read from the case is hostile data and is kept to one printable line.
"""

from .. import case as case_module, inputs as inputs_module, records as spine, registry as registry_module
from ..text import is_time, one_line, shown
from . import records as xr, store

LEVEL_WORDS = ("none", "approve")                         # the gates a delegate may pass (docs/executor.md, E5e and E5f)
STATED = "a stated claim, not authenticated"
BRAKE_DEFAULT = 5
NO_PROOF = "no proof is filed"


KEPT_NOTE = " (from kept answers, not checked now)"


class Proofs:
    """What the caller learned by asking the verifier BEFORE the gate (docs/part-19.md, 4.2), as a table of records: for each record (by its hash) whether
    a proof of it holds and by which key. With `real` false every record counts as it did before part 19 and nothing here is read. The gate never asks."""

    def __init__(self, real=False, proven=None):
        self.real = bool(real)
        proven = proven or {}
        self.rows = proven.get("rows", {}) if self.real else {}
        self.verifier = proven.get("verifier") if self.real else None
        self.keys = proven.get("keys", {}) if self.real else {}
        self.dry = bool(proven.get("dry")) if self.real else False
        self.kept = bool(proven.get("kept")) if self.real else False             # judged from kept answers, not from a call made now

    def ok(self, digest):
        """Whether a proof of the record with this hash holds (true for every record where the adapter is not real: nothing is asked of a stand-in)."""
        return (not self.real) or bool(self.rows.get(digest, {}).get("proven"))

    def key(self, digest):
        return self.rows.get(digest, {}).get("key") if self.real else None

    def why(self, digest):
        return self.rows.get(digest, {}).get("why") or NO_PROOF

    def by_is(self, digest):
        """The words of `by_is` for a person's decision: today's for a stand-in or an unproven one, else who proved it and who checked."""
        if not self.real or not self.ok(digest):
            return STATED
        row, checker = self.rows[digest], self.verifier or {}
        text = f"proven by {row['key']} ({row['scheme']}), checked by {checker.get('name', 'the verifier')} {checker.get('version', '')}".strip()
        return shown(text + KEPT_NOTE, 160)[0] if self.kept else shown(text, 100)[0]

    @property
    def note(self):
        """` (from kept answers, not checked now)` where the table was read from the answers an earlier run kept, else nothing."""
        return KEPT_NOTE if self.kept else ""


def _line(text, cap=300):
    return shown(text if isinstance(text, str) else "", cap)[0]


def _sent(text):
    """A whole sentence of ours (it may hold a hostile fragment that was already cut to one line): one printable line."""
    return one_line(text if isinstance(text, str) else "", 400)[0]


def _sort_key(record, digest):
    return (record["made_at"], digest)


class Facts:
    """What a case holds that the gate rests on, read once: the list in force, the levels, the decisions, the words of the loop."""

    def __init__(self, case):
        self.case = case
        reg = registry_module.default()
        self.lists, self.levels, self.ignored, self.decisions = [], [], [], []
        for name, path in case.plain_files("records/authority"):
            found = inputs_module.read_file(path, reg)
            value = found.value if found.kind == "record" and isinstance(found.value, dict) else None
            if value is None or not is_time(value.get("made_at")):
                continue
            if value.get("schema") == spine.ACTIONS:
                self.lists.append(found)
            elif value.get("schema") == spine.LEVEL:
                by = value.get("set_by")
                if isinstance(by, str) and spine.PERSON.fullmatch(by) and isinstance(value.get("level"), str):
                    self.levels.append(found)
                else:
                    self.ignored.append({"id": _line(value.get("id"), 60), "why": "the level record was not set by a person: it is not read"})
        self.lists.sort(key=lambda f: _sort_key(f.value, f.sha256))
        self.levels.sort(key=lambda f: _sort_key(f.value, f.sha256))
        for name, path in case.plain_files("records/decisions"):
            found = inputs_module.read_file(path, reg)
            rec = found.value if found.kind == "record" and isinstance(found.value, dict) else None
            if rec is not None and rec.get("schema") == spine.DECISION and not spine.problems(rec):
                if rec["about"].get("library") == "hub":
                    self.decisions.append((rec, spine.sha256_of(rec)))
        self.loop = case_module.read_small(case.root / "loop.toml")[0] or {}

    @property
    def list_in_force(self):
        return self.lists[-1] if self.lists else None

    @property
    def level_record(self):
        return self.levels[-1] if self.levels and self.lists else None

    def loop_words(self, step_id):
        """(automation_mode or None, the step's own `gate` or None) as the loop file says them."""
        mode = self.loop.get("automation_mode") if isinstance(self.loop.get("automation_mode"), str) else None
        steps = self.loop.get("steps") if isinstance(self.loop.get("steps"), list) else []
        step = next((s for s in steps if isinstance(s, dict) and s.get("id", s.get("name")) == step_id), {})
        gate = step.get("gate") if isinstance(step.get("gate"), str) else None
        return mode, gate


def _ref(found):
    return {"id": _line(found.value.get("id"), 100), "sha256": found.sha256} if found is not None else None


def _gate_word(request, facts):
    """The gate that goes with the request: the action's (from the kit) or the step's (from the loop). None where it is not stated."""
    if request["kind"] == "action":
        return request["action"]["gate"]
    return facts.loop_words(request["step"])[1]


def needs_two(request, facts):
    """Whether a go needs two people: the gate is `two-person` or a word nobody knows. An action with no gate stated is read as unknown; a step that
    states none has none."""
    word = _gate_word(request, facts)
    if request["kind"] == "launch" and word is None:
        return False
    return word not in LEVEL_WORDS


def waiting_for_review(facts, entry_id, proofs=None):
    """How many executions that passed under the entry wait for a review by a person (E5h). On a real adapter only a PROVEN review lifts the brake."""
    proofs = proofs or Proofs()
    reviewed = {(r["about"].get("item"), r["about"].get("item_sha256")) for r, d in facts.decisions if spine.PERSON.fullmatch(r["by"]) and proofs.ok(d)}
    count = 0
    for _, run in store.runs(facts.case):
        gate = run["gate"]
        if gate["passed_by"] == "an entry" and gate["entry"] == entry_id and (run["id"], spine.sha256_of(run)) not in reviewed:
            count += 1
    return count


def _hub_entry(entry):
    """Whether an entry states `library = "hub"`, an `about_kind` and a `change`, all three (E5c)."""
    return entry.get("library") == "hub" and isinstance(entry.get("about_kind"), str) and isinstance(entry.get("change"), str)


def _loadout_reason(request):
    """Why LOADOUT's words do not let a delegate do the action, or None (E5f: the cautious way; caution only increases)."""
    a = request["action"]
    if a["named"] is not True:
        return "nothing in the case describes this action for this role: unknown is read as destructive"
    if a["label"] != "approved-stated":
        return f"the kit does not call the action approved-stated (it says {_line(a['label'], 60) or 'nothing'})"
    if a["action_effect"] == "changes":
        if a["reversible"] is not True:
            return "the action changes things and the kit does not say it is reversible"
    elif a["action_effect"] != "read-only":
        return f"the action's effect is {_line(a['action_effect'], 60) or 'not stated'}: a delegate does not do it"
    if a["gate"] not in LEVEL_WORDS:
        return f"the action's gate is {_line(a['gate'], 60) or 'not stated'}: a person decides"
    return None


def passes(decision, digest, request, facts, at, unreviewed, proofs=None):
    """(whether a decision passes, the reason, the entry or None) by E5 a to i."""
    proofs = proofs or Proofs()
    by = decision["by"]
    if spine.PERSON.fullmatch(by):
        if not proofs.ok(digest):                                                                                  # E5a on a real adapter
            return False, f"not proven: {_line(proofs.why(digest), 120)}", None
        return True, ("a person decided, proven by " + proofs.key(digest) + proofs.note) if proofs.real else "a person decided", None
    listing = facts.list_in_force
    held = [listing] if listing is not None else []
    said = spine.delegation(decision, {"library": "hub", "kind": request["kind"], "change": request["word"]}, [*held, *[f for f in facts.levels if f.value["made_at"] <= at]])
    if not said["counts"]:
        return False, _sent(said["reason"]), None
    entry = said["entry"]
    if not _hub_entry(entry):
        return False, f"the entry {_line(entry.get('id'), 60)} does not name an execution", None
    if proofs.real:                                                                                                # E5i
        if listing is None or not proofs.ok(listing.sha256):
            return False, "the list in force carries no proof that holds", entry
        raised, _ = spine.level_in_force(listing.value, [f.value for f in facts.levels if f.value["made_at"] <= at and proofs.ok(f.sha256)], decision["made_at"])
        words = [w for w in listing.value.get("levels", []) if isinstance(w, str) and w]
        if raised not in words or entry.get("from_level") not in words or words.index(raised) < words.index(entry["from_level"]):
            return False, "the level in force is not proven high enough", entry
    record = facts.level_record
    if decision["made_at"] < request["made_at"] or (record is not None and decision["made_at"] < record.value["made_at"]):
        return False, "the decision was made before the request or before the level record in force", entry
    if decision["made_at"] > at:
        return False, "the decision was made later than the time given", entry
    if request["kind"] == "launch":
        mode, gate = facts.loop_words(request["step"])
        if mode not in ("semi", "auto"):
            return False, "the loop asks for a person at every launch", entry
        if gate not in (None, "none", "approve"):
            return False, f"the step's gate is {_line(gate, 60)}: a person decides", entry
    else:
        why = _loadout_reason(request)
        if why:
            return False, why, entry
    if request["for"] is not None and by == request["by"]:
        run = store.run_of(facts.case, request["for"])
        launched = store.request_of(facts.case, run["request"]["id"]) if run and run["kind"] == "launch" else None
        if launched is None:
            return False, "the launch the request works under is not recorded in the case", entry
        doer = launched["doer"]
        refs = []
        if doer.get("group"):
            from ..doers import brief as brief_module
            found = brief_module.find_group(facts.case, doer["group"])
            refs = [m.get("ref") for m in found["data"].get("members", []) if isinstance(m, dict)] if found else []
        if decision.get("as_role") != doer["role"] and decision.get("as_role") not in refs:
            return False, "the role claimed is not the role the doer was launched in", entry
        if store.ended(facts.case, run, at):
            return False, "the launch has ended", entry
    if unreviewed and waiting_for_review(facts, entry["id"], proofs) >= unreviewed:
        return False, f"{unreviewed} or more executions under {_line(entry['id'], 60)} wait for a review by a person: the next asks a person", entry
    return True, said["reason"], entry


def who(request, facts, at, unreviewed, proofs=None):
    """E7: {owner: True, may: [{role, entry, list, tell, decision}], why: [text], level} for a request that asks: the owner always, and each entry whose
    accept, made now, would pass b to h."""
    out = {"owner": True, "may": [], "why": [], "level": None}
    if proofs is not None and proofs.real:                                                                         # E7
        found = [f"{who} {', '.join(ids)}" for who, ids in sorted(proofs.keys.items()) if ids]
        out["owner_is"] = "the owner, with a proof by a key of the register" + (": " + "; ".join(found[:10]) if found else "") + proofs.note
    listing = facts.list_in_force
    if listing is None:
        out["why"].append("no list of authorized actions was handed in")
        return out
    word, _ = spine.level_in_force(listing.value, [f.value for f in facts.levels if f.value["made_at"] <= at], at)
    out["level"] = word
    for entry in listing.value.get("action") if isinstance(listing.value.get("action"), list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        for wanted in (("accept", "reject") if entry.get("decision") == "either" else (entry.get("decision"),)):
            role = entry["role"] if isinstance(entry.get("role"), str) and entry["role"] != "*" else request["as_role"] or "any-role"
            sim = {"schema": spine.DECISION, "id": "who", "decision": wanted, "by": request["by"] or "model:who", "made_at": at, "as_role": role,
                   "about": {"library": "hub", "item": request["id"], "item_sha256": request["sha256"]},
                   "under": {"actions": listing.value.get("id"), "actions_sha256": listing.sha256, "entry": entry["id"], "level": word}}
            ok, why, _ = passes(sim, "0" * 64, request, facts, at, unreviewed, proofs)
            if ok:
                row = {"role": entry["role"], "entry": entry["id"], "list": listing.value.get("id"), "tell": entry.get("tell"), "decision": wanted}
                if row not in out["may"]:
                    out["may"].append(row)
            elif f"{entry['id']}: {why}" not in out["why"]:
                out["why"].append(f"{entry['id']}: {why}")
    if out["may"]:
        out["why"] = []
    out["why"] = out["why"][:5]
    return out


def verdict(request, case, at, adapter=None, unreviewed=BRAKE_DEFAULT, facts=None, claims=None, real=False, proven=None, refusal=None):
    """The answer of the gate: {verdict, rule, reason, ...} for a request at the time `at`. `adapter` is what the caller learned of the adapter by
    `describe` (`{found, usable, describe_sha256, shapes, actions, verbs}`), or None where nothing was asked (a dry run: E2 is `not checked`).
    `unreviewed` is `limits.unreviewed` of the table (0: no brake). `real` is whether the adapter acts on a real system (docs/part-19.md): then `proven` is
    what the caller learned by asking the verifier (see `Proofs`), and `refusal` is the reason, if any, the table, the register or the verifier can be
    changed by the account running the hub (E2r). With `real` false none of the three is read and the answer is what it was before part 19."""
    facts = facts or Facts(case)
    proofs = Proofs(real, proven)
    out = {"verdict": "refuse", "rule": None, "reason": "", "passed_by": None, "decisions": [], "stale": [], "entry": None, "list": _ref(facts.list_in_force),
           "level": None, "level_record": _ref(facts.level_record), "ignored_levels": list(facts.ignored), "tell": None, "loop_mode": None, "loadout": None,
           "who": None, "notes": []}

    def end(word, rule, reason):
        out.update(verdict=word, rule=rule, reason=reason)
        return out
    problems = xr.problems(request) if isinstance(request, dict) and request.get("schema") == xr.REQUEST else ["the request is not a hub-exec-request/1"]
    if problems:                                                                                                  # E1
        return end("refuse", "E1", f"the request is not whole: {problems[0]}")
    if adapter is not None and (request["adapter"]["describe_sha256"] is None or request["adapter"]["version"] is None):
        return end("refuse", "E1", "the request was made without describe (a dry run): it cannot be run")
    if adapter is None:
        out["notes"].append("E2 is not checked in a dry run")
        if proofs.real:
            out["notes"].append("proofs are not checked in a dry run")
    else:                                                                                                         # E2
        if not adapter.get("found"):
            return end("refuse", "E2", "the adapter is not in the table of adapters")
        if not adapter.get("usable"):
            return end("refuse", "E2", "the adapter is not usable: its describe is not whole")
        if adapter.get("describe_sha256") != request["adapter"]["describe_sha256"]:
            return end("refuse", "E2", "the adapter changed after the request was made")
        if request["kind"] == "launch" and request["doer"]["shape"] not in adapter.get("shapes", []):
            return end("refuse", "E2", f"the launcher does not declare the shape {_line(request['doer']['shape'], 40)}")
        if request["kind"] == "action":
            if request["action"]["id"] not in adapter.get("actions", []):
                return end("refuse", "E2", f"the adapter does not declare the action {_line(request['action']['id'], 100)}")
            if request["verb"] == "undo" and "undo" not in adapter.get("verbs", []):
                return end("refuse", "E2", "the adapter has no undo verb")
        if proofs.real and refusal:                                                                               # E2r
            return end("refuse", "E2r", _sent(refusal))
    if request["id"] in (store.claims(case) if claims is None else claims):                                       # E3
        return end("refuse", "E3", "this request was already run, or is being run")
    listing, record = facts.list_in_force, facts.level_record
    if at < request["made_at"] or (listing is not None and at < listing.value["made_at"]) or (record is not None and at < record.value["made_at"]):   # E4
        return end("refuse", "E4", "the time given is earlier than a record this rests on")
    if listing is not None:
        out["level"], _ = spine.level_in_force(listing.value, [f.value for f in facts.levels], at)
    out["loop_mode"] = facts.loop_words(request["step"])[0] if request["kind"] == "launch" else None
    if request["kind"] == "action":
        out["loadout"] = {k: request["action"][k] for k in ("action_effect", "reversible", "gate", "label", "named")}
    read, persons, delegates = [], [], []                                                                          # E5
    for decision, digest in facts.decisions:
        about = decision["about"]
        if about.get("item") != request["id"]:
            continue
        row = {"id": _line(decision["id"], 100), "sha256": digest, "by": decision["by"], "by_is": proofs.by_is(digest) if spine.PERSON.fullmatch(decision["by"]) else STATED, "decision": decision["decision"], "passes": False, "reason": ""}
        if about.get("item_sha256") != request["sha256"]:
            out["stale"].append({**row, "reason": "the decision names another hash of the request: it is stale and is not used"})
            continue
        ok, why, entry = passes(decision, digest, request, facts, at, unreviewed, proofs)
        row.update(passes=ok, reason=_sent(why))
        read.append((row, decision, entry))
        (persons if spine.PERSON.fullmatch(decision["by"]) else delegates).append((decision, digest, ok, row, entry))
    out["decisions"] = [r for r, _, _ in read]
    newest = lambda rows: max(rows, key=lambda r: (r[0]["made_at"], r[1]))
    if proofs.real:                    # E6 on a real adapter: the newest PROVEN decision decides; a reject needs no proof to stop, an accept does
        proven_people = [r for r in persons if r[2]]
        voices = [*proven_people, *[r for r in persons if not r[2] and r[0]["decision"] == "reject"]]
        unproven = [r for r in persons if not r[2]]
    else:
        proven_people, voices, unproven = persons, persons, []
    if voices:                                                                                                     # E6
        decision, digest, ok_, row, _ = newest(voices)
        if decision["decision"] == "reject":
            word = "" if ok_ else " (not proven: a reject needs no proof to stop)"
            return end("rejected", "E6", f"a person rejected it{word}: {_line(decision.get('reason'), 200) or 'no reason given'}")
        if needs_two(request, facts):
            ranked = sorted(proven_people, key=lambda r: (r[0]["made_at"], r[1]), reverse=True)[:2]
            if len(ranked) < 2 or any(r[0]["decision"] != "accept" for r in ranked) or ranked[0][0]["by"] == ranked[1][0]["by"] \
                    or (proofs.real and proofs.key(ranked[0][1]) == proofs.key(ranked[1][1])):
                more = "two different people" + (" with two different keys" if proofs.real else "")
                alone = " (the register holds the keys of fewer than two people: two-person cannot pass)" if proofs.real and len([k for k, v in proofs.keys.items() if v]) < 2 else ""
                out.update(verdict="ask", rule="E6", reason=f"one more person: the gate is two-person or not known, and a go needs two accepts by {more}{alone}")
                out["who"] = who(request, facts, at, unreviewed, proofs)
                return out
            if proofs.real:
                out["passed_by"] = "a person"
                return end("go", "E6", f"two people decided, proven by {proofs.key(ranked[0][1])} and {proofs.key(ranked[1][1])}{proofs.note}")
        out["passed_by"] = "a person"
        return end("go", "E6", row["reason"] if proofs.real else "a person decided")
    passing = [r for r in delegates if r[2]]
    if passing:
        decision, digest, _, row, entry = newest(passing)
        out.update(passed_by="an entry", entry=entry["id"], tell=entry.get("tell"))
        if decision["decision"] == "reject":
            return end("rejected", "E6", f"a delegate rejected it under {_line(entry['id'], 60)}")
        return end("go", "E6", f"allowed by {_line(entry['id'], 60)} at level {_line(out['level'], 60)}")
    if delegates:
        reason = newest(delegates)[3]["reason"]
        if unproven:                                                                                               # a person who signed with the wrong key is told so
            reason += f"; a person's accept is not proven, so it is set aside: {newest(unproven)[3]['reason']}"
    elif unproven:
        reason = f"a person's accept is not proven, so it is set aside: {newest(unproven)[3]['reason']}"
    else:
        reason = "no decision about this request is filed"
    out.update(verdict="ask", rule="E6", reason=reason)
    out["who"] = who(request, facts, at, unreviewed, proofs)                                                              # E7
    return out

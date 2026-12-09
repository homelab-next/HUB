"""Clean phase documents, inputs and records built by hand from docs/contract-17.md, for the checker's tests.

It calls no hublib module: the canonical JSON, the hashes and the text a document shows are stated again here, so this
file and hublib/lint.py are two readings of the contract. The content is invented and generic: roles, not persons.

The temporary-folder helper is tests.support.tmp, the one of the whole suite."""
import copy
import hashlib
import json
import os

from .support import tmp  # noqa: F401  the one helper of the whole suite

LABEL = "json phase-document/1"


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(value):
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()




# ---- items and documents ---------------------------------------------------------------------------------------------

def item_sha(item_row):
    """The item hash of 17.3 (R3, A1, A3, A5), read from the contract: the canonical JSON of exactly id, kind, text, detail, group,
    rests_on (the sorted IDs only), recommended (false when absent), because, legend (false when absent), shown and measure; an absent
    key is null."""
    return sha({"id": item_row["id"], "kind": item_row["kind"], "text": item_row["text"], "detail": item_row.get("detail"),
                "group": item_row.get("group"), "rests_on": sorted(r["id"] for r in item_row["rests_on"]),
                "recommended": item_row.get("recommended") is True, "because": item_row.get("because"),
                "legend": item_row.get("legend") is True, "shown": item_row.get("shown"), "measure": item_row.get("measure")})


def line_id(line):
    """The ID of a line of the owner's text (17.12): `ln-` and 12 hex digits of the SHA-256 of its folded text."""
    return "ln-" + sha_bytes(" ".join(line.split()).casefold().encode("utf-8"))[:12]


def item(iid, kind, text, rests=(), state="current", **extra):
    out = {"id": iid, "kind": kind, "text": text, "state": state, "rests_on": [{"input": h, "id": i} for h, i in rests]}
    out.update(extra)
    out["sha256"] = item_sha(out)
    return out


def base(library, version, made_at, case="case-001", headline="A plan for the intake log. It asks the reader to name a role."):
    return {"schema": "phase-document/1", "library": library, "version": version, "case": case, "made_at": made_at,
            "headline": headline, "built_from": [], "revised_from": None, "items": [], "assumptions": [], "gaps": [],
            "for_a_person": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [], "unused": [],
            "suggested_timing": []}


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows]
    return out


def render(d):
    """The text above the block (17.3, R14), written again here from the contract. Neither hash of the data is shown."""
    L = ["# " + d["headline"], "", f"Module {d['library']} {d['version']}. Case {d['case'] or 'none'}. Made {d['made_at'] or 'time not given'}.", ""]
    L += ["## 2. Needs a person", ""]
    L += table(["Kind", "Id", "What"], [[r["kind"], r["id"], r["text"]] for r in d["for_a_person"]]) or []
    if not d["for_a_person"]:
        L = L[:-2] + ["Nothing waits on a person."]
    L += ["", "## 3. What to do", "", "Legend: every row is a step. A recommendation says why. State is current unless shown.", ""]
    rows = []
    for it in d["items"]:
        rows.append([it["id"], it["kind"], it["text"], it["state"]])
    L += table(["Id", "Kind", "Step", "State"], rows)
    lines = [f"{it['id']}: Why: {it['because']}" for it in d["items"] if it.get("recommended")]      # D11: the reason is on the line under the table
    L += ([""] + lines) if lines else []
    L += ["", "## 4. Assumptions", ""]
    L += table(["Id", "Assumed", "Stands for"], [[a["id"], a["text"], a["stands_for"]] for a in d["assumptions"]]) \
        if d["assumptions"] else ["None."]
    L += ["", "## 5. Gaps", ""]
    other = [g for g in d["gaps"] if g["for"] != "person"]
    L += table(["Id", "Gap", "What would close it", "For"], [[g["id"], g["text"], g["closes"], g["for"]] for g in other]) if other \
        else [] if d["gaps"] else ["None."]
    if len(other) < len(d["gaps"]):                       # C5: a gap for a person is printed once, in section 2; one line counts them
        L += ([""] if other else []) + [f'{len(d["gaps"]) - len(other)} gap(s) for a person are listed under "Needs a person".']
    L += ["", "## 6. What changed since the last one", ""]
    if d["changes"]:
        L += table(["Item", "Change", "Cause"], [[c["item"], c["change"], f"{c['cause']['kind']} {c['cause'].get('id', '')}"] for c in d["changes"]])
    if d["proposed"]:
        L += ["", "### Proposed, not applied", ""]
        L += table(["Id", "Item", "Change", "Proposal"], [[p["id"], p["item"] or "(new)", p["change"], p["text"]] for p in d["proposed"]])
    if not d["changes"] and not d["proposed"]:
        L += ["Nothing changed."]
    L += ["", "## 7. Asked of other modules", ""]
    done = {a["asked"] for a in d["answers"]}
    L += table(["Id", "Module", "Question", "Answer"], [[q["id"], q["module"], q["question"], "came back" if q["id"] in done else "none"]
                                                       for q in d["asked"]]) if d["asked"] else ["None."]
    L += ["", "## 8. What it was built from", "", f"Made by {d['library']} {d['version']}.", ""]
    L += table(["Input", "Kind", "Hash"], [[b["name"], b["kind"], b["sha256"]] for b in d["built_from"]]) if d["built_from"] else ["No inputs."]
    if d["revised_from"]:
        L += ["", f"Revised from {d['revised_from']['name']} ({d['revised_from']['sha256']})."]
    L += [""]
    for x in d["read"]:
        L += [f"- Read {x['kind']} {x['id']}: {x['effect']}"]
    for x in d["unused"]:
        L += [f"- Not used: {x['name']}: {x['why']}"]
    for x in d["suggested_timing"]:
        L += [f"- Suggestion: {x['text']}"]
    L += ["", "## 9. Data", ""]
    return "\n".join(L) + "\n"


def finish(d):
    """Hashes the data, with the text's hash inside it (R2). Returns (data, text above the block)."""
    d = copy.deepcopy(d)
    d.pop("sha256", None)
    d.pop("text_sha256", None)
    text = render(d)
    d["text_sha256"] = sha_bytes(text.encode("utf-8"))
    d["sha256"] = sha(d)
    return d, text


def md(d, text=None):
    if text is None:
        text = render(d)
    return text + "```" + LABEL + "\n" + canon(d) + "\n```\n"


# the registry as the checker reads it: data, no code (R10). Only the modules these fixtures name; the item kinds they use have a shape.
REGISTRY = {"module": [{"token": t, "aliases": [], "kinds": {"step": ".+", "objective": ".+"}, "schemas": []}
                       for t in ("plans", "goals", "path", "hunt", "eval", "learn")]
            + [{"token": "hub", "aliases": [], "kinds": {}, "schemas": ["lesson-example/1", "phase-decision/1", "phase-document/1",
                                                                       "phase-issue/1", "phase-outcome/1", "phase-proposal/1"]}]}


def registry_toml():
    """REGISTRY as the text of a registry file."""
    out = []
    for m in REGISTRY["module"]:
        out += ["[[module]]", f'token = "{m["token"]}"', "aliases = []", "schemas = [" + ", ".join(f'"{x}"' for x in m["schemas"]) + "]",
                "[module.kinds]", *[f'{k} = "{v}"' for k, v in m["kinds"].items()], ""]
    return "\n".join(out)


def stamp(made_at):
    return made_at.replace("-", "").replace(":", "")


def doc_name(d):
    return f"{d['library'].upper()}_{stamp(d['made_at'])}.md"


def row(name, kind, h, **extra):
    out = {"name": name, "kind": kind, "sha256": h}
    out.update(extra)
    return out


def write(folder, name, content):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content if isinstance(content, str) else json.dumps(content, sort_keys=True, ensure_ascii=False))
    return path


def write_doc(folder, d, text=None, name=None):
    return write(folder, name or doc_name(d), md(d, text))


# ---- the inputs ------------------------------------------------------------------------------------------------------

OWNER_LINES = ["Make the weekly review shorter.", "Add a check for stale accounts."]
OWNER_TEXT = "\n".join(OWNER_LINES) + "\n"
ANSWER = {"schema": "library-answer/1", "ok": True, "command": "locate", "data": {"where": "the shared case store"}}
CATALOGUE = {"schema": "library-catalogue/1", "library": "hunt", "version": "0.1.0",
             "items": [{"id": "HP-1", "kind": "plan", "title": "Intake log hunt plan"}]}
PERSON_A, PERSON_B, MODEL_A = "person:role-a", "person:role-b", "model:drafter-a"


def goals(made_at, form_text):
    d = base("goals", "0.1.0", made_at, headline="The goals of the intake effort. It asks nothing of the reader.")
    d["items"] = [item("G-1", "objective", form_text), item("G-2", "objective", "Review the log weekly")]
    return finish(d)


def lesson(n):
    return {"schema": "lesson-example/1", "id": f"LRN-000{n}", "text": f"What was learned, number {n}."}


def decision(iid, item_sha_value, word="accept", by=PERSON_A, reason=None, did="dec-1"):
    out = {"schema": "phase-decision/1", "id": did, "about": {"library": "plans", "item": iid, "item_sha256": item_sha_value},
           "decision": word, "by": by, "made_at": "2026-12-14T10:00:00Z"}
    if reason is not None:
        out["reason"] = reason
    return out


def proposal(taken_by=PERSON_B):
    return {"schema": "phase-proposal/1", "id": "prop-4",
            "source": {"file": "owner-notes.md", "text": OWNER_LINES[1], "line": 2, "sha256": sha_bytes(OWNER_TEXT.encode())},
            "becomes": {"library": "plans", "id": "P-4", "kind": "step", "text": "Check for stale accounts"}, "by": PERSON_A,
            "taken_by": taken_by}


def outcome(item_row):
    return {"schema": "phase-outcome/1", "item": {"library": "plans", "id": item_row["id"], "sha256": item_row["sha256"]},
            "document": sha("a document hash"), "result": "done-differently", "what": "Used a form of one page",
            "values": [{"measure": "form-length", "value": 1, "unit": "pages", "how": "counted by hand"}],
            "evidence": [sha("an evidence file"), "notes:3"], "by": PERSON_A, "made_at": "2026-12-09T10:00:00Z"}


def issue(item_row):
    return {"schema": "phase-issue/1", "item": {"library": "plans", "id": item_row["id"], "sha256": item_row["sha256"]},
            "phase": "plans", "kind": "unclear", "what": "The step does not say who reviews", "by": PERSON_A,
            "made_at": "2026-12-09T11:00:00Z"}


def world(folder):
    """Writes every file of both cycles under `folder`. Returns a namespace dict: the documents, their data, the paths."""
    w = {}
    g1, g1text = goals("2026-12-01T09:00:00Z", "Keep the intake form short")
    g2, g2text = goals("2026-12-10T09:00:00Z", "Keep the intake form to one page")
    w["g1"], w["g2"] = g1, g2
    w["g1_path"] = write_doc(folder, g1, g1text)
    w["g2_path"] = write_doc(folder, g2, g2text)
    w["catalogue_path"] = write(folder, "catalogue-hunt.json", CATALOGUE)
    w["catalogue_hash"] = sha(CATALOGUE)
    w["text_path"] = write(folder, "owner-notes.md", OWNER_TEXT)
    w["text_hash"] = sha_bytes(OWNER_TEXT.encode())
    # first cycle
    a = base("plans", "0.1.0", "2026-12-08T09:00:00Z")
    a["built_from"] = [row("GOALS_20261201T090000Z.md", "phase-document", g1["sha256"]),
                       row("catalogue-hunt.json", "catalogue", w["catalogue_hash"]),
                       row("owner-notes.md", "text", w["text_hash"])]
    a["items"] = [item("P-1", "step", "Shorten the intake form", [(g1["sha256"], "G-1")]),
                  item("P-2", "step", "Review the log each week", [(g1["sha256"], "G-2")]),
                  item("P-3", "step", "Use the existing hunt plan for the intake log", [(w["catalogue_hash"], "HP-1")],
                       recommended=True, because="the catalogue already holds a plan for it")]
    a["assumptions"] = [{"id": "AS-1", "text": "One role reviews the log", "stands_for": "who reviews the log"}]
    a["gaps"] = [{"id": "GP-1", "text": "Nobody has said which role reviews the log", "closes": "A person names the role", "for": "person"},
                 {"id": "GP-2", "text": "Where the intake log lives is not known", "closes": "PATH answers question Q-1", "for": "path",
                  "question": "Q-1"},
                 {"id": "GP-3", "text": "2 lines of the owner's text were turned into nothing",
                  "closes": "A person proposes what each line becomes", "for": "person"}]
    a["for_a_person"] = [{"kind": "gap", "id": "GP-1", "text": "Nobody has said which role reviews the log. To close it: A person names the role"},
                         {"kind": "gap", "id": "GP-3", "text": "2 lines of the owner's text were turned into nothing. To close it: A person proposes what each line becomes"}]
    a["asked"] = [{"id": "Q-1", "module": "path", "question": "Where does the intake log live?"}]
    a["suggested_timing"] = [{"label": "suggestion", "text": "Review the log on the first Monday of each month"}]
    a, atext = finish(a)
    w["a"] = a
    w["a_path"] = write_doc(folder, a, atext)
    # second cycle
    p1, p2, p3 = a["items"]
    d1 = decision("P-3", p3["sha256"], did="dec-retire")
    d2 = decision("P-2", p2["sha256"], by=MODEL_A, did="dec-model")
    w["d1"], w["d2"], w["prop"] = d1, d2, proposal()
    w["d1_path"] = write(folder, "decision-retire.json", d1)
    w["d2_path"] = write(folder, "decision-model.json", d2)
    w["prop_path"] = write(folder, "proposal-stale-check.json", w["prop"])
    lessons = os.path.join(folder, "lessons")
    write(lessons, "lesson-0001.json", lesson(1))
    write(lessons, "lesson-0002.json", lesson(2))
    w["lessons_path"] = lessons
    w["lessons_hash"] = sha(sorted([["lesson-0001.json", sha(lesson(1))], ["lesson-0002.json", sha(lesson(2))]]))
    w["answer_path"] = write(folder, "answer-q1.json", ANSWER)
    w["answer_hash"] = sha(ANSWER)
    h = lambda r: sha(r)
    b = base("plans", "0.1.0", "2026-12-15T09:00:00Z")
    b["built_from"] = ([row(doc_name(a), "phase-document", a["sha256"]),
                       row("GOALS_20261210T090000Z.md", "phase-document", g2["sha256"]),
                       row("owner-notes.md", "text", w["text_hash"]),
                       row("proposal-stale-check.json", "record", h(w["prop"])),
                       row("decision-retire.json", "record", h(d1)),
                       row("decision-model.json", "record", h(d2)),
                       row("lessons", "folder", w["lessons_hash"], members=2),
                       row("answer-q1.json", "answer", w["answer_hash"])])
    b["revised_from"] = {"name": doc_name(a), "sha256": a["sha256"]}
    n1 = item("P-1", "step", "Shorten the intake form to one page", [(g2["sha256"], "G-1")])
    n3 = dict(copy.deepcopy(p3), state="retired")
    n4 = item("P-4", "step", "Check for stale accounts", [(w["text_hash"], line_id(OWNER_LINES[1]))])
    b["items"] = [n1, copy.deepcopy(p2), n3, n4]
    b["assumptions"] = copy.deepcopy(a["assumptions"])
    b["gaps"] = [copy.deepcopy(a["gaps"][0]),
                 {"id": "GP-3", "text": "1 line of the owner's text was turned into nothing",
                  "closes": "A person proposes what it becomes", "for": "person"}]
    b["changes"] = [{"item": "P-1", "change": "changed", "cause": {"kind": "upstream-item", "input": g2["sha256"], "id": "G-1"}},
                    {"item": "P-3", "change": "retired", "cause": {"kind": "decision", "input": h(d1), "id": "dec-retire"}},
                    {"item": "P-4", "change": "added", "cause": {"kind": "proposal", "input": h(w["prop"]), "id": "prop-4"}}]
    b["proposed"] = [{"id": "PR-1", "item": "P-2", "change": "changed", "text": "a lesson suggests the weekly review be dropped",
                      "cause": {"kind": "lesson", "input": w["lessons_hash"], "id": "LRN-0001"}}]
    b["for_a_person"] = [{"kind": "gap", "id": "GP-1", "text": "Nobody has said which role reviews the log. To close it: A person names the role"},
                         {"kind": "gap", "id": "GP-3", "text": "1 line of the owner's text was turned into nothing. To close it: A person proposes what it becomes"},
                         {"kind": "decision", "id": "PR-1", "text": "Decide whether the weekly review is dropped (PR-1)"}]
    b["asked"] = copy.deepcopy(a["asked"])
    b["answers"] = [{"asked": "Q-1", "input": w["answer_hash"]}]
    b["read"] = [{"kind": "decision", "input": h(d1), "id": "dec-retire", "effect": "applied"},
                 {"kind": "decision", "input": h(d2), "id": "dec-model", "effect": "counts-for-nothing"},
                 {"kind": "lesson", "input": w["lessons_hash"], "id": "LRN-0001", "effect": "nothing-to-change"},
                 {"kind": "lesson", "input": w["lessons_hash"], "id": "LRN-0002", "effect": "nothing-to-change"}]
    b["unused"] = [{"name": "decision-model.json", "why": "counts for nothing: no list of authorized actions was handed in", "fault": False}]
    b["suggested_timing"] = copy.deepcopy(a["suggested_timing"])
    b, btext = finish(b)
    w["b"] = b
    w["b_path"] = write_doc(folder, b, btext)
    w["a_text"], w["b_text"] = atext, btext
    w["b_inputs"] = [w["a_path"], w["g2_path"], w["text_path"], w["prop_path"], w["d1_path"], w["d2_path"],
                     w["lessons_path"], w["answer_path"]]
    w["a_inputs"] = [w["g1_path"], w["catalogue_path"], w["text_path"]]
    w["records"] = {"outcome": outcome(p1), "issue": issue(p1), "proposal": w["prop"], "decision": d1}
    return w


def mutate_doc(d, fn, rehash=True):
    """A deep copy with fn(copy) applied; the data hash is made right again unless told otherwise (text is left alone)."""
    out = copy.deepcopy(d)
    fn(out)
    if rehash:
        out.pop("sha256", None)
        out["sha256"] = sha(out)
    return out


def rehash_item(it):
    it["sha256"] = item_sha(it)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()

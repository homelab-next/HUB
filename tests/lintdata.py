"""Clean phase documents, inputs and records built by hand from docs/contract-17.md, for the checker's tests.

It calls no hublib module: the canonical JSON, the hashes and the text a document shows are stated again here, so this
file and hublib/lint.py are two readings of the contract. The content is invented and generic: roles, not persons.

The one place a test makes a temporary folder is `tmp`; it registers the removal of exactly that folder."""
import copy
import hashlib
import json
import os
import shutil
import tempfile

LABEL = "json phase-document/1"


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(value):
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def tmp(case):
    """A new folder of this test's own, removed by its exact path when the test ends."""
    base = "/dev/shm" if os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK) else None
    path = tempfile.mkdtemp(prefix="hublint-", dir=base)
    case.addCleanup(shutil.rmtree, path, True)
    return path


# ---- items and documents ---------------------------------------------------------------------------------------------

def item_sha(kind, text, ids):
    return sha({"kind": kind, "text": text, "rests_on": sorted(set(ids))})


def item(iid, kind, text, rests=(), state="current", **extra):
    rows = [{"input": h, "id": i} for h, i in rests]
    out = {"id": iid, "kind": kind, "text": text, "state": state, "rests_on": rows,
           "sha256": item_sha(kind, text, [i for _, i in rests])}
    out.update(extra)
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
    """The text above the block. The data's own sha256 and text_sha256 are never shown."""
    L = [d["headline"], "", "## Needs a person", ""]
    L += ["- " + r["line"] for r in d["for_a_person"]] or ["Nothing waits on a person."]
    L += ["", "## What to do", "", "Legend: every row is a step. A recommendation says why. State is current unless shown.", ""]
    rows = []
    for it in d["items"]:
        text = it["text"] + (f" (recommended: {it['because']})" if it.get("recommended") else "")
        rows.append([it["id"], it["kind"], text, it["state"]])
    L += table(["Id", "Kind", "Step", "State"], rows)
    L += ["", "## Assumptions", ""]
    L += table(["Id", "Assumed", "Stands in for"], [[a["id"], a["text"], a["stands_in_for"]] for a in d["assumptions"]]) \
        if d["assumptions"] else ["None."]
    L += ["", "## Gaps", ""]
    L += table(["Id", "Gap", "What would close it", "For"], [[g["id"], g["text"], g["closes"], g["for"]] for g in d["gaps"]]) \
        if d["gaps"] else ["None."]
    L += ["", "## What changed since the last one", ""]
    if d["changes"]:
        L += ["### Applied", ""]
        L += table(["Item", "Change", "Cause"], [[c["id"], c["change"], f"{c['cause']['kind']} {c['cause']['ref']}"] for c in d["changes"]])
    if d["proposed"]:
        L += ["", "### Proposed, not applied", ""]
        L += table(["Id", "Item", "Change", "Because"], [[p["id"], p["item"], p["change"], p["because"]] for p in d["proposed"]])
    if not d["changes"] and not d["proposed"]:
        L += ["Nothing changed."]
    L += ["", "## Asked of other modules", ""]
    done = {a["asked"] for a in d["answers"]}
    L += table(["Id", "Module", "Question", "Answer"], [[q["id"], q["module"], q["question"], "came back" if q["id"] in done else "none"]
                                                       for q in d["asked"]]) if d["asked"] else ["None."]
    L += ["", "## What it was built from", "", f"Made by {d['library']} {d['version']}; case {d['case']}.", ""]
    L += table(["Input", "Kind", "Hash"], [[b["name"], b["kind"], b["sha256"]] for b in d["built_from"]]) if d["built_from"] else ["No inputs."]
    if d["revised_from"]:
        L += ["", f"Revised from {d['revised_from']['name']} ({d['revised_from']['sha256']})."]
    for x in d["read"]:
        L += ["", f"- Read {x['kind']} {x['ref']}: {x['done']}"] if x is d["read"][0] else [f"- Read {x['kind']} {x['ref']}: {x['done']}"]
    for x in d["unused"]:
        L += [f"- Not used: {x['name']}: {x['why']}"]
    for x in d["suggested_timing"]:
        L += [f"- Suggestion: {x['text']}"]
    L += ["", "## Data"]
    return "\n".join(L)


def finish(d):
    """Hashes the data, with the text's hash inside it. Returns (data, text)."""
    d = copy.deepcopy(d)
    d.pop("sha256", None)
    d.pop("text_sha256", None)
    text = render(d)
    d["text_sha256"] = sha_bytes(text.rstrip().encode("utf-8"))
    d["sha256"] = sha(d)
    return d, text


def md(d, text=None):
    if text is None:
        text = render(d)
    return text + "\n\n```" + LABEL + "\n" + json.dumps(d, indent=1, sort_keys=True, ensure_ascii=False) + "\n```\n"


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
ANSWER_TEXT = "The intake log lives in the shared case store.\n"
CATALOGUE = {"schema": "library-catalogue/1", "library": "hunt", "version": "0.1.0",
             "items": [{"id": "HP-1", "kind": "plan", "title": "Intake log hunt plan"}]}
PERSON_A, PERSON_B, MODEL_A = "person:role-a", "person:role-b", "model:drafter-a"


def goals(made_at, form_text):
    d = base("goals", "0.1.0", made_at, headline="The goals of the intake effort. It asks nothing of the reader.")
    d["items"] = [item("G-1", "objective", form_text), item("G-2", "objective", "Review the log weekly")]
    return finish(d)


def lesson(n):
    return {"schema": "lesson-example/1", "id": f"LRN-000{n}", "text": f"What was learned, number {n}."}


def decision(iid, item_sha_value, word="accept", by=PERSON_A, reason=None):
    out = {"schema": "phase-decision/1", "about": {"library": "plans", "id": iid, "sha256": item_sha_value},
           "decision": word, "by": by, "made_at": "2026-12-14T10:00:00Z"}
    if reason is not None:
        out["reason"] = reason
    return out


def proposal(taken_by=PERSON_B):
    return {"schema": "phase-proposal/1",
            "source": {"name": "owner-notes.md", "text": OWNER_LINES[1], "line": 2, "sha256": sha_bytes(OWNER_TEXT.encode())},
            "becomes": {"id": "P-4", "kind": "step", "text": "Check for stale accounts"}, "by": PERSON_A, "taken_by": taken_by}


def outcome(item_row):
    return {"schema": "phase-outcome/1", "item": {"library": "plans", "id": item_row["id"], "sha256": item_row["sha256"]},
            "document": sha("a document hash"), "result": "done-differently", "what": "Used a form of one page",
            "values": [{"measure": "form-length", "value": 1, "unit": "pages", "how": "counted by hand"}],
            "evidence": [sha("an evidence file"), "notes-3"], "by": PERSON_A, "made_at": "2026-12-09T10:00:00Z"}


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
    with open(w["catalogue_path"], "rb") as fh:
        w["catalogue_hash"] = sha_bytes(fh.read())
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
    a["assumptions"] = [{"id": "AS-1", "text": "One role reviews the log", "stands_in_for": "who reviews the log"}]
    a["gaps"] = [{"id": "GP-1", "text": "Nobody has said which role reviews the log", "closes": "A person names the role", "for": "person"},
                 {"id": "GP-2", "text": "Where the intake log lives is not known", "closes": "PATH answers question Q-1", "for": "path"},
                 {"id": "GP-3", "text": "2 lines of the owner's text were turned into nothing",
                  "closes": "A person proposes what each line becomes", "for": "person"}]
    a["for_a_person"] = [{"kind": "gap", "id": "GP-1", "line": "Name the role that reviews the log (GP-1)"},
                         {"kind": "gap", "id": "GP-3", "line": "Say what 2 lines of the owner's text should become (GP-3)"}]
    a["asked"] = [{"id": "Q-1", "module": "path", "question": "Where does the intake log live?"}]
    a["suggested_timing"] = [{"label": "suggestion", "text": "Review the log on the first Monday of each month"}]
    a, atext = finish(a)
    w["a"] = a
    w["a_path"] = write_doc(folder, a, atext)
    # second cycle
    p1, p2, p3 = a["items"]
    d1 = decision("P-3", p3["sha256"])
    d2 = decision("P-2", p2["sha256"], by=MODEL_A)
    w["d1"], w["d2"], w["prop"] = d1, d2, proposal()
    w["d1_path"] = write(folder, "decision-retire.json", d1)
    w["d2_path"] = write(folder, "decision-model.json", d2)
    w["prop_path"] = write(folder, "proposal-stale-check.json", w["prop"])
    lessons = os.path.join(folder, "lessons")
    write(lessons, "lesson-0001.json", lesson(1))
    write(lessons, "lesson-0002.json", lesson(2))
    w["lessons_path"] = lessons
    listing = [["lesson-0001.json", sha_bytes(json.dumps(lesson(1), sort_keys=True, ensure_ascii=False).encode())],
               ["lesson-0002.json", sha_bytes(json.dumps(lesson(2), sort_keys=True, ensure_ascii=False).encode())]]
    w["lessons_hash"] = sha(sorted(listing))
    w["answer_path"] = write(folder, "answer-q1.txt", ANSWER_TEXT)
    w["answer_hash"] = sha_bytes(ANSWER_TEXT.encode())
    h = lambda r: sha(r)
    b = base("plans", "0.1.0", "2026-12-15T09:00:00Z")
    b["built_from"] = [row(doc_name(a), "phase-document", a["sha256"]),
                       row("GOALS_20261210T090000Z.md", "phase-document", g2["sha256"]),
                       row("owner-notes.md", "text", w["text_hash"]),
                       row("proposal-stale-check.json", "family-record", h(w["prop"])),
                       row("decision-retire.json", "family-record", h(d1)),
                       row("decision-model.json", "family-record", h(d2)),
                       row("lessons", "folder", w["lessons_hash"], members=2),
                       row("answer-q1.txt", "answer", w["answer_hash"])]
    b["revised_from"] = {"name": doc_name(a), "sha256": a["sha256"]}
    n1 = item("P-1", "step", "Shorten the intake form to one page", [(g2["sha256"], "G-1")])
    n3 = dict(copy.deepcopy(p3), state="retired")
    n4 = item("P-4", "step", "Check for stale accounts")
    b["items"] = [n1, copy.deepcopy(p2), n3, n4]
    b["assumptions"] = copy.deepcopy(a["assumptions"])
    b["gaps"] = [copy.deepcopy(a["gaps"][0]),
                 {"id": "GP-3", "text": "1 line of the owner's text was turned into nothing",
                  "closes": "A person proposes what it becomes", "for": "person"}]
    b["changes"] = [{"id": "P-1", "change": "changed", "cause": {"kind": "upstream-item", "input": g2["sha256"], "ref": "G-1"}},
                    {"id": "P-3", "change": "retired", "cause": {"kind": "decision", "input": h(d1), "ref": "P-3"}},
                    {"id": "P-4", "change": "added", "cause": {"kind": "taken-proposal", "input": h(w["prop"]), "ref": "P-4"}}]
    b["proposed"] = [{"id": "PR-1", "item": "P-2", "change": "changed", "because": "a lesson suggests the weekly review be dropped",
                      "cause": {"kind": "lesson", "input": w["lessons_hash"], "ref": "LRN-0001"}}]
    b["for_a_person"] = [{"kind": "gap", "id": "GP-1", "line": "Name the role that reviews the log (GP-1)"},
                         {"kind": "gap", "id": "GP-3", "line": "Say what 1 line of the owner's text should become (GP-3)"},
                         {"kind": "proposal", "id": "PR-1", "line": "Decide whether the weekly review is dropped (PR-1)"}]
    b["asked"] = copy.deepcopy(a["asked"])
    b["answers"] = [{"asked": "Q-1", "sha256": w["answer_hash"]}]
    b["read"] = [{"kind": "decision", "ref": "P-3", "done": "retired the item"},
                 {"kind": "lesson", "ref": "LRN-0001", "done": "proposed dropping the weekly review (PR-1)"},
                 {"kind": "lesson", "ref": "LRN-0002", "done": "read; changes nothing"}]
    b["unused"] = [{"name": "decision-model.json", "why": "a decision by a model counts for nothing"}]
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
    it["sha256"] = item_sha(it["kind"], it["text"], [r["id"] for r in it["rests_on"]])


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()

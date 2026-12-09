"""The small invented case the reference module and the shipped examples are made from: an owner's text, three proposals (one by a
model and not taken), a cycle, two outcomes, an issue, two decisions (one by a model, so it counts for nothing, and one by a person) and a second cycle. Roles, not persons; nothing real."""
import re
import subprocess
import sys
from pathlib import Path

from hublib import phasedoc, records

HERE = Path(__file__).resolve().parent
REFMOD = HERE / "refmod.py"
CASE = "C-0001"
T0, T1, T2, T3 = "2026-12-10T09:00:00Z", "2026-12-08T09:00:00Z", "2026-12-15T09:00:00Z", "2026-12-22T09:00:00Z"
OWNER = """The weekly report must say where its figures come from.
Check the weekly figures against the source list.
Ask the owner of the source list to confirm it.
Archive the old report after the review.
The mission is to be quick.
"""
LINES = {"check": 2, "ask": 3, "archive": 4}


def proposal(line, text, by, taken_by, becomes_text, ident=None, pid="prop"):
    form = records.form("proposal", library="notes", file="owner.txt", text=text, line=line)
    form = form.replace('by = "person:"', f'by = "{by}"').replace('taken_by = ""', f'taken_by = "{taken_by}"')
    form = form.replace('kind = ""', 'kind = "note"').replace('text = ""', f'text = "{becomes_text}"')
    form = form.replace('id = ""   # a plain token', f'id = "{pid}"   # a plain token', 1)
    if ident:
        form = form.replace('id = ""   # optional', f'id = "{ident}"   # optional')
    return form


def write_cycle1(folder, ask_text="Ask the owner of the source list to confirm it."):
    """owner.txt and the three proposals; the ask proposal's note text can be changed for the second cycle."""
    folder = Path(folder)
    (folder / "proposals").mkdir(parents=True, exist_ok=True)
    (folder / "owner.txt").write_text(OWNER, encoding="utf-8")
    lines = OWNER.splitlines()
    for name, key, by, taken, text in (
            ("proposal-1.toml", "check", "person:analyst-1", "person:lead-1", "Check the weekly figures against the source list."),
            ("proposal-2.toml", "ask", "person:analyst-1", "person:lead-1", ask_text),
            ("proposal-3.toml", "archive", "model:drafter", "", "Archive the old report.")):
        (folder / "proposals" / name).write_text(proposal(LINES[key], lines[LINES[key] - 1], by, taken, text, pid=f"prop-{key}"), encoding="utf-8")
    return [folder / "owner.txt", folder / "proposals"]


def run_phase(args):
    done = subprocess.run([sys.executable, "-B", str(REFMOD), "phase", *map(str, args)], capture_output=True,
                          env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"}, timeout=120)
    if done.returncode not in (0, 3):
        raise RuntimeError(done.stderr.decode("utf-8", "replace")[:300])
    return done.returncode


def lessons_folder(folder):
    """A LEARN-shaped document with three lessons, as LEARN writes its proposals (state `proposed`, `for` the module that receives it): PRP-0001
    and PRP-0003 are for `notes`, PRP-0002 is for `plans`; and a person's decision to accept PRP-0001. The receiving module turns each lesson
    for it into its own proposed row; the decision applies the one it is about."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    texts = (("PRP-0001", "notes", "Say where the report's figures come from, in its first line."),
             ("PRP-0002", "plans", "Look again at the order of the steps."),
             ("PRP-0003", "notes", "Ask who reads the weekly report."))
    items = [phasedoc.new_item(ident, "proposal", text, state="proposed", for_=target, carried=True, asks="change") for ident, target, text in texts]
    items.append(phasedoc.new_item("LED-0001", "lead", "Look into who reads the weekly report.", for_="notes", carried=True, asks="attention"))     # 5.2 H1: read, not decided
    for item in items:
        item["sha256"] = phasedoc.item_sha256(item)
    rows = [{"id": i["id"], "item": None, "change": "added", "text": i["text"], "carried": True,
             "cause": {"kind": "proposal", "input": "5" * 64, "id": "lesson-proposal", "name": "proposal.toml"}} for i in items if i["kind"] == "proposal"]
    made = phasedoc.make({"library": "learn", "version": "0.1.0", "case": CASE, "made_at": T0, "headline": "Four items: three for notes, one for plans.",
                          "built_from": [], "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": rows,
                          "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []})
    (folder / phasedoc.file_name("learn", T0)).write_text(made, encoding="utf-8")
    form = records.form("decision", library="learn", id="PRP-0001", sha256=items[0]["sha256"])
    form = fill(form, **{'id = ""   # a plain token': 'id = "dec-learn-1"   # a plain token', 'decision = ""': 'decision = "accept"', 'by = "person:"': 'by = "person:lead-1"',
                         'made_at = ""': 'made_at = "2026-12-14T10:00:00Z"'})
    (folder / "decision-learn-1.toml").write_text(form, encoding="utf-8")
    return folder


def bare(form):
    """The form without its ready `id` (E9): the example records of the case are written without the optional `id`, so that a cause names each by its hash."""
    return re.sub(r'^id = "(?:out|iss)-[0-9a-f]{8}".*\n', "", form, flags=re.M)


def fill(form, **words):
    for old, new in words.items():
        form = form.replace(old, new, 1)
    return form


def build(case_folder):
    """Make the whole case into case_folder by running the code: cycle 1, the records written back, cycle 2."""
    case_folder = Path(case_folder)
    case_folder.mkdir(parents=True, exist_ok=True)
    work = case_folder / "proposals"
    inputs = write_cycle1(case_folder)
    run_phase([*inputs, "--case", CASE, "--made-at", T1, "--out", case_folder])
    first_path = case_folder / phasedoc.file_name("notes", T1)
    first = phasedoc.parse(first_path)[0]
    items = {i["id"]: i for i in first["items"]}
    by_text = {i["text"]: i for i in first["items"]}
    check, ask, archive = (by_text["Check the weekly figures against the source list."],
                           by_text["Ask the owner of the source list to confirm it."], by_text["Archive the old report."])
    hub = case_folder / "hub"
    hub.mkdir(exist_ok=True)
    stamp = lambda t: {'by = "person:"': 'by = "person:operator"', 'made_at = ""': f'made_at = "{t}"'}
    (hub / "outcome-1.toml").write_text(fill(bare(records.form("outcome", library="notes", id=check["id"], sha256=check["sha256"],
                                                          document=first["sha256"])), **{'result = ""': 'result = "done"', **stamp("2026-12-10T14:00:00Z")}), encoding="utf-8")
    (hub / "outcome-2.toml").write_text(fill(bare(records.form("outcome", library="notes", id=ask["id"], sha256=ask["sha256"],
                                                          document=first["sha256"])),
                                             **{'result = ""': 'result = "partly"', 'what = ""': 'what = "asked, no reply yet"',
                                                **stamp("2026-12-10T15:00:00Z")}), encoding="utf-8")
    (hub / "issue-1.toml").write_text(fill(bare(records.form("issue", library="notes", id=ask["id"], sha256=ask["sha256"], phase="notes")),
                                           **{'kind = ""': 'kind = "unclear"', 'what = ""': 'what = "it is not clear who the owner is"',
                                              **stamp("2026-12-10T15:30:00Z")}), encoding="utf-8")
    (hub / "decision-1.toml").write_text(fill(records.form("decision", library="notes", id=archive["id"], sha256=archive["sha256"]),
                                              **{'id = ""   # a plain token': 'id = "dec-1"   # a plain token', 'decision = ""': 'decision = "accept"', 'by = "person:"': 'by = "model:reviewer-bot"',
                                                 'made_at = ""': 'made_at = "2026-12-12T10:00:00Z"'}), encoding="utf-8")
    (hub / "decision-2.toml").write_text(fill(records.form("decision", library="notes", id=archive["id"], sha256=archive["sha256"]),
                                              **{'id = ""   # a plain token': 'id = "dec-2"   # a plain token', 'decision = ""': 'decision = "accept"',
                                                 'by = "person:"': 'by = "person:lead-1"', 'made_at = ""': 'made_at = "2026-12-13T10:00:00Z"',
                                                 '# proposal = ""   # the ID': f'proposal = "{archive["id"]}"   # the ID'}), encoding="utf-8")
    write_cycle1(case_folder, ask_text="Ask the owner of the source list to confirm it, in writing.")
    lessons = lessons_folder(case_folder / "lessons")                  # E1: lessons for the module reach it, and a person's decision about one applies
    run_phase([case_folder / "owner.txt", work, hub, lessons, first_path, "--case", CASE, "--made-at", T2, "--out", case_folder])
    # a third cycle that starts fresh (C8): the "ask" note is not taken up again, so the new document says it left it out
    later = case_folder / "proposals-later"
    later.mkdir(exist_ok=True)
    for name in ("proposal-1.toml", "proposal-3.toml"):
        (later / name).write_text((work / name).read_text(encoding="utf-8"), encoding="utf-8")
    second_path = case_folder / phasedoc.file_name("notes", T2)
    run_phase([case_folder / "owner.txt", later, hub, second_path, "--supersede", "--case", CASE, "--made-at", T3, "--out", case_folder])
    return items


# ---------------------------------------------------------------- the complete minimal example of docs/adopting.md
LEDGER = 'schema = "eval-ledger/1"\nguide = "' + "0" * 64 + '"\n\n[[row]]\nrow = "ROW-notes-NOTE-001"\nitem = "NOTE-001"\nscore = "partly"\n'


def minimal_example(folder):
    """(the ledger file's text, the document's text): a module `notes` handed a folder `records` that holds one ledger. The document shows a
    legend item, a `shown` column, a `measure`, a `lane`, `for`, a `member` and a cause that names a record. `docs/adopting.md` holds both;
    tests/test_docs.py compares them."""
    from hublib import inputs
    folder = Path(folder)
    (folder / "records").mkdir(parents=True, exist_ok=True)
    ledger = folder / "records" / "ledger.toml"
    ledger.write_text(LEDGER, encoding="utf-8")
    found = inputs.read_all([folder / "records"])
    top = found.items[0]
    member = top.children[0].sha256
    note = phasedoc.new_item("NOTE-001", "note", "Look again at the first note.", for_="plans",
                             rests_on=[{"input": top.sha256, "id": "ROW-notes-NOTE-001", "member": member}],
                             shown=[{"label": "Success", "text": "Five reports sent."}],
                             beside=[{"label": "Score", "text": "partly", "input": member, "id": "ROW-notes-NOTE-001"}],
                             concerns=["hunt:T1059", "reporting"],
                             measure={"id": "M-01", "kind": "mop", "indicator": "reports sent", "target": {"op": "at-least", "value": 5},
                                      "target_in_words": None})
    word = phasedoc.new_item("WORD-read", "word", "A note marked proposed waits for a person: take it or leave it.", legend=True)
    proposed = phasedoc.new_item("NOTE-002", "note", "Retire the first note.", state="proposed", lane="Waits for a person")
    row = {"id": "NOTE-002", "item": None, "change": "added", "text": "Retire the first note.",
           "cause": {"kind": "ledger-row", "input": member, "id": "ROW-notes-NOTE-001", "name": "ledger.toml"}}
    data = {"library": "notes", "version": "0.1.0", "case": "C-1", "made_at": T1, "headline": "One note to look at again; one waits for a person.",
            "built_from": found.built_from(), "revised_from": None, "items": [note, proposed, word], "assumptions": [], "gaps": [],
            "changes": [], "proposed": [row], "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []}
    return LEDGER, phasedoc.make(data)


# ---------------------------------------------------------------- the three ways to continue: revise, incorporate, supersede (C8)
LEDGER_DONE = LEDGER.replace('score = "partly"', 'score = "done"')
FIRST = "NOTES_20261208T090000Z.md"
PLANS = "PLANS_20261208T090000Z.md"


def _made(items, built, **over):
    data = {"library": "notes", "version": "0.1.0", "case": "C-1", "made_at": T1, "headline": "", "built_from": built, "revised_from": None,
            "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [],
            "unused": [], "suggested_timing": []}
    data.update(over)
    return phasedoc.make(data)


def mode_examples(folder):
    """The three ways a module continues from an earlier document, each minimal, made by the code. Returns {mode: (the input files
    {name: text}, the document's name, the document's text)}; `docs/adopting.md` holds them and tests/test_docs.py compares."""
    from hublib import inputs
    folder = Path(folder)
    (folder / "ledger.toml").write_text(LEDGER, encoding="utf-8")
    held1 = inputs.read_all([folder / "ledger.toml"]).items[0].sha256
    row1 = {"input": held1, "id": "ROW-notes-NOTE-001"}
    one = phasedoc.new_item("NOTE-001", "note", "Look again at the first note.", rests_on=[row1])
    two = phasedoc.new_item("NOTE-002", "note", "Send the weekly report.")
    (folder / FIRST).write_text(_made([one, two], inputs.read_all([folder / "ledger.toml"]).built_from(),
                                      headline="Two notes to act on."), encoding="utf-8")
    first = phasedoc.parse(folder / FIRST)[0]
    out = {}
    # revise: the ledger now says the first note is done; the document is the next one of the module
    (folder / "ledger.toml").write_text(LEDGER_DONE, encoding="utf-8")
    held2 = inputs.read_all([folder / "ledger.toml"]).items[0].sha256
    built = inputs.read_all([folder / "ledger.toml", folder / FIRST]).built_from()
    retired = phasedoc.new_item("NOTE-001", "note", "Look again at the first note.", state="retired", rests_on=[row1],
                                beside=[{"label": "Score", "text": "done", "input": held2, "id": "ROW-notes-NOTE-001"}])
    text = _made([retired, two], built, headline="The first note is done; one note is left.", made_at=T2,
                 revised_from={"name": FIRST, "sha256": first["sha256"]},
                 changes=[{"item": "NOTE-001", "change": "retired", "cause": {"kind": "ledger-row", "input": held2, "id": "ROW-notes-NOTE-001", "name": "ledger.toml"}}])
    out["revise"] = ({"ledger.toml": LEDGER_DONE, FIRST: (folder / FIRST).read_text(encoding="utf-8")}, phasedoc.file_name("notes", T2), text)
    # supersede: start fresh from the same two inputs; what was left out is listed
    kept = phasedoc.new_item("NOTE-002", "note", "Send the weekly report.", rests_on=[{"input": first["sha256"], "id": "NOTE-002"}])
    new = phasedoc.new_item("NOTE-003", "note", "Check the weekly figures.", rests_on=[{"input": held2, "id": "ROW-notes-NOTE-001"}])
    text = _made([kept, new], built, headline="One note carried, one new; one left out.", made_at=T3,
                 supersedes={"name": FIRST, "sha256": first["sha256"]},
                 not_carried=[{"item": "NOTE-001", "text": "Look again at the first note.", "why": "done-by-record", "by": "ROW-notes-NOTE-001"}])
    out["supersede"] = ({"ledger.toml": LEDGER_DONE, FIRST: (folder / FIRST).read_text(encoding="utf-8")}, phasedoc.file_name("notes", T3), text)
    # incorporate: a sibling plan's item is taken in; it says where it came from
    plan_item = phasedoc.new_item("PLN-0001", "item", "Publish the weekly report.")
    left_item = phasedoc.new_item("PLN-0002", "item", "Archive the old report.")
    plan = phasedoc.make({"library": "plans", "version": "0.1.0", "case": "C-1", "made_at": T1, "headline": "Two items to do.",
                          "built_from": [], "revised_from": None, "items": [plan_item, left_item], "assumptions": [], "gaps": [], "changes": [],
                          "proposed": [], "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []})
    (folder / PLANS).write_text(plan, encoding="utf-8")
    pdata = phasedoc.parse(folder / PLANS)[0]
    taken = phasedoc.new_item("NOTE-001", "note", "Publish the weekly report.", carried=True, rests_on=[{"input": pdata["sha256"], "id": "PLN-0001"}],
                              shown=[{"label": "From", "text": PLANS}])
    text = _made([taken], inputs.read_all([folder / PLANS]).built_from(), headline="One note, taken in from a plan; one item left out.",
                 incorporates=[{"name": PLANS, "sha256": pdata["sha256"]}],
                 not_taken_in=[{"from": pdata["sha256"], "item": "PLN-0002", "text": "Archive the old report.", "why": "serves-no-goal"}])
    out["incorporate"] = ({PLANS: plan}, phasedoc.file_name("notes", T1), text)
    return out

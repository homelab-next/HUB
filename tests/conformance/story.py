"""The small invented case the reference module and the shipped examples are made from: an owner's text, three proposals (one by a
model and not taken), a cycle, two outcomes, an issue, two decisions (one by a model, so it counts for nothing, and one by a person) and a second cycle. Roles, not persons; nothing real."""
import subprocess
import sys
from pathlib import Path

from hublib import phasedoc, records

HERE = Path(__file__).resolve().parent
REFMOD = HERE / "refmod.py"
CASE = "C-0001"
T1, T2 = "2026-12-08T09:00:00Z", "2026-12-15T09:00:00Z"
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
    (hub / "outcome-1.toml").write_text(fill(records.form("outcome", library="notes", id=check["id"], sha256=check["sha256"],
                                                          document=first["sha256"]), **{'result = ""': 'result = "done"', **stamp("2026-12-10T14:00:00Z")}), encoding="utf-8")
    (hub / "outcome-2.toml").write_text(fill(records.form("outcome", library="notes", id=ask["id"], sha256=ask["sha256"],
                                                          document=first["sha256"]),
                                             **{'result = ""': 'result = "partly"', 'what = ""': 'what = "asked, no reply yet"',
                                                **stamp("2026-12-10T15:00:00Z")}), encoding="utf-8")
    (hub / "issue-1.toml").write_text(fill(records.form("issue", library="notes", id=ask["id"], sha256=ask["sha256"], phase="notes"),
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
    run_phase([case_folder / "owner.txt", work, hub, first_path, "--case", CASE, "--made-at", T2, "--out", case_folder])
    return items


# ---------------------------------------------------------------- the complete minimal example of docs/adopting.md
LEDGER = 'schema = "eval-ledger/1"\nguide = "' + "0" * 64 + '"\n\n[[row]]\nrow = "ROW-notes-NOTE-001"\nitem = "NOTE-001"\nscore = "partly"\n'


def minimal_example(folder):
    """(the ledger file's text, the document's text): a module `notes` handed one ledger. The document shows a legend item, a `shown`
    column, a `measure` and a cause that names a record. `docs/adopting.md` holds both; tests/test_docs.py compares them."""
    from hublib import inputs
    folder = Path(folder)
    ledger = folder / "ledger.toml"
    ledger.write_text(LEDGER, encoding="utf-8")
    found = inputs.read_all([ledger])
    held = found.items[0].sha256
    note = phasedoc.new_item("NOTE-001", "note", "Look again at the first note.", rests_on=[{"input": held, "id": "ROW-notes-NOTE-001"}],
                             shown=[{"label": "For", "text": "plans"}, {"label": "Success", "text": "Five reports sent."}],
                             measure={"id": "M-01", "kind": "mop", "indicator": "reports sent", "target": {"op": "at-least", "value": 5},
                                      "target_in_words": None})
    word = phasedoc.new_item("WORD-read", "word", "A note marked proposed waits for a person: take it or leave it.", legend=True)
    proposed = phasedoc.new_item("NOTE-002", "note", "Retire the first note.", state="proposed")
    row = {"id": "NOTE-002", "item": None, "change": "added", "text": "Retire the first note.",
           "cause": {"kind": "ledger-row", "input": held, "id": "ROW-notes-NOTE-001", "name": "ledger.toml"}}
    data = {"library": "notes", "version": "0.1.0", "case": "C-1", "made_at": T1, "headline": "One note to look at again; one waits for a person.",
            "built_from": found.built_from(), "revised_from": None, "items": [note, proposed, word], "assumptions": [], "gaps": [],
            "changes": [], "proposed": [row], "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []}
    return LEDGER, phasedoc.make(data)

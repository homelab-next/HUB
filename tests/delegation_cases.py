"""The scene of revision 6 (docs/revision-6.md), made once in a folder and varied one thing at a time: a lesson from LEARN for the reference module
(`notes`), a first document with the row the lesson made, a list of authorized actions, a level, and a decision about the lesson. Shared by the
tests of the rule (`counts`), of the two checkers and of the hub's verbs. Every name is invented."""
import copy
import json
import subprocess
import sys

from hublib import inputs, phasedoc, records, registry
from .conformance import refmod, story
from .support import write

REFMOD = [sys.executable, "-B", str(story.REFMOD)]
LEGEND_ID = refmod.LEGEND[0]
T1, T2 = "2026-12-14T09:00:00Z", "2026-12-16T09:00:00Z"
DECIDED = "2026-12-15T09:00:00Z"
LESSON, ROLE = "PRP-0001", "loop-manager"
ABOUT = {"library": "notes", "kind": "note", "change": "add-prerequisite"}          # the item the row concerns, as the module reads it

ACTION = {"id": "ACT-01", "what": "Accept a lesson that adds a prerequisite", "decision": "accept", "library": "notes", "about_kind": "note",
          "change": "add-prerequisite", "role": ROLE, "from_level": "routine", "tell": "now", "checked_by": "hub decide check"}
LIST = {"schema": "hub-actions/1", "id": "ACTIONS-0001", "issued_by": "person:owner", "made_at": "2026-12-01T09:00:00Z",
        "levels": ["routine", "raised", "emergency"], "action": [ACTION]}
LEVEL = {"schema": "hub-level/1", "id": "LEVEL-0001", "level": "routine", "set_by": "person:owner", "made_at": "2026-12-01T10:00:00Z"}
RESTRAINT = {"id": "RST-01", "what": "No delegate decides anything", "library": "*", "never": True, "checked_by": "hub decide check"}


def lesson_document(folder, concerns=None):
    """The LEARN-shaped document with one lesson for `notes`: it asks for a change and its `Change` row says `add-prerequisite`."""
    item = phasedoc.new_item(LESSON, "proposal", "Add a prerequisite to the weekly note.", state="proposed", for_="notes", asks="change",
                             shown=[{"label": "Change", "text": "add-prerequisite"}], concerns=concerns, carried=True)
    row = {"id": LESSON, "item": None, "change": "added", "text": item["text"], "carried": True,
           "cause": {"kind": "proposal", "input": "1" * 64, "id": "scene-proposal", "name": "proposal.toml"}}
    text = phasedoc.make({"library": "learn", "version": "0.1.0", "case": "C-0001", "made_at": T1, "headline": "One lesson for notes.", "built_from": [],
                          "revised_from": None, "items": [item], "assumptions": [], "gaps": [], "changes": [], "proposed": [row], "asked": [], "answers": [],
                          "read": [], "unused": [], "suggested_timing": []}, strict=False)
    path = folder / phasedoc.file_name("learn", T1)
    path.write_text(text, encoding="utf-8")
    return path, phasedoc.parse(path)[0]["items"][0]


def run_module(args):
    done = subprocess.run([*REFMOD, "phase", *map(str, args), "--case", "C-0001"], capture_output=True, timeout=120)
    return done.returncode, done.stdout.decode(), done.stderr.decode()


def scene(work, vary=None):
    """Write the scene into `work`; `vary(parts)` may change `parts`, a dict of the lesson item, the list, the level records and the decision, before
    they are written. Returns a dict: lesson, first (the first document), files (the list and the level records written), decision (its path),
    record (the decision), inputs (what the second call is handed)."""
    folder = work / "scene"
    folder.mkdir()
    parts = {"list": copy.deepcopy(LIST), "levels": [copy.deepcopy(LEVEL)], "no_list": False, "hash": None, "concerns": None, "about": dict(ABOUT),
             "decision": {"schema": "phase-decision/1", "id": "dec-1", "about": {"library": "learn", "item": LESSON, "item_sha256": ""},
                          "decision": "accept", "by": "model:helper", "made_at": DECIDED, "origin": "delegated", "as_role": ROLE,
                          "under": {"actions": "ACTIONS-0001", "actions_sha256": "", "entry": "ACT-01", "level": "routine"}}}
    if vary:
        vary(parts)
    lesson, item = lesson_document(folder, parts["concerns"])
    parts["decision"]["about"]["item_sha256"] = item["sha256"]
    code, out, err = run_module([lesson, "--made-at", T1, "--out", folder])
    first = folder / phasedoc.file_name("notes", T1)
    assert code in (0, 3) and first.is_file(), err
    files = []
    if not parts["no_list"]:
        files.append(write(folder, "actions.json", parts["list"]))
        for n, level in enumerate(parts["levels"]):
            files.append(write(folder, f"level-{n}.json", level))
    decision = parts["decision"]
    under = decision.get("under")
    if isinstance(under, dict) and under.get("actions_sha256") == "":
        under["actions_sha256"] = parts["hash"] or (inputs.read_input(files[0]).sha256 if files else "f" * 64)
    path = write(folder, "decision.json", decision)
    return {"lesson": lesson, "first": first, "files": files, "decision": path, "record": decision, "inputs": [lesson, first, *files, path],
            "folder": folder, "about": parts["about"]}


def second(sc, made_at=T2):
    """The second document of the scene (the reference module handed everything) and its data: (path, data)."""
    out = sc["folder"] / "out"
    out.mkdir(exist_ok=True)
    code, text, err = run_module([*sc["inputs"], "--made-at", made_at, "--out", out])
    assert code in (0, 3), err
    path = out / phasedoc.file_name("notes", made_at)
    return path, phasedoc.parse(path)[0]


def about_item(sc):
    return dict(sc["about"])


def authority_of(sc):
    return inputs.read_all([*sc["files"]], registry.default())


def v_concerns_the_legend(p):
    """P1: the lesson names an EXISTING item (the legend, a `word`) in `concerns`: that item's kind is what an entry's about_kind meets, not the kind
    of the new note the lesson becomes."""
    p["concerns"] = ["notes:" + LEGEND_ID]
    p["list"]["action"][0]["about_kind"] = "word"
    p["about"] = {"library": "notes", "kind": "word", "change": "add-prerequisite"}


def v_concerns_a_superseded_item(p):
    """The lesson names NOTE-001, an item of the first document that a supersede of it does not hold again (kind `note`, as the entry asks)."""
    p["concerns"] = ["notes:NOTE-001"]


def v_concerns_the_legend_kind_mismatch(p):
    p["concerns"] = ["notes:" + LEGEND_ID]
    p["about"] = {"library": "notes", "kind": "word", "change": "add-prerequisite"}          # the entry still asks for `note`


def v_person(p):
    p["no_list"] = True
    p["decision"]["by"] = "person:owner"
    for key in ("origin", "as_role", "under"):
        p["decision"].pop(key, None)


def v_nolist(p):
    p["no_list"] = True


def v_nounder(p):
    p["decision"].pop("under")


def v_hash(p):
    p["hash"] = "0" * 64


def v_hash_not_a_hash(p):
    """P6: the decision's `under.actions_sha256` is no hash: the decision is not well formed."""
    p["decision"]["under"]["actions_sha256"] = "not-a-hash"


def v_notaperson(p):
    p["list"]["issued_by"] = "model:drafter"


def v_never(p):
    p["list"]["restraint"] = [dict(RESTRAINT)]


def v_never_other_library(p):
    p["list"]["restraint"] = [dict(RESTRAINT, library="plans")]


def v_only_within(p):
    p["list"]["restraint"] = [{"id": "RST-01", "what": "Ask first about the weekly note", "library": "notes", "only_within": "the weekly note", "checked_by": "nothing"}]


def v_reject_only(p):
    p["list"]["action"][0]["decision"] = "reject"


def v_either(p):
    p["list"]["action"][0]["decision"] = "either"


def v_library(p):
    p["list"]["action"][0]["library"] = "plans"


def v_anylibrary(p):
    p["list"]["action"][0]["library"] = "*"


def v_kind(p):
    p["list"]["action"][0]["about_kind"] = "step"


def v_nokind(p):
    del p["list"]["action"][0]["about_kind"]
    del p["list"]["action"][0]["change"]


def v_change(p):
    p["list"]["action"][0]["change"] = "plan-first"


def v_role(p):
    p["list"]["action"][0]["role"] = "another-role"


def v_anyrole(p):
    p["list"]["action"][0]["role"] = "*"
    p["decision"]["as_role"] = "any-role-at-all"


def v_below(p):
    p["list"]["action"][0]["from_level"] = "raised"


def v_above(p):
    p["levels"] = [dict(LEVEL, level="emergency")]
    p["decision"]["under"]["level"] = "emergency"


def v_later_ignored(p):
    p["levels"].append(dict(LEVEL, id="LEVEL-0002", level="emergency", made_at="2026-12-20T09:00:00Z"))


def v_later_ignored_below(p):
    v_later_ignored(p)
    p["list"]["action"][0]["from_level"] = "raised"


def v_unknown_level(p):
    p["levels"] = [dict(LEVEL, level="panic")]


def v_unknown_level_below(p):
    v_unknown_level(p)
    p["list"]["action"][0]["from_level"] = "raised"


def v_under_level(p):
    p["decision"]["under"]["level"] = "raised"


def v_unusable_tell(p):
    p["list"]["action"][0]["tell"] = "later"


def v_unusable_level_word(p):
    p["list"]["action"][0]["from_level"] = "supreme"


def v_unknown_key(p):
    p["list"]["action"][0]["flavour"] = "mild"
    p["list"]["extra"] = "kept"


def v_no_level_record(p):
    p["levels"] = []


# name, how to vary, whether the decision counts, a fragment of the reason (or "")
TABLE = [
    ("a delegate's decision under an entry at the level in force", None, True, "allowed by ACT-01 at level routine"),
    ("a person", v_person, True, "a person decided"),
    ("P1: the item the lesson names in concerns is the item (its kind fits)", v_concerns_the_legend, True, "allowed by ACT-01"),
    ("P1: the item the lesson names in concerns is the item (its kind does not fit)", v_concerns_the_legend_kind_mismatch, False, "does not match: about_kind"),
    ("no list", v_nolist, False, "no list of authorized actions was handed in"),
    ("no under", v_nounder, False, "names no list"),
    ("the wrong hash", v_hash, False, "names no list"),
    ("a list not issued by a person", v_notaperson, False, "not issued by a person"),
    ("a never restraint", v_never, False, "restraint RST-01 applies: never"),
    ("a never restraint for another library does not apply", v_never_other_library, True, ""),
    ("an only_within restraint", v_only_within, False, "only a person can read"),
    ("the wrong decision word", v_reject_only, False, "does not match: decision"),
    ("either takes both words", v_either, True, ""),
    ("the wrong library", v_library, False, "does not match: library"),
    ("any library", v_anylibrary, True, ""),
    ("the wrong about_kind", v_kind, False, "does not match: about_kind"),
    ("no about_kind and no change asked", v_nokind, True, ""),
    ("the wrong change", v_change, False, "does not match: change"),
    ("the wrong role", v_role, False, "does not match: role"),
    ("a `*` role", v_anyrole, True, ""),
    ("below the level", v_below, False, "is below"),
    ("at the level", None, True, ""),
    ("above the level", v_above, True, "at level emergency"),
    ("a level record later than the decision is ignored", v_later_ignored, True, "at level routine"),
    ("a level record later than the decision is ignored, so it is below", v_later_ignored_below, False, "is below"),
    ("an unknown level word is read as the lowest", v_unknown_level, True, "at level routine"),
    ("an unknown level word is read as the lowest, so it is below", v_unknown_level_below, False, "is below"),
    ("no level record reads the lowest", v_no_level_record, True, "at level routine"),
    ("under.level is not the level in force", v_under_level, False, "not in force"),
    ("an unusable entry (a word it does not know)", v_unusable_tell, False, "not usable"),
    ("an unusable entry (a level word the list does not hold)", v_unusable_level_word, False, "not usable"),
    ("unknown keys are kept and read by nobody", v_unknown_key, True, ""),
]


SAME_A, SAME_B = "PRP-0101", "PRP-0102"


def two_lessons_about(folder, item_id):
    """A LEARN-shaped document with two lessons for `notes`, both naming the existing item `item_id` in `concerns` (the rows they become are NEW notes)."""
    items, rows = [], []
    for ident, text in ((SAME_A, "Look again at the first source."), (SAME_B, "Look again at the second source.")):
        one = phasedoc.new_item(ident, "proposal", text, state="proposed", for_="notes", asks="change", concerns=["notes:" + item_id], carried=True)
        items.append(one)
        rows.append({"id": ident, "item": None, "change": "added", "text": text, "carried": True,
                     "cause": {"kind": "proposal", "input": "1" * 64, "id": "scene-" + ident, "name": "proposal.toml"}})
    path = folder / phasedoc.file_name("learn", T1)
    path.write_text(phasedoc.make({"library": "learn", "version": "0.1.0", "case": "C-0001", "made_at": T1, "headline": "Two lessons about one item.",
                                   "built_from": [], "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": rows,
                                   "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []}, strict=False), encoding="utf-8")
    return path


def same_item_scene(work):
    """(the two-lessons document, the first notes document, the second): the second names the two rows beside the legend and holds ONE gap."""
    folder = work / "same"
    folder.mkdir()
    lessons = two_lessons_about(folder, LEGEND_ID)
    code, out, err = run_module([lessons, "--made-at", T1, "--out", folder])
    assert code in (0, 3), err
    first = folder / phasedoc.file_name("notes", T1)
    (folder / "out").mkdir()
    code, out, err = run_module([lessons, first, "--made-at", T2, "--out", folder / "out"])
    assert code in (0, 3), err
    second = folder / "out" / phasedoc.file_name("notes", T2)
    return lessons, first, second

"""The loop, end to end, on the five real libraries (Strat2Task, GOALS, PLANS, EVAL, LEARN) and the four real catalogues (HUNT, HARDEN,
ASSESS, CLEAR), twice round, with a supersede run and a replay.

    python3 tests/loop/run_loop.py --out DIR        walk the loop into DIR (a new or empty folder) and print the report as JSON

Every command of a sibling is a fresh process (`PYTHONDONTWRITEBYTECODE=1`, no shell, a time limit), called with `--case C-LOOP` and a
fixed `--made-at`, its documents written with `--out` into the case folder. The siblings are READ ONLY: nothing is written into them.
The invented inputs are in `tests/loop/story/`. What a PERSON does in real use is done here by this file and says so in the report:
the operator's outcome and issue records, the scorer's filling of the ledger, the owner's decisions. Nothing here imports a sibling.

`run(workdir)` walks the loop twice (`first/` and `replay/`) and returns the report: the steps, the documents, the timings, the replay.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
HUB = HERE.parent.parent
BESIDE = HUB.parent
STORY = HERE / "story"
CASE = "C-LOOP"
LIMIT = 120                                                        # seconds, for each command

LIBRARIES = {"s2t": ("Strat2Task", "strat2task"), "goals": ("GOALS", "goalslib"), "plans": ("PLANS", "planslib"),
             "eval": ("EVAL", "evallib"), "learn": ("LEARN", "learnlib")}
CATALOGUES = {"hunt": ("HUNT", "attackhunt"), "harden": ("HARDEN", "attackharden"), "assess": ("ASSESS", "attackassess"),
              "clear": ("CLEAR", "attackclear")}
PERIOD = "the first quarter of 2027"
# the times: each command is given one, and no two documents of a module share one
T = {"s2t1": "2026-12-10T09:00:00Z", "goals1": "2026-12-11T09:00:00Z", "plans1": "2026-12-12T09:00:00Z", "eval1": "2026-12-17T09:00:00Z",
     "ledger1": "2026-12-17T10:00:00Z", "learn1": "2026-12-18T09:00:00Z",
     "s2t2": "2026-12-22T09:00:00Z", "goals2": "2026-12-22T10:00:00Z", "plans2": "2026-12-22T11:00:00Z", "eval2": "2027-01-05T09:00:00Z",
     "ledger2": "2027-01-05T10:00:00Z", "learn2": "2027-01-06T09:00:00Z",
     "goals3": "2026-12-23T10:00:00Z", "plans3": "2026-12-23T11:00:00Z"}
OPERATOR, OWNER, MODEL = "person:operations-role", "person:owner", "model:helper"

# what the operator did about each step of the first plan, by what the step is (its `detail`): result, what, evidence, a measure value
CYCLE1_OUTCOMES = {
    "hunt:T1003.001": ("done", "", ["hunt-report:cred-1"], None),
    "harden:M1018": ("done-differently", "Restricted the two administrator groups first, the rest later.", ["change-ticket:grp-1"], None),
    "measure:credential-store-reads": ("done", "", ["weekly-sheet:wk-1"], ("credential-store-reads", 2, "reads", "counted at the weekly check")),
    "hunt:T1053.005": ("done", "", ["hunt-report:task-1"], None),
    "clear:T1053.005": ("not-done", "No removal runbook exists yet.", [], None),
    "hunt:T1136.001": ("done", "", ["hunt-report:acct-1"], None),
    "harden:M1026": ("partly", "Two of the five privileged groups are reviewed.", ["review-note:priv-1"], None),
    "measure:unnoticed-local-accounts": ("done", "", ["weekly-sheet:wk-1b"], None),
    # "measure:unexplained-scheduled-tasks": no outcome at all
}
NO_OUTCOME = "measure:unexplained-scheduled-tasks"
# the story's two constants for the intent grade (EVAL's INTENT GRADE; the stand-in scorer reads them, nothing else is chosen by hand):
INTENT_MISSED = "hunt:T1053.005"          # done, and the scorer finds the intent not met: LEARN's lead "done, and it did not serve the intent"
INTENT_MET_ANYWAY = "clear:T1053.005"     # not done, and the scorer finds the intent met all the same: LEARN's lead and its proposal to retire the step
INTENT_WHY = {INTENT_MISSED: "The hunt ran and its report is filed, but it did not name who creates the scheduled tasks, which the goal asked for.",
              INTENT_MET_ANYWAY: "The scheduled tasks the goal worried about were found and explained by the hunt, so none had to be removed."}


# ---- the ONE switch: the walk runs only against libraries at THIS hub's part 17 revision AND patch ----------------------------------------------
# `behind()` names every library whose own `describe --json` does not report the revision and the patch of this hub (`phasedoc.REVISION`, `.PATCH`).
# While any is behind, `beside()` says so and the walk, and every test that needs it, is skipped with that printed reason (the hub's version check
# would refuse the loop anyway: nothing here bends it). When none is behind the walk is the walk of this revision, and `tests/loop/expected/` is made from it.
_REPORTED = {}


def reported():
    """{token: (part17_revision, part17_patch) or None}: what each sibling's `describe --json` says, asked once."""
    if not _REPORTED:
        for token, (folder, module) in LIBRARIES.items():
            try:
                done = subprocess.run([sys.executable, "-B", "-m", module, "describe", "--json"], capture_output=True, timeout=LIMIT, shell=False,
                                      env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1",
                                           "PYTHONPATH": str(BESIDE / folder), "LC_ALL": "C"}, cwd=str(HUB))
                said = json.loads(done.stdout.decode("utf-8", "replace"))
                _REPORTED[token] = (said.get("part17_revision"), said.get("part17_patch"))
            except (OSError, ValueError, subprocess.TimeoutExpired):
                _REPORTED[token] = None
    return dict(_REPORTED)


def behind():
    """['NAME at R.P', ...]: the libraries that do not report this hub's part 17 revision and patch."""
    from hublib import phasedoc
    want = (phasedoc.REVISION, phasedoc.PATCH)
    return [f"{LIBRARIES[t][0]} at {'?' if not said else f'{said[0]}.{said[1]}'}" for t, said in reported().items() if said != want]


def pending_reason():
    """The printed reason the walk is skipped, or "" when it runs."""
    from hublib import phasedoc
    late = behind()
    return f"part 17 revision {phasedoc.REVISION} patch {phasedoc.PATCH} walk skipped: libraries behind this hub: {', '.join(late)}" if late else ""


# what revision 6 adds to the second cycle (docs/revision-6.md, section 8): a list, a level, a delegate's decision that counts, one below the level,
# one that a `never` restraint stops
LIST = {"schema": "hub-actions/1", "id": "ACTIONS-0001", "issued_by": "person:owner", "made_at": "2026-12-09T09:00:00Z", "levels": ["routine", "raised"],
        "action": [{"id": "ACT-01", "what": "Accept a lesson that plans a step first", "decision": "accept", "library": "plans", "change": "plan-first",
                    "role": "loop-manager", "from_level": "routine", "tell": "now", "checked_by": "hub decide check"},
                   {"id": "ACT-02", "what": "Accept a lesson that adds a prerequisite", "decision": "accept", "library": "plans", "change": "add-prerequisite",
                    "role": "loop-manager", "from_level": "raised", "tell": "after", "checked_by": "hub decide check"},
                   {"id": "ACT-03", "what": "Accept a lesson that asks for something else, at once", "decision": "accept", "library": "plans", "change": "other",
                    "role": "loop-manager", "from_level": "routine", "tell": "now", "checked_by": "hub decide check"}],
        "restraint": [{"id": "RST-01", "what": "No delegate decides a lesson that asks for something else", "library": "plans", "change": "other", "never": True,
                       "checked_by": "hub decide check"}]}
LEVEL = {"schema": "hub-level/1", "id": "LEVEL-0001", "level": "routine", "set_by": "person:owner", "made_at": "2026-12-09T10:00:00Z"}


class Missing(Exception):
    """A sibling is not beside this repository."""


def beside():
    """The reason the loop cannot run here, or None."""
    for token, (folder, module) in {**LIBRARIES, **CATALOGUES}.items():
        if not (BESIDE / folder / module / "__main__.py").is_file():
            return f"{folder} is not beside the repository ({BESIDE / folder / module}): the loop is not run"
    return pending_reason() or None


def read_json(path):
    """The JSON object of a document's data block."""
    text = Path(path).read_text(encoding="utf-8")
    return json.loads(text.split("```json phase-document/1\n")[-1].split("\n```")[0])


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    return path


def copy_tree(source, target):
    for path in sorted(Path(source).rglob("*")):
        if path.is_file():
            write_text(Path(target) / path.relative_to(source), path.read_bytes())


class Walk:
    """One walk of the loop into one folder. `rows` is the table of the report: one row for each command."""

    def __init__(self, root):
        self.root = Path(root)
        self.case, self.work = self.root / "case", self.root / "inputs"
        self.case.mkdir(parents=True)
        self.work.mkdir()
        self.rows = []
        self.docs = {}                                       # step label -> path of the document
        self.handed = {}                                     # step label -> the paths handed in to that command
        self.step = 0

    # ---- one command ---------------------------------------------------------------------------------------------------
    def shown(self, argv):
        """A command line as the report prints it: the folder of the walk is `$W`, a sibling's folder is its name."""
        text = " ".join(str(a) for a in argv)
        return text.replace(str(self.root), "$W").replace(str(BESIDE), "..")

    def call(self, label, token, argv, doc=None, cycle=1, cwd=None):
        """Run one command of a sibling (or of a catalogue library, or of HUB) as a fresh process. Returns (exit, stdout, stderr)."""
        if token == "hub":
            repo, module = HUB, "hublib"
        else:
            folder, module = {**LIBRARIES, **CATALOGUES}[token]
            repo = BESIDE / folder
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(repo), "LC_ALL": "C",
               "TZ": "UTC", "HOME": str(self.root)}
        command = [sys.executable, "-B", "-m", module, *map(str, argv)]
        began = time.monotonic()
        try:
            done = subprocess.run(command, capture_output=True, env=env, cwd=str(cwd or self.root), timeout=LIMIT, shell=False)
            code, out, err = done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            code, out, err = -9, "", "timed out"
        self.last_out = out
        self.step += 1
        row = {"n": self.step, "label": label, "cycle": cycle, "tool": token, "command": f"{token} {self.shown(argv)}", "exit": code,
               "seconds": round(time.monotonic() - began, 3), "stderr": err.strip()[:600], "doc": None}
        self.rows.append(row)
        if doc is not None and code in (0, 3) and out.strip():
            name = out.strip().splitlines()[-1].strip()
            path = self.case / name
            row["doc"] = name
            self.docs[label] = path
        return code, out, err

    def phase(self, label, token, inputs, made_at, extra=(), cycle=1):
        """`<token> phase INPUTS... --case C-LOOP --made-at T --out case`: the document's path."""
        self.handed[label] = [Path(i) for i in [*inputs, *extra] if str(i).startswith(str(self.root)) and Path(i).exists()]
        code, out, err = self.call(label, token, ["phase", *inputs, *extra, "--case", CASE, "--made-at", made_at, "--out", self.case],
                                   doc=True, cycle=cycle)
        return self.docs.get(label)

    # ---- the story's inputs --------------------------------------------------------------------------------------------
    def lay_story(self):
        copy_tree(STORY, self.work)
        folder = self.work / "catalogues"
        for token in CATALOGUES:
            code, out, err = self.call(f"catalogue-{token}", token, ["catalogue", "--json"])
            write_text(folder / f"{token}.json", out)
        self.cats = [folder / f"{t}.json" for t in ("hunt", "harden", "assess", "clear")]
        self.cats3 = [folder / f"{t}.json" for t in ("hunt", "harden", "clear")]          # what Strat2Task and GOALS are given

    # ---- the records a person writes ----------------------------------------------------------------------------------
    def form(self, token, argv, **fill):
        """A blank form of the library's own `outcome new` / `issue new`, filled in the way a person would (by text replacement)."""
        code, text, err = self.call("form", token, argv)
        self.rows.pop()                                      # a blank form is no step of the walk
        self.step -= 1
        for old, new in fill.items():
            old = old.replace("__", " ")
            assert old in text, (old, text)
            text = text.replace(old, new, 1)
        return text

    def outcome(self, plan_path, step, ident, result, what, evidence, value, made_at, folder):
        """An outcome on the library's own form (`plans outcome new DOCUMENT ITEM`): the form fills its own `id`, `item` and `document` (E9);
        the person fills `result`, `what`, `evidence`, `by`, `made_at` and the `[[values]]`. `ident` only names the file."""
        text = self.form("plans", ["outcome", "new", plan_path, step],
                         **{'result__=__""': f'result = "{result}"', 'what__=__""': f'what = "{what}"',
                            "evidence__=__[]": "evidence = [" + ", ".join(f'"{e}"' for e in evidence) + "]", 'by__=__"person:"': f'by = "{OPERATOR}"',
                            'made_at__=__""': f'made_at = "{made_at}"'})
        ready = re.search(r'^id = "([^"]+)"', text, re.M)
        seen = self.__dict__.setdefault("outcome_ids", set())
        if ready and ready.group(1) in seen:                 # a step's form makes one id for the step: a second outcome of it is given its own, as a person may
            text = text.replace(f'id = "{ready.group(1)}"', f'id = "{ident}"', 1)
            ready = re.search(r'^id = "([^"]+)"', text, re.M)
        seen.add(ready.group(1) if ready else ident)
        if value:
            measure, number, unit, how = value
            text += f'\n[[values]]\nmeasure = "{measure}"\nvalue = {number}\nunit = "{unit}"\nhow = "{how}"\n'
        return write_text(folder / f"{ident}.toml", text)

    def issue(self, plan_path, step, ident, kind, what, made_at, folder):
        """An issue on the library's own form (`plans issue new DOCUMENT [ITEM]`); one that names no item has no `id` (it is cited by its hash)."""
        text = self.form("plans", ["issue", "new", plan_path, *([step] if step else [])],
                         **{'kind__=__""': f'kind = "{kind}"', 'what__=__""': f'what = "{what}"', 'by__=__"person:"': f'by = "{OPERATOR}"',
                            'made_at__=__""': f'made_at = "{made_at}"'})
        return write_text(folder / f"{ident}.toml", text)

    def record_check(self, path):
        code, out, err = self.call("record-check", "hub", ["record", "check", path])
        self.rows[-1]["label"] = f"record-check {Path(path).name}"
        return code

    def decision(self, doc_path, item, ident, word, by, made_at, folder, reason="", under=None):
        """A decision on one item of a document, on the hub's own form (`hub decision new DOCUMENT ITEM`): it names the library the item is in.
        `under` = (list file, entry, [level files]) makes it a decision under a list of authorized actions (`--under --entry --level-from`)."""
        more = [] if under is None else ["--under", under[0], "--entry", under[1], *[x for f in under[2] for x in ("--level-from", f)]]
        text = self.form("hub", ["decision", "new", doc_path, item, *more], **{'id__=__""': f'id = "{ident}"', 'decision__=__""': f'decision = "{word}"',
                                                                         'reason__=__""': f'reason = "{reason}"', 'by__=__"person:"': f'by = "{by}"',
                                                                         'made_at__=__""': f'made_at = "{made_at}"'})
        return write_text(folder / f"{ident}.toml", text)

    def delegation(self, learn1, dec):
        """The second cycle's list of authorized actions and level in force, and the decisions made under them. A delegate's decision to plan a step first
        is made under ACT-01 at the level in force: it counts and says so. A second, about the prerequisite, is made under ACT-02, which needs the raised
        level: it counts for nothing (the owner's decision on that lesson counts). A third, about the retire proposal, is made under ACT-03 which allows
        it, and RST-01 says never: it counts for nothing. The model's decision (`dec-c2-model`, made by `walk`) names no entry. Returns the two files the modules are handed."""
        auth = self.work / "authority"
        write_text(auth / "actions.json", json.dumps(LIST, indent=1, sort_keys=True) + "\n")
        write_text(auth / "level.json", json.dumps(LEVEL, indent=1, sort_keys=True) + "\n")
        under = lambda entry: (auth / "actions.json", entry, [auth / "level.json"])
        self.record_check(auth / "actions.json")
        self.record_check(auth / "level.json")
        self.record_check(self.decision(learn1, self.model_lesson, "dec-c2-delegate", "accept", MODEL, "2026-12-21T10:30:00Z", dec, under=under("ACT-01")))
        self.record_check(self.decision(learn1, self.owner_lesson, "dec-c2-below", "accept", MODEL, "2026-12-21T10:45:00Z", dec, under=under("ACT-02")))
        self.record_check(self.decision(learn1, self.retire_lesson, "dec-c2-restrained", "accept", MODEL, "2026-12-21T10:50:00Z", dec, under=under("ACT-03")))
        return [auth / "actions.json", auth / "level.json"]

    # ---- the stand-in scorer -------------------------------------------------------------------------------------------
    @staticmethod
    def intent(rec, detail):
        """The stand-in scorer's intent grade of one work row: (word, why). See `fill_ledger`."""
        if rec is None:
            return "cannot tell", "no outcome was handed in"
        if detail == INTENT_MISSED:
            return "does not meet intent", INTENT_WHY[detail]
        if detail == INTENT_MET_ANYWAY:
            return "meets intent", INTENT_WHY[detail]
        what = rec.get("what", "").replace('"', "'")
        return {"done": ("meets intent", ""), "done-differently": ("meets intent", f"Done another way: {what}"),
                "partly": ("partly meets intent", f"Only part was done: {what}"),
                "not-done": ("does not meet intent", what or "Not done.")}.get(rec["result"], ("cannot tell", "the work was not applicable"))

    def fill_ledger(self, blank_text, guide_path, outcomes, plan_data, s2t_data, made_at, by):
        """STANDS IN for a person or an agent, who in real use score each row of the blank ledger. This stand-in copies each outcome's result as
        the score (`unknown` where nothing was handed in), gives a one-line reason where the rules ask for one, and scores each objective
        `partly-met` with the rows read. It grades the intent of each work row by a FIXED rule that reads only the story's own data, never a
        random choice: `done` is `meets intent`; `done-differently` is `meets intent` with the outcome's `what` as the why; `partly` is
        `partly meets intent`; `not-done` is `does not meet intent`; nothing handed in is `cannot tell`, "no outcome was handed in". Two steps
        are the story's constants and override the rule: INTENT_MISSED (done, `does not meet intent`) and INTENT_MET_ANYWAY (not done,
        `meets intent`), so that both of LEARN's leads about a score and an intent that disagree appear."""
        blank = tomllib.loads(blank_text)
        detail_of = {i["id"]: i["detail"] for i in plan_data["items"] if i["kind"] == "step"}
        by_item = {}
        for path in sorted(Path(outcomes).glob("*.toml")):
            rec = tomllib.loads(path.read_text(encoding="utf-8"))
            if rec.get("schema") == "phase-outcome/1":
                by_item[rec["item"]["id"]] = rec
        values = {v["measure"]: v["value"] for rec in by_item.values() for v in rec.get("values", [])}
        targets = {}
        for item in s2t_data["items"]:
            if isinstance(item.get("measure"), dict):
                targets[item["measure"]["id"]] = item["measure"].get("target")
        lines = [f'schema = "eval-ledger/1"', f'guide = "{read_json(guide_path)["sha256"]}"', f'by = "{by}"', f'made_at = "{made_at}"', ""]
        item_rows = [r["row"] for r in blank.get("row", []) if r.get("kind", "row") == "row"]
        for row in blank.get("row", []):
            kind = row.get("kind", "row")
            reason, evidence, intent, intent_why = "", [], "", ""
            if kind == "row":
                rec = by_item.get(row.get("item"))
                score = rec["result"] if rec else "unknown"
                if rec:
                    reason, evidence = rec.get("what", ""), list(rec.get("evidence", []))
                if score in ("done-differently", "partly", "not-applicable") and not reason:
                    reason = "As the operator wrote it."
                intent, intent_why = self.intent(rec, detail_of.get(row.get("item"), ""))
            else:
                measure = row.get("item")
                if measure not in values:
                    score = "no-value"
                elif targets.get(measure) is None:
                    score = "no-target"
                else:
                    score = "met" if values[measure] == targets[measure] else "not-met"
            lines += ["[[row]]"] + [f'{k} = "{row[k]}"' for k in ("row", "kind", "library", "item", "item_sha256", "row_sha256") if k in row and row[k] != ""]
            lines += [f'score = "{score}"']
            if reason:
                lines.append(f'reason = "{reason}"')
            if evidence:
                lines.append("evidence = [" + ", ".join(f'"{e}"' for e in evidence) + "]")
            if intent:
                lines.append(f'intent = "{intent}"')
            if intent_why:
                lines.append(f'intent_why = "{intent_why}"')
            lines.append("")
        for obj in blank.get("objective", []):
            lines += ["[[objective]]"] + [f'{k} = "{obj[k]}"' for k in ("row", "library", "item", "item_sha256", "row_sha256") if k in obj and obj[k] != ""]
            lines += ['score = "partly-met"', "read = [" + ", ".join(f'"{r}"' for r in item_rows) + "]", ""]
        return "\n".join(lines)


def tidy(root):
    """The row of the report for each document: its lines, items, gaps, assumptions and rows for a person."""
    out = {}
    for path in sorted(Path(root).glob("*.md")):
        d = read_json(path)
        out[path.name] = {"lines": len(path.read_text(encoding="utf-8").splitlines()), "items": len(d["items"]),
                          "gaps": len(d["gaps"]), "assumptions": len(d["assumptions"]), "for_a_person": len(d["for_a_person"]),
                          "changes": len(d["changes"]), "proposed": len(d["proposed"])}
    return out


def walk(root):
    """One whole walk of the loop into `root`. Returns the Walk (its rows, its documents, its folders)."""
    w = Walk(root)
    w.lay_story()
    strategy, lines, auths, limits = w.work / "strategy", w.work / "lines", w.work / "authorities", w.work / "limits.toml"
    # ---- cycle 1
    s2t1 = w.phase("s2t-1", "s2t", [strategy, *w.cats3], T["s2t1"])
    goals1 = w.phase("goals-1", "goals", [s2t1, lines, auths], T["goals1"], extra=["--period", PERIOD])
    plans1 = w.phase("plans-1", "plans", [goals1, s2t1, *w.cats, limits], T["plans1"])
    plan1 = read_json(plans1)
    steps = {i["detail"]: i["id"] for i in plan1["items"] if i["kind"] == "step"}
    w.steps1 = steps
    out1, iss1 = w.work / "outcomes", w.work / "issues"
    for n, (detail, (result, what, evidence, value)) in enumerate(CYCLE1_OUTCOMES.items(), 1):
        w.record_check(w.outcome(plans1, steps[detail], f"out-c1-{n}", result, what, evidence, value, f"2026-12-{13 + (n % 3)}T10:00:00Z", out1))
    w.record_check(w.issue(plans1, steps["clear:T1053.005"], "iss-c1-runbook", "missing", "There is no runbook for removing a scheduled task.",
                           "2026-12-14T11:00:00Z", iss1))
    w.record_check(w.issue(plans1, steps["harden:M1026"], "iss-c1-owners", "blocked", "The owners of the other three privileged groups are not named.",
                           "2026-12-14T12:00:00Z", iss1))
    w.record_check(w.issue(plans1, None, "iss-c1-owner", "unclear", "The weekly check has no agreed owner.", "2026-12-15T11:00:00Z", iss1))
    w.call("missing-1", "hub", ["missing", plans1, out1, "--json"])          # (d) which step has no outcome yet: asked of the hub, not read off the plan
    w.missing1 = json.loads(w.last_out)
    eval1 = w.phase("eval-1", "eval", [plans1, s2t1, out1, iss1], T["eval1"], extra=["--rows-from", "plans"])
    code, blank, err = w.call("ledger-new-1", "eval", ["ledger", "new", eval1, "--made-at", T["ledger1"]])
    write_text(w.work / "ledger-blank-1.toml", blank)
    ledger1 = write_text(w.work / "ledger-1.toml", w.fill_ledger(blank, eval1, out1, plan1, read_json(s2t1), T["ledger1"], "model:stand-in-scorer"))
    w.call("ledger-check-1", "eval", ["check", ledger1, eval1])
    learn1 = w.phase("learn-1", "learn", [ledger1, eval1, iss1, plans1], T["learn1"])
    # ---- cycle 2
    learn_data = read_json(learn1)
    proposals = [i for i in learn_data["items"] if i.get("for") == "plans" and i["kind"] == "proposal"]
    change = lambda i: next((r["text"] for r in i.get("shown", []) if r["label"] == "Change"), "")          # LEARN's `Change` row (docs/phase-document.md)
    wanted = [i for i in proposals if change(i) in ("add-prerequisite", "plan-first")]
    w.for_plans = [i["id"] for i in proposals]
    w.owner_lesson = sorted(wanted, key=lambda i: (change(i) != "add-prerequisite", i["id"]))[0]["id"]                                       # the lesson the owner accepts: a prerequisite or a step to plan first
    w.model_lesson = next(i["id"] for i in proposals if i["id"] != w.owner_lesson and change(i) == "plan-first")          # a proposal to plan a step first, which a model "accepts": it counts for nothing
    w.retire_lesson = next(i["id"] for i in proposals if i["text"].startswith("Look at retiring"))          # nobody decides this one: it waits in the next plan
    dec = w.work / "decisions"
    # the decisions are made with `hub decision new` on LEARN's document and name the LESSON item (library learn)
    w.record_check(w.decision(learn1, w.owner_lesson, "dec-c2-owner", "accept", OWNER, "2026-12-21T10:00:00Z", dec))
    w.record_check(w.decision(learn1, w.owner_lesson, "dec-c2-model", "accept", MODEL, "2026-12-21T10:20:00Z", dec))          # a model, under no entry: it counts for nothing
    # a person confirms the one record Strat2Task only suggested (T-07): a phase-decision/1 on Strat2Task's own document, never confirm.toml
    w.record_check(w.decision(s2t1, "T-07", "dec-c2-confirm", "accept", "person:lead-1", "2026-12-21T11:00:00Z", dec))
    more = w.delegation(learn1, dec)                           # the list, the level and the delegates' decisions (revision 6)
    s2t2 = w.phase("s2t-2", "s2t", [s2t1, strategy, learn1, ledger1, dec, *w.cats3, *more], T["s2t2"], cycle=2)
    goals2 = w.phase("goals-2", "goals", [goals1, s2t2, lines, auths, learn1], T["goals2"], cycle=2, extra=["--period", PERIOD])
    plans2 = w.phase("plans-2", "plans", [plans1, goals2, s2t2, *w.cats, limits, out1, ledger1, learn1, dec, *more], T["plans2"], cycle=2)
    out2 = w.work / "outcomes-2"
    plan2 = read_json(plans2)
    todo = [i for i in plan2["items"] if i["kind"] == "step" and i["state"] == "current" and not i.get("lane")]
    for n, step in enumerate(todo, 1):
        w.record_check(w.outcome(plans2, step["id"], f"out-c2-{n}", "done", "", [f"report:c2-{n}"], None, f"2026-12-22T{12 + n}:00:00Z", out2))
    w.todo2 = [i["id"] for i in todo]
    eval2 = w.phase("eval-2", "eval", [plans2, s2t2, out1, out2, iss1, ledger1, eval1], T["eval2"], cycle=2, extra=["--rows-from", "plans"])
    code, blank2, err = w.call("ledger-new-2", "eval", ["ledger", "new", eval2, "--made-at", T["ledger2"]], cycle=2)
    write_text(w.work / "ledger-blank-2.toml", blank2)
    both = w.work / "outcomes-all"
    copy_tree(out1, both)
    copy_tree(out2, both)
    ledger2 = write_text(w.work / "ledger-2.toml", w.fill_ledger(blank2, eval2, both, plan2, read_json(s2t2), T["ledger2"], "model:stand-in-scorer"))
    w.call("ledger-check-2", "eval", ["check", ledger2, eval2], cycle=2)
    learn2 = w.phase("learn-2", "learn", [ledger2, eval2, iss1, plans2, learn1], T["learn2"], cycle=2)
    # ---- the supersede run: a changed GOALS input (a new line of effort naming a different effect)
    changed = w.work / "lines-changed"
    copy_tree(lines, changed)
    two = json.loads((lines / "LOE-0002.json").read_text(encoding="utf-8"))
    two["takes_in"] = ["E-02"]
    write_text(changed / "LOE-0002.json", json.dumps(two, indent=1, sort_keys=True) + "\n")
    three = json.loads((lines / "LOE-0002.json").read_text(encoding="utf-8"))
    three.update(id="LOE-0003", name="Notice new accounts", takes_in=["E-03"], end_state="A new local account is noticed within a day.", rank=3)
    three.pop("content_hash", None)
    write_text(changed / "LOE-0003.json", json.dumps(three, indent=1, sort_keys=True) + "\n")
    goals3 = w.phase("goals-3", "goals", [goals2, s2t2, changed, auths, learn1], T["goals3"], cycle=3, extra=["--period", PERIOD])
    plans3 = w.phase("plans-3", "plans", [plans2, goals3, s2t2, *w.cats, limits, out1, out2, ledger1, learn1, dec, *more], T["plans3"], cycle=3,
                     extra=["--supersede", plans2])
    return w


def run(workdir):
    """Walk the loop twice (`first/`, `replay/`) in `workdir` and return the report."""
    workdir = Path(workdir)
    why = beside()
    if why:
        return {"skipped": why}
    first = walk(workdir / "first")
    replay = walk(workdir / "replay")
    same = {}
    for path in sorted(first.case.rglob("*")):
        if path.is_file():
            other = replay.case / path.relative_to(first.case)
            same[path.name] = other.is_file() and other.read_bytes() == path.read_bytes()
    return {"first": first, "replay": replay, "same": same, "documents": tidy(first.case), "steps": first.rows,
            "seconds": round(sum(r["seconds"] for r in first.rows), 2), "host": socket.gethostname()}


def printable(report):
    if "skipped" in report:
        return report
    return {"steps": report["steps"], "documents": report["documents"], "replay": report["same"], "seconds": report["seconds"]}


def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        print("usage: python3 tests/loop/run_loop.py --out DIR", file=sys.stderr)
        return 2
    out = Path(argv[1])
    if out.exists() and any(out.iterdir()):
        print("the folder is not empty: nothing is written over", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    report = run(out)
    print(json.dumps(printable(report), indent=1, sort_keys=True))
    if "skipped" in report:
        print(report["skipped"], file=sys.stderr)
        return 0
    return 0 if all(r["exit"] in (0, 3) for r in report["steps"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

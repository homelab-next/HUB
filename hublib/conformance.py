"""The conformance kit: what a library runs against its own `phase` command (contract part 17).

    results = conformance.run(["python3", "-m", "mylib"], inputs, work=folder, changed=more_inputs)

`command` is the argv up to the verb: the kit calls `<command> phase [INPUT ...] --case ID --made-at TIME [--out DIR] [--json]` and
`<command> describe --json`. `inputs` is a list of paths a complete first cycle is made from; `changed` (optional) is the same set with
at least one input changed, for the cycle that must show changes. `work` is a folder the caller made and removes: the kit writes
inside it and nowhere else. Nothing here is run but the command it is given. The kit never raises for a rule a library breaks: it
answers with a Result for each rule, ok or not.
"""

import json
import os
import subprocess
from pathlib import Path

from . import describe, inputs as inputs_module, lint, phasedoc, records, registry as registry_module
from .text import HEX

T1, T2, T3 = "2026-12-08T09:00:00Z", "2026-12-15T09:00:00Z", "2026-12-22T09:00:00Z"
CASE = "C-0001"
RULES = ("same-bytes", "text-from-data", "input-order", "missing-input-is-a-gap", "bad-path-is-exit-2", "out-needs-made-at",
         "never-overwrites", "exit-codes", "document-passes-check", "second-call-changes-nothing", "changes-are-exact",
         "every-change-has-a-cause", "outcome-never-edits-an-item", "beside-does-not-edit-an-item", "describe-says-17-7", "legend-after-the-work",
         "no-wording-workaround", "a-view-is-not-a-case-document", "supersede-lists-what-it-left-out", "a-saved-answer-replays-exactly",
         "a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it", "a-models-decision-about-a-lesson-counts-for-nothing",
         "an-item-for-attention-is-not-a-decision",
         "a-delegates-decision-counts-under-an-entry-at-the-level-in-force", "a-delegates-decision-below-the-level-counts-for-nothing",
         "a-restraint-overrides-an-action", "a-list-no-person-issued-counts-for-nothing", "a-persons-decision-counts-whatever-the-list-says",
         "rows-about-the-same-item-are-named-beside-each-other", "a-catalogue-is-an-input", "phase-help-works", "checkers-agree", "no-path-machine-or-account")
WORDS = "The report was done, applied and accepted last week."      # the words no checker may read (A2)


class Result:
    def __init__(self, name, ok, detail=""):
        self.name, self.ok, self.detail = name, ok, detail

    def __repr__(self):
        return f"{'ok  ' if self.ok else 'FAIL'} {self.name}" + (f": {self.detail}" if self.detail else "")


class Kit:
    def __init__(self, command, inputs, work, changed=None, token=None, registry=None, env=None, ask=None):
        self.command, self.inputs, self.changed = [str(c) for c in command], [str(p) for p in inputs], changed
        self.ask = [str(w) for w in ask] if ask else None
        self.work, self.env, self.output = Path(work), env or {}, []
        self.registry = registry or registry_module.default()
        self.token = token
        self.count = 0
        self.disagree = []
        self.judged, self.alone = {}, {}

    # ---- running
    def folder(self, name):
        path = self.work / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    def call(self, *words):
        done = subprocess.run([*self.command, *map(str, words)], capture_output=True, cwd=self.work, timeout=300,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **self.env})
        out, err = done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
        self.output += [out, err]
        return done.returncode, out, err

    def phase(self, paths, made_at=T1, *extra, case=CASE):
        words = ["phase", *paths]
        if case is not None:
            words += ["--case", case]
        if made_at is not None:
            words += ["--made-at", made_at]
        return self.call(*words, *extra)

    def data(self, paths, made_at=T1):
        code, out, err = self.phase(paths, made_at, "--json")
        try:
            return code, json.loads(out), out
        except ValueError:
            return code, None, out

    def judge(self, path, paths=None):
        """(problems, notes) of a document by the independent checker (hublib.lint): the oracle of the kit. `phasedoc.check`
        is asked too; the two must agree on whether there is a problem, and a difference is kept for `checkers-agree`."""
        table = self.registry.table()
        if paths is None:
            oracle = lint.check_file(path, table)
            builder = phasedoc.check(path, registry=self.registry)
        else:
            oracle = lint.check_with_inputs(path, [str(p) for p in paths], table)
            builder = phasedoc.check(path, paths, registry=self.registry)
        if bool(oracle[0]) != bool(builder[0]):
            self.disagree.append(f"{Path(path).name}: the independent checker says {oracle[0][:2]}, the library's says {builder[0][:2]}")
        return oracle

    def document(self, paths, made_at, folder, *extra):
        """(exit code, the path of the file written, its data) for a call with --out. The document is judged on the way."""
        code, out, err = self.phase(paths, made_at, "--out", folder, *extra)
        name = phasedoc.file_name(self.token, made_at)
        path = Path(folder) / name
        data = phasedoc.parse(path)[0] if path.is_file() else None
        if data is not None:
            self.alone[path] = self.judge(path)                     # from the file alone ...
            self.judged[path] = self.judge(path, paths)             # ... and given the inputs
        return code, path, data

    # ---- the rules
    def rule_same_bytes(self):
        a, b = self.phase(self.inputs, T1, "--json"), self.phase(self.inputs, T1, "--json")
        c, d = self.phase(self.inputs, T1), self.phase(self.inputs, T1)
        if a[0] not in (0, 3):
            return False, f"exit {a[0]} for complete inputs: {a[2][:200]}"
        if a[1] != b[1] or c[1] != d[1] or a[0] != b[0]:
            return False, "the same inputs, case and time gave different bytes"
        if not a[1].strip():
            return False, "nothing was printed"
        return True, ""

    def rule_text_from_data(self):
        code, data, raw = self.data(self.inputs)
        if data is None:
            return False, "--json did not print JSON"
        text = self.phase(self.inputs, T1)[1]
        if phasedoc.text_hash(phasedoc.text_above(text)) != data.get("text_sha256"):
            return False, "the printed text is not the text that text_sha256 is the hash of"
        if raw != phasedoc.canonical(data).decode("utf-8") + "\n":
            return False, "--json is not the canonical JSON of the data block"
        if data.get("sha256") != phasedoc.data_hash(data):
            return False, "the data hash does not recompute"
        return True, ""

    def rule_input_order(self):
        if len(self.inputs) < 2:
            return True, "one input: nothing to reorder"
        a = self.phase(self.inputs, T1, "--json")
        b = self.phase(list(reversed(self.inputs)), T1, "--json")
        rotated = self.phase(self.inputs[1:] + self.inputs[:1], T1, "--json")
        same = a == b == rotated
        return same, "" if same else "the order of the inputs changed the bytes"

    def rule_missing_input(self):
        for label, paths in (("no input at all", []), ("the first input left out", self.inputs[1:]),
                             ("the last input left out", self.inputs[:-1])):
            code, data, _ = self.data(paths)
            if code not in (0, 3):
                return False, f"{label}: exit {code}, not a document with its gaps"
            if data is None:
                return False, f"{label}: no document"
        code, data, _ = self.data([])
        if code != 0:
            return False, f"no input at all: exit {code}; gaps are not a fault, exit 0"
        folder = self.folder("gaps")
        c, path, _ = self.document(self.inputs[1:], T1, folder)
        found = self.judged.get(path, (["no document"], []))
        return (not found[0]), "; ".join(found[0][:3])

    def rule_bad_path(self):
        code, out, err = self.phase([*self.inputs, str(self.work / "no-such-input")], T1, "--json")
        return code == 2, "" if code == 2 else f"a path that does not exist gave exit {code}, not 2"

    def rule_out_needs_made_at(self):
        folder = self.folder("untimed")
        code, out, err = self.phase(self.inputs, None, "--out", folder)
        if code != 2:
            return False, f"--out without --made-at gave exit {code}, not 2"
        if any(folder.iterdir()):
            return False, "--out without --made-at wrote a file"
        return True, ""

    def rule_never_overwrites(self):
        folder = self.folder("twice")
        code, path, data = self.document(self.inputs, T1, folder)
        if code not in (0, 3) or not path.is_file():
            return False, f"--out gave exit {code} and no file named {phasedoc.file_name(self.token, T1)}"
        before = path.read_bytes()
        again = self.phase(self.inputs, T1, "--out", folder)[0]
        if again != 1:
            return False, f"an existing file gave exit {again}, not 1"
        if path.read_bytes() != before:
            return False, "an existing file was written over"
        if [p.name for p in folder.iterdir()] != [path.name]:
            return False, "the folder holds more than the one file"
        code, out, err = self.phase(self.inputs, T1, "--out", self.work / "no-such-folder")
        return code in (1, 2), "" if code in (1, 2) else f"a folder that does not exist gave exit {code}"

    def rule_exit_codes(self):
        junk = self.work / "junk.bin"
        junk.write_bytes(b"\xff\xfe\x00\x01\x02")
        code, data, _ = self.data([*self.inputs, junk])
        if code != 3 or data is None:
            return False, f"an input that cannot be used gave exit {code}, not 3"
        if not any(r.get("fault") and "junk.bin" in r.get("name", "") for r in data["unused"]):
            return False, "an input that cannot be used is not listed under `unused` with fault: true"
        folder = self.folder("edited")
        code, path, first = self.document(self.inputs, T1, folder)
        text = path.read_text(encoding="utf-8").replace("## 3.", "## 3. (edited)", 1)
        edited = self.folder("edited-in") / path.name
        edited.write_text(text, encoding="utf-8")
        code, data, _ = self.data([*self.inputs, edited], T2)
        if code != 3:
            return False, f"a document whose text was edited by hand gave exit {code}, not 3"
        if data is None or not data["revised_from"] or data["revised_from"]["sha256"] != first["sha256"]:
            return False, "the data of a hand-edited document was not used"
        flipped = self.folder("flipped-in") / path.name
        flipped.write_text(path.read_text(encoding="utf-8").replace('"library":"', '"library":"x', 1), encoding="utf-8")
        code, data, _ = self.data([*self.inputs, flipped], T2)
        if code != 3:
            return False, f"a document whose data was edited by hand gave exit {code}, not 3"
        return True, ""

    def rule_document_passes_check(self):
        folder = self.folder("check")
        code, path, data = self.document(self.inputs, T1, folder)
        if data is None:
            return False, "no document was written"
        problems, notes = self.judged[path]
        problems, notes = problems + self.alone[path][0], notes + self.alone[path][1]
        notes = [n for n in notes if "more than two screens" not in n]      # 4.1 (A2): the length is a note (R12): reported, never a failure
        if problems or notes:
            return False, "; ".join([*problems, *notes][:4])
        stdout = self.data(self.inputs)[1]
        if stdout != data:
            return False, "--json and the file's data block differ"
        screens = phasedoc.screens(path.read_text(encoding="utf-8"))
        return True, (f"sections 1 to 5 take {screens} screens (a note, never a failure)" if screens > 2 else "")

    def _first(self):
        folder = self.folder("cycle1")
        code, path, data = self.document(self.inputs, T1, folder)
        return path, data

    def rule_second_call(self):
        path, first = self._first()
        if first is None:
            return False, "no first document"
        folder = self.folder("cycle2")
        code, second_path, second = self.document([*self.inputs, path], T2, folder)
        if second is None:
            return False, f"the second call gave exit {code} and no document"
        if not second["revised_from"] or second["revised_from"] != {"name": path.name, "sha256": first["sha256"]}:
            return False, "the second document does not say it was revised from the first"
        if second["items"] != first["items"]:
            return False, "handed its own first document, the items changed"
        if second["changes"] or second["proposed"] != first["proposed"]:
            return False, "handed its own first document, `changes` is not empty"
        problems, notes = self.judged[second_path]
        notes = [n for n in notes if "more than two screens" not in n]          # 4.1 (A2): the length is only reported
        return not (problems or notes), "; ".join([*problems, *notes][:4])

    def rule_changes_exact(self):
        if self.changed is None:
            return True, "no changed inputs were given: not run"
        path, first = self._first()
        folder = self.folder("cycle3")
        paths = [*self.changed, path]
        code, third_path, third = self.document(paths, T3, folder)
        if third is None:
            return False, f"the call with changed inputs gave exit {code} and no document"
        problems, notes = self.judged[third_path]
        if problems:
            return False, "; ".join(problems[:4])
        if not third["changes"] and not third["proposed"]:
            return False, "an input changed and nothing in the document says so"
        want = phasedoc.diff(first, third)
        got = [{k: r[k] for k in ("item", "change")} for r in third["changes"]]
        return got == want, "" if got == want else "`changes` is not exactly the difference of the items"

    def rule_every_change_has_a_cause(self):
        if self.changed is None:
            return True, "no changed inputs were given: not run"
        path, first = self._first()
        code, data, _ = self.data([*self.changed, path], T3)
        known = set()
        loaded = inputs_module.read_all([*self.changed, path], self.registry)
        known = loaded.hashes()
        for row in [*data["changes"], *data["proposed"]]:
            cause = row.get("cause")
            if not isinstance(cause, dict) or cause.get("kind") not in phasedoc.CAUSES:
                return False, f"the change of {row.get('item')} has no cause of the kinds of 17.5"
            if cause.get("input") not in known and row in data["changes"]:
                return False, f"the cause of {row.get('item')} is not among the inputs"
        return True, ""

    def _outcome_for(self, first):
        """The path of a filled outcome about the first item of the first document (the kit's own), or None where there is no item."""
        item = first["items"][0]
        form = records.form("outcome", library=first["library"], id=item["id"], sha256=item["sha256"], document=first["sha256"])
        form = form.replace('result = ""', 'result = "done"').replace('by = "person:"', 'by = "person:operator"') \
            .replace('made_at = ""', f'made_at = "{T2}"')
        outcome = self.folder("outcomes") / "outcome.toml"
        outcome.write_text(form, encoding="utf-8")
        return outcome

    @staticmethod
    def _named(first, second):
        """What an outcome handed in must leave as it was (17.5, D5): the item it names, its hash and its state, and its `changes` row. The
        outcome may cause a change to ANOTHER item, so only the named item (the first of the first document) is looked at. Returns a problem or ''."""
        ident = first["items"][0]["id"]
        before = {i["id"]: (i["sha256"], i["state"]) for i in first["items"]}
        after = {i["id"]: (i["sha256"], i["state"]) for i in second["items"]}
        if after.get(ident) != before[ident]:
            return f"handing in an outcome for {ident} changed its hash or its state: it belongs in `beside`"
        if any(row["item"] == ident for row in second["changes"]):
            return f"handing in an outcome for {ident} made a `changes` row for it: a change in `beside` alone is not a change"
        return ""

    def rule_outcome_never_edits(self):
        path, first = self._first()
        if first is None or not first["items"]:
            return True, "the first document has no item to write an outcome about"
        outcome = self._outcome_for(first)
        found = records.problems(records.read(outcome)[0])
        if found:
            return False, "the kit's own outcome is not whole: " + found[0]
        code, second, _ = self.data([*self.inputs, path, outcome], T2)
        if second is None:
            return False, f"an outcome in the inputs gave exit {code} and no document"
        problem = self._named(first, second)
        return (not problem), problem

    def rule_beside(self):
        """C1, D5: handing in an outcome leaves the hash and the state of the item it names as they were and makes no `changes` row for it (it
        may cause a change to another item), and the document passes both checkers with the inputs (the outcome is listed under `unused` or
        named by a `beside` row, whichever the module does)."""
        path, first = self._first()
        if first is None or not first["items"]:
            return True, "the first document has no item to write an outcome about"
        outcome = self._outcome_for(first)
        code, second_path, second = self.document([*self.inputs, path, outcome], T2, self.folder("beside"))
        if second is None:
            return False, f"an outcome in the inputs gave exit {code} and no document"
        problem = self._named(first, second)
        if problem:
            return False, problem
        problems, notes = self.judged[second_path]
        return not problems, "; ".join(problems[:3])

    def rule_legend(self):
        """A1: the legend items are printed after every actionable item, under `### How to read this`, and not otherwise."""
        path, data = self._first()
        if data is None:
            return False, "no first document"
        text = path.read_text(encoding="utf-8")
        body = text.split("## 3. What to do", 1)[-1].split("## 4.", 1)[0].split("\n")
        legend = [i for i in data["items"] if i.get("legend") is True]
        marks = [n for n, line in enumerate(body) if line == phasedoc.LEGEND_HEADING]
        if not legend:
            return not marks, "" if not marks else f"`{phasedoc.LEGEND_HEADING}` is printed and no item is a legend item"
        if len(marks) != 1:
            return False, f"`{phasedoc.LEGEND_HEADING}` is not printed exactly once"
        kids = phasedoc.proposal_kid_ids(data["items"])                  # 4.1 (A5), 5.2 H3: a proposed child is on its parent's line, not a table row
        for item in data["items"]:
            if item["id"] in kids:
                parent = next((x for x in body if x.startswith(f"{item['group']}: ") and "Proposals: " in x
                               and item["id"] in x.split("Proposals: ", 1)[1]), None)
                if parent is None:
                    return False, f"the proposed item {item['id']} is not on the `Proposals:` part of the line of its parent {item['group']}"
                continue
            row = phasedoc._row_at(body, item["id"])
            if row is None:
                return False, f"item {item['id']} is not in a table row of `What to do`"
            if (item.get("legend") is True) != (row > marks[0]):
                return False, f"item {item['id']} is on the wrong side of `{phasedoc.LEGEND_HEADING}`: the legend goes after the work"
        return True, ""

    def rule_no_workaround(self):
        """A2: a proposal whose text holds `done`, `applied` and `accepted` is handed in; the document passes both checkers and the
        text is shown as given, with no workaround (a mark inside a word, a changed word)."""
        code, out, err = self.call("describe", "--json")
        try:
            kinds = json.loads(out)["phase"]["item_kinds"]
        except (ValueError, KeyError, TypeError):
            kinds = []
        folder = self.folder("words")
        (folder / "proposals").mkdir(exist_ok=True)
        owner = folder / "words.txt"
        owner.write_text(WORDS + "\n" + WORDS.replace("last week", "this week") + "\n", encoding="utf-8")
        lines = owner.read_text(encoding="utf-8").splitlines()
        for number, (taker, name) in enumerate((("person:kit", "taken"), ("", "left")), 1):
            form = records.form("proposal", library=self.token, file=owner.name, text=lines[number - 1], line=number)
            form = form.replace('by = "person:"', 'by = "model:kit"' if not taker else 'by = "person:kit"')
            form = form.replace('taken_by = ""', f'taken_by = "{taker}"').replace('kind = ""', f'kind = "{kinds[0] if kinds else "note"}"')
            form = form.replace('text = ""', f'text = "{lines[number - 1]}"', 1).replace('id = ""   # a plain token', f'id = "kit-{name}"   # a plain token', 1)
            (folder / "proposals" / f"proposal-{name}.toml").write_text(form, encoding="utf-8")
        paths = [*self.inputs, owner, folder / "proposals"]
        code, path, data = self.document(paths, T1, self.folder("words-out"))
        if data is None or code not in (0, 3):
            return False, f"words in a proposal gave exit {code} and no document"
        problems, notes = self.judged[path]
        if problems or self.alone[path][0]:
            return False, "; ".join([*problems, *self.alone[path][0]][:3])
        line_ids = {inputs_module.line_id(line) for line in lines}
        for item in data["items"]:
            if line_ids & {r.get("id") for r in item.get("rests_on", [])} and item["text"] not in lines:
                return False, f"item {item['id']} does not show the text it was given as given: a word of it was changed"
        return True, ""

    def rule_view(self):
        """A8, C7: a view is a document with `view_of` (the full document's data hash) and `view_for`, is never written with --out, is not
        a case document, and passes the checker; handed in, it is read and named in `built_from` by `view_of`."""
        code, out, err = self.call("describe", "--json")
        try:
            view = json.loads(out)["phase"].get("view")
        except (ValueError, KeyError, TypeError, AttributeError):
            return False, "describe --json did not print JSON"
        if view is None:
            return True, "no view: not run"
        full = self.data(self.inputs)[1]
        values = view["values"] if len(view["values"]) <= 2 else [view["values"][0], view["values"][-1]]     # C7: the first and the last
        for value in values:
            code, text, err = self.phase(self.inputs, T1, view["option"], value)
            if code not in (0, 3):
                return False, f"a view for {value} gave exit {code}"
            folder = self.folder("view-" + str(abs(hash(value)) % 10 ** 6))
            path = folder / "view.md"
            path.write_text(text, encoding="utf-8")
            found = phasedoc.parse(path)[0]
            if found is None or not found.get("view_of") or not found.get("view_for"):
                return False, "a view carries view_of and view_for"
            if full is None or found["view_of"] != full["sha256"]:
                return False, "view_of is not the data hash of the full document"
            problems, notes = self.judge(path)
            if problems:
                return False, "a view fails the checker: " + "; ".join(problems[:3])
            written = self.folder("view-out-" + str(abs(hash(value)) % 10 ** 6))
            if self.phase(self.inputs, T1, view["option"], value, "--out", written)[0] != 2 or any(written.iterdir()):
                return False, "a view was written with --out: it is never a case document"
            code, two, _ = self.data([*self.inputs, path], T2)
            if two is None:
                return False, "a view handed in gave no document"
            rows = [r for r in two["built_from"] if r["name"] == "view.md"]
            if not rows or rows[0].get("view_of") != found["view_of"]:
                return False, "a view handed in is not named by its view_of in built_from"
            if two["revised_from"] is not None:
                return False, "a view was taken for the module's own earlier document"
        return True, ""

    def rule_supersede(self):
        """C8: where `describe` says how to ask for it (`phase.supersede`), a call that supersedes its first document starts fresh
        (`supersedes` names it, `revised_from` is null, `changes` is empty, `not_carried` is there) and both checkers, handed the
        superseded document among the inputs, find `not_carried` exactly the current items that nothing rests on."""
        code, out, err = self.call("describe", "--json")
        try:
            sup = json.loads(out)["phase"].get("supersede")
        except (ValueError, KeyError, TypeError, AttributeError):
            return False, "describe --json did not print JSON"
        if sup is None:
            return True, "no supersede: not run"
        path, first = self._first()
        if first is None:
            return False, "no first document"
        paths = [*self.inputs[:1], path]                         # most of what the first document rested on is not handed in again
        code, second_path, second = self.document(paths, T2, self.folder("supersede"), sup["option"])
        if second is None:
            return False, f"{sup['option']} gave exit {code} and no document"
        if second.get("supersedes") != {"name": path.name, "sha256": first["sha256"]}:
            return False, "the document does not say it supersedes the first one: `supersedes` is {name, sha256} of it"
        if second.get("revised_from") is not None or second.get("changes"):
            return False, "a document that supersedes starts fresh: `revised_from` is null and `changes` is empty"
        if not isinstance(second.get("not_carried"), list):
            return False, "a document that supersedes has `not_carried`"
        problems, notes = self.judged[second_path]
        return not problems, "; ".join(problems[:3])

    def rule_saved_answer(self):
        """D9: where `describe` lists `phase.asks`, a call that asks and writes (`--out`) saves each answer it obtained beside the document as
        `<document name without .md>.answer-<asked id>.json`, records it as if it had been handed in (`built_from` row of kind `answer` named
        `answer-<asked id>.json`, the canonical-JSON hash, an `answers` row), never writes over a saved answer, and, handed those files in again
        (under any name) with no command named, gives the same bytes."""
        code, out, err = self.call("describe", "--json")
        try:
            asks = json.loads(out)["phase"].get("asks")
        except (ValueError, KeyError, TypeError, AttributeError):
            return False, "describe --json did not print JSON"
        if not asks:
            return True, "it asks nothing: not run"
        if self.ask is None:
            return True, "the kit was not told how to make it ask (ask=[...] words): not run"
        folder = self.folder("asking")
        code, path, first = self.document(self.inputs, T1, folder, *self.ask)
        if first is None:
            return False, f"asking gave exit {code} and no document"
        if not first["answers"]:
            return False, "asked with the words the kit was given, and no answer was obtained"
        saved = []
        for row in first["answers"]:
            name = f"{path.name[:-3]}.answer-{row['asked']}.json"
            if not (folder / name).is_file():
                return False, f"the answer to {row['asked']} is not saved beside the document as {name}"
            value = phasedoc.loads((folder / name).read_text(encoding="utf-8"))
            if phasedoc.sha256(value) != row["input"]:
                return False, f"the saved answer to {row['asked']} is not the answer the document names by its hash"
            if not any(b["kind"] == "answer" and b["name"] == f"answer-{row['asked']}.json" and b["sha256"] == row["input"] for b in first["built_from"]):
                return False, f"the answer to {row['asked']} is not a row of built_from of kind answer named answer-{row['asked']}.json"
            saved.append(folder / name)
        other = self.folder("asking-kept")                      # a saved answer that is there is never written over
        for file in saved:
            (other / file.name).write_text("{}", encoding="utf-8")
        self.phase(self.inputs, T1, "--out", other, *self.ask)
        if any((other / f.name).read_text(encoding="utf-8") != "{}" for f in saved):
            return False, "a saved answer that was already there was written over"
        for label, rename in (("by their own names", False), ("under other names", True)):
            again = self.folder("replay-" + label.split()[0] + str(rename))
            handed = []
            for n, file in enumerate(saved):
                target = (again / f"file-{n}.json") if rename else (again / file.name)
                target.write_bytes(file.read_bytes())
                handed.append(target)
            out_dir = self.folder("replay-out-" + str(rename))
            code, replay_path, second = self.document([*self.inputs, *handed], T1, out_dir)
            if second is None or replay_path.read_bytes() != path.read_bytes():
                return False, f"the saved answers handed in again {label}, with no command named, did not give the same bytes"
        problems, notes = self.judged[path]
        return not problems, "; ".join(problems[:3])

    # ---- revision 5
    LESSON_ID, LESSON_TEXT = "PRP-0001", "Look again at where the weekly figures come from."
    LEAD_ID, LEAD_TEXT = "LED-0001", "Look into the weekly check of the figures."
    NOT_RUN = "not run: this module writes the lessons"

    def _phase_says(self, key):
        """What the module's `describe --json` says under `phase.<key>`, or None."""
        code, out, err = self.call("describe", "--json")
        try:
            return json.loads(out)["phase"].get(key)
        except (ValueError, KeyError, TypeError, AttributeError):
            return None

    def _writes_lessons(self):
        """5.2 H2: the lesson rules hand the module a document of library `learn`; for the module that writes the lessons (its own token or an
        alias of it) that document is its own, so the rules are not run."""
        learn = self.registry.find(phasedoc.LESSON_MODULE)
        return learn is not None and self.registry.find(self.token) is learn

    def _lesson_document(self, attention=False):
        """The path and the data of a small LEARN-shaped document (E1): one item `for` the module under test, in state `proposed`, as LEARN writes
        its proposals, and asking for a change (5.2 H1). With `attention`, one more: a lead for the same module that asks only for attention.
        It is made here by the kit and handed in as an input."""
        folder = self.folder("lesson-attention" if attention else "lesson")
        item = phasedoc.new_item(self.LESSON_ID, "proposal", self.LESSON_TEXT, state="proposed", for_=self.token, asks="change")
        row = {"id": self.LESSON_ID, "item": None, "change": "added", "text": self.LESSON_TEXT,
               "cause": {"kind": "proposal", "input": "1" * 64, "id": "kit-proposal", "name": "proposal.toml"}, "carried": True}
        item["carried"] = True
        items = [item]
        if attention:
            items.append(phasedoc.new_item(self.LEAD_ID, "lead", self.LEAD_TEXT, for_=self.token, asks="attention", carried=True))
        text = phasedoc.make({"library": "learn", "version": "0.1.0", "case": CASE, "made_at": T1, "headline": "One lesson for the module under test.",
                              "built_from": [], "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [],
                              "proposed": [row], "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []}, strict=False)
        path = folder / phasedoc.file_name("learn", T1)
        path.write_text(text, encoding="utf-8")
        return path, phasedoc.parse(path)[0]["items"][0]

    def _lesson_decision(self, item, decision, by, name, made_at=T2):
        form = records.form("decision", library="learn", id=item["id"], sha256=item["sha256"])
        form = form.replace('id = ""   # a plain token', f'id = "kit-{name}"   # a plain token', 1).replace('decision = ""', f'decision = "{decision}"')
        form = form.replace('reason = ""', 'reason = "not now"' if decision == "reject" else 'reason = ""').replace('by = "person:"', f'by = "{by}"')
        form = form.replace('made_at = ""', f'made_at = "{made_at}"')
        path = self.folder("lesson-" + name) / f"{name}.toml"
        path.write_text(form, encoding="utf-8")
        return path

    def _lesson_cycle1(self):
        lesson, item = self._lesson_document()
        code, path, first = self.document([*self.inputs, lesson], T1, self.folder("lesson-cycle1"))
        return lesson, item, code, path, first

    def _lesson_row(self, data, lesson, kind="lesson", ident=None):
        sha = phasedoc.parse(lesson)[0]["sha256"]
        return [r for r in data["read"] if r["kind"] == kind and r["input"] == sha and r["id"] == (ident or self.LESSON_ID)]

    def _caused_by_lesson(self, data, table="proposed"):
        return [r for r in data[table] if any(c.get("kind") == "lesson" and c.get("id") == self.LESSON_ID for c in causes(r))]

    def rule_lesson(self):
        """E1: a lesson (an item `for` this module in a handed-in document, whatever its state) becomes the module's own `proposed` row caused by
        the lesson, with a `read` row `proposed`; a PERSON's accept of the lesson item applies the change the row proposes (the row goes and the
        item changes, cause the decision) or, where the module cannot, leaves the row waiting with the effect `nothing-to-change`; a reject
        removes the row and it is not proposed again while the lesson's hash is unchanged. Both checkers pass every document."""
        if self._writes_lessons():
            return True, self.NOT_RUN
        lesson, item, code, path, first = self._lesson_cycle1()
        if first is None or code not in (0, 3):
            return False, f"a lesson handed in gave exit {code} and no document"
        sha = phasedoc.parse(lesson)[0]["sha256"]
        found = self._lesson_row(first, lesson)
        if self._phase_says("lessons") == "none":          # 5.2 H2: no item kind of this module can be changed by a lesson: it is READ and listed
            if len(found) != 1 or found[0]["effect"] not in ("noted", "proposed"):
                return False, "a lesson for this module (phase.lessons is none) is read once, `noted` or `proposed`"
            if found[0]["effect"] == "proposed" and len(self._caused_by_lesson(first)) != 1:
                return False, "a lesson read as `proposed` is one `proposed` row caused by the lesson, waiting"
            problems, _ = self.judged[path]
            return (not problems), "; ".join(problems[:3]) or "phase.lessons is none: the lesson is read and listed"
        if len(found) != 1 or found[0]["effect"] != "proposed":
            return False, "a lesson for this module is not read with the effect `proposed`: every lesson addressed to it is under `read`"
        if len(self._caused_by_lesson(first)) != 1:
            return False, "a lesson for this module is not one `proposed` row whose cause is {kind: lesson, input: the document's hash, id: the item's ID}"
        if any(r["cause"].get("input") != sha for r in self._caused_by_lesson(first)):
            return False, "the cause of a row made from a lesson names the lesson's document by its hash"
        problems, _ = self.judged[path]
        if problems:
            return False, "; ".join(problems[:3])
        if any(c["cause"]["kind"] == "lesson" for c in first["changes"]):
            return False, "a lesson changed an item by itself: it only proposes"
        accept = self._lesson_decision(item, "accept", "person:kit", "accept")
        code, second_path, second = self.document([*self.inputs, lesson, accept, path], T2, self.folder("lesson-accept"))
        if second is None:
            return False, f"a person's accept about a lesson gave exit {code} and no document"
        problems, _ = self.judged[second_path]
        if problems:
            return False, "; ".join(problems[:3])
        row = self._lesson_row(second, lesson)
        said = [r for r in second["read"] if r["kind"] == "decision" and r["id"] == "kit-accept"]
        if len(row) != 1 or len(said) != 1:
            return False, "a person's decision about a lesson, and the lesson, are each under `read`"
        waiting = self._caused_by_lesson(second)
        if row[0]["effect"] == "applied":
            if waiting or not second["changes"] or said[0]["effect"] != "applied":
                return False, "the accept was read as applied: the row is gone, a `changes` row says what changed, the decision is `applied`"
        elif row[0]["effect"] == "nothing-to-change":
            if len(waiting) != 1 or said[0]["effect"] != "nothing-to-change":
                return False, "an accept the module cannot apply leaves the row waiting and is `nothing-to-change`"
        else:
            return False, f"an accept about a lesson is read as {row[0]['effect']}, not applied (or nothing-to-change where the module cannot apply it)"
        reject = self._lesson_decision(item, "reject", "person:kit", "reject")
        code, third_path, third = self.document([*self.inputs, lesson, reject, path], T2, self.folder("lesson-reject"))
        if third is None:
            return False, f"a person's reject about a lesson gave exit {code} and no document"
        if self._caused_by_lesson(third) or self._lesson_row(third, lesson)[0]["effect"] != "rejected":
            return False, "a reject removes the row made from the lesson and the lesson is read as `rejected`"
        code, fourth_path, fourth = self.document([*self.inputs, lesson, reject, third_path], T3, self.folder("lesson-again"))
        if fourth is None or self._caused_by_lesson(fourth):
            return False, "a rejected lesson is proposed again while its hash is unchanged"
        problems = [*self.judged[third_path][0], *self.judged[fourth_path][0]]
        return not problems, "; ".join(problems[:3])

    def rule_lesson_model(self):
        """E1 (d): with no list handed in, a `model:` or `persona:` decision about a lesson counts for nothing: it is `read` with the effect
        `counts-for-nothing`, listed under `unused` with `fault: false`, and the row made from the lesson stays."""
        if self._writes_lessons():
            return True, self.NOT_RUN
        lesson, item, code, path, first = self._lesson_cycle1()
        if first is None:
            return False, "no document"
        for by in ("model:kit", "persona:kit"):
            decision = self._lesson_decision(item, "accept", by, by.split(":")[0])
            code, second_path, second = self.document([*self.inputs, lesson, decision, path], T2, self.folder("lesson-" + by.split(":")[0] + "-out"))
            if second is None:
                return False, f"a decision by {by} about a lesson gave exit {code} and no document"
            name = by.split(":")[0]
            said = [r for r in second["read"] if r["kind"] == "decision" and r["id"] == f"kit-{name}"]
            if len(said) != 1 or said[0]["effect"] != "counts-for-nothing":
                return False, f"a decision by {by} about a lesson, with no list handed in, is not `read` with the effect `counts-for-nothing`"
            if len(self._caused_by_lesson(second)) != 1 or second["changes"]:
                return False, f"a decision by {by} about a lesson changed something: the row made from the lesson stays"
            if [r for r in second["read"] if r["kind"] == "lesson" and r["id"] == self.LESSON_ID][0]["effect"] != "proposed":
                return False, "the lesson stays `proposed` after a decision that counts for nothing"
            if not any(r["name"] == f"{name}.toml" and r["fault"] is False for r in second["unused"]):
                return False, f"a decision by {by} about a lesson is not under `unused` with fault: false"
            problems = self.judged[second_path][0]
            if problems:
                return False, "; ".join(problems[:3])
        return True, ""

    # ---- revision 6: delegated decisions (docs/revision-6.md)
    ACT, LIST_ID, LEVEL_ID, ROLE = "ACT-01", "ACTIONS-0001", "LEVEL-0001", "kit-role"
    SAME_ID_A, SAME_ID_B = "PRP-0101", "PRP-0102"
    SAME_GAP = "these concern {} and may not all be wanted"          # {} is the ID of the item they concern (Q2)
    SAME_CLOSES = "decide which of them is wanted; deciding one does not decide the other"

    def _delegation_off(self):
        """(whether the delegation rules are not run, why): the module that writes the lessons, and a module no item of which a lesson can change,
        have nothing a delegate's decision about a lesson could apply to."""
        if self._writes_lessons():
            return True, self.NOT_RUN
        if self._phase_says("lessons") == "none":
            return True, "not run: phase.lessons is none: no item kind of this module can be changed by a lesson"
        return False, ""

    def _authority(self, name, issued_by="person:kit", level="routine", from_level="routine", restraint=None, actions=True, levels=("routine", "raised")):
        """(the list's path, the level record's path, the list's hash) of a list of authorized actions the kit makes: one action (accept, any
        library, any kind, role kit-role) from `from_level`, and the restraint asked for."""
        folder = self.folder("authority-" + name)
        q = lambda v: json.dumps(v, ensure_ascii=True)
        lines = [f'schema = "{records.ACTIONS}"', f"id = {q(self.LIST_ID)}", f"issued_by = {q(issued_by)}", 'made_at = "2026-12-01T09:00:00Z"',
                 "levels = [" + ", ".join(q(w) for w in levels) + "]", ""]
        if actions:
            lines += ["[[action]]", f"id = {q(self.ACT)}", 'what = "Accept what a lesson proposes"', 'decision = "accept"', 'library = "*"',
                      f"role = {q(self.ROLE)}", f"from_level = {q(from_level)}", 'tell = "after"', 'checked_by = "hub decide check"', ""]
        if restraint:
            lines += ["[[restraint]]", 'id = "RST-01"', 'what = "No delegate decides anything"', 'library = "*"', "never = true",
                      'checked_by = "hub decide check"', ""]
        listed = folder / "actions.toml"
        listed.write_text("\n".join(lines), encoding="utf-8")
        marked = folder / "level.toml"
        marked.write_text("\n".join([f'schema = "{records.LEVEL}"', f"id = {q(self.LEVEL_ID)}", f"level = {q(level)}", 'set_by = "person:kit"',
                                     'made_at = "2026-12-01T10:00:00Z"', ""]), encoding="utf-8")
        return listed, marked, inputs_module.read_input(listed).sha256

    def _delegate_decision(self, item, name, sha, level="routine", by="model:kit", decision="accept", entry=None):
        """A decision about a lesson item made under the list: `origin` delegated, `as_role` the role of the entry, `under` the list, entry and level."""
        under = {"actions": self.LIST_ID, "actions_sha256": sha, "entry": entry or self.ACT, "level": level}
        form = records.form("decision", library="learn", id=item["id"], sha256=item["sha256"], under=under, role=self.ROLE)
        form = form.replace('id = ""   # a plain token', f'id = "kit-{name}"   # a plain token', 1).replace('decision = ""', f'decision = "{decision}"', 1)
        form = form.replace('by = "person:"', f'by = "{by}"', 1).replace('made_at = ""', f'made_at = "{self.T2}"', 1)
        path = self.folder("delegate-" + name) / f"{name}.toml"
        path.write_text(form, encoding="utf-8")
        return path

    T2 = T2

    def _delegated_cycle(self, name, **fields):
        """Cycle 1 with a lesson, then a cycle 2 handed a delegate's decision about it under a list made with `fields`: (lesson, path of cycle 1, the
        second document's path, its data, the decision's read rows, the hash of the list), or a (False, why) pair."""
        lesson, item, code, path, first = self._lesson_cycle1()
        if first is None:
            return None, "no document"
        listed, marked, sha = self._authority(name, **{k: v for k, v in fields.items() if k in ("issued_by", "level", "from_level", "restraint", "levels")})
        decision = self._delegate_decision(item, name, sha, **{k: v for k, v in fields.items() if k in ("level", "by", "decision", "entry")})
        code, second_path, second = self.document([*self.inputs, lesson, listed, marked, decision, path], self.T2, self.folder("delegate-out-" + name))
        if second is None:
            return None, f"a delegate's decision about a lesson gave exit {code} and no document"
        said = [r for r in second["read"] if r["kind"] == "decision" and r["id"] == f"kit-{name}"]
        return (lesson, path, second_path, second, said, sha), ""

    def _counts_for_nothing(self, got, why):
        lesson, path, second_path, second, said, sha = got
        if len(said) != 1 or said[0]["effect"] != "counts-for-nothing" or "under" in said[0]:
            return False, f"a decision that {why} is not `read` with the effect `counts-for-nothing`"
        if len(self._caused_by_lesson(second)) != 1 or second["changes"]:
            return False, f"a decision that {why} changed something: the row made from the lesson stays"
        if not any(r["name"] == f"{said[0]['id'][4:]}.toml" and r["fault"] is False for r in second["unused"]):
            return False, f"a decision that {why} is not under `unused` with fault: false"
        problems = self.judged[second_path][0]
        return (not problems), "; ".join(problems[:3])

    @staticmethod
    def _authority_unused(second):
        """P8: the names of a list of authorized actions or a level record that the document set aside under `unused` (a module reads both: never unused)."""
        out = []
        for row in second.get("unused", []):
            for name in [row.get("name"), *(row.get("names") or [])]:
                if isinstance(name, str) and (name.endswith("actions.toml") or name.endswith("level.toml")):
                    out.append(name)
        return out

    def rule_delegate_counts(self):
        """Revision 6: a model's decision under an entry of a list a person issued, made at a level at or above the entry's, COUNTS: it is applied as a
        person's accept would be (the row goes and the item changes, or the row waits with `nothing-to-change` where the module cannot apply it), the
        decision is `read` with `under` (the entry and the level), and a `changes` row cites the decision with the list and the entry in `also`."""
        off, why = self._delegation_off()
        if off:
            return True, why
        got, why = self._delegated_cycle("counts")
        if got is None:
            return False, why
        lesson, path, second_path, second, said, sha = got
        problems = self.judged[second_path][0]
        if problems:
            return False, "; ".join(problems[:3])
        if self._authority_unused(second):
            return False, "a list of authorized actions or a level record is listed under `unused`: a module reads both"
        if len(said) != 1 or said[0]["effect"] not in ("applied", "nothing-to-change"):
            return False, "a delegate's decision that counts is not `read` as a person's accept is (applied, or nothing-to-change where the module cannot apply it)"
        if said[0].get("under") != {"entry": self.ACT, "level": "routine"}:
            return False, "the `read` row of a decision that counts under an entry carries `under`: {entry, level}"
        if said[0]["effect"] == "applied":
            cited = [c for c in second["changes"] if c["cause"].get("kind") == "decision" and c["cause"].get("id") == "kit-counts"]
            if not cited or not any(a.get("kind") == "record" and a.get("input") == sha and a.get("id") == self.ACT for c in cited for a in c.get("also", [])):
                return False, "a change made on a delegate's decision cites the decision and, in `also`, the list and the entry"
        elif len(self._caused_by_lesson(second)) != 1:
            return False, "a decision that counts and cannot be applied leaves the row waiting"
        accept = self._lesson_decision(self._lesson_document()[1], "accept", "person:kit", "person-accept")
        code, person_path, person = self.document([*self.inputs, lesson, accept, path], T2, self.folder("delegate-person-out"))
        if person is None or [r["effect"] for r in person["read"] if r["id"] == "kit-person-accept"] != [said[0]["effect"]]:
            return False, "a delegate's decision that counts is not applied exactly as a person's accept is"
        return True, ""

    def rule_delegate_below(self):
        """Revision 6: the level in force is below the entry's `from_level`: the decision counts for nothing."""
        off, why = self._delegation_off()
        if off:
            return True, why
        got, why = self._delegated_cycle("below", from_level="raised", level="routine")
        if got is None:
            return False, why
        ok, why = self._counts_for_nothing(got, "is made below the level its entry allows")
        if not ok:
            return ok, why
        return self._malformed_decision()

    def _malformed_decision(self):
        """6.1 P6: a decision that is not well formed (here its `under` holds no list hash) is not asked of the rule: it is under `unused` with
        `fault: true` and has NO `read` row."""
        lesson, item, code, path, first = self._lesson_cycle1()
        if first is None:
            return False, "no document"
        listed, marked, sha = self._authority("whole")
        decision = self._delegate_decision(item, "whole", "not-a-hash")
        code, second_path, second = self.document([*self.inputs, lesson, listed, marked, decision, path], self.T2, self.folder("delegate-whole-out"))
        if second is None:
            return False, f"a decision that is not well formed gave exit {code} and no document"
        if [r for r in second["read"] if r["kind"] == "decision"]:
            return False, "a decision that is not well formed is not read: it has no `read` row"
        if not any(r["name"] == "whole.toml" and r["fault"] is True for r in second["unused"]):
            return False, "a decision that is not well formed is under `unused` with fault: true and the problem"
        problems = self.judged[second_path][0]
        return (not problems), "; ".join(problems[:3])

    def rule_restraint(self):
        """Revision 6: a restraint with `never` overrides every action."""
        off, why = self._delegation_off()
        if off:
            return True, why
        got, why = self._delegated_cycle("restrained", restraint=True)
        if got is None:
            return False, why
        return self._counts_for_nothing(got, "is made under a restraint that says never")

    def rule_list_not_a_persons(self):
        """Revision 6: a list that no person issued counts for nothing, and so does every decision made under it."""
        off, why = self._delegation_off()
        if off:
            return True, why
        got, why = self._delegated_cycle("notaperson", issued_by="model:kit")
        if got is None:
            return False, why
        return self._counts_for_nothing(got, "is made under a list that no person issued")

    def rule_person_whatever(self):
        """Revision 6: a person's decision counts whatever the list says: here a list with a restraint that says never, no action, and a level record."""
        off, why = self._delegation_off()
        if off:
            return True, why
        lesson, item, code, path, first = self._lesson_cycle1()
        if first is None:
            return False, "no document"
        listed, marked, sha = self._authority("whatever", restraint=True, actions=False)
        accept = self._lesson_decision(item, "accept", "person:kit", "accept")
        code, second_path, second = self.document([*self.inputs, lesson, listed, marked, accept, path], T2, self.folder("delegate-person-list-out"))
        if second is None:
            return False, f"a person's accept with a list handed in gave exit {code} and no document"
        said = [r for r in second["read"] if r["kind"] == "decision" and r["id"] == "kit-accept"]
        if len(said) != 1 or said[0]["effect"] not in ("applied", "nothing-to-change") or "under" in said[0]:
            return False, "a person's decision counts whatever the list says: it is read as applied, with no `under`"
        problems = self.judged[second_path][0]
        return (not problems), "; ".join(problems[:3])

    def _lessons_about_one_item(self, item_id):
        """A LEARN-shaped document with two lessons for the module under test that both name the same item of the module's own document in `concerns`."""
        folder = self.folder("lesson-same-item")
        items, rows = [], []
        for ident, text in ((self.SAME_ID_A, "Look again at the first source of this item."), (self.SAME_ID_B, "Look again at the second source of this item.")):
            one = phasedoc.new_item(ident, "proposal", text, state="proposed", for_=self.token, asks="change", concerns=[f"{self.token}:{item_id}"], carried=True)
            items.append(one)
            rows.append({"id": ident, "item": None, "change": "added", "text": text, "carried": True,
                         "cause": {"kind": "proposal", "input": "1" * 64, "id": "kit-proposal-" + ident, "name": "proposal.toml"}})
        text = phasedoc.make({"library": "learn", "version": "0.1.0", "case": CASE, "made_at": T1, "headline": "Two lessons about one item.",
                              "built_from": [], "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": rows,
                              "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []}, strict=False)
        path = folder / phasedoc.file_name("learn", T1)
        path.write_text(text, encoding="utf-8")
        return path

    def rule_same_item(self):
        """Revision 6: when two or more of the module's own rows that came from lessons or proposals concern the same item, each carries a `beside` row
        `Also about this item` naming the others (ID and text), and the document holds ONE gap for a person, `these concern <ID> and may
        not all be wanted` (the ID of the item, Q2), whose `closes` is `decide which of them is wanted; deciding one does not decide the other`, with `items`. The module does not choose between them. The kit hands in two lessons that name one item in `concerns`;
        a module that makes no two rows about one item from them has nothing to name, and passes with a note. The rows beside each other are those
        waiting or applied in THIS document (a row applied earlier and only carried is not named); they sit on the concerned item, naming every such
        row, and are made afresh for each document, never carried."""
        off, why = self._delegation_off()
        if off:
            return True, why
        code, path, first = self.document(self.inputs, T1, self.folder("same-item-first"))
        if first is None:
            return False, "no document"
        item = next((i for i in first["items"] if i["state"] == "current" and not i.get("legend")), None)
        if item is None:
            return True, "not run: the document has no current item for a lesson to concern"
        lessons = self._lessons_about_one_item(item["id"])
        code, second_path, second = self.document([*self.inputs, lessons, path], T2, self.folder("same-item-out"))
        if second is None:
            return False, f"two lessons about one item gave exit {code} and no document"
        problems = self.judged[second_path][0]
        if problems:
            return False, "; ".join(problems[:3])
        wanted = {self.SAME_ID_A, self.SAME_ID_B}
        rows = [r for r in second["proposed"] if any(c.get("kind") == "lesson" and c.get("id") in wanted for c in causes(r))]
        held = next((i for i in second["items"] if i["id"] == item["id"]), {})
        named = [b for b in held.get("beside", []) if b.get("label") == "Also about this item"]
        if len(rows) < 2:
            return True, "the two lessons made fewer than two rows: nothing to name"
        for row in rows:
            if not any(b.get("id") == row["id"] and "input" not in b and row["text"][:40] in b.get("text", "") for b in named):
                return False, (f"the row {row['id']} is about the item {item['id']}, which other rows are about, and no `Also about this item` row of the item "
                               "names it (`{label, id, text}`, the ID of a row of this document, no `input`, its text)")
        gaps = [g for g in second["gaps"] if g.get("for") == "person" and g.get("text") == self.SAME_GAP.format(item["id"])]
        if len(gaps) != 1 or not {r["id"] for r in rows} <= set(gaps[0].get("items", [])):
            return False, (f"rows about the same item are ONE gap for a person with the text `{self.SAME_GAP.format(item['id'])}` (the ID of the item they concern) "
                           "and `items` naming the row IDs")
        if gaps[0].get("closes") != self.SAME_CLOSES:
            return False, f"the gap about rows on the same item says what closes it in the words `{self.SAME_CLOSES}`"
        code, third_path, third = self.document([*self.inputs, lessons, second_path], T3, self.folder("same-item-again"))
        if third is not None:          # P3: made afresh: a row carried from the second document is not kept beside the new one
            if self.judged[third_path][0]:
                return False, "the next document: " + "; ".join(self.judged[third_path][0][:3])
            for one in third["items"]:
                ids = [b.get("id") for b in one.get("beside", []) if b.get("label") == "Also about this item"]
                if len(ids) != len(set(ids)):
                    return False, f"the next document: the item {one['id']} has `Also about this item` rows carried from the earlier document beside new ones (made afresh, never carried)"
        return True, ""


    def rule_attention(self):
        """5.2 H1: an item addressed to this module that asks only for attention is READ, once, with the effect `noted` (its sender and its text in
        the row); no row of `proposed` or `changes` is caused by it; section 2 lists it under `### For your attention` and not as a decision. The
        item beside it that asks for a change is read as before."""
        if self._writes_lessons():
            return True, self.NOT_RUN
        lesson, item = self._lesson_document(attention=True)
        folder = self.folder("lesson-attention-out")
        code, path, first = self.document([*self.inputs, lesson], T1, folder)
        if first is None or code not in (0, 3):
            return False, f"a lesson and a lead handed in gave exit {code} and no document"
        sha = phasedoc.parse(lesson)[0]["sha256"]
        lead = self._lesson_row(first, lesson, ident=self.LEAD_ID)
        if len(lead) != 1 or lead[0]["effect"] != "noted":
            return False, "an item that asks for attention is read once under `read` with the effect `noted`"
        if lead[0].get("from") != "learn" or lead[0].get("text") != self.LEAD_TEXT:
            return False, "the read row of an item that asks for attention says who sent it (`from`) and its text (`text`)"
        led = lambda r: any(c.get("kind") == "lesson" and c.get("id") == self.LEAD_ID for c in causes(r))
        if any(led(r) for r in [*first["proposed"], *first["changes"]]):
            return False, "an item that asks only for attention is a row of `proposed` or `changes`: it is not put up for a decision"
        if any(i.get("state") == "proposed" and i.get("text") == self.LEAD_TEXT for i in first["items"]):
            return False, "an item that asks only for attention became a proposed item"
        row = [r for r in first["for_a_person"] if r.get("id") == self.LEAD_ID]
        if len(row) != 1 or row[0].get("kind") != "attention":
            return False, "an item that asks for attention is one row of section 2 of the kind `attention`, never a decision"
        text = path.read_text(encoding="utf-8")
        above = text.split("## 3. What to do", 1)[0]
        if above.count(phasedoc.ATTENTION_HEADING) != 1 or f"learn {self.LEAD_ID}: {self.LEAD_TEXT}" not in above.split(phasedoc.ATTENTION_HEADING, 1)[-1]:
            return False, f"`{phasedoc.ATTENTION_HEADING}` ends `Needs a person` with the line `learn {self.LEAD_ID}: <its text>`"
        mine = self._lesson_row(first, lesson)
        if len(mine) != 1 or mine[0]["effect"] not in (("noted", "proposed") if self._phase_says("lessons") == "none" else ("proposed",)):
            return False, "the item beside it that asks for a change is not read as before"
        problems, _ = self.judged[path]
        return (not problems), "; ".join(problems[:3])

    def rule_catalogue(self):
        """E8: a catalogue snapshot is an input like any other, handed in as a path: it is a row of `built_from` of kind `catalogue`, no fault, the
        same exit as without it. `--catalogue FILE` is an optional older spelling: where it is accepted it gives the same bytes."""
        folder = self.folder("catalogue")
        snapshot = folder / "catalogue.json"
        snapshot.write_text(json.dumps({"schema": "library-catalogue/1", "library": "hunt", "version": "0.1.0",
                                        "items": [{"id": "T1059", "text": "a technique"}]}, sort_keys=True), encoding="utf-8")
        base = self.phase(self.inputs, T1, "--json")[0]
        code, path, data = self.document([*self.inputs, snapshot], T1, self.folder("catalogue-out"))
        if data is None or code != base:
            return False, f"a catalogue handed in as an input gave exit {code} (without it: {base}) and no document" if data is None else \
                f"a catalogue handed in as an input is not a fault: exit {code}, without it {base}"
        if not any(r["name"] == "catalogue.json" and r["kind"] == "catalogue" for r in data["built_from"]):
            return False, "a catalogue handed in is not a row of built_from of kind catalogue"
        if any(r.get("fault") and "catalogue" in r["name"] for r in data["unused"]):
            return False, "a catalogue handed in is listed under unused with fault: true"
        problems = self.judged[path][0]
        if problems:
            return False, "; ".join(problems[:3])
        spelt = self.phase(self.inputs, T1, "--json", "--catalogue", snapshot)
        if spelt[0] != 2 and spelt[1] != self.phase([*self.inputs, snapshot], T1, "--json")[1]:
            return False, "`--catalogue FILE` is accepted and does not give the bytes of the catalogue handed in as an input"
        return True, ""

    def rule_help(self):
        """E8: `<command> phase --help` prints usage and exits 0, in every module; it makes nothing."""
        before = sorted(p.name for p in self.work.iterdir())
        code, out, err = self.call("phase", "--help")
        if code != 0:
            return False, f"`phase --help` gave exit {code}, not 0"
        if "usage" not in out.lower() or "phase" not in out.lower():
            return False, "`phase --help` does not print usage on standard output"
        if sorted(p.name for p in self.work.iterdir()) != before:
            return False, "`phase --help` wrote something"
        return True, ""

    def rule_checkers_agree(self):
        """The independent checker and the library's own agree, for every document the kit made, on problem or none."""
        if self.disagree:
            return False, "; ".join(self.disagree[:3])
        return True, f"{len(self.judged)} documents judged"

    def rule_no_machine(self):
        secrets = {str(self.work), str(Path.home()), *(str(Path(p).resolve().parent) for p in self.inputs),
                   *phasedoc.machine_names(), os.getcwd()}
        text = "\n".join(self.output)
        for secret in sorted(secrets):
            if len(secret) >= 4 and secret not in ("/", "/tmp") and secret in text:
                return False, "something printed names the machine, an account or a path"
        return True, ""

    def rule_describe(self):
        code, out, err = self.call("describe", "--json")
        try:
            said = json.loads(out)
        except ValueError:
            return False, f"describe --json did not print JSON (exit {code})"
        if code != 0:
            return False, f"describe --json gave exit {code}"
        found = describe.phase_problems(said)
        if found:
            return False, "; ".join(found[:4])
        if said.get("library") != self.token:
            return False, "describe names another library than the documents do"
        return True, ""


def causes(row):
    """The cause of a `changes` or `proposed` row and every cause of its `also`."""
    return [row["cause"], *row.get("also", [])]


def run(command, inputs, work, changed=None, token=None, registry=None, env=None, ask=None):
    """Every rule of 17.2 to 17.10 that can be tried from outside, as a list of Result, in the order of RULES. The token is read
    from `describe --json` unless given. `ask`: the extra words that make a module that asks a sibling ask (for example
    `["--ask", "path=..."]`); the rule `a-saved-answer-replays-exactly` runs only where describe lists `phase.asks`."""
    kit = Kit(command, inputs, work, changed, token, registry, env, ask)
    if kit.token is None:
        code, out, _ = kit.call("describe", "--json")
        try:
            kit.token = json.loads(out)["library"]
        except (ValueError, KeyError, TypeError):
            kit.token = "unknown"
    steps = [("same-bytes", kit.rule_same_bytes), ("text-from-data", kit.rule_text_from_data), ("input-order", kit.rule_input_order),
             ("missing-input-is-a-gap", kit.rule_missing_input), ("bad-path-is-exit-2", kit.rule_bad_path),
             ("out-needs-made-at", kit.rule_out_needs_made_at), ("never-overwrites", kit.rule_never_overwrites),
             ("exit-codes", kit.rule_exit_codes), ("document-passes-check", kit.rule_document_passes_check),
             ("second-call-changes-nothing", kit.rule_second_call), ("changes-are-exact", kit.rule_changes_exact),
             ("every-change-has-a-cause", kit.rule_every_change_has_a_cause), ("outcome-never-edits-an-item", kit.rule_outcome_never_edits),
             ("beside-does-not-edit-an-item", kit.rule_beside), ("describe-says-17-7", kit.rule_describe), ("legend-after-the-work", kit.rule_legend),
             ("no-wording-workaround", kit.rule_no_workaround), ("a-view-is-not-a-case-document", kit.rule_view),
             ("supersede-lists-what-it-left-out", kit.rule_supersede), ("a-saved-answer-replays-exactly", kit.rule_saved_answer),
             ("a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it", kit.rule_lesson),
             ("a-models-decision-about-a-lesson-counts-for-nothing", kit.rule_lesson_model),
             ("an-item-for-attention-is-not-a-decision", kit.rule_attention),
             ("a-delegates-decision-counts-under-an-entry-at-the-level-in-force", kit.rule_delegate_counts),
             ("a-delegates-decision-below-the-level-counts-for-nothing", kit.rule_delegate_below),
             ("a-restraint-overrides-an-action", kit.rule_restraint),
             ("a-list-no-person-issued-counts-for-nothing", kit.rule_list_not_a_persons),
             ("a-persons-decision-counts-whatever-the-list-says", kit.rule_person_whatever),
             ("rows-about-the-same-item-are-named-beside-each-other", kit.rule_same_item),
             ("a-catalogue-is-an-input", kit.rule_catalogue),
             ("phase-help-works", kit.rule_help), ("checkers-agree", kit.rule_checkers_agree)]
    results = []
    for name, step in steps:
        try:
            ok, detail = step()
        except Exception as error:                       # a library that breaks a rule badly is a failed rule, not a crash
            ok, detail = False, f"the kit could not run the rule: {type(error).__name__}"
        results.append(Result(name, bool(ok), detail))
    ok, detail = kit.rule_no_machine()
    results.append(Result("no-path-machine-or-account", ok, detail))
    return results


def failures(results):
    return [r for r in results if not r.ok]

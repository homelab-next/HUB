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
         "no-wording-workaround", "a-view-is-not-a-case-document", "supersede-lists-what-it-left-out", "a-saved-answer-replays-exactly", "checkers-agree", "no-path-machine-or-account")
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
        for item in data["items"]:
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
             ("checkers-agree", kit.rule_checkers_agree)]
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

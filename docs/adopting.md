# Adopting the phase-document contract: for a library author

This is the practical side of part 17 (`docs/contract-17.md`). The contract is the specification; this says what to write and how to prove it.
HUB takes no action: neither does a phase.

## 1. The verb

    <command> phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json]

| Flag | What your command does |
|---|---|
| `INPUT` | any number of paths, in any order; the order must not change the bytes |
| `--case` | copied into the document as `case`; optional |
| `--made-at` | the only time in the document; UTC `YYYY-MM-DDTHH:MM:SSZ`; never read a clock |
| `--out DIR` | write `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md` with `phasedoc.write`, print the NAME of the file, never its path. Without `--made-at`: exit 2. A file that exists: exit 1 |
| `--context` | the private overlay, as your library already reads it |
| `--json` | print only the data block (the canonical JSON line), for a program; with no flag, print the Markdown |

Exit codes: 0 a document was made, whatever it lists as assumed or as a gap; 3 a document was made and an input could not be used at all, was cut
at a limit, or had its text changed by hand (`phasedoc.exit_code(data)` reads the `unused` rows marked `fault`); 1 a check failed or the file exists; 2
a bad argument or a path that does not exist (`inputs.missing(paths)`).

## 2. Reading the inputs

`inputs.read_all(paths)` reads every path as hostile input and returns a `Loaded`: its `items` (each with a `kind`, a `sha256`, its parsed
value or text), `built_from()` for the data block, `unused()` for the rows of what could not be used, `documents_of(token)` (newest first; the
first is your `revised_from`, the rest are marked `earlier`), `records(schema)`, `texts()` and `recheck(old, item)`.

- A line of the owner's text is an item only through a `phase-proposal/1` a person took (`records.taken`). `inputs.match_proposal` finds the line
  by the file's name and the line's own text; the hash and the line number are hints. Lines nobody turned into anything are ONE gap, with the count.
- Not handed in is not taken back: `recheck` says `holds`, `gone` (the file was handed in again and no longer says it: retire the item),
  `not-handed-in` (keep the item; make a gap that says it could not be re-checked) or `unrooted`.
- A decision applies to an item by its ID, and only when its `sha256` is still the item's (`records.locate` says `same`, `reworded` or `missing`).
  Only a `person:` counts (`records.counts`); a model's decision goes under `unused`, not a fault.
- An outcome never edits an item.

## 3. The data

Hand a dict to `phasedoc.prepare(data)` (it returns the data as it will be written and the beginnings of any text it had to cut: add an `unused` row
with `fault: true` for a cut) or straight to `phasedoc.make(data)`. Every text becomes one line of at most 400 characters.

| Key | What you give |
|---|---|
| `schema` | set for you: `phase-document/1` |
| `library`, `version` | your token in the registry (not an alias) and your version |
| `case`, `made_at` | what the hub gave; either may be null |
| `headline` | one or two lines: what this is and what it asks of the reader |
| `built_from` | `inputs.read_all(paths).built_from()` |
| `revised_from` | `{name, sha256}` of your newest earlier document, else null |
| `items` | `phasedoc.new_item(id, kind, text, state, rests_on, recommended, because, detail)`; `sha256` is set for you |
| `assumptions` | `{id, text, stands_in_for}` |
| `gaps` | `{id, text, closes, for}`; `for` is `person`, `hub` or a registry token; add `question` to link a gap to an unanswered question |
| `for_a_person` | derived for you (every gap for a person, every proposed item, every proposed change); give it only to add rows |
| `changes` | `phasedoc.diff(old, new)` rows, each with a `cause` `{kind, input, id?, name?}`; the kinds are `upstream-item`, `decision`, `lesson`, `proposal`, `owner-line` |
| `proposed` | `{id, item, text, cause}`: a judgement that waits for a decision; not in `changes` until applied |
| `asked`, `answers` | `{id, module, question}` and `{question, sha256}` |
| `read` | `{kind, input, id, done, changed}`; the rows that changed nothing print as one line |
| `unused` | `{name, why, earlier?, fault?}` |
| `suggested_timing` | `{text, label: "suggestion"}` |
| `sha256` | set for you: the data hash over every key but itself |

Item states are `current`, `proposed`, `retired`; what was done about an item is never part of it. An item's `sha256` covers its kind, text and the IDs it
rests on (`rests_on` is `[{input, id}]`: the data hash of the input and the item in it); not the input hashes, its state, or its own ID. An item is
never dropped, only retired. IDs keep the library's shape (the registry) and are never reused.

Carry-forward: start from your `revised_from` items and change only what an input touches. `phasedoc.verify_changes(old, new, changes)` returns the
problems of a `changes` list; it must be exactly `diff(old, new)`, each row with a cause that is among the inputs.

`phasedoc.screens(text)` measures sections 1 to 5: a screen is 40 lines of at most 120 characters, and your test asserts `<= 2`.

## 4. What `describe --json` says (17.7)

Under `phase`, with these keys (`hublib.describe.PHASE_KEYS`; `describe.phase_problems(said)` checks them):

| Key | What |
|---|---|
| `inputs` | the input kinds you understand, from `document`, `record`, `folder`, `catalogue`, `answer`, `text` |
| `item_kinds` | your item kinds |
| `id_shape` | per item kind, the shape of its IDs, a regular expression |
| `same_thing` | per item kind, what makes two items the same |
| `catalogues` | the catalogues of other libraries you draw on |
| `siblings` | the siblings you may ask, read-only |
| `reference_content` | which of your records are reference content |
| `case_work` | which of your records are case work |
| `complete_input` | the input that, when complete, lets you answer with no gaps |

Also add your item kinds and ID shapes to `hublib/data/registry.toml`; a test holds the registry to your own `describe`.

## 5. The kit

    from hublib import conformance
    results = conformance.run([python, "-m", "mylib"], inputs, work, changed=changed_inputs)
    assert all(r.ok for r in results), results

`command` is everything before `phase`. `inputs` is a complete first cycle. `changed` is the same set with an input changed (same names), for the rules
that need a change. `work` is a folder your test made and removes; the kit writes inside it only. The rules, in order:

| Rule | What the kit holds |
|---|---|
| `same-bytes` | the same inputs, case and time give the same bytes |
| `text-from-data` | the printed text is what the data renders to; `--json` is the canonical block; the data hash recomputes |
| `input-order` | the order of the inputs changes nothing |
| `missing-input-is-a-gap` | an input left out is a gap, not a refusal; no input at all is exit 0 |
| `bad-path-is-exit-2` | a path that does not exist is exit 2 |
| `out-needs-made-at` | `--out` without `--made-at` is exit 2 and writes nothing |
| `never-overwrites` | an existing file is exit 1 and is untouched; the name is `<TOKEN>_<time>.md` |
| `exit-codes` | an unusable input, a hand-edited text and a hand-edited data block are exit 3 |
| `document-passes-check` | `phasedoc.check` finds no problem and no note; two screens |
| `second-call-changes-nothing` | handed its own first document, nothing changes and the text says so |
| `changes-are-exact` | with an input changed, `changes` is exactly the difference |
| `every-change-has-a-cause` | each change and proposal has a cause among the inputs |
| `outcome-never-edits-an-item` | an outcome in the inputs edits no item |
| `describe-says-17-7` | `describe --json` holds the `phase` keys above |
| `no-path-machine-or-account` | nothing printed names a path, the machine or an account |

`tests/conformance/refmod.py` is an invented `notes` phase that passes every rule; `tests/test_conformance.py` runs it broken in sixteen ways
(`--break RULE`) and shows the kit catches each. Read it first.

`hub check FILE [INPUT ...]` runs `phasedoc.check` on a document, with the inputs for the checks that need them; use it on your own output.

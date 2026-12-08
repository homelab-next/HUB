# Adopting the phase-document contract: for a library author

This is the practical side of part 17 (`docs/contract-17.md`). The contract is the specification and names every shape; this says what to
write and how to prove it. HUB takes no action: neither does a phase.

## 1. The verb

    <command> phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json]

| Flag | What your command does |
|---|---|
| `INPUT` | any number of paths, in any order; the order must not change the bytes |
| `--case` | copied into the document as `case`; optional |
| `--made-at` | the only time in the document; a real UTC time `YYYY-MM-DDTHH:MM:SSZ`, else exit 2; never read a clock |
| `--out DIR` | write `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md` with `phasedoc.write`, print the NAME of the file, never its path. Without `--made-at`: exit 2. A file that exists: exit 1 |
| `--context` | the private overlay, as your library already reads it |
| `--json` | print only the data block (the canonical JSON line), for a program; with no flag, print the Markdown |

Exit codes: 0 a document was made; 3 a document was made and an `unused` row has `fault: true` (an input that could not be used at all, a cut at a
limit, a text changed by hand; `phasedoc.exit_code(data)` reads exactly those rows and nothing else); 1 a check failed or the file exists; 2 a bad
argument or a path that does not exist (`inputs.missing(paths)`). A decision by a model, an outcome for a module that is not EVAL and an earlier
document of your own are `unused` with `fault: false`: they were understood.

## 2. Reading the inputs

`inputs.read_all(paths)` reads every path as hostile input and returns a `Loaded`: its `items` (each with a `kind`, a `sha256`, its parsed
value or text), `built_from()` for the data block, `unused()` for the rows of what could not be used, `documents_of(token)` (newest first; the
first is your `revised_from`, the rest are `unused` with `role: earlier` and `fault: false`), `records(schema)`, `texts()`, `ids_by_hash()` and
`recheck(old, item)`. The hash of each input is as 17.4 says: a document its data hash; a record, catalogue or answer the hash of its canonical
JSON; the owner's text and an unusable file its bytes; a folder the hash of its sorted `[name, hash]`.

- A line of the owner's text is an item only through a `phase-proposal/1` a person took (`records.taken`). Its ID is `ln-` and 12 hex digits of the
  folded line (`inputs.line_id`). `inputs.match_proposal` finds the line by the file's name and the line's own text; the hash and the line number are
  hints. Lines nobody turned into anything are ONE gap, with the count. A proposal and a decision each have an `id` (a plain token); two records with
  one ID are both set aside.
- Not handed in is not taken back: `recheck` says `holds`, `gone` (the file, by name, was handed in again and no longer says it: retire the item, cause
  `owner-line`), `not-handed-in` (keep the item; make a gap that says it could not be re-checked) or `unrooted`.
- A decision names an item and its hash, `about {library, item, item_sha256, proposal?}`. It applies only while the hash is still the item's (or, for a
  proposed new item, while the proposed row is there); otherwise it is `read` with effect `stale` and a row in section 2. Only a `person:` counts
  (`records.counts`); a model's decision is `read` with `counts-for-nothing` and `unused` with `fault: false`.
- An outcome never edits an item.

## 3. The data

Hand a dict to `phasedoc.prepare(data)` (it returns the data as it will be written and the beginnings of any text it had to cut: add an `unused` row
with `fault: true` for a cut) or straight to `phasedoc.make(data)`. Every text becomes one line of at most 400 characters. `prepare` sets the item
hashes, `for_a_person`, `text_sha256` and `sha256`; it refuses a row of the wrong shape.

| Key | What you give |
|---|---|
| `schema` | set for you: `phase-document/1` |
| `library`, `version` | your token in the registry (not an alias) and your version |
| `case`, `made_at` | what the hub gave; either may be null |
| `headline` | one line: what this is and what it asks of the reader |
| `built_from` | `inputs.read_all(paths).built_from()`: `{name, kind, sha256, members?}` |
| `revised_from` | `{name, sha256}` of your newest earlier document, else null |
| `items` | `phasedoc.new_item(id, kind, text, state, rests_on, recommended, because, detail, group, carried)`: `{id, kind, text, state, detail?, group?, rests_on, recommended?, because?, sha256}`; `sha256` is set for you |
| `assumptions` | `{id, text, stands_for}` |
| `gaps` | `{id, text, closes, for, question?}`; `for` is `person`, `hub` or a registry token; `question` links a gap to an unanswered question |
| `for_a_person` | derived for you: every gap for a person, every `proposed` row, every stale decision; leave it out |
| `changes` | `{item, change, cause}`: `phasedoc.diff(old, new)` rows (`added`, `changed`, `retired`) each with a `cause` `{kind, input, id?, name?}`; the kinds are `upstream-item`, `decision`, `lesson`, `proposal`, `owner-line`, `answer` |
| `proposed` | `{id, item, change, text, cause}`: a judgement, or a new item nobody has taken, that waits for a decision; `item` is null for a new item (its `id` is the item's) |
| `asked`, `answers` | `{id, module, question}` and `{asked, input}` |
| `read` | `{kind, input, id, effect}`: `kind` is `decision` or `lesson`; `effect` is `applied`, `nothing-to-change`, `stale` or `counts-for-nothing` |
| `unused` | `{name, why, fault, role?}`; `role` is `earlier` where it applies |
| `suggested_timing` | `{text, label: "suggestion"}` |
| `text_sha256` | set for you: the hash of the text above the block |
| `sha256` | set for you: the data hash over every key but itself |

A row that has a `text` may carry `carried: true` when the text was copied from something handed in (an owner line, an outcome's `what`, a lesson's
words): it is then shown as given and is not looked at for a path, a machine name or a clock time.

Item states are `current`, `proposed`, `retired`; what was done about an item is never part of it. An item's `sha256` is the SHA-256 of the canonical
JSON of `{id, kind, text, detail, group, rests_on, recommended, because}` with `rests_on` the sorted IDs only (`rests_on` is `[{input, id}]`: the data
hash of the input and the item in it); not the input hashes, not its state. An item is never dropped, only retired. IDs keep the library's shape (the
registry) and are never reused. An item that concerns the same thing as another can carry `group`: that item's ID, or a short heading.

Carry-forward: start from your `revised_from` items and change only what an input touches. `changes` is every item whose hash or state differs and
every new item that is `current` or `retired`; a `proposed` item is never in it. `phasedoc.verify_changes(old, new, changes)` returns the problems of a
`changes` list.

`phasedoc.screens(text)` measures sections 1 to 5: a screen is 40 lines of at most 120 characters. Two screens is a note for the checker; your own
test may assert `<= 2`.

### A complete minimal document

This is what `phasedoc.make` writes for a module `notes` handed nothing: one gap for the hub. Both checkers pass it
(`python3 -m hublib.lint FILE --registry hublib/data/registry.toml`, `hub check FILE`).

````markdown
# Nothing was handed in: one gap waits for the hub.

Module notes 0.1.0. Case C-1. Made 2026-12-08T09:00:00Z.

## 2. Needs a person

Nothing waits for a person.

## 3. What to do

Nothing is asked to be done: there are no items.

## 4. Assumptions

Nothing was assumed.

## 5. Gaps

| ID | Gap | What would close it | For |
|---|---|---|---|
| GAP-input | Nothing usable was handed in. | hand in the owner's text and proposals | hub |

## 6. What changed since the last one

This is the first of its kind here: there is nothing to compare with.

## 7. Asked of other modules

Nothing was asked of another module.

## 8. What it was built from

Nothing was handed in.

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[],"case":"C-1","changes":[],"for_a_person":[],"gaps":[{"closes":"hand in the owner's text and proposals","for":"hub","id":"GAP-input","text":"Nothing usable was handed in."}],"headline":"Nothing was handed in: one gap waits for the hub.","items":[],"library":"notes","made_at":"2026-12-08T09:00:00Z","proposed":[],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"21d915c28e672bca528f75569265153be4fa04b106566f84c85749c67694227f","suggested_timing":[],"text_sha256":"ba3530d3bab6a05470ea5dd4022236731976a8e868ad48d8f8282252de521b8d","unused":[],"version":"0.1.0"}
```
````

## 4. What `describe --json` says (17.7)

Under `phase`, with these keys (`hublib.describe.PHASE_KEYS`; `describe.phase_problems(said)` checks them):

| Key | What |
|---|---|
| `inputs` | the input kinds you understand, from `phase-document`, `record`, `folder`, `catalogue`, `answer`, `text` |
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
that need a change. `work` is a folder your test made and removes; the kit writes inside it only. Every document the kit makes is judged by the
independent checker (`hublib.lint`, the oracle of the kit), from the file alone and with the inputs; the library's own `phasedoc.check` is asked too,
and the two must agree. The rules, in order:

| Rule | What the kit holds |
|---|---|
| `same-bytes` | the same inputs, case and time give the same bytes |
| `text-from-data` | the text above the block is the text `text_sha256` is the hash of; `--json` is the canonical block; the data hash recomputes |
| `input-order` | the order of the inputs changes nothing |
| `missing-input-is-a-gap` | an input left out is a gap, not a refusal; no input at all is exit 0 |
| `bad-path-is-exit-2` | a path that does not exist is exit 2 |
| `out-needs-made-at` | `--out` without `--made-at` is exit 2 and writes nothing |
| `never-overwrites` | an existing file is exit 1 and is untouched; the name is `<TOKEN>_<time>.md` |
| `exit-codes` | an unusable input, a hand-edited text and a hand-edited data block are exit 3 |
| `document-passes-check` | the independent checker finds no problem and no note, from the file alone and with the inputs; two screens |
| `second-call-changes-nothing` | handed its own first document, nothing changes |
| `changes-are-exact` | with an input changed, `changes` is exactly the difference |
| `every-change-has-a-cause` | each change and proposal has a cause among the inputs |
| `outcome-never-edits-an-item` | an outcome in the inputs edits no item |
| `describe-says-17-7` | `describe --json` holds the `phase` keys above |
| `checkers-agree` | the independent checker and `phasedoc.check` agree, for every document the kit made, on whether there is a problem |
| `no-path-machine-or-account` | nothing printed names a path, the machine or an account |

`tests/conformance/refmod.py` is an invented `notes` phase that passes every rule; `tests/test_conformance.py` runs it broken in sixteen ways
(`--break RULE`) and shows the kit catches each. Read it first.

`hub check FILE [INPUT ...]` runs `phasedoc.check` on a document, with the inputs for the checks that need them; use it on your own output. The
independent checker is `python3 -m hublib.lint FILE [INPUT ...] [--registry FILE]`.

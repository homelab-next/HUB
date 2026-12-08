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
- An outcome never edits an item. What was handed in about an item goes in its `beside` (below), outside the item's hash.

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
| `built_from` | `inputs.read_all(paths).built_from()`: `{name, kind, sha256, members?, view_of?}`; `view_of` names the full document of a view that was handed in |
| `revised_from` | `{name, sha256}` of your newest earlier document, else null |
| `items` | `phasedoc.new_item(id, kind, text, state, rests_on, recommended, because, detail, group, carried, legend, shown, measure, beside)`: `{id, kind, text, state, detail?, group?, rests_on, recommended?, because?, legend?, shown?, measure?, beside?, sha256}`; `sha256` is set for you |
| `assumptions` | `{id, text, stands_for}` |
| `gaps` | `{id, text, closes, for, question?}`; `for` is `person`, `hub` or a registry token; `question` links a gap to an unanswered question |
| `for_a_person` | derived for you: every gap for a person, every `proposed` row, every stale decision; leave it out |
| `changes` | `{item, change, cause}`: `phasedoc.diff(old, new)` rows (`added`, `changed`, `retired`) each with a `cause` `{kind, input, id?, name?}`; the kinds are `upstream-item`, `decision`, `lesson`, `proposal`, `owner-line`, `answer`, and, for a record, `outcome`, `issue`, `ledger-row`, `record` |
| `proposed` | `{id, item, change, text, cause}`: a judgement, or a new item nobody has taken, that waits for a decision; `item` is null for a new item (its `id` is the item's) |
| `asked`, `answers` | `{id, module, question}` and `{asked, input}` |
| `read` | `{kind, input, id, effect}`: `kind` is `decision` or `lesson`; `effect` is `applied`, `nothing-to-change`, `stale` or `counts-for-nothing` |
| `unused` | `{name, why, fault, role?}`; `role` is `earlier` where it applies |
| `suggested_timing` | `{text, label: "suggestion"}` |
| `text_sha256` | set for you: the hash of the text above the block |
| `view_of`, `view_for` | only in a view (below): the full document's data hash, and for whom |
| `sha256` | set for you: the data hash over every key but itself |

What an item can carry beyond its text (revision 2):

- `legend: true`: the item explains how to read or act on the others. The renderer prints the actionable items first and the legend items after
  them under `### How to read this`; the legend does not count toward the two screens.
- `shown`: `[{label, text}]`, what a reader should see beside the item. It is printed as extra table columns, one for each distinct label.
  `detail` is data for programs and is never printed. State success only where there is something to state: an item with a `measure` or a `shown`
  row labelled `Success`; never a constant such as "as worded" on every row.
- `measure`: `{id, kind, indicator, target, target_in_words}`, `kind` `mop` or `moe`; `target` a whole number, a boolean, `{op, value}` (`at-least`,
  `at-most`, `equals`) or null; a decimal is null with `target_in_words`. This is how any module hands EVAL a measure.
- `beside` (revision 3): `[{label, text, input, id?}]`, what a handed-in record says about the item (an outcome, an issue, an earlier score). It is NOT
  in the hash and a change in `beside` alone is NOT a `changes` row. `input` is the hash of the input it came from, `id` the record's own ID where it has
  one. It is printed as one line `<ID>: <label>: <text>; ...` under the tables of the group, never as a column; each text is cut at 200 characters.
- `group`: an item whose `group` is another item's ID is printed directly under it, in its table, with the arrow; a heading text groups items under it.
- A cause may name a record: `outcome`, `issue`, `ledger-row` (the `id` is the row's `row`), `record`; `input` is the hash of the record. A record that has
  no `id` is a cause by its hash alone. A record that holds a list `row` of objects (a ledger) holds those row IDs, so an item may rest on one.
- The checker reads structure, never wording: a proposal that says it was `done` or `applied` needs no workaround. A proposed row is judged by where it
  is printed (under `### Proposed, not applied`, which `phasedoc.make` writes), an item's state by the `state` key only.
- A view (a narrowed print for one reader) carries `view_of` and `view_for`, is never written with `--out`, and is never `revised_from`; hand it in and it
  is read and named in `built_from` by `view_of`. Say so in `describe` under `phase.view`.

A row that has a `text` may carry `carried: true` when the text was copied from something handed in (an owner line, an outcome's `what`, a lesson's
words): it is then shown as given and is not looked at for a path, a machine name, a clock time or a hash. A path is a token that starts with `/`
and a segment and another `/` or a file-like name, or `~/`, a drive letter path, a UNC path, `file://` (17.12.12): a key such as `a/b` is not one.

Item states are `current`, `proposed`, `retired`; what was done about an item is never part of it. An item's `sha256` is the SHA-256 of the canonical
JSON of `{id, kind, text, detail, group, rests_on, recommended, because, legend, shown, measure}` with `rests_on` the sorted IDs only (`rests_on` is
`[{input, id}]`: the data hash of the input and the item in it), `legend` false when absent; not the input hashes, not its state. An item is never dropped, only retired. IDs keep the library's shape (the
registry) and are never reused. An item that concerns the same thing as another can carry `group`: that item's ID, or a short heading.

Carry-forward: start from your `revised_from` items and change only what an input touches. `changes` is every item whose hash or state differs and
every new item that is `current` or `retired`; a `proposed` item is never in it. `phasedoc.verify_changes(old, new, changes)` returns the problems of a
`changes` list.

`phasedoc.screens(text)` measures sections 1 to 5, the legend not counted: a screen is 40 lines of at most 120 characters. Two screens is a note for
the checker; your own test may assert `<= 2`. `phasedoc.check(path, inputs, registry=REGISTRY)` takes the registry as an argument (default: the packaged
one) and reads the inputs with it; patch nothing. `inputs.read_all(paths, registry)` likewise.

### A complete minimal example

This is what `phasedoc.make` writes for a module `notes` handed one ledger (an `eval-ledger/1` record; the registry lists it). It shows a legend item
(`WORD-read`), `shown` columns (`For`, `Success`), a `measure`, and a cause that names a record (`ledger-row`). Both checkers pass it with the ledger
as the input (`python3 -m hublib.lint FILE ledger.toml --registry hublib/data/registry.toml`, `hub check FILE ledger.toml`);
`tests/test_docs.py` makes both again from `tests/conformance/story.py` and compares them with these bytes.

The input, `ledger.toml`:

```toml
schema = "eval-ledger/1"
guide = "0000000000000000000000000000000000000000000000000000000000000000"

[[row]]
row = "ROW-notes-NOTE-001"
item = "NOTE-001"
score = "partly"
```

The document:

````markdown
# One note to look at again; one waits for a person.

Module notes 0.1.0. Case C-1. Made 2026-12-08T09:00:00Z.

## 2. Needs a person

| Kind | ID | What is needed |
|---|---|---|
| proposal | NOTE-002 | Take or leave: Retire the first note. |

## 3. What to do

**note** (the state of each row is shown)

| ID | What | State | For | Success |
|---|---|---|---|---|
| NOTE-001 | Look again at the first note. | current | plans | Five reports sent. |
| NOTE-002 | Retire the first note. | proposed |  |  |

### How to read this

**word** (every row below is current)

| ID | What |
|---|---|
| WORD-read | A note marked proposed waits for a person: take it or leave it. |

## 4. Assumptions

Nothing was assumed.

## 5. Gaps

No gap.

## 6. What changed since the last one

This is the first of its kind here: there is nothing to compare with.

### Proposed, not applied

Each waits for a decision.

| ID | Item | Change | Proposal | Cause |
|---|---|---|---|---|
| NOTE-002 | (a new item) | added | Retire the first note. | ledger-row ledger.toml ROW-notes-NOTE-001 |

## 7. Asked of other modules

Nothing was asked of another module.

## 8. What it was built from

| Input | Kind | SHA-256 | Members |
|---|---|---|---|
| ledger.toml | record | 0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa |  |

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"record","name":"ledger.toml","sha256":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa"}],"case":"C-1","changes":[],"for_a_person":[{"id":"NOTE-002","kind":"proposal","text":"Take or leave: Retire the first note."}],"gaps":[],"headline":"One note to look at again; one waits for a person.","items":[{"id":"NOTE-001","kind":"note","measure":{"id":"M-01","indicator":"reports sent","kind":"mop","target":{"op":"at-least","value":5},"target_in_words":null},"rests_on":[{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa"}],"sha256":"3efede4ed2fb34c8e45b3af040ba98009397b23dd1078f21c097f43f5917bfeb","shown":[{"label":"For","text":"plans"},{"label":"Success","text":"Five reports sent."}],"state":"current","text":"Look again at the first note."},{"id":"NOTE-002","kind":"note","rests_on":[],"sha256":"c115d2c264c7285110cdb723ed3f2d1a4886ec08f947df5eb005727c02cb46ec","state":"proposed","text":"Retire the first note."},{"id":"WORD-read","kind":"word","legend":true,"rests_on":[],"sha256":"0455e26899ef51a4f3f82252882c2cd08f2b4747946dd8cfded72d4abe230b9e","state":"current","text":"A note marked proposed waits for a person: take it or leave it."}],"library":"notes","made_at":"2026-12-08T09:00:00Z","proposed":[{"cause":{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa","kind":"ledger-row","name":"ledger.toml"},"change":"added","id":"NOTE-002","item":null,"text":"Retire the first note."}],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"979fdb1f3bc246d767ea37ed00312bd4bb0769a9d707e97c994c7e46d4d0d5da","suggested_timing":[],"text_sha256":"979c8c21e9ac6c29827127ea29ea2492edaf7b6ec761d8765231c842bd9b8854","unused":[],"version":"0.1.0"}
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
| `view` | optional, only if you print views (17.3): `{option: "--for", values: [...]}`; the kit tries each value |

Your `describe` `phase` block is the source for your own kinds; `hublib/data/registry.toml` is the family's copy. Add your item kinds, their ID shapes and
the schemas you write there (a kind the registry does not list is only noted by the checker), and keep a test in your library that holds the two equal.
`hub describe --json` prints `part17_revision`: say in your own describe which revision your vendored spine follows.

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
| `outcome-never-edits-an-item` | an outcome in the inputs edits no item (what is in `beside` is not the item) |
| `beside-does-not-edit-an-item` | handing in an outcome changes `beside` and no item hash, state or `changes` row, and both checkers pass the document |
| `describe-says-17-7` | `describe --json` holds the `phase` keys above |
| `legend-after-the-work` | with a legend item, `### How to read this` is printed once, after every actionable item; legend items are after it |
| `no-wording-workaround` | a proposal whose text holds `done`, `applied` and `accepted` is handed in: no problem is found and its text is shown as given |
| `a-view-is-not-a-case-document` | if `describe` names a view: it carries `view_of` and `view_for`, is never written with `--out`, passes the checker, and handed in is named by `view_of` in `built_from` and is not `revised_from` |
| `checkers-agree` | the independent checker and `phasedoc.check` agree, for every document the kit made, on whether there is a problem |
| `no-path-machine-or-account` | nothing printed names a path, the machine or an account |

`tests/conformance/refmod.py` is an invented `notes` phase that passes every rule; `tests/test_conformance.py` runs it broken in nineteen ways
(`--break RULE`) and shows the kit catches each. Read it first.

`hub check FILE [INPUT ...]` runs `phasedoc.check` on a document, with the inputs for the checks that need them; use it on your own output. The
independent checker is `python3 -m hublib.lint FILE [INPUT ...] [--registry FILE]`.

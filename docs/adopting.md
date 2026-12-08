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
| `items` | `phasedoc.new_item(id, kind, text, state, rests_on, recommended, because, detail, group, carried, legend, shown, measure, beside, concerns, under)`: `{id, kind, text, state, detail?, group?, rests_on, recommended?, because?, legend?, shown?, measure?, beside?, concerns?, under?, sha256}`; `sha256` is set for you |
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
| `supersedes`, `incorporates`, `not_carried` | only when you supersede or incorporate (below): `{name, sha256}`; a list of those; the rows of what was left out |
| `arguments` | only when a module-specific argument changed what the document says: `{period: "2027 Q1"}`, names without dashes |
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
- `concerns` (C12) and `under` (C13): `concerns` is a list of `<token>:<id>` references or subject words, printed as a `Concerns` column; `under` is the IDs of the
  items of this document that this one sits under (its parents). Both are in the hash, sorted, and only where present; `group` stays the one rendering parent
  and is one of `under`. Never put either in `detail` as a string. `Concerns` is not a `shown` label.
- A cause `{kind: "argument", name}` (C15) says that an argument alone caused a change; the argument is in `arguments`, which section 8 prints as one line.
  An `upstream-item` cause may name an item the input holds in state `retired` (C14): that is how a retirement arrives. A row keeps one `cause` and may
  carry `also`, a list of further causes (C3).
- A cause may name a record: `outcome`, `issue`, `ledger-row` (the `id` is the row's citable ID: `<row>#<key>` where the row has a `key`), `record`; `input` is the hash of the record. A record that has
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
(`WORD-read`), `shown` columns (`For`, `Success`), a `measure`, a `beside` row (an earlier score), `concerns`, and a cause that names a record (`ledger-row`). Both checkers pass it with the ledger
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

| ID | What | State | Concerns | For | Success |
|---|---|---|---|---|---|
| NOTE-001 | Look again at the first note. | current | hunt:T1059, reporting | plans | Five reports sent. |
| NOTE-002 | Retire the first note. | proposed |  |  |  |

NOTE-001: Score: partly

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
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"record","name":"ledger.toml","sha256":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa"}],"case":"C-1","changes":[],"for_a_person":[{"id":"NOTE-002","kind":"proposal","text":"Take or leave: Retire the first note."}],"gaps":[],"headline":"One note to look at again; one waits for a person.","items":[{"beside":[{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa","label":"Score","text":"partly"}],"concerns":["hunt:T1059","reporting"],"id":"NOTE-001","kind":"note","measure":{"id":"M-01","indicator":"reports sent","kind":"mop","target":{"op":"at-least","value":5},"target_in_words":null},"rests_on":[{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa"}],"sha256":"92942d5e68d11c1c374d3b8ca5df2918d1d506886159a10002d347e2564a7b09","shown":[{"label":"For","text":"plans"},{"label":"Success","text":"Five reports sent."}],"state":"current","text":"Look again at the first note."},{"id":"NOTE-002","kind":"note","rests_on":[],"sha256":"c115d2c264c7285110cdb723ed3f2d1a4886ec08f947df5eb005727c02cb46ec","state":"proposed","text":"Retire the first note."},{"id":"WORD-read","kind":"word","legend":true,"rests_on":[],"sha256":"0455e26899ef51a4f3f82252882c2cd08f2b4747946dd8cfded72d4abe230b9e","state":"current","text":"A note marked proposed waits for a person: take it or leave it."}],"library":"notes","made_at":"2026-12-08T09:00:00Z","proposed":[{"cause":{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa","kind":"ledger-row","name":"ledger.toml"},"change":"added","id":"NOTE-002","item":null,"text":"Retire the first note."}],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"d8f73b637cee13d7fea4db621d8fb5c495c141f65fa5a52ad2d49596644974a6","suggested_timing":[],"text_sha256":"ae4f3ba3dd31540ffa2c88dba6fe382e0c94d6b3befa89e3acad84fe55a03a87","unused":[],"version":"0.1.0"}
```
````

### Revise, incorporate, supersede

A document continues from earlier ones in one of three ways (17.5, C8). A document may revise one earlier document or supersede one, never both,
and may incorporate any number. Each example below is made by `tests/conformance/story.py` (`mode_examples`), passes both checkers with the inputs
named, and is compared with these bytes by `tests/test_docs.py`.

- **Revise** (the normal cycle): `revised_from` names your newest earlier document, you carry every item forward, and `changes` lists what differs, each
  with a cause. Inputs: `ledger.toml` (now scoring the first note `done`) and `NOTES_20261208T090000Z.md`, the earlier document. The first note is retired
  (a retirement is a `changes` row; it is never dropped) and what the ledger says is put in its `beside`.
- **Incorporate**: take in items of an earlier document of this module or of a sibling plan. Each item taken in rests on `{input: <that document's hash>, id}`,
  is `carried`, and has a `shown` row `From` with that document's name; the data block lists the document under `incorporates`. Input: `PLANS_20261208T090000Z.md`.
- **Supersede**: start fresh and replace the newest earlier document. `supersedes` names it, `revised_from` is null, `changes` is empty, and `not_carried`
  has a row for every current item of the old document that no item rests on (a legend item needs none). An item of the new document rests on an old one
  by `{input: <the old document's hash>, id: <the old item's ID>}`. Say in `describe` `phase.supersede` how you are asked to (the reference module takes
  `--supersede`). Inputs: `ledger.toml` and `NOTES_20261208T090000Z.md`.

#### Revise: `NOTES_20261215T090000Z.md`

Inputs: `ledger.toml`, `NOTES_20261208T090000Z.md`.

````markdown
# The first note is done; one note is left.

Module notes 0.1.0. Case C-1. Made 2026-12-15T09:00:00Z.

## 2. Needs a person

Nothing waits for a person.

## 3. What to do

**note** (the state of each row is shown)

| ID | What | State |
|---|---|---|
| NOTE-001 | Look again at the first note. | retired |
| NOTE-002 | Send the weekly report. | current |

NOTE-001: Score: done

## 4. Assumptions

Nothing was assumed.

## 5. Gaps

No gap.

## 6. What changed since the last one

Compared with NOTES_20261208T090000Z.md.

| Item | Change | Cause |
|---|---|---|
| NOTE-001 | retired | ledger-row ledger.toml ROW-notes-NOTE-001 |

## 7. Asked of other modules

Nothing was asked of another module.

## 8. What it was built from

| Input | Kind | SHA-256 | Members |
|---|---|---|---|
| NOTES_20261208T090000Z.md | phase-document | 7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf |  |
| ledger.toml | record | d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289 |  |

Revised from NOTES_20261208T090000Z.md, data hash 7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf.

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"phase-document","name":"NOTES_20261208T090000Z.md","sha256":"7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf"},{"kind":"record","name":"ledger.toml","sha256":"d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289"}],"case":"C-1","changes":[{"cause":{"id":"ROW-notes-NOTE-001","input":"d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289","kind":"ledger-row","name":"ledger.toml"},"change":"retired","item":"NOTE-001"}],"for_a_person":[],"gaps":[],"headline":"The first note is done; one note is left.","items":[{"beside":[{"id":"ROW-notes-NOTE-001","input":"d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289","label":"Score","text":"done"}],"id":"NOTE-001","kind":"note","rests_on":[{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa"}],"sha256":"185e14c0236959088dbcf466afef56b091dfcc8385a5ae39d50a0bcdf3724168","state":"retired","text":"Look again at the first note."},{"id":"NOTE-002","kind":"note","rests_on":[],"sha256":"214a9d5d59669fb235b4caadacd016657f6dfa3a03ccd314c34dc7ef68d554c6","state":"current","text":"Send the weekly report."}],"library":"notes","made_at":"2026-12-15T09:00:00Z","proposed":[],"read":[],"revised_from":{"name":"NOTES_20261208T090000Z.md","sha256":"7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf"},"schema":"phase-document/1","sha256":"ade03714c5603a6e2f7dab9ccd6a51ffc524d71b1d11bb30acf3c583b7fc421a","suggested_timing":[],"text_sha256":"44d488da872b8d7176ac25af3e79dff2cb31a2ff70f272b71fb8fb805d058747","unused":[],"version":"0.1.0"}
```
````

#### Incorporate: `NOTES_20261208T090000Z.md`

Inputs: `PLANS_20261208T090000Z.md`.

````markdown
# One note, taken in from a plan.

Module notes 0.1.0. Case C-1. Made 2026-12-08T09:00:00Z.

## 2. Needs a person

Nothing waits for a person.

## 3. What to do

**note** (every row below is current)

| ID | What | From |
|---|---|---|
| NOTE-001 | Publish the weekly report. | PLANS_20261208T090000Z.md |

## 4. Assumptions

Nothing was assumed.

## 5. Gaps

No gap.

## 6. What changed since the last one

This is the first of its kind here: there is nothing to compare with.

## 7. Asked of other modules

Nothing was asked of another module.

## 8. What it was built from

| Input | Kind | SHA-256 | Members |
|---|---|---|---|
| PLANS_20261208T090000Z.md | phase-document | 34a3952f1e048dc2c8a56d6f95f21e557bfe8d35051421acf2999d2e31e3a31f |  |

Incorporates PLANS_20261208T090000Z.md, data hash 34a3952f1e048dc2c8a56d6f95f21e557bfe8d35051421acf2999d2e31e3a31f.

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"phase-document","name":"PLANS_20261208T090000Z.md","sha256":"34a3952f1e048dc2c8a56d6f95f21e557bfe8d35051421acf2999d2e31e3a31f"}],"case":"C-1","changes":[],"for_a_person":[],"gaps":[],"headline":"One note, taken in from a plan.","incorporates":[{"name":"PLANS_20261208T090000Z.md","sha256":"34a3952f1e048dc2c8a56d6f95f21e557bfe8d35051421acf2999d2e31e3a31f"}],"items":[{"carried":true,"id":"NOTE-001","kind":"note","rests_on":[{"id":"PLN-0001","input":"34a3952f1e048dc2c8a56d6f95f21e557bfe8d35051421acf2999d2e31e3a31f"}],"sha256":"7b96e81961dc9676bb823948cde8e4d97d3a9f56f1e0745dfd890d8cbf9474bc","shown":[{"label":"From","text":"PLANS_20261208T090000Z.md"}],"state":"current","text":"Publish the weekly report."}],"library":"notes","made_at":"2026-12-08T09:00:00Z","proposed":[],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"957075e4d5f67dd67d275e474c5ed3b11235ac5acb739a25c47f614705e319b1","suggested_timing":[],"text_sha256":"07545b56af7e8fb56bc0d6f9c09f49fa85282ee153dce77fcd48cd8cf36a46b3","unused":[],"version":"0.1.0"}
```
````

#### Supersede: `NOTES_20261222T090000Z.md`

Inputs: `ledger.toml`, `NOTES_20261208T090000Z.md`.

````markdown
# One note carried, one new; one left out.

Module notes 0.1.0. Case C-1. Made 2026-12-22T09:00:00Z. Supersedes NOTES_20261208T090000Z.md.

## 2. Needs a person

Nothing waits for a person.

## 3. What to do

**note** (every row below is current)

| ID | What |
|---|---|
| NOTE-002 | Send the weekly report. |
| NOTE-003 | Check the weekly figures. |

## 4. Assumptions

Nothing was assumed.

## 5. Gaps

No gap.

## 6. What changed since the last one

This starts fresh: it replaces NOTES_20261208T090000Z.md, and nothing is compared item by item.

### Not carried from NOTES_20261208T090000Z.md

| Item | What it was | Why |
|---|---|---|
| NOTE-001 | Look again at the first note. | done-by-record (by ROW-notes-NOTE-001) |

## 7. Asked of other modules

Nothing was asked of another module.

## 8. What it was built from

| Input | Kind | SHA-256 | Members |
|---|---|---|---|
| NOTES_20261208T090000Z.md | phase-document | 7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf |  |
| ledger.toml | record | d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289 |  |

Supersedes NOTES_20261208T090000Z.md, data hash 7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf.

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"phase-document","name":"NOTES_20261208T090000Z.md","sha256":"7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf"},{"kind":"record","name":"ledger.toml","sha256":"d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289"}],"case":"C-1","changes":[],"for_a_person":[],"gaps":[],"headline":"One note carried, one new; one left out.","items":[{"id":"NOTE-002","kind":"note","rests_on":[{"id":"NOTE-002","input":"7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf"}],"sha256":"19cf184f32ebdca5baad9db61bbb3f5ed87bef3cdd7fd82eb8bea61fb85adead","state":"current","text":"Send the weekly report."},{"id":"NOTE-003","kind":"note","rests_on":[{"id":"ROW-notes-NOTE-001","input":"d7e56c17cf22562e14f3e45a455e973003e0060100f3fe0c1ea566f677a34289"}],"sha256":"140e06fbfb9aae4606e7fbab75b272049045282a809e0b96eac3095c019c93ce","state":"current","text":"Check the weekly figures."}],"library":"notes","made_at":"2026-12-22T09:00:00Z","not_carried":[{"by":"ROW-notes-NOTE-001","item":"NOTE-001","text":"Look again at the first note.","why":"done-by-record"}],"proposed":[],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"6b2f740213ed1b2556dfade1c85e4bc0f096c0da3d23d01795421fbd78be4ac7","suggested_timing":[],"supersedes":{"name":"NOTES_20261208T090000Z.md","sha256":"7299f4e0b13cadd3d7e0ca2dc1551eb5e4cc399d2f763474150ccd48d0c20baf"},"text_sha256":"daf63384536f0b5664ced8df8ab0337b1fc4e9c3e33163300cde59ddcf7e97ba","unused":[],"version":"0.1.0"}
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
| `view` | optional, only if you print views (17.3): `{option: "--for", values: [...]}`; the kit tries the first and the last value |
| `supersede` | optional, only if you can start fresh and replace your newest earlier document (17.5): `{option: "--supersede"}`, an option that takes no value |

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
| `supersede-lists-what-it-left-out` | if `describe` has `supersede`: a call with that option names the first document in `supersedes`, has `revised_from` null and `changes` empty, and both checkers find `not_carried` exactly the current items nothing rests on |
| `a-view-is-not-a-case-document` | if `describe` names a view: it carries `view_of` and `view_for`, is never written with `--out`, passes the checker, and handed in is named by `view_of` in `built_from` and is not `revised_from` |
| `checkers-agree` | the independent checker and `phasedoc.check` agree, for every document the kit made, on whether there is a problem |
| `no-path-machine-or-account` | nothing printed names a path, the machine or an account |

`tests/conformance/refmod.py` is an invented `notes` phase that passes every rule; `tests/test_conformance.py` runs it broken in twenty-one ways
(`--break RULE`) and shows the kit catches each. Read it first.

`hub check FILE [INPUT ...]` runs `phasedoc.check` on a document, with the inputs for the checks that need them; use it on your own output. The
independent checker is `python3 -m hublib.lint FILE [INPUT ...] [--registry FILE]`.

## 6. What changed from revision 2 to revision 3

A short list a library author can follow. Revision 3 is additive: a document of revision 2 stays whole and every item keeps its hash.

1. Set `part17_revision: 3` in your `describe`; take HUB's `registry.toml`, `contract-17.md` and the three spine files again.
2. **`beside`** (C1): hand an outcome, an issue or an earlier score in an item's `beside` `[{label, text, input, id?}]`, not in `shown`, `detail` or a separate `before`
   item. It is not in the hash and not a change. An outcome that a `beside` row names is no longer `unused`.
3. **Registry** (C2, C4, C16): `eval-ledger/1` rows are cited by `<row>#<key>` (lists `row` and `objective`); EVAL's `found` is gone; `s2t-record/1`, `word` and
   `goal` are listed; a legend item needs no registry entry; a record folder of your own is a `folder` input when its records carry a listed `schema`.
4. **Records** (C3): an outcome or an issue may carry an `id`; a `changes` or `proposed` row may carry `also`, further causes. A proposal or decision with an empty or non-token `id` is
   `unused` with `fault: true` and not used.
5. **Section 5** (C5): print only the gaps for the hub or a module there, and the line `N gap(s) for a person are listed under "Needs a person".`; the row in section 2 holds the gap's
   text and what closes it. `phasedoc.render` does this for you.
6. **A measure with no kind** (C6) has `kind: null`, and a gap `measure <id> does not say whether it measures performance or effectiveness`; never read it as `mop`.
7. **`concerns`, `under`** (C12, C13), **a retired upstream item as a cause** (C14), **`arguments` and the cause `argument`** (C15): see above.
8. **Plans that replace or take in another** (C8): `supersedes` and `not_carried`, `incorporates`; see "Revise, incorporate, supersede".
9. **Kit**: new rules `beside-does-not-edit-an-item` and `supersede-lists-what-it-left-out`; pass `registry=` to everything; the kit tries only the first and the last view.
10. **Spine** (C9, C10): no `socket` or other network module in `phasedoc.py`, `records.py`, `inputs.py`; a document with an unknown or a missing top-level key is `unusable`.

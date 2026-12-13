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
| `--out DIR` | write `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md` with `phasedoc.write`, print the NAME of the file, never its path. Without `--made-at`: exit 2. A file that exists: exit 1. A module that asked a sibling also writes each answer it got beside the document (17.10) |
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
- An outcome never changes the item it names (its hash and state stay; it has no `changes` row), though it may cause a change to another item of yours
  (cause kind `outcome`). What was handed in about an item goes in its `beside` (below), outside the item's hash.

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
| `items` | `phasedoc.new_item(id, kind, text, state, rests_on, recommended, because, detail, group, carried, legend, shown, measure, beside, concerns, under, lane, for_)`: `{id, kind, text, state, detail?, group?, rests_on, recommended?, because?, legend?, shown?, measure?, beside?, concerns?, under?, lane?, for?, sha256}`; `rests_on` rows are `{input, id, member?}`; `sha256` is set for you |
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
| `supersedes`, `incorporates`, `not_carried`, `not_taken_in` | only when you supersede or incorporate (below): `{name, sha256}`; a list of those; the rows of what was left out; the rows of what was not taken in (required, possibly `[]`, when `incorporates` is not empty) |
| `arguments` | only when a module-specific argument changed what the document says: `{period: "2027 Q1"}`, names without dashes |
| `sha256` | set for you: the data hash over every key but itself |

What an item can carry beyond its text (revision 2):

- `legend: true`: the item explains how to read or act on the others. The renderer prints the actionable items first and the legend items after
  them under `### How to read this`; the legend does not count toward the two screens.
- `shown`: `[{label, text}]`, what a reader should see beside the item. It is printed as extra table columns, one for each distinct label, at most four (the first
  four in your order); any further `shown` row, and a recommendation's reason (`Why: <because>`; there is no `Why` column), are printed on the line under the table (D11).
  `detail` is data for programs and is never printed. State success only where there is something to state: an item with a `measure` or a `shown`
  row labelled `Success`; never a constant such as "as worded" on every row.
- `measure`: `{id, kind, indicator, target, target_in_words}`, `kind` `mop` or `moe`; `target` a whole number, a boolean, `{op, value}` (`at-least`,
  `at-most`, `equals`) or null; a decimal is null with `target_in_words`. This is how any module hands EVAL a measure.
- `beside` (revision 3): `[{label, text, input, id?}]`, what a handed-in record says about the item (an outcome, an issue, an earlier score). It is NOT
  in the hash and a change in `beside` alone is NOT a `changes` row. `input` is the hash of the input it came from, `id` the record's own ID where it has
  one. It is printed on one line `<ID>: <label>: <text>; ...` under the tables of the group, never as a column, after the further `shown` rows and the `Why`; each
  `beside` text is cut at 200 characters.
- `group`: an item whose `group` is another item's ID is printed directly under it, in its table, with the arrow; a heading text groups items under it.
- `lane` (D6): a short heading under which the item is listed within its group (`Already done by record`). Not in the hash, not a `changes` row. Items with no lane
  are printed first, then each lane under a line `*<lane>*`. Use it to list an item apart because of a record (an outcome that says it was done) without editing
  the item: name the record in the item's `beside`. An item grouped under another item takes its parent's lane and carries none.
- `for` (D7): the token of the module the item is addressed to (a lead for `plans`). In the hash where present. A module that receives an item reads `for`, not a label.
- A `rests_on` row may carry `member` (D8): where `input` is a folder, the hash of the record of that folder the item rests on, so a change to that one record is
  visible; `input` stays the folder's hash. A `beside` row or a cause may name the member's hash as its `input` as before.
- `concerns` (C12, D12) and `under` (C13): `concerns` is a list of entries of one token each, `<token>:<id>` (split at the FIRST colon: the ID may hold colons) or a subject
  word of letters, digits and hyphens, printed as a `Concerns` column; `under` is the IDs of the
  items of THIS document that this one sits under (its parents; an item that sits under an upstream item says so with `rests_on` and may use `group` as heading text). Both are in the hash, sorted, and only where present; `group` stays the one rendering parent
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

This is what `phasedoc.make` writes for a module `notes` handed a folder `records` that holds one ledger (an `eval-ledger/1` record; the registry lists
it). It shows a legend item (`WORD-read`), a `shown` column (`Success`), a `measure`, a `beside` row (an earlier score), `concerns`, `for` (the module the
item is addressed to), `lane` (where the proposed note is listed: under its own heading, after the items with no lane), a `member` (the item rests on the
one record of the folder, so a change to that record is visible, while `input` stays the folder's hash) and a cause that names a record
(`ledger-row`). Both checkers pass it with the folder as the input (`python3 -m hublib.lint FILE records --registry hublib/data/registry.toml`,
`hub check FILE records`); `tests/test_docs.py` makes both again from `tests/conformance/story.py` and compares them with these bytes.

The input, the folder `records`, holding `ledger.toml`:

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

**note** (every row below is current)

| ID | What | Concerns | Success |
|---|---|---|---|
| NOTE-001 | Look again at the first note. | hunt:T1059, reporting | Five reports sent. |

NOTE-001: Score: partly

*Waits for a person*

**note** (every row below is proposed)

| ID | What | State |
|---|---|---|
| NOTE-002 | Retire the first note. | proposed |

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
| records | folder | b0a15ff31860a4bf41cc9adbc10db56d515eb79f378e756827421d5ed3fa36ae | 1 |

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"folder","members":1,"name":"records","sha256":"b0a15ff31860a4bf41cc9adbc10db56d515eb79f378e756827421d5ed3fa36ae"}],"case":"C-1","changes":[],"for_a_person":[{"id":"NOTE-002","kind":"proposal","text":"Take or leave: Retire the first note."}],"gaps":[],"headline":"One note to look at again; one waits for a person.","items":[{"beside":[{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa","label":"Score","text":"partly"}],"concerns":["hunt:T1059","reporting"],"for":"plans","id":"NOTE-001","kind":"note","measure":{"id":"M-01","indicator":"reports sent","kind":"mop","target":{"op":"at-least","value":5},"target_in_words":null},"rests_on":[{"id":"ROW-notes-NOTE-001","input":"b0a15ff31860a4bf41cc9adbc10db56d515eb79f378e756827421d5ed3fa36ae","member":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa"}],"sha256":"669812a10ed3c9974af7bab1a889d090f8b18e2d55da989fe90e841261825613","shown":[{"label":"Success","text":"Five reports sent."}],"state":"current","text":"Look again at the first note."},{"id":"NOTE-002","kind":"note","lane":"Waits for a person","rests_on":[],"sha256":"c115d2c264c7285110cdb723ed3f2d1a4886ec08f947df5eb005727c02cb46ec","state":"proposed","text":"Retire the first note."},{"id":"WORD-read","kind":"word","legend":true,"rests_on":[],"sha256":"0455e26899ef51a4f3f82252882c2cd08f2b4747946dd8cfded72d4abe230b9e","state":"current","text":"A note marked proposed waits for a person: take it or leave it."}],"library":"notes","made_at":"2026-12-08T09:00:00Z","proposed":[{"cause":{"id":"ROW-notes-NOTE-001","input":"0a738c71413dfd7b6be6a3e6f30943232b7348bf9c4ce2596f7d52b0cc5111fa","kind":"ledger-row","name":"ledger.toml"},"change":"added","id":"NOTE-002","item":null,"text":"Retire the first note."}],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"73101d9af8ffc80f139081fa9376fab04704ddc00d34fe25e9d748d9291fcd4c","suggested_timing":[],"text_sha256":"9b5f0b1be524a063dea7095df572587ee78c648bec65b7657a92d50fe22c30b6","unused":[],"version":"0.1.0"}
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
# One note, taken in from a plan; one item left out.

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

### Not taken in from PLANS_20261208T090000Z.md

| Item | What it was | Why |
|---|---|---|
| PLN-0002 | Archive the old report. | serves-no-goal |

## 7. Asked of other modules

Nothing was asked of another module.

## 8. What it was built from

| Input | Kind | SHA-256 | Members |
|---|---|---|---|
| PLANS_20261208T090000Z.md | phase-document | e509f52bd8593c651bc2e4ee0539d40c9883c5cbe8995f987bf2e347b88e4350 |  |

Incorporates PLANS_20261208T090000Z.md, data hash e509f52bd8593c651bc2e4ee0539d40c9883c5cbe8995f987bf2e347b88e4350.

## 9. Data

```json phase-document/1
{"answers":[],"asked":[],"assumptions":[],"built_from":[{"kind":"phase-document","name":"PLANS_20261208T090000Z.md","sha256":"e509f52bd8593c651bc2e4ee0539d40c9883c5cbe8995f987bf2e347b88e4350"}],"case":"C-1","changes":[],"for_a_person":[],"gaps":[],"headline":"One note, taken in from a plan; one item left out.","incorporates":[{"name":"PLANS_20261208T090000Z.md","sha256":"e509f52bd8593c651bc2e4ee0539d40c9883c5cbe8995f987bf2e347b88e4350"}],"items":[{"carried":true,"id":"NOTE-001","kind":"note","rests_on":[{"id":"PLN-0001","input":"e509f52bd8593c651bc2e4ee0539d40c9883c5cbe8995f987bf2e347b88e4350"}],"sha256":"7b96e81961dc9676bb823948cde8e4d97d3a9f56f1e0745dfd890d8cbf9474bc","shown":[{"label":"From","text":"PLANS_20261208T090000Z.md"}],"state":"current","text":"Publish the weekly report."}],"library":"notes","made_at":"2026-12-08T09:00:00Z","not_taken_in":[{"from":"e509f52bd8593c651bc2e4ee0539d40c9883c5cbe8995f987bf2e347b88e4350","item":"PLN-0002","text":"Archive the old report.","why":"serves-no-goal"}],"proposed":[],"read":[],"revised_from":null,"schema":"phase-document/1","sha256":"3ddb252e8bc196c2b8c9066ea636aaf5757a29b14a79764147059534c749f9a4","suggested_timing":[],"text_sha256":"df8cc81d9f06edbff77463a1c2f9f32766b38ff7f8d6511453d52b2f6b153645","unused":[],"version":"0.1.0"}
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
| `kinds` | per item kind, `{kind, acts}`: `acts` is true when an operator can do an item of that kind and write an outcome against it (a step, a collection, a task, a hand-written work item), false for the rest (a limit, a goal, a line, an authority, an objective, an effect, a strategy, a lead, a look, a proposal, a legend kind, EVAL's own kinds); the same flag is in HUB's `registry.toml` (revision 5, E2) |
| `id_shape` | per item kind, the shape of its IDs, a regular expression |
| `same_thing` | per item kind, what makes two items the same |
| `catalogues` | the catalogues of other libraries you draw on |
| `siblings` | the siblings you may ask, read-only |
| `asks` | optional, only if you ask a sibling directly (17.10, D1): an object keyed by the sibling's token (or a list of tokens). Only PLANS may, and only PATH; the kit fails any other |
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
| `document-passes-check` | the independent checker finds no problem and no note, from the file alone and with the inputs; the length is reported, never a failure |
| `second-call-changes-nothing` | handed its own first document, nothing changes |
| `changes-are-exact` | with an input changed, `changes` is exactly the difference |
| `every-change-has-a-cause` | each change and proposal has a cause among the inputs |
| `outcome-never-edits-an-item` | an outcome handed in for an item leaves that item's hash and state as they were and gives it no `changes` row (it may cause a change to another item) |
| `beside-does-not-edit-an-item` | the same, and both checkers pass the document |
| `describe-says-17-7` | `describe --json` holds the `phase` keys above |
| `legend-after-the-work` | with a legend item, `### How to read this` is printed once, after every actionable item; legend items are after it |
| `no-wording-workaround` | a proposal whose text holds `done`, `applied` and `accepted` is handed in: no problem is found and its text is shown as given |
| `supersede-lists-what-it-left-out` | if `describe` has `supersede`: a call with that option names the first document in `supersedes`, has `revised_from` null and `changes` empty, and both checkers find `not_carried` exactly the current items nothing rests on |
| `a-view-is-not-a-case-document` | if `describe` names a view: it carries `view_of` and `view_for`, is never written with `--out`, passes the checker, and handed in is named by `view_of` in `built_from` and is not `revised_from` |
| `a-saved-answer-replays-exactly` | if `describe` lists `phase.asks`: asked (with the words you give the kit, `ask=[...]`) and written with `--out`, the module saves each answer it obtained as `<document name without .md>.answer-<asked id>.json`, records it as `answer-<asked id>.json` in `built_from` with the canonical-JSON hash and an `answers` row, never writes over a saved answer, and, handed the saved files back (under any names) with no command named, gives the same bytes |
| `a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it` | (not run for the module that writes the lessons: `not run: this module writes the lessons`; where `describe` says `phase.lessons: "none"` it only asks that the lesson is read and listed, `noted` or `proposed` and waiting) the kit hands in a small LEARN-shaped document with one item `for` your module, in state `proposed`, `asks: change`: you read it (a `read` row, effect `proposed`) and make your own `proposed` row whose cause is `{kind: lesson, input: the document's hash, id: the item's ID}` and change nothing; handed a person's accept about that lesson item, you apply what the row proposes (the row goes, a `changes` row has the decision as its cause and the lesson in `also`) or, where you cannot, leave the row waiting and read the accept as `nothing-to-change`; a reject removes the row, and it is not proposed again while the lesson's hash is unchanged |
| `a-models-decision-about-a-lesson-counts-for-nothing` | a decision by a `model:` or a `persona:` about that lesson is `read` with the effect `counts-for-nothing`, listed under `unused` with `fault: false`, and the row stays |
| `an-item-for-attention-is-not-a-decision` | the same document also holds a lead `for` your module with `asks: attention` (and the item above says `asks: change`): you read the lead once (`read` row, effect `noted`, with `from` `learn` and `text`), make no `proposed` or `changes` row from it, and print it as `learn LED-0001: <text>` under `### For your attention` at the end of `Needs a person`; the item that asks for a change is read as before |
| `a-catalogue-is-an-input` | a catalogue snapshot handed in as a path is a `built_from` row of kind `catalogue`, no fault, the same exit as without it; where you also accept `--catalogue FILE` it gives the same bytes |
| `phase-help-works` | `<command> phase --help` prints usage and exits 0, and makes nothing |
| `checkers-agree` | the independent checker and `phasedoc.check` agree, for every document the kit made, on whether there is a problem |
| `no-path-machine-or-account` | nothing printed names a path, the machine or an account |

`tests/conformance/refmod.py` is an invented `notes` phase that passes every rule; `tests/test_conformance.py` runs it broken in twenty-nine ways
(`--break RULE`) and shows the kit catches each. By default the reference module asks nothing, so `a-saved-answer-replays-exactly` is not run against it; with `--with asking`
it asks a stand-in sibling (`--ask FILE`) and lists `phase.asks` (the kit then rejects its `describe`, as only PLANS may ask), and the four `answer-` and `replay-` breaks are caught by that rule. Read it first.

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

## 7. What changed from revision 3 to revision 4

A short list a library author can follow. Revision 4 is additive for a document that uses none of it: every item keeps its hash; an item with no `for` has the
revision 3 hash.

1. Set `part17_revision: 4` in your `describe`; take HUB's `registry.toml`, `contract-17.md` and the spine files again (`phasedoc.py`, `inputs.py`, `canon.py`, `text.py`,
   `records.py`, `registry.py`, `danger.py`).
2. **Registry** (D2): EVAL's `before` is gone; `plans` lists `step`, `collection`, `limit` and `plans-limits/1`. Drop the in-memory registry additions.
3. **Reading** (D3): `inputs.read_file` hands the reader the BYTES: a text with no final line feed is text on both sides, and a one-line text is never a file name. Hand your own tests
   a text with no final newline.
4. **Sizes** (D4): a `catalogue` may be 16 MiB (`phasedoc.SIZE_LIMITS`), a phase document 4 MiB, any other record 200,000 bytes, the owner's text 1 MiB. Drop your own
   larger catalogue reader and hand the snapshot in as an input.
5. **An outcome** (D5): it never changes the item it names; it may cause a change to another item (cause kind `outcome`). Rules `outcome-never-edits-an-item` and
   `beside-does-not-edit-an-item` look at the named item only. A step deferred by a cap that becomes planned when a done step frees a slot is such a change.
6. **`lane`** (D6): list an item under a heading (`Already done by record`) because of a record, without editing it; name the record in `beside`. Not in the hash.
7. **`for`** (D7): the module an item is addressed to; read it instead of a shown label. In the hash where present.
8. **`member`** (D8): a `rests_on` row inside a folder names the record: `{input: folder hash, id, member: the record's hash}`.
9. **Answers** (D9): an answer you ask for is recorded exactly as one handed in: `built_from` row `answer-<asked id>.json`, kind `answer`, the canonical-JSON hash; `answers` and `beside`
   rows as for a handed-in one. With `--out` also write `<document name without .md>.answer-<asked id>.json` (never over one that exists). Match an answer file to its question by its
   content. List `phase.asks` in `describe`; the kit's new rule `a-saved-answer-replays-exactly` needs `ask=[...]` words to make you ask. Only PLANS asks, and only PATH (D1): the
   command comes from the hub's argument or the private overlay, never from a document; plain type tokens only; no shell; a time and a size limit; the answer is hostile data.
10. **`not_taken_in`** (D10): a document that incorporates others lists, for each, every current item that nothing new rests on, `{from, item, text, why}`; required, possibly `[]`;
    printed in "What changed" under `### Not taken in from <name>`. A plan newer or older than `revised_from` may be incorporated; it is listed in `built_from` and is not `unused`; use
    `Loaded.documents_of(token, exclude=...)` so that it is never your `revised_from`.
11. **Narrow tables** (D11): at most four `shown` columns; the rest and the `Why` are on the line under the table. There is no `Why` column.
12. **Clarifications** (D12, D13): a `concerns` entry is one token, a subject word of letters, digits and hyphens (no `_`, `.`, space); `under` names items of this document only; a measure whose
    `kind` is null is no measure for a module that needs the kind (say so in a gap); a "nothing handed in" line is no `beside` row; an answer is a `library-answer/1` wrapper and decimals are text.

## 8. What changed from revision 4 to revision 5

A short list a library author can follow. Revision 5 settles the contract side of every misfit that one story, walked through the five real libraries, showed (`tests/loop/REPORT.md`).
A document that uses none of it keeps every hash; `part17_revision` is 5 and `part17_patch` is 0 again. "E1" below is the E1 of revision 5, never the E1 of 4.1.

1. Set `part17_revision: 5` in your `describe`; take HUB's `registry.toml`, `contract-17.md` and the spine files again (`phasedoc.py`, `inputs.py`, `records.py`, `registry.py`).
2. **A lesson reaches the module it is for** (E1; 17.4). Read every item of a handed-in document of another module that carries `for` = your token (or an alias), whatever its state
   (`proposed` or `current`; `retired` is withdrawn: nothing is proposed from it). In LEARN's own document a proposal is `proposed` because nobody has taken it; that says nothing about
   whether you should read it. Turn each into your own `proposed` row; apply nothing yourself. The lesson, as LEARN writes it (an item of kind `proposal`):

       {"id": "PRP-0001", "kind": "proposal", "state": "proposed", "for": "plans", "text": "Look again at the order of the steps.", "sha256": "<its hash>", ...}

   Your row, caused by it, and what you list in `read`:

       proposed: {"id": "STEP-0014", "item": null, "change": "added", "text": "Look again at the order of the steps.",
                  "cause": {"kind": "lesson", "input": "<the LEARN document's data hash>", "id": "PRP-0001", "name": "LEARN_20261218T090000Z.md"}}
       read:     {"kind": "lesson", "input": "<the LEARN document's data hash>", "id": "PRP-0001", "effect": "proposed"}

   A person's decision about the lesson names the lesson, not your row (`hub decision new LEARN-DOCUMENT PRP-0001` fills it):

       [about]  library = "learn"   item = "PRP-0001"   item_sha256 = "<the lesson item's own hash>"

   It is a decision on your row: accept applies what the row proposes (the row goes; the `changes` row's cause is `{kind: decision, id: <the decision's id>}` and `also` holds the lesson cause) and
   the decision and the lesson are `read` `applied`; where you do not know how to apply it the row stays and says `accepted, and this module does not know how to apply it: a person edits the input`,
   and the decision is `read` `nothing-to-change`. Reject removes the row (lesson `rejected`) and you do not propose it again while the lesson's hash is unchanged. A `model:` or `persona:`
   decision is `read` `counts-for-nothing` and `unused` (`fault: false`); the row stays. A decision whose `item_sha256` is not the lesson item's hash is `stale`.
3. **Every lesson is under `read`** (E1 (e)): one row for each lesson item addressed to you (`kind: lesson`, `input` the document's data hash, `id` the item's ID; effect `proposed`, `applied`,
   `rejected`, `nothing-to-change`, `stale` or `counts-for-nothing`). A LEARN document handed in that holds nothing for you gets ONE row `{kind: lesson, input: its hash, id: its name,
   effect: none-for-this-module}`.
4. **`acts`** (E2): say, per item kind, whether an operator can do it: `phase.kinds` in `describe`, `[module.acts]` in the registry. Lay out scoring rows only for kinds with `acts: true`; a
   measure makes a measure row whatever the kind of the item that carries it.
5. **The hash in a record about an item is the item's** (E3): `item_sha256` of a ledger row, and the `sha256` of an outcome's or an issue's `item`, are THAT item's `sha256` in THAT document, never
   the hash of a row some other document made about it. A ledger row may also carry `row` and `row_sha256` for the guide row.
6. **A folder is its whole tree** (E4): `inputs.read_folder` reads EVERY regular file under it (5.1), to depth 4, at most 1000, links not followed, dot files and `__pycache__` skipped; a file is named by its relative path with `/`;
   its hash is the canonical-JSON hash of a family record or document, else the SHA-256 of its bytes; the folder's is that of the sorted `[relative name, file hash]`; a file that is not a family record is no fault. If you hash a folder yourself, hash it so; an `unused` row names a member by its relative path.
7. **Rows that say the same thing are one row** (E5): `unused` `{name, why, fault, count, names}` for several inputs set aside for the same reason (`names`: the first five; `count`: the total);
   a gap `{..., items: ["M-01", "M-02"]}` for nine measures with no value, printed `<text>: M-01, M-02, ...`; its row in `for_a_person` carries the same `items`. `phasedoc.render` does the printing.
8. **"Done"** (E6): an outcome `done` or `done-differently` means the work is done (show the difference), `not-applicable` that no work is owed, `partly` and `not-done` that work remains. Do not plan
   the first three again: list each under its lane, `Already done by record` or `Not applicable by record`, with the record in `beside`.
9. **A carried item is not "not carried"** (E7): an item of the superseded document that appears again under the same ID is carried, hash changed or not; it is not in `not_carried`.
10. **Catalogues and help** (E8): take a catalogue snapshot as a positional input in every module (`--catalogue FILE` may stay as an older spelling); `<command> phase --help` prints usage, exit 0.
    New kit rules `a-catalogue-is-an-input` and `phase-help-works`.
11. **Forms and `hub missing`** (E9): `<command> outcome new DOCUMENT ITEM` and `issue new` fill `item`, `document` and `id` (`out-` or `iss-` and 8 hex digits: `hublib.records.form` does it); a kind with
    `acts: false` gets a first comment line. `hub missing DOCUMENT [RECORD ...]` lists the items an operator can act on that no handed-in outcome names (exit 3 when there are some).
12. **Clarifications** (E10, 17.12.40 to 17.12.44): the `none-for-this-module` row is named by the document's name; a document of this module of another case is a note unless a gap for the `hub` says so.


## 9. What changed from revision 5.1 to 5.2 (`part17_patch: 2`)

A short list. The libraries' notes of the second walk (`tests/loop/REPORT.md`) are what it settles. A document that uses none of it keeps every hash. "H1" to "H7" are the items of "Revision 5.2 of part 17" in `docs/decisions.md`.

1. Set `part17_patch: 2` in your `describe`; take HUB's `phasedoc.py`, `inputs.py`, `registry.py`, `registry.toml` and `contract-17.md` again.
2. **`asks`** (H1). An item that is `for` another module says what it asks of it: `"asks": "change"` or `"asks": "attention"` (in the hash, only where present). LEARN writes `change` on its proposals
   and `attention` on its leads and looks. As the receiving module: an item with `asks: change` is your own `proposed` row (as in revision 5); an item with `asks: attention`, or with `for` and no
   `asks`, is READ and not proposed: one `read` row `{kind: lesson, input, id, effect: "noted", from: <the sending library's token>, text: <the item's text>}`, no `proposed` row, no `changes` row.
   If any item had no `asks`, add ONE assumption with `stands_for` `an item that is for this module and does not say what it asks`. Section 2 then ends with `### For your attention` and one line
   `<from> <ID>: <text>` for each (`phasedoc.for_a_person` derives the rows `{kind: "attention", id, from, text}` and `phasedoc.render` prints them). A decision about such an item is `read` `nothing-to-change`.
   New kit rule `an-item-for-attention-is-not-a-decision`.
3. **The module that writes the lessons** (H2): the three lesson rules are `not run: this module writes the lessons` for `learn`. A module no item kind of which a lesson can change says `phase.lessons: "none"`
   in `describe` (EVAL) and is asked only to read and list the lesson.
4. **A proposed child** (H3): its parent's line says `Proposals: <ID>: <its text>` (200 characters at most, with a counted note); a proposed child is not a table row and the kit knows it.
5. **`rests_on.member` may name any file** (H4): both checkers look inside the member only where it is a family record or a phase document; otherwise only that the folder holds a file with that hash, in one note.
6. **A catalogue with no `content_sha256`** (H5) is read with a note and is no fault.
7. **EVAL and a second module's work** (H6): `--rows-from TOKEN`; without it say in an assumption which modules gave rows and that work may be counted twice.
8. **Clarifications** (H7, 17.12.45 to 17.12.50).

## 10. What a library pins, and what it does not (2026-12-08)

A library keeps a tested copy of HUB's spine. Three times in one day an addition in HUB turned every library's
equality test red although nothing a library uses had changed. The rule is therefore:

| A library's copy of | Must be | Why |
|---|---|---|
| the spine code (`phasedoc.py`, `records.py`, `inputs.py`, `registry.py`) | byte-equal to HUB's, import lines apart | it computes the hashes and renders the text; two versions do not agree on a document |
| `registry.toml` | a consistent part of HUB's: for every entry the copy holds, each plain value equals HUB's, each list is contained in HUB's list, and each table's keys are in HUB's table with equal values | HUB may hold MORE: a new module, or a new schema or kind in a list of an entry the copy already holds. A plain value that differs, a list item HUB lacks, or an entry HUB no longer holds is a failure |
| `contract-17.md` | equal to HUB's while the two report the same `part17_revision` and `part17_patch` | the patch number is what says the text changed |
| any other HUB document (`contract.md`, this file) | not copied | it grows with HUB's own slices |

And for HUB: adding a registry entry needs no patch. Changing or removing an entry, or changing the spine code or
part 17, takes a new patch (or revision), and that number is what a loop's version check compares.

A library's equality tests say this in their own words and are skipped, with the reason printed, where HUB is not
beside the library.


## 11. What changed from revision 5.2 to 6 (`part17_revision: 6`, `part17_patch: 0`)

For a library's builder. Revision 6 lets a decision count when its maker was allowed to make it by a list of authorized actions at the level in force. A person's decision still always counts,
and with no list handed in nothing changes for a document: a model's decision counts for nothing, as before. The spec is `docs/revision-6.md`; the rules are in `docs/contract-17.md` (17.3 read rows,
17.4 delegated decisions, 17.9 notices).

1. **What to re-vendor.** Set `part17_revision: 6` and `part17_patch: 0` in your `describe`, and take HUB's `phasedoc.py`, `records.py`, `inputs.py`, `registry.py`, `registry.toml`, `describe.py`'s
   vocabulary, `contract-17.md` and `docs/revision-6.md` again. The spine files stay byte-equal to HUB's; your equality test says so.
2. **The one call to make.** For every decision you read, ask the one rule and never decide yourself:

       counts, why, entry = records.counts(decision, about_item, inputs)

   `decision` is the record; `about_item` is `{"library": <token>, "kind": <the kind of YOUR OWN item the row concerns>, "change": <the lesson's `Change` word, or None>}`; `inputs` is what you were
   handed (a `Loaded`). The old one-argument call `records.counts(decision)` keeps working and answers as the first two steps only. `phasedoc.delegation_of` does the lookup of the item and the
   lesson for a document of the spine's shape, if you want it; it is the same rule.
3. **What you write when it counts under an entry.** Apply it exactly as a person's decision. The `changes` row's cause is the decision, and `also` holds the list and the entry:

       also: [{"kind": "lesson", "input": "<the LEARN document's data hash>", "id": "PRP-0001"},
              {"kind": "record", "input": "<the list's hash>", "id": "ACT-01"}]

   The `read` row of the decision carries `under`:

       {"kind": "decision", "input": "<the decision's hash>", "id": "dec-1", "effect": "applied", "under": {"entry": "ACT-01", "level": "routine"}}

   A decision that does not count is `counts-for-nothing`, and its `unused` row says why (the reason `records.counts` gave, unchanged). Never read a `hub-actions/1` or `hub-level/1` as `unused`.
4. **`phase.decisions`.** Say `"decisions": "delegable"` in `describe`: the key `decisions` of `phase` is required and its only word is `delegable`.
5. **The same-item rule.** When two or more of your own rows that came from lessons or proposals (waiting, or applied in this document) concern the same item of your document, each carries a
   `beside` row labelled `Also about this item` that names the others (ID and text), and the document holds ONE gap for a person, `these concern the same item and may not all be wanted`, with
   `items` the IDs of the rows. You do not choose between them, and deciding one does not decide the other. The item a row concerns is the item of YOUR document the change is to, or, for a
   lesson that has not become a row of an existing item, the lesson's `concerns` entry of the form `<your token>:<item ID>`.
6. **The six kit rules** (each runs against your module): `a-delegates-decision-counts-under-an-entry-at-the-level-in-force`, `a-delegates-decision-below-the-level-counts-for-nothing`,
   `a-restraint-overrides-an-action`, `a-list-no-person-issued-counts-for-nothing`, `a-persons-decision-counts-whatever-the-list-says`, `rows-about-the-same-item-are-named-beside-each-other`.
   The older `a-models-decision-about-a-lesson-counts-for-nothing` stays and means: with no list handed in. They are `not run` for a module that writes the lessons (LEARN) or says
   `phase.lessons: "none"`.
7. **A worked example, in data.** The list (a person's), the level and a model's decision under entry `ACT-01`, then what the module writes. Names are invented.

       # actions.json (hub-actions/1)
       {"schema": "hub-actions/1", "id": "ACTIONS-0001", "issued_by": "person:owner", "made_at": "2026-12-01T09:00:00Z", "levels": ["routine", "raised"],
        "action": [{"id": "ACT-01", "what": "Accept a lesson that adds a prerequisite", "decision": "accept", "library": "plans", "about_kind": "step",
                    "change": "add-prerequisite", "role": "loop-manager", "from_level": "routine", "tell": "now", "checked_by": "hub decide check"}]}
       # level.json (hub-level/1)
       {"schema": "hub-level/1", "id": "LEVEL-0001", "level": "routine", "set_by": "person:owner", "made_at": "2026-12-01T10:00:00Z"}
       # dec-1.json (phase-decision/1), made by a model on the lesson PRP-0001 of LEARN
       {"schema": "phase-decision/1", "id": "dec-1", "decision": "accept", "by": "model:helper", "made_at": "2026-12-05T09:00:00Z", "origin": "delegated",
        "as_role": "loop-manager", "about": {"library": "learn", "item": "PRP-0001", "item_sha256": "<the lesson's hash>"},
        "under": {"actions": "ACTIONS-0001", "actions_sha256": "<the list's hash>", "entry": "ACT-01", "level": "routine"}}

   The lesson names the existing step in its `concerns` (`"concerns": ["plans:STEP-0003"]`), so the item the decision concerns is STEP-0003, of kind `step`, though the row the lesson becomes is a new
   limit (6.1, P1: section 12). PLANS reads the lesson's `Change` row (`add-prerequisite`) and asks
   `counts(dec-1, {"library": "plans", "kinds": ["step"], "change": "add-prerequisite"}, inputs)`. Step 1 does not apply (a model); a list is there; `under` names it by ID and hash; a person issued it;
   no restraint matches; the entry fits (decision `accept`, library `plans`, kind `step`, change `add-prerequisite`, role `loop-manager`); the level in force is `routine` (the level record is not
   later than `made_at`), which is not below `from_level`; `under.level` is `routine`. The answer is `(True, "allowed by ACT-01 at level routine", <the entry>)`. Raise the entry's `from_level`
   to `raised` and it is `(False, "the level in force, routine, is below raised, the lowest level the entry ACT-01 allows", None)` (the wording is `records.delegation`'s: copy it, never write your own).
   The lesson then stays proposed, the read row is `counts-for-nothing`, and the `unused` row names the reason.
8. **What HUB does with it** (you write none of it): `hub case add CASE authority`, the hand-in rules `authority:actions` and `authority:level`, `hub decide check` and `hub decide who`, a notice
   (`phase-notice/1`) for `tell = "now"`, and a status page that lists what was decided under delegation. A row a delegate may decide does not stop `hub loop run`; one only the owner may decide does.

## 12. What changed from 6.0 to 6.1 (`part17_patch: 1`)

For a library's builder. The designer's rulings P1 to P9 (`docs/revision-6.md`, section 10) on what the five libraries found. Take HUB's `phasedoc.py`, `records.py`, `inputs.py`, `registry.py`, `contract-17.md` again and say `part17_patch: 1`.

1. **P1, which item a decision concerns.** For a decision about a lesson, ask `phasedoc.delegation_of(data, decision, lessons, token, every)` (it does the lookup) or do it yourself: (1) each entry `<your token>:<ID>` of the lesson's `concerns` that names an item of your document (or of the earlier document of yours it carries from); (2) failing that, the item of your row the lesson became. Hand `records.counts` the KINDS: `{"library": <your token>, "kinds": [<kind of each item>], "change": <the lesson's Change word>}`. A lesson that adds a prerequisite to STEP-0003 concerns the step (kind `step`), though the row it becomes is a new limit. An entry then allows the decision only if every item fits; none found: an entry that gives an `about_kind` does not fit. `kind` still works for one kind.
2. **P2, LEARN.** A lesson about an existing item of the module it is for names it in `concerns` as `<token>:<ID>`. A `beside` row alone is not enough.
3. **P3, the same-item rule.** `Also about this item` rows are `{label, id, text}`: `id` is the ID of another row in THIS document (a `proposed` row, or the item a `changes` row is about), `text` its text, and NO `input`. Both checkers check the id. Make them and the gap afresh for every document; never carry them from the earlier one (drop them from the carried `beside` rows). The gap's `items` are the row IDs.
4. **P4, which rows, and where they sit (as corrected the same day).** The rows beside each other are those that came from lessons or proposals and are waiting, or were applied, in THIS document. A row applied in an earlier document and only carried is not named: by then it is an item like any other. Both checkers accept an `Also about this item` ID only where it is a `proposed` row or the item a `changes` row is about. Known limit: a lesson accepted in one cycle and a proposal about the same item in a later cycle are not named beside each other (the status page shows the item with both). The rows sit on the concerned item, where it is an item of the document, naming every such row (the kit holds this); a module may also put them on each row, naming the others. Raise the gap only while at least one still waits.
5. **P5, one wording.** The `unused` row of a decision that does not count is `counts for nothing: ` and the reason `counts` gave, word for word, with a list or without one. The older words "a decision counts only when a person made it" are gone. Both checkers compare.
6. **P6, a decision not whole.** If `records.problems(decision)` finds a fault, do not ask `counts`: list it under `unused` with `fault: true` and the problem (`the decision is not whole: ...`), and write no `read` row for it.
7. **P7.** A decision whose lesson is not handed in is read as before; ask `counts` only when the lesson is there to say what it concerns.
8. **P8, the kit.** It fails a module that leaves a list or level record under `unused`; its same-item rule hands in two lessons that become NEW items and name an existing one in `concerns`, then a later document that must hold no row carried from the earlier one; its delegation rules say `not run: <why>` where `phase.lessons` is `none`; its below-the-level rule also hands in a decision that is not whole.
9. **P9, the form.** The plain `hub decision new` form offers `origin` and `as_role` in comments (HUB's form; if you print your own, do the same).

## 13. What changed from 6.1 to 6.2 (`part17_patch: 2`)

For a library's builder. Two rulings (`docs/revision-6.md`, section 11). Take HUB's `phasedoc.py` and `contract-17.md` again and say `part17_patch: 2`; `records.py`, `inputs.py` and `registry.py` are unchanged (re-copy them only if your copy differs).

1. **Re-vendor** `phasedoc.py` and `contract-17.md` byte for byte (import lines apart), and put `part17_patch: 2` in your `describe`. The spine now keeps the document's own `made_at` whole when it sets strings aside, so a short number in a `beside` text no longer reads as a broken clock time. Nothing in your module changes for this.
2. **The one wording to change.** If your module makes the same-item gap, it now reads `these concern <ID> and may not all be wanted`, where `<ID>` is the item the rows concern (the item of your document, or the `<token>:<ID>` the lessons name when it is not one), and its `closes` is `decide which of them is wanted; deciding one does not decide the other`. `items` stays the row IDs. The kit checks the new words in `rows-about-the-same-item-are-named-beside-each-other`.

Nothing else changes.

## How a library adopts the contract in five steps

1. Add the verb `<command> phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json]`. A verb you already have for this
   stays as another name.
2. Read the inputs with `hublib.inputs.read_all(paths)`: it sorts every path into a kind of 17.4, hashes it, never raises for a bad one, and
   lists what it could not use. Build your items from the owner's proposals and your siblings' documents, never from prose.
3. Hand your data (a dict with the keys of 17.3) to `hublib.phasedoc.prepare` and `make`. It writes the text from the data, the hashes and the
   block. Compute `changes` with `phasedoc.diff` and give each row a cause. Write with `phasedoc.write`; it never overwrites.
4. Say what you are in `describe --json` under `phase` (17.7). `hublib.describe.PHASE_KEYS` lists what it must hold.
5. Run the kit: `hublib.conformance.run(command, inputs, work, changed=...)`. Every rule must be `ok`. `docs/adopting.md` has the details and
   the reference module the kit is proved on (`tests/conformance/refmod.py`).

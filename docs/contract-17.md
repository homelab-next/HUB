# The family contract, part 17: phase documents

Date: 2026-12-08. Status: built in HUB slice 1 and amended the same day by the designer's rulings (`docs/decisions.md`, "Rulings on
part 17, 2026-12-08"). This part is added to the shared contract every library carries. HUB holds the one copy the others are tested
against. Every shape a library writes is named here exactly; where a rule is a numbered clarification it is in 17.12.

## 17.1 What a phase module is

A phase module is a function. It is handed documents. It hands back one Markdown document for an operator or an
agent to act on. It keeps nothing.

- Any module may be called at any time, on its own, with whatever the caller has.
- It takes no action, reads no clock, and gives the same bytes for the same inputs.
- The order modules are called in belongs to a LOOP. Loops are data (LOADOUT). A HUB runs them: the workbench,
  another agent framework, or a person at a shell. The hub chooses where documents are saved, supplies the time,
  keeps the case, and is the only place anything is executed.
- **schema first.** A module is built around complete input in the family's schemas. That is the normal case:
  the owner automates it. Handed that, the module produces its full output: a course of action, an analysis, a
  scoring guide.
- **imperfect input gives an honest best effort.** When something is missing or is free text, the module
  still produces the best output the data allows. It states every ASSUMPTION it made to proceed and every GAP it
  could not settle, and what would close each gap. Nothing honest is refused for being incomplete.
- **what a module draws on.** Its inputs; its own reference content; the catalogues of the other libraries
  (what hunt plans, measures, checks and rules exist); and, where it has one, a sibling it may ask (17.10).
  A module does not invent content that none of those hold. What it cannot ground, it lists as a gap.
- **A module prepares; people and agents act and decide.** It recommends, and says what each recommendation rests
  on. It does not score, judge or approve.

## 17.2 The command

    <command> phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json]

| Argument | Meaning |
|---|---|
| `INPUT` | zero or more files or folders, in any order, of any kind in 17.4 |
| `--case ID` | the case or effort this belongs to: a name or number the hub chose; optional |
| `--made-at TIME` | when this was made, a real UTC time `YYYY-MM-DDTHH:MM:SSZ`; the hub supplies it; any other value is exit 2 |
| `--out DIR` | write the document into DIR under the name of 17.6 and print that NAME, never a path. Needs `--made-at`; without one, exit 2 |
| `--context DIR` | the private overlay, as today |
| `--json` | print only the data block as one canonical line, for a program (also with `--out`) |

A library's existing verb for this (`plan`) stays as another name. The record commands stay as they are.

**exit codes.** Gaps and assumptions are normal and are not a fault.

| Code | When |
|---|---|
| 0 | a document was made and no `unused` row has `fault: true`, whatever it lists as assumed or as a gap |
| 3 | a document was made and at least one `unused` row has `fault: true` |
| 1 | a check failed, or the file to write already exists |
| 2 | a bad argument, or a path that does not exist |

Exit 3 is decided by the `unused` rows with `fault: true` and by nothing else. A row has `fault: true` for exactly these: an input that
could not be read or used at all (unreadable, too large, not text, a record whose schema is not listed, a document whose data was changed
by hand); a cut at a limit (a text cut at 400 characters, a folder cut at 1000 members); a document handed in whose text was changed by
hand (its data is used). Everything the module understood and set aside is `fault: false`: a decision by a model, an outcome handed to a
module that is not EVAL, an earlier document of its own, a proposal or decision for another module, a record whose ID another record also
holds.

## 17.3 The document

One Markdown file. Text for a person first. The exact data last, in one fenced block labelled `json phase-document/1`.
Everything above the block is rendered from the data, the same bytes every time.

**the text.** The first line is `# ` and the headline. The second paragraph is one line:

    Module <token> <version>. Case <case, or "none">. Made <made_at, or "time not given">.

Then the sections, in this order, each under exactly this heading line. Every section is printed, even when it is empty (it then holds one
line saying so). Section 1 is the headline and has no heading line. What needs a person comes first.

| # | Heading line | Holds |
|---|---|---|
| 1 | (the first line) | the headline: what this is and what it asks of the reader, in one line |
| 2 | `## 2. Needs a person` | every decision waited for and every gap a person could close, each in one line |
| 3 | `## 3. What to do` | the course of action, analysis or guide: the items, in order, with recommendations marked as such |
| 4 | `## 4. Assumptions` | what the module took as true in order to proceed, and why |
| 5 | `## 5. Gaps` | what it could not settle, and what would close each |
| 6 | `## 6. What changed since the last one` | every item added, changed or retired, each with its cause; proposals not yet applied |
| 7 | `## 7. Asked of other modules` | what was asked, and the answers that came back (17.10) |
| 8 | `## 8. What it was built from` | the inputs; decisions and lessons read; anything not used and why; suggested timing |
| 9 | `## 9. Data` | the heading line, a blank line, then the block |

**rules for the reader's sake**:

- What is the same for every item of a kind is printed once, in a short legend, never on each item.
- Hashes and hash prefixes appear only in the data block and in section 8.
- Rows that are alike are a table, not a list of bullet groups.
- Items that concern the same thing are grouped under it, by `group` (below); a lesson that changes nothing is one line in section 8.
- A proposed item or change is printed marked as proposed, never as applied.
- A screen is 40 lines of at most 120 characters (a longer line counts as the lines it wraps to). The text of sections 1 to 5 is meant
  to fit on two screens, 80 such lines, counted from the first line to the line before the heading of section 6, trailing blank lines
  not counted. A longer document is a note for the checker, not a problem; a library's own test may make it a failure.
- The layout of the tables and legends is the module's own. The checkers look for what the data holds (IDs, texts, markers, headings), not
  for a layout.

**the data block**, one canonical JSON line (17.4 says what canonical is):

| Key | Meaning |
|---|---|
| `schema`, `library`, `version` | `phase-document/1`; the module's token in the registry (never an alias); its version |
| `case`, `made_at` | what the hub gave; each a text or null. `case` is written as a text even when it is a number |
| `headline` | the text of section 1 |
| `built_from` | one row per input (rows below) |
| `revised_from` | the earlier document of this same module among the inputs: its name and data hash; or null |
| `items` | the content (rows below) |
| `assumptions` | each with an `id`, the assumption in one line, and what it stands for |
| `gaps` | each with an `id`, the gap in one line, `closes`: what would settle it, and `for`: `person`, `hub`, or a module token |
| `for_a_person` | the rows of section 2, derived (below) |
| `changes` | the items that differ from `revised_from`, each with a `cause` (17.5) |
| `proposed` | changes and new items that are a judgement and wait for a decision (17.5); they are not in `changes` until applied |
| `asked`, `answers` | each question has an `id`, the module asked, and the question; each answer names the question and the hash of what came back |
| `read` | decisions and lessons found among the inputs that concern this document, each with what was done about it |
| `unused` | inputs not used, and why; each says whether it is a fault (17.2); an input used only as an earlier version has `role: earlier` |
| `suggested_timing` | timing the module would suggest, each labelled a suggestion |
| `text_sha256` | the SHA-256 of the text above the block: the UTF-8 bytes of the file from its first character up to, not including, the opening fence line of the data block, line ends as `\n`. It is covered by `sha256` |
| `sha256` | SHA-256 of the canonical JSON of every key above, `text_sha256` included. this, the DATA HASH, is "the hash of the document" wherever another record names one. Editing the text does not change it; it does make `text_sha256` stop matching |

Every key is present; a list with nothing in it is `[]`. No other key is allowed.

**text_sha256 and the hand edit.** A reader recomputes `text_sha256` from the file. A mismatch means the text was changed by hand and the
data was not. It is a note, never a problem; it is an `unused` row with `fault: true` for whoever is handed that file; that reader still
uses the data (17.2, 17.4). So no shared renderer is needed: a checker needs only the text and the data. A document with no
`text_sha256` is a problem for the independent checker.

### Rows

Every row has exactly these keys and no other. `?` marks a key that may be absent. A key that is absent is absent, never null, except
where "or null" is said. Every text is one line (17.12.1). A row that has a `text` may also carry `carried: true` (17.8).

| Row | Keys | Meaning |
|---|---|---|
| `built_from` | `{name, kind, sha256, members?}` | `name`: the input's name as given, no folder path. `kind`: one of `phase-document`, `record`, `folder`, `catalogue`, `answer`, `text`, `unusable`. `sha256`: the input's hash (17.4). `members`: for a folder, and only a folder, the count of members read |
| `revised_from` | `{name, sha256}` | the name of the earlier document and its data hash |
| item | `{id, kind, text, state, detail?, group?, rests_on, recommended?, because?, sha256}` | `id`: the library's own shape, a plain token. `kind`: the library's item kind. `text`: one line. `state`: `current`, `proposed` or `retired`. `detail`: a word of the library's own, never an outcome word. `group`: see below. `rests_on`: a list of `{input, id}` rows (below). `recommended`: `true` or absent; with it `because`, one line, the reason; `because` is present only with `recommended`. `sha256`: the item hash (below) |
| `rests_on` row | `{input, id}` | `input`: the input's hash as in `built_from` (a folder member's hash is allowed); `id`: the item, catalogue entry, line (`ln-` ID) or record in that input |
| assumption | `{id, text, stands_for}` | `stands_for`: what the assumption stands in for |
| gap | `{id, text, closes, for, question?}` | `for`: `person`, `hub`, or a module token of the registry (not an alias). `question`: the `id` of an unanswered question in `asked` that this gap is about |
| `for_a_person` row | `{kind, id, text}` | `kind`: `gap` (`id` is a gap's ID), `proposal` (`id` is the ID of a `proposed` row whose `item` is null: a new item to take or leave), `decision` (`id` is the ID of a `proposed` row whose `item` is not null, or the ID of a `read` row whose effect is `stale`) |
| `changes` row | `{item, change, cause}` | `item`: an item's ID. `change`: `added`, `changed` or `retired` |
| `proposed` row | `{id, item, change, text, cause}` | `id`: see 17.5. `item`: the ID of the existing item the change is to, or null for a proposed new item. `change`: as in `changes`; a new item is `added`. `text`: the proposal in one line |
| cause | `{kind, input, id?, name?}` | `kind`: `upstream-item`, `decision`, `lesson`, `proposal`, `owner-line`, `answer`. `input`: the hash of the input that holds the cause (a folder member's hash is allowed). `id`: what it names in that input: the upstream item's ID, the decision's or proposal's `id`, the lesson's ID, the line's `ln-` ID, the asked question's ID for an `answer`; present for every kind but `answer`. `name`: the input's name, so that no hash is printed in the text |
| `read` row | `{kind, input, id, effect}` | `kind`: `decision` or `lesson`. `input`: the hash of the record. `id`: its ID. `effect`: `applied`, `nothing-to-change`, `stale` or `counts-for-nothing` |
| `unused` row | `{name, why, fault, role?}` | `name`: the input's name (for a folder member, the file's name). `why`: one line. `fault`: true or false (17.2). `role`: `earlier` where it applies |
| `asked` row | `{id, module, question}` | `module`: a module token |
| `answers` row | `{asked, input}` | `asked`: the `id` of the question. `input`: the hash of what came back |
| `suggested_timing` row | `{text, label}` | `label` is always `suggestion` |

**section 2 is derived.** `for_a_person` holds exactly: one `gap` row for each gap whose `for` is `person`; one row for each `proposed`
row (`proposal` when its `item` is null, `decision` when not); one `decision` row for each `read` row whose effect is `stale`, whose
`text` is exactly `a decision no longer matches what it was made about`. No other rows, none twice. Each row's `text` is shown in section 2.

**an item's hash and what it rests on.** The item's `sha256` is the SHA-256 of the canonical JSON of exactly these eight keys, with
`rests_on` the sorted list of the IDs only (no input hashes), `recommended` `false` when it is absent, and any other absent key `null`:

    {"id", "kind", "text", "detail", "group", "rests_on", "recommended", "because"}

It does NOT cover `state`: a retirement is a `changes` row, not a content change; and it does not cover `carried`. It does not cover the
input hashes: otherwise a new upstream document would change every downstream item, and carry-forward would fail. A worked example. The
item `NOTE-002`, kind `note`, text `Ask the owner of the source list to confirm it.`, state `current`, recommended with reason `the list
has two owners`, resting on the lines `ln-9c1e04a7b3d2` and `ln-1a2b3c4d5e6f` of some inputs, has the preimage (one line, keys sorted)

    {"because":"the list has two owners","detail":null,"group":null,"id":"NOTE-002","kind":"note","recommended":true,"rests_on":["ln-1a2b3c4d5e6f","ln-9c1e04a7b3d2"],"text":"Ask the owner of the source list to confirm it."}

and its `sha256` is `2488822f13d2353033d9c8898236317c087d2dd466d0e98f95be40b1336345d0`; the same item with state `retired` has the same hash.

**an item's state is one of three words,** the same in every module: `current`, `proposed` (suggested by a
model, or awaiting a decision; shown, never relied on: no item that is not itself proposed rests on a proposed item of an input), `retired`.
A library may add a `detail` word of its own beside it. What was DONE about an item is never part of the item: that lives in outcomes (17.9).

**groups.** An item may carry `group`: the `id` of another item of the same document, or a short heading text (one line, at most 60
characters). A `group` that is the ID of an item of the document is that item; any other value is a heading. A group is never an item's
own ID and never a cycle. The text renders an item under its group: an item grouped under another item is printed directly under it, and
items that share a heading are printed together under that heading. An item with no `group` is printed where the order of `items` puts it.

**An item's ID** has the library's own shape, declared in `describe` and in the registry: a plain token (17.12.2). It stays the same across
cycles and is never reused.

## 17.4 What may be handed in

| Kind | How it is recognised | How it is used |
|---|---|---|
| a phase document | a Markdown file whose last labelled fenced block is `json phase-document/1` and whose data is whole | its items, gaps, assumptions, questions and answers |
| a family record | a file with the suffix `.json` or `.toml` with a `schema` the registry lists | as that record: an outcome, an issue, a proposal, a decision, a library's own record |
| a folder of records | a folder a library's record commands wrote | every readable record in it, one level deep |
| a catalogue snapshot | `library-catalogue/1` | what exists in another library: to ground items and check references |
| an answer from a sibling | `library-answer/1`: what a sibling printed for a question in `asked` | recorded in `answers` |
| the owner's own text | any other text or Markdown file | as numbered source lines: see below |
| anything else | not text, too large, unreadable; a `.json` or `.toml` with no or an unlisted `schema` or that cannot be read; a document whose data was changed by hand | listed under `unused` with the reason and `fault: true`; kind `unusable` in `built_from` when it has a hash |

**what an input is hashed as** (the `sha256` of its `built_from` row, and what a `rests_on` or a cause names):

- a phase document: its data hash;
- a record, a catalogue snapshot or an answer: the SHA-256 of its canonical JSON (so spacing and key order are free, and a TOML record has
  a JSON reading: a float is read as its text and a date or time as its ISO text);
- the owner's text, and an unusable input that could be read: the SHA-256 of its bytes. An input that cannot be read or is too large has
  no hash, no `built_from` row, and an `unused` row;
- a folder: the SHA-256 of the canonical JSON of the sorted list of `[name, hash]` of its readable records, read one level deep, at most
  1000 members; `members` is the count read. A stray file is ignored; a `.json`, `.toml` or `.md` file in it that cannot be read is a
  fault. A cause or a `rests_on` row may name a member's hash instead of the folder's.

The canonical JSON is the one of the family contract part 9: keys sorted, the separators `,` and `:`, UTF-8 with non-ASCII characters as
they are, no floating-point number, no NaN. Inputs are put in a fixed order (by name, then hash, then kind); the same input handed in twice
is one input.

**Free text is the degraded path.** A module is code: it matches, links, orders and derives. It does not understand
prose. A line of the owner's text becomes an item only through a proposal a person has taken. Lines nobody turned
into anything are a gap, in one row, with the count.

**the source line.** A source line is a line of the owner's text, blank lines left out. Its ID is `ln-` and the first 12 hex digits of
the SHA-256 of its folded text (17.12.11), so an edit elsewhere in the file moves nothing. An item made from a line rests on
`{input: the file's hash, id: the line's ID}`. An owner-derived item's ID comes from the taken proposal's `becomes.id`; else the item that
already rests on that line; else the next free number of the library's shape (one more than the highest number ever used for that shape
in `revised_from`, never a reused one).

**the proposal record, `phase-proposal/1`.** What the hub's agent or a person writes to turn text into items.

| Key | Meaning |
|---|---|
| `id` | required: a plain token the writer chooses, unique among the proposals and decisions handed in. A duplicate is reported under `unused` and neither record is used |
| `source` | `{file, text, sha256?, line?}`: the file's name and the line's own text (the file's hash and the line number are hints: an edit elsewhere in the file must not orphan the proposal) |
| `becomes` | `{library, kind, text, id?}`: the item it would become, in the library's schema |
| `by` | the principal who proposed it: `person:`, `model:` or `persona:` and a name |
| `taken_by` | the person who took it, or null or absent. Only a `person:` counts. Until then the item is `proposed` |

**the decision record, `phase-decision/1`**, until part 19 defines the hub's authenticated one.

| Key | Meaning |
|---|---|
| `id` | required: a plain token the writer chooses, unique as for a proposal |
| `about` | `{library, item, item_sha256, proposal?}`: the item decided (its ID and its `sha256`) and, where there is one, `proposal`: the ID of the `proposed` row it accepts or rejects |
| `decision` | `accept` or `reject` |
| `reason` | one line; required for reject |
| `by`, `made_at` | a `person:` principal, and when. A model's decision counts for nothing: it is `read` with effect `counts-for-nothing` and listed under `unused` with `fault: false` |

It names the item, not the document it was read in, so it still applies in a later cycle. **It applies only while it still matches what it
was made about:** while `item_sha256` is the item's `sha256` (for a proposed new item, while the `proposed` row whose ID is `proposal` is
still there). Otherwise it is `read` with effect `stale` and waits under "Needs a person" as `a decision no longer matches what it was
made about`. Decisions are applied in the order of their `made_at` (ties by hash). Accept makes a proposed item `current` and applies an
accepted proposed change that the library knows how to apply (otherwise `nothing-to-change`); reject retires an item, or removes a
proposed row. An accept for a retired item is `stale`: a retired item never returns.

**the principal.** `person:`, `model:` or `persona:`, then a name of 1 to 99 characters: a letter or digit first, then letters, digits,
space and `. _ @ -`. A bare name is not a principal.

**A module's own earlier document** is `revised_from`: the newest of its documents among the inputs by `made_at` (ties: the larger data
hash; a document with no `made_at` is oldest). Its token and its aliases are the same module, and a document in a folder counts. Older
ones are `unused` with `role: earlier` and `fault: false`, and may be read to find what an outcome was written against. A document handed
in whose data was changed by hand is not a document: it is `unusable`. One whose text was changed by hand is used and is `unused` with
`fault: true`.

**Not handed in is not taken back.** An item is retired only when the input it rested on was handed in again and no longer holds it, or a
decision retires it. An input simply left out this time changes nothing; the item is kept and section 5 says it could not be re-checked.
"Handed in again" means an input with the same `name` as the one the earlier document's `built_from` lists for the hash the item rested on.
A renamed file is a new input: the old name is not handed in, and nothing is retired because of it.

## 17.5 Cycles

- **Stable IDs.** The library's design says what makes two items "the same" for each kind.
- **Items are never dropped.** An item that leaves `items` is retired instead: it stays, in state `retired`. An ID present in
  `revised_from` and absent now is a problem. State moves only `current` to `retired`, `proposed` to `current` or `retired`; a retired item
  never returns and a `current` item is never `proposed` again.
- **Carry-forward.** An item no input touches has the same `sha256` as in `revised_from`.
- **Changes are complete.** `changes` lists every item whose `sha256` or `state` differs from its item in `revised_from`, and every item that
  is new in state `current` or `retired`; and nothing else. An item whose state is `proposed` is never in `changes`. The `change` is
  `retired` when the item is now retired (and was not), `added` when it is new or was `proposed` and is now `current`, else `changed`. A
  first document has `revised_from: null` and `changes: []`. A test compares the two documents.
- **Proposed.** An item new in state `proposed` (a model suggested it, or a proposal nobody took) is NOT in `changes`. It is in `items` in
  state `proposed`, and a `proposed` row says so: the row has `item: null`, `change: added`, and its `id` is the new item's ID. When a person
  takes it, it becomes `current` and is a `changes` row `added`. A proposed change to an existing item leaves that item untouched and is only
  a `proposed` row, whose `id` is a plain token that no item has. A proposed row waits there, carried unchanged, until a decision removes it or
  makes it current.
- **Every change has a cause** that is among the inputs: an upstream item, a decision, a lesson, a taken proposal, a line of the owner's
  file, or an answer. A change with no cause fails the check. The kind says what the `id` names (rows, above). A cause of kind
  `proposal` makes an item and only a person's taken proposal counts; `owner-line` is used only for a retirement, because the file was
  handed in again without the line; `decision` is a `person:` decision about that item; a `lesson` never changes an item on its own (see
  below). A cause of a `proposed` row that is carried unchanged from `revised_from` may name an input that is no longer handed in.
- **what is applied and what is only proposed.** Applied: what the inputs settle by themselves: an upstream item changed or was
  retired; a person took a proposal; a decision was made. Proposed only: anything that is a judgement, such as a lesson suggesting an
  objective be dropped. It waits in `proposed` for a decision; a lesson as the cause of a change needs a `person:` decision among the inputs.
- **what was done does not change the plan.** An outcome never edits an item. Outcomes go to EVAL.
- **what a decision or a taken proposal set stays set** in later cycles without being handed in again,
  because the item now holds it. It changes only when a later input changes it.

## 17.6 Names, cases and time

- With `--out`, the file is `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md`, the token in capitals, for example `PLANS_20261208T085300Z.md`.
- A file that exists is never written over. A new cycle writes a new file; nothing is appended.
- A case is a name or number and a folder of these files. A hub may keep more beside them: the inputs, the
  outcomes and issues, its decisions, its ledger of calls.
- Replay: the same inputs, `--case` and `--made-at` give the same bytes.
- Time is a fact about when something was made. A module may suggest timing. A date a person wrote is shown and,
  once past, flagged. "Once past" is judged against `made_at` only, never a clock; without `made_at` nothing is flagged and the
  document says "time not given". No state changes, nothing is blocked and nothing is refused because of a date. The one
  exception is a validity window a person set on purpose.

## 17.7 What every module says about itself

`describe --json` says, for `phase`: the input kinds it understands; its item kinds, the ID shape, and what makes
two items the same; which catalogues it draws on; which siblings it may ask; which of its records are reference
content and which are case work; and the input that, when complete, lets it answer with no gaps. The registry
(`hublib/data/registry.toml`) holds each module's item kinds and ID shapes.

## 17.8 What the independent checker checks

The checker is `hublib/lint.py`, written from this text alone. It imports the standard library only. It reads the registry as DATA through
`--registry FILE`; without it, the shape of an ID, a module token and a record's schema are not checked, and a note says so.

From the file alone: the block is last and labelled and is the only labelled block; the data has exactly the keys and rows of 17.3; the
data hash recomputes; `text_sha256` is present (its absence is a problem) and matches the text (a mismatch is a note, and then everything the
checker finds in the text is a note too); the text opens with `# ` and the headline, the module line, and every heading of 17.3 once, in
order; every `built_from` row has a hash; every `changes` row names a cause; every item has an ID of the library's shape and one of the three
states and a hash that recomputes; every gap says what would close it; `suggested_timing` rows are labelled; section 2 is exactly what is
derived in 17.3; what the data holds is shown in the text; a proposed thing is marked as proposed; no hash appears above section 8; the file
name, when it has the shape of 17.6, names the library and `made_at`.

**what must not appear.** An absolute path. The name of the machine or the account the checker runs as. A clock time other than
`made_at`. These MAY appear: `made_at`; the family's file names; the `name` of an input (in `built_from`, `revised_from`, `unused` and a
cause); and anything in a row marked `carried: true`. A row is `carried` when its text was copied from something handed in (a line of the
owner's file, an outcome's `what`, a lesson's words); then the text is shown as given. The checker tells this from the file alone. The
definitions are in 17.12.12.

Given the inputs as well: every `built_from` row matches an input and every input has a row; `revised_from` is the newest document of this
module among the inputs; every `rests_on` names an item its input holds, or one carried from `revised_from`; `changes` is exactly the
difference from `revised_from`; no item rests on something that was never handed in in any cycle (read: a row that no input holds must be
carried from the same item of `revised_from`); every cause is held by its input; every input that could not be used, every earlier
document, every outcome handed to a module that is not EVAL and every decision that counts for nothing is listed under `unused` with the
right `fault`; every decision about this module is under `read`.

**the independent checker is the oracle of the conformance kit.** The kit (`hublib/conformance.py`) passes every document a module under
test prints through it, from the file alone and with the inputs, and compares the library's own check with it: they must agree on whether
there is a problem.

## 17.9 What the operator or agent writes back: outcomes and issues

A module cannot make anyone follow its document. It can make what happened easy to write down and to compare.

**An outcome, `phase-outcome/1`,** says what was done about one item.

| Key | Meaning |
|---|---|
| `item` | `{library, id, sha256}`: the library, the item's `id` and the item's own `sha256` |
| `document` | the data hash of the document acted on: a hint, for the record; may be left out |
| `result` | `done`, `done-differently`, `partly`, `not-done`, `not-applicable` |
| `what` | one line; required for `done-differently` and `partly` |
| `values` | rows of `{measure, value, unit?, how}`: a measure's value is written on the outcome of the act that produced it, once. `value` is a whole number or a text (a decimal is written as text) |
| `evidence` | hashes and locators only: a 64-digit hash, or a locator `name:place` (17.12.13) |
| `by`, `made_at` | who acted (a principal), and when |

**An issue, `phase-issue/1`,** is a note made on the spot when something got in the way. No analysis.

| Key | Meaning |
|---|---|
| `item` | `{library, id, sha256}` as above, or null |
| `phase` | the module's token, so it can be routed when no item is named |
| `kind` | `blocked`, `missing`, `wrong`, `unclear`, `slow`, `other` |
| `what` | one line |
| `by`, `made_at` | who noted it, and when |

Both are written once; a correction is a new record naming the old one. Every library prints the two forms and
checks a filled one. A record has exactly the keys of its table; another key makes it not whole. An item with no outcome is `unknown`,
never done.

**who says what success looks like.** EVAL does. A phase document says what is to be done.
EVAL's guide says, for each row, what success would look like and how to score it, drawing on the measures and
targets it was handed. The other modules do not print a "done looks like" line on their items.

## 17.10 asking a sibling

Some modules need another to finish their job. PLANS needs PATH to say where data lives and how to reach it.

- A module states each question in `asked`, with an ID.
- Where the sibling is available, the module asks it directly, read-only, and records the answer in `answers`
  with its hash. This is one step for the caller. The answer, whether it was handed in or asked for directly, is listed in
  `built_from` as an `answer` row; one asked for directly has the asked question's ID as its `name`.
- Where it is not available, or an answer was handed in as an input, the module uses what it was handed.
  A question with no answer is a gap that says which sibling would close it: its `for` is the module and its `question` is the
  question's ID.
- A sibling is only ever asked something read-only. `describe` lists which siblings a module may ask, and how the
  hub tells it where to find them.
- The answer's hash is part of what the document was built from, so a replay with the same answer is the same bytes.

## 17.11 Not in this part

The registry and catalogue snapshots (part 18). What a reference may point at (part 18). The hub's authenticated
decision record (part 19). The executor's run record (part 20).

## 17.12 Clarifications

Each of these settles a place where the first text was silent or said two things. Where one is also a ruling of the designer, the number
of the ruling is given (docs/decisions.md).

1. **A text is one line.** Every string in the data (other than a hash) is one line of at most 400 characters: NFKC-normalized, no format,
   control or surrogate character, runs of white space folded to one space, none at either end. A module cuts a longer text and says so
   under `unused` with `fault: true`. The headline is one line. A text that is required is not empty.
2. **A plain token** is a letter or digit, then up to 99 letters, digits and `. _ : @ -`. IDs of items, gaps, assumptions, questions,
   proposed rows, proposals and decisions are plain tokens; an item's ID also has the shape the registry lists for its kind (a kind the
   registry does not list is not shape-checked). A module token is lower case, `[a-z][a-z0-9]{1,15}`, and is the registry's token, never an
   alias. `library` and every `for`, `module` and `phase` that names a module is that token.
3. **Every heading is printed.** Sections 2 to 9 are always printed, each under its exact heading line, in order. An empty section says so in
   one line. The data block is the canonical JSON on one line. A fence is a line that begins with three or more backticks at its first
   character; the closing fence has at least as many and nothing else. The data block is the last labelled block and the last block of
   the file, and nothing but blank lines follows it. A byte-order mark is a problem. Line ends are `\n`; a `\r` is part of the text and makes
   `text_sha256` stop matching.
4. **Bounds.** A file handed in or a document: at most 4,000,000 bytes. A record file (`.json` or `.toml`): at most 200,000. JSON nested at
   most 24 deep, no floating-point number, no NaN, no key twice. A folder: at most 1000 members read. A larger input is unusable, with a
   reason.
5. **Exactly the keys.** A row has the keys of its table in 17.3 and 17.9 and no other; the top level has the keys of the data table and no
   other; a record has the keys of its table. `members` is present for a folder and only for a folder. A repeated row (the same name and hash
   in `built_from`, the same `{input, id}` in `rests_on`) is a problem.
6. **Finding a record.** A record is recognised by the suffix of its file name, `.json` or `.toml`; any other text is the owner's text. A
   `.json` or `.toml` with no `schema` or one the registry does not list is unusable, not text. A JSON file whose schema is
   `phase-document/1` is unusable (a phase document is a Markdown file). A proposal is matched to a line by the file's name and the line's
   own text; the hash and the line number only break a tie. The match is `found`, `file-not-handed-in` (nothing is taken back) or
   `line-gone`.
7. **Proposed rows.** The `id` of a proposed row for a new item is that item's ID; for a change to an existing item it is a plain token that
   no item has. A proposal whose item is retired is not used (`unused`, `fault: false`). A proposal for another module is not used
   (`unused`, `fault: false`). An issue or lesson that suggests a change only proposes it; a rejected proposed row is not proposed again
   while the rejecting decision is handed in.
8. **Decisions in order.** Decisions are read in the order of `made_at`, ties by hash. A decision that is not whole is `unused` with
   `fault: true`. A decision about another module is `unused` with `fault: false`. A decision made by a model or a persona is `read` with
   `counts-for-nothing`. An accept or reject that changes nothing because it already holds is `nothing-to-change`.
9. **A lesson** is a record handed in that carries an `id`; its ID is that. A `phase-issue/1` has no `id`: its lesson ID is `iss-` and the
   first 12 hex digits of the SHA-256 of the UTF-8 text `iss:` followed by the record's hash (so that the ID is never a prefix of a hash).
   A lesson never changes an item by itself.
10. **The name in a cause** is the name of the input, for the reader, so that no hash is printed in the text. It is never a path.
11. **Folding a line.** The folded text of a line of the owner's file is: NFKC; format characters (category Cf) removed; runs of white
    space folded to one space; control and surrogate characters removed; folded again; both ends stripped; case folded (Unicode
    `casefold`). A line's ID is `ln-` and the first 12 hex digits of the SHA-256 of the UTF-8 bytes of that.
12. **What must not appear, exactly.** An *absolute path* is any of: a `/` that does not follow a letter, digit, `_`, `:`, `/`, `.`, `~`,
    `@` or `-`, optionally after `~`, `.` or `..`, then path segments of letters, digits and `. @ + -` joined by `/`; a drive letter, a colon
    and a `\` or `/`; `~/`; `\\host\`; `file://`. A *clock time* is `YYYY-MM-DDThh:mm` with or without seconds and a `Z`, or `hh:mm:ss`, or the
    compact `YYYYMMDDThhmmssZ` that is not part of a family file name; a date alone and `12:30` are not. *The name of the machine or the
    account* is the host name and the user name of the machine and account the checker runs as, those of at least 4 characters that are not
    one of `root user admin test host localhost case demo data`, matched as a whole word without regard to case. The family's file names,
    `made_at` and its compact form are removed before looking. These are looked for in every string of the data and in the text (with the
    exempt strings of 17.8 taken out of it).
13. **Locators, principals and values.** A locator is `name:place`: a name starting with a letter, then up to 30 letters, digits and
    `+ . -`; a colon; then 1 to 200 characters with no white space, not an absolute path, and not beginning with `/`, `~` or `\`. Evidence
    holds 64-digit hashes and locators and nothing else. A decimal value is written as text. The `phase` of an issue and the `library` of
    an item, a decision or a proposal's `becomes` are module tokens of the registry. `becomes.id`, when it is there and not empty, is a plain token.
14. **Never relied on.** No item that is `current` or `retired` rests on an item that is `proposed` in an upstream document.
15. **The earlier documents.** A rest on an input that is not handed in again is allowed only as the same `{input, id}` row of the same
    item of `revised_from`. When the earlier document is not handed in, `revised_from` is null.
16. **The word of a change.** See 17.5. A cause's `id` for an `owner-line` is the line's `ln-` ID, and the line must be one the item rested
    on and the handed-in file must no longer hold.
17. **Detail.** A `detail` is one line and holds none of the words `done`, `done-differently`, `partly`, `not-done`, `not-applicable`,
    `unknown`. An item of a module that is not EVAL has no text that begins `done looks like` or `success looks like`.
18. **Two screens** is a note, never a problem, in both checkers (R12).
19. **Where a hand edit lands.** When `text_sha256` does not match, a checker reports one note, and everything it finds wrong in the text is
    a note, not a problem: what it shows is the editor's. Everything it finds wrong in the data is a problem as always.
20. **The kit's oracle.** `hublib/conformance.py` judges every document with `hublib.lint` and also with `phasedoc.check`, and fails the rule
    `checkers-agree` when one finds a problem and the other does not.

## 17.13 The rulings of 2026-12-08, where they sit

R1 named row shapes: 17.3 Rows. R2 `text_sha256`: 17.3. R3 the item hash: 17.3. R4 items, changes, proposed: 17.5. R5 input hashes: 17.4.
R6 exit 3: 17.2 and 17.4. R7 IDs for decisions and proposals: 17.4. R8 carried text: 17.3 and 17.8. R9 groups: 17.3. R10 ID shapes and
the registry: 17.7, 17.8, 17.12.2. R11 time: 17.6. R12 a screen: 17.3 and 17.12.18. R13 owner lines: 17.4. R14 the first lines and the
headings: 17.3. R15 the rest: 17.12.

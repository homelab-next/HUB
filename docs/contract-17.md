# The family contract, part 17: phase documents

Date: 2026-12-08. Status: agreed in outline with the owner; not yet built. This part is added to the shared contract
every library carries. HUB holds the one copy the others are tested against.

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
| `--made-at TIME` | when this was made, UTC `YYYY-MM-DDTHH:MM:SSZ`; the hub supplies it |
| `--out DIR` | write the document into DIR under the name of 17.6. needs `--made-at`; without one, exit 2 |
| `--context DIR` | the private overlay, as today |
| `--json` | print only the data block, for a program |

A library's existing verb for this (`plan`) stays as another name. The record commands stay as they are.

**exit codes.** Gaps and assumptions are normal and are not a fault.

| Code | When |
|---|---|
| 0 | a document was made, whatever it lists as assumed or as a gap |
| 3 | a document was made, and an input could not be used at all, was cut at a limit, or had its text changed by hand |
| 1 | a check failed, or the file to write already exists |
| 2 | a bad argument, or a path that does not exist |

## 17.3 The document

One Markdown file. Text for a person first. The exact data last, in one fenced block labelled
`json phase-document/1`. Everything above the block is rendered from the data, the same bytes every time.

**the order of the text. What needs a person comes first.**

| # | Section | Holds |
|---|---|---|
| 1 | the headline | one or two lines: what this is and what it asks of the reader |
| 2 | Needs a person | every decision waited for and every gap a person could close, each in one line |
| 3 | What to do | the course of action, analysis or guide: the items, in order, with recommendations marked as such |
| 4 | Assumptions | what the module took as true in order to proceed, and why |
| 5 | Gaps | what it could not settle, and what would close each |
| 6 | What changed since the last one | every item added, changed or retired, each with its cause; proposals not yet applied |
| 7 | Asked of other modules | what was asked, and the answers that came back (17.10) |
| 8 | What it was built from | the inputs; decisions and lessons read; anything not used and why; suggested timing |
| 9 | Data | the block |

**rules for the reader's sake**:

- What is the same for every item of a kind is printed once, in a short legend, never on each item.
- Hashes and hash prefixes appear only in the data block and in section 8.
- Rows that are alike are a table, not a list of bullet groups.
- Items that concern the same thing are grouped under it; a lesson that changes nothing is one line in section 8.
- The text of sections 1 to 5 is meant to fit on two screens. A library's test measures it.

The data block:

| Key | Meaning |
|---|---|
| `schema`, `library`, `version` | `phase-document/1`; the module's token in the registry; its version |
| `case`, `made_at` | what the hub gave; either may be null |
| `headline` | the text of section 1 |
| `built_from` | one row per input: its name as given (no folder path), its kind, its SHA-256; for a folder, the count of members read |
| `revised_from` | the earlier document of this same module among the inputs: its name and data hash; or null |
| `items` | the content. Each has `id`, `kind`, `text`, `state`, `sha256`, `rests_on`, and for a recommendation `recommended: true` with `because` |
| `assumptions` | each with an `id`, the assumption in one line, and what it stands in for |
| `gaps` | each with an `id`, the gap in one line, `closes`: what would settle it, and `for`: a person, the hub, or a named module |
| `for_a_person` | the rows of section 2, each pointing at a gap, a proposal or a decision waited for |
| `changes` | every difference in `items` from `revised_from`, each with a `cause` |
| `proposed` | changes that are a judgement and wait for a decision (17.5); they are not in `changes` until applied |
| `asked`, `answers` | each question has an `id`, the module asked, and the question; each answer names the question and the hash of what came back |
| `read` | decisions and lessons found among the inputs that concern this document, each with what was done about it |
| `unused` | inputs or parts not used, and why; an input used only as an earlier version is marked `earlier` |
| `suggested_timing` | timing the module would suggest, each labelled a suggestion |
| `sha256` | SHA-256 of the canonical JSON of every key above. this, the DATA HASH, is "the hash of the document" wherever another record names one. Editing the text does not change it. |

**an item's own hash and what it rests on.** `rests_on` is a list of `{input, id}`: the data hash of the
input and the item in it. An item's `sha256` covers its kind, text and the IDs it rests on. It does NOT cover the
input hashes. Otherwise a new upstream document would change every downstream item, and carry-forward would fail.

**an item's state is one of three words,** the same in every module: `current`, `proposed` (suggested by a
model, or awaiting a decision; shown, never relied on), `retired`. A library may add a `detail` word of its own
beside it. What was DONE about an item is never part of the item: that lives in outcomes (17.9).

**An item's ID** has the library's own shape, declared in `describe`. It stays the same across cycles and is
never reused.

## 17.4 What may be handed in

| Kind | How it is recognised | How it is used |
|---|---|---|
| a phase document | a Markdown file whose last fenced block is `json phase-document/1` | its items, gaps, assumptions, questions and answers |
| a family record | JSON or TOML with a `schema` the registry lists | as that record: an outcome, an issue, a proposal, a decision, a library's own record |
| a folder of records | a folder a library's record commands wrote | every readable record in it |
| a catalogue snapshot | `library-catalogue/1` | what exists in another library: to ground items and check references |
| an answer from a sibling | what a sibling printed for a question in `asked` | recorded in `answers` |
| the owner's own text | any other text or Markdown file | as numbered source lines: see below |
| anything else | not text, too large, unreadable | listed under `unused` with the reason; exit 3 |

**Free text is the degraded path.** A module is code: it matches, links, orders and derives. It does not understand
prose. A line of the owner's text becomes an item only through a proposal a person has taken. Lines nobody turned
into anything are a gap, in one row, with the count.

**the proposal record, `phase-proposal/1`.** What the hub's agent or a person writes to turn text into items.

| Key | Meaning |
|---|---|
| `source` | the file's name and the line's own text (the file's hash and the line number are hints: an edit elsewhere in the file must not orphan the proposal) |
| `becomes` | the item it would become, in the library's schema |
| `by` | the principal who proposed it: `person:`, `model:` or `persona:` |
| `taken_by` | the person who took it, or null. Only a `person:` counts. Until then the item is `proposed`. |

**the decision record, `phase-decision/1`**, until part 19 defines the hub's authenticated one.

| Key | Meaning |
|---|---|
| `about` | the item or proposed change decided: the library, the item's `id` and the item's `sha256` |
| `decision` | `accept` or `reject` |
| `reason` | one line; required for reject |
| `by`, `made_at` | a `person:` principal, and when. A model's decision counts for nothing and is listed under `unused`. |

It names the item, not the document it was read in, so it still applies in a later cycle.

**A module's own earlier document** is `revised_from`: the newest by `made_at`. Older ones are marked `earlier`
and may be read to find what an outcome was written against.

**Not handed in is not taken back.** An item is retired only when the input it rested on was handed in again and
no longer holds it, or a decision retires it. An input simply left out this time changes nothing; the item is
kept and section 5 says it could not be re-checked.

## 17.5 Cycles

- **Stable IDs.** The library's design says what makes two items "the same" for each kind.
- **Carry-forward.** An item no input touches has the same `sha256` as in `revised_from`.
- **Changes are complete.** A test compares the two documents: every difference in `items` is a row in `changes`,
  and every row in `changes` is a real difference.
- **Every change has a cause** that is among the inputs: an upstream item, a decision, a lesson, a taken proposal,
  or a line of the owner's file. A change with no cause fails the check.
- **what is applied and what is only proposed.** Applied: what the inputs settle by themselves: an
  upstream item changed or was retired; a person took a proposal; a decision was made. Proposed only: anything
  that is a judgement, such as a lesson suggesting an objective be dropped. It waits in `proposed` for a decision.
- **what was done does not change the plan.** An outcome never edits an item. Outcomes go to EVAL.
- **what a decision or a taken proposal set stays set** in later cycles without being handed in again,
  because the item now holds it. It changes only when a later input changes it.

## 17.6 Names, cases and time

- With `--out`, the file is `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md`, for example `PLANS_20261208T085300Z.md`.
- A file that exists is never written over. A new cycle writes a new file; nothing is appended.
- A case is a name or number and a folder of these files. A hub may keep more beside them: the inputs, the
  outcomes and issues, its decisions, its ledger of calls.
- Replay: the same inputs, `--case` and `--made-at` give the same bytes.
- Time is a fact about when something was made. A module may suggest timing. A date a person wrote is shown and,
  once past, flagged. No state changes, nothing is blocked and nothing is refused because of a date. The one
  exception is a validity window a person set on purpose.

## 17.7 What every module says about itself

`describe --json` says, for `phase`: the input kinds it understands; its item kinds, the ID shape, and what makes
two items the same; which catalogues it draws on; which siblings it may ask; which of its records are reference
content and which are case work; and the input that, when complete, lets it answer with no gaps.

## 17.8 What the independent checker checks

From the file alone: the block is last and labelled; the data hash recomputes; the text is what the data renders
to; every `built_from` row has a hash; every `changes` row names a cause; every item has an ID of the library's
shape and one of the three states; every gap says what would close it; `suggested_timing` rows are labelled;
section 2 lists every gap and proposal that is for a person.

**what must not appear.** An absolute path. The name of the machine or the account it ran on. A clock
time the module read for itself. These MAY appear: `made_at`; the family's file names; times and names that are
inside a record or a line of text that was handed in, shown as given.

Given the inputs as well: every `built_from` hash matches an input; every `rests_on` names an item its input holds,
or one carried from `revised_from`; `changes` is exactly the difference from `revised_from`; no item rests on
something that was never handed in in any cycle.

## 17.9 What the operator or agent writes back: outcomes and issues

A module cannot make anyone follow its document. It can make what happened easy to write down and to compare.

**An outcome, `phase-outcome/1`,** says what was done about one item.

| Key | Meaning |
|---|---|
| `item` | the library, the item's `id` and the item's own `sha256`. |
| `document` | the data hash of the document acted on: a hint, for the record |
| `result` | `done`, `done-differently`, `partly`, `not-done`, `not-applicable` |
| `what` | one line; required for `done-differently` and `partly` |
| `values` | rows of `{measure, value, unit, how}`: a measure's value is written on the outcome of the act that produced it, once |
| `evidence` | hashes and locators only |
| `by`, `made_at` | who acted, and when |

**An issue, `phase-issue/1`,** is a note made on the spot when something got in the way. No analysis.

| Key | Meaning |
|---|---|
| `item` | as above, or null |
| `phase` | the module's token, so it can be routed when no item is named |
| `kind` | `blocked`, `missing`, `wrong`, `unclear`, `slow`, `other` |
| `what` | one line |
| `by`, `made_at` | who noted it, and when |

Both are written once; a correction is a new record naming the old one. Every library prints the two forms and
checks a filled one. An item with no outcome is `unknown`, never done.

**who says what success looks like.** EVAL does . A phase document says what is to be done.
EVAL's guide says, for each row, what success would look like and how to score it, drawing on the measures and
targets it was handed. The other modules do not print a "done looks like" line on their items.

## 17.10 asking a sibling

Some modules need another to finish their job. PLANS needs PATH to say where data lives and how to reach it.

- A module states each question in `asked`, with an ID.
- Where the sibling is available, the module asks it directly, read-only, and records the answer in `answers`
  with its hash. This is one step for the caller.
- Where it is not available, or an answer was handed in as an input, the module uses what it was handed.
  A question with no answer is a gap that says which sibling would close it.
- A sibling is only ever asked something read-only. `describe` lists which siblings a module may ask, and how the
  hub tells it where to find them.
- The answer's hash is part of what the document was built from, so a replay with the same answer is the same bytes.

## 17.11 Not in this part

The registry and catalogue snapshots (part 18). What a reference may point at (part 18). The hub's authenticated
decision record (part 19). The executor's run record (part 20).

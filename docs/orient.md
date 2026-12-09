# The orient check

Date: 2026-12-09. Approved design (`docs/slice-2.md`, section 6, build 2, with its two ride-alongs). This file is the
spec. Nothing here changes part 17 or the spine: the check is the hub's own, it reads a case, and no module calls it.

## 1. What it is for

A doer decides inside its phase. The hub does not second-guess those decisions one by one. After records come back
it asks one thing: is the work still pointed at the goal. It answers by rule, prints its reasons, and weighs each
finding by how much the line of effort matters. Work that wanders on a low line is noted and the loop goes on. The
same on the highest line is asked about before the loop goes on. The check never judges quality (that is EVAL's
method and a scorer's work) and never changes a document.

## 2. `hub orient CASE --made-at TIME [--json] [--dry-run]`

Reads the case's live documents and records and writes ONE record, `hub-orient/1`, into `records/orient/`. Run by
hand, and by `hub loop next` and `hub loop run` at every stop where records came back since the last orient record.
Same inputs, same bytes. No clock is read.

### The rules

Each rule has a name, says what it read, and is `checked_by: hub orient`. A rule that cannot be decided from what is
in the case says `cannot tell` with the reason and is never a finding.

| Rule | Finding when |
|---|---|
| `outcome-names-an-item-the-plan-holds` | an outcome, issue or progress record names an item that the live plan does not hold, or holds with another hash (the item changed after the record was written) |
| `item-serves-a-current-goal` | the item's goal is not in the live GOALS document, or is retired there |
| `work-on-a-superseded-plan` | a record written after a plan was superseded names an item only the superseded plan holds |
| `a-limit-was-crossed` | a limit of the live plan that the hub can read by rule was crossed: a step reported `done` or `done-differently` while a limit says it waits for something no record shows; more steps for a goal than the limits record allows |
| `not-converging` | the two newest progress records on one item both answer `no` (section 4) |

Limits of the plan that no rule here can read are listed once in the record under `advisory`, each
`checked_by: nothing`. They are never findings and never called enforced.

### Weighing a finding

A finding carries `priority`: the rank of the line of effort its item's goal sits under, read from the live GOALS
document (rank 1 is the most important). No goal, no line or no rank: `not stated`.

Where the rank is: a `goals-line/1` record may state `rank` (a whole number, 1 the most important; two lines may
share one). GOALS lays it beside the line's item as a `beside` row labelled `Rank`, and says nothing where the record
states none. The row's text is `<n>, where 1 is the most important` (a person reads the scale with the number), and
the hub reads the whole number the text starts with and nothing else; it never works a rank out.

The response is one of three words:

- `note`: listed on the status page. Nothing else happens.
- `tell`: listed, and a `phase-notice/1` is written at once.
- `ask`: listed, and owed: `hub loop run` stops until it is answered.

Which word comes from the loop record, which may state `[orient]` with `ask_at = N` and `tell_at = M` (ranks; a
finding at rank N or more important is asked, at M or more important is told). Where the loop record states
neither: the most important rank among the case's lines is asked, the least important is noted, anything between is
told, and with one line only it is asked. `not stated` is always asked: the hub does not guess that unknown work is
unimportant. The record says which of these it used.

### Answering an `ask`

A `phase-decision/1` about the finding (`about.library = "hub"`, the finding's ID and hash): `accept` is "go on as it
is", `reject` is "this is not wanted" (the loop stays stopped at that step; what happens next is the person's). It
counts by the rule of revision 6: a person always; a delegate where the list of authorized actions has an entry for
library `hub`, `about_kind = "orient-finding"`, at the level in force. `--owed-anyway` works as for any owed thing.
A finding answered once is not asked again while the record it rests on is unchanged.

### `hub-orient/1`

`id`, `case`, `made_at`, `read` (each document and record folder with its hash), `used` (the weighing: stated by the
loop record or the default), `findings` (each: `id`, `rule`, `about {library, item, item_sha256}`, `record` (the
record that raised it), `goal`, `line`, `priority`, `response`, `why` (one line), `sha256`), `cannot_tell` (rule,
about, reason), `advisory` (text, `checked_by: nothing`), `clean` (the rules that ran and found nothing).

Every text taken from a document or a record is hostile data: one printable line, the family's limits.

## 3. On the status page and in the loop

`hub case status` gains `direction`: the newest orient record's findings, asked first, then told, then noted, each
with its rule, item, priority and one-line why; `answered` beside one that was; and one line when nothing was found
("direction: nothing found by 5 rules; 2 limits are advisory, checked by nothing"). `hub loop next` names an owed
finding like any owed decision, with who may answer it.

A proposal its sender has since retired is shown as `withdrawn by its sender`, also where a decision that did not
count names it.

## 4. `phase-progress/1`: a check from inside the work

While doing a phase's work a doer may hand back, as often as it likes:

    schema = "phase-progress/1"
    id = "prog-1"
    by = "model:helper"
    made_at = "2026-12-14T10:00:00Z"
    at = "one line: how far along"
    closer = "yes"                # yes | no | cannot tell: closer to the item's goal than at the last check?
    why = "one line"              # required for no and cannot tell
    [about]
    library = "plans"
    item = "STEP-0003"
    item_sha256 = "..."

`hub progress new DOCUMENT ITEM` prints the form with the item filled in; `hub record check` checks it;
`hub case add CASE progress FILE...` files it. It gates nothing and no module reads it. Two answers of `no` in a row
on one item is the finding `not-converging`. A doer that is stuck is expected to change its approach or raise a
question, and a question is never counted against it: `cannot tell` is never a finding.

## 5. A rule says what checks it

- `hub loop rules LOOP` prints, for every key of every step of a loop record, what enforces it: the name of the hub
  check, or `nothing` (today: `doer.role` and `doer.shape` are checked by nothing, since no doer adapter exists).
- A loop record may state rules in words: `[[rule]]` with `text` and `checked_by`. The hub prints them with the loop.
  `checked_by = "nothing"`, or a name this hub has no check for, is shown as `advisory: checked by nothing`.
- The same holds for the list of authorized actions (revision 6) and for the limits in section 2.
- No hub page calls anything enforced unless a named check of this hub enforces it.

## 6. Not in this build

Scoring. Any judgement of whether work was good. Reading progress records in EVAL or LEARN. What sets a line's
rank (GOALS says it). Doer adapters. Anything that executes.

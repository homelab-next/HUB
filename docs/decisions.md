# Decisions

## Rulings on part 17, 2026-12-08

The designer's rulings on the places where part 17 was silent or contradictory (the points are in `docs/notes.md`). Each is written into
`docs/contract-17.md`; the library (`hublib/phasedoc.py`, `inputs.py`, `records.py`) and the independent checker (`hublib/lint.py`) both follow
the contract text, and `tests/test_rulings.py` holds one test for each.

- **R1 Named row shapes.** 17.3 has a table "Rows" giving every sub-row's keys, types and meaning. The library's shapes were the base where
  one existed; the checker conformed. `built_from` `{name, kind, sha256, members?}` with kind `phase-document`, `record`, `folder`,
  `catalogue`, `answer`, `text` or `unusable`; `revised_from` `{name, sha256}`; item `{id, kind, text, state, detail?, group?, rests_on,
  recommended?, because?, sha256}`; `rests_on` `{input, id}`; assumption `{id, text, stands_for}`; gap `{id, text, closes, for, question?}`;
  `for_a_person` `{kind, id, text}`; `changes` `{item, change, cause}`; `proposed` `{id, item, change, text, cause}`; cause `{kind, input,
  id?, name?}`; `read` `{kind, input, id, effect}`; `unused` `{name, why, fault, role?}`; `asked` `{id, module, question}`; `answers`
  `{asked, input}`; `suggested_timing` `{text, label}`.
- **R2 `text_sha256`.** A key of the data block: the SHA-256 of the text above the block. A reader recomputes it; a mismatch is a note, an
  `unused` fault row for whoever is handed the file, exit 3, and the data is still used. No shared renderer is needed. The checker makes the
  absence of `text_sha256` a problem.
- **R3 The item hash.** The SHA-256 of the canonical JSON of exactly `{id, kind, text, detail, group, rests_on, recommended, because}`,
  `rests_on` the sorted IDs only, an absent key `null` (`recommended` `false`). Not `state`. A worked example is in 17.3.
- **R4 `items`, `changes`, `proposed`.** An item is never dropped, it is retired; an ID in `revised_from` and absent now is a problem.
  `changes` is every item whose `sha256` or `state` differs and every item new in state `current` or `retired`, and nothing else. A new
  `proposed` item is a `proposed` row with `item` null until a person takes it; then it is `current` and a `changes` row `added`. A proposed
  change to an existing item leaves it untouched. A first document has `revised_from: null` and `changes: []`.
- **R5 Input hashes.** A phase document: its data hash. A record, catalogue or answer: the SHA-256 of its canonical JSON. The owner's text
  and an unusable file: its bytes. A folder: the SHA-256 of the canonical JSON of the sorted `[name, hash]` of its readable records, one
  level deep, at most 1000; `members` is the count. A cause may name a member's hash.
- **R6 Exit 3** is decided by `unused` rows with `fault: true` and by nothing else (an unreadable input, a cut, a hand-edited text). A
  model's decision, an outcome for a module that is not EVAL and an earlier document are `fault: false`. 17.2 and 17.4 now agree.
- **R7 IDs for decisions and proposals.** `phase-proposal/1` and `phase-decision/1` have a required `id`, unique among those handed in (a
  duplicate is reported and neither is used). A decision's `about` is `{library, item, item_sha256, proposal?}`. It applies only while
  `item_sha256` matches (for a proposed new item, while the proposed row's ID matches); otherwise it is `read` with effect `stale` and waits in
  section 2 as `a decision no longer matches what it was made about`.
- **R8 Carried text.** A row whose text was copied from something handed in carries `carried: true`. A path, a machine name or a clock time
  other than `made_at` is a problem anywhere except in a `carried` row and in the names of `built_from`, `revised_from`, `unused` (and a cause).
- **R9 Groups.** An item may carry `group`: the ID of another item of the document, or a short heading. The text renders items under it.
- **R10 ID shapes and the registry.** The registry holds each module's item kinds and ID shapes. The independent checker takes `--registry
  FILE` and reads it as data; without it, the shape of an ID is not checked and a note says so.
- **R11 Time.** "Once past, flagged" is judged against `made_at` only; without it nothing is flagged and the document says "time not given".
- **R12 A screen** is 40 lines of at most 120 characters; two screens for sections 1 to 5 is 80. Longer is a note, not a problem; a library's
  own test may make it a failure.
- **R13 Owner lines.** A line's ID is `ln-` and the first 12 hex of the SHA-256 of its folded text. An owner-derived item's ID is the taken
  proposal's `becomes.id`, else the item already resting on that line, else the next free number of the library's shape. "Not handed in is
  not taken back" matches an earlier input by its `name` in the earlier document's `built_from`; a renamed file is a new input.
- **R14 The first lines.** `# <headline>`, then `Module <token> <version>. Case <case or "none">. Made <made_at or "time not given">.`,
  then the sections in the order of 17.3, each under its exact heading line.
- **R15 Anything else** in the two lists of `docs/notes.md`: the more cautious reading, written into 17.12 as a numbered clarification,
  followed by both sides. Where the two authors disagreed and no ruling covered it, `docs/notes.md` says which was chosen and why.

Also recorded here, from the reconciliation: the independent checker is the oracle of the conformance kit. The kit passes every document a
module prints through `hublib.lint`, from the file alone and with the inputs, and compares `phasedoc.check` with it; the two must agree on
whether there is a problem (`checkers-agree`, and `tests/test_two_checkers.py`).

## Amendments to part 17 after the first two adoptions, 2026-12-08

EVAL and LEARN each adopted part 17 and wrote down what they had to work around (their `docs/notes.md`). The designer amended the contract
in response; this is revision 2 of part 17. Each amendment is written into `docs/contract-17.md`; the library (`hublib/phasedoc.py`,
`inputs.py`) and the independent checker (`hublib/lint.py`, still standard library only, changed from the contract text) both follow, and
`tests/test_rulings.py` holds one test for each (`A1` to `A11`); `tests/test_two_checkers.py` keeps them agreeing.

- **A1 The legend goes after the work.** An item may carry `legend: true`. "What to do" prints the actionable items first, then one sub-heading
  `### How to read this` and the legend items. Legend items are not counted in the two screens of sections 1 to 5 (R12); `screens()` skips them
  and says so. `legend` is in the item hash preimage (R3), `false` when absent; the worked example shows it.
- **A2 The checker reads structure, never wording.** No check in `hublib/lint.py` or `phasedoc.check` reads the words of a text to decide that
  a proposal was applied, that an item is an outcome, or anything else. A proposed row is checked by structure (its ID under the sub-heading
  `### Proposed, not applied` of section 6 and in section 2, no `changes` row has its ID; a `proposed` item has a cell equal to its state);
  an outcome as item state by the `state` key alone. Every word-list heuristic removed is listed in `docs/notes.md`.
- **A3 What is printed from `detail`.** `detail` is data for programs and is never printed. An item may carry `shown`, a list of `{label,
  text}` rows, printed as extra table columns (one column for each distinct label within a table). `shown` is in the item hash preimage. A
  hash-like run or the ID of a line is allowed in a `shown` text only when the row is `carried`.
- **A4 Causes may name records.** Cause kinds `outcome`, `issue`, `ledger-row`, `record`: `input` is the hash of the handed-in record (or
  folder member); `id` is the record's own `id`, for a `ledger-row` the row's `row` value, else omitted. A record with no `id` is a cause by
  its hash alone. A record that holds a list `row` of objects holds the IDs of those rows, so an item may rest on a ledger row. The checker
  verifies, given the inputs, that the record exists, is of the kind's schema, and that the ledger holds the row.
- **A5 A measure on an item.** `measure` `{id, kind, indicator, target, target_in_words}`, `kind` `mop` or `moe`, `target` a whole number, a
  boolean, `{op, value}` (`at-least`, `at-most`, `equals`) or null. It is in the item hash preimage. A decimal target is null with
  `target_in_words`: the family has no floating-point number (the amendment's "JSON number" is read as a whole number, the cautious reading).
- **A6 Success is stated only where there is something to state.** A success text is printed only for an item with a `measure` or a `shown`
  row labelled `Success`; a constant on every row is not printed. In 17.3 and 17.9; the renderer only honours `shown`.
- **A7 The registry is extensible and knows the new records.** `eval`: schema `eval-ledger/1`, kinds `row`, `measure-row`, `objective`,
  `found`, `before`, `word`, `rule`; `learn`: schema `improvement/1`, kinds `lead`, `look`, `proposal`. A library's `describe --json` `phase`
  block is the source for its own kinds; HUB's registry is the family's copy; a test in each library holds them equal; a checker given no
  entry for a kind notes it and does not fail.
- **A8 A narrowed view is not a case document.** A view carries `view_of` and `view_for`, is never written with `--out`, never `revised_from`;
  a module handed a view reads it and names `view_of` in the `built_from` row (key `view_of?`). The checker accepts fewer items and checks
  nothing about `changes` in a view. A module that prints views says so under `phase.view` in its describe; the kit checks it.
- **A9 Paths.** A path STARTS a token with `/` and a segment and another `/` or a file-like name, or is `~/`, a drive letter path, a UNC path or
  `file://`; a slash inside a key or label such as `a/b` is not a path. Exact rule and examples in 17.12.12; both checkers follow.
- **A10 Grouping in the renderer.** Group by group, within a group table by table per kind; an item grouped under another item is printed
  directly under it in that item's table, with a Kind column when the table holds more than one kind.
- **A11 Bugs.** (a) a lone surrogate in a JSON or TOML record no longer crashes `inputs.read_file`: the file is `unusable` with a reason, a
  `fault` row, exit 3 (fuzz case added); (b) `phasedoc.check` takes the registry as an argument (default the packaged one) and reads the inputs
  with it: nothing global needs patching.
- **A12 The rest of the two sets of notes.** Settled the cautious way in 17.12.21 to 17.12.26 (the list is in the reply that ended the work and
  in `docs/notes.md`).

The contract's version line was "part 17, revision 2"; `hub describe --json` printed it as `part17_revision`.

## Revision 3 of part 17, 2026-12-08

EVAL, LEARN and Strat2Task each adopted revision 2 and wrote down what they still had to work around (their `docs/notes.md`). The designer
changed the contract in response; this is revision 3 (`part17_revision: 3`). Each change is written into `docs/contract-17.md` with its
named keys and wording; the library (`hublib/phasedoc.py`, `inputs.py`, `records.py`) and the independent checker (`hublib/lint.py`, still
standard library only, changed from the contract text) both follow; `tests/test_rulings.py` holds one test for each (`C1` to `C11`);
`tests/test_two_checkers.py` keeps the two agreeing. What a library must change to follow is in `docs/adopting.md`.

- **C1 `beside`: what was handed in about an item, without editing the item.** An item may carry `beside`, a list of rows `{label, text,
  input, id?}`: something a handed-in record says about it (an outcome, an issue, an earlier score). It is not in the item's hash and a
  change in `beside` alone is not a `changes` row. Every row is carried text and names its `input` (a `built_from` hash or a folder
  member's) and, where the record has one, its `id`; the checker, given the inputs, verifies the input exists and holds the `id`. It is not
  a table column: one line `<ID>: <label>: <text>; <label>: <text>` for each item that has any, under the last table of its group, each
  text cut at 200 characters with a counted note. `shown` stays for what the module says of its own item. A kit rule,
  `beside-does-not-edit-an-item`: handing in an outcome changes `beside` and no item hash. An outcome that a `beside` row names is used
  (no `unused` row); in a view the check is not made, a view holding fewer items. The reference module puts an outcome in `beside`.
- **C8 One plan replacing or taking in another.** New optional top-level keys `supersedes`, `incorporates`, `not_carried` (17.3 Rows,
  17.5): a document revises one earlier document or supersedes one, never both, and incorporates any number. A superseding document has
  `revised_from` null, `changes` `[]` and a `not_carried` row `{item, text, why, by?}` for every current item of the old one that nothing
  rests on (`why`: `no-longer-serves-a-goal`, `done-by-record`, `replaced`, `superseded-by-decision`, `not-re-derived`); its second line says
  `Supersedes <name>.` and "What changed" has `### Not carried from <name>`. An item taken in rests on the incorporated document and carries a
  `shown` row `From`. The checker verifies `not_carried` against the superseded document among the inputs. Cautious readings: a legend item
  of the old document needs no row (17.12.32); `by` is needed for `replaced`, `done-by-record`, `superseded-by-decision`. The kit rule
  `supersede-lists-what-it-left-out` runs where `describe` has `phase.supersede`; the reference module offers `--supersede` and ships a
  third document made with it.
- **C2 Citable rows of a record.** The registry lists, per record schema, its citable lists: `citable = [{schema, list, id}]`. For
  `eval-ledger/1`: `row` and `objective`, each with the key `row`. The citable ID of a row is `<row>#<key>` when it has a `key` (a
  correction reuses a `row` with a new `key`), else `<row>`. `inputs.row_ids` and the checker read the registry; a `ledger-row` cause and a
  `rests_on` row may name any of them.
- **C3 IDs on outcomes and issues; more than one cause.** `phase-outcome/1` and `phase-issue/1` gain an optional `id` (a plain token);
  without one the record is cited by hash alone. A `changes` or `proposed` row keeps one `cause` and may carry `also`, a list of further
  causes of the same shape; both checkers verify every one. An issue's lesson ID (17.12.9) stays `iss-...` with or without an `id`.
- **C4 Registry.** EVAL's unused kind `found` is dropped; Strat2Task's `s2t-record/1` and legend kind `word` are added (its four item kinds
  were already listed); an item with `legend: true` needs no registry entry for its kind; the kit passes `registry=` to every check,
  the reading of causes too (it used the packaged one); a native record folder of a library is a `folder` input when its records carry a
  listed `schema`.
- **C5 A gap is printed once.** Section 2 lists the gaps whose `for` is `person`, with what closes each (the row's text holds the gap's
  `text` and its `closes`; the checker holds that). Section 5 lists the others in its table and ends with one line
  `N gap(s) for a person are listed under "Needs a person".` when N is more than 0. The data is unchanged: `gaps` holds them all.
- **C6 A measure with no kind.** `kind` may be null; it is not read as `mop`. A module that needs it lists a gap worded `measure <id> does
  not say whether it measures performance or effectiveness`.
- **C7 The kit samples views.** Where `phase.view` lists more than two readers the kit checks the first and the last.
- **C9 No network library in the spine.** `phasedoc.py` read the machine's name through `socket`; it now uses `os.uname`. An AST test holds
  `phasedoc.py`, `records.py` and `inputs.py` free of network and process modules.
- **C10 Two disagreements the fuzz found.** A decision or proposal whose `id` is empty or no plain token is reported (`unused`,
  `fault: true`) and not used, on both sides. A document whose data block has an unknown top-level key or lacks a required one is a
  hard problem on both sides (a file: a problem; an input: unusable with `fault: true`); the required and the optional top-level keys are
  one table in 17.3.
- **C11 Anything else in the notes** (17.12.29 to 17.12.31): a record gone from a folder handed in again retires nothing (a gap; only a
  decision retires); an accept that applies nothing leaves the proposed row waiting; an outcome that a `beside` row names is used. Also
  from the notes and settled by C1, C2, C3, C4, C6: EVAL's `before` line (now `beside`), objectives not citable, no ID on an outcome, one
  cause only, `found`, a guessed measure kind; LEARN's one-view-per-token cost; Strat2Task's outcome beside its task, its folder and
  `word`.
- **C12 `concerns` on an item.** A list of `<token>:<id>` references or subject words, in the hash (sorted, only where present), printed as
  a `Concerns` column; never hidden in `detail`.
- **C13 `under` on an item.** The IDs of the items of the same document it sits under, in the hash (sorted, only where present); `group`
  stays the one rendering parent and is one of `under` when both are present and `group` is an item ID.
- **C14 A retired upstream item is a valid cause.** An `upstream-item` cause may name an item the input holds in state `retired`: that is how
  a retirement arrives. Both checkers accept it for a retirement or a proposal to retire, of an item that rests on it.
- **C15 Arguments that shape the document are recorded.** Optional top-level `arguments` (names without dashes; one-line texts, whole
  numbers, booleans or lists of those; never `case`, `made_at`, `out`, `json`, `context`), printed in section 8 as `Arguments: name: value;
  ...`; the cause `{kind: "argument", name}` for a change an argument alone caused. Replay needs the same arguments (17.6).
- **C16 Registry.** `goals` gains the item kind `goal`, `GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}`.

## Revision 4 of part 17, 2026-12-08

PLANS, GOALS, Strat2Task, EVAL and LEARN each adopted revision 3 and wrote down what they still had to work around (their `docs/notes.md`).
The designer changed the contract in response; this is revision 4 (`part17_revision: 4`). Each change is written into `docs/contract-17.md`
with its named keys and wording; the library (`hublib/phasedoc.py`, `inputs.py`) and the independent checker (`hublib/lint.py`, still standard
library only, changed from the contract text) both follow; `tests/test_rulings.py` holds one test for each (`D1` to `D13`);
`tests/test_two_checkers.py` keeps the two agreeing. What a library must change to follow is in `docs/adopting.md`.

- **D2 Registry.** EVAL's kind `before` is dropped (it was no longer made). `plans` gains the item kinds `step` (`STEP-[0-9]{4,}`),
  `collection` (`COL-[0-9]{4,}`) and `limit` (`LIM-[0-9]{4,}`) and the schema `plans-limits/1`, read from PLANS's own `describe`.
- **D3 Two reader bugs.** (a) A text file with no final line feed was an unusable document to the library (`inputs.read_file` handed the
  reader of documents the TEXT, which a one-line text made a file name) and text to the independent checker: it is plain text on both sides.
  (b) A one-line text with no final line feed is never taken for a file name, even when such a file exists: the reader is handed the bytes.
  Fuzz cases added (`tests/test_fuzz.py`).
- **D4 Size limits by kind.** A catalogue up to 16 MiB (real catalogues here are 300 to 400 KB), a phase document 4 MiB, a record 200,000
  bytes, the owner's text 1 MiB. One table in the contract (17.4); the library reads it from `phasedoc.SIZE_LIMITS`, the checker keeps
  `lint.SIZE_LIMITS`, and a test holds the two equal.
- **D6 `lane`: where an item is listed, without editing it.** An item may carry `lane`, a short heading (one line, at most 60 characters)
  under which it is listed within its group (for example `Already done by record`). It is not in the item hash and not a `changes` row,
  like `beside`. The renderer lists the items with no lane first, then each lane in the order of its first item under a line `*<lane>*`. An
  item grouped under another item takes its parent's lane and carries none (the cautious reading: a lane of its own would put a child away
  from its parent, which 17.3 forbids). A module that sets a lane from a handed-in record names that record in the item's `beside`. Both
  checkers verify the shape, that each lane is printed, and that each item is under its own lane and no other.
- **D7 `for` on an item.** The token of the module the item is addressed to (a lead for `plans`): a module token of the registry, never an
  alias. It is in the hash where present, so an item that has none keeps its revision 3 hash. A receiving module reads `for`, not a label.
- **D8 What an item rests on inside a folder.** A `rests_on` row may carry `member`, the hash of the record of the folder the item rests on;
  `input` stays the folder's hash. Given the inputs both checkers verify that `member` is a record of that folder and holds `id`. The item
  hash still holds the IDs only. A row repeated is the same `input`, `id` and `member`.
- **D11 Narrow tables.** At most four `shown` labels are columns of a table (the first four, in the order the module gives); the further
  `shown` rows and a recommendation's `because` (label `Why`; the `Why` column is gone) are printed on the line under the table, before the
  `beside` rows, as `<ID>: <label>: <text>; ...`. Both checkers hold: at most four label columns; each `shown` row is a cell of its row under
  its label's column or part of the line; the end of the line is `Why: ...` and the `beside` rows exactly. A table whose header is not
  `ID`, `What` is the module's own layout and is read leniently.
- **D12 Small clarifications.** A `concerns` entry is one token: `<token>:<id>` split at the FIRST colon (the ID may hold colons) or a
  subject word of letters, digits and hyphens (underscores, dots and `@` are no longer allowed in a word); a measure whose `kind` is null is
  no measure for a module that needs the kind, and that module says so in a gap; `under` names items of the same document only, and an item
  under an upstream item says so with `rests_on` and may use `group` as heading text.
- **D1 One named exception to "no module calls another" (the owner's ruling).** PLANS may ask PATH's route planner directly, because
  turning goals into a course of action needs to know where data lives and how it is reached. Bounds, exactly: the command comes only from
  the hub's argument or the private overlay, never from a document handed in; only plain type tokens are passed; no shell; a time limit and
  a size limit; what comes back is read as hostile data. Any further exception needs the owner's ruling. A module's `describe`
  `phase.asks` lists the sibling it may ask (an object keyed by tokens, or a list; the cautious reading of the designer's "lists the
  sibling"); `describe.phase_problems`, which the kit's rule `describe-says-17-7` calls, fails a module that lists any sibling other than
  PLANS listing `path`, and one that lists a sibling `phase.siblings` does not.
- **D5 An outcome never changes the item it names; it may cause a change to another.** Handing in an outcome for item X leaves X's hash
  and state as they were and gives X no `changes` row; it MAY be the cause (kind `outcome`) of a change to a different item (a step a cap
  deferred becomes planned because a done step freed a slot). The kit rules `outcome-never-edits-an-item` and
  `beside-does-not-edit-an-item` check only the named item (the first item of the first document). The reference module has a mode
  `--with frees-next` that does this, and lists a note apart under the lane `Already done by record` (D6), naming the record in `beside`.
- **D9 Answers are inputs either way, so a replay is exact.** An answer obtained by asking is recorded exactly as one handed in: a
  `built_from` row of kind `answer` named `answer-<asked id>.json` with the canonical-JSON hash, the same `answers` and `beside` rows. With
  `--out` the module also saves each obtained answer beside the document as `<document name without .md>.answer-<asked id>.json` (never
  over one that exists); those files handed in again, under any name, with no command named, give the same bytes (an answer is matched to
  its question by its content). The old rule (the question's ID as the row's name) is gone. Both checkers accept a row of kind `answer`
  that matches an input by hash whatever the file was called, or that is named `answer-<asked id>.json` with an `answers` row, and a `beside`
  row that names such an answer's hash. New kit rule `a-saved-answer-replays-exactly`, run where `describe` lists `phase.asks`; the kit is
  told how to make the module ask by `run(..., ask=[...])` (without it the rule says it was not run). The reference module asks nothing; its
  mode `--with asking` stands in for a sibling with `--ask FILE`, has four broken variants, and is rejected by the kit's describe rule
  (only PLANS may ask, and only PATH).
- **D10 What was not taken in.** New optional top-level key `not_taken_in`, rows `{from, item, text, why}` (`why`: `serves-no-goal`,
  `done-by-record`, `no-longer-in-the-catalogue`, `replaced`, `not-re-derived`), required (possibly `[]`) exactly when `incorporates` is
  not empty. Given the incorporated document, both checkers verify it is exactly its current items (a legend item needs none, as for
  `not_carried`) that no item of the new document rests on, each with its old text. Rendered in "What changed" under
  `### Not taken in from <name>` for each incorporated document (a line says when everything was taken in). A document may incorporate a plan
  NEWER or OLDER than `revised_from`: an incorporated document is never `revised_from` (the newest the document does not incorporate is),
  is listed in `built_from` and is not `unused`. `Loaded.documents_of(token, exclude=...)` lets a module do the same.
- **D13 The rest of the five libraries' notes** (17.12.36 to 17.12.39, the cautious way): a `beside` row always names an input, so a line
  "nothing was handed in for this row" is no `beside` row (EVAL); the answer record is a `library-answer/1` wrapper and decimals are
  written as text (PLANS); `under` lists every ancestor of this document and `group` is the nearest (GOALS, Strat2Task); the option that
  supersedes takes no value in `describe`, a module may also accept a value (PLANS). Not contract defects, left to the libraries:
  PLANS's rejected steps that return under a new ID, its unbuilt limits from owner text, EVAL's repeated `For` label, LEARN's and EVAL's
  beside lines costing screen lines (two screens is a note, 17.12.18), LEARN's `Scored` rows naming a new ledger by hash (the item is its
  hash; `beside` is outside it).

## Revision 4.1 of part 17, 2026-12-08

Five small fixes found by the PLANS and LEARN modules. `part17_revision` stays 4; `hub describe --json` adds `part17_patch: 1`. Each is
written into `docs/contract-17.md` (17.3) and has a test.

- **E1 The two checkers agreed on D9 in the text and disagreed in the code.** `phasedoc.check` rejected a `beside` row that names an answer
  the module obtained by asking (a `built_from` row of kind `answer`, named `answer-<asked id>.json`); the independent checker accepted it,
  as D9 says. The independent checker was right: `phasedoc.check` now accepts it, and the agreement test holds the case.
- **E2 The kit reports the length and never fails it.** The kit rule `document-passes-check` counted "more than two screens" as a failure;
  it is a note (R12). The rule passes a longer document and says how many screens it takes.
- **E3 A `group` heading may be up to 160 characters** (it was 60, which forced a module to cut a goal's text with "..."). The renderer prints
  it whole. A `lane` heading keeps its 60.
- **E4 The line under a table is under that table.** The line `<ID>: <label>: <text>; ...` (further `shown` rows, `Why`, `beside` rows) was
  printed once at the end of a group, so the line of a row of the first table could follow a later lane's table. Each table's lines now
  follow that table; the checker looks for the line between the row and the next heading, lane or table.
- **E5 A proposed child is listed once.** An item in state `proposed` whose `group` is another item's ID is printed under "Needs a person"
  and, under its parent, only as the last part of the parent's line, `Proposals: <ID>, <ID>`, not as a table row of its own (the LEARN module
  printed each proposal twice). A proposed item that is itself a parent, or whose parent is such a child, stays a row. The checkers read the
  text without a row, a text cell, a `Concerns` cell or `shown` cells for such a child.


## Revision 5 of part 17, 2026-12-08

One invented story was walked through the five real libraries (`tests/loop/REPORT.md`) and the loop did not close. This revision settles the
contract side of every misfit it lists. `part17_revision` is 5 and `part17_patch` is 0 again. Each ruling is written into `docs/contract-17.md`
exactly, followed by `hublib/phasedoc.py`, the independent checker `hublib/lint.py` (written from the contract text, no import of the library) and
the kit, and has a test in `tests/test_rulings.py`. The numbers E1 to E10 are the designer's; they are never the E1 to E5 of 4.1 (written
"revision 5, E1" in the contract).

- **E1 A lesson reaches the module it is for (misfit 1, the heart of the loop).** (a) An item of a handed-in document that carries `for` = this
  module's token (or an alias) is read by this module whatever its state (`proposed` or `current`; a `retired` one is read as withdrawn). (b) The
  receiving module turns each into its own `proposed` row caused by `{kind: "lesson", input: <that document's hash>, id: <the item's id>}`; it applies
  nothing by itself. (c) A `phase-decision/1` whose `about` names the upstream lesson item (the lesson's library, the item's ID and its hash) is a
  decision on the module's own row caused by it: accept applies what the row proposes as far as the module knows how (else the row stays and says
  `accepted, and this module does not know how to apply it: a person edits the input`), reject removes the row, and it is not proposed again while the
  lesson's hash is unchanged. (d) Only a `person:` decision counts; a model's or a persona's is `read` as `counts-for-nothing` and the row stays. (e)
  Every module lists in `read` what it did with each lesson addressed to it (`proposed`, `applied`, `rejected`, `nothing-to-change`, `stale`,
  `counts-for-nothing`); a LEARN document that holds nothing for it gets ONE row, `none-for-this-module` (misfit 9). Kit rules
  `a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it` and `a-models-decision-about-a-lesson-counts-for-nothing`. Cautious readings
  (17.12.40): the `id` of the `none-for-this-module` row is the document's name; a change that a decision applied has the decision as its cause and the
  lesson in `also`, and needs a person's decision (accept or reject) about the lesson item; a withdrawn lesson proposes nothing.
- **E2 An outcome can be written against some kinds only (misfit 3).** The registry gives each item kind `acts` (`[module.acts]`): true for a plan
  `step`, a `collection`, a Strat2Task `task`, a hand-written work item (a PLANS `item`, a DETECT `request`, a PUBLISH `product`, an ASQ `assignment`,
  a HUNT `plan`, a CLEAR `response` and `action`, a HARDEN `measure`, the ASSESS checks, a DISSECT `plan`, a PATH `pivot` and `playbook`); false for
  everything else (limits, goals, lines, authorities, objectives, effects, strategies, leads, looks, proposals, legend kinds, EVAL's kinds, the
  records and definitions of LOADOUT, GOALS and the like). `describe` `phase.kinds` is a list of `{kind, acts}`; `hub registry` prints it. The kinds
  of the modules that are not phase modules yet (HUNT, CLEAR, HARDEN, ASSESS, ASQ, LOADOUT, DETECT, PUBLISH, DISSECT, PATH) are the cautious guess and
  are the owner's to correct; no code reads them but `hub missing` and the outcome form.
- **E3 The hash in a record about an item is the item's (misfit 2).** 17.9 and the registry's `citable` notes for `eval-ledger/1` say it: THAT item in
  THAT document, never the hash of a row another document made about it; a ledger row may also carry `row` and `row_sha256` for the guide row.
- **E4 A folder is its whole tree (misfit 4).** Recursive, depth 4, at most 1000 members, links not followed; members named by the relative path with
  `/`; the hash is that of the sorted list of `[relative name, hash]`. `inputs.py` and the checker follow. An `unused` row names a member by its relative
  path; every other name (`revised_from`, a cause) is the file's own.
- **E5 Rows that say the same thing are one row (misfit 8, and the 15 rows of LEARN's "Needs a person").** (a) An `unused` row may stand for several
  inputs: `{name, why, fault, count, names}` with the first five names. (b) A gap may carry `items`, the IDs it is about; its row in `for_a_person` carries the
  same; the text prints them after it (`...: M-01, M-02, M-03`).
- **E6 What "done" means for planning (misfit 7).** `done` and `done-differently`: the work is done (the second with a difference a reader must see);
  `not-applicable`: no work is owed; `partly` and `not-done`: work remains. A module that plans what remains does not plan the first three again,
  each under its own lane (`Already done by record`, `Not applicable by record`), with the record beside it. The reference module does so.
- **E7 A carried item is not "not carried" (misfit 6).** An item of the superseded document that appears again under the same ID is carried, whether or
  not its hash changed, and is not in `not_carried`; both checkers enforce it.
- **E8 Catalogues are inputs everywhere (misfit 10).** Every module accepts a catalogue snapshot as a positional input; `--catalogue FILE` is an
  optional older spelling; `<command> phase --help` prints usage and exits 0. Kit rules `a-catalogue-is-an-input` and `phase-help-works`.
- **E9 The forms fill themselves in.** `outcome new DOCUMENT ITEM` and `issue new` write `item`, `document` and a ready `id` (`out-` or `iss-` and the
  first 8 hex digits of the SHA-256 of the canonical JSON of `[library, item id, item hash]`); an item of a kind with `acts: false` gets a first
  comment line. New read-only `hub missing DOCUMENT [RECORD ...]`: the `current` items of a kind with `acts: true` that no handed-in outcome names, one
  per line, exit 0 when none, 3 when some.
- **E10 The rest of the report, the cautious way (17.12.43, 17.12.44).** Misfit 5 (PLANS, EVAL and LEARN do not follow 4.1) is the libraries'. What
  was a hub matter and settled: a document of this module for another case is a note in both checkers unless a gap for `hub` says so ("a wrong
  earlier document is not flagged"); `hub missing` never lists a legend item or a kind the registry gives no flag ("nothing tells the person which
  steps still have no outcome"); the ready `id` and the filled `document` of the forms ("the outcome form carries a hint and a `# id` line to
  uncomment"). Left to the libraries or to slice 2 (the loop runner): `--period` only in GOALS (a module's own argument, C15), the confirmation of a
  strategy at a terminal (Strat2Task), giving `--case`, `--made-at` and `--out` each time, a first page for the case.

The independent checker follows from the contract text: `lint.py` reads the new keys, the new effects, the whole-tree folder, the lessons of a
document, the carried item and the several-inputs row from 17.3, 17.4, 17.5 and 17.8 alone.

## Revision 5.1 of part 17, 2026-12-08

`part17_revision` stays 5; `hub describe --json` says `part17_patch: 1`. One correction to E4. "Every readable record under it" read a library's native store
as empty (Strat2Task's strategy folder holds `chain/*.toml` with a schema the registry does not list, and `roles.toml` and `confirm.toml` with none). A folder
input is now EVERY REGULAR FILE under it (depth 4, at most 1000, links not followed, named by the relative path with `/`). A file's hash is its canonical-JSON hash
where it is a family record or document, else the SHA-256 of its bytes; the folder's is that of the sorted `[relative name, file hash]`; `members` counts all
the files. A file that is not a family record is no fault and no `unused` row; only a file that could not be read at all, and a cut at a limit, are faults.
`rests_on.member` may name any file's hash. Names that start with `.` and `__pycache__` folders are skipped and not counted. Both checkers follow.

## Revision 5.2 of part 17, 2026-12-08

`part17_revision` stays 5; `hub describe --json` says `part17_patch: 2`. Made after the five libraries adopted 5.1 and the loop walk was run again through them
(`tests/loop/REPORT.md`, section (g)). Seven items, H1 to H7. A length or a screen count is only ever reported.

- **H1. An item addressed to a module asks for a change or for attention.** Found by PLANS: under E1 every item `for` a module became a row awaiting a decision, so
  LEARN's leads and "where to look" pointers became ten "Take or leave" rows. An item with `for` may carry `asks`, `change` or `attention` (in the item hash, only
  where present). Only `asks: change` becomes the receiving module's own `proposed` row. `asks: attention` is read once, in `read`, with the new effect `noted`
  (the row carries `from`, the sending library, and `text`), and shown in one place: a list `### For your attention` at the end of "Needs a person", one line
  each (`<module> <ID>: <text>`), derived into `for_a_person` as rows of the kind `attention`. An item with `for` and no `asks` is read as `attention` (nothing
  is put up for a decision that was not marked as a change) with one assumption saying so. Both checkers refuse a `proposed` or `changes` row caused by an
  attention lesson, a read row of the wrong effect, and an item with `asks` and no `for`. The kit gains `an-item-for-attention-is-not-a-decision`; its lesson
  document marks its proposal `asks: change` and adds one lead that asks for attention. 17.3 Rows, 17.4 E1 (f).
- **H2. The kit's lesson rules do not apply to the module that writes the lessons.** The three lesson rules hand the module a document of library `learn`; for the module
  whose own token (or alias) is `learn` they are reported `not run: this module writes the lessons`. A module may say `phase.lessons: "none"` in `describe` when no
  item kind of its own can be changed by a lesson (EVAL): the rules then check only that the lesson is read and listed (`noted`, or `proposed` and waiting).
- **H3. A proposed child has no table row, and the kit knows.** `legend-after-the-work` accepts a proposed child (state `proposed`, `group` the ID of another item) that
  is on its parent's line instead of a table row. The parent's line prints each proposed child as `<ID>: <its text>` (cut at 200 characters with a counted note),
  not the bare ID. Both checkers follow.
- **H4. `rests_on.member` may name any file and the checker does not look inside one it cannot read.** The check "the member holds the item" applies only where the
  member is a family record or a phase document whose schema the registry lists; for any other file the checker verifies that the folder holds a file with that hash,
  and says so in one note for the document. The same for a cause that names such a file. Both checkers follow.
- **H5. A catalogue with no hash.** A `library-catalogue/1` snapshot with a wrong `content_sha256` is a fault (unchanged); one with none is read, with the note
  `the catalogue carries no hash of its own`, and is no fault. Stated in 17.4; no code in HUB reads a catalogue's hash.
- **H6. Scoring rows, one for each piece of work.** When the documents handed to a module that lays out scoring include items with `acts: true` from more than one module,
  the hub says which module's items are the work (EVAL's `--rows-from TOKEN`); without it the module makes rows from every document and says so in an assumption that
  names the modules and warns that work may be counted twice. Measures always come from every document. 17.9; the walk calls EVAL with `--rows-from plans`.
- **H7. The rest, the cautious way (17.12.45 to 17.12.50).** The libraries' notes name five more things in the contract, none of which asks for code: rows of an earlier
  guide that are no longer work are kept (no cause says "not work"); an item's `detail` may hold the hash of the item it stands for; an item made from a lesson rests on
  the decision, never on the lesson (LEARN's lesson is always `proposed`); a proposed child's `shown` rows are data only; a heading over 160 is the module's to cut; an
  ID read from its shape is a guess and says so.

## Revision 6 of part 17, 2026-12-09

`part17_revision` is 6 and `part17_patch` is 0. The designer's approved design (`docs/slice-2.md`, section 6, build 3 with its ride-alongs), written as `docs/revision-6.md` and folded
into `docs/contract-17.md`. Delegated decisions: a decision counts when a person made it, or when its maker was allowed to by a list of authorized actions at the level in force.
HUB is handed the list and the level and computes neither.

- **The rule, once.** `records.counts(decision, about_item, inputs)` in the spine, returning (yes or no, reason, entry or none), by the nine steps of `docs/revision-6.md` section 4. Every module and
  both checkers use it; `hublib/lint.py` implements it again by its own code (no `hublib` import), and `tests/test_two_checkers.py` holds a table of cases both answer alike. The old one-argument call
  answers as steps 1 and 2. A person's decision always counts, whatever the list says. A list no person issued counts for nothing. A restraint with `never` overrides every action; one with
  `only_within` is read as a restraint that applies and shown as advisory. An unusable entry never allows anything.
- **Three records.** `hub-actions/1`, `hub-level/1` and `phase-notice/1`, in the registry under `hub` (the list is citable: `action`, id key `id`). Three optional keys of `phase-decision/1`: `origin`,
  `as_role`, `under` (`under` is whole-or-nothing; a model's decision without it counts for nothing and is not a form fault, so the older kit rule keeps passing, with the words "with no list handed in").
- **The document.** A `read` row for a decision that counts under an entry carries `under {entry, level}`; the change it causes names the list and the entry in `also` (`{kind: record, input: the list's
  hash, id: the entry's id}`). `describe` says `phase.decisions: "delegable"`. Rows about the same item are named beside each other and ONE gap asks a person; no module chooses.
- **The kit.** Six rules, each run against the reference module with a broken variant that the kit must catch: the delegate counts at the level in force; below the level counts for nothing; a restraint
  overrides; a list no person issued counts for nothing; a person's decision counts whatever the list says; rows about the same item are named beside each other.
- **The hub.** `hub case add CASE authority`; the hand-in rules `authority:actions` and `authority:level`; `hub decide check` (exit 0 counts, 1 not) and `hub decide who`; `hub decision new --under
  --entry --level-from`; a notice into `records/notices/` at once for `tell = "now"`; `decided under delegation` on the status page; owed decisions split into those a delegate may decide (they do not stop
  `hub loop run`) and the owner's (they do); waiting rows grouped by item; the version check at 6.
- **Chosen where the spec was silent** (each is also in the hand-back of the build): the plain `hub decision new` form is unchanged word for word so the committed revision 5.2 walk stays byte-equal;
  the item a lesson decision concerns (its `about_kind`) is read from the document's own `changes` row for the decision, then the `proposed` row for the lesson, then the lesson's `concerns` entry
  `<token>:<id>`; `hub decide who` reads an entry that names a kind or a change as fitting where the receiving document does not yet hold the row, and says so (`assumed`); a decision that names a
  lesson clears the owed row that came from it only when it counts; a test-only environment value, `HUB_TEST_ONLY_EXPECT_PART17=5.2`, lets the hub's own tests hold modules to 5.2 while the five libraries
  are still there (no command line option reaches it, and it says so on standard error).
- **The walk.** Written for both revisions behind one switch (`tests/loop/run_loop.py`: `revision_6()`); it runs the revision 5.2 walk while any of the five libraries reports revision 5, and the revision 6
  walk, with the expected folder made again, when all five report 6.

## Revision 6 patch 1, 2026-12-09

`part17_revision` stays 6; `hub describe --json` says `part17_patch: 1`. The designer's rulings on what the five libraries found when they adopted revision 6 (`docs/revision-6.md`, section 10, P1 to P9), built as written.

- **P1** the item a decision concerns is the existing item the lesson names in `concerns` (every one must fit; a restraint applies if any does); else the item of the row the lesson became; none: an entry that gives an `about_kind` does not fit. `counts` takes `about_item.kinds`. **P2** a lesson about an existing item names it in `concerns`. **P3** `Also about this item` rows are `{label, id, text}`, no `input`, and name rows of this document; both checkers check the id; made afresh, never carried. **P4** the gap only while a row still waits. **P5** the reason `counts` gave, word for word, in `unused`; both checkers compare. **P6** a decision not well formed is `unused` with `fault: true` and has no `read` row. **P7** a decision whose lesson is not handed in is read as before. **P8** kit: a list or level under `unused` fails; the same-item rule uses a lesson that becomes a new item and names an existing one; delegation rules say `not run: <why>` for `phase.lessons: "none"`. **P9** the plain decision form offers the `origin` words.
- **Chosen where the text was silent:** "of the earlier document it carries from" is read as any document of the module's own token among the inputs. The `Also about this item` rows sit on the concerned item and name every row (so each row is named by the others). A row id is a `proposed` row's ID or the item a `changes` row is about. The independent checker compares the reason only where it holds plain tokens (it will not repeat a hostile word). P4 and the P2 kit check for LEARN are not checked by code in HUB: P4 only by the reference module; P2 is for LEARN's builder (the kit holds no LEARN rule).
- **The test switch.** `HUB_TEST_ONLY_EXPECT_PART17` is gone: nothing needs it. The walk (`tests/loop/run_loop.py`) compares revision AND patch and is skipped, with the libraries behind named, until all five report this hub's.
- **Patch 1 corrected the same day (still 6.1, no new patch number).** `docs/revision-6.md` ("Patch 1, corrected the same day") narrows P4 (rows applied in an earlier document and only carried are not named; known limit stated) and says where the rows sit (on the concerned item, naming every such row; a module may also put them on each row). The patch's own text is put right before it is published, so the contract, adopting section 12, the kit's rule text and the reference module say the same; `phasedoc.py` and `records.py` are untouched. Also: the independent checker's `_known_items` tested the leaf kind `document` where its leaves say `phase-document`, so a supersede's earlier items were never read; fixed, with the case in the two-checkers table. Also, with the owner's say-so, the spine's rendering was put right before the patch is published (`phasedoc.py` only; both checkers; still 6.1): an `Also about this item` row is printed `Also about this item: <ID>: <text>` (the ID of the row it names, which the page did not show), and a gap's row of section 2 reads as two sentences (`<text>. To close it: ...`: a stop is added where the gap's text has none).

## Revision 6 patch 2, 2026-12-09

`part17_revision` stays 6; `hub describe --json` says `part17_patch: 2`. Two rulings from the walks (`docs/revision-6.md`, section 11), built as written. A spine change (`phasedoc.py`, `contract-17.md`); `records.py`, `inputs.py`, `registry.py` are untouched.

- **Q1** the checker never blanks part of the document's own time. `phasedoc.blank_set_aside` (and the independent checker's own code in `lint._text_leaks`) cuts the text at each occurrence of `made_at`, in either spelling, blanks the set-aside strings in the pieces only, and joins them again. A `beside` text `1`, `2`, `10` or `0` is legal; a stray clock time elsewhere is still found; a `beside` text that holds a clock time is still set aside. Only the scan for paths, clock times and names uses it; the hash scan above section 8 blanks as before.
- **Q2** the same-item gap reads `these concern <ID> and may not all be wanted` and its `closes` is `decide which of them is wanted; deciding one does not decide the other`. The kit (rule text and check) and the reference module say so; the status page already did.
- **Chosen:** the kit's check takes `<ID>` to be the ID of the existing item it handed the lessons about (the item in the document); the `<token>:<ID>` form for an item not in the document is in the contract but the kit does not exercise it. The walk (`tests/loop/run_loop.py`) is skipped until the five libraries report 6.2; `tests/loop/expected` is not regenerated here.

## The revision 6 walk against the real libraries, 2026-12-09

The five libraries reached revision 6 patch 1 and the walk lifted by itself; `tests/loop/expected/` was made again from it. What the walk found in HUB, repaired: (1) `authority.verdict` read a decision about a LEARN lesson against LEARN's own document, so on the status page and in `hub loop next` a delegate's decision counted for nothing (the lesson is read by the module it is addressed to; where that document is not in the case yet, by the lesson's own library and `Change` row); (2) a decision that counts for nothing no longer takes a row off the owed list (a restrained delegate's decision on a proposal leaves it owed to the owner); (3) the shipped loop hands the case's list and level (`authority:actions`, `authority:level`) to the second Strat2Task and the PLANS steps. The walk's story: a delegate's decision that counts (ACT-01), one below the level (ACT-02), one a `never` restraint stops (ACT-03, RST-01 on change `other`), a model's under no entry, the owner's.

## The orient check, as built (2026-12-09)

Choices the spec (`docs/orient.md`) left open, each one line:

- The record of a finding told is a `phase-notice/1` with `kind = "orient-finding"` and no `decision`/`under`: the spine's notice is a decision's and cannot be changed here; `hub record check` routes it to `hublib/orient.py`.
- `hub loop next` changes nothing (slice 2) and has no time: it names an owed finding from the newest orient record and says when records came back since. `hub loop run` writes the record, with the time it was given for the next step.
- Records "came back" when a folder of `records/outcomes`, `records/issues` or `records/progress` differs from what the newest orient record read.
- The plan a record is judged against is the newest plan made not later than the record; the goal against the newest GOALS document made not later than the record. An item a later plan lists in `not_carried` as `done-by-record` is accounted for.
- `a-limit-was-crossed` reads `wait:A>B` and `exclude:REF` limits, and `cap` where a `plans-limits/1` record with `max_steps_per_goal` is among the inputs; every other limit (`have:`, `rank:`, `order`, `owner:`, `lesson:` and the rest) is advisory, checked by nothing.
- A finding's identity is the rule, the item and the record it rests on, so an answer stays an answer until that record changes. A rejected finding stays owed.
- A `Rank` row that does not start with a whole number of 1 or more is read as not stated, with a note.

## Review fixes, 2026-12-12

- **Owner-only means not owned by the hub's account (part 19, round 4).** `proving.can_write` is true where the account can write, owns the file or a folder above it, or is uid 0. `contract-17` is untouched; the ruling is in `docs/part-19.md`, section 10.
- **Every child process runs in its own session and group** (`runner.run_limited`). At the time limit, past the output limit, or when the child has exited but a descendant still holds the pipe at the limit, the group is killed; the call returns within about the limit plus a second. A process that leaves the group is neither stopped nor waited for (`docs/executor.md`).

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

The contract's version line is "part 17, revision 2"; `hub describe --json` prints it as `part17_revision`.

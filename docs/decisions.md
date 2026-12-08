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

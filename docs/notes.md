# Notes

## Points settled while building

Part 17 was new. The first text was silent or contradicted itself in places; the library's author and the independent checker's author each
wrote down what they had to settle (41 points and 28 points). On 2026-12-08 the designer ruled on the main ones and the reconciler settled
the rest (`docs/decisions.md`, "Rulings on part 17, 2026-12-08"); the contract (`docs/contract-17.md`) now names every shape. This is the
one table. `B` is a point of the library's author, `C` a point of the checker's; some were the same point and share a row. "R" is a ruling,
"17.12.n" a numbered clarification in the contract. The last column says who had to change: the library (`hublib/phasedoc.py`,
`inputs.py`, `records.py`, the reference module), the checker (`hublib/lint.py`), both, or neither (already agreed).

| Point | What was open | Settled by | Had to change |
|---|---|---|---|
| B1, C2 | the text is rendered from the data; how to know it was changed by hand without a shared renderer | R2: `text_sha256`; a mismatch is a note, an `unused` fault row for the next reader; a missing `text_sha256` is a checker problem | both |
| B2 | the headline has no heading; where `library`, `version`, `case`, `made_at` are shown | R14: first line `# <headline>`, the module line, exact heading lines | both |
| B3, C1, C21 | what a row of `for_a_person` is | R1 row `{kind, id, text}`; 17.3 "section 2 is derived": gaps for a person, every `proposed` row, every stale decision | both |
| B4, C1 | the keys of `unused`, `read`, `proposed`, gaps, assumptions, answers, `built_from`, causes | R1 "Rows"; the library renamed `stands_in_for` to `stands_for`, `ref` to `id`, `done`/`changed` to `effect`, `earlier` to `role`, answers `{asked, input}`; the checker renamed `line`, `ref`, `because`, `sha256` and the kind words | both |
| B5, C3 | cause kinds, and what a cause names when records have no ID | R1 cause kinds (`proposal`, `answer` added), R7 (proposals and decisions carry an `id`), 17.12.9 (lesson IDs) | both |
| B6, C5, C7 | the `changes` row; `removed`; whether retired items stay; proposed items against "every difference is a row" | R4: items are never dropped (a missing one is a problem), `changes` is exact, a `proposed` new item is a `proposed` row with `item` null; the `fields` key and `removed` are gone | both |
| B7, C4 | what an item's hash covers | R3: eight keys, sorted IDs, not state; worked example in 17.3 | both |
| B8, C16 | the ID of an owner's line; free text against 17.5's "a line of the owner's file" as a cause | R13: `ln-` and 12 hex of the folded text; a line becomes an item only through a taken proposal (cause `proposal`); `owner-line` is the cause of a retirement only | both |
| B9 | an owner-derived item's ID | R13: the proposal's `becomes.id`, else the item already resting on the line, else the next free number | neither (the library already did it) |
| B10 | the name of the data hash | 17.3: `sha256`, and it covers `text_sha256` | neither |
| B11 | grouping of items | R9: `group`; the order and layout rules in 17.3 | both (the library renders groups, the checker checks them) |
| B12, C15 | a lesson that changes nothing | a `read` row with effect `nothing-to-change`, one line in section 8; 17.12.9 | library |
| B13, C22 | "two screens" | R12: 40 lines of at most 120; 80 for sections 1 to 5; longer is a note | the checker (it was a problem) |
| B14 | texts of one line, cut at 400 | 17.12.1: also NFKC, no control or format character; the checker took the same | checker |
| B15 | hashes in the text | 17.3, 17.8: only the data block and section 8; the library now checks it too | library |
| B16, C10 | what an input is hashed as | R5 | checker |
| B17, C10 | folders: depth, count, stray files | R5, 17.4: one level, at most 1000, `[name, hash]`, a member's hash may be named | checker |
| B18 | an input with no hash | 17.4: no `built_from` row, an `unused` row; `unusable` is a row kind with the bytes' hash | checker |
| B19 | recognising a record | 17.12.6: by suffix | checker |
| B20 | what makes exit 3 | R6: `unused` rows with `fault: true` and nothing else; wording of 17.2 and 17.4 fixed | library (docs), checker (it checks the rows) |
| B21 | a hand-edited input document | 17.4: data edited is `unusable`; text edited is used and is a fault row | checker |
| B22 | several earlier documents | 17.4: newest by `made_at`, ties by hash, aliases the same module, folders count; the rest `earlier` | checker |
| B23 | duplicates and order | 17.4: one input; a fixed order | checker |
| B24, C3 | the proposal record | R7: `id`; `source.file` (the library's name, not `name`); `becomes.id` optional | both |
| B25, C8 | "handed in again" | R13: the same `name`; a renamed file is a new input | checker |
| B26, C6 | a decision against a changed item | R7: `about {library, item, item_sha256, proposal?}`, applies only while it matches, else `read` effect `stale` and a row in section 2 | both |
| B27, C19 | principals | 17.4 "the principal": a pattern; a bare name is a problem in a new record | checker |
| B28, C18 | outcome values and evidence | 17.12.13: whole number or text; a hash or `name:place`; a record has exactly its keys | checker |
| B29 | a model's `taken_by` | counts for nothing, the item stays `proposed` | neither |
| B30, C11, C12 | what must not appear; a time that was handed in | R8: `carried: true`; the names of inputs are exempt; 17.12.12 defines path, clock time and name | both |
| B31 | problems against notes | 17.8, 17.12.19: a hand-edited text turns every text finding into a note | both |
| B32, C9 | rests on an input that is not handed in again | 17.12.15: allowed only as the same row of the same item of `revised_from` | checker |
| B33, C14, C27 | the library token and `for` | 17.12.2: the registry's token, never an alias; `for` is `person`, `hub` or a module token | checker |
| B34 | what `--out` prints | 17.2: the file's name, never a path; `--json` the data block | neither |
| B35 | `--made-at` | 17.2: a real UTC time, else exit 2 | neither |
| B36 | command names in the registry | unchanged (read from each library's `pyproject.toml`) | neither |
| B37 | `notes` in the registry | unchanged: status `reference` | neither |
| B38, C13 | item kinds and ID shapes in the registry | R10: the registry holds them; the checker reads it as data with `--registry FILE` and says so when it has none | checker |
| B39 | `describe` for a phase module | 17.7: a `phase` key | neither |
| B40 | `--context` | accepted and ignored in slice 1 | neither |
| B41 | the danger screen | guards `hub show` only; never changes a document | neither |
| C17 | outcome words in an item | 17.12.17: `detail` holds none; no `done looks like` text outside EVAL | library (the checker already did) |
| C20 | an issue's `phase` | 17.12.13: a module token of the registry | checker |
| C23 | bounds | 17.12.4: 4,000,000 bytes, record 200,000, depth 24, no floats, no key twice; a byte-order mark is a problem | checker |
| C24 | empty sections | 17.12.3: every heading is always printed | checker |
| C25 | fences | 17.12.3: three backticks at the first character; the last labelled block is the data and the last block | checker |
| C26 | "shown, never relied on" for proposed items | 17.12.14 and 17.3 | both |
| C28 | an unused row for a part of an input | there is no key for a part: `why` says it; the whole input is named | checker |

## Where the two authors disagreed and no ruling covered it

The reconciler chose the following. Each is written in the contract.

| Point | Library's reading | Checker's reading | Chosen, and why |
|---|---|---|---|
| the proposal's source key | `file` | `name` | `file`: it is in the printed forms and the examples; the checker conforms |
| a rejection by a person | retires the item | changes nothing | the library's: 17.4 says "or a decision retires it"; the person's word is the cause |
| the clock time `hh:mm` | not a clock time | one | the library's: a hard problem on `12:30` would refuse ordinary content; `hh:mm:ss` and ISO times are |
| an absolute path | any `/a/b` shape | a list of known roots | the library's, with UNC and `file://` from the checker: the cautious reading, now that a `carried` row is exempt |
| an unknown key in a row or a record | ignored | a note | a problem: the shapes are named exactly, sixteen libraries will copy them |
| `case` as a number | a problem | a note | a problem: the key is a text or null |
| the headline | one line | up to two | one line: every text is one line |
| an outcome's `document` | optional hint | required | optional: the contract calls it a hint |
| a folder | one level | recursive | one level (R5) |
| record size and depth | 200,000 bytes, 24 | 1 MiB, 40 | the smaller bounds: the more cautious |
| the cause of a proposed row | not checked against the inputs | a note | a hard problem unless the row is carried unchanged from `revised_from` |
| a text with a hand edit | a note | a problem | a note (R2); the checker's text findings are then notes too |

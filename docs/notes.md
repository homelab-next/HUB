# Notes

## Points settled while building

Part 17 is new. Each point below is a place where it was silent, contradicted itself, or could not be built as written; the simplest cautious
reading was built. They go back to the designer. Numbers are for reference only.

### The document and its data

1. **`render(data)` is the whole file.** The text of sections 1 to 8 and the block (section 9) both come from the data; `make` fills the hashes and
   calls `render`. So "the text is what the data renders to" compares the whole file, and a reformatted block is a hand-edited text (a note).
2. **The headline is section 1 and the title.** 17.3 gives it no heading. It is printed as the first line, `# <headline>`, with one more line under it
   saying `Module <library> <version>; case <case>; made <made_at>.`, because those keys have no other home in the text.
3. **Section 2 is a rendering, and so is `for_a_person`.** The contract's data keys do not say what a row of `for_a_person` is. A row is
   `{kind, ref, text}`: `gap` (ref a gap ID), `proposal` (ref an item whose state is `proposed`, i.e. a model's proposal nobody took) or `decision`
   (ref a `proposed` row). It is derived by `prepare` unless the module gives it.
4. **Row shapes the contract leaves open.** `unused`: `{name, why, earlier?, fault?}`. `read`: `{kind, input, id, done, changed}`. `proposed`:
   `{id, item, text, cause}`. A gap may carry `question` (the ID of an unanswered question). A cause: `{kind, input, id?, name?}`, where `input` is the hash of
   the input, `id` the item in it, and `name` the input's name so that no hash has to be printed in the text.
5. **Cause kinds.** `upstream-item`, `decision`, `lesson`, `proposal`, `owner-line`: the five 17.5 lists. A cause is checked against the inputs by its
   `input` hash (and, for an upstream item, its `id`).
6. **`changes` row.** `{item, change, fields, cause}`. `change` is `added`, `changed`, `retired`, or `removed`; `fields` names the keys of the item that differ
   (an item's own `sha256` is one of them). 17.5 does not say what a retirement looks like: here an item is NEVER dropped (its ID is never reused), it
   becomes `retired`; an ID that leaves `items` is `removed` and is a problem. A first document has no `revised_from` and `changes` is `[]`.
7. **An item's hash covers kind, text and the IDs it rests on, exactly.** Not its own ID, its state, `detail`, `recommended` or `because`. The contract
   names three things; the ID is not among them. (A reworded `because` therefore does not change the hash.)
8. **`rests_on` for the owner's text.** A free line has no ID. A line is named by `ln-` and 12 hex digits of the SHA-256 of its folded text (spacing and case
   folded), so an edit elsewhere in the file moves nothing. `rests_on` is `{input: <file hash>, id: <line ID>}`.
9. **What "the same thing" is for owner-derived items** is the library's to say (17.5), but it needs a stable ID: the proposal's own `becomes.id`, else the
   item that already rests on the same line ID, else the next number after the highest ever used.
10. **The data hash name.** "SHA-256 of the canonical JSON of every key but itself" is the `sha256` key; that is "the hash of the document" wherever a
    record names one (`document` of an outcome, `revised_from.sha256`, an answer's hash).
11. **Section 3 layout.** Items are shown in the module's own order (17.3 says "in order"); a run of the same kind is one table; a legend is printed once
    per kind, at its first run. 17.3's "items that concern the same thing are grouped under it" cannot be built: no key says what concerns what. Kind
    is the only grouping. A State column appears only for a kind whose items differ in state, a Why column only where something is recommended.
12. **A lesson that changes nothing** is a `read` row with `changed: false`; all of them print as one line (`Read and changed nothing: ...`).
13. **"Two screens".** A screen is 40 lines of at most 120 characters; a longer line counts as the lines it wraps to. Sections 1 to 5 are everything before
    `## 6.`. `screens(text)` returns the number, at least 1.
14. **Texts are one line of at most 400 characters.** `prepare` cuts silently and reports what it cut; the module must then say so under `unused`
    with `fault: true` (a cut is exit 3). `check` calls a text that is not one line a problem.
15. **Hashes in the text.** Only section 8 prints a hash (the inputs, the `revised_from` data hash, the answers). Causes print the input's name instead.

### Inputs

16. **What each input is hashed as.** A phase document: its data hash. A record, a catalogue snapshot and an answer: the canonical JSON of what was parsed
    (so spacing and key order are free, and a TOML record has a JSON reading). The owner's text and anything unusable: the file's bytes. A folder: the
    canonical list of `[name, hash]` of its readable records. 17.3 says only "its SHA-256".
17. **A folder** is read one level deep, at most 1000 members, symlinks not followed. `members` counts the readable records. A stray file is ignored (and
    said so under `unused`, not as a fault); a `.json`, `.toml` or `.md` that cannot be read is a fault. A case folder with documents in it is a folder of
    records too. A cause may name a member's hash: `check` accepts a cause that is not in `built_from` when a folder row is.
18. **An input with no hash.** One that cannot be read or is too large has no `built_from` row (a row must have a hash) and is an `unused` fault. One that
    is read but not usable (binary, a schema the registry does not list) has a row of kind `unused` with its bytes' hash.
19. **A record is recognised by its file name's suffix** (`.json`, `.toml`), the owner's text being any other text. A `.json` or `.toml` with no or an unlisted
    `schema` is unused, not text: 17.4 says "any other text" and does not say whether a record that cannot be read is text.
20. **Exit 3.** 17.2 and 17.4 do not quite agree what makes it. Built: exit 3 only for an `unused` row with `fault: true`: an input that could not be
    read or was cut, a document whose data was hand-edited (it cannot be used), and a document whose text was hand-edited (the data is used, the text is
    not; the row says so). A model's decision, an outcome that goes to EVAL, an earlier document, a file not handed in again, are listed under `unused` and are NOT
    exit 3: they were understood.
21. **Hand-edited input documents.** A document handed in whose data hash does not recompute is not used. One whose text was edited is used.
22. **Several documents of one module** among the inputs: the newest by `made_at` (ties by hash; no `made_at` sorts oldest) is `revised_from`; the rest are
    `unused` with `earlier: true`. A library's token and its alias are the same module (`strat2task` is `s2t`), and a document in a folder counts.
23. **Duplicates.** The same name, hash and kind handed in twice is one input. Input order never changes anything: inputs are sorted by name then hash.
24. **A proposal** is `source {file, text, sha256?, line?}`, `becomes {library, kind, text, id?}`, `by`, `taken_by`. `taken_by` empty or absent is null (TOML has
    no null). A line is matched by the file's name and the line's own text; two lines alike are separated by the line-number hint, then the hash hint.
    Three outcomes: `found`, `file-not-handed-in` (nothing is taken back), `line-gone`.
25. **Not handed in is not taken back** needs to know which input an old item rested on. The earlier document's `built_from` gives the NAME for a hash, so
    "handed in again" means a file with the same name. A renamed file is a new input: nothing is retired.
26. **A decision applies by item ID and only while its item hash is still the item's.** The contract says it "names the item, not the document" but does
    not say what a changed item does to it. Built: a decision whose hash no longer matches is not applied and is listed under `unused` ("the item changed
    since it was decided"), as part 16 says of stale hashes. An outcome is found the other way round: by ID, whatever the hash, and `locate` says `same`, `reworded` or
    `missing`.

### Records

27. **Principals.** `person:`, `model:` or `persona:` and a name; a bare name is a problem in a new record (part 13 reads one in an old record as "kind not stated").
28. **Outcome values and evidence.** A value is a whole number or a text (a decimal is written as text, because no float is hashed). Evidence is a SHA-256 or a
    locator `name:place` with no space, no path and no `:/`. Unknown keys in a record are a problem (part 3: strict for files a person types).
29. **A model's `taken_by`.** Handled like a model's decision: the form is whole, `counts` says it counts for nothing, the item stays `proposed`. A proposal not
    taken never lowers an item that is already `current`.

### Checking, naming, output

30. **17.8's "must not appear".** An absolute path, the machine's or the account's name, a clock time. All three MAY appear "inside a record or a line handed in, as given". Built:
    given the inputs, a match must occur in the handed-in text; without the inputs it is a note (it may be handed-in text), never a problem. A clock time is
    an ISO time or `hh:mm:ss`; a date alone and `12:30` are not. The family's file names (`TOKEN_YYYYMMDDTHHMMSSZ.md`) are exempt. The machine and account
    names are those of the machine running the check.
31. **`check`'s two kinds of finding.** A problem fails (exit 1): the data hash, any rule of 17.8. A note is exit 3: the text was edited by hand, or something
    cannot be told without the inputs. A file that does not exist is exit 2.
32. **"No item rests on something never handed in in any cycle"** can be checked one step only: a `rests_on` row not found among the current inputs must
    have been carried from `revised_from`. Without the earlier document it is a note.
33. **`library` in a document is the token**, and an alias is a problem. A gap's `for` is `person`, `hub` or a token. Unanswered questions need a gap naming the module.
34. **`--out` printing.** With `--out` the command prints the file's NAME (never a path). With `--json` it prints the data block (one canonical line), also with `--out`.
    A folder that does not exist is exit 2; a file that exists is exit 1.
35. **`--made-at` is validated** as a real UTC time (exit 2 otherwise). 17.6 only says `--out` needs it.

### Registry and the rest

36. **Command names.** `hunt`, `clearplan`, `hardenplan`, `assessplan`, `s2t`, `learn`, `asq`, `goals`, `plans` are read from each library's `pyproject.toml`.
    LOADOUT, DETECT, PUBLISH and DISSECT have no console script: their `command` is their token and they run as `python3 -m <package>`. EVAL's package
    (`evallib`) and command are a guess in the pattern of the others: it has an outline only. CASE's package is the repository's own
    (`research-workbench`); PATH's is still `pivot`.
37. **`notes` is in the registry** with status `reference`. The reference module needs a token that `check` accepts; it is not a module of the family.
38. **Item kinds in the registry are the library's catalogue kinds**, read from its `describe --json` and its catalogue. A phase document's item kinds
    (17.3: "the library's own shape, declared in `describe`") are not the same set in general, so a kind the registry does not list is not shape-checked.
    LOADOUT's `describe` leaves out `decision` from its kinds, and the registry agrees with `describe`.
39. **`describe` for a phase module** needs a `phase` key (17.7 lists contents, not names): `inputs`, `item_kinds`, `id_shape`, `same_thing`, `catalogues`,
    `siblings`, `reference_content`, `case_work`, `complete_input`. HUB's own `describe` has `phase: null`.
40. **No `--context` use.** The overlay is accepted by the reference module and ignored; 17.2 says "as today" and slice 1 has nothing private to overlay.
41. **The danger screen** guards `hub show`: a text from a file is printed one line at a time with a withheld class where it is plainly a trap. It never changes the
    document, and it is a trimmed copy of the family's, not a new design.

## Checker: each rule of part 17 and how it is checked

Code: `hublib/lint.py`. Marks: **F** from the file alone (`check_file`), **I** with the inputs (`check_with_inputs`, which
includes F), **R** form of a record (`check_record`), **X** not checkable by a checker, and why. A problem is only
raised where the contract is clear; where it is not, a note (see "design points"). Problem lines start with the section
number; notes with `NOTE`.

### 17.1 What a phase module is
- "a function; keeps nothing; takes no action; reads no clock; same bytes for the same inputs": **X**. These are
  properties of the code, not of one output. The conformance kit runs the module twice; a checker sees one file.
- "any module may be called at any time", "loops are data", "the hub chooses where documents are saved": **X**, about callers.
- "schema first; imperfect input gives an honest best effort; states every assumption and every gap": **X** whether an
  assumption was *honestly all* of them. **F** only that each assumption and gap that is listed has its parts (17.3).
- "does not invent content that none of its inputs, reference content or catalogues hold; what it cannot ground, it lists
  as a gap": **I** in part: every `rests_on` must name something its input holds (17.8). Content that rests on nothing
  (empty `rests_on`) is allowed and **not checkable**: reference content is the library's own.
- "recommends and says what each recommendation rests on; does not score, judge or approve": **F** in part: a
  recommendation has `recommended: true` and a `because`; an item with a `success`/`done_looks_like` key or a text that
  opens `done looks like` is refused outside EVAL (17.9). A judgement in free words is **X**.

### 17.2 The command
- Arguments, `--out` needing `--made-at` (exit 2), `--json` printing only the data block: **X** (the checker is not the
  module). A `--json` output given to the checker is read as a bare data block: the data rules **F** run, the text rules
  cannot, and a note says so.
- Exit codes 0/3/1/2 of a module: **X**. The checker has its own (0 clean, 1 a problem, 3 only notes, 2 unreadable).
- "3: ... had its text changed by hand": the text-changed test is **F** only with a `text_sha256` (see design points).
- The shape of `made_at` (UTC `YYYY-MM-DDTHH:MM:SSZ`): **F**.

### 17.3 The document
- One Markdown file, the exact data last in one block labelled `json phase-document/1`: **F** (read_document: the LAST fenced
  block; label exact; nothing but white space after it; closed; within size, depth, line length).
- "Everything above the block is rendered from the data, the same bytes every time": **F** only partly. `check_text`
  checks what the data must show (below). The exact bytes are the builder's business: **X** without a shared render function
  or a `text_sha256`; with `text_sha256` the hand edit is **F**.
- Order of the nine sections, `Needs a person` before `What to do`: **F** (`check_text`: headings are Markdown headings whose
  title, case-folded, is the section's name; the headline is the text above the first heading).
- Section 2 holds every `for_a_person` row's line: **F**. Section 3 holds every item id (a retired item in 3 or 6), section 4
  every assumption id, section 5 every gap id and its `closes`: **F** hard. The texts of those rows: **F** note only.
  Sections 6 to 8 are checked for their ids, refs and names: ids hard, texts notes.
- Legend printed once, never on each item; rows alike are a table; grouped items; a lesson that changes nothing is one line:
  **X** (judgement of layout). One check is made: a `read` row's ref and what was done appear in section 8 (note).
- "Hashes and hash prefixes appear only in the data block and in section 8": **F** (any hex token of 7 or more characters that
  prefixes a hash of the data, or of 32 or more characters, above section 8).
- "Sections 1 to 5 fit two screens": **F**, one screen = 40 lines of at most 120 characters (a longer line takes more
  lines), so 80 lines from the top to the heading of section 6; blank lines count.
- Data block keys and types of the 17.3 table: **F** (every key present; types; `case` and `made_at` may be null; `version`,
  `headline`; headline of at most two lines).
- `built_from` rows: name with no folder path, a kind, a 64-hex hash, for a folder the count of members: **F**. Each hash matches
  a handed-in input and each input has a row: **I**.
- `revised_from`: null or {name, hash}, and among the inputs of `built_from`: **F**. It is a document of this same module, and
  the newest by `made_at`: **I**.
- `items`: id (unique), kind, one-line text, one of three states, a recomputing `sha256`, `rests_on` rows of {input, id}; a
  recommendation has `recommended: true` and a `because`: **F**. `rests_on` input hashes and ids exist: **I**.
- "An item's id has the library's own shape, declared in describe": **X** (needs describe: no checker input). Checked: one
  word, at most 100 characters, unique in the document.
- "A library may add a `detail` word": **F** (a line; an outcome word in it is a problem). "What was DONE is never part of the
  item": **F** (heuristic: the five outcome words and `unknown` as whole tokens in `state` or `detail`, or a key such as
  `outcome`, `result`, `done`, `status`; softer words such as `completed` are notes).
- "An item's ID stays the same across cycles and is never reused": **I** in part: an id of `revised_from` that is gone, or a
  retired one that came back, is a problem. An id reused for something else is **X** (the checker cannot know it is
  something else).
- `assumptions` (id, line, what it stands in for), `gaps` (id, line, `closes`, `for` a person, the hub or a named module):
  **F**. That a named module exists: **X** (the registry is part 18).
- `for_a_person` points at a gap, a proposal or a decision: **F**; lists every gap whose `for` is a person and every row of
  `proposed`: **F** hard.
- `changes`: every row names a cause, an item of this document and one of three words: **F**. Exactly the difference: **I**.
- `proposed` rows are not in `changes`: **F** (same item id in both is a problem).
- `asked`, `answers`: ids, module, question; an answer names an asked id and has a hash: **F**.
- `read`, `unused`: rows are objects: **F**; their shape is a note (the contract names no keys). `unused` rows name what was
  not used and why: **I** (an unusable input must be listed).
- `suggested_timing` rows labelled a suggestion: **F**.
- "`sha256` is the data hash of every key but itself": **F** (recomputed; sorted keys; separators `,` `:`; UTF-8; no floats).
- Item hash covers kind, text, ids it rests on, not the input hashes: **F** (recomputed; an item hash over the input hashes
  fails to recompute).
- The three states: **F**. "`proposed`: shown, never relied on": **F** a proposed item is marked as such in the text and is not in
  `changes`; "never relied on": **I** an item may not rest on a proposed item of an input (not implemented: see points).

### 17.4 What may be handed in
- Classification of inputs (phase document, family record, folder, catalogue snapshot, answer, owner's text, anything
  else): **I** (the checker classifies by reading each input itself, not by trusting `built_from`'s kind word; a mismatch
  is a note).
- "A line of the owner's text becomes an item only through a proposal a person has taken": **I** (an `owner-line` cause
  needs a `phase-proposal/1` input whose `taken_by` is a `person:` and whose source line is that line).
- "Lines nobody turned into anything are a gap, in one row, with the count": **X** (which lines were turned into
  something is not in the data).
- Proposal record (`source`, `becomes`, `by`, `taken_by`; only a `person:` counts): **R**. A `taken_by` that is not a person is a
  note (counts for nothing; the item stays proposed). **I**: a change whose cause is such a proposal is a problem.
- Decision record (`about` with library, id and the item `sha256`; accept or reject; reason required for reject; `by` a
  `person:`; `made_at`): **R**. A model's decision (or persona's): a note "counts for nothing", never a problem; **I**: a
  change that follows it is a problem; it must be listed under `unused` (note).
- "It names the item, not the document": **R** (no document hash is accepted as `about`; a `sha256` is the item's).
- "A module's own earlier document is `revised_from`: the newest by made_at; older ones marked `earlier`": **I** (a note for
  an older one not under `unused`).
- "Not handed in is not taken back": **I**. An item is retired only when its input was handed in again and no longer holds
  it, or a person's decision retires it (a `retired` change must cite one of these; a model's decision, a rejection, a taken
  proposal and a line of text are refused as reasons). That the input was "handed in again" is read as: the cause's input is
  among the inputs and does not hold the id the item rested on. "Section 5 says it could not be re-checked": **X** (no
  gap is tied to an input in the data).

### 17.5 Cycles
- Stable IDs; "the library's design says what makes two items the same": **X**.
- Carry-forward: an item no input touches has the same `sha256`: **I** (any difference from `revised_from` without a `changes` row
  is a problem; "no input touches" is read as: no row in `changes`).
- Changes are complete (every difference a row, every row a real difference): **I**.
- Every change has a cause among the inputs: **F** (shape; its input is in `built_from`), **I** (the ref is held by that input and
  the kind is right: an upstream item that the input holds, a person's accept decision about that item, a taken
  proposal for that item, a lesson the input holds, a line of the owner's file with a taken proposal).
- Applied versus proposed only: **I** (a change on a `lesson` cause with no `person:` accept decision about that item
  among the inputs is a problem; so is a change that follows a model's decision or a reject). Whether a given change is a
  judgement is read from its cause kind: **X** otherwise.
- "What was done does not change the plan; an outcome never edits an item": **F** (no outcome keys on an item), **X** otherwise.
- "What a decision or taken proposal set stays set in later cycles without being handed in again": **I** (an item that
  differs from `revised_from` needs a row; an item that does not differ keeps its set value). Not otherwise checkable.

### 17.6 Names, cases and time
- File name `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md`: **F** (when the file's name has this shape its token is the library, its time is
  `made_at`; a null `made_at` with such a name is a problem).
- "A file that exists is never written over; nothing is appended": **X** (the hub's act).
- A case is a name or number and a folder: **F** (`case` null, a string or an integer; integer is a note).
- Replay gives the same bytes: **X** (needs a second run).
- Time: "a date a person wrote is shown and, once past, flagged; nothing is blocked": **X** (needs a clock the checker must not read).
  The "no state changes because of a date" rule: **X**.

### 17.7 What every module says about itself
- `describe --json`: **X** (not a phase document; belongs to the conformance kit).

### 17.8 What the independent checker checks
- Every item of the list "from the file alone": **F** as above (block last and labelled; data hash; text; `built_from` hashes;
  `changes` causes; ids and states; gaps' `closes`; timing labelled; section 2). The ID shape of the library: **X**.
- What must not appear: an absolute path (a known root, a drive letter, a UNC path, `~/`, `file://`: problem; any other
  path-shaped text with three parts: note): **F** in the data strings and the text. With the inputs, a path that an input holds
  is a note, not a problem. The name of the machine or the account: **F**, only the machine and account this checker runs
  on (user and host names of 4 or more characters, not a common word), and a problem. A clock time the module read for itself:
  **F** note only (cannot be told from a time inside a handed-in line); **I** a problem when the time is not `made_at`, not in
  a name, and in no input. `made_at`, file names (`built_from`, `unused`, `revised_from` names) and times inside the inputs may appear.
- "Given the inputs: every `built_from` hash matches an input; every `rests_on` names an item its input holds, or one carried
  from `revised_from`; `changes` is exactly the difference; no item rests on something never handed in in any cycle": **I**
  all four. "Any cycle": read as a hash among the inputs or among the `rests_on` rows of `revised_from`.

### 17.9 Outcomes and issues
- `phase-outcome/1` keys, `result` words, `what` required for `done-differently` and `partly`, `values` rows, `evidence`, `by`,
  `made_at`: **R**. `evidence` "hashes and locators only": narrow heuristic: each entry (or each value of an entry object whose keys are
  `sha256`, `hash`, `locator` or `name`) is one token of at most 300 characters with no white space; a token that starts
  like a hash (40 or more hex digits) must be exactly 64. Prose is a problem; a short prose-free token is taken as a locator.
- `phase-issue/1`: `item` or null, `phase`, `kind` of six words, `what`, `by`, `made_at`: **R**.
- "An item named by library, id and the item's own `sha256`": **R**. That the id and hash name a real item: **I** is not done:
  outcomes are not handed to the checker with a document (EVAL's business).
- "Written once; a correction is a new record naming the old one": **X** (the contract names no key for it).
- "An item with no outcome is `unknown`, never done": **X**; "a measure's value is written once": **R** a repeated measure inside a
  record is a note; across records **X**.
- "Who says what success looks like: EVAL": **F** heuristic as above.

### 17.10 Asking a sibling
- Each question in `asked` with an id: **F**. An answer records its hash: **F**; the hash is among `built_from`: note
  (a direct ask has no input file). A question with no answer is a gap that says which sibling would close it: **F** (a
  gap whose `for` is that module). "Read-only"; "asks directly where available": **X**.
- "Same bytes on replay with the same answer": **X**.

### 17.11 Not in this part
- Registry, catalogues, the hub's decision record, the run record: not checked.

## Checker: design points

For the designer. Each is a place the contract is silent, contradicts itself or cannot be checked as written, and the
reading the checker took. In order of importance. A hard problem is raised only where the contract is clear.

1. **No key names for most rows.** The contract names the keys of the top level and of an item, but not of: a gap's and an
   assumption's one line (read: `text`; and `stands_in_for`), a `for_a_person` row (read: `{kind: gap|proposal|decision, id, line}`),
   a `changes` row (`{id, change: added|changed|retired, cause}`), a `proposed` row (`{id, item, change, because, cause}`), a
   `read` row (`{kind, ref, done}`), an `unused` row (`{name, why, earlier}`), an `asked` answer (`{asked, sha256}`), a
   `built_from` hash key (`sha256`) and kind words (`phase-document`, `family-record`, `folder`, `catalogue`, `answer`, `text`),
   a record's `source` (`{name, text, sha256?, line?}`). Sixteen libraries will each guess differently. These readings are
   hard where the checker must read them to do a stated check (section 2 coverage, causes, `closes`), notes elsewhere.
2. **The text cannot be checked as "what the data renders to".** The data has no text hash, and the contract gives no
   render function. Needed: a `text_sha256` key in the data (SHA-256 of the text above the block, with trailing white space removed;
   an unstripped hash is also accepted) or one render function in HUB that both sides call. Implemented: if `text_sha256`
   is present, a mismatch is a problem ("changed by hand"); if absent, a note. Without either, `check_text` only
   checks presence of headings, ids, lines, markers and the hash rule. The exact heading format is also not stated (read:
   a Markdown heading, optionally numbered, whose title is the section's name; the headline is the text above the
   first heading), and neither is what an empty section prints (read: a heading is needed only when its section has content).
3. **A cause has no shape, and the records it names have no ids.** A decision names an item (not an id of its own), a
   proposal has no id at all, a line is its own text. Read: a cause is `{kind: upstream-item|decision|lesson|taken-proposal|owner-line,
   input: the built_from hash of the input that holds it, ref}`, where `ref` is an item id, the `about.id` of the decision, the
   `becomes.id` of the proposal, a lesson's `id`, or the line's own text. Records should carry an `id`, or the contract should say what names them.
4. **Item hash preimage is not given.** "Covers its kind, text and the IDs it rests on" omits the key names, the order and the
   encoding of the IDs. Read: canonical JSON of `{kind, text, rests_on: [ids]}` with the ids a sorted set (the ids in the
   stored order are also accepted). Two consequences to decide: `state`, `because`, `recommended` and `detail` are not covered,
   so retiring an item, or changing a recommendation's reason, changes no hash (the diff compares the whole item).
5. **Proposed items versus "every difference in `items` is a row in `changes`".** 17.3 says a proposed change "is not in
   `changes` until applied"; 17.4 says an item from an untaken proposal "is `proposed`" (so it is in `items`); 17.5 says every
   difference in `items` is a row. Read: a difference whose new state is `proposed` needs a row in `proposed` (and is not in
   `changes`); everything else needs a row in `changes`. A proposed change to an existing item is a `proposed` row only
   and the item is unchanged. The first document: `revised_from` is null and `changes` is read as empty; an `added` row there is only a note
   (the contract does not say whether a first document lists its items as added).
6. **What a decision decides.** `about` names the item and its `sha256`, not the change (add, change, retire) and, as the hash
   omits the state, a decision to retire and one to keep read the same. Read: a person's `accept` about an item justifies any
   change of that item; a stale item hash is a note. The contract should add a `change` word to `about`.
7. **Retired items stay in `items`.** "Retired" is a state, so a retirement is a state change, not a deletion. An item that
   vanishes is a problem; a retired one that returns is a problem ("never reused").
8. **"Handed in again" has no key.** An item is retired when "the input it rested on was handed in again and no longer holds
   it", but `rests_on` names a hash and a re-handed input has a new one; the document does not say they are the same input.
   Read: the cause's input is among the inputs and no longer holds the id the item rested on. Mere absence of the input
   retires nothing (and the "section 5 says it could not be re-checked" row cannot be tied to an item: no key).
9. **`rests_on` hashes go stale.** An unchanged item keeps its old input hash (carry-forward). Read: a row whose hash is
   not among the inputs is allowed iff the same row is in an item of `revised_from`; a changed input hash alone is not a
   difference (the diff compares ids, not hashes). "In any cycle" cannot reach back past `revised_from`.
10. **What is the hash of an input that is not a document?** The data hash is only defined for documents. Read: the SHA-256 of the
    file's bytes, or of the canonical JSON of a record (either is accepted); a catalogue likewise; a folder: SHA-256 of the
    canonical JSON of the sorted `[relative path, file hash]` of its readable records (otherwise matched by name, with a note);
    "members read" counts readable records, recursively.
11. **A carried time has no mark.** 17.8 lets times inside handed-in lines appear, "shown as given", but the data has no
    way to mark a carried string. A file alone cannot tell such a time from a clock the module read: a note. With the inputs
    it is a problem iff the time text is in no input. A `carried: true` key per row is proposed.
12. **Machine and account names.** The checker can know only its own machine and account. It cannot tell what machine the
    module ran on. A hostname-free document is the only protection.
13. **The ID shape of a library lives in `describe`**, which the checker is not given. A `describe` output as one more
    argument (or a registry, part 18) would let the shape be checked.
14. **Library token case.** The registry token (`plans`) and the file name's `<TOKEN>` (`PLANS`) differ in case in the example.
    Read: equal when case-folded.
15. **A `read` row's lesson that "changes nothing" is not checkable as changing nothing.** A lesson appears as a cause only in a
    `proposed` row or with a person's decision; nothing else it can do is visible.
16. **Free text becomes an item only through a taken proposal (17.4), yet 17.5 lists "a line of the owner's file" as a cause.**
    Read: an `owner-line` cause alone is a problem; it needs a taken proposal for that line among the inputs.
17. **"Outcomes never appear as item state"** is a vocabulary test (five words and `unknown`) plus keys of the like. A library's `detail`
    word of its own that happens to read as an outcome (`finished`) is a note.
18. **Evidence "hashes and locators only"** has no definition of a locator. Read: one token, at most 300 characters, no white space.
    A locator that is a path with an absolute root is not refused in a record (the contract's ban is for documents).
19. **Record `by`.** Only a decision's `by` is said to be a `person:` principal. For outcomes, issues and proposals the checker accepts any
    non-empty text, noting one that is not written `person:`, `model:` or `persona:` (proposal `by` must be a principal: 17.4).
20. **An issue's `phase`** is required (read as always present); the contract says it is for routing "when no item is named".
21. **Phase `decision` kinds in `for_a_person`.** "A decision waited for" has no record in the data (only a gap or a `proposed`
    row does); a `decision` row there is accepted and only checked to name an item or proposal.
22. **Two screens** is read as 80 screen lines (a line over 120 characters counts as the lines it would wrap to), from the top to the
    heading of section 6. A header block above the headline would count.
23. **Bounds** (the contract gives none): file 4 MiB, record 1 MiB, line 100000 characters, JSON depth 40, no floats, no duplicate keys,
    no NaN. A byte-order mark is a problem; carriage returns are not noticed (they would change `text_sha256`).
24. **Empty sections.** Whether `Asked of other modules` is printed when nothing was asked is not stated (see 2).
25. **Fences.** Only a line of three or more backticks or tildes (up to three spaces of indent) opens a block; the last
    one, closed, with nothing but blank lines after it, is the data. A document with several labelled blocks is judged by the last.
26. **"Never relied on" for proposed items** (17.3) would need a check that no current item rests on a proposed item of an input.
    Not implemented: the input's item state is not read for that.
27. **Gap `for`** is read as `person`, `person:<name>`, `hub` or a module token. A module token that is no real module is not
    refused (no registry).
28. **Unused inputs that are "parts"** (not whole inputs) have no key in an `unused` row to say which part (read: optional `part`).

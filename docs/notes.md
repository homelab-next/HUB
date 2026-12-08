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

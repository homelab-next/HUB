# The library contract

Contract number: **1**.

What a library of hunt, response or planning content emits, so that a program that has never seen the library can read
it: stable, versioned, documented JSON, with a command line and a read-only MCP server as its two front ends. HUNT is
the first library written to it. Nothing here asks a library to change its text output.

## 1. Documents and answers

- A **document** is something stored, hashed and handed on: a catalogue, a plan, a record. It is emitted bare, with the
  reserved keys of part 2.
- An **answer** is the reply to one question (`get`, `list`, `find`, `gaps`, `check`, `hash`): not stored, no hash.
  Every answer of every library has one shape, `library-answer/1` (part 5).

## 2. Reserved keys of every JSON document

| key | rule |
|---|---|
| `schema` | required: `<owner>-<thing>/<n>`, lower case, `n` a whole number from 1. `<owner>` is the library's token, or `library` for the shared schemas. A reader checks it first. |
| `library` | the emitting library's token |
| `version` | the emitting library's release, a text such as `"0.1.0"`; never the schema's number |
| the document's own hash | where `describe` says it is (part 9). New schemas use top-level `sha256`. |
| `taken` | optional, a date the caller gave; never inside a hash |

The shared schemas are `library-catalogue/1`, `library-describe/1` and `library-answer/1`. A TOML record a person
fills (such as `hunt-outcome/1`) names its `schema`; its other keys are its own.

A `library-catalogue/1` document has the top keys `schema`, `library`, `version`, `content_sha256`, `items` and
`vocab`; `vocab` may be `{}`. Each item has the keys `id`, `kind`, `title`, `sections`, `status` and `sha256`.
`sections` is a list, empty where an item has none. `status` is one word, a map of scope to word, or `null` where the
library states none. An `id` is unique within one catalogue, whatever the kind. A library may add keys (part 3).

## 3. Compatibility

Within one schema number a library may add a key anywhere, and add a word to a vocabulary that `describe` lists.

It never removes or renames a key, changes a key's JSON type or meaning, changes what a hash covers other than by the
keys added, or makes an optional key required. Any of those is a new schema number.

A reader:

- checks `schema` first and refuses a number it does not know;
- ignores keys it does not know in JSON that a library wrote, and never passes them on into a command (strictness about
  unknown keys is for files a person types, where it catches a misspelling);
- treats a word it does not know as the most cautious one: an unknown status has tier `none`, an unknown
  `action_effect` is `destructive`, an unknown gate is the strictest the reader knows.

An addition changes the hash of every document that carries it, so what was stored against the old hash shows as stale.
A test holds the rule (part 17).

## 4. One token per library

A library has a token, `[a-z][a-z0-9]{1,15}` (HUNT's is `hunt`). It is the prefix of its schemas and MCP tools, its
`library` value and the prefix of a reference to it.

## 5. The answer: `library-answer/1`

```json
{"schema": "library-answer/1", "library": "hunt", "version": "0.1.0", "command": "get", "ok": true,
 "private": false,
 "trust": {"status": {"windows": "reviewed"}, "scope": "platform", "line": "status: reviewed (windows)"},
 "data": {"id": "T1003.001", "title": "LSASS Memory", "section": "steps", "platform": "windows",
          "text": "1. ...", "missing": []},
 "notes": [], "cut": false}
```

| key | rule |
|---|---|
| `command` | the command or tool that answered, without the token |
| `ok` | `true` with `data`, or `false` with `error` (part 10) and no `data` |
| `private` | part 11 |
| `trust` | part 7; `null` when the answer is about no single item |
| `data` | an object |
| `notes` | texts a person should see that are not errors |
| `cut` | `true` when a cap shortened the answer; `data.more` says how many entries were left out |

`data.text` is what the text form prints after the status line. On the command line an answer is asked for with
`--json`; without it nothing changes.

HUNT's `data`:

| command | `data` |
|---|---|
| `get` | `id, title, section, platform, text, missing`; `section` and `platform` are `null` when none was asked for |
| `list` | `total, items[] {id, title, status}, more` |
| `find` (MCP only) | `total, items[] {id, title, status, matched}, more` |
| `gaps` | `items[] {type, title, gaps, techniques}, more`; with a type, `type, items[] {id, step, how, needs}, more` |
| `hash` | `plan_sha256`, and `binding_sha256` and `case_sha256 {platform: hash}` where there are any |
| `outcome check` | `problems, record` |
| `outcome` (MCP only) | `id, platform, text` |

## 6. IDs and references

- An ID is matched in exactly the library's spelling. Another spelling is refused, with the nearest valid ID as a hint,
  never substituted.
- An ID that goes into a command is a plain token: `[A-Za-z0-9][A-Za-z0-9._:-]{0,99}`.
- A **reference** to another library's item is `{library, id, sections?, platform?, item_sha256?,
  snapshot_sha256?}`; the hashes are left out where no catalogue was at hand. As one text it is `<token>:<id>`
  (`hunt:T1053.005`).
- A platform in JSON is lower case (`windows`). `hunt-outcome/1` keeps MITRE's spelling (`Windows`). Input is matched
  without regard to case.
- A hash that names something else is `<thing>_sha256`.
- A HUNT catalogue item with a hunt plan has `plan_sha256`: the hash that `hunt hash` prints and that a
  `hunt-outcome/1` names. A reference to the item can so be joined to the outcome of the hunt: find the item in the
  snapshot the reference names, and compare its `plan_sha256` with the outcome's. The item's `sha256` is a different
  number, of the item and its section texts.
- An ID made inside a private document may hold private values; it is as private as the document.

## 7. Trust status

Each library keeps its own status words; none is translated into another's. Shared are:

1. **Position.** Text output starts `status:`; JSON has `trust.status`. A status is computed from records that name a
   hash, never typed.
2. **Shape.** `trust.status` is one word, or a map from scope to word (HUNT: per platform), or `null`; `trust.scope`
   names what the map's keys are.
3. **A declared vocabulary.** `describe` lists every word the library can emit, weakest first, each with its meaning
   and a **tier**: `none` (nothing usable is there), `draft` (written, unchecked), `checked` (someone other than the
   author passed it, or a person confirmed it), `proven` (run against the real thing and recorded).

The tier is for showing, never for gating. HUNT's words:

| tier | words |
|---|---|
| `none` | `not-covered`, `skeleton`, `external`, `rejected` |
| `draft` | `drafted` |
| `checked` | `reviewed` |
| `proven` | `tested` |

An answer about no plan has `trust: null`. A document composed from several libraries says what it rests on separately,
never merged into its own status.

## 8. Action effect

- `action_effect` says what doing a thing does to a system: `read-only`, `changes` or `destructive`. Where a library
  knows it, `reversible` (`yes`, `partly`, `no`) goes with it. Every step of a HUNT plan is `read-only`.
- No shared schema uses a bare key `effect`. A library that already has one declares its path in the schema's
  `legacy_keys` and adds `action_effect` beside it with the same value.
- A gate is computed from the label by the library and enforced by the host. The words are the library's; a string
  gate vocabulary has `none` for no gate. HUNT has no gates.

## 9. Hashing and determinism

- **The hash of a value** is SHA-256, in lower-case hex, of its canonical JSON as UTF-8:
  `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`.
- **The hash of a file** is SHA-256 of its bytes, used only for a file the same library wrote or reads in place.
- A reader checks a document by canonicalising what it parsed, never by hashing the file, so indentation and escaping
  of the written bytes do not matter.
- Which keys a document's own hash leaves out is declared in `describe` and does not change within a schema number
  (`library-catalogue/1`: `content_sha256` without `content_sha256` and `taken`).
- A hashed document holds JSON types only: no floating-point number, no NaN, no key twice.
- The same input gives the same bytes: no clock, host name, user name, absolute path, random number, locale or
  dictionary order. A date is an argument. Dates are `YYYY-MM-DD`; times are UTC, `YYYY-MM-DDTHH:MM:SSZ`.
- Item hashes in a catalogue are the library's own and cannot be recomputed from it; a reader only compares them.

## 10. Errors and exit codes

With `--json`, a failure is an answer on standard output, with the same exit code as without:

```json
{"schema": "library-answer/1", "library": "hunt", "version": "0.1.0", "command": "get", "ok": false,
 "private": false, "trust": null, "notes": [], "cut": false,
 "error": {"code": "unknown-id", "message": "unknown technique 'T9999'; nearest valid ID: T1699",
           "problems": [], "nearest": ["T1699"]}}
```

| `error.code` | meaning | exit |
|---|---|---|
| `unknown-id`, `unknown-section`, `unknown-platform`, `bad-input` | input the library does not know; the message says what would be right | 2 |
| `unknown-argument` | a command line that cannot be read: an unknown flag or command, a missing argument | 2 |
| `rejected` | the thing is there and fails its checks, so it is not served; `problems` lists why | 1 |
| `incomplete` | served, with something left out | 3 |
| `not-built` | the library does not do this yet | 1 |
| `too-large`, `rate-limited` | a cap | 1 |
| `internal` | a fault; the detail is on standard error only | 1 |

Exit 0 is done, 1 refused or a failed check, 2 input not known, 3 served with something left out: the document or the
answer is still printed, and the exit says it is not whole. `message` is for a person, `code` for a program. A traceback
never reaches standard output or an MCP result.

For `unknown-argument`, `command` is the command that could be made out, else `unknown`, and the message repeats no
value the caller typed.

In HUNT: `catalogue --json` with rejected parts prints the whole snapshot without them and exits 3. `get`, `list`,
`gaps`, `hash` and `outcome check` answer every failure as above. `catalogue --json` with a date it cannot read prints
nothing on standard output and exits 2.

## 11. Privacy: what a library never emits

Through any front end:

1. a secret, a credential, or the value of an environment variable;
2. an absolute path of its own, the machine's name, the operating-system user, the working directory;
3. the time or place the output was made;
4. a traceback, or an operating-system error text that holds a path (standard error only);
5. a control character other than newline and tab;
6. the path of a private folder back to an MCP client;
7. anything of a private overlay in a public document (HUNT refuses to make a catalogue with one; `describe` reads no
   data folder);
8. in a document that asks for work to be done: a host, an account, an address or a time window;
9. in a request that leaves the workspace: anything but a closed, documented list of fields;
10. real names or addresses in shipped examples: invented data and documentation ranges only.

`private` on an answer is `false` only when everything in it came from the package's own data. A document made from a
private folder is private by its schema, and `describe` says so per schema. A host uses the flag to decide what may be
shown to whom and what may be sent to a remote model.

A library has no sign-in and never asks the machine who is at the keyboard (part 13).

## 12. MCP

- stdio, read-only; every tool `readOnlyHint: true`, `openWorldHint: false`.
- Names are `<token>_<verb>`. The shared verbs are `describe`, `get`, `list`, `find`, `gaps`; a library adds its own
  (`hunt_outcome`).
- Arguments use the same names for the same thing (`id`, `section`, `platform`, `query`, `type`, `status`, `limit`),
  with `additionalProperties: false`.
- A result keeps its text in `content[0].text`, status line first, and has `structuredContent`: the object the
  equivalent command prints with `--json`. A refusal has `isError: true` and a failure answer. Protocol faults are
  JSON-RPC errors.
- `<token>_describe` takes no argument and returns the `library-describe/1` document.
- Private folders and overlays come from the server's environment, never from a tool's argument.
- No tool records a decision. Confirming, approving, reviewing and answering are not tools, and a person's name is
  never a tool argument.
- Answers are capped (HUNT: 60,000 characters of text, 1,000,000 bytes a message, 600 calls a minute). Structured
  data is shortened by `limit`, never by cutting JSON; `cut` and `data.more` say so.
- `serverInfo.version` is the package's version.

## 13. Decisions are functions; identity comes from the host

Every rule a host may need to apply is a plain function of data that reads no clock, environment or terminal and writes
nothing; it is also reachable by the command line with `--json`, and, where it only reads, by an MCP tool.

A function that records what a person decided takes the person as an argument and returns the row to store; writing
the file is a separate step. The person is a **principal**: `person:<name>`, `model:<name>` or `persona:<name>` (a
simulated seat). The library applies its own rules to the principal it is given and does not check that it is real;
that is the host's work. A bare name in an older record is read as "kind not stated" and never upgraded.

## 14. Discovery: `library-describe/1`

`<command> describe --json`, and `<token>_describe` over MCP. It reads no data folder and is public. In outline:

```json
{"schema": "library-describe/1", "contract": 1, "library": "hunt", "version": "0.1.0",
 "title": "Hunt plans for MITRE ATT&CK techniques",
 "schemas": {"library-catalogue/1": {"private": false, "maps": ["items[].status"],
              "hash": {"field": "content_sha256", "without": ["content_sha256", "taken"]}},
             "hunt-outcome/1": {"private": true, "form": "toml", "hash": null}},
 "commands": [{"name": "get", "emits": "library-answer/1", "arguments": ["id", "section", "platform", "binding"],
               "example": ["get", "T1003.001", "--section", "summary", "--json"],
               "unknown": ["get", "T9999", "--json"]}],
 "tools": [{"name": "hunt_get", "command": "get"}],
 "vocab": {"status": [{"word": "tested", "tier": "proven", "means": "..."}], "status_scope": "platform",
           "sections": [{"name": "steps", "title": "Steps", "per_platform": true}],
           "kinds": ["plan"], "action_effect": ["read-only"], "gates": [], "dispositions": ["confirm", "refute", "open"]},
 "private_inputs": ["--data", "--rules-dir", "--tables", "HUNT_RULES_DIR", "HUNT_TABLES"],
 "exit": {"0": "done", "1": "refused or a failed check", "2": "input it does not know", "3": "served, incomplete"},
 "limits": {"text": 60000, "list": 200}}
```

The library schemas `library-answer/1` and `library-describe/1` are listed in `schemas` too. `schemas.<name>.maps`
names the paths whose keys are data (a platform), so that a reader does not take them for fields; `legacy_keys` names
paths that break a naming rule and are kept.

## 15. Showing a library a program has never seen

1. Read `describe`. Check `contract`. Keep `vocab`.
2. List what there is: `catalogue --json`, or `list --json`.
3. Colour a status by its word's tier, show the word and its `means`. A word not in `vocab.status` is shown as written,
   with tier `none`.
4. Show `action_effect` as its own mark: `read-only` plain, `changes` a warning, `destructive` or unknown a stop.
5. Open an item with `get <id> --section <name> --json` for each of its `sections`; show `trust.line` first, `notes`
   beside it, and `data.text` as preformatted text.
6. Follow a reference by asking that library for the item; if the item's hash now differs from `item_sha256`, say that
   it changed since this was written.
7. Do not send `private: true` (or a private schema) to a remote model or outside the workspace unasked.
8. On `ok: false` show `error.message` and offer `error.nearest`; never retry with a guessed ID.
9. For a document schema it does not know, show the reserved keys and the JSON.
10. Show a gate and obtain it from a person; never work one out.

## 16. Hand-off records

A hand-off record is a small versioned file one library writes and another reads:

- it names its `schema`;
- it names what it rests on by hash (`plan_sha256`);
- a stale hash is a note, not an error: the reader says so and goes on;
- it is written by code, or by a person from a template code printed and code then checks;
- a file a person fills is TOML; what code writes for a program is JSON; a TOML record has a JSON reading
  (`outcome check FILE --json` returns it parsed inside an answer);
- one subject to a file, and no absolute path inside it.

HUNT writes two: `library-catalogue/1` (JSON, `hunt catalogue --json`) and `hunt-outcome/1` (TOML, filled by a person
or an agent from `hunt outcome new`, checked by `hunt outcome check`).

## 17. The conformance test

`tests/test_contract.py` is one file, standard library only, copied unchanged into each library's `tests/`; only its
lines `RUN` and `MCP` differ. It asks the library to describe itself and holds it to what it said. Run it once with
`CONTRACT_WRITE_SHAPES=1`, and commit the `tests/contract_shapes.json` it writes.

| test | what it holds |
|---|---|
| `test_describe` | the describe document's own shape; tiers from the four; every command names a declared schema |
| `test_envelope` | every example parses with no key twice and no NaN; `schema`, `library`, `version`; an answer's keys |
| `test_same_bytes_anywhere` | the same bytes under another time zone, locale, home folder and width |
| `test_hash` | each document's own hash, recomputed from the rule `describe` states |
| `test_nothing_of_the_machine` | no home folder, repository path, host name, traceback, e-mail address, control character, floating-point number or bare `effect` key |
| `test_vocabulary` | every status is a declared word; every `action_effect` is one of the three, each member of a list of them too |
| `test_refusal` | an unknown ID: exit 2, an answer with `ok: false`, a known `error.code`, no traceback |
| `test_shapes_only_grow` | no key path of `tests/contract_shapes.json` is gone or has changed type |
| `test_mcp` | tool names match `describe`, start with the token and are read-only; `_describe` returns the same document |

## Appendix to part 17: the records of a HUB case (slice 2)

These three schemas are HUB's own. They are in the registry under the module `hub`, and `hub describe --json` lists them. A case is a folder
`<store>/cases/<id>/` (docs/slice-2.md, section 2): `case.toml`, `loop.toml`, `documents/`, `inputs/`, `catalogues/`, `records/<kind>/`
(`outcomes`, `issues`, `decisions`, `proposals`, `notices`, `ledgers`, and from revision 6 `authority`), `runs/` and `index.json`. Every text read from a case is hostile data:
one printable line where it is shown, no path leaves the case folder, a link is never followed.

### `hub-case/1` (`case.toml`, TOML)

| Key | Meaning |
|---|---|
| `schema` | `hub-case/1` |
| `id` | the case's name: one plain token of at most 100 characters; it is the `--case` every module is given |
| `name` | one line of at most 200 characters |
| `opened_at` | a real UTC time `YYYY-MM-DDTHH:MM:SSZ`, given by the caller |
| `part17_revision`, `part17_patch` | the revision and patch of part 17 the hub that opened the case followed |
| `loop` | a table `{id, hash}`: the loop record's own `id` and the SHA-256 of its canonical JSON. The loop file is kept in the case as `loop.toml` and is refused when its hash is not this one |

### `hub-run/1` (`runs/<seq>_<time>.json`, JSON, one per call of a step)

| Key | Meaning |
|---|---|
| `schema` | `hub-run/1` |
| `case` | the case's `id` |
| `seq` | the call's number in the case, from 1; the order of the runs is the order of `seq` (the times of the steps need not rise) |
| `step` | the loop step's id |
| `phase` | the module token |
| `made_at` | the time given for this call |
| `command` | `{module, arguments}`: the module's token and the arguments after its command, as run, every case path relative to the case; the command itself, a path outside the case and `--context` are never recorded |
| `exit` | the phase command's exit code; `-1` when it could not be started, ran too long or printed too much (`problem` then says which) |
| `asked` | `["path"]` when the hub supplied PATH's planner with `--ask`, else `[]`; a replay hands in the answers the phase saved |
| `inputs` | one row per input handed in: `name`, `path` (relative to the case), `kind`, `sha256` (the reader's own hash of 17.4) and, for a folder, `members`: `[relative name, file hash]` for every file, so that a replay lays out exactly what the step was handed |
| `outputs` | one row per file the call made: `name`, `path`, `sha256` (the document's data hash, or the file's hash) |
| `modules` | per module the call checked: `{version, part17_revision, part17_patch}` as its `describe --json` said |
| `doer` | the step's doer as a table of `role` and `shape` (and `group`, the id of a LOADOUT `group` record, where the step names one), or null |
| `owed` | what the loop still owed when the step was run because a person named it with `--step`: rows of `what` (outcomes, ledger or decisions) and `items` (their IDs); `[]` when nothing was |
| `owed_anyway` | present only when `owed` is not empty: `{reason, by, by_is}`: the reason given with `--owed-anyway` (one line, 1 to 200 characters), who says so (`--by`, a `person:`, `model:` or `persona:` principal, or null) and `by_is`, which says that this is a stated claim and is not checked |
| `notes` | at most five lines the command printed on standard error, one line each, with no place on this machine |
| `problem` | present only when the call failed: why, in one line |

### `hub-index/1` (`index.json`, JSON, derived: deleting it loses nothing)

| Key | Meaning |
|---|---|
| `schema` | `hub-index/1` |
| `case` | the case's `id` |
| `files` | every file of the case but the index, sorted by `path`: `path`, `kind` (`case`, `loop`, `document`, `answer`, `input`, `catalogue`, `record:<kind>`, `run`, `other`), `sha256` (the reader's own hash of 17.4) and, for a file a run made, `run` (its `seq`) |
| `cut` | true when there were more than 5000 files and the list stops |

## Appendix to part 17: the records of delegated decisions (revision 6)

These three schemas are in the registry under the module `hub`, and `hub describe --json` lists them (`docs/revision-6.md`, `docs/contract-17.md` 17.4). They are family records: one subject to a file,
no absolute path inside, every text one printable line where it is shown, unknown keys kept and noted. `hub case add CASE authority FILE...` files the first two under `records/authority/`.

### `hub-actions/1`: the list of authorized actions (JSON or TOML)

| Key | Meaning |
|---|---|
| `schema` | `hub-actions/1` |
| `id` | the list's ID, a plain token; a decision names it in `under.actions` |
| `issued_by` | must be a `person:` principal; anything else and the whole list counts for nothing |
| `made_at` | a real UTC time |
| `levels` | the list's own level words, lowest first; at least one, at most 20; none twice |
| `action` | a list of entries (at most 200): `id`, `what` (one line), `decision` (`accept`, `reject` or `either`), `library` (a module token, or `*`), `about_kind` (optional: the kind of the item the row concerns; absent is any), `change` (optional: the lesson's `Change` word; absent is any), `role` (a plain token, or `*`), `from_level` (a word of `levels`: allowed at this level and every higher one), `tell` (`after` or `now`), `checked_by` (required: the check that enforces it, or `nothing`) |
| `restraint` | a list of entries (at most 200): `id`, `what`, `library`, `about_kind` and `change` as for an action, `checked_by` (required), and either `never` (`true`: overrides every action) or `only_within` (words a person reads: read as a restraint that applies, shown as advisory, checked by nothing) |

An entry with a `decision`, `tell` or level word it does not know is not usable: it never allows anything and the reason is stated.

### `hub-level/1`: the level in force (JSON or TOML)

| Key | Meaning |
|---|---|
| `schema` | `hub-level/1` |
| `id` | a plain token |
| `level` | a word; one the list does not hold is read as the lowest word of the list, with a note |
| `set_by` | a stated claim, as every principal is; HUB does not judge who may set a level |
| `made_at` | a real UTC time; the level in force for a decision is the newest record whose `made_at` is not later than the decision's |
| `reason` | optional, one line |

### `phase-notice/1`: what `hub case add` writes for a decision that counts under an entry with `tell = "now"` (TOML, `records/notices/ntc-<12 hex>.toml`)

| Key | Meaning |
|---|---|
| `schema` | `phase-notice/1` |
| `id` | `ntc-` and the first twelve digits of the decision file's hash |
| `about` | `{library, item, item_sha256}` of the decision |
| `decision` | `accept` or `reject` |
| `by`, `as_role` | the maker and the role the maker claimed (`not stated` where none) |
| `under` | the decision's `under`: `actions`, `actions_sha256`, `entry` and `level` |
| `made_at` | the decision's own time |
| `text` | one line: who decided what about what, under which entry, at which level |

A notice is a record of the case. Delivering it is not the hub's. `tell = "after"` writes none at the time.

### The three new keys of `phase-decision/1`

`origin` (`directed`, `recommended-approved`, `recommended-modified`, `recommended-rejected` or `delegated`; absent reads as `not stated`), `as_role` (a plain token, a stated claim) and `under`
(`{actions, actions_sha256, entry, level}`, required on a decision whose maker is not a person): `actions` is the list's `id`, `actions_sha256` its hash, `entry` the entry's `id` and `level` the level word the maker says was in force.

## Appendix to part 17: the records of the orient check (`docs/orient.md`)

These two schemas are HUB's own. They are in the registry under the module `hub` (an addition to its entry, which needs no patch: `docs/adopting.md`,
section 10). Their form, readers and problems are in `hublib/progress.py` and `hublib/orient.py`: the spine (`phasedoc.py`, `records.py`, `inputs.py`,
`registry.py`) does not know them, and `hub record check` calls those modules for them. Every text read from a document or a record is hostile data: one
printable line, no path and no clock time echoed.

### `phase-progress/1`: a check from inside the work (TOML or JSON; filed with `hub case add CASE progress FILE...` into `records/progress/`)

| Key | Meaning |
|---|---|
| `schema` | `phase-progress/1` |
| `id` | a plain token the writer chooses |
| `by` | a principal: `person:`, `model:` or `persona:` and a name (a stated claim) |
| `made_at` | a real UTC time |
| `at` | one line: how far along |
| `closer` | `yes`, `no` or `cannot tell`: closer to the item's goal than at the last check? |
| `why` | one line; required for `no` and `cannot tell` |
| `about` | `{library, item, item_sha256}`: the library's token, the item's own ID and its hash |

It gates nothing and no module reads it. Two answers of `no` in a row on one item (the two newest by `made_at`, then `id`) are the finding `not-converging`; `cannot tell` is never a finding.

### `hub-orient/1`: what the orient check wrote (JSON, `records/orient/orient-<made_at compact>.json`, one per call of `hub orient`)

| Key | Meaning |
|---|---|
| `schema` | `hub-orient/1` |
| `id` | `orient-` and the time given, compact |
| `case` | the case's `id` |
| `made_at` | the time given by the caller: nothing here reads a clock |
| `read` | each live document (`name`, `kind` `document`, its data `sha256`) and each record folder it reads (`records/outcomes`, `records/issues`, `records/progress`: `kind` `folder`, a `sha256` of the names and file hashes, `members`) |
| `used` | the weighing: `source` (`the loop record` or `the default`), `ask_at`, `tell_at`, `ranks` (the ranks the live lines state) and `rule` (one line) |
| `findings` | each `{id, rule, about, record, goal, line, priority, response, why, sha256}`: `id` is `ori-` and twelve hex digits of the hash of the rule, the item and the record; `about` is `{library, item, item_sha256}`; `record` is `{schema, id, sha256}` of the record that raised it; `goal` and `line` are IDs or `not stated`; `priority` is the line's rank (a whole number) or `not stated`; `response` is `note`, `tell` or `ask`; `why` is one line; `sha256` is the hash of the rule, `about` and `record`, so a finding answered once is not asked again while the record it rests on is unchanged |
| `cannot_tell` | rows of `rule`, `about` (`{library, item}`) and `reason`: what no rule could decide (never a finding) |
| `advisory` | the limits of the live plan no rule reads: `item`, `text`, `why`, `checked_by` (always `nothing`) |
| `clean` | the rules that ran and found nothing |
| `readable_limits` | the IDs of the limits a rule did read (`wait:`, `exclude:` and, with a limits record, `cap`) |
| `notes` | one line each: what was read the cautious way (a `Rank` row that is not a whole number, a loop record's `[orient]` that cannot be used) |

An answer to a finding is a `phase-decision/1` with `about = {library = "hub", item = <the finding's id>, item_sha256 = <its sha256>}`. A `tell` finding writes a
`phase-notice/1` into `records/notices/` at once, with `kind = "orient-finding"`, `id`, `about`, `by`, `made_at` and `text` (the spine's notice is a notice of a
decision and has no place for a finding, so this one is checked by `hub record check` through `hublib/orient.py`).

### The loop record's `[orient]` and `[[rule]]`

`[orient]` states `ask_at` and `tell_at`, whole numbers of 1 or more (ranks; `tell_at` is not more important than `ask_at`). `[[rule]]` states `text` and `checked_by`, one line each.
LOADOUT's reader keeps neither (it stores the loop without them and notes two unknown keys), so the hub reads them from the loop file it is given. `hub loop rules LOOP` shows
every key of every step with the check that enforces it, or `nothing`; `doer.role` and `doer.shape` are checked by nothing today.

## Appendix to part 17: handing a step to a doer (`docs/doers.md`)

Two records of HUB's own, in the registry under the module `hub`. Both are JSON written by `hub doer brief` and `hub doer back`; every text in them was read
from a document, a loop or a record as hostile data and is one printable line; no path outside the case and no clock time but the one given is in them.

### `hub-brief/1` (`briefs/<step>_<time compact>/brief.json`)

| Key | Meaning |
|---|---|
| `schema` | `hub-brief/1` |
| `id` | `brf-` and twelve hex digits of the hash of the case, the step, the time and the document |
| `case` | the case's `id` |
| `step` | the loop step the work is for |
| `role` | `doer.role` of the step: a claim, checked by nothing until records come back |
| `shape` | `doer.shape`: `person`, `single-agent`, `curated-swarm` or `graph`; checked by nothing |
| `made_at` | the time given by the caller |
| `ask` | `{name, waits_for}`: the words the loop file gives the step (its `ask` key is something else) |
| `document` | `{name, sha256}` of the document to work from (a copy is in `copies/`) |
| `owed` | each `{kind, item, item_sha256, text, form}`: `kind` is `outcome`, `decision` or `ledger`; `form` is a file under `forms/`, or for a ledger the module command that prints it (never run) |
| `may_decide` | each `{entry, list, decision, tell, level, items}`: an entry of the list of authorized actions that fits the role at the level in force, as `hub decide who` reads it; empty with no list |
| `restraints` | each `{id, what, never}` of the lists |
| `rules` | each `{text, checked_by, advisory}`: the rules of the loop and of the step; `advisory` where checked by nothing |
| `loadout` | `{name, sha256}` of the loadout the case holds for the role (`inputs/loadout/`), or `null` |
| `group` | `null` where the step names no `doer.group` (or the shape is not `curated-swarm` or `graph`); else `{id, found, title, type, purpose, lead, members}`: `found` is false (and the rest empty) where no `loadout-record/1` of kind `group`, nor `loadout-group-kit/1`, in `inputs/loadout/` has that id; each member is `{ref, count, why, kit, summary}`, `kit` one of `held`, `not yet in this loadout`, `not handed in` (a plain group record carries no kits), `summary` one line of what the member's kit holds or `""`. Every text is one printable line |
| `files` | each `{name, sha256}` of every other file of the folder |

### `hub-back/1` (`backs/<step>_<time compact>.json`)

| Key | Meaning |
|---|---|
| `schema` | `hub-back/1` |
| `id` | `bak-` and twelve hex digits of the hash of the case, step, brief, time and files |
| `case` | the case's `id` |
| `step` | the step |
| `brief` | the `id` of the brief answered (the newest of the step) |
| `made_at` | the time given by the caller |
| `files` | each `{name, sha256, done, why, by}`: `name` is the file's name if it is one plain token, else `x-` and 16 hex digits of the hash of the name (parts of a path joined by `/`); `sha256` is null where the file was not read; `done` is `filed`, `refused`, `kept` (handed in and not on a form) or `set aside`; `why` is one line; `by` is the record's maker, a stated claim set beside the role of the brief |
| `still_owed` | each `{what, count, items}` still owed for the step after the take-back |

## Appendix to part 17: the executor (`docs/executor.md`)

Five records of HUB's own, in the registry under the module `hub`, and one kind of notice. The three the hub writes are JSON (`hub-exec-request/1` in
`exec/requests/<id>.json`, `hub-exec/1` in `exec/runs/<id>.json`, `hub-exec-event/1` in `exec/events/<exe id>.<seq>.json`); the two an adapter writes are
what `describe` and every other verb print, as one line of JSON on standard output (`hub-adapter/1`, `hub-adapter-answer/1`). Every text in them was read as hostile
data and is one printable line; no path of the machine and no clock time but the one given is in them. The answer an adapter printed is kept byte for byte in
`exec/answers/`; what an action handed back is copied to `exec/out/<exe id>/`; a claim is the file `exec/claims/<request id>`, made new and never removed.

### `hub-exec-request/1`

`schema`, `id` (`req-` and twelve digits of `sha256`), `case`, `kind` (`launch` or `action`), `word` (what an entry's `change` must equal), `verb` (`start`, `do`,
`undo`), `step`, `adapter` (`{name, kind, version, describe_sha256}`), `doer` (`{role, shape, group}` or null), `brief` (`{id, folder}` or null), `action` (`{id,
loadout, action_effect, reversible, gate, label, named}` or null), `for`, `by`, `as_role`, `role_is` (one of three phrases), `reason`, `evidence`, `params`, `inputs`
(each `{name, path, kind, sha256}`), `made_at`, `sha256` (of every other key but `id`).

### `hub-exec/1`

`schema`, `id` (`exe-` and the twelve digits of its request's id), `case`, `made_at`, `request` (`{id, sha256}`), `kind`, `word`, `verb`, `step`, `adapter`, `gate`
(`{verdict: "go", passed_by, reason, decisions, entry, list, level, level_record, tell, loop_mode, loadout}`), `told` (`{when, notices}`), `handed`, `command`
(`{adapter, arguments}`, with `<request>`, `<in>`, `<back>`, `<out>`, `<case>` for every path), `exit`, `answer` (`{file, sha256, ok, state, handle, note}`),
`outputs` (`{kept, set_aside}`), `state`, `notes`, and `problem` only where the call failed.

### `hub-exec-event/1`

`schema`, `id` (`evt-`, the twelve digits, `-`, `seq`), `exec` (`{id, sha256}`), `case`, `seq`, `what` (`status` or `stop`), `made_at`, `by` (stop only: a stated
claim), `reason`, `exit`, `answer` (`{file, sha256, ok, state, note}`), `ended`.

### `hub-adapter/1` and `hub-adapter-answer/1`

`describe` prints `schema`, `name`, `version`, `kind` (`launch`, `act`, `notify`), `contract` (the whole number 1), `shapes`, `actions`, `verbs`. Every other verb prints
`schema`, `verb`, `ok`, `state`, `handle`, `note`, `files`. Any other key, a key missing, a state the verb does not have, more than 64 KiB or no answer in time makes the
answer not usable, and the state recorded is `not known: the adapter may have run`.

### `phase-notice/1` with `kind = "execution"`

`schema`, `kind`, `id` (`ntc-`, twelve digits, `-before` or `-after`), `about` (`{library: "hub", item: <request id>, item_sha256}`), `by`, `as_role`, `under`,
`made_at`, `text`. Written into `records/notices/` before the adapter is called (`tell = "now"`) and after its answer.

### What the doer records gain

`hub-brief/1` gains `may_act`: each `{action, action_effect, reversible, gate, verdict, entry, level, tell}` for an action of the kit of the brief's role (`[]` with no kit); a brief
that has no such key is still read. `hub-back/1` gains `launch` (the `exe-` id) where the take-back was made with `hub doer back --launch`; the key is absent otherwise.

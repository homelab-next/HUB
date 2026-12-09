# Slice 2: the case, the loop and the runner

Date: 2026-12-08. Approved design. It applies part 17 of the family contract (`docs/contract-17.md`) and the outline
(`docs/outline.md`, slice 2). The by-hand list it removes is `tests/loop/REPORT.md`, sections (b) and (c).

Everything here is Python standard library only, and none of it acts on a system. A doer (a person, an agent, a
group of agents) does the work a phase document describes, outside HUB, and hands records back. Executing anything
is slice 4.

## 1. Rules this slice keeps

- All orchestration runs out of HUB: a fixed script, an agent choosing the next step, or a person. The three use the
  same case, the same loop record and the same commands.
- The orchestrator is a manager, not a planner. It never writes a plan and never skips a phase the loop names. It
  sees that the right work is done, the right way, by the right kind of doer.
- Whoever does a phase decides inside it and records what was chosen. HUB checks direction; it does not approve each
  choice. EVAL and LEARN correct across cycles.
- One source of truth. HUB is told a location (`--store DIR`, or the private overlay's setting) and reads and writes
  plain files there. It keeps no second copy. What that location is (a folder, a share, something that backs itself
  up) is not HUB's business.
- A phase is still a function: handed documents, it hands back one. HUB adds no knowledge of its own to one.
- Unknown is read as the most cautious.

## 2. The case

    <store>/cases/<case-id>/
      case.toml              schema "hub-case/1": id, name, loop (id and hash), opened_at, part17 revision and patch
      documents/             <TOKEN>_<YYYYMMDDTHHMMSSZ>.md, never overwritten
      records/outcomes/  records/issues/  records/decisions/  records/proposals/  records/notices/  records/progress/  records/orient/
      inputs/                what was handed in from outside (strategy folder, lines, authorities, limits)
      catalogues/            the snapshots used
      runs/<time>.json       schema "hub-run/1": one per runner call
      index.json             schema "hub-index/1": derived; deleting it loses nothing

Commands:

| Command | Does |
|---|---|
| `hub case new --store DIR --id ID --loop FILE [--name TEXT] [--opened-at TIME]` | makes the folder; refuses an ID that exists |
| `hub case add CASE KIND FILE...` | copies a file or folder into `inputs/`, `catalogues/` or a `records/` folder, checked first where a checker exists; never overwrites |
| `hub case index CASE` | rebuilds `index.json`: every file, its kind, its hash (the reader's own file hash of 17.4), the run that made it |
| `hub case status CASE [--json]` | one page about the CASE (rules below), in this order: the loop and where it stands; what is owed and by whom; the last time a person moved on with work owed (only if there was one); waiting for a decision; gaps a person can close; for attention (counts); the newest document of each module; asked, done and left for the case |
| `hub case replay CASE --out DIR` | runs every recorded phase command again, in order, into DIR, and compares bytes with the case; exit 0 identical, 1 different (each difference named) |


`hub case status` reports per case, not per document:

1. **Only the live document of each module speaks.** A document is live when it is the newest of its module (so nothing newer of that module
   revises or supersedes it). Rows of an earlier document are not listed; one line says how many earlier documents were left out.
2. **Decisions and attention are different lists.** *Waiting for a decision*: rows of a live document in state `proposed`, or listed in its
   `for_a_person` as a proposal or decision. *Gaps a person can close*: the `for: person` gaps of the live documents, each with its `text` and
   `closes` (shown as `to_close`). *For attention (no decision asked)*: the `read` rows with effect `noted` of the live documents, a count for
   each sending module and receiving document with the first three, every row in `--json`. A proposed item addressed to another live module that
   the receiving module already reads is listed once, under the module that received it; a `noted` row two live documents both hold is counted
   once, under the document of the module it was sent to.
3. **A decided row is not open.** A row is no longer waiting only when a decision record of the case names it (the row's ID, or an ID it rests on or
   was proposed from) AND the live document that holds the row marks it `applied`, `rejected` or `nothing-to-change`. A decision that is named
   but not so marked leaves the row waiting: shown as "a decision was handed in and did not count" when the record is a model's (or the module read
   it `counts-for-nothing`), else as decided and not yet marked. A row no decision names whose item the sender's live document has `retired` is
   shown once as withdrawn by its sender, not as waiting.
4. **Asked, done, left is for the case.** Every `acts` item ever current in a plan of the case counts once by its ID. Done: an outcome `done` or
   `done-differently` names it. No work owed: an outcome `not-applicable` (its own figure). Left: current in the live plan and neither. Dropped by
   a later plan: the rest, with the live plan's `not_carried` reason. An item that is done and also not in the live plan is counted as done, and a
   line names it. The work of another module (Strat2Task tasks) is counted from its live
   document. If a plan of the case carries any of its items, each item is told by the steps, not by outcomes of its own: look at every plan document
   of the case, and a task is CARRIED when its ID is in the `rests_on` or `concerns` of an `acts` step ever current in any of them. `done`: every step
   that carries it has an outcome `done` or `done-differently`. `in hand`: some carrying step is done and some is not, or none is done and a
   carrying step is still current in the live plan (the steps still open there are named). `dropped with its steps`: every carrying step that is
   not done was dropped by a later plan. `not planned`: no step of any plan ever carried it. The page prints `asked N: done a, in hand b, dropped
   with its steps c, not planned d` and lists by ID only the tasks `in hand`, `dropped with its steps` and `not planned`; `--json` carries, for each
   task, its state and the steps that carry it. A module no plan carries keeps the plain asked, done, left.
5. **Text a reader must act on is not withheld blindly.** The gap's ID, `text` and `to_close` each go through the one-line reading and the danger
   screen. Where the screen would withhold a text only for a command between backticks, the words are shown with each backticked command replaced
   by `[a command: see the document]`; where it still withholds, the marker is followed by the name of the document. The screen itself is not changed.
6. Every row of the page names its document; `--json` holds every list whole.

- `CASE` is a path to the case folder.
- A new case never reads another case. A document of another case handed in with `hub case add` is an input like any other.
- `hub-run/1` holds: the step, the command as run (arguments only; no path outside the case, every case path relative),
  the exit code, each input's name and hash, each output's name and hash, the `made_at` given, the versions and
  part-17 revision and patch each module reported. Replay reads only this.
- No clock is read. `--made-at` (and `--opened-at`) come from the caller; without one, the runner stops and says so
  (exit 2), because a file name needs it.

## 3. The loop record

One format. LOADOUT defines the loop record (`loadout-record/1`, kind `loop`); HUB reads that record and no second
one. This slice adds keys to a step; LOADOUT adopts them in its own schema afterwards. Until it does, a loop file
with these keys is still a `loadout-record/1` loop: read LOADOUT's shipped schema and examples (the sibling
repository, read only) and stay inside what it already serves.

Per step:

| Key | Meaning |
|---|---|
| `id` | the step's name in the loop |
| `phase` | the module token in the registry (`s2t`, `goals`, `plans`, `eval`, `learn`) |
| `hand_in` | list of rules, each resolved against the case at run time (below) |
| `arguments` | list of fixed arguments passed through as given (`--rows-from`, `plans`; `--period`, words) |
| `argument_files` | optional table `{"--supersede": "earlier:plans", "--incorporate": "latest:plans"}`: an option that must NAME a file of the case, and the `hand_in` rule that says which (below) |
| `doer` | `{role, shape}`: who does the work the document describes; `shape` is `person`, `single-agent`, `curated-swarm` or `graph`. HUB records it and shows it under "owed by"; it starts nothing |
| `needs_back` | list: what must be in the case before the NEXT step may run: `outcomes` (every `acts` item of this step's document has an outcome or `not-applicable`: `hub missing` is empty), `ledger` (a filled ledger that passes the form check), `decisions` (no row of this step's document still waits for a decision), or empty |
| `ask` | `{token: true}`: sibling commands the hub may supply. Only `plans` asking `path` (17.10). The command itself comes from the hub's argument or the overlay, never from the loop file |
| `next` | list of step ids allowed after this one; absent means the following step. Used by the agentic and human modes |

`hand_in` rules:

| Rule | Resolves to |
|---|---|
| `own-latest` | this module's newest document in the case, if any |
| `latest:<token>` | the newest document of that module, if any |
| `inputs:<name>` | the file or folder of that name under `inputs/` |
| `catalogues:<token>` or `catalogues:*` | the snapshot(s) under `catalogues/` |
| `records:<kind>` | the folder `records/<kind>/` if it holds anything |
| `ledger:latest`, `ledger:blank` | the newest filled ledger; nothing (the step makes a blank one) |
| `earlier:<token>` | the document before the newest of that module (to be NAMED by an option, give it to `argument_files`) |

- "Newest" is by `made_at`, then by file name. A rule that resolves to nothing hands in nothing; the phase states
  the gap. It is never an error.
- The order handed in is the order of the rules; inside a rule, name order.

`argument_files`:

- The key is an option name: `--` and a plain token (letters, digits, `-`), not one the runner gives itself (`--case`, `--made-at`, `--out`,
  `--context`, `--json`, `--ask`), and not also in `arguments`. The loop reader refuses anything else, naming the step.
- The value is a `hand_in` rule that must resolve to exactly one FILE: the loop reader refuses `records:*`, `catalogues:*` and `ledger:blank`,
  which cannot, and the runner refuses a rule that resolves to nothing, to several files, or to a folder. A refusal of the step is exit 1,
  names the step, the option and the rule, and says what it resolved to; nothing is run and no run record is written (as with the version
  check).
- The runner passes `OPTION <file>`, after the fixed `arguments`, in the order of the table. The file is NOT added to the files handed in; it is
  handed in positionally only if a `hand_in` rule says so. PLANS's supersede needs both (the plan is named twice: `tests/loop/run_loop.py` hands
  the earlier plan in and gives `--supersede` the same plan), so the shipped loop's `plans-3` has `own-latest` and
  `argument_files = { "--supersede" = "latest:plans" }`: at that point the newest plan is cycle 2's, which is what the script supersedes.
- The option must be one the module's `describe --json` lists for its `phase` verb (`arguments`, without the `--`). If the module lists none for
  that verb, the option is accepted and the run record's `notes` say it was not checked. If it lists some and this is not one, the step is
  refused (exit 1) before it is run.
- The run record holds the option and the file in `command.arguments` and the file among the `inputs` (once), so a replay lays it out.
- A bare flag with no file (`arguments = ["--supersede"]`) is still an argument passed through as given.

A loop for the five-module main loop is shipped as an example (`examples/loops/`), with invented content only.

## 4. The runner

    hub loop next CASE [--json]          what is owed next and by whom; changes nothing
    hub loop step CASE --made-at TIME [--step ID [--owed-anyway REASON [--by PRINCIPAL]]] [--ask path=COMMAND] [--context DIR]
    hub loop run CASE --made-at TIME... | --made-at-from FILE [--until ID]

- `next` answers from the case alone: the last run, the loop, and what `needs_back` still lacks. Its answers:
  `run <step>` (nothing is owed), `owed <what> by <doer>` (with the items, from `hub missing`), `done`.
- `step` resolves `hand_in`, runs `<command> phase` for the step's module as a fresh process with `--case`,
  `--made-at`, `--out` the case's `documents/`, files the document, writes the run record, rebuilds the index. With
  `--step` it runs that step if the loop's `next` allows it from where the case stands; otherwise it refuses (exit 1)
  and says what is allowed. **Moving on with something owed is a stated choice.** If work is owed (`needs_back` of the last step) `--step`
  refuses too (exit 1), listing what is owed, unless `--owed-anyway REASON` is given: one printable line of 1 to 200 characters (else exit 2).
  `--by PRINCIPAL` (`person:`, `model:` or `persona:` and a name, as everywhere in the family; else exit 2; only with `--owed-anyway`) says who
  chose. The run record keeps what was owed (`owed`) and `owed_anyway` = `{reason, by, by_is}`; `by` is a stated claim and is not checked, and
  the record says so. `hub case status` shows the last such record under "moved on with work owed". `hub loop run` has no such option and never
  overrides: it stops at what is owed.
- `run` repeats `step` while `next` says `run`. It stops, exit 0, at the first thing owed, and prints it. It takes one
  time per step it may run (`--made-at` repeated, or a file of times); it never invents one.
- How a module's command is found: the registry's token and, beside it, the hub's own table of commands
  (`--commands FILE` or the overlay), e.g. `plans = ["python3", "-m", "planslib"]`. No command comes from a loop file
  or a document. The process is run with no shell, a time limit and an output size limit, and what it prints is read
  as hostile data.
- **Version check.** Before the first step of a `step` or `run` call, the runner asks every module the loop names for
  `describe --json` and compares `part17_revision` and `part17_patch` with its own. Any difference stops the call
  (exit 1) and names each module with what it reported. `--allow-mismatch` is not offered.
- Exit codes: 0 done or stopped at something owed; 1 a check failed, a refusal, a difference in replay; 2 a bad
  argument or an unreadable case; a phase's own exit 3 (a faulted input) is recorded in the run and shown, and the
  loop goes on.

Modes are not switches in this slice: scripted is `run`; a person uses `next` and `step`; an agent uses the same two.
What an agent may choose among is the loop's `next` lists.

## 5. Proof

`tests/loop/` today walks one story through the five real libraries with a script. The proof of this slice is the
same story run through `hub case` and `hub loop` with a shipped loop file: the twelve documents are made, nine of them
byte-identical to `tests/loop/expected/case/` and three differing for the reasons in the note below, `hub case replay` reports identical, `hub loop next` says the right thing at each
stop (outcomes owed after the plan, naming the step with none; the ledger owed after the guide; a decision owed in
cycle 2), and the version check stops a loop when a stand-in module reports another patch. Where the siblings are
not beside the repository the test is skipped with its reason printed.

### Differences from the script's walk

Nine of the twelve documents are byte for byte those of `tests/loop/expected/case/`. Three are not: EVAL 2, PLANS 3 and LEARN 2. The proof
test names, for each, exactly which inputs differ, and nothing else differs but what those inputs write into the document (their rows, and the
data line that holds them). The `--supersede` argument of PLANS 3 is the script's (the same plan, by name); it is no part of the difference.

- **One folder per record kind.** The script keeps the outcomes of cycle 1 and of cycle 2 in two folders (`outcomes`, `outcomes-2`) and hands
  EVAL 2 and PLANS 3 both. The case keeps every record of a kind in one folder (`records/outcomes`, 11 files), and `records:outcomes` hands that
  folder in. EVAL 2 and PLANS 3 therefore name one input folder where the script's name two (a different folder hash and member count).
- **The newest ledger.** `ledger:latest` is the newest filled ledger, so PLANS 3 is handed the ledger of cycle 2; the script hands it the one of
  cycle 1. No rule names an earlier ledger.
- **LEARN's second document rests on EVAL's second.** The ledger of cycle 2 is filled against EVAL 2 of the case, and EVAL 2 differs from the
  script's by its inputs, so LEARN 2 names another EVAL document and another ledger (different hashes; same words).

Why the runner's reading stands: the case is the one source of truth, and a person, an agent and `hub case replay` all read the same
folders. A split of the records by cycle is the doer's bookkeeping, which the loop does not know, and a case that keeps one folder cannot
be wrong about where a record is. Each outcome and issue names the item it is about, by the library, the id and the item's hash, so a record of
cycle 1 does not apply to an item of cycle 2's plan (PLANS 3 says so itself: "a folder none of whose records this module used"); handing the
whole folder in loses nothing and says nothing false. The newest ledger is the latest scoring of the work, which is what a plan that starts
afresh should rest on; asking for an older one is a choice a person can make by giving that ledger a rule of its own, and no rule for it is
added here. The three differences are asserted by name in `tests/test_runner.py`, so none of them can hide another.

## 6. Later in this slice (each its own build, in this order)

1. **EVAL's intent row** (in EVAL): for every piece of work, the intent, the request, the plan's words and the output
   side by side, with `meets intent`, `partly meets intent`, `does not meet intent` and the criteria for each.
   EVAL gives the method; it never scores. Input that fits no schema is carried and shown, never refused.
2. **The orient check (built 2026-12-09: `docs/orient.md`, `docs/running-a-loop.md` section 6).** After records come back, by rule and with reasons printed: does each outcome name
   an item the plan holds; does the item serve a current goal; was a limit crossed; did the work wander onto a superseded plan; are two progress checks in a row `no`. Each finding
   carries the priority of the line of effort its goal sits under, read from the `Rank` row beside the line in the live GOALS document. Low-priority work that wanders is noted and the
   loop goes on; the same on high-priority work is told or asked. Built: `hub orient`, `hub progress new`, `hub case add CASE progress`, `hub loop rules`, `hub decide rules`, the status
   section `direction`, an owed finding in `hub loop next`, and the check run by `hub loop run` itself.
3. **Revision 6: delegated decisions (built 2026-12-09: `docs/revision-6.md`, `docs/adopting.md` section 11).** A decision counts when its maker holds an authority for it. HUB is handed two
   things and computes neither: the current level (one word; none is the lowest) and a list of authorized actions,
   each with the lowest level at which it is allowed and whether the owner is told afterwards or at once; and
   restraints, which override everything. On the list at or above its level: the delegate may. Otherwise: ask first.
   A delegated decision records the level and the entry it was made under. Only a person edits the list.
   Built: `hub case add CASE authority`, the rules `authority:actions` and `authority:level`, `hub decide check` and `hub decide who`, `hub decision new --under`, notices, the status section
   `decided under delegation`, and owed decisions split so that a row a delegate may decide does not stop `hub loop run`.
4. Adapters for doers (a person at a shell, one agent, a group of agents). HUB's core imports no agent framework. **Step 1 built (2026-12-09: `docs/doers.md`,
   `docs/running-a-loop.md` section 7): `hub doer brief` and `hub doer back`, one adapter module per shape in `hublib/doers/`, the `handed out` section of the status page, the
   brief named by `hub loop next`.** It hands files out and reads files back and starts nothing. Launching a doer from the hub, talking to one while it works and splitting work between
   the members of a group are later, behind the list of authorized actions.

Three things ride along with the builds above (approved 2026-12-08):

- **A progress check from inside the work** (with build 2). While doing a phase's work a doer may hand back a
  `phase-progress/1` record: the item it is on, how far along, and its own answer to one question: is this closer to
  the item's goal than at the last check: `yes`, `no` or `cannot tell`, with one line of why. It gates nothing. The
  orient check reads it: two answers of `no` in a row on one item is a finding (`not converging`), weighed by
  priority like any other. A doer that is stuck is expected to change its approach or raise a question (ASQ), and
  asking is never counted against it.
- **Where a decision came from** (with build 3). A decision record gains `origin`: `directed` (its maker decided
  unprompted), `recommended-approved`, `recommended-modified`, `recommended-rejected` (something was recommended to
  the maker, and this is what the maker did with it), or `delegated` (made under an authority). LEARN reports, for a
  case and for each maker, approved / (approved + modified + rejected). A high share is shown as a thing to look
  into, never as a fault: it may mean recommendations pass unexamined.
- **A rule says what checks it** (with builds 2 and 3). Every rule a loop record or an authorized-actions list
  states carries `checked_by`: the name of the check that enforces it, or `nothing`. A rule checked by nothing is
  shown as advisory wherever it is shown. No document may call a rule enforced on the strength of its wording.

The first two ideas and the honest labelling of the third follow the rules folder of the investigators-copilot
project (MIT), reworded for this family.

## 7. Not in this slice

Executing anything, and gates on execution (slice 4). Phase verbs for the other modules. Delivery of notices. A
screen (the workbench shows the case).

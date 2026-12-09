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
      records/outcomes/  records/issues/  records/decisions/  records/proposals/  records/notices/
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
| `hub case status CASE [--json]` | one page: the loop and where it stands; the newest document of each module; what was asked, what is done, what is left (from the newest plan and the outcomes: `hub missing`); what is owed and by whom; open rows that need a person, newest document first |
| `hub case replay CASE --out DIR` | runs every recorded phase command again, in order, into DIR, and compares bytes with the case; exit 0 identical, 1 different (each difference named) |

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
| `earlier:<token>` | the document before the newest of that module (for supersede and incorporate, with the argument naming it) |

- "Newest" is by `made_at`, then by file name. A rule that resolves to nothing hands in nothing; the phase states
  the gap. It is never an error.
- The order handed in is the order of the rules; inside a rule, name order.

A loop for the five-module main loop is shipped as an example (`examples/loops/`), with invented content only.

## 4. The runner

    hub loop next CASE [--json]          what is owed next and by whom; changes nothing
    hub loop step CASE --made-at TIME [--step ID] [--ask path=COMMAND] [--context DIR]
    hub loop run CASE --made-at TIME... | --made-at-from FILE [--until ID]

- `next` answers from the case alone: the last run, the loop, and what `needs_back` still lacks. Its answers:
  `run <step>` (nothing is owed), `owed <what> by <doer>` (with the items, from `hub missing`), `done`.
- `step` resolves `hand_in`, runs `<command> phase` for the step's module as a fresh process with `--case`,
  `--made-at`, `--out` the case's `documents/`, files the document, writes the run record, rebuilds the index. With
  `--step` it runs that step if the loop's `next` allows it from where the case stands; otherwise it refuses (exit 1)
  and says what is allowed.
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
same story run through `hub case` and `hub loop` with a shipped loop file: the twelve documents are byte-identical
to `tests/loop/expected/case/`, `hub case replay` reports identical, `hub loop next` says the right thing at each
stop (outcomes owed after the plan, naming the step with none; the ledger owed after the guide; a decision owed in
cycle 2), and the version check stops a loop when a stand-in module reports another patch. Where the siblings are
not beside the repository the test is skipped with its reason printed.

## 6. Later in this slice (each its own build, in this order)

1. **EVAL's intent row** (in EVAL): for every piece of work, the intent, the request, the plan's words and the output
   side by side, with `meets intent`, `partly meets intent`, `does not meet intent` and the criteria for each.
   EVAL gives the method; it never scores. Input that fits no schema is carried and shown, never refused.
2. **The orient check**: after records come back, by rule and with reasons printed: does each outcome name an item
   the plan holds; does the item serve a current goal; was a limit crossed. Each finding carries the priority of the
   line of effort its goal sits under. Low-priority work that wanders is noted and the loop goes on; the same on
   high-priority work is told or asked.
3. **Revision 6: delegated decisions.** A decision counts when its maker holds an authority for it. HUB is handed two
   things and computes neither: the current level (one word; none is the lowest) and a list of authorized actions,
   each with the lowest level at which it is allowed and whether the owner is told afterwards or at once; and
   restraints, which override everything. On the list at or above its level: the delegate may. Otherwise: ask first.
   A delegated decision records the level and the entry it was made under. Only a person edits the list.
4. Adapters for doers (a person at a shell, one agent, a group of agents). HUB's core imports no agent framework.

## 7. Not in this slice

Executing anything, and gates on execution (slice 4). Phase verbs for the other modules. Delivery of notices. A
screen (the workbench shows the case).

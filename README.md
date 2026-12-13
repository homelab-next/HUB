# HUB

HUB: Human-agent Unified Broker. Apache-2.0. Python 3.11 or later, standard library only; the package is `hublib`, the command is `hub`.

HUB is the family's orchestrator. It holds the shared phase-document contract and its checker, the registry of every module, the case folder and the loop runner, and the record of who decided. It is for an operator who wants to run the family's modules in a loop over a case, or an author who wants a library to follow the contract.

**Status: built: the shared phase-document piece and its checker (slice 1), the case and the loop runner (slice 2), decisions (slice 3), the executor (slice 4, `docs/executor.md`) and the proof that a person decided (part 19, `docs/part-19.md`). Not built: any real adapter. The adapters listed in `examples/adapters/` are stand-ins that act on nothing; a real one needs a second owning account and a key register. HUB starts something only through a program the operator lists in the table of adapters.** The points the contract left open and how they were settled are in `docs/notes.md`. Package version 0.1.0. Today only the five modules of the main loop (Strat2Task, GOALS, PLANS, EVAL and LEARN) have the `phase` verb the runner calls; HUNT, CLEAR, HARDEN and ASSESS do not yet.

## Try it

From a checkout. `hub` is the installed command (`pip install .`); without installing, run `python3 -m hublib` in its place.

```sh
hub registry strat2task
hub check hublib/data/examples/case/NOTES_20261215T090000Z.md
hub case status examples/cases/demo
hub loop next examples/cases/demo
hub loop run examples/cases/demo --dry-run
hub check no-such-file.md  # exit 2
```

They print the registry entry of Strat2Task; `ok` (a phase document that passes the checker); the state of an invented case; `run s2t-1` (the next step); `would run s2t-1: s2t phase, handed 0 input(s)` (a dry run changes nothing); and `hub: there is no file no-such-file.md`. Exit codes are the family's: 0 done; 3 done with a note; 1 refused or a failed check; 2 input it does not know. With `--json` a command prints one `library-answer/1` and nothing else, and no failure is a traceback. Every command, with its exit, is in `docs/commands.md`.

## The commands

| Command | What it does |
|---|---|
| `hub registry [TOKEN]` | print the registry: every module, its command, item kinds, ID shapes and schemas |
| `hub check`, `hub show` | check a phase document; show it |
| `hub outcome new`, `issue new`, `decision new`, `proposal new`, `progress new` | print a blank record, filled in for the item |
| `hub record check`, `hub decide check`, `hub decide who`, `hub missing` | check a filled record; check or name who made a decision; list the items no outcome names |
| `hub case new`, `add`, `index`, `status`, `replay` | make and read a case folder |
| `hub loop next`, `step`, `run`, `rules` | say what is next, run one step or the loop, show which rules are checked |
| `hub orient` | check that the case is still pointed at what was asked |
| `hub doer brief`, `back` | write what a step hands a doer as files; say what came back |
| `hub exec adapters`, `launch`, `act`, `run`, `status`, `stop`, `who`, `form`, `replay` | the executor: one call of one adapter verb, behind a gate |
| `hub describe --json` | what the library is, for tools |

## What it does not do

The verbs of slice 1 write no file; a form is printed for a person to fill. Only `hub case`, `hub loop` and `hub exec` write, and only into a case folder. HUB opens no network connection and reads no clock: every time is one you give. It calls a program only to run a module's `phase` command from the operator's own table, or an adapter the operator lists; each call is one call, never waited on, polled or tried again.

## Where it sits in the family

HUB is the interface between the phase modules and the rest of the ecosystem; every module runs from its own copy, and only the loop needs HUB with the five modules of the main loop beside it. Which repository is which, and what to copy for which job, is `docs/family.md`.

## Read more

- `docs/commands.md`: every command, the doer hand-off, the executor, the private folder
- `docs/parts.md`: what each part of `hublib` is
- `docs/adopting.md`: how a library adopts the contract, in five steps and in full
- `docs/running-a-loop.md`: a walk-through of a loop over a case
- `docs/doers.md`, `docs/executor.md`, `docs/part-19.md`, `docs/orient.md`: the hand-off to a doer, the executor, the proof that a person decided, the orient check
- `docs/contract.md`, `docs/contract-17.md`, `docs/decisions.md`, `docs/notes.md`: the contract, the rulings, the points settled
- `docs/outline.md`, `docs/slice-2.md`, `docs/revision-6.md`: the outline and the designs it was built from
- `docs/family.md`, `docs/testing.md`: the family, and how the tests run

Tests: `python3 -m unittest discover -t . -s tests`.

Before a push: `tools/check` (the privacy scan, the copies, the suite).
Pre-push hook: `tools/install-prepush-hook.sh`.

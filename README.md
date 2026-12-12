# HUB

HUB: Human-agent Unified Broker. Apache-2.0. Python standard library only; the package is `hublib`, the command is `hub`.

**Status: built: the shared phase-document piece and its checker (slice 1), the case and the loop runner (slice 2), decisions (slice 3), the executor (slice 4, `docs/executor.md`) and the proof that a person decided (part 19, `docs/part-19.md`). Not built: any real adapter. The adapters listed in `examples/adapters/` are stand-ins that act on nothing; a real one needs a second owning account and a key register. HUB starts something only through a program the operator lists in the table of adapters.**

The phase modules of the family (HUNT, CLEAR, HARDEN, ASSESS, Strat2Task, GOALS, PLANS, EVAL, LEARN and the rest) are functions: documents in,
one Markdown document out, for an operator or an agent to act on. Today only the five modules of the main loop (Strat2Task, GOALS, PLANS, EVAL and LEARN) have the `phase` verb the runner calls; HUNT, CLEAR, HARDEN and ASSESS do not yet, and the registry lists them without one. HUB is the interface between them and the rest of the ecosystem. Slice 1
is the one shared piece every phase module uses, and the way to test that a module uses it properly. The outline is `docs/outline.md`; the
specification this slice is built from is part 17 of the family contract, `docs/contract-17.md` (parts 1 to 16 are `docs/contract.md`).
Where the contract was silent or could not be built as written, the designer's rulings are in `docs/decisions.md` and the points settled are in the one table of `docs/notes.md`.

What slice 1 holds (and slice 2 adds the rows below it; slices 3 and 4 and part 19 are described in the pages named in the status line):

| Part | What it is |
|---|---|
| `hublib/phasedoc.py` | make, render, read and check a `phase-document/1`; compare two; name and write the file |
| `hublib/records.py` | the four records written back: outcome, issue, proposal, decision; a blank form, a reader, a form check |
| `hublib/inputs.py` | what may be handed in (17.4): sort, hash, match a proposal to a line of the owner's text |
| `hublib/registry.py` | every module of the family: token, aliases, package, command, item kinds, ID shapes, schemas |
| `hublib/lint.py` | the independent checker, written from the contract text alone: the oracle of the kit (`python3 -m hublib.lint FILE [INPUT ...] [--registry FILE]`) |
| `hublib/conformance.py` | the kit a library runs against its own `phase` command; every document it makes is judged by the checker |
| `hublib/case.py`, `loop.py`, `handin.py`, `owed.py`, `runner.py`, `status.py`, `casecli.py` | the case folder, the loop record, what a step is handed, what is owed, the runner that calls each module's `phase` command, the status page (`docs/slice-2.md`, `docs/running-a-loop.md`) |
| `hub` | check a document, show it, print the blank forms (filled in for the item), list the items no outcome names, check a filled record, print the registry |

The verbs of slice 1 write no file; a form is printed for a person to
fill. Only `hub case`, `hub loop` and `hub exec` write, and only into a case folder.

Which repository is which, and what to copy for which job, is `docs/family.md`: every module runs from its own copy, and only the loop needs HUB with the five modules of the main loop beside it.

## Use

Every command below runs from a checkout; the examples are an invented case made by running the code (`tests/make_examples.py`). `hub` is the installed command (`pip install .`);
from a checkout without installing it, run `python3 -m hublib` in its place (`python3 -m hublib registry`).

```sh
hub registry
hub registry strat2task
hub check hublib/data/examples/case/NOTES_20261215T090000Z.md
hub check hublib/data/examples/case/NOTES_20261215T090000Z.md hublib/data/examples/case/owner.txt hublib/data/examples/case/hub hublib/data/examples/case/NOTES_20261208T090000Z.md hublib/data/examples/case/proposals hublib/data/examples/case/lessons --json
hub show hublib/data/examples/case/NOTES_20261215T090000Z.md
hub outcome new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-002
hub decision new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-001
hub issue new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-001
hub decide check hublib/data/examples/case/hub/decision-2.toml hublib/data/examples/case/NOTES_20261215T090000Z.md  # exit 0 counts, 1 does not
hub decide who hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-001
hub missing hublib/data/examples/case/NOTES_20261215T090000Z.md hublib/data/examples/case/hub  # exit 3: the items an operator can act on that no outcome names
hub issue new
hub proposal new hublib/data/examples/case/owner.txt 2 --library notes
hub record check hublib/data/examples/case/hub/outcome-1.toml
hub record check hublib/data/examples/case/hub/decision-1.toml
hub describe --json
hub case status examples/cases/demo
hub loop next examples/cases/demo
hub loop step examples/cases/demo --dry-run
hub loop run examples/cases/demo --dry-run
hub orient examples/cases/demo --made-at 2026-12-09T09:00:00Z --dry-run
hub progress new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-001
hub loop rules examples/loops/main-loop.toml
hub exec adapters   # the table of adapters (--adapters FILE): none is listed here, so nothing can be started
hub exec launch examples/cases/demo --made-at 2026-12-09T09:00:00Z --dry-run   # exit 1: no launcher is listed; a dry run starts nothing and writes nothing
hub exec act examples/cases/demo --action action.isolate-workstation --reason "an intruder is active" --by model:helper --as-role incident-responder --made-at 2026-12-09T09:00:00Z --dry-run   # exit 1
hub exec launch examples/cases/exec-demo --made-at 2026-12-13T12:00:00Z --adapters examples/adapters/adapters.toml --dry-run   # a dry run starts nothing and writes nothing
hub exec run examples/cases/exec-demo req-bfe0d2f79cb0 --made-at 2026-12-13T12:00:00Z --adapters examples/adapters/adapters.toml --dry-run
hub exec status examples/cases/exec-demo exe-8c18522afdbe
hub exec stop examples/cases/exec-demo exe-8c18522afdbe --made-at 2026-12-13T12:00:00Z --by person:owner --adapters examples/adapters/adapters.toml --dry-run
hub exec who examples/cases/exec-demo req-bfe0d2f79cb0
hub exec form examples/cases/exec-demo req-bfe0d2f79cb0
hub exec replay examples/cases/exec-demo --dry-run
hub doer brief examples/cases/demo --made-at 2026-12-09T09:00:00Z --dry-run   # exit 3: nothing is owed yet
hub doer back examples/cases/demo examples/loops --made-at 2026-12-09T09:00:00Z --dry-run   # exit 3
hub case new --store examples --id demo-2 --loop examples/loops/main-loop.toml --opened-at 2026-12-09T09:00:00Z --dry-run
hub case add examples/cases/demo inputs examples/loops --dry-run
hub case index examples/cases/demo --dry-run
hub case replay examples/cases/demo --out replay-out --dry-run
hub check no-such-file.md  # exit 2
python3 -m hublib.lint hublib/data/examples/case/NOTES_20261215T090000Z.md --registry hublib/data/registry.toml
```

A loop is run over a case: see `docs/running-a-loop.md` for a walk-through with the shipped loop (`examples/loops/main-loop.toml`). The schemas of
a case, a run and the index (`hub-case/1`, `hub-run/1`, `hub-index/1`) are at the end of `docs/contract.md`.

A step is handed to a doer as files and taken back as files (`docs/doers.md`): `hub doer brief CASE --made-at TIME` writes `briefs/<step>_<time>/` (one
page, the blank forms, the data as `hub-brief/1`, copies of the document and the loadout); `hub doer back CASE FOLDER --made-at TIME` says, file by file, what it
did with what came back. Nothing launches, calls or runs a doer: whoever holds the brief starts the work. The two records (`hub-brief/1`, `hub-back/1`) are at the end
of `docs/contract.md`; "Handing a step to a doer" in `docs/running-a-loop.md` shows both pages as printed.

The executor (`docs/executor.md`) starts a doer or does one action on a real system, and only through a program the operator lists in the hub's own table of adapters
(`--adapters FILE`; never a loop file, a document or a list). Each call is ONE call of one verb of one adapter: the hub never waits for it, polls it or tries it again.
`hub exec launch` and `hub exec act` make a request and ask the gate (a person's decision, or a delegate's under an entry of the list of authorized actions, a level and
the brake); on a go, `hub exec run` makes the call and writes `hub-exec/1`, the answer as it was printed and what came back. `status --ask` and `stop` call a launcher once
and write an event; `hub doer back --launch EXE` takes what a launch wrote back as any other hand-in; `hub loop run --launch` launches at the stop, then stops;
`hub exec replay CASE --out DIR` makes every record again without calling an adapter and compares byte for byte. `examples/adapters/` holds a stand-in that acts on nothing,
a table that lists it and `examples/cases/exec-demo`, which `tests/make_exec_example.py` makes by running the code. The records are at the end of `docs/contract.md`.

Exit codes are the family's: 0 done; 3 done with a note (a hand-edited text, for example); 1 refused or a failed check; 2 input it does not know.
With `--json` a command prints one `library-answer/1` and nothing else, and no failure is a traceback.

### The private folder

Where a command takes `--context DIR`, the folder `FAMILY_PRIVATE_DIR` names is the fallback (the argument wins; one helper, `hublib/private.py`,
reads the variable). Only its `hub/` subfolder is read, as before: `commands.toml`, `adapters.toml`, `keys.toml`. A phase module run by the loop is handed
the folder with `--context`. With the variable unset or empty every output is what it was.

## How a library adopts the contract in five steps

1. Add the verb `<command> phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json]`. A verb you already have for this
   stays as another name.
2. Read the inputs with `hublib.inputs.read_all(paths)`: it sorts every path into a kind of 17.4, hashes it, never raises for a bad one, and
   lists what it could not use. Build your items from the owner's proposals and your siblings' documents, never from prose.
3. Hand your data (a dict with the keys of 17.3) to `hublib.phasedoc.prepare` and `make`. It writes the text from the data, the hashes and the
   block. Compute `changes` with `phasedoc.diff` and give each row a cause. Write with `phasedoc.write`; it never overwrites.
4. Say what you are in `describe --json` under `phase` (17.7). `hublib.describe.PHASE_KEYS` lists what it must hold.
5. Run the kit: `hublib.conformance.run(command, inputs, work, changed=...)`. Every rule must be `ok`. `docs/adopting.md` has the details and
   the reference module the kit is proved on (`tests/conformance/refmod.py`).

## Tests

`python3 -m unittest discover -t . -s tests`. See `docs/testing.md`.

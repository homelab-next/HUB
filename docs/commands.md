# Using the commands

Every command HUB shows, with the exit each gives. `tests/test_docs.py` runs every `hub ...` line of the block below, and of the README.

## Every command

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

## The private folder

Where a command takes `--context DIR`, the folder `FAMILY_PRIVATE_DIR` names is the fallback (the argument wins; one helper, `hublib/private.py`,
reads the variable). Only its `hub/` subfolder is read, as before: `commands.toml`, `adapters.toml`, `keys.toml`. A phase module run by the loop is handed
the folder with `--context`. With the variable unset or empty every output is what it was.

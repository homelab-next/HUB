# The parts of HUB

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

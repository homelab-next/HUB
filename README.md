# HUB

HUB: Human-agent Unified Broker. Apache-2.0. Python standard library only; the package is `hublib`, the command is `hub`.

**Status: slice 1 of 4 (the spine). It takes no action. It runs no loop and executes nothing.**

The phase modules of the family (HUNT, CLEAR, HARDEN, ASSESS, Strat2Task, GOALS, PLANS, EVAL, LEARN and the rest) are functions: documents in,
one Markdown document out, for an operator or an agent to act on. HUB is the interface between them and the rest of the ecosystem. Slice 1
is the one shared piece every phase module uses, and the way to test that a module uses it properly. The outline is `docs/outline.md`; the
specification this slice is built from is part 17 of the family contract, `docs/contract-17.md` (parts 1 to 16 are `docs/contract.md`).
Where the contract was silent or could not be built as written, the designer's rulings are in `docs/decisions.md` and the points settled are in the one table of `docs/notes.md`.

What slice 1 holds:

| Part | What it is |
|---|---|
| `hublib/phasedoc.py` | make, render, read and check a `phase-document/1`; compare two; name and write the file |
| `hublib/records.py` | the four records written back: outcome, issue, proposal, decision; a blank form, a reader, a form check |
| `hublib/inputs.py` | what may be handed in (17.4): sort, hash, match a proposal to a line of the owner's text |
| `hublib/registry.py` | every module of the family: token, aliases, package, command, item kinds, ID shapes, schemas |
| `hublib/lint.py` | the independent checker, written from the contract text alone: the oracle of the kit (`python3 -m hublib.lint FILE [INPUT ...] [--registry FILE]`) |
| `hublib/conformance.py` | the kit a library runs against its own `phase` command; every document it makes is judged by the checker |
| `hub` | check a document, show it, print the blank forms (filled in for the item), list the items no outcome names, check a filled record, print the registry |

What it does not hold: the loop runner and the case (slice 2), decisions (slice 3), the executor (slice 4). No `hub` command writes a file; a
form is printed for a person to fill.

## Use

Every command below runs from a checkout; the examples are an invented case made by running the code (`tests/make_examples.py`).

```sh
hub registry
hub registry strat2task
hub check hublib/data/examples/case/NOTES_20261215T090000Z.md
hub check hublib/data/examples/case/NOTES_20261215T090000Z.md hublib/data/examples/case/owner.txt hublib/data/examples/case/hub hublib/data/examples/case/NOTES_20261208T090000Z.md hublib/data/examples/case/proposals hublib/data/examples/case/lessons --json
hub show hublib/data/examples/case/NOTES_20261215T090000Z.md
hub outcome new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-002
hub decision new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-001
hub issue new hublib/data/examples/case/NOTES_20261215T090000Z.md NOTE-001
hub missing hublib/data/examples/case/NOTES_20261215T090000Z.md hublib/data/examples/case/hub  # exit 3: the items an operator can act on that no outcome names
hub issue new
hub proposal new hublib/data/examples/case/owner.txt 2 --library notes
hub record check hublib/data/examples/case/hub/outcome-1.toml
hub record check hublib/data/examples/case/hub/decision-1.toml
hub describe --json
hub check no-such-file.md  # exit 2
python3 -m hublib.lint hublib/data/examples/case/NOTES_20261215T090000Z.md --registry hublib/data/registry.toml
```

Exit codes are the family's: 0 done; 3 done with a note (a hand-edited text, for example); 1 refused or a failed check; 2 input it does not know.
With `--json` a command prints one `library-answer/1` and nothing else, and no failure is a traceback.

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

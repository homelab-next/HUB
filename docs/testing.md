# Testing

    python3 -m unittest discover -t . -s tests

The whole suite takes about a minute. Standard library only. Set `PYTHONDONTWRITEBYTECODE=1` to leave no `__pycache__`.

| File | What it holds |
|---|---|
| `test_phasedoc.py` | each rule of 17.3, 17.5, 17.6 and 17.8 on the shared piece: the order, the legend, the tables, hashes only in section 8, the item hash, the data hash, hand edits, `diff`, `verify_changes`, the file name, never overwriting |
| `test_records.py` | the four records: the blank forms, the reader, the form checks, a model's decision counts for nothing, an item found by its ID after it was reworded |
| `test_inputs.py` | every row of the table of 17.4, `built_from`, a proposal matched by file name and line text, not handed in is not taken back |
| `test_registry.py` | the registry; and, where a sibling is beside this repository, that its `describe --json` says what the registry says (skipped where it is not; nothing is written there) |
| `test_conformance.py`, `test_refmod.py` | the kit passes the reference module and catches every rule broken on purpose; the reference module across cycles |
| `test_examples.py` | the shipped examples are byte for byte what `tests/make_examples.py` makes by running the code, and pass the checker |
| `test_cli.py`, `test_contract.py` | the command (exit codes, the envelope, no traceback); the family's shared contract test, copied unchanged |
| `test_rulings.py` | one test for each ruling of 2026-12-08 (`docs/decisions.md`): the library and the checker both follow the contract text |
| `test_two_checkers.py` | `phasedoc.check` and `hublib.lint` agree on problem-or-not: the examples, the reference module, its twenty-one broken variants, a seeded generator of documents with one-break mutations (`HUB_TWO=N`, `HUB_TWO_START=K`), and mutated documents from the fuzz |
| `test_lint*.py`, `lintdata.py` | the independent checker against documents built by hand from the contract, a break of each rule, and every leaf of each document changed one at a time |
| `test_fuzz.py` | a seeded fuzz of hostile input through `parse`, `check`, the record readers, the inputs reader and the command |
| `test_exec_*.py`, `tests/exec/` | the executor: records, table, adapters (the one module that starts a process), the pure request, the gate against an independent oracle, run, launch, telling, replay, `loop run --launch` and the example; every adapter is the stand-in of `examples/adapters/standin.py`, which acts on nothing |
| `test_docs.py` | every command of the README and of `docs/commands.md` runs with the exit it says; the docs name what they must |
| `test_privacy.py`, `test_tmp_hygiene.py` | no private data in any file or in the history; no test makes or removes a folder except through `tests/support.py` |

**The fuzz.** `HUB_FUZZ=N` sets the number of rounds (default 10000, about ten seconds); `HUB_FUZZ_START=K` the first seed. The same seed always gives the
same input. For a longer hunt: `HUB_FUZZ=100000 HUB_FUZZ_START=50000 python3 -m unittest tests.test_fuzz`.

**Temporary folders.** Every test that needs a folder gets it from `tests/support.py` (`tmp(self)`; `lintdata.tmp` is the same function), which removes it by its exact path when the
test ends. `TMPDIR` names where they go; the default is the memory-backed temporary place where there is one, else the system default. `test_tmp_hygiene.py` fails if any other test imports
`tempfile`, removes a tree, or names a temporary place, and runs a slice of the suite with `TMPDIR` pointing at an empty folder and checks it is empty after.

**The examples.** `python3 -m tests.make_examples FOLDER` makes the case folder by running the reference module (the folder must not exist). To
refresh the shipped ones after a change to the renderer, make them into a new folder and replace `hublib/data/examples`; the test then holds them.

**The executor example.** `python3 -m tests.make_exec_example FOLDER` makes `examples/cases/exec-demo` by running the code with the stand-in adapter (the folder must not exist); `test_exec_example.py` holds the shipped one byte for byte.

**The contract test.** `tests/test_contract.py` is the family's file, unchanged but for its `RUN` and `MCP` lines (HUB has no MCP server).
`CONTRACT_WRITE_SHAPES=1` rewrites `tests/contract_shapes.json`; commit it. A key that goes away or changes type fails until the schema's number goes up.

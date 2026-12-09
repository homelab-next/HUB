# The loop, end to end, on the five real libraries (third walk)

One invented story walked through Strat2Task, GOALS, PLANS, EVAL and LEARN, twice round, with the four real catalogues (HUNT, HARDEN, ASSESS, CLEAR). Every command is a fresh process of the real library, with `--case C-LOOP` and a fixed `--made-at`. Nothing in the siblings was written or patched. The walk is `tests/loop/run_loop.py` (`python3 tests/loop/run_loop.py --out DIR`), the test is `tests/test_loop.py`, the committed result is `tests/loop/expected/`. This is the report of the THIRD walk: all five libraries are now at patch 5.2 of part 17 (`docs/decisions.md`, "Revision 5.2 of part 17, 2026-12-08"); the second walk had them at 5.1 and five tests were expected failures. The earlier reports are in this file's history (`git log -- tests/loop/REPORT.md`) and the first walk is compared with this one in (g). A length or a screen count is only reported.

Result in one line: the loop closes. LEARN's proposal for PLANS (`PRP-0001`, "Add to the prerequisites of STEP-0001: There is no runbook for removing a scheduled task.") is accepted by `person:owner` on LEARN's document with `hub decision new`, and the cycle-2 plan holds `LIM-0005` as `added`, cause `{kind: decision, id: dec-c2-owner}`, with the lesson in `also`. A `model:helper` decision about the other proposal (`PRP-0002`, plan first) is read `counts-for-nothing` and its proposal still waits: it is the ONE row under "Needs a person" in the cycle-2 plan. LEARN's 10 leads and looks are `read` rows with effect `noted` and appear under "For your attention" (10 lines); Strat2Task's cycle-2 document makes no task from its 6 leads. The replay is byte for byte (12 of 12 documents and every record). 39 tests in `tests/test_loop.py`: all 39 hold, none is an expected failure.

## The story, and where its inputs come from
- `story/strategy/` is Strat2Task's own shipped example (`examples/cycle1/strategy`), copied; the person is renamed `lead-1`; one effect (`E-03`) and one task (`T-06`) were added, so there are 3 goals and 9 steps. `records/confirm.toml` is written with the library's own function (`s2t confirm` refuses to run unless a person is at a terminal) for every record but one. `T-07` ("Review the logons of new local accounts on workstations once a week") is a record Strat2Task only SUGGESTS: no confirmation, no effect above it, so it is `proposed` in cycle 1 and nothing relies on it. In cycle 2 a person confirms it with a `phase-decision/1` on Strat2Task's own document (`hub decision new S2T-DOCUMENT T-07`, `by` `person:lead-1`); `s2t-2` lists it as `added`, cause the decision.
- `story/lines/` and `story/authorities/` are GOALS's shipped example inputs. `story/limits.toml` is PLANS's shipped one with `max_steps_per_goal` raised from 2 to 3.
- The catalogues are the four `catalogue --json` outputs, made fresh each walk, handed in positionally everywhere (Strat2Task three, PLANS four).
- Everything else is written by the walk. What a person or agent does in real use, and the walk does instead: fills `result`, `what`, `evidence`, `by`, `made_at` and the `[[values]]` of each form (the form fills its own `id`, `item`, its hash and `document`); scores the ledger (stand-in scorer, copies each outcome's result, `unknown` where nothing was handed in, `no-value` for an unmeasured measure, `row_sha256` as well as `item_sha256`); makes three decisions with `hub decision new`; writes the owner's records. A third issue (`blocked`, against the partly done step) gives LEARN a second proposal for the model's decision.
- EVAL is called with `--rows-from plans` (17.9, H6): the plan's steps are the work to score; the tasks behind them are not scored again.

## (a) The walk
Every command exited 0 or 3 (3 only for `hub missing`). `hub record check` (17 times), `eval ledger new` and `eval check` are left out. Columns: lines / items / gaps / assumptions / rows of section 2 (a row, or a line under "For your attention").

| Step | Command (shortened) | Exit | Document | Lines | Items | Gaps | Assum. | Person |
|---|---|---|---|---|---|---|---|---|
| 1 | `s2t phase STRATEGY CATALOGUE x3` | 0 | S2T_20261210T090000Z.md | 82 | 14 | 1 | 0 | 2 |
| 2 | `goals phase S2T LINES AUTHORITIES --period ...` | 0 | GOALS_20261211T090000Z.md | 65 | 7 | 0 | 4 | 0 |
| 3 | `plans phase GOALS S2T CATALOGUE x4 LIMITS` | 0 | PLANS_20261212T090000Z.md | 107 | 13 | 0 | 2 | 0 |
| 4 | 8 outcomes and 3 issues on the library's form, each checked; `hub missing PLAN OUTCOMES` | 3 | (records) | | | | | |
| 5 | `eval phase PLANS S2T OUTCOMES ISSUES --rows-from plans`; ledger new; fill; check | 0 | EVAL_20261217T090000Z.md | 167 | 39 | 4 | 2 | 4 |
| 6 | `learn phase LEDGER GUIDE ISSUES PLANS` | 0 | LEARN_20261218T090000Z.md | 137 | 23 | 5 | 3 | 6 |
| 7 | three decisions: owner and model about two lessons in LEARN's document, a person's confirmation of `T-07` in Strat2Task's | 0 | (records) | | | | | |
| 8 | `s2t phase S2T1 STRATEGY LEARN LEDGER DECISIONS CATALOGUE x3` | 0 | S2T_20261222T090000Z.md | 112 | 14 | 1 | 0 | 7 |
| 9 | `goals phase GOALS1 S2T2 LINES AUTHORITIES LEARN` | 0 | GOALS_20261222T100000Z.md | 74 | 7 | 0 | 3 | 0 |
| 10 | `plans phase PLANS1 GOALS2 S2T2 CATALOGUE x4 LIMITS OUTCOMES LEDGER LEARN DECISIONS` | 0 | PLANS_20261222T110000Z.md | 189 | 15 | 0 | 2 | 11 |
| 11 | 3 outcomes; `eval phase` with the earlier ledger and guide; ledger 2 | 0 | EVAL_20270105T090000Z.md | 188 | 40 | 3 | 2 | 3 |
| 11 | `learn phase` with its own earlier document | 0 | LEARN_20270106T090000Z.md | 141 | 24 | 4 | 3 | 3 |
| 12 | `goals phase` on changed lines | 0 | GOALS_20261223T100000Z.md | 82 | 9 | 0 | 3 | 0 |
| 12 | `plans phase --supersede PLANS2` | 0 | PLANS_20261223T110000Z.md | 158 | 9 | 0 | 2 | 11 |
| 13 | the whole walk again into a second folder | | 12 of 12 documents and every record byte-identical | | | | | |

`hub missing` after step 4 named exactly `STEP-0003`, the step with no outcome. In cycle 2 the owner's decision made `LIM-0005` ("STEP-0001 waits for: There is no runbook for removing a scheduled task."); `s2t-2` lists `T-07` as `added` (cause `dec-c2-confirm`).

## (b) What still does not fit, most important first
1. **Nothing picks the plan as the work to score.** `--rows-from plans` is a person's choice. Without it EVAL counts a task and the step that plans it twice (15 rows where this walk has 9); 17.9 says so and the assumption names the modules.
2. **`--period` exists only in GOALS, and each command takes a different list of earlier documents** (PLANS ten arguments in cycle 2: the plan, GOALS, Strat2Task, four catalogues, limits, outcomes, ledger, LEARN, decisions); the person chooses every list and nothing checks it is the right one.
3. **A record with no effect above it stays a gap after a person confirms it.** `GAP-parent-effect` (for a person) is in both Strat2Task documents. It is the price of the suggested record `T-07` having no parent: a task under an effect changes the hash of every step that rests on that effect, done ones included, so none was chosen.
4. **Decisions and catalogues set aside still make rows.** PLANS's cycle-2 plan has 3 `unused` rows (the ASSESS catalogue, the confirmation of `T-07` as "a decision about another module", the model's decision) and the supersede plan has 5.
5. **A lesson can be retired in LEARN and still wait in the plan.** `PRP-0002` is `retired` in learn-2 (STEP-0007 is done in cycle 2) and is still the one row waiting in plans-2, which was made from learn-1. Nothing tells the person that the proposal no longer applies; the walk hands learn-2 to no module.
6. **Small ones in LEARN's cycle-2 document.** A new lead (`LED-0015`) is listed before `LED-0009`, so the rows are not in id order; "1 issues for plans name no library item" says "1 issues"; `GAP-why-no-value` is one row naming nine measures.
7. **A change to the shared spine must reach all five libraries before the loop passes again** (observation, no fix proposed). GOALS and EVAL, while at patch 1, could not match the hash of a patch-2 document. Nothing today tells a hub that two modules are on different patches before it runs them.

## (c) What a person must still do by hand between the steps
- Run four `catalogue --json` commands, keep the files, hand them in positionally (Strat2Task three, PLANS four, the others none).
- Run `s2t confirm` at a terminal for each strategy record (an agent is refused); a record Strat2Task only suggests can be confirmed with `hub decision new S2T-DOCUMENT ID` and the decision handed to the next call.
- Write the line and authority records for GOALS, say `--period` in words, write the limits record for PLANS.
- For each outcome run `plans outcome new PLAN STEP` and fill `result`, `what`, `evidence`, `by`, `made_at` and any `[[values]]` by hand (the form fills `id`, `item`, its hash and `document`: no `# id` line to uncomment, no hash to copy). For each issue `plans issue new PLAN [STEP]` and fill `kind`, `what`, `by`, `made_at` (an issue with no item has no `id`). Here 8 outcomes and 3 issues in cycle 1, 3 outcomes in cycle 2, each checked with `hub record check`.
- Ask `hub missing PLAN OUTCOMES` which steps have no outcome yet (before: read the plan's data block). It says nothing about why.
- Score the ledger: 9 item rows and 9 measure rows, each a word, a reason for three words, objectives with the rows read. The walk fakes it.
- For a decision: find the lesson in LEARN's document (its `Change` and `About` rows say what it asks), run `hub decision new LEARN-DOCUMENT LESSON-ID`, fill `decision`, `by`, `made_at`, hand the folder to the module the lesson is for.
- Choose for every command which earlier documents to hand in, and say `--rows-from plans` to EVAL.
- Give `--case`, `--made-at` (14 different times) and `--out` every time, and keep every document in one folder; for the supersede run pass `--supersede FILE` (the plan is named twice).

**What the runner of slice 2 now removes, and what is left (`tests/test_runner.py`, `docs/running-a-loop.md`).** Removed: the choice, for every command, of which earlier documents to hand in (the `hand_in` rules of `examples/loops/main-loop.toml` say it once); the plumbing of `--case`, `--out` and one folder for every document (the case); `--period`, `--rows-from plans` and `--supersede` (arguments in the loop file); the four `catalogue --json` files are handed in once (`hub case add CASE catalogues`) and resolved by rule; the question which step has no outcome (`hub loop next` asks `hub missing` at each stop and names the step); the order of the calls, and the check that no module is on another revision or patch (a stand-in reporting patch 3 stops the loop, exit 1, naming it); the replay (`hub case replay` runs every recorded command again and names each file that differs). What remains by hand: running `s2t confirm`; writing the line, authority and limits records; filling the outcome and issue forms and the ledger, and the decisions; handing each of them in with `hub case add`; giving one time for every step; and two things the runner could not say: it keeps every record of a kind in ONE folder, so EVAL 2 and PLANS 3 (and LEARN 2, which rests on EVAL 2) are not byte for byte the script's documents (9 of 12 are), and no rule names an earlier ledger, so PLANS 3 is handed the ledger of cycle 2 and not that of cycle 1; a person who wants the script's exact inputs has no way to say so in a loop file.

## (d) Carry-forward with the same hash (legend items left out)
| Module | Cycle 1 to 2 | Notes |
|---|---|---|
| Strat2Task | 12 of 12, 100% | one `changes` row: `T-07` added by the person's decision |
| GOALS | 7 of 7, 100% | no `changes` |
| PLANS | 13 of 13, 100% | one `changes` row: `LIM-0005` added by the owner's decision, lesson in `also`; the five done steps are under lane `Already done by record`, hash unchanged |
| EVAL | 25 of 25, 100% | one `changes` row |
| LEARN | 17 of 17, 100% | 8 `changes` (7 retired, 1 added): leads and proposals of steps now done are retired |
| GOALS, changed lines | 7 of 7, 100% | 3 `changes` |
| PLANS, superseded | by design | 9 steps are in `not_carried` with a reason (6 done by a record, 3 serve no goal); no limit is both current and not carried |

The test checks that every cycle-2 document's `changes` are exactly the difference from its earlier one, with a cause among its inputs (a file of a folder counts as an input). They hold.

## (e) Reading the twelve documents in order (1,502 lines; 1,557 in the second walk, 1,445 in the first)
- **Repeats.** Every document has the legend and the nine-section frame. EVAL's guide has 9 rows (26 in the first walk). LEARN's "Needs a person" has 6 rows in cycle 1 and 3 in cycle 2, none with the same sentence (15 in the first walk); the 9 unmeasured measures are one row.
- **Missing.** A first page for the case: what was asked, done, left. Nothing says which document is the newest of its kind. LEARN's cycle-2 headline says "0 proposals wait for a person" while the cycle-2 plan, made from the cycle-1 document, still has one (item 5 of (b)).
- **A reader wants first.** The rows that need a person, by importance. PLANS's section 2 is now one row (the model's proposal) and 10 attention lines; the owner's accepted lesson is not in it (it is in section 6).
- **Length.** The plan grows from 107 to 189 lines in cycle 2 (206 before patch 5.2) and is 158 in the supersede run; Strat2Task from 82 to 112 (128 before); EVAL's guide is 167 and 188; LEARN 137 and 141. Only reported.

## (f) Timings
One walk: about 4.3 s of sibling time, 38 commands; HUNT's catalogue is about 1.6 s of it. The whole test (two walks plus checks) is about 11 s.

## (g) Compared with the first walk
All five libraries are at patch 5.2 and no test is an expected failure.

1. LEARN to PLANS, a lesson never becomes a change: **fixed.** The accepted lesson is `LIM-0005`, cause the owner's decision, lesson in `also`; the model's decision counts for nothing and its proposal waits. The ten leads and looks of the second walk that became rows are now `read` rows `noted` under "For your attention"; one row waits.
2. EVAL to LEARN, `item_sha256` means two things: **fixed** (E3); no `GAP-changed-*` row in LEARN; the scorer copies `row_sha256` too.
3. EVAL scores things that are not work: **fixed.** 9 rows, one for each step, none for a limit, an effect or a task; "Rows left unknown" names exactly `STEP-0003`.
4. Strat2Task counts a folder differently: **fixed** except for a note: the checkers no longer look inside a file they cannot read (H4) and say so in one note for the document, not 24 problems.
5. Revision 4.1 not adopted by PLANS, EVAL, LEARN: **fixed** for PLANS, EVAL and LEARN (learn-2 no longer holds an empty `beside`).
6. PLANS, the same limits current and "not re-derived": **fixed** (E7).
7. PLANS, "done differently" is not "done": **fixed** in PLANS (E6, a lane with the record beside it); **fixed** in LEARN too (no `GAP-lane-*` row in learn-2).
8. PLANS, outcomes of both cycles listed one by one under `unused`: **fixed** (3 `unused` rows in the cycle-2 plan, about 19 before).
9. GOALS does not say what it did with LEARN's document: **fixed** (one `read` row `none-for-this-module`).
10. Small ones: `s2t phase --help` **fixed**; catalogue positional in every module **fixed**; the outcome form carrying `id`, `item`, `document` **fixed**; `--period` only in GOALS **open**.

## The 39 tests
All 39 hold: every command exits 0 or 3 with no traceback; each document names the documents it was handed; the thread is unbroken from LEARN's last document to the strategy folder; carry-forward of S2T, GOALS and PLANS at least 80 percent and their `changes` exactly the difference; the accepted lesson is in the cycle-2 plan as an added item caused by the owner's decision with the lesson in `also`; the model's decision is read `counts-for-nothing`, changes nothing, and its proposal waits; in the cycle-2 plan exactly one row waits for a decision and LEARN's leads and looks are `read` rows `noted`; in Strat2Task's cycle-2 document no task was made from a lead; `hub missing` names the one step without an outcome; the suggested strategy record is confirmed by a person's decision and not by `confirm.toml`; a done step is under its lane with its hash unchanged; EVAL's guide has one row for each plan step and none for a limit or a task; LEARN's "Needs a person" has no two rows with the same sentence; LEARN's proposals ask for a change and its leads and looks for attention; LEARN's "rows left unknown" lead names exactly the step with no outcome; no document lists a gap twice; the step with no outcome is unknown in the ledger and named by a lead; the not-done step has a lead with the issue beside it; the supersede plan lists every old step it does not carry with a reason; the replay is byte for byte; no document holds a path, the machine name or a clock time; the committed case folder is what the walk makes; both checkers pass every document of each of the five libraries, alone and with its inputs (10 tests).

No test is an expected failure.

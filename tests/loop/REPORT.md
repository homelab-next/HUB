# The loop, end to end, on the five real libraries (second walk)

One invented story walked through Strat2Task, GOALS, PLANS, EVAL and LEARN, twice round, with the four real catalogues (HUNT, HARDEN, ASSESS, CLEAR). Every command is a fresh process of the real library, with `--case C-LOOP` and a fixed `--made-at`. Nothing in the siblings was written or patched. The walk is `tests/loop/run_loop.py` (`python3 tests/loop/run_loop.py --out DIR`), the test is `tests/test_loop.py`, the committed result is `tests/loop/expected/`. This is the report of the SECOND walk: the five libraries had adopted revision 5.1 of part 17, and HUB is now at patch 5.2 (`docs/decisions.md`, "Revision 5.2 of part 17, 2026-12-08"). The first report is in this file's history (`git log -- tests/loop/REPORT.md`) and is compared with this walk in (g). A length or a screen count is only reported.

Result in one line: the loop closes. LEARN's proposal for PLANS (`PRP-0001`, "Add to the prerequisites of STEP-0001: There is no runbook for removing a scheduled task.") is accepted by `person:owner` on LEARN's document with `hub decision new`, and the cycle-2 plan holds `LIM-0005` as `added`, cause `{kind: decision, id: dec-c2-owner}`, with the lesson in `also`. A `model:helper` decision about the other proposal (`PRP-0002`, plan first) is read `counts-for-nothing` and its proposal still waits. The replay is byte for byte (12 of 12 documents and every record). 37 tests in `tests/test_loop.py`: 32 hold, 5 are expected failures (section (b), items 1 and 2).

## The story, and where its inputs come from
- `story/strategy/` is Strat2Task's own shipped example (`examples/cycle1/strategy`), copied; the person is renamed `lead-1`; one effect (`E-03`) and one task (`T-06`) were added, so there are 3 goals and 9 steps. `records/confirm.toml` is written with the library's own function (`s2t confirm` refuses to run unless a person is at a terminal) for every record but one. `T-07` ("Review the logons of new local accounts on workstations once a week") is a record Strat2Task only SUGGESTS: no confirmation, no effect above it, so it is `proposed` in cycle 1 and nothing relies on it. In cycle 2 a person confirms it with a `phase-decision/1` on Strat2Task's own document (`hub decision new S2T-DOCUMENT T-07`, `by` `person:lead-1`); `s2t-2` lists it as `added`, cause the decision.
- `story/lines/` and `story/authorities/` are GOALS's shipped example inputs. `story/limits.toml` is PLANS's shipped one with `max_steps_per_goal` raised from 2 to 3.
- The catalogues are the four `catalogue --json` outputs, made fresh each walk, handed in positionally everywhere (Strat2Task three, PLANS four).
- Everything else is written by the walk. What a person or agent does in real use, and the walk does instead: fills `result`, `what`, `evidence`, `by`, `made_at` and the `[[values]]` of each form (the form fills its own `id`, `item`, its hash and `document`); scores the ledger (stand-in scorer, copies each outcome's result, `unknown` where nothing was handed in, `no-value` for an unmeasured measure, `row_sha256` as well as `item_sha256`); makes three decisions with `hub decision new`; writes the owner's records. A third issue (`blocked`, against the partly done step) gives LEARN a second proposal for the model's decision.
- EVAL is called with `--rows-from plans` (17.9, H6): the plan's steps are the work to score; the tasks behind them are not scored again.

## (a) The walk
Every command exited 0 or 3 (3 only for `hub missing`). `hub record check` (17 times), `eval ledger new` and `eval check` are left out. Columns: lines / items / gaps / assumptions / rows of section 2.

| Step | Command (shortened) | Exit | Document | Lines | Items | Gaps | Assum. | Person |
|---|---|---|---|---|---|---|---|---|
| 1 | `s2t phase STRATEGY CATALOGUE x3` | 0 | S2T_20261210T090000Z.md | 82 | 14 | 1 | 0 | 2 |
| 2 | `goals phase S2T LINES AUTHORITIES --period ...` | 0 | GOALS_20261211T090000Z.md | 65 | 7 | 0 | 4 | 0 |
| 3 | `plans phase GOALS S2T CATALOGUE x4 LIMITS` | 0 | PLANS_20261212T090000Z.md | 107 | 13 | 0 | 2 | 0 |
| 4 | 8 outcomes and 3 issues on the library's form, each checked; `hub missing PLAN OUTCOMES` | 3 | (records) | | | | | |
| 5 | `eval phase PLANS S2T OUTCOMES ISSUES --rows-from plans`; ledger new; fill; check | 0 | EVAL_20261217T090000Z.md | 167 | 39 | 4 | 2 | 4 |
| 6 | `learn phase LEDGER GUIDE ISSUES PLANS` | 0 | LEARN_20261218T090000Z.md | 138 | 23 | 6 | 3 | 6 |
| 7 | three decisions: owner and model about two lessons in LEARN's document, a person's confirmation of `T-07` in Strat2Task's | 0 | (records) | | | | | |
| 8 | `s2t phase S2T1 STRATEGY LEARN LEDGER DECISIONS CATALOGUE x3` | 0 | S2T_20261222T090000Z.md | 128 | 20 | 1 | 0 | 7 |
| 9 | `goals phase GOALS1 S2T2 LINES AUTHORITIES LEARN` | 0 | GOALS_20261222T100000Z.md | 75 | 7 | 0 | 4 | 0 |
| 10 | `plans phase PLANS1 GOALS2 S2T2 CATALOGUE x4 LIMITS OUTCOMES LEDGER LEARN DECISIONS` | 0 | PLANS_20261222T110000Z.md | 206 | 25 | 0 | 2 | 11 |
| 11 | 3 outcomes; `eval phase` with the earlier ledger and guide; ledger 2 | 0 | EVAL_20270105T090000Z.md | 188 | 40 | 3 | 2 | 3 |
| 11 | `learn phase` with its own earlier document | 0 | LEARN_20270106T090000Z.md | 143 | 24 | 6 | 3 | 4 |
| 12 | `goals phase` on changed lines | 0 | GOALS_20261223T100000Z.md | 83 | 9 | 0 | 4 | 0 |
| 12 | `plans phase --supersede PLANS2` | 0 | PLANS_20261223T110000Z.md | 175 | 19 | 0 | 2 | 11 |
| 13 | the whole walk again into a second folder | | 12 of 12 documents and every record byte-identical | | | | | |

`hub missing` after step 4 named exactly `STEP-0003`, the step with no outcome. In cycle 2 the owner's decision made `LIM-0005` ("STEP-0001 waits for: There is no runbook for removing a scheduled task."); `s2t-2` lists `T-07` as `added` (cause `dec-c2-confirm`).

## (b) What still does not fit, most important first
1. **Leads and looks are still read as things to decide (H1, `asks`).** LEARN (5.1) writes no `asks`, and PLANS and Strat2Task still read every item `for` them as a lesson awaiting a decision. The cycle-2 plan has 11 "Take or leave" rows (10 are LEARN's leads and looks, "Look into STEP-0001 of plans.", 1 is the model's proposal) and grows from 107 to 206 lines; Strat2Task's cycle-2 document has 6 more (`T-08` to `T-13`). HUB's checkers read an item with no `asks` as asking for attention only, so they refuse plans-2, plans-3 and s2t-2 with their inputs (25, 24 and 13 problems, every one about `asks`): these are expected failures until the libraries take patch 5.2. LEARN writes `asks: change` on its proposals and `asks: attention` on its leads and looks; PLANS and Strat2Task read `asks: attention` (or no `asks`) as one `read` row `noted` with `from` and `text`, no `proposed` row, one assumption when `asks` is missing, and take HUB's spine (section 2 then ends with `### For your attention`). `docs/adopting.md` section 9.
2. **LEARN's cycle-2 document gives a lead an empty `beside` list.** `LED-0001` ("Rows left unknown") has `beside: []` once every row has an outcome; 17.3 says `beside` is present only with at least one row; both checkers refuse learn-2 alone and with inputs (expected failures). LEARN must leave the key out.
3. **LEARN calls the plan and the ledger disagreeing about a step done differently.** `GAP-lane-plans-STEP-0004` in learn-2 says the ledger scores STEP-0004 `done-differently` and the plan lists it under "Already done by record": "the ledger and the plan's record disagree". Since E6 a `done-differently` outcome is listed under that lane on purpose; LEARN does not know it.
4. **LEARN says a plan was not handed in.** learn-2 holds `GAP-plan-plans` ("The plan of plans was not handed in") though plans-2 is among its inputs (not investigated). `GAP-plan-s2t` is true: the walk does not hand LEARN the strategy document.
5. **A record with no effect above it stays a gap after a person confirms it.** `GAP-parent-effect` (for a person) is in both Strat2Task documents. It is the price of the suggested record `T-07` having no parent: a task under an effect changes the hash of every step that rests on that effect, done ones included, so none was chosen.
6. **Nothing picks the plan as the work to score.** `--rows-from plans` is a person's choice. Without it EVAL counts a task and the step that plans it twice (15 rows where this walk has 9); 17.9 now says so and the assumption names the modules.
7. **`--period` exists only in GOALS**, and each command takes a different list of earlier documents (PLANS ten arguments in cycle 2); the person chooses every list.
8. **Decisions and catalogues set aside still make rows.** PLANS's cycle-2 plan has 3 `unused` rows (the ASSESS catalogue, the confirmation of `T-07` as "a decision about another module", the model's decision).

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

## (d) Carry-forward with the same hash (legend items left out)
| Module | Cycle 1 to 2 | Notes |
|---|---|---|
| Strat2Task | 12 of 12, 100% | one `changes` row: `T-07` added by the person's decision |
| GOALS | 7 of 7, 100% | no `changes` |
| PLANS | 13 of 13, 100% | one `changes` row: `LIM-0005` added by the owner's decision, lesson in `also`; the five done steps are under lane `Already done by record`, hash unchanged |
| EVAL | 25 of 25, 100% | one `changes` row |
| LEARN | 17 of 17, 100% | 8 `changes`: leads of steps now done are retired |
| GOALS, changed lines | 7 of 7, 100% | 3 `changes` |
| PLANS, superseded | by design | 9 steps are in `not_carried` with a reason (6 done by a record, 3 serve no goal); no limit is both current and not carried |

The test checks that every cycle-2 document's `changes` are exactly the difference from its earlier one, with a cause among its inputs (a file of a folder counts as an input). They hold.

## (e) Reading the twelve documents in order (1,557 lines; 1,445 before)
- **Repeats.** Every document has the legend and the nine-section frame. EVAL's guide has 9 rows (26 before). LEARN's "Needs a person" has 6 rows, none with the same sentence (15 before); the 9 unmeasured measures are one row.
- **Missing.** A first page for the case: what was asked, done, left. Nothing says which document is the newest of its kind. Nothing says the 10 "Look into ..." rows of the cycle-2 plan are not decisions (item 1 of (b)).
- **A reader wants first.** The rows that need a person, by importance. PLANS puts 11 in section 2; the owner's accepted lesson is not one of them.
- **Length.** The plan grows from 107 to 206 lines in cycle 2 and is 175 in the supersede run; Strat2Task from 82 to 128; EVAL's guide is 167 and 188 (189 and 229 before). Only reported.

## (f) Timings
One walk: about 4.2 s of sibling time, 38 commands; HUNT's catalogue is about 1.6 s of it. The whole test (two walks plus checks) is about 12 s.

## (g) Compared with the first walk
1. LEARN to PLANS, a lesson never becomes a change: **fixed.** The accepted lesson is `LIM-0005`, cause the owner's decision, lesson in `also`; the model's decision counts for nothing and its proposal waits. (The ten leads and looks that became rows are (b) 1.)
2. EVAL to LEARN, `item_sha256` means two things: **fixed** (E3); no `GAP-changed-*` row in LEARN; the scorer copies `row_sha256` too.
3. EVAL scores things that are not work: **fixed.** 9 rows, one for each step, none for a limit, an effect or a task; "Rows left unknown" names exactly `STEP-0003`.
4. Strat2Task counts a folder differently: **fixed** except for a note: the checkers no longer look inside a file they cannot read (H4) and say so in one note for the document, not 24 problems.
5. Revision 4.1 not adopted by PLANS, EVAL, LEARN: **fixed** for PLANS and EVAL, **partly** for LEARN (learn-1 passes; learn-2 holds an empty `beside`, (b) 2).
6. PLANS, the same limits current and "not re-derived": **fixed** (E7).
7. PLANS, "done differently" is not "done": **fixed** in PLANS (E6, a lane with the record beside it); **open** in LEARN ((b) 3).
8. PLANS, outcomes of both cycles listed one by one under `unused`: **fixed** (3 `unused` rows in the cycle-2 plan, about 19 before).
9. GOALS does not say what it did with LEARN's document: **fixed** (one `read` row `none-for-this-module`).
10. Small ones: `s2t phase --help` **fixed**; catalogue positional in every module **fixed**; the outcome form carrying `id`, `item`, `document` **fixed**; `--period` only in GOALS **open**.

## The 37 tests
Held (32): every command exits 0 or 3 with no traceback; each document names the documents it was handed; the thread is unbroken from LEARN's last document to the strategy folder; carry-forward of S2T, GOALS and PLANS at least 80 percent and their `changes` exactly the difference; the accepted lesson is in the cycle-2 plan as an added item caused by the owner's decision with the lesson in `also`; the model's decision is read `counts-for-nothing`, changes nothing, and its proposal waits; `hub missing` names the one step without an outcome; the suggested strategy record is confirmed by a person's decision and not by `confirm.toml`; a done step is under its lane with its hash unchanged; EVAL's guide has one row for each plan step and none for a limit or a task; LEARN's "Needs a person" has no two rows with the same sentence; LEARN's "rows left unknown" lead names exactly the step with no outcome; no document lists a gap twice; the step with no outcome is unknown in the ledger and named by a lead; the not-done step has a lead with the issue beside it; the supersede plan lists every old step it does not carry with a reason; the replay is byte for byte; no document holds a path, the machine name or a clock time; the committed case folder is what the walk makes; both checkers pass every GOALS, EVAL and PLANS-alone, S2T-alone and LEARN-1 document.

Expected failures (5, each with its reason in its docstring): S2T documents with their inputs (s2t-2, `asks`); PLANS documents with their inputs (plans-2 and plans-3, `asks`); LEARN documents alone and with their inputs (learn-2, empty `beside`); and "LEARN's proposals ask for a change and its leads and looks for attention". The `asks` ones go the day LEARN, PLANS and Strat2Task take patch 5.2; the learn-2 pair goes the day LEARN leaves the empty key out.

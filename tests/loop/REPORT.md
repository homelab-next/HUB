# The loop, end to end, on the five real libraries

One invented story walked through Strat2Task, GOALS, PLANS, EVAL and LEARN, twice round, with the four real catalogues (HUNT, HARDEN, ASSESS, CLEAR). Every command is a fresh process of the real library, with `--case C-LOOP` and a fixed `--made-at`. Nothing in the siblings was written or patched. The walk is `tests/loop/run_loop.py` (`python3 tests/loop/run_loop.py --out DIR`), the test is `tests/test_loop.py`, and the committed documents are in `tests/loop/expected/`.

Result in one line: the commands all run and the replay is byte for byte, but the loop does NOT close. A lesson LEARN hands to PLANS never reaches the plan, and PLANS, EVAL and LEARN do not yet follow revision 4.1 of part 17. 29 tests: 21 hold, 8 are expected failures (6 are the checkers on revision 4.1, 1 is S2T's folder row, 1 is the lesson that never arrives).

## The story, and where its inputs come from
- `story/strategy/` is Strat2Task's own shipped example (`examples/cycle1/strategy`), copied. The person is renamed `lead-1`. I added one effect (`E-03`, a new local account is noticed within a day) and one task (`T-06`), so there are 3 goals and 9 steps: enough for "most done, one done differently, one partly, one not done, one nothing". Its `records/confirm.toml` was written with the library's own function, as Strat2Task's make script does, because `s2t confirm` refuses to run unless a person is at a terminal.
- `story/lines/` and `story/authorities/` are GOALS's own shipped example inputs; they chain with the strategy (`takes_in` names `O-01` and `E-02`). I changed one line to take in `E-03` too.
- `story/limits.toml` is PLANS's shipped one with `max_steps_per_goal` raised from 2 to 3, so nothing is deferred.
- The catalogues are not in the story: they are the four `catalogue --json` outputs, made fresh each walk.
- Everything else (outcomes, issues, decisions, filled ledgers, the changed lines of the supersede run) is written by the walk. Generic security-operations content, roles not persons.
- What a PERSON or AGENT does in real use, and the test does instead: writes the outcome and issue records; fills the ledger (stand-in scorer: copies each outcome's result as the score, `unknown` where nothing was handed in, a one-line reason where the rules ask for one, `no-value` for a measure nobody measured, each objective `partly-met` with the rows read; `by` is `model:stand-in-scorer`); makes the owner's and the model's decisions.

## (a) The walk
Every command exited 0 (never 1, 2 or 3). `hub record check` (14 times), `eval ledger new` and `eval check` also exited 0 and are left out. Columns: lines / items / gaps / assumptions / needs-a-person.

| Step | Command (shortened) | Exit | Document | Lines | Items | Gaps | Assum. | Person |
|---|---|---|---|---|---|---|---|---|
| 1 | `s2t phase STRATEGY --catalogue hunt,harden,clear` | 0 | S2T_20261210T090000Z.md | 65 | 13 | 0 | 0 | 0 |
| 2 | `goals phase S2T LINES AUTHORITIES --period "the first quarter of 2027"` | 0 | GOALS_20261211T090000Z.md | 64 | 7 | 0 | 3 | 0 |
| 3 | `plans phase GOALS S2T 4 catalogues LIMITS` | 0 | PLANS_20261212T090000Z.md | 107 | 13 | 0 | 2 | 0 |
| 4 | 8 outcomes, 2 issues, each checked by `hub record check` | 0 | (records) | | | | | |
| 5 | `eval phase PLANS S2T OUTCOMES ISSUES`; `eval ledger new`; fill; `eval check` | 0 | EVAL_20261217T090000Z.md | 189 | 56 | 3 | 1 | 3 |
| 6 | `learn phase LEDGER GUIDE ISSUES PLANS` | 0 | LEARN_20261218T090000Z.md | 147 | 22 | 16 | 3 | 15 |
| 7 | two decisions (owner, model) on the hub's form | 0 | (records) | | | | | |
| 8 | `s2t phase S2T1 STRATEGY LEARN LEDGER` | 0 | S2T_20261222T090000Z.md | 87 | 13 | 0 | 0 | 0 |
| 9 | `goals phase GOALS1 S2T2 LINES AUTHORITIES LEARN` | 0 | GOALS_20261222T100000Z.md | 68 | 7 | 0 | 3 | 0 |
| 10 | `plans phase PLANS1 GOALS2 S2T2 4 catalogues LIMITS OUTCOMES LEDGER LEARN DECISIONS` | 0 | PLANS_20261222T110000Z.md | 139 | 13 | 0 | 2 | 0 |
| 11 | 4 outcomes; `eval phase` with the earlier ledger and guide; ledger 2 | 0 | EVAL_20270105T090000Z.md | 229 | 56 | 3 | 1 | 3 |
| 11 | `learn phase` with its own earlier document | 0 | LEARN_20270106T090000Z.md | 149 | 22 | 13 | 3 | 11 |
| 12 | `goals phase` on changed lines | 0 | GOALS_20261223T100000Z.md | 76 | 9 | 0 | 3 | 0 |
| 12 | `plans phase --supersede PLANS2` | 0 | PLANS_20261223T110000Z.md | 125 | 7 | 0 | 2 | 0 |
| 13 | the whole walk again into a second folder | | 12 of 12 documents and every record byte-identical | | | | | |

## (b) Where the libraries do not fit, most important first
1. **LEARN to PLANS: a lesson never becomes a change of the plan.** LEARN writes its proposal for plans (`PRP-0001`, `for: plans`) in state `proposed`. PLANS reads a LEARN proposal only when it is `current` (`planslib/phase.py`, `proposals()`), so it never proposes the step. PLANS's cycle-2 document lists the LEARN document under `unused` ("a document nothing in this plan rests on"). The owner's decision, made on the hub's own form (`hub decision new LEARN-DOC PRP-0001`), names library `learn`; PLANS sets it aside as "a decision about another module". The model's decision is set aside for the same reason, so "a model's accept counts for nothing" is never really exercised. Suggest: LEARN writes a proposal addressed to a module as `current` (the receiving module's gate makes it proposed), or PLANS reads `proposed` ones; and the contract says which library a decision on a lesson names. Test: expected failure.
2. **EVAL to LEARN: `item_sha256` means two things.** EVAL's ledger says it is the hash of the guide row when scored (`0947...` for `ROW-plans-STEP-0001`). LEARN compares it with the hash of the PLANS item (`68fd...`) and prints `GAP-changed-STEP-0001`, `-0004`, `-0007` ("reads differently now from the item that was scored") for three items nobody changed. Each is a row under "Needs a person". Suggest: EVAL writes the hash of the item, or LEARN compares with the guide's row.
3. **EVAL scores things that are not work.** The guide has a row for each of the four plan limits (`ROW-plans-LIM-0001` to `-0004`) and for each S2T effect. A limit cannot be done, so these stay `unknown`. They make LEARN's lead "Rows left unknown: 18 items have no issue and no outcome behind them" (4 limits, 1 step, 3 effects, 10 more). The one real gap, STEP-0003, is one line among 18, named only in that lead's `beside`. Suggest: EVAL lists only items of kind `step`.
4. **Strat2Task to HUB: a folder is counted differently.** S2T's `strategy` row in `built_from` is the whole tree (12 members, hash `dc83...`). HUB's input reader counts only files directly in a folder (0 members, hash `4f53...`). HUB's check with inputs says "the input strategy has no row in built_from" for every S2T document. Suggest: the contract says a folder is a tree, or S2T hashes as HUB does. Test: expected failure.
5. **Revision 4.1 is not adopted by PLANS, EVAL or LEARN.** Their spines print an item's line (`ID: Why: ...`, `ID: Outcome: ...`) at the end of the group, after later tables (A4); LEARN prints a proposal grouped under a lead as a row of its own (A5); PLANS cuts a goal's text with "..." for a group heading (A3). So the HUB checkers fail PLANS 1 document (plans-2, which has a lane), EVAL 2, LEARN 1. Not a fault before 4.1; the siblings take the new spine. Tests: expected failures (6).
6. **PLANS: the same limits are current and "not re-derived".** In the supersede plan `LIM-0001` to `-0004` are current items AND rows of `not_carried` ("not-re-derived"). Both cannot be true. Suggest: a limit re-derived under the same ID with the same hash is carried.
7. **PLANS: "done differently" is not "done".** The step with a `done-differently` outcome stays in the plan with "hand it to HARDEN next, if no outcome beside it says done". A person said it was done, another way. Suggest: say so, or count it with the done ones and show the difference in `beside`.
8. **PLANS (supersede): the 12 outcomes of both cycles are listed one by one under `unused`** ("an outcome for no step of this plan: it goes to EVAL"), with 6 folders and files: about 19 rows of noise in a 125-line document. Suggest: one row for all of them.
9. **GOALS does not say what it did with LEARN's document.** Handed in cycle 2, named in `built_from`; `unused`, `read` and `changes` are silent. S2T reads six leads and says "nothing-to-change". Suggest: the same line from every module.
10. **Small ones.** `s2t phase --help` is not understood (every other library prints usage). The catalogue option is `--catalogue FILE` for S2T, GOALS and LEARN, positional (and `--catalogue`) for PLANS, absent for EVAL. The outcome form carries `document = "<hash>"` under the comment "a hint", and a `# id` line to uncomment by hand. `--period` exists only in GOALS.

## (c) What a person must do by hand between the steps
- Run four `catalogue --json` commands, keep the files, and decide who gets them: S2T three (`--catalogue` each), PLANS all four (positional), GOALS and EVAL none, LEARN none.
- Sit at a terminal and run `s2t confirm` for each strategy record (an agent is refused). Here: a stand-in.
- Write the line and authority records for GOALS, and say `--period` in words. Write the limits record for PLANS.
- For each outcome: read the plan's data block for the step ID and hash, run `plans outcome new --library --item --sha256 --document`, fill `result`, `what`, `evidence`, `by`, `made_at`, uncomment `id`, add `[[values]]` by hand. Same for each issue. Here 8 outcomes and 2 issues in cycle 1, 4 outcomes in cycle 2, each checked with `hub record check`. Nothing tells the person which steps still have no outcome.
- Score the ledger: 26 item rows and 9 measure rows, each a word, a reason for three words, objectives with the rows read. The one step that needs judgment; the test fakes it.
- For a decision: find the lead or proposal in LEARN's document, run `hub decision new DOC ITEM`, fill it (and then, item 1, PLANS will not read it).
- Choose, for every command, which earlier documents to hand in. Cycle 2: S2T (its earlier document, the strategy, LEARN, the ledger); GOALS (earlier, new S2T, lines, authorities, LEARN); PLANS eleven arguments (earlier plan, new GOALS, new S2T, four catalogues, limits, outcomes, ledger, LEARN, decisions); EVAL (plan, S2T, outcomes of both cycles in two folders, issues, earlier ledger and guide); LEARN (ledger, guide, issues, plan, its earlier document). A wrong "earlier" document is not flagged.
- Give `--case`, `--made-at` (14 different times) and `--out` every time, and keep every document in one folder.
- For the supersede run: decide the change is unanticipated, change the lines, pass `--supersede FILE` (the plan is named twice).

## (d) Carry-forward with the same hash (legend items left out)
| Module | Cycle 1 to 2 | Notes |
|---|---|---|
| Strat2Task | 12 of 12, 100% | no `changes`; 6 leads read, "nothing to change" |
| GOALS | 7 of 7, 100% | no `changes` |
| PLANS | 13 of 13, 100% | five done steps moved to lane `Already done by record`, hash unchanged; no `changes` |
| EVAL | 42 of 42, 100% | only `beside` rows grow ("Last time") |
| LEARN | 16 of 17, 94% | 8 `changes`: leads of steps now done are retired |
| GOALS, changed lines | 7 of 7, 100% | 3 `changes`: one goal retired, one added, one line added |
| PLANS, superseded | 4 of 13, 31% | by design; the other 9 are in `not_carried` with a reason (5 done by a record, 4 limits "not re-derived", see 6) |

The test checks that every cycle-2 document's `changes` are exactly the difference from its earlier one with a cause among its inputs. They hold; S2T, GOALS and PLANS have no changes to check.

## (e) Reading the twelve documents in order (1,445 lines)
- **Repeats.** Every document has the legend and the nine-section frame. The same facts come back in four places: 4 limits and 3 effects "unknown" (EVAL's guide, EVAL's gaps, LEARN's lead, LEARN's `GAP-why-...` rows about measures nobody measured). LEARN's "Needs a person" has 15 rows; 9 are the same sentence about a different measure. The plan's five done steps keep their full "Why" line.
- **Missing.** A first page for the case: what was asked, done, left. Nothing says cycle 2 changed almost nothing, or why (item 1). Nothing says which of the documents is the newest of its kind, or which outcomes are still unwritten.
- **A reader wants first.** The rows that need a person, in one place, by importance: the unreported step, the not-done step with its issue, the proposal. They are among LEARN's 15 rows, the proposal last.
- **Length.** EVAL's guide 189 then 229 lines; the plan 107 then 139. Only reported; nothing cut.
- **Names.** Easy to follow by file name and time. The plan's group headings are cut with "..." (A3), so three headings start alike.

## (f) Timings
One walk: about 3.9 s of sibling time, 36 commands. HUNT's catalogue is 1.6 s of it. Phase commands take 0.07 to 0.13 s (S2T 0.13, GOALS 0.07, PLANS 0.10, EVAL 0.07, LEARN 0.10); `hub record check` 0.035 s. The whole test (two walks plus checks) is about 10 s.

## The 29 tests
Held (21): every command exits 0 or 3 with no traceback; each document names the documents it was handed; the thread is unbroken from LEARN's last document to the strategy folder; carry-forward of S2T, GOALS and PLANS is at least 80 percent and their `changes` are exactly the difference; the model's decision changes nothing; a done step is under its lane with its hash unchanged; the step with no outcome is `unknown` and has a lead; the not-done step with an issue has a lead for plans with the issue beside it; the supersede plan lists each old step it does not carry, with a reason; the replay is byte-identical; no document holds an absolute path, the machine name or a clock time other than `made_at`; the committed folder is what the walk makes; GOALS passes both checkers alone and with inputs; S2T passes alone. Expected failures (8): the accepted proposal is applied (item 1); S2T with its inputs (item 4); PLANS, EVAL and LEARN each alone and with inputs (item 5, six tests).

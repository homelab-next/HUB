# Running a loop: a walk-through

This is a person's walk-through with the shipped loop, `examples/loops/main-loop.toml`: the five modules (Strat2Task, GOALS, PLANS, EVAL, LEARN)
twice round, and then a fresh plan. The names are invented. The design is `docs/slice-2.md`; the shapes are at the end of `docs/contract.md`.

The hub never does the work a document describes. It calls each module's own `phase` command, files what comes back, and tells you what is
owed and by whom. You (or an agent, or a group of agents) do the work outside the hub and hand the records back.

## 0. Before you start

- Each module's command comes from a table you keep, never from a loop file: a TOML file with the module's token and its command as a list.
  `commands.toml`:

  ```toml
  s2t = ["python3", "-m", "strat2task"]
  goals = ["python3", "-m", "goalslib"]
  plans = ["python3", "-m", "planslib"]
  eval = ["python3", "-m", "evallib"]
  learn = ["python3", "-m", "learnlib"]
  ```

  (If the modules are not installed, put their folders on `PYTHONPATH`; the runner passes it on and nothing else.)
- Nothing reads a clock. Every time is one you give: `--opened-at` for the case, `--made-at` for a step. A file name needs one, so a step without
  one is exit 2.
- `--dry-run` on a verb that writes says what it would do and changes nothing. Use it first.

## 1. Open a case and hand in what you have

```sh
hub case new --store work --id C-DEMO --name "Credential theft, first quarter" --loop examples/loops/main-loop.toml --opened-at 2026-12-09T09:00:00Z
hub case add work/cases/C-DEMO inputs strategy lines authorities limits.toml
hub case add work/cases/C-DEMO catalogues hunt.json harden.json clear.json assess.json
```

`hub case add CASE KIND FILE...` copies a file or a folder in and never over one that is there. A record is checked first. The kinds are `inputs`,
`catalogues`, `outcomes`, `issues`, `decisions`, `proposals`, `notices`, `ledgers`, `authority` and `progress`. A name is one plain token; a link, `..` or an absolute path
is refused.

## 2. Ask what is next, and run

```sh
hub loop next work/cases/C-DEMO
hub loop run work/cases/C-DEMO --commands commands.toml --made-at 2026-12-10T09:00:00Z --made-at 2026-12-11T09:00:00Z --made-at 2026-12-12T09:00:00Z
```

`next` says one of `run <step>`, `owed <what> by <role> (<shape>)` with the items, `choose <steps>` or `done`. It changes nothing.

`run` asks every module for `describe --json` first and stops, exit 1, naming each module whose part 17 revision or patch is not the hub's.
Then it repeats `step` while `next` says `run`, one time for each step, and stops at the first thing owed: here, after the plan, `owed outcomes
by operations-role (person)` and the steps that have none. `hub loop step CASE --made-at TIME` runs just one.

## 3. Do the owed work and hand it back

The doer does what the plan says and writes an outcome for each step, on the module's own form (`plans outcome new PLAN STEP`, or `hub outcome new`),
checks it (`hub record check`), and hands it in:

```sh
hub case add work/cases/C-DEMO outcomes outcomes/out-1.toml outcomes/out-2.toml
hub case add work/cases/C-DEMO issues issues/iss-1.toml
hub loop next work/cases/C-DEMO
```

When one step still has no outcome, `next` names exactly that step. The loop does not go on by itself, and `hub loop step --step ID` refuses too
(exit 1, listing what is owed). A person may decide to go on anyway, and must say why:
`hub loop step CASE --made-at TIME --step eval-1 --owed-anyway "the reason, one line" --by person:NAME`. The run record then holds what was
owed, the reason and who said so (a stated claim, not checked), and `hub case status` shows the last such choice. `hub loop run` never does this.

After the guide of EVAL the ledger is owed: the scorer fills the blank ledger (`eval ledger new GUIDE --made-at TIME`), and it is handed in with
`hub case add CASE ledgers ledger-1.toml`. After the lessons of LEARN a decision is owed on each proposal: `hub decision new LESSONS-DOCUMENT ITEM`,
fill it in, `hub case add CASE decisions dec-1.toml`. Only a person's decision counts for the modules; the hub only checks that each proposal has one.

### Deciding under delegation

A person may hand the case a list of authorized actions and a level, so that a named role (a delegate) may decide some rows. Every name below is invented.

```sh
hub case add work/cases/C-DEMO authority actions.toml level.toml     # a hub-actions/1 and a hub-level/1, written by a person
hub decide who NOTES_20261214T090000Z.md NOTE-001 lessons/ actions.toml level.toml
#   owner: always
#   loop-manager: may accept under ACT-01 at level routine (tell: now)
hub decision new LESSONS-DOCUMENT PRP-0001 --under actions.toml --entry ACT-01 --level-from level.toml
#   fill in id, decision, by (the delegate's own principal) and made_at; origin and as_role are already filled
hub decide check dec-1.toml NOTES_20261214T090000Z.md lessons/ actions.toml level.toml     # exit 0 counts, 1 does not
hub case add work/cases/C-DEMO decisions dec-1.toml      # a decision that counts under an entry with tell = "now" writes a notice now
```

A row a delegate may decide is shown as `owed decisions by loop-manager (may decide under ACT-01), or the owner` and does NOT stop `hub loop run`. A row only the owner may decide
(a restraint applies, or the level is below what the entry allows) is `owed decisions by the owner` and does. With no list in the case every waiting row is the owner's, as before.
`hub case status` lists what was decided under delegation, newest first, and marks those the owner was told of at once. A decision made under an entry counts only while the list, the level and
the entry still say so: below the level, or against a restraint, it counts for nothing and the row stays with the owner.

## 4. Look at the case, and replay it

```sh
hub case status work/cases/C-DEMO
hub case replay work/cases/C-DEMO --commands commands.toml --out replay
```

`status` is one page about the CASE, in this order: the loop and where it stands; what is owed and by whom; what the executor has done and what waits for it (`executions`, section 8); the last time a person moved on with
work owed (only if there was one); what waits for a decision; the direction (the orient check, below); the gaps a person can close; what is for attention only (counts); the newest document
of each module; and what was asked, done and left for the whole case. Only the newest document of each module speaks, and one line says how many
earlier ones were left out. A case with nothing in it reads fine, and so does one with a damaged file (it is counted and noted; exit 0).

This is the page of the story case at its end (all invented; a test checks that this text is exactly what the command prints). While a step is
still owed, the section "what is owed and by whom" lists each item instead of "nothing".

```
case C-LOOP: A story of two cycles (opened 2026-12-09T09:00:00Z)
loop loop.main-loop: 12 steps; 12 run(s)
last step: plans-3
next: done
7 earlier documents are left out: only the latest of each module is listed

what is owed and by whom:
  nothing

executions: none

moved on with work owed (the last time):
  step s2t-2, made at 2026-12-22T09:00:00Z, by person:owner (a stated claim, not checked)
  reason: The proposal to retire a step is left for later; the second cycle may start.
  owed then: decisions: PRP-0001

waiting for a decision:
  none

decided under delegation (newest first):
  2026-12-21T10:30:00Z  model:helper as loop-manager: dec-c2-delegate about PRP-0003 of learn, under ACT-01 at level routine  (told at once)
  withdrawn by its sender, so not waiting:
    PLANS_20261223T110000Z.md  STEP-0010  Look at retiring STEP-0001: its intent was met without it  (withdrawn by its sender: retired in LEARN_20270106T090000Z.md); a decision was handed in and did not count

direction (orient check orient-20270111T090000Z):
  ask   not-converging  STEP-0001  priority 1  the two newest progress records on this item both answer no  (answered: accepted by person:owner)
  ask   not-converging  STEP-0002  priority 1  the two newest progress records on this item both answer no  (answered: accepted by model:helper)
  tell  not-converging  STEP-0004  priority 2  the two newest progress records on this item both answer no
  tell  work-on-a-superseded-plan  STEP-0008  priority 2  written after the plan that holds it was superseded: only the superseded plan holds this item
  note  not-converging  STEP-0013  priority 3  the two newest progress records on this item both answer no

gaps a person can close:
  LEARN_20270106T090000Z.md  GAP-no-item-plans  1 issue for plans names no library item, so the lead names none. To close it: name the item in each issue
  LEARN_20270106T090000Z.md  GAP-why-plans-credential-store-reads  MEAS-plans-credential-store-reads (credential-store-reads): not-met, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-plans-unexplained-scheduled-tasks  MEAS-plans-unexplained-scheduled-tasks (unexplained-scheduled-tasks): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-plans-unnoticed-local-accounts  MEAS-plans-unnoticed-local-accounts (unnoticed-local-accounts): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-account-logon-reviews-run  MEAS-s2t-account-logon-reviews-run (account-logon-reviews-run): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-creators-named  MEAS-s2t-creators-named (creators-named): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-credential-hunts-run  MEAS-s2t-credential-hunts-run (credential-hunts-run): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-groups-restricted  MEAS-s2t-groups-restricted (groups-restricted): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-hunts-run  MEAS-s2t-hunts-run (hunts-run): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-local-account-hunts-run  MEAS-s2t-local-account-hunts-run (local-account-hunts-run): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-s2t-removals-planned  MEAS-s2t-removals-planned (removals-planned): no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  EVAL_20270105T090000Z.md  GAP-issue-plans-1b228e90  Issue, no item (unclear): The weekly check has no agreed owner. To close it: read it
  EVAL_20270105T090000Z.md  GAP-nointent  no intent was handed in for these rows, which have an outcome. To close it: hand in the goal, effect or objective document its plan item rests on, or a Strat2Task-style document that names the task's objective
  EVAL_20270105T090000Z.md  GAP-novalue  no value was recorded for these measures. To close it: hand in an outcome or a Strat2Task-style outcome that records a value
  EVAL_20270105T090000Z.md  GAP-score  Score the ledger: no row has a score. To close it: [a command: see the document], then fill it
  S2T_20261222T090000Z.md  GAP-parent-effect  Records with no effect above them: nothing says what they serve. To close it: link each to an effect

for attention (no decision asked):
  6 from learn, read by S2T_20261222T090000Z.md; the first three:
    LED-0010  Look into creators-named of s2t.
    LED-0011  Look into credential-hunts-run of s2t.
    LED-0012  Look into groups-restricted of s2t.
  12 from learn, read by PLANS_20261223T110000Z.md; the first three:
    LED-0002  The intent of STEP-0001 of plans was met without this work as planned: look at whether the step is still needed.
    LED-0003  STEP-0002 of plans was done, and it did not serve the intent: look at whether the plan asked for the right thing.
    LED-0004  Look into STEP-0004 of plans.

newest document of each module:
  eval    EVAL_20270105T090000Z.md  (54 items)
  goals   GOALS_20261223T100000Z.md  (9 items)
  learn   LEARN_20270106T090000Z.md  (27 items)
  plans   PLANS_20261223T110000Z.md  (9 items)
  s2t     S2T_20261222T090000Z.md  (14 items)

asked, done, left (for the case, each item counted once):
  plans: asked 13, done 10, no work owed 0, left 3
    left  STEP-0013  Local Account (hunt:T1136.001)
    left  STEP-0012  Privileged Account Management (harden:M1026)
    left  STEP-0014  Record unnoticed new local accounts
    4 done items also dropped by the live plan, so not counted as dropped: STEP-0008 (no-longer-serves-a-goal); STEP-0007 (no-longer-serves-a-goal); STEP-0009 (no-longer-serves-a-goal); STEP-0011 (no-longer-serves-a-goal)
  s2t (S2T_20261222T090000Z.md): asked 7: done 4, in hand 1, dropped with its steps 0, not planned 2
    not planned  T-05
    in hand  T-06  (open: STEP-0013)
    not planned  T-07
```

`replay` runs every recorded phase command again, in order, into a new folder, laying out for each step exactly the files it was handed (by the
names and hashes in `runs/`), and compares bytes with the case. Exit 0 means every document is identical; exit 1 names each file that differs.

## 5. What is in the case

`documents/` holds `TOKEN_TIME.md`, never overwritten. `runs/` holds one `hub-run/1` record for each call of a step. `index.json` is derived
(`hub case index CASE` rebuilds it; deleting it loses nothing). No case path and no machine name is written into a run record.

## 6. Is the work still pointed at the goal

The orient check (`docs/orient.md`) asks that one question after records come back, by rule, and prints its reasons. It never judges quality and never changes a
document. `hub orient CASE --made-at TIME` writes one `hub-orient/1` record into `records/orient/`; `hub loop run` does the same by itself, with the time it
was given for the next step, whenever records came back since the last one. `hub loop next` changes nothing: it reads the newest record, names a finding that is
owed, and says when records came back since.

A doer may hand back a `phase-progress/1` record as often as it likes (`hub progress new PLAN STEP-0001` prints the form; `hub case add CASE progress FILE`
files it): is this closer to the item's goal than at the last check, `yes`, `no` or `cannot tell`. It gates nothing. Two `no` in a row on one item is the
finding `not-converging`; a `cannot tell` is never a finding.

Each finding is weighed by the rank GOALS lays beside the line of effort its item's goal sits under (rank 1 is the most important; no rank is `not stated`, and
that is always asked). The loop record may say `[orient] ask_at = N, tell_at = M`; without it the most important rank is asked, the least important noted and
anything between told. An asked finding is owed: it is answered with a `phase-decision/1` about library `hub` (`accept` is "go on as it is"), by a person, or by a
delegate under an entry for library `hub` and `about_kind = "orient-finding"`. In the story the lines are ranked 1, 2 and 3 (`LOE-0001`, `LOE-0002`, `LOE-0003`),
so the walk shows two findings asked (rank 1), two told (rank 2) and one noted (rank 3). The section of the page, as printed after the owner answered one asked
finding and a delegate the other:

```
direction (orient check orient-20270111T090000Z):
  ask   not-converging  STEP-0001  priority 1  the two newest progress records on this item both answer no  (answered: accepted by person:owner)
  ask   not-converging  STEP-0002  priority 1  the two newest progress records on this item both answer no  (answered: accepted by model:helper)
  tell  not-converging  STEP-0004  priority 2  the two newest progress records on this item both answer no
  tell  work-on-a-superseded-plan  STEP-0007  priority 2  written after the plan that holds it was superseded: only the superseded plan holds this item
  tell  work-on-a-superseded-plan  STEP-0008  priority 2  written after the plan that holds it was superseded: only the superseded plan holds this item
  tell  work-on-a-superseded-plan  STEP-0011  priority 2  written after the plan that holds it was superseded: only the superseded plan holds this item
  note  not-converging  STEP-0013  priority 3  the two newest progress records on this item both answer no
```

`hub loop rules LOOP` prints what enforces each key of each step of a loop record, and the rules the loop states in words (`[[rule]]` with `text` and
`checked_by`); a rule checked by `nothing`, or by a name this hub has no check for, is shown as `advisory: checked by nothing`. `hub decide rules ACTIONS`
does the same for a list of authorized actions.

## 7. Handing a step to a doer

When a step owes work (outcomes, a scored ledger, decisions), the work is done by whoever the loop names: a person, one agent, a group. The hub starts nobody. It
writes what the doer needs as a folder of files and, when the files come back, says what it did with each one.

```sh
hub doer brief CASE --made-at 2026-12-12T10:00:00Z                    # writes briefs/plans-1_20261212T100000Z/ for the step where the loop stands
hub doer back CASE FOLDER --made-at 2026-12-14T12:00:00Z --dry-run    # says what it would do with what came back, and writes nothing
hub doer back CASE FOLDER --made-at 2026-12-14T12:00:00Z
```

The folder holds `brief.md` (one page), `forms/` (a blank form for every record owed, with the item and its hash filled in), `brief.json` (the same content as data:
`hub-brief/1`, for a harness that lives outside the hub) and `copies/` (the document to work from, and the loadout for the role if the case holds one under
`inputs/loadout/`, byte for byte; also the limits records the case holds and the LEARN documents that name an item the brief owes, which the page lists). `--out DIR` writes a second copy of the folder to hand over whole. `hub loop next` names the brief once it is written, and says how to
write one before. The status page lists a brief under `handed out` while the loop has not moved past its step and something is still owed for it. The page of the brief,
as written for the plans step of the story (a person). It carries what the document says of each item (its goal, its why, its detail and its rows), the words a
`result` may take, the case's name and, where the loop file states `waits_for` words, those words; it says that who the folder goes to is not the hub's to say, and that no time is
set by the hub otherwise:

````markdown
# Brief: plans-1, for operations-role (person)

This page is for a person at a desk. Nothing here starts you or asks anything of you but the work below.

## What is asked

Case `C-LOOP`, step `plans-1`: make the plan document (plans-1). This brief is for the role `operations-role`, which is a claim: nothing checks it until records come back, and then each record's maker is set beside it.
Who this folder goes to is not the hub's to say.
The loop waits for: Every step of the plan has an outcome, or a reason there is none.

## The document to work from

The document is `copies/PLANS_20261212T090000Z.md` (data hash 4edd3e638eb4); it is a copy, byte for byte. What it says of each item is below, so you need not open it.
Also copied, byte for byte, because they bear on the items: `copies/limits.toml`. The limits are what the plan's items wait on; a lesson is the reasons of a proposal that names an item.

## What is owed

- `STEP-0005` (outcome, hash 74d479d06a0d): LSASS Memory (hunt:T1003.001)
  - Goal: By the end of the first quarter of 2027: A standard account cannot read the credential store on a workstation. [GOAL-LOE-0002-E-02]
  - Why: hand it to HUNT next, if no outcome beside it says done: GOAL-LOE-0002-E-02 concerns hunt:T1003.001, and the hunt catalogue holds it
  - Detail: hunt:T1003.001
  - Module: HUNT
  - Role: Infrastructure Support; Threat Analysis
  - Order: 3×5 + 2×4 − 1×2 = 21; mini-loop 1 of 4
- `STEP-0004` (outcome, hash a46a0b520dd5): User Account Management (harden:M1018)
  - Goal: By the end of the first quarter of 2027: A standard account cannot read the credential store on a workstation. [GOAL-LOE-0002-E-02]
  - Why: hand it to HARDEN next, if no outcome beside it says done: GOAL-LOE-0002-E-02 concerns harden:M1018, and the harden catalogue holds it
  - Detail: harden:M1018
  - Module: HARDEN
  - Role: Infrastructure Support
  - Order: 3×5 + 2×4 − 1×2 = 21; mini-loop 3 of 4; after STEP-0005
- `STEP-0006` (outcome, hash 1c91e1576603): Record credential-store reads by standard accounts
  - Goal: By the end of the first quarter of 2027: A standard account cannot read the credential store on a workstation. [GOAL-LOE-0002-E-02]
  - Why: hand it to EVAL next, if no outcome beside it says done: GOAL-LOE-0002-E-02 has a measure to record
  - Detail: measure:credential-store-reads
  - Module: EVAL
  - Order: 3×5 + 2×4 − 1×2 = 21; after the mini-loop
- `STEP-0002` (outcome, hash 7188f5fe382c): Scheduled Task (hunt:T1053.005)
  - Goal: By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained. [GOAL-LOE-0001-E-01]
  - Why: hand it to HUNT next, if no outcome beside it says done: GOAL-LOE-0001-E-01 concerns hunt:T1053.005, and the hunt catalogue holds it
  - Detail: hunt:T1053.005
  - Module: HUNT
  - Role: Threat Analysis
  - Order: 3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 1 of 4
- `STEP-0001` (outcome, hash 3699bb14112f): Scheduled Task (clear:T1053.005)
  - Goal: By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained. [GOAL-LOE-0001-E-01]
  - Why: hand it to CLEAR next, if no outcome beside it says done: GOAL-LOE-0001-E-01 concerns clear:T1053.005, and the clear catalogue holds it
  - Detail: clear:T1053.005
  - Module: CLEAR
  - Role: Incident Response
  - Order: 3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 2 of 4
- `STEP-0003` (outcome, hash 13906f57669c): Record unowned scheduled tasks
  - Goal: By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained. [GOAL-LOE-0001-E-01]
  - Why: hand it to EVAL next, if no outcome beside it says done: GOAL-LOE-0001-E-01 has a measure to record
  - Detail: measure:unexplained-scheduled-tasks
  - Module: EVAL
  - Order: 3×3 + 2×3 − 1×3 = 12 (defaults); after the mini-loop
- `STEP-0008` (outcome, hash cabe25cd43fc): Local Account (hunt:T1136.001)
  - Goal: By the end of the first quarter of 2027: A new local account on a workstation is noticed within a day. [GOAL-LOE-0002-E-03]
  - Why: hand it to HUNT next, if no outcome beside it says done: GOAL-LOE-0002-E-03 concerns hunt:T1136.001, and the hunt catalogue holds it
  - Detail: hunt:T1136.001
  - Module: HUNT
  - Role: Threat Analysis
  - Order: 3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 1 of 4
- `STEP-0007` (outcome, hash 833a4cb2967f): Privileged Account Management (harden:M1026)
  - Goal: By the end of the first quarter of 2027: A new local account on a workstation is noticed within a day. [GOAL-LOE-0002-E-03]
  - Why: hand it to HARDEN next, if no outcome beside it says done: GOAL-LOE-0002-E-03 concerns harden:M1026, and the harden catalogue holds it
  - Detail: harden:M1026
  - Module: HARDEN
  - Role: no task names it
  - Order: 3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 3 of 4
- `STEP-0009` (outcome, hash 2a2d0d6db126): Record unnoticed new local accounts
  - Goal: By the end of the first quarter of 2027: A new local account on a workstation is noticed within a day. [GOAL-LOE-0002-E-03]
  - Why: hand it to EVAL next, if no outcome beside it says done: GOAL-LOE-0002-E-03 has a measure to record
  - Detail: measure:unnoticed-local-accounts
  - Module: EVAL
  - Order: 3×3 + 2×3 − 1×3 = 12 (defaults); after the mini-loop

## What to hand back

Fill the form for each item, one file per record, and leave the item and its hash as they are.
Besides the outcome you may add an issue (`forms/issue-*`) when something got in the way and a progress check (`forms/progress-*`) as often as you like.
A `result` is one of: done, done-differently, partly, not-done, not-applicable. `what` is one line and is required for done-differently and partly.
- `STEP-0005`: `forms/outcome-STEP-0005.toml`
- `STEP-0004`: `forms/outcome-STEP-0004.toml`
- `STEP-0006`: `forms/outcome-STEP-0006.toml`
- `STEP-0002`: `forms/outcome-STEP-0002.toml`
- `STEP-0001`: `forms/outcome-STEP-0001.toml`
- `STEP-0003`: `forms/outcome-STEP-0003.toml`
- `STEP-0008`: `forms/outcome-STEP-0008.toml`
- `STEP-0007`: `forms/outcome-STEP-0007.toml`
- `STEP-0009`: `forms/outcome-STEP-0009.toml`

## What you may decide yourself

nothing: every decision is the owner's.

## Rules that apply

- needs_back: nothing may run after this step while what it names is owed  [checked by hub loop next]
- doer.role: the makers of the records that come back are set beside the role  [checked by hub doer back]
- doer.shape: the shape of the doer is a request: the hub checks it only where it launches (the launcher must declare it); where a person hands the brief over nothing does  [checked by hub exec gate]

## Your loadout

no loadout was handed in for this role.

## Progress and questions

Say how far along you are with a `phase-progress/1` on a `forms/progress-*` file: is this closer to the item's goal than at the last check, `yes`, `no` or `cannot tell`, and one line why. It gates nothing.
If you are stuck, change your approach or ask: an issue of kind `unclear` or `blocked`. A question is never counted against you.

## Where to put what comes back

Put what you hand back in one folder: each record in its own file, and anything else (a note, a report) beside them.
Whoever holds this brief gives the folder to `hub doer back CASE FOLDER --step plans-1 --made-at TIME`. A record about an item this brief did not ask for, or with another hash than the one given, is refused with the reason. A file that is on no form is kept and listed for a person to place.
````

The take-back reads the folder as data: nothing in it is run, imported or followed, and a file's name and every text in it is one printable line. A record on a form is
checked as `hub record check` does and must be about an item the brief asked for, with the hash the brief gave: it is `filed` (as `hub case add` would file it) or
`refused` with the reason. A decision is filed whatever it is, and the page says whether it counts. A file on no form is never refused: it is kept under
`inputs/handed-back/<step>_<time>/` for a person to place. A link, a device, a file over the size cap and a name that is not one plain token are set aside, never followed;
a name is shown as itself only when it is one plain token. In the story the folder held the eight outcomes and three issues of the first cycle, an outcome about
an item the brief did not ask for, an outcome for the step with no outcome that carries a stale hash, a plain note, a link and a file with a hostile name. As printed:

```
take-back for plans-1, brief brf-4a43bb8941ba
  x-ce77e0c4784a7a2d  set aside: its name is not one plain token (a hidden name, a separator or `..` is never accepted)
  iss-c1-owner.toml  filed as an issue in records/issues  (by person:operations-role)
  iss-c1-owners.toml  filed as an issue in records/issues  (by person:operations-role)
  iss-c1-runbook.toml  filed as an issue in records/issues  (by person:operations-role)
  linked  set aside: is a link: a link is never followed
  note.txt  handed in and not on a form: kept in inputs/handed-back/plans-1_20261214T120000Z, for a person to place
  out-c1-1.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-2.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-3.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-4.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-5.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-6.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-7.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-c1-8.toml  filed as an outcome in records/outcomes  (by person:operations-role)
  out-extra.toml  refused: it is about an item the brief did not ask for  (by person:operations-role)
  out-stale.toml  refused: the item's hash is not the one the brief gave: the record is stale or about another version of the item  (by person:operations-role)
still owed for plans-1: outcomes: 1 item(s): STEP-0003
the loop cannot go on yet
```

The one step still owed is the one whose outcome came back stale, so the loop does not go on until a person chooses to (`--owed-anyway`, section 3). The same hand-off ran for
the scoring step (one agent, a ledger) and for the lessons step (decisions: a delegate's that counts under `ACT-01`, one that does not, and one about another module's
document, refused here and filed with `hub case add`). `docs/doers.md` is the design.

## 8. Starting a doer, and what comes back

Section 7 hands a step over as files and starts nobody. When the operator lists a launcher in the hub's table of adapters, the hub can start the doer itself, one call, and
stop. The shipped table is `examples/adapters/adapters.toml` (a stand-in that acts on nothing; a command word that begins `./` is read from the folder of the table file) and the shipped
case is `examples/cases/exec-demo`, made by `python3 -m tests.make_exec_example FOLDER`. Nothing here waits, polls or tries again.

```sh
hub exec launch CASE --made-at TIME --adapters TABLE --by model:conductor --as-role loop-manager --entry ACT-L-01   # one `start`; the gate first
hub exec status CASE EXE --ask --made-at TIME --adapters TABLE                                                   # one `status` and one event
hub doer back CASE --launch EXE --made-at TIME                                                                   # takes what the launch wrote into back/ as any hand-in
hub exec stop CASE EXE --made-at TIME --by person:owner --adapters TABLE                                         # one `stop`; no decision is needed
hub loop run CASE --made-at T1 --made-at T2 --launch --adapters TABLE --commands FILE                            # runs, and at the stop launches once; never waits
hub exec replay CASE --out DIR                                                                                   # every record made again, no adapter called
hub exec statement CASE DEC-ID --key KEY-ID --keys REGISTER                                                       # the bytes a person signs, with the hub's own reading (docs/part-19.md)
hub exec proof CASE DEC-ID --key KEY-ID --keys REGISTER --signature FILE --made-at TIME                           # files the signature made elsewhere; verifies nothing
hub exec run CASE REQ --made-at TIME --adapters TABLE --keys REGISTER                                             # on a real adapter: the verifier is asked first; an unproven accept asks
```

`automation_mode = "semi"` in the loop file lets a delegate's go start a doer under an entry of the list of authorized actions; `manual` asks a person every time. The status page
has a section `executions`, `hub loop next` names the launcher, and a brief lists `may_act`. `docs/executor.md` is the design; the records are at the end of `docs/contract.md`. An adapter with no `stand_in = true` mark is real: a person's go on it counts only with a proof (`docs/part-19.md`); the shipped table marks its adapters, so the rehearsal runs as it did. Not checked, wherever a page says `proven`: that the person held the key, and that they read and meant what was signed.

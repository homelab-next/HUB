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
`catalogues`, `outcomes`, `issues`, `decisions`, `proposals`, `notices` and `ledgers`. A name is one plain token; a link, `..` or an absolute path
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

## 4. Look at the case, and replay it

```sh
hub case status work/cases/C-DEMO
hub case replay work/cases/C-DEMO --commands commands.toml --out replay
```

`status` is one page, in this order: the loop and where it stands; what is owed and by whom; the last time a person moved on with work owed
(only if there was one); the open rows that need a person, newest document first; the newest document of each module; and what was asked,
done and left. A case with nothing in it reads fine, and so does one with a damaged file (it is counted and noted; exit 0).

This is the page of the story case at its end (all invented; a test checks that this text is exactly what the command prints). While a step is
still owed, the section "what is owed and by whom" lists each item instead of "nothing".

```
case C-LOOP: A story of two cycles (opened 2026-12-09T09:00:00Z)
loop loop.main-loop: 12 steps; 12 run(s)
last step: plans-3
next: done

what is owed and by whom:
  nothing

moved on with work owed (the last time):
  step eval-1, made at 2026-12-17T09:00:00Z, by person:lead-1 (a stated claim, not checked)
  reason: The step with no outcome is a known gap; the guide may still be made.
  owed then: outcomes: STEP-0003

open rows that need a person, newest document first:
  LEARN_20270106T090000Z.md  GAP-no-item-plans  1 issues for plans name no library item, so the lead names none. To close it: name the item in each issue
  LEARN_20270106T090000Z.md  GAP-why-no-value  no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20270106T090000Z.md  GAP-why-plans-credential-store-reads  credential-store-reads of plans: not done, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  EVAL_20270105T090000Z.md  GAP-issue-plans-1b228e90  Issue, no item (unclear): The weekly check has no agreed owner. To close it: read it
  EVAL_20270105T090000Z.md  GAP-novalue  no value was recorded for these measures To close it: hand in an outcome or a Strat2Task-style outcome that records a value
  EVAL_20270105T090000Z.md  GAP-score  [withheld: command-shape]
  PLANS_20261223T110000Z.md  STEP-0010  Take or leave: Plan first, before STEP-0007: The owners of the other three privileged groups are not named.
  PLANS_20261223T110000Z.md  LED-0002  Look into STEP-0001 of plans.
  PLANS_20261223T110000Z.md  LED-0003  Look into STEP-0004 of plans.
  PLANS_20261223T110000Z.md  LED-0004  Look into STEP-0007 of plans.
  PLANS_20261223T110000Z.md  LED-0005  Look into credential-store-reads of plans.
  PLANS_20261223T110000Z.md  LED-0006  Look into issues for plans that name no item.
  PLANS_20261223T110000Z.md  LED-0007  Look into unexplained-scheduled-tasks of plans.
  PLANS_20261223T110000Z.md  LED-0008  Look into unnoticed-local-accounts of plans.
  PLANS_20261223T110000Z.md  LOK-0001  STEP-0001, the plan item rests on: GOAL-LOE-0001-E-01, T1053.005, T-02
  PLANS_20261223T110000Z.md  LOK-0002  STEP-0004, the plan item rests on: GOAL-LOE-0002-E-02, M1018, T-03
  PLANS_20261223T110000Z.md  LOK-0003  STEP-0007, the plan item rests on: GOAL-LOE-0002-E-03, M1026
  PLANS_20261222T110000Z.md  STEP-0010  Take or leave: Plan first, before STEP-0007: The owners of the other three privileged groups are not named.
  PLANS_20261222T110000Z.md  LED-0002  Look into STEP-0001 of plans.
  PLANS_20261222T110000Z.md  LED-0003  Look into STEP-0004 of plans.
  PLANS_20261222T110000Z.md  LED-0004  Look into STEP-0007 of plans.
  PLANS_20261222T110000Z.md  LED-0005  Look into credential-store-reads of plans.
  PLANS_20261222T110000Z.md  LED-0006  Look into issues for plans that name no item.
  PLANS_20261222T110000Z.md  LED-0007  Look into unexplained-scheduled-tasks of plans.
  PLANS_20261222T110000Z.md  LED-0008  Look into unnoticed-local-accounts of plans.
  PLANS_20261222T110000Z.md  LOK-0001  STEP-0001, the plan item rests on: GOAL-LOE-0001-E-01, T1053.005, T-02
  PLANS_20261222T110000Z.md  LOK-0002  STEP-0004, the plan item rests on: GOAL-LOE-0002-E-02, M1018, T-03
  PLANS_20261222T110000Z.md  LOK-0003  STEP-0007, the plan item rests on: GOAL-LOE-0002-E-03, M1026
  S2T_20261222T090000Z.md  GAP-parent-effect  Records with no effect above them: nothing says what they serve To close it: link each to an effect
  S2T_20261222T090000Z.md  LED-0009  Look into creators-named of s2t.
  S2T_20261222T090000Z.md  LED-0010  Look into credential-hunts-run of s2t.
  S2T_20261222T090000Z.md  LED-0011  Look into groups-restricted of s2t.
  S2T_20261222T090000Z.md  LED-0012  Look into hunts-run of s2t.
  S2T_20261222T090000Z.md  LED-0013  Look into local-account-hunts-run of s2t.
  S2T_20261222T090000Z.md  LED-0014  Look into removals-planned of s2t.
  LEARN_20261218T090000Z.md  GAP-no-item-plans  1 issues for plans name no library item, so the lead names none. To close it: name the item in each issue
  LEARN_20261218T090000Z.md  GAP-rows-unknown  1 ledger rows are left unknown with nothing behind them. To close it: write the outcome of each item, or log an issue against it
  LEARN_20261218T090000Z.md  GAP-why-no-value  no-value, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20261218T090000Z.md  GAP-why-plans-credential-store-reads  credential-store-reads of plans: not done, and nothing was noted about why. To close it: log an issue against the item, or give the scorer's reason
  LEARN_20261218T090000Z.md  PRP-0001  Take or leave: Add to the prerequisites of STEP-0001: There is no runbook for removing a scheduled task.

newest document of each module:
  eval    EVAL_20270105T090000Z.md  (40 items)
  goals   GOALS_20261223T100000Z.md  (9 items)
  learn   LEARN_20270106T090000Z.md  (24 items)
  plans   PLANS_20261223T110000Z.md  (9 items)
  s2t     S2T_20261222T090000Z.md  (14 items)

asked, done, left (from the newest document and the outcomes):
  PLANS_20261223T110000Z.md: asked 3, done 0, left 3
    left  STEP-0012  Local Account (hunt:T1136.001)
    left  STEP-0011  Privileged Account Management (harden:M1026)
    left  STEP-0013  Record count at the weekly check
  S2T_20261222T090000Z.md: asked 7, done 0, left 7
    left  T-01  Hunt for scheduled-task persistence on workstations.
    left  T-02  Plan the removal of a confirmed scheduled-task persistence.
    left  T-03  Restrict who can read the credential store on workstations.
    left  T-04  Hunt for reads of the credential store by unexpected processes.
    left  T-05  Explain who created a given scheduled task.
    left  T-06  Hunt for new local accounts on workstations.
    left  T-07  Review the logons of new local accounts on workstations once a week.
```

`replay` runs every recorded phase command again, in order, into a new folder, laying out for each step exactly the files it was handed (by the
names and hashes in `runs/`), and compares bytes with the case. Exit 0 means every document is identical; exit 1 names each file that differs.

## 5. What is in the case

`documents/` holds `TOKEN_TIME.md`, never overwritten. `runs/` holds one `hub-run/1` record for each call of a step. `index.json` is derived
(`hub case index CASE` rebuilds it; deleting it loses nothing). No case path and no machine name is written into a run record.

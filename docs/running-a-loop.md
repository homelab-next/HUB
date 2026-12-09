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

`replay` runs every recorded phase command again, in order, into a new folder, laying out for each step exactly the files it was handed (by the
names and hashes in `runs/`), and compares bytes with the case. Exit 0 means every document is identical; exit 1 names each file that differs.

## 5. What is in the case

`documents/` holds `TOKEN_TIME.md`, never overwritten. `runs/` holds one `hub-run/1` record for each call of a step. `index.json` is derived
(`hub case index CASE` rebuilds it; deleting it loses nothing). No case path and no machine name is written into a run record.

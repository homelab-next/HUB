# The family: what each repository is, and what to copy for what

Every repository is at `https://github.com/homelab-next/<NAME>`. Each one runs alone from a copy of its folder: the Python ones need
Python 3.11 or later and nothing else. Copy only what the job in front of you needs.

## The repositories

| Repository | Command | What it is |
|---|---|---|
| HUB | `hub` | The shared contract, the registry of every module, the phase-document code, the case folder and the loop runner. |
| Strat2Task | `s2t` | Strategy to tasks: a checked chain, and one tasking per task. |
| GOALS | `goals` | Guidance, objectives, authorities, lines of effort and strategy. |
| PLANS | `plans` | Ranks and links planned work and prints a plan. |
| EVAL | `eval` | How to score what was done against what was planned. |
| LEARN | `learn` | Lessons learned: records, root causes and proposals. |
| HUNT | `hunt` | A hunt plan for each MITRE ATT&CK technique. |
| CLEAR | `clearplan` | A response plan for each technique. |
| HARDEN | `hardenplan` | Hardening measures by ATT&CK mitigation. |
| ASSESS | `assessplan` | Checks by ID: what to check, and the evidence that would show it. |
| ASQ | `asq` | Analytical structured questions: records, answers and decisions. |
| LOADOUT | `loadout` | Loops, operating instructions, actions, domain knowledge, utilities and tools, and kits made of them. |
| DETECT | `detect` | Detection content as data: rules, example events, correlation definitions and derived coverage. |
| DISSECT | `dissect` | File-analysis plans, a taxonomy, and records of what a person found. |
| PUBLISH | `publish` | Product templates, analytic standards, products and feedback: checks and prints. |
| VOUCH | (run by HUB) | The signature verifier HUB calls to prove that a person decided (`docs/part-19.md`). |
| PATH | `pivot` | Routes between the data you have and the answers you want (TypeScript, on Bun). |
| CASE | (a web application) | The workbench an analyst runs a case in (TypeScript, on Bun). |

The registry (`hub registry`, from `hublib/data/registry.toml`) is the one list of record: tokens, packages, item kinds and schemas.

## What to copy

- **To read plans.** HUNT, CLEAR, HARDEN or ASSESS, whichever you want. Each is whole by itself; copy one and run its `describe`.
- **To run the loop.** HUB, and the five modules that have the `phase` verb the runner calls: Strat2Task, GOALS, PLANS, EVAL and LEARN.
  Install them, or put their folders on `PYTHONPATH`. The shipped loop (`examples/loops/main-loop.toml`) runs them in that order, and
  `docs/running-a-loop.md` walks through it. The walk-through also hands the loop catalogue snapshots of HUNT, HARDEN,
  CLEAR and ASSESS: files a person adds to the case folder (`hub case add ... catalogues`), made with each module's own command.
- **To run a case in a browser.** CASE alone. Its install step fetches PATH at a pinned release, so PATH needs no copy of its own, and
  CASE carries checked copies of the LOADOUT text it reads. Today CASE reads and writes none of the other modules' records.
- **To write a module that fits.** HUB only: `docs/adopting.md`, then `docs/testing.md`.
- **To connect a real tool to HUB.** HUB and VOUCH, with a second owning account and a key register (`docs/executor.md`,
  `docs/part-19.md`). No real adapter ships.

## What does not call what

- No phase module calls another. A module reads documents it is handed and prints one; HUB's runner is the only caller.
- HUNT, CLEAR, HARDEN and ASSESS have no `phase` verb yet, so the runner does not call them; a loop reads the catalogue snapshots a person put in the case folder.
- The other modules (ASQ, LOADOUT, DETECT, DISSECT, PUBLISH) are used by their own commands. HUB lists them and calls none of them.
- A person or an agent does the work a document describes. A check verifies the form of what comes back and no more.

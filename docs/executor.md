# The executor

**Approved by the owner, 2026-12-10, with every recommendation of the owner questions as written** (section on questions). Built in the order of the build steps.

Date: 2026-12-10. **Proposed design. Not approved and not built.** It is the slice `docs/slice-2.md` (section 7) and `docs/doers.md` (section 6) left for
later: starting a doer from the hub, and letting a doer act on a real system, both behind the list of authorized actions of `docs/revision-6.md`.
Every name of an adapter, a role, an action and a person below is invented.

It changes nothing in part 17, in the spine (`records.counts` is called as it is) or in any sibling library. It adds a package `hublib/executor/`, the
command `hub exec`, five records of the hub's own, one option of `hub loop run`, one option of `hub doer back`, one key of `hub-brief/1` and one section
of the status page.

## 1. Rules this slice keeps, and what checks each

A rule checked by `nothing` is advisory and is shown so wherever it is shown.

| Rule | Checked by |
|---|---|
| The hub starts exactly one kind of thing: a command of its own table of adapters (section 3). No command, adapter name or argument comes from a loop file, a document, a brief, a list or a handed-back folder | `hub exec gate` (the table is the only source), and a test that reads the code of `hublib` |
| Only `hublib/executor/adapters.py` and `hublib/runner.py` can start a process; the gate, the request and the replay cannot | a test that reads the code (as `tests/test_doers.py` does) |
| Nothing is started without a `go` of the gate (section 5); `describe` is the one adapter verb called before a go | `hub exec gate`; a stand-in adapter that leaves a mark when called |
| A person's go is a decision record filed in the case, never a flag | `hub exec gate` |
| A model's go counts only under an entry of the list in force, at the level in force; a restraint overrides every entry; a person overrules both | `hub exec gate`, by `records.delegation` unchanged plus the conditions of section 5 |
| With no list in the case every request asks a person | `hub exec gate` |
| A request is run at most once | `hub exec run` (the claim file, section 6) |
| No clock is read; every time is given; same inputs and the same adapter answer give the same bytes | `hub exec replay`, and a test that reads the code |
| What an adapter prints or writes is hostile data: read as data, capped, one printable line where shown, never run, imported or followed | `hub exec run` (the reader), fuzz |
| No date blocks or changes anything (`valid_until` of an action record is not read) | `hub exec gate` (it has no such rule) |
| WHO typed a principal (`by`, `as_role`, `set_by`, `issued_by`) | on a real adapter, `hub exec gate` (by a proof, part 19); elsewhere nothing: a stated claim |
| That an adapter does only what its verb says, obeys `stop`, and that a launched doer acts on real systems only through `hub exec act` | nothing: the adapter's word |
| The target of an action (which machine, which account) is inside what the owner meant | nothing in the hub: the adapter's own allow-list (question 6) |
| The words of an entry's `what` ("when an intruder is active") | nothing |

## 2. What "launch" means for each doer shape

A launch is ONE call of a launcher's `start` verb with the brief folder of `hub doer brief`. The work then goes on outside the hub. The hub never waits
for it, never polls it and never splits it.

| Shape | What a launch is | What comes back |
|---|---|---|
| `person` | nothing. `hub exec launch` on such a step starts nothing, writes nothing and says so (exit 3): a person is handed the brief by whoever holds it | a folder for `hub doer back`, as today |
| `single-agent` | one `start` of a launcher that declares `single-agent`; one handle | one back folder |
| `curated-swarm` | one `start` of a launcher that declares `curated-swarm`, handed the brief with its `group`; ONE handle for the whole group. The adapter starts the members; the hub does not | ONE back folder, each record `by` whoever did it |
| `graph` | as `curated-swarm`, with a launcher that declares `graph`. Nodes and edges are the adapter's own; the hub hands the group's members and nothing about edges (a LOADOUT `group` holds none) | ONE back folder |

`doer.shape` gains a check where the hub launches: the launcher must declare the shape (`hub exec gate`). Where a person hands the brief over it stays
checked by nothing. How many members a group adapter starts is its own word (`checked by: nothing`).

## 3. Adapters: the table and the contract

### The table

An adapter is a program outside this repository. The hub finds it only in its own table: `--adapters FILE`, else `hub/adapters.toml` in the private
overlay (`--context DIR`), else there is none and nothing can be started. A table is read as `commands.toml` is (`runner.load_commands`).

```toml
[launch.agent-desk]                      # a launcher: starts doers
command = ["python3", "-m", "agentdesk_adapter"]
seconds = 60                             # the most one call may take; 1 to 3600; default 60 (launch, notify) or 120 (act)
pass_env = ["AGENT_DESK_HOME"]           # names of environment variables passed on; at most 10; values are never recorded

[act.containment]                        # an action adapter: does the actions its `describe` lists
command = ["python3", "-m", "containment_adapter"]

[notify.owner-line]                      # at most one: delivers a notice (section 7)
command = ["python3", "-m", "ownerline_adapter"]

[limits]
unreviewed = 5                           # the brake of section 7; a whole number of 0 or more; default 5; 0 means no brake
```

- A name is one plain token of at most 60 characters. `command` is a list of one to eight texts. At most 20 adapters of a kind. Any other key, table or
  shape: exit 2, nothing started.
- An adapter is run as the runner runs a phase command: an argument list, no shell, `stdin` closed, the time limit, at most 64 KiB printed, the working
  folder the work folder (below), the runner's small environment plus the variables `pass_env` names. The hub passes no credential: an adapter holds
  its own.
- Every process the hub starts (an adapter, the verifier, a module's `phase` command) runs in its own session and process group. At the time limit, past the output
  limit, or when the process has exited but something it started still holds its output open at the limit, the hub kills the whole group (SIGKILL) and the call returns
  within about the limit plus a second. It signals only a group it made itself. What this does NOT stop: a process that leaves the group on purpose (it calls `setsid`
  or `setpgid`, or a launcher that starts an agent as a daemon). That process is neither killed nor waited for; what the call had read is kept, and the process can go on
  holding the output and running after the call. A launcher that must outlive its call has to do so this way and must not print through the hub's pipes afterwards.
- Two action adapters that declare the same action, or several launchers for a shape with no `--adapter NAME` given: exit 2, nothing started.

### The verbs the hub calls

Every answer is one line of JSON on standard output and nothing else. Exit 0 goes with `ok: true`; any difference is noted.

| Kind | Verb, as called | Must do | Answer `state` |
|---|---|---|---|
| all | `describe --json` | change nothing; print `hub-adapter/1` | — |
| launch | `start --request FILE --in DIR --back DIR --case DIR --json` | start the doer on the brief in `--in` and return within the time limit with a handle; the doer writes what it hands back into `--back` | `running`, `finished`, `failed`, `refused` |
| launch | `status --handle H --json` | change nothing | `running`, `finished`, `failed`, `stopped`, `unknown` |
| launch | `stop --handle H --json` | stop the doer and every member; safe to call twice | `stopped`, `finished`, `failed`, `unknown` |
| act | `do --request FILE --out DIR --json` | do the one action of the request, with its `params`, and return within the time limit; files it wants kept go into `--out` | `done`, `refused`, `failed` |
| act | `undo --request FILE --out DIR --json` | optional: reverse it | `done`, `refused`, `failed` |
| notify | `send --notice FILE --json` | deliver the notice to the owner | `delivered`, `failed` |

- `--case DIR` is given to `start` only so that the doer can call `hub exec act CASE ...` and `hub progress`. It is never recorded. An adapter reads and
  writes the case only through `hub` commands (`checked by: nothing`).
- **`hub-adapter/1`** (the answer of `describe`): `schema`; `name` (the table's name, else the adapter is not usable); `version` (one line, at most 60);
  `kind` (`launch`, `act`, `notify`); `contract` (the whole number 1); `shapes` (launch: any of `single-agent`, `curated-swarm`, `graph`; else `[]`);
  `actions` (act: at most 50 action ids, each one plain token; else `[]`); `verbs` (the verbs it has). Any other key, or one missing: not usable. Its
  hash (canonical JSON) is `describe_sha256`.
- **`hub-adapter-answer/1`** (every other answer): `schema`; `verb`; `ok` (true or false); `state` (a word of the table above); `handle` (`start` only:
  one plain token of at most 100 characters, else null); `note` (one line of at most 200 characters, or `""`); `files` (`do`, `undo`: the names it put
  in `--out`, at most 20, else `[]`). Any other key, one missing, a word not listed, more than 64 KiB, or no answer in time: **the answer is not usable**
  and the state recorded is `not known: the adapter may have run`. Nothing is tried again by the hub.

### What the hub hands, how it knows, how it stops

- **Handed** (the work folder `<store>/work/<case id>/<exe id>/`, outside the case, made new, never written over, never deleted by the hub): `request.json`
  (the request, section 4); `in/` (launch: the brief folder, byte for byte); `back/` (launch: empty); `out/` (act: empty). Nothing else.
- **Handed back.** Launch: whatever is in `back/`, read only by `hub doer back` with its rules (records on forms, everything else kept for a person).
  Act: at most 20 files in `out/`, each a plain-token name and at most 1 MiB; these are copied to `exec/out/<exe id>/` with their hashes; a link, a
  device, a larger file or another name is set aside and named. Nothing handed back is run, imported or followed.
- **How the hub knows it ran.** By the answer of `start` or `do`, kept byte for byte, and the execution record made from it. For a launch that is all
  it knows until someone asks: `hub exec status CASE EXE --ask --made-at TIME` calls `status` once and writes one event. The only proof of work is what
  `hub doer back` files.
- **How it is stopped.** `hub exec stop CASE EXE --made-at TIME --by PRINCIPAL [--reason TEXT]` calls `stop` once and writes one event. Stop passes no
  gate: any principal may stop, because stopping a doer is the cautious act, and who asked is recorded as a stated claim. The hub cannot kill a doer
  itself; where the adapter does not confirm, the page says `stop asked, not confirmed`. Each single call also ends at its time limit. To stop every
  FURTHER go of a delegate, a person files a newer list with the restraint `library = "hub"`, `never = true` (section 5, E5c), or a level record.

## 4. The request

Everything that may be started is first written down as a request. A request is a function of the case and the arguments: same inputs, same bytes.

**`hub-exec-request/1`** (`exec/requests/<id>.json`, written once):

| Key | Meaning |
|---|---|
| `schema` | `hub-exec-request/1` |
| `id` | `req-` and the first twelve digits of `sha256` |
| `case` | the case's `id` |
| `kind` | `launch` or `action` |
| `word` | what an entry's `change` must equal: for a launch the launcher's name; for an action the action's id; for an undo the id and `:undo` |
| `verb` | `start`, `do` or `undo` |
| `step` | the loop step, or null for an action asked outside a step |
| `adapter` | `{name, kind, version, describe_sha256}` as `describe` answered when the request was made |
| `doer` | launch: `{role, shape, group}` of the step (`group` null where none); action: null |
| `brief` | launch: `{id, folder}` of the brief handed; action: null |
| `action` | action: `{id, loadout, action_effect, reversible, gate, label, named}` : what the kit of the asker's role in `inputs/loadout/` says of it (`loadout` is `{name, sha256}` or null; the others are the kit's words, or null where no kit or no row; `named` is true, false or null); launch: null |
| `for` | action: the `exe-` id of the launch the asker works under, or null |
| `by`, `as_role` | who asks and in what role: stated claims |
| `role_is` | `the role of launch <id>`, or `the ref of a member of its group`, or `a stated claim, not checked` |
| `reason` | one line of 1 to 200 characters; required for an action; null allowed for a launch |
| `evidence` | at most 20 hashes or locators, as an outcome's `evidence` (17.9); `[]` where none |
| `params` | action: a table of at most 20 keys (plain tokens), each value one printable line of at most 200 characters; launch: `{}`. Handed to the adapter in the request file, never as an argument |
| `inputs` | each `{name, path, kind, sha256}`, `path` relative to the case: for a launch every file of the brief folder; for an action the loadout record read |
| `made_at` | the time given |
| `sha256` | the SHA-256 of the canonical JSON of every key above: the hash a decision names |

A decision about a request is a `phase-decision/1` with `about = {library = "hub", item = <the request's id>, item_sha256 = <its sha256>}`, as an answer
to an orient finding is. `hub exec form CASE REQ [--entry ACT-ID]` prints it filled in. `hub exec who CASE REQ` says who may decide it now.

## 5. The gate

One pure function, `executor.gate.verdict(request, case, at)`, named `hub exec gate` wherever a rule names its check. `at` is the time given to the
call that would start something. It answers `go`, `ask`, `rejected` or `refuse`, with the reason, and for `ask` who may decide.

**The list in force** is the newest `hub-actions/1` of `records/authority/` by `made_at` (ties: the larger hash). Older lists allow nothing here.
**The level in force** is the `level` of the newest `hub-level/1` whose `set_by` is a `person:`; a level record set by anything else is not read, and
is listed with that reason. None: the lowest word of the list. The hub computes neither; nothing in this slice raises or lowers a level.

In order:

- **E1.** The request is not whole, or its `sha256` is not the hash of its keys: `refuse`.
- **E2.** The adapter is not in the table; or its `describe` now gives another hash than `adapter.describe_sha256` (`the adapter changed after the request
  was made`); or a launcher does not declare the doer's shape; or an action adapter does not declare the action: `refuse`.
- **E3.** A claim for the request exists (section 6): `refuse`, `this request was already run, or is being run`.
- **E4.** `at` is earlier than the request's `made_at`, or than the `made_at` of the list in force or of the level record read: `refuse`,
  `the time given is earlier than a record this rests on`. (A time in the past cannot borrow a level that is no longer in force.)
- **E5.** Read every well-formed decision of `records/decisions/` whose `about` is library `hub` and this request's id. One with another
  `item_sha256` is stale: listed, not used. For each of the others, whether it **passes**:
  - **a.** its `by` is a `person:`: it passes, `a person decided`. Nothing below is asked of it, except E6's two-person rule.
  - **b.** else `records.delegation(decision, {library: "hub", kind: <request.kind>, change: <request.word>}, [the list in force, the person-set
    level records not later than at])` must count: the nine steps of revision 6, unchanged, its reason word for word where it does not.
  - **c.** the entry it names must state `library = "hub"`, `about_kind` and `change`, all three. An entry with `library = "*"`, or with no
    `about_kind`, or with no `change`, never allows an execution: `the entry <id> does not name an execution`. (So a list written for decisions about
    rows starts nothing.) A restraint is read as revision 6 reads it: `library = "*"` or `"hub"` with no `about_kind` applies to every execution.
  - **d.** its `made_at` is not earlier than the request's or the level record's, and not later than `at`.
  - **e.** launch: the loop's `automation_mode` is `semi` or `auto` (absent, `manual` or unknown: `the loop asks for a person at every launch`), and
    the step's own `gate` is absent, `none` or `approve`.
  - **f.** action, from `request.action` (LOADOUT, read the cautious way; caution only increases): a kit for the asker's role is in the case and
    names the action (`named` true), else `nothing in the case describes this action for this role: unknown is read as destructive`; its `label`
    is `approved-stated`; its `action_effect` is `read-only`, or `changes` with `reversible` `true`; its `gate` is `none` or `approve`. An undo is read
    from the row of the action it undoes.
  - **g.** where the request names a launch (`for`) and the decision's maker is the asker: `as_role` is that launch's `doer.role` or the `ref` of a
    member of its group, else `the role claimed is not the role the doer was launched in`. The launch must not have ended.
  - **h.** the brake (section 7): fewer executions under this entry wait for a review than `limits.unreviewed`.
- **E6.** Who decides. If any person's decision was read, the newest of them decides (by `made_at`, then the larger hash): `accept` is `go`,
  `reject` is `rejected`. Where the action's `gate` or the step's `gate` is `two-person` or unknown, `go` needs the two newest person decisions to
  be `accept` by two different principals; with one, `ask`, `one more person`. With no person's decision, the newest delegate decision that passes
  decides the same way. Otherwise `ask`.
- **E7.** For `ask`: the owner, always; and each entry of the list in force under which an accept made now would pass b to h, with its role and
  `tell` (as `authority.who` does); or why none does.

**With no list in the case** E5b fails for every maker that is not a person (`no list of authorized actions was handed in`), so every request asks a
person. **A person always overrules:** a person's `reject` filed at any time stops a request not yet run; `hub exec stop` stops a launch; a person's
accept passes whatever the list, the level, the loop's mode and LOADOUT say, two-person excepted.

A go is for one request. A request holds its time, so launching again is a new request and needs its own decision.

**How a decision gets there.** A person: `hub exec form`, fill it, `hub case add CASE decisions FILE`. A model or persona, in the same call that
runs: `--by PRINCIPAL --as-role ROLE [--entry ACT-ID]` on `hub exec launch`, `act`, `run` or `hub loop run --launch`. The hub then writes the
decision the caller states (`origin = "delegated"`, `under` filled from the entry named, or from the first entry of E7 where none is named, and the
record says which), files it, and asks the gate. The hub decides nothing by this: the caller did, and the gate judges it like any decision.
`--by person:...` on these verbs is exit 2.

## 6. Running, and the execution record

    hub exec launch CASE [--step ID] [--adapter NAME] --made-at TIME [--by P --as-role R [--entry ID]] [--adapters FILE] [--dry-run] [--json]
    hub exec act CASE --action ID [--undo] [--params FILE] --reason TEXT [--evidence E ...] [--for EXE] --by P --as-role R [--entry ID] --made-at TIME [--copy-out DIR] [--adapters FILE] [--dry-run] [--json]
    hub exec run CASE REQ --made-at TIME [--by P --as-role R [--entry ID]] [--copy-out DIR] [--adapters FILE] [--dry-run] [--json]
    hub exec who CASE REQ            hub exec form CASE REQ|EXE [--entry ID]            hub exec adapters [--adapters FILE]
    hub exec status CASE [EXE] [--ask --made-at TIME]            hub exec stop CASE EXE --made-at TIME --by P [--reason TEXT]
    hub exec replay CASE --out DIR

`launch` and `act` make the request (calling `describe`), file it, and go on as `run` does. `run`, in this order:

1. the gate. `ask`: nothing is started; the request stays filed and is owed (exit 3, with who may decide). `rejected` or `refuse`: exit 1.
2. the claim: `exec/claims/<req id>` is made new (it fails if there). From here the request is never run again. A claim with no execution record
   is shown as `claimed, no record: the adapter may or may not have run` and is a person's to look at.
3. `tell = "now"`: the notice `before` is written into `records/notices/`, and sent if a notifier is listed (section 7). This comes BEFORE the adapter.
4. the work folder is made and the adapter's verb is called once.
5. the answer is kept byte for byte (`exec/answers/<exe id>.<verb>.json`), the files of `out/` are taken, for `tell = "now"` the notice `after` is
   written and sent, the execution record is written, the index rebuilt.

Exit 0 when the adapter answered `ok: true`; 1 when it failed, refused or gave no usable answer (the record is written all the same); 3 for `ask`.

**`hub-exec/1`** (`exec/runs/<id>.json`, written once; same request, same decisions and same adapter answer give the same bytes):

| Key | Meaning |
|---|---|
| `schema` | `hub-exec/1` |
| `id` | `exe-` and the twelve digits of its request's id |
| `case`, `made_at` | the case's `id`; the time given to the call |
| `request` | `{id, sha256}` |
| `kind`, `word`, `verb`, `step` | as the request |
| `adapter` | `{name, kind, version, describe_sha256}` as asked again at the run |
| `gate` | `{verdict: "go", passed_by, reason, decisions, entry, list, level, level_record, tell, loop_mode, loadout}`: `passed_by` is `a person` or `an entry`; `reason` the gate's words; `decisions` each `{id, sha256, by, by_is, decision, passes, reason}` of every decision read (`by_is` says it is a stated claim); `entry` the entry's id or null; `list` and `level_record` `{id, sha256}` or null; `level` the word in force or null; `tell` `now`, `after` or null; `loop_mode` the loop's word (launch) or null; `loadout` the five words of `request.action` (action) or null |
| `told` | `{when, notices}`: `when` is `now`, `after`, or `not told: a person decided`; `notices` each `{id, sha256, delivery}`, `delivery` one of `delivered`, `not delivered: <one line>`, `no notifier is listed` |
| `handed` | each `{name, sha256}` of the files of the work folder the adapter was given |
| `command` | `{adapter, arguments}`: the verb and its arguments with `<request>`, `<in>`, `<back>`, `<out>`, `<case>` in place of every path; the command itself is never recorded |
| `exit` | the adapter's exit code; `-1` when it could not be started, ran too long or printed too much |
| `answer` | `{file, sha256, ok, state, handle, note}`: the kept answer and what was read from it, each text one printable line through the danger screen; `ok`, `state` and `handle` null where the answer is not usable |
| `outputs` | act: each `{name, path, sha256}` kept under `exec/out/<id>/`; `set_aside`: each `{name, why}` |
| `state` | action: `done`, `refused by the adapter`, `failed`, `not started`, `not known: the adapter may have run`; launch: `started`, `finished`, `failed`, `refused by the adapter`, `not started`, `not known: the adapter may have run` |
| `notes` | at most five lines of standard error, one line each, with no place on this machine |
| `problem` | present only when the call failed: why, in one line |

**`hub-exec-event/1`** (`exec/events/<exe id>.<seq>.json`, written once each; what a later call learned or asked about a launch): `schema`; `id`
(`evt-`, the twelve digits, `-`, `seq`); `exec` (`{id, sha256}`); `case`; `seq` (from 1); `what` (`status` or `stop`); `made_at`; `by` (stop: the
principal, a stated claim; status: null); `reason` (stop: one line or null); `exit`; `answer` (`{file, sha256, ok, state, note}`); `ended` (true
when `state` is `finished`, `failed` or `stopped`). A launch has ended when an event says so, or its own `state` is not `started`. One that has
not is shown as `started, not known to have ended`: the hub does not guess.

**The notice of an execution** is a `phase-notice/1` with `kind = "execution"` (as the orient check's has `kind = "orient-finding"`; checked by
`hub record check` through `hublib/executor/records.py`): `schema`, `kind`, `id` (`ntc-`, the twelve digits, `-before` or `-after`), `about`
(`{library: "hub", item: <request id>, item_sha256}`), `by`, `as_role`, `under`, `made_at` (the run's) and `text` (one line: who, in what role, is about
to run or ran what, under which entry, at which level, the asker's reason, and for `after` the state and the adapter's note).

The index gains the kinds `exec-request`, `exec-claim`, `exec`, `exec-answer`, `exec-out`, `exec-event`. The five schemas (`hub-exec-request/1`,
`hub-exec/1`, `hub-exec-event/1`, `hub-adapter/1`, `hub-adapter-answer/1`) go into the registry under `hub` (an addition, no patch).

## 7. Break-glass: an emergency action authorized beforehand

The owner's words: delegating to an agent "the ability to save the network from an intruder if needed". It is written with the list and the levels
that exist. No new record, no matrix.

```toml
schema = "hub-actions/1"
id = "ACTIONS-0002"
issued_by = "person:owner"
made_at = "2026-12-10T09:00:00Z"
levels = ["routine", "raised", "emergency"]

[[action]]
id = "ACT-BG-01"
what = "Cut one workstation off the network while an intruder is active on it"
decision = "accept"
library = "hub"
about_kind = "action"
change = "action.isolate-workstation"
role = "incident-responder"
from_level = "emergency"            # or "routine": see the two forms below
tell = "now"
checked_by = "hub exec gate"

[[restraint]]
id = "RST-BG-01"
what = "No delegate puts a machine back on the network"
library = "hub"
about_kind = "action"
change = "action.isolate-workstation:undo"
never = true
checked_by = "hub exec gate"
```

- **Two forms, one mechanism; the list chooses.** *Declared*: `from_level = "emergency"`. Nothing happens until a person files one `hub-level/1`
  saying `emergency`; from then the delegate acts without asking again, until a person files a lower level. *Standing*: `from_level` is the lowest
  word. The delegate may act at any time, on its own reading of "if needed". Those words are checked by nothing; what bounds a standing entry is that it
  names ONE action, E5f (described, approved, reversible, not destructive), the adapter's own allow-list of targets, and the brake.
- **What the delegate does.** `hub exec act CASE --action action.isolate-workstation --params FILE --reason "one line" --evidence ... --by model:NAME
  --as-role incident-responder --made-at TIME`. One call: request, decision under `ACT-BG-01`, gate, notice, adapter, record.
- **What is told, and when.** `tell = "now"`: a notice `before` is written (and sent, where a notifier is listed) before the adapter is called, so the
  owner is told even if the run dies; a notice `after` with the state follows the answer. A notice that cannot be delivered never holds the action
  back: the record says `not delivered` and the status page shows it first. `tell = "after"` writes no notice: the page lists it. A person's own go
  is not told.
- **The brake.** Under one entry, no more than `limits.unreviewed` executions may wait for a review (default 5). The next asks a person (E5h). It is
  the one bound on how far a wrong reading can go that the hub itself checks.
- **How a person reviews it afterwards.** Every execution that passed by an entry is owed a review, shown on the status page, `tell = "now"` first,
  each with the asker's reason and evidence, the entry, the level, the notices and the state. The review is a `phase-decision/1` by a `person:` about
  the execution (`about = {library = "hub", item = <exe id>, item_sha256 = <the record's hash>}`; `hub exec form CASE EXE` prints it): `accept` is
  "this was right", `reject` is "this should not have been done", with a reason. Only a person's review counts (`hub exec review`, the name of that
  check). A review waiting stops nothing but the brake. A `reject` changes no state by itself: the page then prints, under it, the restraint that would
  stop the entry, for the person to file. The decisions are in the case, so LEARN reads them like any other.
- **Taking it back.** An undo is another request with the word `<action>:undo`. No entry covers it unless it names that word; in the example a
  restraint says no delegate ever may. A person can always.
- **Taking the delegation away.** A level record that lowers the level (declared form); or a newer list without the entry, or with a restraint. Each is
  one file by a person, in force for the next request.

## 8. Dry run and replay

- **`--dry-run`** on `launch`, `act`, `run`, `stop` and `hub loop run --launch`: prints the request, the gate's verdict and reason, who may decide, the
  adapter and verb, every file that would be handed with its hash, and what would be told. It starts no process, not even `describe` (the adapter is
  then shown from the table alone, and E2 is `not checked in a dry run`), and writes nothing. A test proves both with an adapter that leaves a mark.
- **A rehearsal** is a real run against a stand-in: `examples/adapters/standin.py` (outside `hublib`; standard library; it touches only the folders it
  is handed) listed in a table, on a copy of the case. It is how the walk of this slice is made.
- **`hub exec replay CASE --out DIR`** calls NO adapter and takes no `--adapters`. An effect on a real system cannot be replayed; what can is every
  record the hub wrote. For each request, in the order of `made_at` then `id`, it makes again, into DIR, from the case alone: the request (from the
  brief or the loadout record its `inputs` name, by hash, and the `adapter` it holds); the gate's verdict at the execution's `made_at` (from the
  decisions, the list and the level record the execution names, by id and hash); the execution record (from those and the kept answer and output
  files; `exit`, `notes`, `problem`, `command` and each `delivery` are taken as recorded); the notices; the events. It compares bytes. Exit 0
  identical; 1 with each difference named (a kept answer changed, a decision that no longer passes, a list or a brief that is no longer what was
  hashed, a claim with no record, a record with no claim).
- `hub case replay` runs phase commands only, as today, and adds one line: `N execution(s) are not run again: hub exec replay checks their records`.

## 9. Where it plugs in

| Place | Change |
|---|---|
| `hub loop next` | changes nothing and starts nothing, as today. At a stop it adds, after the brief line, one of: `launch: nothing to launch: the doer is a person`; `launch: no launcher is listed for <shape>`; `launch: hub exec launch CASE --made-at TIME (<adapter>)`; `launched: <exe id> by <adapter> at <time>, not known to have ended`. Requests that wait are owed rows `what = "executions"`: `owed executions by the owner` stops the loop; `owed executions by <role> (may decide under <entry>), or the owner` does not, as for decisions |
| `hub loop step` | unchanged: it never launches |
| `hub loop run` | without `--launch` exactly as today, and a test proves no adapter is called. `--launch [--adapters FILE] [--by P --as-role R [--entry ID]]`: at the stop, where work is owed by a doer that is not a person and the step has no launch that has not ended, it writes the brief (if none), makes the launch request, asks the gate and, on `go`, starts the doer; then it STOPS, exit 0, and prints what it did. It never waits for a doer and never takes back. It uses the next time given for the brief and the launch together; with none left it stops and says so |
| `hub doer brief` | `hub-brief/1` gains `may_act`: for each action of the kit of the brief's role (at most 50), `{action, action_effect, reversible, gate, verdict, entry, level, tell}`: what the gate would answer the role now (`may run under <entry>`, or `asks a person: <why>`); `[]` with no kit. For a shape that is not `person` the page gains the section `## Acting on a real system`, after "What you may decide yourself": every action goes through `hub exec act`; the rows of `may_act`; the restraints; that a refusal or an `ask` is never counted against the doer. A person's page is unchanged |
| `hub doer back` | `--launch EXE` in place of DIR takes the launch's `back/` folder; `hub-back/1` then carries `launch` (the exe id; the key is absent otherwise). It writes no event and may be called more than once. Everything else is as today: nothing in the folder is run |
| `hub case status` | a section `executions`, after `handed out`, in this order: launches not known to have ended; requests that wait (the owner's first); `ran under delegation` (waiting for review first, `tell = "now"` before `after`, then reviewed, newest first, each with `told at once`, `not delivered` or `listed here`, and `review: waiting`, `accepted by <person>` or `rejected by <person>`); claims with no record. With nothing: one line, `executions: none` |
| `hub loop rules`, `hub decide rules` | `rules.CHECKS` gains `hub exec gate`, `hub exec run`, `hub exec replay`, `hub exec review`. `doer.shape` reads `checked by hub exec gate where the hub launches; by nothing where a person hands the brief over`. The loop's `automation_mode` and a step's `gate` read `checked by hub exec gate (launches only)` |
| `hub record check`, `hub describe`, the registry, `hub case index` | know the five records, the notice of an execution and the new kinds |
| `hub case add` | unchanged. A decision about a request or an execution is filed like any decision |

As printed (invented):

```
executions:
  launched  exe-4c1d0a9b22e7  goals-2 by agent-desk for goals-writer (single-agent), 2026-12-23T10:05:00Z, not known to have ended
  waiting   req-91be03c7d5a0  action action.block-account asked by model:helper as incident-responder: owed by the owner (the level in force, routine, is below emergency, the lowest level the entry ACT-BG-02 allows)
  ran under delegation:
    2026-12-23T11:40:00Z  exe-07aa5512c3f1  action.isolate-workstation  done  model:helper as incident-responder under ACT-BG-01 at level emergency  (told at once)  review: waiting
    2026-12-23T10:05:00Z  exe-4c1d0a9b22e7  launch agent-desk  started  model:conductor as loop-manager under ACT-07 at level routine  (listed here)  review: accepted by person:owner
```

## 10. Not in this slice

Anything that sets, raises or lowers a level (no indications-and-warning matrix). Lists of assets, and any check by the hub of an action's target.
Authenticated decisions are part 19 (`docs/part-19.md`): a person's go on a real adapter needs a proof; a model's or a persona's principal stays a stated claim. Any real adapter: no agent framework, no security product and no message
service is in this repository. Keeping a doer from acting outside `hub exec act` (the hub confines nothing). Talking to a doer while it works, beyond
its action requests and progress records. Splitting work between the members of a group. A scheduler, a daemon, a wait, a poll, a retry: the hub
does one thing per call and stops. Taking back by itself. Delivering a brief to a person. A digest of `tell = "after"`. Credentials. Running
anything a document, a loop file, a list or a handed-back folder names. Any change to part 17, to `records.counts`, or to a sibling. A screen.
Judging the work.

## 11. Build order

Each step is its own build with its own tests, and leaves the suite green. The stand-in adapters live under `tests/exec/` and leave a mark file when
called, so "nothing was started" is a thing a test can see.

| # | Build | Its tests must prove |
|---|---|---|
| 1 | `executor/records.py`: the five records and the notice of an execution (keys, problems, readers); the registry, `hub record check`, `hub describe` | every key required and no other; every text one printable line; a hostile value of each key is a problem, never a traceback (fuzz); the contract shapes test holds them; no clock is read |
| 2 | `executor/table.py` (pure) and `executor/adapters.py` (the one module that starts an adapter, through `runner.run_limited`); `hub exec adapters` | a table with any odd key, name or shape is exit 2; no other module of `hublib` can start a process (read from the code); an adapter that hangs, prints too much, prints nonsense, or answers with an unknown key is `not usable`, in one line; `pass_env` values are in no record |
| 3 | `executor/request.py` (pure): a launch request from a brief, an action request from arguments; `launch` and `act` with `--dry-run` only | same inputs, same bytes; every file of the brief is named with its hash; `params` beyond the caps or not one line are exit 2; a person step makes no request; in a dry run the mark file is absent and the case is byte for byte unchanged |
| 4 | `executor/gate.py` (pure): E1 to E7; `hub exec who`, `hub exec form` | one test per line of section 5, each with the exact reason: no list; a person; an entry at the level; below the level; `never`; `only_within`; `library = "*"`, no `about_kind`, no `change`; a level record not set by a person; an older list; a decision older than the level record; a time earlier than the list; a stale hash; a person's reject after a delegate's accept and the reverse; each word of E5e and E5f; two-person; E5g; `records.delegation` is called and not copied |
| 5 | an independent oracle of the gate, written from section 5 alone (`tests/exec/oracle.py`), and a seeded generator of cases | the gate and the oracle give the same verdict over the generated cases (`HUB_EXEC=N`); every leaf of a passing case changed one at a time never turns `ask` into `go` unnoticed |
| 6 | `hub exec act` and `hub exec run` for actions: the claim, the work folder, `do`, the kept answer, the outputs, `hub-exec/1` | `ask` files the request, starts nothing and exits 3; `go` calls the adapter once; a second run of the request is refused; a claim with no record is reported and never run again; a link, a large file and a hostile name in `out/` are set aside; an adapter whose `describe` changed after the request is refused; the same answer gives the same record bytes; no path of this machine is in any record |
| 7 | `hub exec launch`, `status --ask`, `stop`, the events; `hub doer back --launch` | a person step starts nothing; a launcher that does not declare the shape is refused; a swarm and a graph are ONE start with the group in `in/`; `status` without `--ask` calls nothing; `stop` needs no decision and records who asked; a launch is `not known to have ended` until an event says so; what is in `back/` is filed or refused exactly as `hub doer back DIR` would |
| 8 | telling and break-glass: the notices `before` and `after`, the notifier, the brake, the review; the status section; the lines of `hub loop next`; the owed rows; the rules pages; `may_act` and the brief's section | the walk of section 7 with the stand-in: at `routine` it asks; after a person's level record it goes; the notice `before` exists when the adapter is called (the stand-in looks); a notifier that fails does not hold the action back and is shown; the sixth unreviewed execution asks; a model's review counts for nothing; a person's reject is shown with the restraint to file; a newer list with the restraint makes the next request ask; a person's page of a brief is byte for byte as before |
| 9 | `hub exec replay`; the line of `hub case replay` | identical on the walk; each of these is named as a difference: a kept answer changed, a decision removed, the list changed, a brief file changed, a claim with no record; the mark file proves no adapter was called |
| 10 | `hub loop run --launch` | without the option no adapter is ever called (mark file) and every existing test of the runner passes unchanged; with it: phases, the brief, one launch, stop; with no list it stops at `owed executions by the owner`; with `automation_mode = "manual"` it asks whatever the list says; with no time left it stops and says so; it never waits |
| 11 | the example and the documents: `examples/adapters/standin.py`, an example table, a loop with `automation_mode = "semi"`, the shipped case made by running the code; README, `docs/running-a-loop.md` section 8, `docs/contract.md` appendix, `docs/testing.md` | the examples are byte for byte what the code makes; every command the README shows runs with the exit it says; `hublib` does not import the example adapter; no private data; no document calls a rule enforced that section 1 says is checked by nothing |

## 12. Questions for the owner

Each has the answer this design assumes. Saying otherwise changes the lines named.

1. **Closed by part 19** (`docs/part-19.md`): a real adapter is listed only with a verifier, a register of keys and a table, a register and a verifier the account running the hub cannot write; a person's go on it counts only with a proof that holds. Until then the question read: A person's go is a stated `by`, as everywhere in the family until part 19. Build on that? Recommended: yes for this build and the stand-in; list
   no real adapter in a table until either part 19 exists or the case's `records/decisions/` and the table are writable only by the owner's own
   account (outside the hub). The design already refuses a person's go as a flag (section 5).
2. **Break-glass: declared, standing, or both?** Recommended: build both (it is one mechanism); ship the example as *declared*; use *standing* only for
   single, reversible containment actions, after a rehearsal with the stand-in.
3. **May a delegate ever run an action that LOADOUT does not describe, has not approved, calls destructive, or does not call reversible?**
   Recommended: no (E5f). A person still may.
4. **A level record not set by a person is not read by the gate.** Recommended: yes, until something exists that may set a level.
5. **Only the newest list in the case is in force for executions.** Recommended: yes. (Revision 6 reads every list handed in for decisions about rows;
   making that the same is a later, separate change.)
6. **The target of a pre-authorized action is checked by the adapter alone.** Recommended: accept for this slice; one narrow action per adapter, with
   its own allow-list; a list of assets the hub checks is a later design.
7. **A notifier in this slice, and an action that runs even when the notice cannot be delivered?** Recommended: yes to both; `not delivered` is shown
   first on the page. Without a notifier "told at once" is only a file.
8. **The brake: at most 5 unreviewed executions under one entry, then ask a person.** Recommended: yes, the number in the hub's own table; say another
   number, or 0 for none.
9. **A rejected review changes no state by itself.** Recommended: yes; the page prints the restraint to file. The alternative (the entry asks until a
   newer list is filed) makes the hub act on a judgement, which it does nowhere else.
10. **`hub loop run --launch` launches and stops; it never takes back by itself.** Recommended: yes for this slice; taking back by itself is the next
    step toward a loop no person drives, and deserves its own design.
11. **The loop's `automation_mode` and a step's `gate` bind launches** (`manual`, the shipped loop's word, means a person at every launch).
    Recommended: yes: they are LOADOUT's stated cautions and nothing else reads them.
12. **The work folder is outside the case, under the store (`work/<case>/<exe>/`), and the hub never deletes one.** Recommended: yes; clearing them is a
    person's.

## Choices made while building

Where the spec was unclear, the reading closest to the rules of section 1 was taken. Steps 1 to 5 (records, adapters, requests, the gate, the oracle).

- The hash of a request (`sha256`) is over every key except `id` and `sha256`; `id` is `req-` and its first twelve digits, so it cannot be inside what it is made from.
- A request made in a dry run is provisional: `adapter.version` and `adapter.describe_sha256` are null, the form allows that, and the gate refuses to run one (E1).
- `gate.verdict(request, case, at, adapter, unreviewed)` stays pure by taking what `describe` answered as an argument (`adapter`); `None` means not asked, and E2 is then `not checked in a dry run`.
- `hub exec adapters` calls `describe` of each listed adapter once and exits 3 when one is not usable; with `--dry-run` it lists the table and calls nothing; with no table it says so and exits 0.
- `describe` runs in the folder of the table file; `pass_env` may not name `PATH`, `HOME`, `TZ`, `LC_ALL` or `PYTHONDONTWRITEBYTECODE`; a value of a variable `pass_env` names is replaced by `(hidden)` in what is shown of an adapter's standard error.
- The test that no other module starts a process allows `runner.py`, `conformance.py` (the kit, older than this slice) and `executor/adapters.py`; any other `hublib` module that imports `subprocess` or calls a starter fails it.
- Which adapter declares an action is known only by `describe`, so a dry run with several launchers (or several action adapters) and no `--adapter NAME` is exit 2; `hub exec act` takes `--adapter NAME`, which in a real run must also declare the action.
- Files of a brief folder are hashed by their bytes; the loadout record is hashed as the brief names it (the family's file hash), and `inputs` and `action.loadout` give the same hash.
- `action` of a request is read from a `loadout-kit/1` row: `label` is the row's `state`, `effect` its `action_effect`, `reversible` is true for `true`, false for `false` and null for anything else (`unknown`); a role record with no rows gives only `named`.
- `hub-exec/1` `outputs` is `{kept, set_aside}` (both lists, empty for a launch) and the members of `answer` are null where no answer was kept.
- `role_is` is worked out when the request is made, from the launch's request in `exec/requests/`; E5g does not rely on it: it compares the decision's `as_role` with the launch's `doer.role` or the refs of its group.
- A decision a person files is not asked E5d (time) or E5e to E5h, as E5a says; only two-person is, and an action whose kit gives no gate is unknown, so a person's go on it needs two people.
- `hub exec who` and `hub exec form` take `--made-at`; with none, "now" is the newest time any record the gate rests on holds (no clock is read). They read a request by id from `exec/requests/` or from a request file, because requests are filed only from step 6.
- A delegate's `reject` under an entry that allows `reject` passes E5 and the gate answers `rejected`.
- In a dry run a decision the caller states (`--by`, `--as-role`, `--entry`) is made in memory, with `origin = "delegated"` and a `reason` that says how its entry was found, judged by the gate and written nowhere.
- The gate's answer carries `rule` (which of E1 to E7 decided) and `notes`; for `ask` its reason is the newest delegate decision's failing reason, or `no decision about this request is filed`.
- `hub exec gate` is added to the checks `hub decide rules` knows now; `hub exec run`, `replay` and `review` come with their steps.
- The level record E4 rests on is the newest person-set one whatever its time: a request given a time earlier than it is refused.
- The independent oracle (`tests/exec/oracle.py`) covers a launch with no `group`, and the seeded comparison holds verdict, rule, entry, maker and the entries that may decide, not the words of the reasons.

Steps 6 to 11 (running, launching, telling, replay, `loop run --launch`, the example).

- A request that `launch`, `act` or `run` is asked about is filed in `exec/requests/` before the gate is asked and stays there when the answer is `ask`; the decision a caller states in the same call (`--by`, `--as-role`, `--entry`) is filed in `records/decisions/<id>.json` whatever the gate says of it. A refusal or a `rejected` writes no execution record (`hub-exec/1` holds `gate.verdict = go` only); the request stays filed.
- A real `launch` or `act` calls `describe` once to make the request (it names what `describe` said) and the run calls it again for E2. A table of several action adapters and no `--adapter NAME`: a real `act` asks each for its `describe` and takes the one that declares the action (none, or two: refused); a dry run still refuses it (exit 2). Several launchers and no `--adapter NAME` stay exit 2 everywhere.
- The work folder is `<store>/work/<case id>/<exe id>/` where the case is `<store>/cases/<id>/`; a case that does not live under `cases/` uses its own parent as the store. A work folder that exists, or a brief or loadout file that is no longer what the request hashed, refuses before the claim is made, so nothing is started and the request can be asked again.
- `state` is `not started` when the adapter could not be started at all, and `not known: the adapter may have run` for every other call that gave no usable answer. `hub exec run` and `act` exit 0 only when the answer says `ok: true` and a state of `done`, `running` or `finished`; a launch the adapter reports `running` is recorded as `started`.
- The notices are JSON files (`records/notices/ntc-<12>-before.json` and `-after.json`) and a decision the hub files for a caller is JSON (`records/decisions/<id>.json`): the readers of the family read both. The notifier is called with the path of the notice file in the case; it is the only call that gets one, and the path is never recorded.
- `status --ask` and `stop` call no `describe`: they use the launcher the launch's record names and the handle of its kept `start` answer; a launch with no handle is refused. Their answers are kept as `exec/answers/<exe id>.<verb>.<seq>.json` (an empty file where nothing was printed). `ended` is true when the state is `finished`, `failed` or `stopped`; a `stop` that gives any other state is `stop asked, not confirmed`.
- `hub exec status` without `--ask` prints the section `executions` of the status page for the case (or for one launch, with its events) and calls nothing. The review of an execution is a `phase-decision/1` about `{library: hub, item: <exe id>, item_sha256: <the record's hash>}`; only a person's counts, others are listed nowhere and lift no part of the brake.
- The owed rows and `hub loop next` read the brake as its default (5), because they are given no table; `hub exec` calls that are given a table use its number. `hub loop next` takes `--adapters` and reads no `describe`: with no launcher listed it says `no launcher is listed for <shape>`, else it names the launchers listed; the key `launch` is added to its JSON only where it has a line.
- `may_act` of a brief lists the actions of the kit of the brief's role (not their undo), judged as a model would be (`by = model:brief`) at the time the brief is made, and leaves out entries made for another role; `hub-brief/1` always carries the key (`[]` with no kit), and a brief written before it is still read. The page's section `Acting on a real system` is added for the shapes that are not `person`; a person's page is as before.
- `hub loop rules`: `doer.shape` and a step's `gate` are `checked by hub exec gate` with the words of section 9, and a loop file that holds `automation_mode` prints one more line for it.
- A replay judges every execution without the brake (reviews filed later would change it) and asks `store.ended` as it stood at the execution's time (`gate.verdict` takes `claims`, which a replay gives as none). `--dry-run` on `hub exec replay` compares and writes nothing, even in `--out`. `hub case replay` adds its line only where the case holds at least one execution record, and adds it when the replay of the case could not run (a refused `--out`, a version check) or found differences.
- A command word of a table that begins with `./` is read relative to the folder of the table file (so a table can be shipped in a repository); it is never recorded.
- `hub loop run --launch` stops with exit 0 whatever the launch came to (a refusal, an `ask`, a failed adapter): the lines say what happened. It has no `--adapter`: the only launcher listed is used, and it reuses a launch request of the step, made from the brief now newest, that still waits, instead of making another.

Part 19 (proof that a person decided; `docs/part-19.md`, its own "Choices made while building").

- An adapter of a table is real unless its entry says `stand_in = true`; a verifier (`[verify.NAME]`, at most one) and a notifier take no mark. `hub exec adapters` prints `real` or `stand-in` beside each launcher and action adapter, and for a table that lists a real adapter whether a verifier is listed, a register is found and the table, the register and the verifier's program cannot be written by this account.
- On a real adapter a person's accept counts only with a proof that holds; a `reject` still stops; every record of a stand-in and every record kept before part 19 is read as it was. `hub-exec/1` and `hub-exec-request/1` gain no key: an execution on a real adapter is known by its `exec/verified/<exe id>.json` (`hub-verify/1`).
- The gate reads a kept verification never: `hub exec run` asks the verifier before the gate at every run, and `hub exec replay` judges a run that has a `hub-verify/1` from the answers kept in it, calling nobody.

# Handing work to a doer, and taking it back

Date: 2026-12-09. Approved design (`docs/slice-2.md`, section 6, build 4, first step: hand-off only). This file is the
spec. **Nothing here launches, calls or runs a doer.** The hub writes what a doer needs, and checks what comes back.
Starting a person, an agent or a group on the work is done by whoever holds the brief. Launching from the hub is a
later build, behind the list of authorized actions.

## 1. Where a doer comes in

A loop step names its doer: `doer = {role, shape}`, shape one of `person`, `single-agent`, `curated-swarm`, `graph`.
A module makes the phase document; the doer does the work that document prepares and hands back records. So a doer
is needed at a stop: wherever a step's `needs_back` is owed (outcomes, issues, a scored ledger, decisions, answers
to orient findings).

## 2. `hub doer brief CASE [--step ID] --made-at TIME [--out DIR] [--json] [--dry-run]`

For the step where the loop stands (or the one named), writes a brief folder into the case,
`briefs/<step>_<time>/`, and a record of it, `hub-brief/1`. Same inputs, same bytes; no clock read.

The folder holds:

- `brief.md`: one page for the doer, in this order: what is asked (the step, its `ask` words, the role it is for);
  the document to work from (name, hash) and the items of it that are owed, each with its text; what to hand back
  for each (which record, which form file); what the doer may decide itself (each entry of the list of authorized
  actions that fits this role at the level in force, as `hub decide who` reads it; the restraints; with no list:
  "nothing: every decision is the owner's"); the rules that apply, each with what checks it, the ones checked by
  nothing marked advisory; the loadout for the role, if the case holds one (name, hash; else "no loadout was handed
  in for this role"); how to say progress and that a question is never counted against the doer; where to put what
  comes back.
- `forms/`: a blank form for every record owed, already filled with the item, its hash and the document (outcome,
  issue, decision, progress; the ledger form where the case holds one). A form the hub cannot make itself is named
  with the module command that prints it; the hub does not run it.
- `brief.json`: the same content as data (`hub-brief/1`), for a harness.
- `copies/`: the document to work from and the loadout record, byte for byte, so the folder can be handed over whole. Also copied, byte for byte, and
  named on the page under the document: the limits records the case holds (`inputs/limits*`: the prerequisites and limits the plan's items wait on) and
  each LEARN document of the case that names an item the brief owes (the reasons of a lesson). Every copy is hashed in `brief.json` `files` like the rest.
  A copy is read, not run: nothing here starts anything.

By shape:

- `person`: as above.
- `single-agent`: as above; `brief.json` is what a harness reads.
- `curated-swarm`, `graph`: as above, and the step's `doer` may carry `group = "<group id>"`, the id of a LOADOUT `group`
  record. The hub finds it among the case's loadout inputs (`inputs/loadout/`: a `loadout-record/1` of kind `group`, or a
  `loadout-group-kit/1`, the kit form preferred) and the part "The group" says its title, type, purpose and lead, then a
  line for each member: ref, count, why, and the member's kit summary where the kit form carries it, else "not yet in
  this loadout" where LOADOUT said so, else "no kit for this member was handed in". It says once that the group grants
  nothing. The record is copied into `copies/`. With no `doer.group`, or a group not among the inputs, the part says
  which in one line. `brief.json`
  carries `group` (see `hub-brief/1`). The hub does not split the work between members. The group hands back ONE set of
  records, each `by` whoever did it. Every text of a group record or kit is hostile data, one printable line.

`doer.role` and `doer.shape` stay honestly labelled: the role is a claim nothing checks until records come back; the
shape is checked by nothing.

## 3. `hub doer back CASE [--step ID] DIR --made-at TIME [--json] [--dry-run]`

Takes a folder of what came back and says, file by file, what it did with it:

- a record on a form: checked as `hub record check` does; it must be about an item the brief asked for, with the
  hash the brief gave; `filed` (as `hub case add` would file it), or `refused` with the reason;
- a decision: filed whatever it is; whether it counts is the rule of revision 6, and the page says which;
- a file on no form: never refused. It is kept in the case under `inputs/handed-back/<step>_<time>/` and listed as
  `handed in and not on a form`, for a person to place;
- an unreadable or oversized file: `set aside`, named, not kept.

Then: what is still owed for the step, and whether the loop can go on. Nothing in the folder is executed, imported
or followed; a file's name and every text in it are hostile data.

`hub-brief/1`: `id`, `case`, `step`, `role`, `shape`, `made_at`, `document {name, sha256}`, `owed` (each: kind, item,
item_sha256, form), `may_decide`, `restraints`, `rules`, `loadout`, `group` (`{id, found, title, type, purpose, lead, members[{ref, count, why, kit, summary}]}` or `null`), `files` (each with its hash).
`hub-back/1` (the record of a take-back): `id`, `case`, `step`, `brief`, `made_at`, `files` (each: name, sha256,
what was done, why), `still_owed`.

## 4. Adapters

`hublib/doers/` holds one small module for each shape. Each is a pure function from the brief's data to the files
it writes. The hub's core and its adapters import the standard library only, and a test says so. A harness (an
agent framework, a chat tool, a ticket queue) is an adapter that lives OUTSIDE this repository: it reads
`brief.json`, does the work however it does it, and writes a folder for `hub doer back`. That contract is this
file's sections 2 and 3 and nothing more.

## 5. In the loop and on the status page

`hub loop next`, at a stop, names the brief for the step if one was written and says how to write one if not.
`hub case status` gains `handed out`: each brief not yet answered in full, with its role, shape, what is still owed,
and the last take-back. `hub loop rules` shows `doer.role` as `checked by: hub doer back (a claim, compared with the
records' makers)` and `doer.shape` as checked by nothing.

With `--adapters FILE` (`hub doer brief`, `hub loop next`), an action on an adapter the table does not mark `stand_in` is judged in `may_act` and in the owed
`executions` rows as the gate judges it (docs/part-19.md, section 10): from the kept answers of the verifier only, and a go on it is `a person must sign`;
nothing is started or asked. A stand-in, or no table, reads as before.

## 6. Not in this build

Starting a doer. Talking to a doer while it works. Splitting work between the members of a group. Any agent
framework. Judging the work (EVAL's method and a scorer's job). Delivery of a brief to anyone.

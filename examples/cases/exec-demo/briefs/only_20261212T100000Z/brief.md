# Brief: only, for goals-writer (single-agent)

This page is for one agent. `brief.json` beside it holds the same content as data; the harness that reads it lives outside this hub.

## What is asked

Case `C-1`, step `only`: make the plan. This brief is for the role `goals-writer`, which is a claim: nothing checks it until records come back, and then each record's maker is set beside it.
Who this folder goes to is not the hub's to say.
The loop waits for: Every step of the plan has an outcome.

## The document to work from

The document is `copies/PLANS_20261211T090000Z.md` (data hash a0d473fe0890); it is a copy, byte for byte. What it says of each item is below, so you need not open it.

## What is owed

- `STEP-0001` (outcome, hash bbe3d70ba5a3): Do hunt:T1001.
  - Why: because
  - Detail: hunt:T1001
- `STEP-0002` (outcome, hash 17477e62858b): Do hunt:T1002.
  - Why: because
  - Detail: hunt:T1002
- `STEP-0003` (outcome, hash 171491e36442): Do hunt:T1003.
  - Why: because
  - Detail: hunt:T1003

## What to hand back

Fill the form for each item, one file per record, and leave the item and its hash as they are.
Besides the outcome you may add an issue (`forms/issue-*`) when something got in the way and a progress check (`forms/progress-*`) as often as you like.
A `result` is one of: done, done-differently, partly, not-done, not-applicable. `what` is one line and is required for done-differently and partly.
- `STEP-0001`: `forms/outcome-STEP-0001.toml`
- `STEP-0002`: `forms/outcome-STEP-0002.toml`
- `STEP-0003`: `forms/outcome-STEP-0003.toml`

## What you may decide yourself

nothing: every decision is the owner's.

## Acting on a real system

Every action on a real system goes through `hub exec act CASE --action ID --params FILE --reason TEXT --by YOU --as-role ROLE --made-at TIME`. The hub's gate judges it before anything is started, and what happened is recorded. Nothing else is yours to do to a real system.
No kit for your role names an action: every action asks a person.
A refusal or an ask is never counted against you: say so in a progress record and go on with what you may do.

## Rules that apply

- The plan is the one the owner approved.  [advisory: checked by nothing]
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
Whoever holds this brief gives the folder to `hub doer back CASE FOLDER --step only --made-at TIME`. A record about an item this brief did not ask for, or with another hash than the one given, is refused with the reason. A file that is on no form is kept and listed for a person to place.

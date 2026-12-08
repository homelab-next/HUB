# HUB: Human-agent Unified Broker: outline

Date: 2026-12-08. An outline, not a design. Nothing is built.

## 1. Purpose

HUB is the interface between every phase module and the rest of the ecosystem: the people, the agents, the
equipment, the case records and, in time, the systems that are acted on.

The phase modules are functions: documents in, one document out, for an operator or an agent to act on. They keep
nothing, call nothing and take no action. Something has to read a loop, call the phases in order, carry documents
from one to the next, keep the case, record who decided what, and do the acting. That is HUB.

| Word | The job |
|---|---|
| Human-agent | one interface for a person and for an agent: the same loop, the same documents, the same gates |
| Unified | one contract, one registry of modules, one shape of document, one place a decision is recorded |
| Broker | it stands between: it passes documents, asks, records and executes; it holds no knowledge of its own |

## 2. What it owns, and what it does not

It owns: the shared contract and the registry of modules; the code that writes, reads and checks a phase document;
running a loop; the case as a named set of documents; the record of decisions; and, later, the executor.

It does not own: any phase's knowledge (each library's); the loops and equipment themselves (LOADOUT holds them as
data; HUB reads them); the workbench and its screens (CASE, which sits on HUB); the owner's private settings (the
private overlay); the long-term home of cases where a case manager is the source of truth (HUB points at it).

## 3. The parts

| Part | What it does | Acts on a system? |
|---|---|---|
| Contract and registry | part 17 of the family contract; every module's token, package, command, records and ID shapes | no |
| Phase documents | make, read and check `phase-document/1` and the outcome, issue, proposal and decision records | no |
| Conformance kit | tests any library runs against its own `phase` output | no |
| Loop runner | reads a loop from LOADOUT, calls each phase, hands each the documents it needs, writes each output into the case | no |
| Case | a name and a folder of documents, never overwritten; or a pointer to a case manager that holds them | no |
| Decisions | one record of who decided what about which item, written here and read by every module | no |
| Executor | carries out a step a person or a gate has allowed: a query, a test, a change | YES: the only part of the family that does |

## 4. Staged build

- **Slice 1: the spine.** The contract, the registry, the phase-document code, an independent checker written from
  the contract alone, and the conformance kit. No loop is run and nothing is executed.
- **Slice 2: the loop runner and the case.** Read a loop, call the phases, keep the documents, replay a case and
  compare. Still nothing is executed.
- **Slice 3: decisions.** The one record every module reads in place of a typed name.
- **Slice 4: the executor.** Its own design first. Gates, effect labels, named environments, adapters held in the
  private overlay, and a run record that DETECT, ASSESS, HARDEN and DISSECT read.

## 5. Rules it keeps

- A phase is never asked to act, and HUB never puts knowledge into a phase's mouth.
- Nothing is executed without the gate its effect label calls for. Unknown effect is read as the most cautious.
- The same loop, inputs and times give the same documents. A case can be replayed and compared.
- A case sees only what it is handed. Nothing from another case reaches it unless a person hands it in.
- Public content is invented. Where things live, who holds a role, and how a pointer becomes a command are private.

## 6. Decisions made

- HUB is a repository of its own. CASE, the workbench, sits on it and is the owner's usual way to run loops.
- For now the shared pieces are held here and linked from the hub with LOADOUT. Later they may live in the private
  overlay or point at a case manager as the source of truth; slice 2 keeps that seam.
- Package `hublib`, command `hub`. Python standard library only. Apache-2.0.
- Strat2Task's token in the registry is `s2t`; `strat2task` is read as the same module.
- All orchestration runs out of HUB, whatever form it takes: a fixed script, an agent choosing the next step, or a person. The loop format and the gates treat the three alike.

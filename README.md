# HUB

HUB: Human-agent Unified Broker.

**Status: outline only.** Nothing is built yet.

HUB is the interface between every phase module and the rest of the ecosystem. The phases are functions: documents in, one document out, for an operator or an agent to act on. HUB reads a loop, calls the phases, carries documents between them, keeps the case, and records decisions. It holds the shared contract for phase documents (`docs/contract-17.md`).

The first slices take no action. An executor comes later, with its own design and gates.

Licence: Apache-2.0.

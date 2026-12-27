# ADR-019 — Scoped agent loop authority

Approved by Robert on 2026-12-26 at 6:08 PM Central. His reply “aproved” covered this decision (Approval 1) and the shared contract design (Approval 2) as merged in PR #96. Each live evaluation still requires separate owner authorization.

## Context

The fictional Collector, independent Reviewer and Manager need a bounded way to evaluate recorded cases with a live model. The existing passive reasoning envelope and the frozen provider pilot confer no such authority. Part A uses recorded responses only.

## Decision

Grant paid authority exclusively to the agent-loop broker for an explicitly authorized owner-local fictional evaluation. Robert approved the [grading standard](../agent-loop.md#owner-approved-grading-standard) on 2026-12-26 at 5:20 PM Central. Require merged Part B and separate owner authorization before the first call. This decision does not modify ADR-010, ADR-015, any frozen pilot prompt, dispatch budget or approval. ADR-015 retains zero paid authority. Provider Workers continue to reject capture references.

The broker runs outside the restricted Worker. It alone submits bounded, structured requests. No agent browses, executes tools, changes points or rules, grants approval or invokes another stage. The coordinator alone reserves attempts and dispatches evidence-fed Workers. Permit the original source and one supplied alternate only. No hidden retry. The Reviewer sees underlying evidence and the exact candidate. Its typed verdict never substitutes for human semantic review or ADR-017 release. Only the deterministic gate may accept an observation. Owner approval remains separate.

Before each paid transport, serialize admission in one process inside a SQLite transaction. Charge the fixed worst-case amount for declared maximum input and output tokens using private configured rates against the private owner-approved UTC calendar-month cap. Commit before transport. Preserve reservations across restarts and unknown outcomes. No refund, settlement or reconciliation. Refuse an absent bound or rate with COST_BOUND_UNAVAILABLE, unreadable or unwritable accounting with ACCOUNTING_UNAVAILABLE and an exhausted or insufficient cap with COST_CAP_REACHED. A dispatch count cannot substitute for this check.

Use only the existing owner-local credential source. Keep secrets out of Workers, prompts, ledgers, logs and errors. Pin the evidence, source and collection times, agent, model, instruction and policy versions, structured findings, review, reason, duration and reserved cost. Validate closed output shapes before use. Treat evidence as data. Retain original observations and disagreements.

Deterministic replay verifies and reuses accepted facts without transport and requires an equal fact hash. Label any new model evaluation separately, obtain separate authority and charge it before dispatch. Results may differ. Compare disposition and primary reason for every fictional case and repetition. Report comparison results and counts without raw evidence. The owner supplies the approved repetition count and any thresholds or tolerances. There are no defaults.

## Verification and limits

Require synthetic refusal before transport, restart persistence, UTC rollover, offline model refusal and regression of the existing governance boundaries. Keep continuous integration offline. A socket test guard supplies no production containment. A disabled or unavailable broker leaves deterministic replay available. This scope grants no production, real-data or general dispatch authority.

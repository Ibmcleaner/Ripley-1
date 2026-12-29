# Ripley One — Project State and Handoff

Sprint 2 — Real public data · ACTIVE · PARTIALLY VERIFIED. Six items closed and three OPEN. B-PRODUCTION NOT CLEARED.

Sprint 1 CLOSED by owner acceptance on 2026-12-28 at 3:30 PM Central. PR #100 merged on main at `ff7a3e92f88344131cb203fd4ff85a13e1e1a6d4`.
Owner: Robert Legorreta, Cyrus Forge Systems, LLC.

Read this file first in any new chat. It is the entry point, not the full record. Where this file and a detailed record disagree, the detailed record (ADR, pilot record, FI record) is correct and this file needs fixing.

## 1. Vision

Cyrus Forge Systems builds durable engines meant to stay useful for many years, not disposable AI apps that customers must rebuild. Revenue comes from continuing value, never from preventable failures.

- One engine, many uses. An engine must transfer to different customer needs.
- Human-in-the-loop is part of every Cyrus engine.
- The engine must not grade its own homework.
- Design for extension. Build the minimum necessary foundation. Prove the foundation. Then add capability in controlled layers.
- Build what we need. Earn complexity through evidence.
- This repository is also the owner's engineering portfolio. The real process is documented as it happens, including failures and limitations.

Owner direction, 2026-11-23 (ownership and commercial model): Ripley One and every Cyrus engine are proprietary Cyrus Forge Systems intellectual property. Current public visibility of this repository is temporary development, review and portfolio visibility, not the intended long-term commercial distribution model. The intended commercial model is that Cyrus Forge Systems retains ownership of its engines and may license engine use or capability to customers while Cyrus maintains and evolves the engine under the applicable commercial agreement. Licensing an engine does not inherently transfer ownership of Cyrus engine architecture, infrastructure, governance, construction methods or other proprietary Cyrus intellectual property. Commercial marketplace skills, if evaluated separately, are a different bounded product category and must not expose protected Cyrus engine internals. This direction is not authorization to change repository visibility, change licensing, commercialize Ripley One, publish a marketplace skill, contact a marketplace or begin a commercial workstream. Each of those requires a separate owner decision.

Priority order (Doctrine v1, section 1): Security and Core Integrity; Health and Customer Protection; Reliability and Service Continuity; Failure Intelligence and Safe Recovery; Evolution and Modernization; Performance and Efficiency; Customer Extensibility.

Evolution cannot violate security. Performance cannot violate correctness. Availability cannot justify corrupted evidence. Autonomy cannot overrule governance.

The governing standard is docs/architecture/cyrus-engineering-doctrine.md (Doctrine v1, accepted 2026-11-19). Adopting it is not evidence that Ripley implements it.

## 2. What we are building

Cyrus Ripley One (Ripley, R1) is a domain-agnostic engine. The Core handles tasks, workers, results, validation, review, evidence and approval. It contains no domain logic.

Core flow: Task -> Ripley -> Worker -> Result -> Validation -> Review/Correction -> Evidence -> Approval

- Today Ripley runs one task through one worker and records hash-verified evidence in an append-only ledger. The offline agent coordinator runs three separate evidence-fed tasks in sequence. There is no queue or additional provider. Branch protection requires the Linux test check on pull requests targeting main. The check is development tooling outside the runtime.
- The NFL is the first real domain. It was chosen because it is a hard, multi-pipeline problem. All NFL logic lives outside the Core.
- A small synthetic non-NFL domain exists to test the domain-agnostic claim.
- The first NFL task is a pregame player-availability brief, not game prediction.
- NFL Predictor V2+ is a future workload on Ripley. It is not the current build.
- The separate market-informed weekly NFL beta is not part of Ripley, is never cited as Ripley evidence, and is frozen and untouched by Ripley work.
- Future domains under consideration: inventory and demand, logistics, sales forecasting, business operations.

## 3. Agent and orchestration direction

This section is direction, not an accepted design.

- Ripley is intended to become an agentic orchestration platform. Domain workloads exercise the platform without redefining it.
- Orchestration and state are native to Ripley. No LangGraph, CrewAI, BeeAI, Microsoft Agent Framework or AutoGen in the control plane. Reopen only on evidence, and then only bounded inside a Worker. (Owner decision, 2026-11-17.)
- Agents are defined by responsibility before count. There is no fixed number of agents.
- Hard spending limits must not depend solely on an LLM agent.
- The first bounded design has owner authority for fictional evidence. ADR-019 limits paid evaluation to the broker and requires fresh owner authorization for each run.

The owner released Sprint 1 on 2026-12-26 after cleanup. See the [agent loop](agent-loop.md), [shared contract design](shared-evidence-contract.md) and [ADR-019](decisions/agent-loop-adr.md).

Owner direction, 2026-11-20 (record direction, defer implementation): the first future agent capability to evaluate is a bounded source-reader / extraction Worker: captured artifact -> proposed structured observations -> deterministic validation -> human or independent review. This is direction only. No agent has been implemented and no agent ADR has been accepted. Any agent implementation requires a future ADR and an owner decision. Capture, hashing, validation, budgets, state transitions and approval remain deterministic controls.

Owner direction, 2026-11-21: Track A is Ripley One as the native agentic orchestration platform. Track B is the NFL Predictor as a later workload running on Ripley One. Current work is Track A only. Agents are defined by responsibility before count. The first Track A phase is the Governed Source Interpretation Phase (section 6). Since then the Governed Reader Path Phase built one deterministic reader Worker (ADR-016), which uses no model. No agent, model-backed reader or model-produced proposal has been built or authorized.

2026-12-24 owner direction: the NFL workload is the product. The previous prohibition on model/LLM reading is superseded only by the owner ruling in section 6.

## 4. Roles

| Who | Role |
|---|---|
| Robert Legorreta | Product Owner and CEO. Sets priorities, makes owner decisions, accepts work, merges, and personally signs any live or paid authorization. |
| Copilot | Senior PM and Scrum Master. Chairs round tables, rules on scope, writes decision briefs, keeps the decision log. Does not implement or review code. |
| Claude | Architecture lead and principal independent reviewer. Writes assignments, reviews published commits, runs tests on Linux. The architecture and review chat session is read-only and does not push to the repository. A separate, owner-supervised local Claude Code /ship steward session may push in-scope correction commits to an existing pull request branch under the pilot rule in section 5. Does not approve or merge. |
| ChatGPT | Primary implementer and documentation maintainer. Builds on a branch, publishes its own branches and PRs. Does not merge. |

The owner relays every message between models. Models work from actual artifacts (files, diffs, test output), not summaries.

## 5. Workflow

Work runs in short Sprints. No story points, velocity targets or ceremony.

Each Sprint has: a Sprint Goal, a prioritized backlog, acceptance criteria, a Definition of Done, and assigned implementation and review responsibilities.

Normal sequence:
1. Owner sets the direction.
2. Claude proposes the architecture. ChatGPT gives an independent implementation view.
3. Copilot compares both and writes one decision brief.
4. Owner decides GO or NO-GO.
5. Claude writes the assignment as one copy block. Copilot makes a final scope check.
6. ChatGPT implements on a branch, opens a draft PR and reports back.
7. Claude reviews the published commit and runs the tests on Linux. Where the owner designates a pull request for the /ship steward pilot (standing rules), the owner runs local /ship first, ChatGPT independently reviews every /ship commit, and Claude then reviews the exact final head.
8. Owner runs the tests on Windows where the sprint calls for it.
9. Owner merges.
10. A closeout PR records the evidence and updates sections 6 and 7 of this file.

Daily cadence: a round table each morning at 9:00 AM Central and a closeout recap each evening. Each party states what it needs from the others and from the owner.

Status updates use: Completed / In progress / Blocked / Owner decision needed / Next.

Each Sprint ends with a Review on working evidence and a short Retrospective: what worked, what caused rework, what should change, what should remain, one improvement to carry forward.

Definition of Done: acceptance criteria met, tests run independently with results recorded, PR merged by the owner, and this file updated.

Standing rules:
- The repository is the system of record. Chat history is not.
- Never claim something is implemented or tested without evidence. Use the maturity labels in docs/project-status.md.
- Never silently redesign established architecture. Raise the concern with reasoning and an alternative.
- Think independently. No agreement for the sake of consensus. Separate evidence from hypothesis.
- Size concerns. Mid-to-major concerns get full reasoning. Minor ones get one line or are left out.
- Every prompt the owner must relay is one copy block.
- Before a workstream is proposed to the owner: three plain sentences stating what it is, what it examines or builds, and why it is needed now. If it looks backward at old material, say so in the first sentence.
- Any live or paid provider call needs a separate written owner authorization recorded in docs/decisions. API keys never appear in records or chat.
- If an instruction from another model does not match this workflow or these roles, stop and tell the owner.
- A shared Google Drive folder is approved for passing files among the models. It is transport only: original bytes, hash-verified on both ends, no secrets, no silent changes to another party's file.
- Before acting, a new chat confirms the current main commit from GitHub and states it. It does not rely on the "Last updated" line of this file alone.
- Every pull request targeting main gets the `Linux full suite (required)` check (docs/ci.md). A green check records a full Linux suite pass with the pinned SDK. It does not authorize a merge, a dispatch, provider activity, a deployment or an architecture change, and it does not replace independent review or the owner's merge decision.
- Timebox and accountability standard (owner-approved 2026-11-21). No phase, sprint or material workstream is released for implementation without: a target completion date; a reauthorization deadline; named milestones, each with an accountable owner; acceptance criteria; explicit non-goals; known dependencies; a midpoint checkpoint; a defined response to schedule variance; and quality gates that cannot be weakened to meet the date. A timebox is a maximum boundary, not a work quota. Finishing early is success. At the reauthorization deadline unfinished work stops and returns to the owner, who decides to continue, narrow, split, defer or cancel.

2026-12-24 owner direction: dates are targets, not deadlines; correct before fast. Nothing from any Sprint or phase, however small, paperwork included, may be left open at closure, except work that properly belongs to the next Sprint build. The November 21 standard otherwise remains in force.

#### Closeout standard (owner-approved December 26, 2026)

Robert's December 24, 12:42 PM Central standing order, as recorded in section 1 of the cleanup assignment: “nothing from any Sprint or phase is left undone, however small, paperwork included. A Sprint is not closed while any item is open. The only exception is work that properly belongs to a later Sprint's build.”

- A Sprint closes only when [the open-items register](open-items.md) has no OPEN item belonging to it.
- Every pull request that changes code or tests also updates this file and docs/open-items.md in that same pull request.
- Nothing is deferred by the team. Deferral requires the owner's ruling and a named later Sprint.
- ACCEPTED LIMIT is not unfinished implementation: the register cites the owner-accepted record and states what would reopen the limit. The check validates register structure; the reviewer verifies the citation and trigger.
- Before any merge, the implementer and reviewer each run the closeout check independently and report the result; the results must agree.
- A statement that nothing is left open is made only after that check, with the date and exact commit checked.

From the checkout root, run `python -B .github/scripts/closeout_check.py`. The fixed phrase list is in `.github/scripts/closeout_phrases.txt`. Historical status statements are preserved and followed by a dated `Status annotation (YYYY-MM-DD):` giving the actual disposition. Use the next nonblank line directly beneath the statement, or the same table row following a Markdown line break (`<br>`). The check is a documentation/register guard, not proof of closure or merge authorization; review remains necessary.

- At most two material architecture correction rounds. A material disagreement that remains after the second goes to the owner through Copilot.
- A newly discovered item enters an active sprint only if it is blocking now or a defect in current work. Anything else is deferred. Schedule pressure never authorizes weakening a test, bypassing review or a hard stop, relaxing evidence, widening agent authority or merging unverified work.
- One complete, self-contained, hash-verified artifact per major handoff. The chair confirms an artifact is complete before asking the owner to relay it. The owner is not asked to reconstruct or splice messages from the models.
- Independent review precedes owner merge (owner rule, 2026-11-23). A pull request requiring independent review must not be owner-merged until the independent-review verdict is present in the active owner handoff. If an owner merge occurs before that verdict, the variance must be explicitly recorded and independently reconciled before project advancement.
- Evidence keeps its source. Results are attributed to whoever established them: independently reproduced by the reviewer, reported by the owner, reported by the implementer, or shown on a hosted run page. Tests the reviewer runs are the independent evidence. Hosted log lines the reviewer could not see are implementer-reported and are never relabeled as independently observed.
- Claude Code /ship steward pilot (owner-approved 2026-11-24). Local Claude Code /ship is approved for a supervised PR-steward pilot on a Draft pull request that the owner designates. It is a workflow change only: it expands no architecture authority and no implementation scope, and it authorizes no approval and no merge. The former convention that Claude never pushes or repairs is narrowed only for this owner-authorized local steward role; Claude's architecture and review chat session remains read-only. ChatGPT remains the primary implementer. Before /ship runs: the implementation is already committed on the pull request branch, the Draft pull request exists, the working tree is clean, and the pre-Ship head SHA is recorded. Every commit created or pushed by /ship must be independently reviewed by ChatGPT before Claude's final exact-head verdict covers that head. /ship work stops and returns to the chaired process for any out-of-scope file, frozen-file change, weakened or removed test, or change to a schema, identity, persistence rule, governance rule or capability; a failing check is not permission to change whatever makes it pass. Robert retains final merge authority. Repository-wide Claude Ship automation, Claude Approvals, an approval-policy file, automatic approval and automatic merge are not authorized. On native Windows no continuing /ship watch is expected; the pilot records which components actually ran.
- /ship separation of duties (owner rule, controlling since 2026-11-24). A Claude Code session that executes /ship is the pull request steward. The steward session never supplies the final independent architecture-review verdict on that pull request, even when it produced zero commits. ChatGPT independently reviews every /ship-created or pushed commit and explicitly confirms zero commits when applicable. A separate Claude architecture and review session reviews the exact final head. Any later head change invalidates that verdict. Robert merges only after the correct verdict is in the owner handoff. An out-of-scope /ship commit stops the work: its SHA and diff are recorded, nothing is repaired or reverted automatically, and any cleanup needs an explicitly approved scope. Pilot #1 ran on PR #56; the owner decided to keep the pilot.
- From Sprint 2, run the self-check and one configured full Windows pass under [the revised gate](ci.md#windows-owner-gate-from-sprint-2). Both must pass. The PR #100 waiver was a one-time exception.
- Windows gate acceptance rule (owner decisions of 2026-11-24, in force since PR #57). With the pinned provider SDK installed, the CI runner is run in configured mode with the four owner-approved expected-skip identities listed in docs/ci.md. The gate is met only by exit status 0 and CI RESULT: PASSED (4 expected skips), with no missing, unexpected or duplicate skip. The approved set changes only by owner decision, never from what a run skipped. The Windows gate is owner evidence, not merge authority.

## 6. Current state and verification

### Sprint 2 release and first pull request

PR #100 merged at main `ff7a3e92f88344131cb203fd4ff85a13e1e1a6d4`. On December 28, 2026 at 3:55 PM Central Robert said “start 2”. At 4:27 PM he approved the backlog and bounded research rules with “yes they go in the backlog and 2 all approved”. At 5:48 PM he confirmed “i apprpved all three already” for the nightly public schedule copy limited to identity fields in the workload, P1–P3 grading and the bounded capture checks.

PR #101 merged at `dc761ab4b3671e40f6f01da76b429772c07379a6`. It established the [shorter Windows gate](ci.md#windows-owner-gate-from-sprint-2), the approved [backlog](open-items.md) and the Ripley 2 destination. The Windows waiver covered PR #100 alone.

### Sprint 2 implementation and verification

PR #102 merged at `be1937890d874173dd59c0d9ded194efd97c3fb4`. Its tree `e0cb7bc7728b22b4794e0fc4863734bb63d0aed0` matches the reviewed and Windows-tested head. Claude reproduced 869 tests on Linux with no failures, errors or skips. The closeout check on that merge returned 77 matches, 0 unannotated and 0 register errors.

On 2026-12-28 at 6:56 PM Central, Claude asked “if a run breaks down partway (for example, the model can't be reached), should it be graded FAIL?” Robert answered “yes”. P4 fails a run stopped early for any reason other than the owner’s time limit.

On 2026-12-28 at 7:03 PM Central, Robert replied “aproved” to Claude’s plain-language summary of the corrected ADR-020 text at head `81afabe5968da879247227863fd37c2626e3e91e`. See [ADR-020](decisions/agent-loop-public-data-adr.md). Approval authorizes no run. Each run requires Robert’s separate authorization naming the game.

### Sprint 2 closed items

The following closures rely on the merged implementation, the [offline test map](public-game.md#offline-evidence) and the attributed checks below. Claude’s saved-copy checks used simulated replies.

| Item | Evidence for closure |
|---|---|
| AG-07 | R20 verified separate stage releases on Ledger and SQLiteLedger. Claude confirmed one release per stage and no automated owner approvals. One decision is pending for each graded run. |
| PE-03 | Robert approved the workload-specific capture scope. R11–R15 verified cutoff, header, integrity, identity and atomic refusal. C4 verified that only listed members are read and duplicate listed names are refused. |
| PB-2-01 | R12–R15 and the membership tests verified pinned packages, ingestion through the existing capture store, Source Dataset membership and tamper refusal. Claude also prepared 48 games from saved copies. |
| PB-2-03 | R8–R10 verified revision history, return to an earlier value, first observation and absence without carry-forward. Claude’s five-copy probe recorded 36 changes. |
| PB-2-05 | Robert’s Windows checks passed on PR #101 head `059cee5` (831 tests) and PR #102 head `81afabe` (869 tests). Each used the self-check and one configured full pass with four expected skips and exit 0. |
| PB-2-06 | R16 verified deadline checks before send, retained reservations, discarded late replies, preserved completions and explicit unresolved items. P3 reports actual overrun seconds. There is no guaranteed maximum overrun. |

### Sprint 2 remaining evidence

Three [register](open-items.md) items are OPEN. PE-09A needs an authorized owner-local run on public evidence and a verified P1–P4 grade. PB-2-02 needs the live loop on those copies. PB-2-04 requires Robert to open the private view of the real result. Claude must review the run instructions before use. Robert must decide the graded result and separately accept the Sprint. No live run or Sprint acceptance is recorded here.

### Sprint 1 acceptance

At 3:28 PM Central on December 28, Claude asked Robert whether he accepted Sprint 1 for demonstrating one complete governed agent loop on fictional evidence offline and then live under the cost cap, and whether the closing PR could merge without an owner Windows run if Claude confirmed that only documents changed. Robert replied “yes to both” at 3:30 PM Central. The one-time waiver applied only to documents-only PR #100, now merged.

PARTIALLY VERIFIED. All Sprint 1 evidence was fictional. B-PRODUCTION NOT CLEARED. AG-07 closed in Sprint 2 after review of the public stage-release path. Sprint 1 approval behavior is unchanged.

PR #95 completed cleanup. Sprint 1 is PARTIALLY VERIFIED on fictional evidence. Part A adds recorded Collector, Reviewer and Manager decisions, a deterministic observation gate, bounded source attempts, ledger diagnostics and same-ledger replay. Core approvals stay pending. PR #96 merged on December 26 at 6:07 PM Central after the owner Windows gate passed on 85197ab (797 tests with four expected skips). At 6:08 PM Central Robert replied “aproved” to both ADR-019 and the shared contract design. This authorizes neither a migration nor a live call.

Part B adds the owner-local broker, reserve-only cost gate and grader. The [register](open-items.md) has zero Sprint 1 rows after closure of PE-08 (graded PASS) and AG-01 (owner acceptance). PB-1-02 closed by design approval. AG-06 is covered by the reviewed Part A measurement cases. Part B covers AG-02 through AG-05 through separation of authority and budget tests, PE-04A through pre-transport refusal, and PB-1-01 through stage and reservation diagnostics.

Robert approved the [grading standard](agent-loop.md#owner-approved-grading-standard) on 2026-12-26 at 5:20 PM Central. PR #97 merged after the Windows gate passed. PR #98 merged after the owner Windows gate passed on December 28. The first live evaluation verified request and reply handling but failed all five M1 repetitions. The other 17 cases matched every time. Robert chose to seek another source for a wrong-period report. PR #99 merged the [M1 correction](agent-loop.md#first-live-evaluation-and-wrong-period-ruling) permitting that request and preserving the original diagnostic.

The [second owner-local evaluation](agent-loop.md#second-live-evaluation-and-sprint-1-closure) on PR #99 main passed G1–G6 on 18 fictional cases repeated five times. The owner reported 90 grades, 100 comparisons, zero misses, zero inconsistencies and zero false acceptances. PR #100 merged the closeout. Each live evaluation needs separate authorization. One call could exceed its reservation before the usage check stops the run.

Completed:
- Phases 1 to 5 merged.
- Phase 6A (ADR-010) complete, PR #11.
- Phase 6B, 6C and 6D-prep accepted, mock transport only.
- Sprint 5 (output schema and provider error diagnostics) accepted, PR #27.
- FI-001 offline root-cause analysis merged, PR #29. Historical cause of the HTTP 400 is UNCONFIRMED.
- Cyrus Engineering Doctrine v1 adopted, PR #30.
- Sprint 6 (offline dispatch identity preflight) accepted, PR #31, closeout PR #32. Tests: Linux 185 run, 0 skips. Windows 185 run, 4 expected skips. Owner Windows preflight 12 of 12 matched.
- Handoff file and model role cards added, PR #33.
- Sprint 7 (offline capture receipt, ADR-011) accepted, PR #34. Tests: Linux 202 run, 0 skips. Windows 202 run, 4 expected skips. Focused capture tests 17 of 17.
- Sprint 7 closeout, PR #35.
- Sprint 8 (advisory CI on pull requests) accepted, PR #36. Independent reproduction: 202 run, 0 skips. Hosted runs 1 and 2 green. Sprint 8 is closed when its closeout PR is reviewed and merged by the owner.
- Sprint 8 closeout, PR #37.
- Sprint 9 (capture and CI runner corrections) accepted, PR #38. Tests: Linux 206 run, 0 skips. Windows 206 run, 4 expected skips. Focused capture tests 21 of 21. Seven mutation checks detected. Sprint 9 is closed when its closeout PR is reviewed and merged by the owner.
- Sprint 9 closeout, PR #39.
- Sprint 10 (Snapshot-to-capture linking, ADR-012) accepted, PR #40. Tests: Linux 231 run, 0 skips. Windows 231 run, 4 expected skips. Focused link tests 25 of 25. Fifteen mutation checks detected. Sprint 10 is closed when its closeout PR is reviewed and merged by the owner.
- Sprint 10 closeout, PR #41.
- Offline Infrastructure Phase Exit Record: docs/offline-infrastructure-phase-exit.md. The phase is accepted by the owner's merge of the pull request that adds that record. The record exists on main only if the owner merged it.
- Offline Infrastructure Phase accepted and closed by the owner's merge of PR #42 (main 4e278cb).
- Governed Source Interpretation Phase, Sprint 1 (proposal contract and grounding validator, ADR-013) accepted, PR #43. Tests: Linux 285 run, 0 skips. Windows 285 run, 4 expected skips. Focused grounding tests 54 of 54. Twenty-nine mutation checks detected. Sprint 1 is closed when its closeout PR is reviewed and merged by the owner.
- Governed Source Interpretation Phase, Sprint 1 closeout, PR #44.
- Governed Source Interpretation Phase, Sprint 2 (semantic review record and bounded reasoning envelope, ADR-014 and ADR-015) accepted, PR #45. Tests: Linux 351 run, 0 skips. Windows 351 run, 4 expected skips. Semantic review 33 of 33; reasoning envelope 33 of 33. Fifty-two mutation checks detected.
- Governed Source Interpretation Phase Exit Record: docs/governed-source-interpretation-phase-exit.md. Sprint 2 and the phase are closed by the owner's merge of the pull request that adds that record. The record exists on main only if the owner merged it.
- Governed Source Interpretation Phase accepted and closed by the owner's merge of PR #46 (main 1d8e44e).
- Governed Reader Path Phase, Sprint 1 (reader contract and deterministic isolated reader, ADR-016) accepted, PR #47. Tests: Linux 396 run, 0 skips. Windows 396 run, 4 expected skips. Focused reader tests 45 of 45. Forty-nine mutation checks detected. Sprint 1 is closed when its closeout PR is reviewed and merged by the owner.
- Governed Reader Path Phase, Sprint 1 closeout, PR #48 (main 0a520ab).
- Governed Reader Path Phase, Sprint 2 (reader semantic release and explicit owner approval, ADR-017) accepted, PR #49. Tests: Linux 428 run, 0 skips. Windows 428 run, 4 expected skips. Focused release tests 32 of 32. Fifty mutation checks detected on both ledgers.
- Governed Reader Path Phase Exit Record: docs/governed-reader-path-phase-exit.md. Sprint 2 and the phase are closed by the owner's merge of the pull request that adds that record. The record exists on main only if the owner merged it.
- Governed Reader Path Phase accepted and closed by the owner's merge of PR #50 (main b880fa4). PR #50 was merged before the planned independent review; Claude's post-merge reconciliation found no blocking defect.
- Governance correction of the phase exit record, PR #51 (main 5d7d592): records the PR #50 review order and the review-before-merge rule. Reviewed before merge. See docs/governed-reader-path-phase-exit.md, section 14.
- Project state synchronized after the reader phase closeout, PR #52 (main a7e1598). Documentation only.
- Phase Transition Hold released by the owner on 2026-11-24. The owner approved a two-layer data architecture (Layer 1 source dataset; Layer 2 interpreted dataset), directed that Layer 1 be proven first, and selected the Source Dataset Provenance Phase.
- Source Dataset Provenance Phase, Sprint 1 (immutable source membership, ADR-018) accepted, PR #53 (main 8a3c331). Tests: Linux 450 run, 0 skips. Windows 450 run, 4 expected skips (owner-reported). Focused source dataset tests 22 of 22. Thirty mutation checks detected on both ledgers under the owner-approved revised SM19; the original SM19 survived because of a mutation-specification defect, and the production code was not changed.
- Source Dataset Provenance Phase Exit Record: docs/source-dataset-provenance-phase-exit.md. Sprint 1 and the phase are closed by the owner's merge of the pull request that adds that record. The record exists on main only if the owner merged it.
- Source Dataset Provenance Phase accepted and closed by the owner's merge of PR #54 (main 3c73665). Reviewed before merge. The exit record's condition 7 row was written before that merge and reads as pending; the merge is the acceptance.
- Dataset-bound reader feasibility (planning only, 2026-11-24): the existing Source Dataset verification and the existing governed reader already compose. No new persistent record, no Core change and no new runtime code is required. No durable dataset-to-run binding exists or is required, and selection of a particular Source Dataset record is not a current requirement.
- Dataset-reader composition guard, PR #55 (main 42bee08): one new test file and one appended documentation section; no runtime change. Independently run by Claude on Linux: focused guard tests 12 run, 0 failures, 0 errors, 0 skips; full suite 462 run, 0 failures, 0 errors, 0 skips; seven guard sensitivity checks detected on both ledgers. Owner-reported Windows gate (Claude did not observe it): focused 12 run, 0 failures, 0 errors, 0 skips; full suite 462 run, 0 failures, 0 errors, 4 expected Phase 5 skips. Reviewed before merge.
- Evaluation Contract feasibility (planning only, 2026-11-24): chair verdict SATISFIED for the synthetic contract. No production evaluation engine, no new persistent evaluation record and no permanent guard pull request is justified. Ripley One was evaluator-only for that workstream; that is not permanent doctrine.
- Historical Order and Pre-Result Commitment feasibility (planning only, 2026-11-24): chair verdict SATISFIED. No global ordering infrastructure, no new record, no Core change and no storage change is justified. No external-witness implementation is authorized.
- Claude Code /ship supervised steward pilot approved by the owner (2026-11-24). See section 5, standing rules.
- Project state synchronized after PR #54 and PR #55, PR #56 (main 41ba4cb). Documentation only; one file. Claude Code /ship Pilot #1 ran on this pull request; the owner decided to keep the pilot. Process variance: the pull request was merged with the /ship steward session's review standing in for the verdict of the separate review session. Claude's reconciliation after the merge found the published file byte-identical to the assigned target, one commit and one file, and no blocking finding. The separation rule in section 5 was made controlling as a result.
- Reference workload selection (planning only, 2026-11-24): Reference Workload #1 is Release Gate Evidence, to be attempted with existing Ripley first. The Reference Workload #2 candidate is Inventory Receiving Exception Review; it is conditional on a real consumer and permitted evidence and is not to be built from the synthetic concept.

2026-12-24 owner direction: the non-sports demonstration is OFF; Ripley is not finished and the NFL example is the product.
- Forward-development necessity review (planning only, 2026-11-24): no platform implementation is justified without a real consumer. One development-tooling item with incident evidence was selected by the chair with owner GO: Windows Expected-Skip Gate Hardening.
- Windows Expected-Skip Gate Hardening, PR #57 (main 9402b5b): development tooling, not runtime capability. Two files changed: .github/scripts/ci_tests.py and docs/ci.md. The workflow file is byte-identical. The advisory runner accepts an opt-in set of exact expected-skip identities; default behavior is unchanged. Independently run by Claude on Linux on head e3bf6f2: nine Linux gates satisfied; full suite 462 run, 0 failures, 0 errors, 0 skips; default-mode output identical to the previous runner on the same tree; 22 of 22 mutation checks detected. Owner-reported Windows three-run gate (Claude did not observe it): plain unittest 462 run, 4 skips, exit 0; self-check passed, exit 0; default mode exit 1 with CI RESULT: FAILED (4 skipped); configured mode exit 0 with CI RESULT: PASSED (4 expected skips), the four approved identities, and no missing, unexpected or duplicate skip. Implementer-reported by ChatGPT (Claude did not observe it): hosted advisory check on the final head succeeded; zero /ship commits. Claude's verdict on the exact head, APPROVED FOR OWNER MERGE, was in the owner handoff before the merge. Implementer variance: the assignment named ChatGPT as implementer; the implementation was executed by local Claude Code under an owner-approved variance, and the separate Claude review session did not see that session's work. Commit metadata does not by itself establish which process authored the code.
- Release Gate Evidence proof, Reference Workload #1, completed 2026-11-25 on PR #57: PROOF COMPLETE - ACCEPTED. Success criteria 1 to 10 demonstrated; criterion 11 NOT DEMONSTRATED under owner ruling R1, because PR #57 was merged before the proof. Final task state approved; semantic review 10 of 10 acceptable; 6 of 6 reconstruction checks passed after reopen. No Ripley defect was found and no corrective implementation is justified. Nothing was built. See "Release Gate Evidence proof" below.

Status annotation (2026-12-24): owner disposition: criterion 11 was waived (“yes to both”, 2:14 PM Central); it remains not demonstrated and was not passed. Criteria 1 to 10 remain the demonstrated set.

Advisory CI at the November 24 baseline:
- One advisory Linux check runs on pull requests targeting main: pinned SDK verified, full suite in a disposable copy, red on any failure, error, skip, unexpected success or zero tests. It uses a read-only token and no secrets. It is not a merge gate; no branch protection is configured. It is not a network sandbox and does not run Windows.
- The connection guard accepts only the exact name localhost or a numeric loopback address, and covers the main test process only.
- Since PR #57 the runner also accepts an opt-in argument, --expected-skip, repeated once per exact unittest test identity. In that configured mode the run passes only when the tests that skipped are exactly the supplied identities and nothing failed, errored or unexpectedly succeeded; the result line then reads CI RESULT: PASSED (N expected skips). The hosted check does not use the argument and still fails on any skip. See docs/ci.md, "Windows expected-skip gate".

Capture capability (ADR-011, ADR-012):
- Ripley One now has a deterministic offline local-file capture capability. It can: accept a local file from an approved directory; preserve the exact bytes in a content-addressed store outside the repository; write a capture receipt to the ledger; record Ripley's UTC captured_at separately from declared source times; verify stored content as MATCHED, MISMATCHED or UNAVAILABLE.
- It does not: acquire anything over a network; use or contain agents; select sources on its own; parse content; involve any provider; do predictive modeling.
- Capture is sequential-only; concurrent capture is unsupported, untested and unclaimed. Byte-string source paths are refused before any read or store write. An object published at its final path is not removed by a later failure of that capture. Reuse of an existing object repeats the applicable durability sync before a receipt is written. There is no reservation or lock.
- A task run can declare the capture receipts it relies on (ADR-012). References are stored on the Snapshot outside inputs, as capture_id plus receipt_hash, in canonical order. Ripley verifies every reference before every worker attempt and records each verification separately; a failed verification blocks the task with no fallback. The task key is unchanged; a submission with the same active task key and different references is refused as capture_reference_conflict. Recovery keeps the original references, verifies before spending its authorization, and verifies again at each boundary. The Evidence record pins the receipts and the verification record. This proves the declared evidence was identified and verified at the execution boundary. It does not prove extraction correctness, source authenticity, truth of source declarations, or availability of the stored bytes at approval time. Provider workers refuse capture references.

Offline Infrastructure Phase exit gate (approved by the owner, 2026-11-20):
1. Core execution and evidence flow proven within bounded local and mock scope. SATISFIED.
2. Durable state and honest recovery proven. SATISFIED.
3. Worker isolation and bounded execution proven. SATISFIED.
4. Offline local-file capture and provenance foundation proven. SATISFIED.
5. A Task/Snapshot identifies the exact capture evidence it consumed and Ripley verifies that evidence. SATISFIED by Sprint 10 (ADR-012).
6. Advisory full-suite CI proven. SATISFIED.
7. A final repository phase-exit record states the evidence, limitations and deferred work, and the owner accepts the phase by merging it. SATISFIED BY THE OWNER'S MERGE of docs/offline-infrastructure-phase-exit.md.
The Offline Infrastructure Phase was accepted and closed by the owner's merge of PR #42 on 2026-11-20. Acceptance is not production readiness, provider readiness or modeling readiness. The record is docs/offline-infrastructure-phase-exit.md.

Governed Source Interpretation Phase (Track A) exit gate (approved by the owner):
1. Proposal contract established. SATISFIED (ADR-013).
2. Exact-byte grounding proven. SATISFIED (Sprint 1).
3. Hostile and malformed inputs proven safe within the approved deterministic scope. SATISFIED (Sprint 1).
4. Independent semantic-review boundary implemented and proven. SATISFIED (Sprint 2, ADR-014).
5. Cost and execution envelope proven offline for the first reasoning-capable profile. SATISFIED (Sprint 2, ADR-015).
6. Phase closeout accepted by owner merge. SATISFIED BY THE OWNER'S MERGE of docs/governed-source-interpretation-phase-exit.md.
Sprint 2 and the Governed Source Interpretation Phase are formally closed by the owner's merge of the phase-exit record. Acceptance is not production readiness, provider readiness or modeling readiness. The phase ran offline on UTF-8 plain text with a human semantic reviewer and no model. Sprint numbering had restarted at Sprint 1 for the phase; it ended after two sprints. No Sprint 3 exists. The phase was accepted and closed by the owner's merge of PR #46 on 2026-11-23. The next phase, the Governed Reader Path Phase, was chosen by the owner on 2026-11-23 and is described below.

Grounding capability (ADR-013):
- Ripley One can take a hand-written proposal about captured text and decide, observation by observation, whether each cited quote exists at the cited bytes. A proposal is untrusted data. It binds to one Snapshot and may cite only the capture references already on that Snapshot; it cannot add evidence.
- Capture evidence is verified all-or-nothing. The stored object is read once, checked against the receipt's size and SHA-256, and citations are evaluated against those same bytes. Offsets are zero-based byte offsets, start inclusive and end exclusive. A match is exact UTF-8 byte equality: case, whitespace, line endings, Unicode form and byte-order marks are not normalized. A citation that splits a multi-byte character fails.
- A verdict is recorded for every observation. Declared uncertainty stays declared. A field with more than one observation is listed, not resolved. The content of a rejected proposal is not stored. The review package is derived from the ledger, is deterministic and writes nothing.
- Mechanically grounded is not semantically reviewed or accepted. Grounding does not establish that an interpretation is correct, that a source is authentic or truthful, or that anything is approved.
- It does not: include a model-produced proposal; record a semantic-review decision; check a value against its quote; run inside the existing Core task path (Core calls it only on the reader path, ADR-016); use a provider, network, tool or agent; handle file types other than UTF-8 plain text; authenticate a reviewer's identity.

Semantic review capability (ADR-014):
- A human can record a semantic judgment about one grounding validation, bound to it by id and hash. Each eligible observation receives exactly one decision: acceptable, rejected or needs_clarification. The decision carries the observation's declared status and grounding verdict.
- The producer identity is read from the proposal. The reviewer kind is human. A reviewer label equal to the producer label, without regard to case, is refused. One fixed, hash-pinned set of criteria applies and cannot be replaced by the producer or the reviewer.
- A validation is reviewed once; a review is never edited or superseded. A refused review stores none of the supplied decisions.
- A review changes no earlier record and creates no authority. acceptable is not approval.
- It does not: authenticate anyone; detect one person using two labels; allow revision; provide a reviewer interface; run inside the Core Task and Worker flow.

Reasoning envelope (ADR-015):
- A two-step ledger gate for one reasoning attempt. By itself it executes nothing. Since ADR-016, Core opens and closes it around each reader attempt. Nothing else uses it.
- Fixed limits: 1 attempt per operation; 0 automatic retries; input at most 262,144 bytes; output at most 65,536 bytes; deadline 120 seconds; budget at most 500,000 micro-dollars. Actual paid authority is 0. No caller can pass a limit; each attempt pins the envelope hash and a copy of the limits.
- A second attempt is refused. A failed, uncertain or never-closed attempt stays consumed, and consumption survives restart. Oversized output, a cost above the limit and a late close are recorded as violations.
- It does not: call a model, provider, network, tool or Worker; terminate or cancel anything; authorize spending; measure the sizes or costs a host declares; have any field for children, fan-out, delegation, tools, provider or model. ADR-010 dispatch governance is separate and unchanged.

Governed Reader Path Phase (Track A) exit gate (approved by the owner, 2026-11-23):
1. Reader contract accepted. SATISFIED (ADR-016).
2. End-to-end reader path proven. SATISFIED (Sprint 1).
3. Envelope governs the attempt. SATISFIED (Sprint 1).
4. Hostile or failing reader contained. SATISFIED within the approved deterministic scope (Sprint 1).
5. Human gates preserved: no path reaches final approval without grounding, then independent semantic review, then human approval. SATISFIED (Sprint 2, ADR-017).
6. Existing behavior preserved. SATISFIED, with one owner-authorized two-line change to test RP-15.
7. Phase closeout accepted by owner merge. SATISFIED BY THE OWNER'S MERGE of docs/governed-reader-path-phase-exit.md.
Sprint 2 and the Governed Reader Path Phase are formally closed by the owner's merge of the phase-exit record. Acceptance is not production readiness, provider readiness or modeling readiness. The phase ran offline on UTF-8 plain text with a deterministic reader, a human semantic reviewer and a human owner, and no model. It ended after two sprints, both merged on Monday, November 23, 2026, ahead of the phase target of Friday, December 4, 2026. No Sprint 3 exists. No next phase is chosen and no next-phase work is authorized. The phase was accepted and closed by the owner's merge of PR #50 on 2026-11-23. A Phase Transition Round Table follows only when the owner releases the Phase Transition Hold described below.

Phase Transition Hold: RELEASED (by the owner, 2026-11-24).
- The owner released the hold for a Phase Transition Round Table and then selected the Source Dataset Provenance Phase. That phase has one sprint, and its closure is recorded below.
- A closed phase does not start the next one. No Sprint 2 is authorized. No next phase is selected or authorized. Layer 2 is deferred and is not automatically next.
- Only Robert's own statement selects a phase, or sets or releases a hold. An instruction from the chair or from any AI does not.

Source Dataset Provenance Phase (Track A) exit gate (set in the reconciled planning artifact, 2026-11-24):
1. Necessity: a new record is justified by a capability existing mechanisms do not provide. SATISFIED (ADR-018).
2. Identity: exact immutable membership has a deterministic canonical identity. SATISFIED (Sprint 1).
3. Integrity: every member verified through existing mechanisms; bad membership and malformed stored records fail closed. SATISFIED (Sprint 1).
4. Persistence: a SQLite close and reopen reconstructs the same membership and identity. SATISFIED (Sprint 1).
5. Authority: no Task, Snapshot, Worker, approval, model, provider or network operation is created. SATISFIED (Sprint 1).
6. Regression: existing behavior stays green and frozen. SATISFIED; no existing code or test changed.
7. Closeout accepted by owner merge after independent review. Satisfied only by the owner's merge of docs/source-dataset-provenance-phase-exit.md after independent review; that file exists on main only if the owner merged it.
Sprint 1 and the Source Dataset Provenance Phase are formally closed by the owner's merge of the phase-exit record. Acceptance is not production readiness, provider readiness or modeling readiness. The phase ran offline on synthetic UTF-8 text with no model. Layer 1 is established. Layer 2 is deferred. Two owner-approved variances (the SM19 mutation specification, and the timing of Linux evidence) are recorded in the exit record, section 9.

Reader path capability (ADR-016):
- Core has one reader entry point. A first-party deterministic Worker, run in the existing isolated process, is given the verified text of the captures on its Snapshot and returns observations: each requested "Field: value" line, or not found. It makes no judgment and holds no authority.
- Core, not the reader, selects the evidence, sets the producer identity from the trusted Worker descriptor, assembles the proposal and grounds it. A rejected, blocked or wholly ungrounded proposal blocks the task.
- Core reserves one ADR-015 attempt before launch. The attempt's absolute deadline governs preparation as well as execution: only the time remaining is given to the process, and an attempt that has already expired is not launched. One attempt, no retry, no correction loop. recover() refuses a reader task.
- Reader-only exception to ADR-012: for a reader task alone, the capture references are part of the inputs, the packet and the task key. Every other task and every provider packet is unchanged. ADR-012 itself is not amended.
- A grounded reader task is bound by a sixteen-key record that pins six linked records by id and hash, and stops in awaiting_semantic_review, which survives restart. Its only exits are the two defined by ADR-017. A read-only chain check reports any of 20 break reasons.
- It does not: use a model, provider, network, tool, child or agent; continue after an interruption; bound what a process writes before it is measured; contain hostile code; read anything other than UTF-8 plain text. A person may resubmit a blocked reader task as a new task with its own attempt; this must be decided again before any reader that costs money.

Reader release and owner approval (ADR-017):
- A person releases a reader task by naming its binding and its one ADR-014 semantic review, each by id and hash. Core verifies both, the chain and their exact relationship; any failure is a recorded refusal, one of twenty reasons, that leaves the task state unchanged. Release creates no owner verdict.
- Core derives the approval scope: included, uncertain, not-found and excluded observation ids. The caller cannot choose them. An observation that was not grounded is excluded and never approved. Declared uncertainty reaches the final approval record unchanged.
- All decisions acceptable: one release record, one pending approval with the status pending_reader_owner_approval, then the state pending_owner_approval. Any rejected or needs_clarification decision: one release record and the state blocked. A rejected semantic review is not an owner rejection.
- The owner decides through a separate entry point, decide_reader_approval, with the owner label, an explicit approved or rejected, and a reason. Core derives every release fact again before writing a judgment. The existing decide_approval is unchanged and refuses reader pending approvals; the reader entry point refuses existing-style ones.
- A repeated or interrupted release or decision writes no second release record, pending approval or judgment. An opposite decision is refused.
- Approval means the owner accepts the exact reviewed eligible observation set as an acceptable reading of the captured evidence. It authorizes no downstream action.
- It does not: authenticate any label; provide a clarification or revision path; give an approved reading any consumer; launch a reader, reserve an attempt or reread captured bytes.

Source dataset, Layer 1 (ADR-018):
- Ripley One can record an exact membership of capture receipts as one immutable ledger record, source_dataset, independently of any Task. The record has three data keys: contract_version, membership_sha256 and members. Members are 1 to 16 capture references in the ADR-012 shape, in ascending capture_id order.
- membership_sha256 is the dataset identity. Identical membership always gives the same value. The ledger record id is not the dataset identity. Two captures of byte-identical files are different members.
- Creation verifies every member, all-or-nothing, and on a repeat returns the existing record without writing. Verification is read-only and rebuilds its answer from ledger records and stored bytes.
- A verified Source Dataset is an integrity result, not a trust, quality, approval, interpretation, availability-time, consent, or fitness-for-use result.
- It does not: have any consumer (no Task accepts a source dataset); carry a name, a time, lineage or retraction; make an "as of T" claim; guarantee uniqueness under concurrent writers; resolve ambiguity automatically (any second record claiming the same membership hash needs manual inspection); allow more than 16 members; use a model, provider, network, tool or agent; touch Layer 2. See docs/source-datasets.md.

Status annotation (2026-12-26): The original dataset phase had no consumer. Robert approved the agent loop as the first Source Dataset consumer on 2026-12-26 at 5:37 PM Central (“yes to both”, Question 1, AL-14). Offline agent tasks now bind dataset IDs and hashes in their inputs alongside explicit capture references. Dataset verification still establishes membership only.
- A caller can run the existing governed reader over a source dataset's members with existing operations: verify the dataset, then pass its members as capture references. The run's Snapshot then carries the same references, from which the same membership identity can be recomputed. Nothing persisted names a source dataset on a run; a dataset created after a run matches it equally well; equal evidence is not proof of selection, timing or permission. Pinned by tests/test_dataset_reader_composition.py. See docs/source-datasets.md.

Evaluation evidence model (feasibility findings of 2026-11-24; nothing is implemented):
- Evaluation Contract. Before any result is looked at, these are fixed: the case, the target, the outcome and label rule, the population, the partition, the information policy, the baseline, the metric and the acceptance rule. An outcome is what happened under the target's resolution rule; a label is the governed value assigned under a labeling rule and is not inherently the outcome; an approved interpretation is not automatically ground truth.
- Three trust levels, none implying another: declaration consistency; independent evidence verification; historically authenticated evidence. Validating a contract shows declaration consistency only. It does not show that declarations are true, that information was really available, that access history is complete, that criteria were fixed before results, or that a label is correct.
- A hash establishes content identity. It does not establish when an artifact existed, when criteria became effective, who authorized them, or whether they preceded results.
- Three boundaries, none implying the next. Boundary 1, content commitment: available through existing hashing. Boundary 2, durable Ripley admission precedence: not generally established by current generic ledger behavior. Boundary 3, external prospective validity: not establishable by Ripley alone.
- A verified hash citation establishes commitment to referenced content identity. It does not independently establish possession of the referenced content, prior durable admission into Ripley, authorization, referential completeness, continued existence, trusted time or external availability. A record citing a hash can be admitted before the record it cites, and a cited record can later be absent.
- The ledger's wall-clock time, record id and SQLite sequence are not covered by the record content hash. A trustworthy internal clock is not required for a relative before-and-after claim. A later record that cites both a prediction and an outcome does not show which came first.
- Completeness is not needed to show that one prediction preceded one outcome. It is needed for population-level performance, coverage, aggregate evaluation and any claim of no selective reporting. No completeness mechanism exists or is authorized.
- Evidence standard by audience: internal development claims may rely on a trusted Ripley process with stated limits; customer-facing evaluation claims need durable internal evidence and completeness appropriate to the claim; skeptical external-auditor or real prospective claims need independent external evidence. An adequate future attestation must be outside the control of anyone who benefits from the prediction, bind the prediction's exact content identity to evidence verifiably earlier than the outcome-visibility boundary, and be checkable later without trusting Ripley or its operator. No mechanism is chosen.
- The three feasibility artifacts are held outside the repository; this file records their durable conclusions and identities only: ripley-dataset-bound-reader-feasibility.md (SHA-256 65ce3040da305405e9237105e57cd42ccd338ed48019679c19a4d5cb899e652f); ripley-evaluation-contract-feasibility-r1.md (SHA-256 6e8d299dd25c9281ae5ba511de16223824773ebde162396e5d9c00725b938178); ripley-historical-order-feasibility-r2.md (SHA-256 a4660610fb73757d8b0eaa100e8255ef116309759aa4123cbb1335b515d351a0).

Release Gate Evidence proof (Reference Workload #1; completed 2026-11-25; nothing was built):
- What was done. Robert's existing Windows Run 3 output for PR #57 (head e3bf6f2), produced before the merge, was captured unchanged; placed in a one-member Source Dataset; read by the existing governed reader for four owner-approved fields (CI SUMMARY, CI RESULT, SKIPPED, EXPECTED SKIP); grounded; semantically reviewed by a separate Claude review session under the label Claude.Review.Session; released; approved by the owner; and reconstructed after the ledger was reopened. Ripley ran from a separate clean checkout of accepted main 9402b5b, not from the checkout that produced the evidence. Ripley ran no test and decided nothing about the merge.
- Result. Ten observations, all grounded and all judged acceptable. Final task state approved. After reopen: reader chain verified, Source Dataset verified, capture MATCHED, Snapshot references equal to the dataset members, and the receipt SHA-256 equal to the evidence file hash. Twenty-one ledger records, as predicted by the plan, and no refusal record.
- Demonstrated: with no change to Ripley One, on Windows, on real evidence, the existing path takes a file from capture to an owner-approved reading that still traces to the same bytes after a restart.
- Not demonstrated: success criterion 11, that the governed reading informs a merge decision, because the pull request was already merged (owner ruling R1; not waived). The reading told the owner nothing he had not already read; what was shown is custody and traceability. The proof does not show that the test runner was right or that PR #57 is correct.

Status annotation (2026-12-24): owner disposition: criterion 11 was waived (“yes to both”, 2:14 PM Central); it remains not demonstrated and was not passed. Criteria 1 to 10 remain the demonstrated set.
- Finding, operator usability gap. The proof needed an engineering-written call-sequence script of about 585 lines and guidance at each stage. An owner cannot run the reader path from file to approval with existing interfaces alone. No interface is justified yet, because repeated use has not been established.
- Finding, provenance limit. Ripley records which file was read. Who produced the file and which commit the tests ran against are declared by the owner in the capture receipt and are not verified by Ripley.
- Finding, identities. The reviewer and owner identities are labels, not authenticated identities.
- Finding, operating conditions. Ripley must be started from the root of the checkout, or the isolated reader process cannot load and the task blocks with a host failure. The isolated reader process writes Python cache folders into the checkout, and the repository has no ignore file, so the checkout then shows as modified. Neither is an engine defect; both are documentation items.

Status annotation (2026-12-26): cleanup: minimal Python cache ignore added and checkout-root requirement documented in operating notes; no engine change for these items.
- Finding, process. Relaying two small files from the owner to the reviewer took four attempts. This is a relay finding, not an engine finding.
- Evidence sources. Hashed and checked by Claude: the evidence file, the review package, the proof report and the call-sequence script. Owner-reported: that each stage ran on Windows as printed. Claude did not see the ledger file.
- The proof folder, C:\RipleyProof on the owner's computer, holds the only copy of the proof ledger and store. It is owner-side evidence and is not repository content. This file records identities only: ripley-release-gate-evidence-proof-plan-r1.md (SHA-256 7ac6857c41daf7c7a5451b90d2ddc28d8886087d8f95d81c5636ca696250f181); ripley_release_gate_proof_pr57.py (SHA-256 38e8e29960d664cad03ae890c14192e7d3a4b68cb03919d7b8d4123fbfe05c3c); gate-PR57-e3bf6f2-run3.txt (2,118 bytes; SHA-256 8982870ffb84c3c4ef3d204fc734da09e940daaf2d4f954cd7acdd1fb414c46a); review-package.json (SHA-256 5a99d9c78c3008fb1b12dcfd578b1e89b22efb7518edf4c24619e3c45fc71f29); review-decisions.json (SHA-256 10065e2849f664d68f013dfc17aab2daf7d639d8ae8a8ca4b572e90fb7423590); proof-report.txt (SHA-256 6c8c60dd2ff848ca0135b887dcafd3fab8e244153487158e52f6787137de62f7).

Reviewed code baseline:
Main at synchronization baseline is 293c0464623b854d2fe8a3b27aab34c400d0a071 (merge of PR #63). The tree of 9402b5ba8e09f1b90491ade293a64018d6fe33d0 (merge of PR #57) is identical to commit e3bf6f2, which Claude reviewed. The reviewed runtime code is unchanged since 8a3c331 (merge of PR #53): PR #54 and PR #56 changed documentation only, PR #55 added one test file and one documentation section, and PR #57 changed the advisory runner and docs/ci.md. PR #58, PR #59, PR #60, PR #61, PR #62 and PR #63 changed documentation only. The suite is 462 tests. The advisory runner was changed and reviewed in PR #57: 15,581 bytes, SHA-256 23f1457f...5436. The workflow is unchanged since PR #38: SHA-256 68b451b8...c239. At that reviewed baseline the provider path had only mock acceptance evidence. Dispatch #3 later observed live acceptance and validation once on 2026-11-27 (see below). None of these statements authorizes a dispatch.

Blocked:
- Live dispatch #3 completed on 2026-11-27 under the re-dated owner authorization; the November 26 window expired unused. The authorization is consumed; no second invocation, retry or fourth dispatch is authorized. The frozen request returned a result once, with validation passed against the existing rules; the task was subsequently APPROVED through the governed owner route. Owner reason: "The extraction matches the packet and the diagnostic purpose was met." Robert stated "ACCEPT STAGE 6D" and "ROWS 1–15: TRUE". ADR-010 revision 12 is merged and controlling; the documentary field-level grade was explicitly accepted by the owner on 2026-11-27, not a native ledger grade. See docs/pilot/6e-pilot-report.md. See docs/pilot/6d-dispatch-03.md. Evidence is owner-reported Windows execution and read-only inspection; the documentation author did not inspect the raw ledger or model answer.
- Three authorized live dispatches have been used (#1 auth_rejected, since remediated; #2 HTTP 400; #3 completed). Historical raw ledgers #1/#2 are UNLOCATED, not proven destroyed. The pilot folder was absent and recreated empty with owner/Chair approval on 2026-11-26; cause unknown. Dispatch #3 original and preserved copy have identical owner-reported SHA-256; paths and hash are in its evidence record.
- Stage 6D is owner accepted; Stage 6E ACCEPTED BY OWNER and Phase 6 CLOSED AND MERGED on 2026-11-27 (PR #63); final repository acceptance is complete. Foundation Exit RELEASED BY OWNER. Owner decisions (2026-11-27): "I explicitly accept the documentary field-level grade of ROWS 1–15: TRUE." "I accept Stage 6E." "I close Phase 6." "I release Foundation Exit." Foundation Exit release itself authorized no NFL Worker implementation, Milestone 2B, agent implementation or provider activity.
- The cause of the HTTP 400 (FI-001) remains inferred, not directly confirmed. The historical schema defect is proven against the provider's documented rules; its repair is verified offline and live recovery observed once. The available FI-001 evidence does not establish a context, memory or retrieval cause. FI-001 alone is not a reason to add retrieval, vector storage or caching. FI-001 is separate from the Source Dataset Provenance Phase.

Foundation certification (2026-11-27):
- Copilot — COMPLETE
- Claude — COMPLETE
- ChatGPT — COMPLETE
- INFRASTRUCTURE / FOUNDATION COMPLETE — PROCEED TO NEXT GOVERNED WORKLOAD. No currently known general Foundation requirement justifies continued generic infrastructure development before the next governed workload.
- Generic infrastructure is CLOSED as an active workstream. Infrastructure may reopen only when a specific governed workload demonstrates a concrete missing capability that existing supported Ripley mechanisms cannot satisfy.
- The next governed workload requires its own approved assignment. Foundation Exit release authorizes no provider activity, live dispatch, NFL Worker implementation, Milestone 2A, agent implementation or change to frozen historical provider artifacts. Deferred and workload-triggered requirements retain their classifications.

2026-12-24 owner GO separately authorizes the first fictional agent Sprint after cleanup; no production or provider authorization follows.

Milestone 2A: ACCEPTED AND CLOSED by owner; repository reconciliation merged through PR #68. Category A R2: 23 controlled expected answers OWNER APPROVED, manifest SHA-256 ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da; unchanged R2 bytes. OPTION B and APPROVE CATEGORY B TWO-GATE MODEL control: B-R&D PASS for bounded private mapping/format evidence only; B-PRODUCTION NOT CLEARED and a hard gate before production reliance. See docs/nfl-milestone-2a-domain-package.md and docs/ripley-2a-option-b-addendum-2026-12-01.md. Original APPROVE ALL+ date UNRESOLVED — NOT GUESSED. Sportradar responded on 2026-12-02 and the owner declined at this stage. SportsDataIO responded, the owner held a discussion on 2026-12-03, and a time-limited owner-local research test was enabled on 2026-12-04. No commercial agreement is signed. Private owner-local capture is outside Ripley runtime, GitHub and CI. B-PRODUCTION remains NOT CLEARED. nflverse NOT CONTACTED. Stage 2B-A ACCEPTED AND CLOSED upon owner merge of PR #71: independently reviewed deterministic offline Player Availability logic and bounded nflverse mapping proof only; Category A 23/23 STRICT PASS, focused tests 37/37 PASS, hosted and independent exact-head regression PASS, owner-reported private A4 V2 PASS. See docs/nfl-availability-category-a-r2-evidence.md for evidence and limitations. Stage 2B-B ACCEPTED AND CLOSED upon owner merge of PR #73 as the bounded fictional inline Player Availability hosting proof only. The exact accepted rules execute unchanged through existing inline local governance on fictional Category A evidence, with exact domain-payload equivalence, envelope-shape validation and the existing Evidence-bound pending approval chain. The hosted suite and Claude’s independent architecture and regression review passed at exact head `d274f9ddde56305cabb8f9500b9e5d1e03d443ed`. Claude approved that head for owner merge. New Worker registration, live acquisition in Ripley, production use, database and agent implementation remain outside this release. Generic infrastructure remains CLOSED.

Status annotation (2026-12-24): owner disposition: the original date is unrecoverable, not inferred; the item is closed. The owner’s disposition response was “appprove all” at 1:59 PM Central; no original date was supplied. Later Worker registrations are recorded below; the Stage 2B-B release itself remains bounded.

PR #75 merged the offline SportsDataIO weekly injury reader and its fictional proof. The reader uses caller-supplied captures. Private owner-local SportsDataIO research remains outside Ripley runtime, GitHub and CI. B-PRODUCTION remains NOT CLEARED. See docs/sportsdataio-injury-reader-fictional-proof.md.

Upon owner merge of PR #76, Ripley One publishes the independently accepted fictional SportsDataIO game-association adapter with the owner-approved bye-row structural rule, plus fictional league-wide partitioning and per-game assembly. Nothing is wired into Ripley runtime. B-PRODUCTION remains NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #76, merged 2026-12-06 Central (2026-12-06T22:55:48Z UTC), main `9120a4c776e00ef4bdfa01718110fbff4a95aa9f`.

PR #77 merged the independently accepted SportsDataIO Game History V1-R1 fictional proof. It assembles per-game histories from accepted captures using one shared schedule snapshot and the existing Stage A rules. Status is PARTIALLY VERIFIED (fictional only). B-PRODUCTION remains NOT CLEARED.

Upon owner merge of PR #85, Ripley One publishes the independently accepted fictional offline Option C reporting proof. It separates current designations from historical observations and refuses a mixed latest-row state for the affected player. Status is PARTIALLY VERIFIED (fictional only). See [the Option C decision record](decisions/option-c-offline-fictional-proof.md). B-PRODUCTION remains NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #85, merged 2026-12-11 Central (2026-12-11T23:25:42Z UTC), main `73c0679de9def8ce82b28c1cc8d74c2d7a8b9384`. Option C subsequently integrated into the History Worker by PR #87, merged 2026-12-14 Central (2026-12-15T00:10:43Z UTC), main `2aed8cf250f7b385b2aca111f0d4ebebf7e8373f`.

Upon owner merge of PR #86, Ripley One publishes the independently accepted fictional proof of a restricted environment for evidence-fed Worker launches. Status is PARTIALLY VERIFIED (fictional only). See [the restricted environment decision record](decisions/restricted-worker-environment.md). B-PRODUCTION remains NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #86, merged 2026-12-14 Central (2026-12-14T18:10:42Z UTC), main `5d7a138c895fb29d640636e969ef74d0c791117c`.

Upon owner merge of the Availability History Worker pull request, Ripley One publishes the independently accepted fictional proof of a second registered evidence-fed Worker that produces a governed Option C report for one game. Status is PARTIALLY VERIFIED (fictional only). D1 records manifest response-received time as declared evidence time. D4 is closed for the current Workers within the existing limits. Independent runtime validation of nested output remains open. See [the History Worker decision record](decisions/availability-history-worker-fictional-proof.md). B-PRODUCTION remains NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #87, merged 2026-12-14 Central (2026-12-15T00:10:43Z UTC), main `2aed8cf250f7b385b2aca111f0d4ebebf7e8373f`. The formerly open independent nested-output validation was closed within fictional scope by PR #88, merged 2026-12-14 Central (2026-12-15T00:54:00Z UTC), main `0c380f49f652a65a657c5a0e9647be0f1a915cba`. D1 and D4 do not establish real-data clearance.

Upon owner merge of the Player Availability Rule Change Bundle, Ripley One publishes the independently accepted fictional rule attribution, supplier-assigned Probable behavior, and nested structural validation for the three availability adapters. Robert approved the final rule table on December 14, 2026. Category A R2 stays frozen and R3 adds rule identifiers. Status is PARTIALLY VERIFIED (fictional only). See [the Rule Change Bundle decision record](decisions/player-availability-rule-bundle.md). B-PRODUCTION remains NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #88, merged 2026-12-14 Central (2026-12-15T00:54:00Z UTC), main `0c380f49f652a65a657c5a0e9647be0f1a915cba`.

Upon owner merge of the History Worker evidence policy and replay proof, Ripley One publishes a second History Worker policy label and a same-ledger output replay proof under fictional fixtures. Status is PARTIALLY VERIFIED (fictional only). The license, Decision 7, required mixed-row evidence review, accepted owner-local runner, and written game-specific GO remain real-run gates. See [the decision record](decisions/availability-history-evidence-policy-and-replay.md). B-PRODUCTION NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #94, merged 2026-12-15 Central (2026-12-15T23:52:19Z UTC), main `45eaa0309aa9d2937886bceeb1576d2ed284d67b`. No real Worker run has occurred; the trial is closed and no licensed data is available.

Upon owner merge of PR #80, Ripley One publishes the independently accepted fictional proof of the first registered deterministic Availability Worker, limited to one game and four fictional captures. D2 and D3 were owner-authorized on December 11. D1 and D4 remain open for real data, and independent runtime validation of nested output remains open. See [the evidence-fed Worker decision record](decisions/evidence-fed-worker-fictional-proof.md). B-PRODUCTION remains NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #80, merged 2026-12-11 Central (2026-12-11T19:52:38Z UTC), main `4b67d2745e243795b8cbf3c37d14cc5af0e54f1f`. D1 and D4 are closed within the current fictional Worker scope by PR #87, merged 2026-12-14 Central (2026-12-15T00:10:43Z UTC), main `2aed8cf250f7b385b2aca111f0d4ebebf7e8373f`: manifest response-received time is declared evidence time; current reference and size limits are accepted. Real-data prerequisites remain. Independent nested structural validation closed in PR #88, merged 2026-12-14 Central (2026-12-15T00:54:00Z UTC), main `0c380f49f652a65a657c5a0e9647be0f1a915cba`.

Frozen by owner direction:
- Provider request, prompt, model, schema and dispatch logic.
- No further sprint re-investigating the HTTP 400 without materially new evidence.

Owner direction of 2026-11-20:
- Priority is infrastructure: how the engine works, what it does, and how it is prepared to gather data for a future model.
- Recovered NFL material (old workbooks, scripts, coefficients, reports) is reference only. No auditing, validating, reproducing or comparing it.
- No data comparison, accuracy check or backtest until a new model exists.

Known small items:
- Test P6-11 briefly rewrites the real prompt file. To be changed to use a temporary copy in a sprint allowed to touch existing tests.

Status annotation (2026-12-26): cleanup: P6-11 is changed to mutate a disposable copy; frozen prompt bytes and hash are checked unchanged.
- Run scripts/pilot_preflight.py with python -I, and do not run it while the test suite is running.
- docs/project-status.md still carries Phase 1-era rows such as "Phase 2 implementation: NOT STARTED". Deferred documentation cleanup, not authorized here.

Status annotation (2026-12-26): cleanup: status table synchronized; historical evidence retained and later dispositions annotated.
- Capture is sequential-only, and an abruptly terminated capture can leave a temporary file. See docs/capture.md, "Known limitations".
- The CI connection guard covers the main test process only. See docs/ci.md, "Known limitations".
- Exact payloads sent through long chat messages have been reformatted or truncated in transit. Prefer a hash-verified file through the approved shared Drive folder. Process recommendation only.
- Capture references are not accepted on provider workers (ADR-012), and approval does not re-verify stored capture bytes. See docs/capture.md, "Known limitations".
- Reference test runs need proxy variables unset; P6-14 depends on it. See docs/ci.md, "Local commands".
- Grounding supports UTF-8 plain text only and does not check a value against its quote. See docs/grounding.md, "Known limitations".
- A hand-forged capture record that lacks expected fields could raise an error in grounding instead of producing a reason code. Not reachable through the current capture_file writer. Not scheduled.

Status annotation (2026-12-24): owner authorized hardening (“appprove all”, 1:59 PM Central). 2026-12-26 cleanup closes the malformed capture receipt refusal path for fields required by grounding; valid capture behavior is unchanged.
- Semantic review identities are labels, not authenticated identities; a validation is reviewed once with no revision. See docs/semantic-review.md.
- The reasoning envelope is used only by the reader path. Its own deadline is detection only (on the reader path the isolation layer enforces the same instant) and its budget is synthetic accounting. See docs/reasoning-envelope.md and docs/reader-path.md.
- The reader path has a deterministic reader only and no continuation after an interruption. An approved reading has no consumer. See docs/reader-path.md and docs/governed-reader-path-phase-exit.md.
- The line reader reports a matching line longer than 4,096 bytes as not found. As specified. Not scheduled.

Status annotation (2026-12-26): This is an accepted specified limit, not assigned cleanup work. Revisit only with an owner-approved reader scope.

- A hand-added, malformed approval record with the reader pending status makes decide_reader_approval raise KeyError or TypeError where the contract says ValueError. Nothing is written; Core never writes such a record. Known bounded item; future hardening; not blocking; not scheduled. No correction is authorized, and the owner's disposition is final for the closed phase. See docs/governed-reader-path-phase-exit.md, section 9.

Status annotation (2026-12-24): owner authorized refusal-only hardening (“appprove all”, 1:59 PM Central). 2026-12-26 cleanup closes the reproduced malformed approval record exception path with ValueError and no writes.
- A Windows gate must be run with the pinned provider SDK installed; without it 39 provider tests are skipped and the gate is not met. One Sprint 2 Windows run reported 43 skips for that reason and was not acceptance evidence; the accepted run was 428 with 4 expected skips. Confirm the pinned SDK before every Windows gate; any skip count other than the expected one is a gate failure until explained.
- Since PR #57 the Windows gate is run with the runner in configured expected-skip mode, which enforces the four approved identities mechanically. The pinned SDK must still be installed first: without it the 39 provider tests skip and the configured run fails with unexpected skips. See docs/ci.md, "Windows expected-skip gate".
- The offline loop consumes Source Dataset membership only under Robert’s 2026-12-26 5:37 PM Central ruling (“yes to both”, Question 1, AL-14). A dataset has at most 16 members, sequential single-writer uniqueness only, and no name, time, lineage or retraction; ambiguity can be induced by a stray record and needs manual inspection. Accepted limits. See docs/source-datasets.md and docs/source-dataset-provenance-phase-exit.md, section 10.
- Before a mutation matrix is released, each mutation must be checked against the code path the same assignment prescribes. One Sprint 1 mutation (SM19) was undetectable as written. See docs/source-dataset-provenance-phase-exit.md, section 9.
- The runner self-check does not pin the exact wording of the configured pass line. Demonstrated by the owner Windows gate. Not required by the PR #57 assignment. Not scheduled.

Status annotation (2026-12-26): cleanup: added an exact configured pass-line self-check; four Windows skip identities unchanged.
- The reader path has no operator entry point; Ripley must be started from the checkout root; and the isolated reader writes Python cache folders into a checkout that has no ignore file. Findings of the Release Gate Evidence proof. Documentation items; nothing is scheduled.

Status annotation (2026-12-26): cleanup: minimal Python cache ignore added. Supported operating procedure: start Ripley from the root of its checkout. The operator interface remains deferred.

Owner decision needed:
- Stage 2B-A ACCEPTED AND CLOSED upon owner merge of PR #71; no outstanding Stage 2B-A acceptance gate. Stage 2B-B ACCEPTED AND CLOSED upon owner merge of PR #73. No outstanding Stage 2B-B acceptance gate. Any further implementation requires separate owner release. An owner-approved source vocabulary table remains a prerequisite before future real-data use requiring canonicalization of unsupported provider wording; this does not reopen Stage 2B-A. Milestone 2A closure and PR #68 merge did not themselves authorize implementation. B-R&D PASS for bounded research only, B-PRODUCTION NOT CLEARED; controlled evidence cannot substitute for real mapping evidence. The Source Dataset Provenance Phase is closed; Foundation Exit is released; the bounded Stage 2B-A release is complete and no further implementation is authorized. Layer 2 is deferred and is not automatically next. Deferred items and their classifications are in docs/source-dataset-provenance-phase-exit.md, section 12, and docs/governed-reader-path-phase-exit.md, section 11; none is authorized.

Status annotation (2026-12-26): December 24/26 update: the separately authorized agent Sprint follows the cleanup merge. First real Worker run remains blocked by absence of licensed evidence, Decision 7 and the other real-run gates recorded in the PR #94 decision. B-PRODUCTION NOT CLEARED.
- Which evidence audience the first real evaluation must satisfy (internal development, customer-facing, or skeptical external auditor), and whether a real evaluation may begin with external prospective validity unmet and the limit stated.
- A real consumer for what Ripley One produces. Three necessity reviews found no further platform capability justified without one. Inventory Receiving Exception Review is the standing candidate and needs a real operator and documents the owner is permitted to use.

2026-12-24 owner direction: non-sports demonstration removed; no inventory demonstration is authorized.
- Whether a person may resubmit a blocked reader task. Permitted now because the reader is local and free (ADR-016 decision 25). Must be decided again before any reader that costs money.
- Repository visibility, licensing and any commercial workstream. Each requires a separate owner decision. None is made by the owner direction recorded in section 1.
- Whether capture should ever acquire over a network. Blocked pending an owner decision on sources and a rights classification.

Gates before specific future work (none of this work is authorized; each gate applies only if that work is later proposed):
- Any live provider work: FI-001 and new provider evidence must be reconsidered first. Dispatch #3 observed live recovery once and consumed its authorization; historical attribution remains inferred. Stage 6D and Stage 6E are owner accepted; Phase 6 CLOSED AND MERGED (PR #63) on 2026-11-27; Foundation Exit RELEASED BY OWNER. No further dispatch is authorized.

Status annotation (2026-12-26): The historical FI-001 investigation is closed as unrecoverable under the December 26 ruling below. Future provider work still requires separate owner authorization and evaluation of new evidence; no historical investigation or reconstruction is required.
- Any reasoning that costs money: the reasoning envelope (ADR-015) must first be reconciled with dispatch governance (ADR-010).
- Any reader that costs money: the rule that a person may resubmit a blocked reader task must be decided again (ADR-016 decision 25).
- Any model-backed reader, or any reader that is not first-party deterministic code: its own ADR and owner decision; its instruction or prompt identity must be explicitly pinned and governed; and process and output containment must be reconsidered, because output is measured after a process ends and process isolation is not a sandbox.
- Any approval that authorizes an action, or any consumer of approved readings: authenticated identities must be decided first. Labels are not identities.
- Any real predictive evaluation: independently verifiable evidence that every permitted input was admissibly available before the prediction was durably fixed, and that the prediction was durably fixed before the outcome became known within the applicable evaluation information boundary. Late admission of an already-known outcome does not make an evaluation prospective. Ripley cannot establish the second point alone. No admission-order mechanism and no external witness is authorized.
- Layer 2: it becomes a candidate when a selected consumer requires reusable, independently identified, governed interpreted observations beyond the existing Task-bound reader path; extraction from source text alone does not establish that necessity.
- Any operator interface for the reader path: it becomes a candidate only when repeated operation is needed, existing invocation is unreasonably difficult or error-prone, a bounded interface would improve safety or usability, and it adds no authority and no persistence. One proof run has not established repeated operation.

Next round-table topics:
- Milestone 2A ACCEPTED AND CLOSED by owner; repository reconciliation complete through PR #68. Category A expected answers approved; B-R&D PASS for bounded mapping evidence; B-PRODUCTION NOT CLEARED. Stage 2B-A ACCEPTED AND CLOSED upon owner merge of PR #71 (offline logic and bounded mapping proof only); Stage 2B-B ACCEPTED AND CLOSED upon owner merge of PR #73.

Status annotation (2026-12-26): Stage 2B-A and 2B-B acceptance already completed: PR #71 merged 2026-12-03 Central, main `829de97d0e15e74a1721fc6c5df8731f96aa6036`; PR #73 merged 2026-12-04 Central, main `0bde1b1273c3da6deef6558943aada0cdce86cf6`. No further stage acceptance gate.

- What the Release Gate Evidence proof showed, and whether any capability now has a real consumer.
- Phase 6 disposition is complete; PR #63 merged and Foundation Exit RELEASED BY OWNER. Historical raw ledgers remain UNLOCATED. No further dispatch is authorized.
- Timing of the source-reader ADR.

### December 17–26 owner direction and current gates

- December 17 practice-note coverage measurement: WITHDRAWN December 24. The denominator included players for whom no practice report was due, and the reader rejected valid notes over wording and week labels. No corrected coverage rate was established; none is to be stated. The three questions are distinct: was a report due, did the source supply it, and could the reader read it? The owner-local measurement tools are retired.
- December 24: the owner declined a license for the current season, asked that the unsigned agreement be voided, and closed the vendor matter on his own word without waiting for a reply (“yes to both”, 2:14 PM Central). Any later reply will be added to the record. The four owner-local capture tools are retired and their scheduled tasks disabled. The nine owner-authorized trial-data items were deleted with zero failures, as reported by the owner. This does not establish that no other copy exists: locations outside the authorization were not examined, and no further search is authorized.
- December 24, 12:02 PM Central: the owner confirmed that agents may read, fetch and cross-check information, and may reject it and go find a better source. Agents do not set point values or change the rules; those stay with the owner. The projection is calculated from the approved points. An agent must state where it found any updated information. This supersedes the previous prohibition on model/LLM reading, not deterministic governance.
- The owner approved a hard monthly cap on model usage on December 24; the figure remains in private owner configuration. The first loop uses plain Python, named steps, one state object and explicit transitions. LangGraph will be evaluated when several collectors run side by side; LangChain is not added now.
- First agent Sprint authorized December 24 at 12:23 PM Central, target December 28–31, not a deadline. The owner lifted the cleanup hold on December 26 after PR #95. Agreed order: cleanup; first agent loop on fictional evidence; the same loop on approved public injury data; history; further collectors; full projection; launch preparation. No non-sports demonstration. Neither real seasons nor matchup valuation are implemented or verified.
- A nightly unchanged copy of a public injury file is kept outside Ripley runtime for the owner's own research/testing; no clearance for commercial product use. No licensed feed is available for a first real Worker run. Existing engineering proofs remain PARTIALLY VERIFIED (fictional only); no production, live acquisition or paid dispatch is authorized by this record. B-PRODUCTION NOT CLEARED.
- 2026-12-26 C3 correction in PR #95: the Foundation carry-forward concerning otherwise unstorable inline Worker output is closed by the preflight check and governed Worker-failure regression on both ledger backends. No Result, Evidence or Approval for such output; genuine storage faults are not reclassified. See docs/nfl-availability-2b-b.md.
- D4c owner ruling December 24: unhashable description_component as a grouping key is a recorded accepted limitation, not a cleanup code change. The pinned rules file is unchanged. Reopen only at the next owner-approved change to that rules file.

### Deliberately deferred or blocked — not cleanup build scope

Historical scope snapshot for the Cleanup Sprint; [docs/open-items.md](open-items.md) is the controlling current register. Unassigned work does not become an owner-approved deferral by being listed here.

Status annotation (2026-12-26): The register is now the product backlog under the owner’s 3:47 PM Central ruling recorded below. All remaining work has an assigned Sprint; only Robert may defer, remove or retire an item. Assignment is not permission to start that Sprint or bypass its gates.

- The first agent build, including its four governance findings and six transferred measurement cases, moved to active Sprint 1 on December 26 after cleanup. Robert accepted it on December 28.
- Historical provider dispatch ledgers: reopen if the original ledgers are located and the owner authorizes reconciliation; historical HTTP 400 cause: reopen only with materially new evidence and owner authorization.

Status annotation (2026-12-26): Robert, 3:47 PM Central: “Yes. Assign every item to its Sprint as listed, and close the two unrecoverable items.” Historical provider dispatch ledgers (PE-01) and the historical HTTP 400 cause investigation (PE-02) are closed as unrecoverable on December 26, 2026; the missing original evidence does not exist for recovery; nothing is to be reconstructed. The historical cause remains inferred, not confirmed; recorded historical hashes and evidence classifications are retained.
- Capture hardening beyond the bounded malformed-receipt fix: reopen for a concrete workload requiring it and approved scope.
- CI network guard beyond the main test-process boundary: reopen with a demonstrated need and approved design.
- Reader operator interface: reopen when repeated operation justifies a safer bounded interface without new authority or persistence.
- Source Dataset limits and Layer 2: reopen on a concrete governed consumer requiring the new capability.
- Authenticated approval identities: reopen before any approved reading authorizes an action or has a consumer.
- Pilot quality grading: reopen with owner-approved criteria and admissible evidence; no claim of production validation.
- Real-data work: reopen with applicable rights, B-PRODUCTION clearance where required, approved source vocabulary, Decision 7, mixed-row review, accepted owner-local runner and written game-specific GO as applicable; no real evidence in this cleanup.
- D5: a verification standard was referred to in planning, no artifact was identified and none is on main; nothing is owed (closed as unidentified on December 26).

## 7. History

| Date | Milestone | Evidence |
|---|---|---|
| 2026-11-04 | Phase 0 inventory and salvage complete (per owner). Phase 1 architecture approved. | docs/architecture/phase-1.md, ADR-001 to ADR-006 |
| 2026-11-06 | Phase 2 executable skeleton | PR #2 |
| 2026-11-06 | Phase 3 durable ledger and restart honesty, ADR-007 | PR #3 |
| 2026-11-06 | Phase 4 explicit recovery and timeout detection, ADR-008 | PR #5 |
| 2026-11-17 | Phase 5 local worker isolation and enforceable deadlines, ADR-009 | PR #9 |
| 2026-11-17 | Phase 6A ADR-010, external provider Worker and paid-dispatch governance | PR #11 |
| 2026-11-17 | Phase 6B and 6C, mocked provider worker and safety tests | PR #12, PR #15 |
| 2026-11-18 | Phase 6D-prep, frozen Bears packet and owner pilot runner | PR #17 |
| 2026-11-18 | Live dispatch #1 auth_rejected. Credential check HTTP 200. | docs/pilot |
| 2026-11-18 | Live dispatch #2 HTTP 400 (sent 11:48 PM Central; 2026-11-19 UTC) | docs/pilot/6d-dispatch-02.md |
| 2026-11-19 | Sprint 5 schema and diagnostics fix | PR #27 |
| 2026-11-19 | FI-001 record | PR #29 |
| 2026-11-19 | Doctrine v1 adopted | PR #30 |
| 2026-11-19 | Sprint 6 offline preflight and closeout | PR #31, PR #32 |
| 2026-11-20 | Handoff file and model role cards | PR #33 |
| 2026-11-20 | Sprint 7 offline capture receipt, ADR-011 | PR #34, docs/capture.md |
| 2026-11-20 | Sprint 8 advisory CI on pull requests | PR #36, docs/ci.md |
| 2026-11-20 | Sprint 9 capture and CI runner corrections | PR #38, docs/capture.md, docs/ci.md |
| 2026-11-20 | Sprint 10 Snapshot-to-capture linking, ADR-012; engineering exit gate complete | PR #40, docs/capture.md |
| 2026-11-20 | Sprint 10 closeout; Offline Infrastructure Phase Exit Record (phase accepted by the owner's merge of the record) | PR #41, docs/offline-infrastructure-phase-exit.md |
| 2026-11-20 | Offline Infrastructure Phase accepted and closed by owner merge | PR #42 |
| 2026-11-21 | Governed Source Interpretation Phase named; timebox and accountability standard adopted; Sprint 1 proposal contract and grounding validator, ADR-013 | PR #43, docs/grounding.md |
| 2026-11-21 | Governed Source Interpretation Phase, Sprint 1 closeout | PR #44 |
| 2026-11-23 | Sprint 2 semantic review record and bounded reasoning envelope, ADR-014 and ADR-015 | PR #45, docs/semantic-review.md, docs/reasoning-envelope.md |
| 2026-11-23 | Governed Source Interpretation Phase Exit Record (Sprint 2 and the phase closed by the owner's merge of the record); owner direction on ownership and commercial model recorded | docs/governed-source-interpretation-phase-exit.md |
| 2026-11-23 | Governed Source Interpretation Phase accepted and closed by owner merge | PR #46 |
| 2026-11-23 | Governed Reader Path Phase chosen by the owner; Sprint 1 reader contract and deterministic isolated reader, ADR-016 | PR #47, docs/reader-path.md |
| 2026-11-23 | Governed Reader Path Phase, Sprint 1 closeout | PR #48 |
| 2026-11-23 | Sprint 2 reader semantic release and explicit owner approval, ADR-017 | PR #49, docs/reader-path.md |
| 2026-11-23 | Governed Reader Path Phase Exit Record (Sprint 2 and the phase closed by the owner's merge of the record) | docs/governed-reader-path-phase-exit.md |
| 2026-11-23 | Governed Reader Path Phase accepted and closed by owner merge. Merged before the planned independent review; reconciled after the merge with no blocking finding | PR #50 |
| 2026-11-23 | Governance correction of the phase exit record: review order recorded; review-before-merge rule | PR #51, docs/governed-reader-path-phase-exit.md section 14 |
| 2026-11-24 | Project state synchronized after the reader phase closeout | PR #52 |
| 2026-11-24 | Phase Transition Hold released by the owner; two-layer data architecture approved; Source Dataset Provenance Phase selected (Layer 1 only) | docs/source-dataset-provenance-phase-exit.md, sections 2 and 4 |
| 2026-11-24 | Source Dataset Provenance Phase, Sprint 1 immutable source membership, ADR-018 | PR #53, docs/source-datasets.md |
| 2026-11-24 | Source Dataset Provenance Phase Exit Record (Sprint 1 and the phase closed by the owner's merge of the record) | docs/source-dataset-provenance-phase-exit.md |
| 2026-11-24 | Source Dataset Provenance Phase accepted and closed by owner merge. Reviewed before merge | PR #54 |
| 2026-11-24 | Dataset-bound reader feasibility closed: existing primitives compose; no new capability required. Dataset-reader composition guard merged (tests and documentation only) | PR #55, docs/source-datasets.md |
| 2026-11-24 | Evaluation Contract feasibility closed (planning only): synthetic contract feasible; no production engine or record justified | Section 6, "Evaluation evidence model" |
| 2026-11-24 | Historical Order and Pre-Result Commitment feasibility closed (planning only): three-boundary evidence model; no ordering infrastructure justified | Section 6, "Evaluation evidence model" |
| 2026-11-24 | Claude Code /ship supervised steward pilot approved by the owner; the "Claude never pushes or repairs" convention narrowed for that role only | Section 5, standing rules |
| 2026-11-24 | Project state synchronized; Claude Code /ship Pilot #1 run and kept; merge preceded the separate review session's verdict and was reconciled afterwards with no blocking finding; /ship separation rule made controlling | PR #56, Section 5, standing rules |
| 2026-11-24 | Reference Workload #1 selected (Release Gate Evidence, existing Ripley first); necessity review found no platform implementation justified without a real consumer | Section 6 |
| 2026-11-25 | Windows Expected-Skip Gate Hardening: exact expected-skip identities in the advisory runner (development tooling). Reviewed before merge | PR #57, docs/ci.md |
| 2026-11-25 | Release Gate Evidence proof completed on PR #57 with existing Ripley: accepted; criteria 1 to 10 demonstrated; criterion 11 not demonstrated; nothing built. <br> Status annotation (2026-12-24): owner disposition: criterion 11 was waived (“yes to both”, 2:14 PM Central); it remains not demonstrated and was not passed. Criteria 1 to 10 remain the demonstrated set. | Section 6, "Release Gate Evidence proof" |
| 2026-11-26 | Dispatch #3 signed authorization window expired unused; historical raw ledgers #1/#2 UNLOCATED; pilot folder recreated empty with owner/Chair approval | PR #59; docs/decisions/phase-6d-authorization-03.md |
| 2026-11-27 | Re-dated authorization merged (PR #60); Dispatch #3 completed once, validation passed, pending_owner_approval at execution; authorization consumed | docs/pilot/6d-dispatch-03.md |
| 2026-11-27 | Governed task approved; Stage 6D owner accepted; ADR-010 revision 12 merged (PR #62); 15 documentary owner judgments explicitly accepted; Stage 6E accepted and Phase 6 closed by owner; final repository acceptance awaits reviewed merge; Foundation Exit HELD | docs/pilot/6e-pilot-report.md; docs/phase-6-provider-worker-phase-exit.md |
| 2026-11-27 | PR #63 merged; Phase 6 repository acceptance complete; Foundation Exit released by owner; 3/3 Foundation certification complete; generic infrastructure closed as an active workstream | PR #63; owner release recorded in section 6 |
| 2026-12-01 | PR #68 merged; Milestone 2A repository reconciliation complete; Milestone 2A ACCEPTED AND CLOSED; Category A approved; bounded B-R&D PASS; B-PRODUCTION NOT CLEARED; Milestone 2B NOT AUTHORIZED. | PR #68; main 037d56b1b2b7c9f83c6d4198e9d66ceba3056736 |
| 2026-12-03 | Stage 2B-A owner authorized; corrected Round 1 local proof 23/23 STRICT PASS and 37/37 focused; owner-reported private A4 V2 PASS; corrected candidate submitted for Draft review/merge, not accepted. Stage 2B-B NOT AUTHORIZED; B-PRODUCTION NOT CLEARED. | Authorized baseline 3e4f54c8e29c3b04314d9b4703e1291993d9307a; docs/nfl-availability-category-a-r2-evidence.md |
| 2026-12-03 | PR #71 owner-merged; Stage 2B-A ACCEPTED AND CLOSED; offline Player Availability logic and bounded nflverse mapping proof accepted; Category A 23/23 STRICT PASS; private A4 V2 PASS (owner-reported); hosted and independent exact-head regression PASS; Stage 2B-B NOT AUTHORIZED; B-PRODUCTION NOT CLEARED. | PR #71; main 829de97d0e15e74a1721fc6c5df8731f96aa6036 |
| 2026-12-04 | PR #73 owner-merged. Stage 2B-B ACCEPTED AND CLOSED as the bounded fictional inline hosting proof. Hosted and independent exact-head regression PASS, 25/25 governed executions, 25/25 exact direct/governed equivalence and 23/23 STRICT PASS. No Core or Worker registration change. B-PRODUCTION NOT CLEARED. | PR #73, reviewed head d274f9ddde56305cabb8f9500b9e5d1e03d443ed, main 0bde1b1273c3da6deef6558943aada0cdce86cf6 |
| 2026-12-07 | Record PR #77 publication in Ripley One status docs. | PR #78; merge 2026-12-07T17:07:08Z UTC, main `3c0099386e0e6aff2ef2fae679803e81bb7ffe4a` |
| 2026-12-11 | Prove the registered Availability Worker with fictional captures. | PR #80; merge 2026-12-11T19:52:38Z UTC, main `4b67d2745e243795b8cbf3c37d14cc5af0e54f1f` |
| 2026-12-11 | Prove qualified historical designation reporting offline. | PR #85; merge 2026-12-11T23:25:42Z UTC, main `73c0679de9def8ce82b28c1cc8d74c2d7a8b9384` |
| 2026-12-14 | Restrict evidence-fed Worker environment inheritance. | PR #86; merge 2026-12-14T18:10:42Z UTC, main `5d7a138c895fb29d640636e969ef74d0c791117c` |
| 2026-12-14 | Register the fictional Availability History Worker. | PR #87; merge 2026-12-15T00:10:43Z UTC, main `2aed8cf250f7b385b2aca111f0d4ebebf7e8373f` |
| 2026-12-14 | Publish the fictional Player Availability Rule Change Bundle. | PR #88; merge 2026-12-15T00:54:00Z UTC, main `0c380f49f652a65a657c5a0e9647be0f1a915cba` |
| 2026-12-14 | Name the required Linux check on main. | PR #89; merge 2026-12-15T01:11:00Z UTC, main `e006dd607761bab10670add557d15b7deee1c229` |
| 2026-12-14 | Add the December rollback drill marker. | PR #90; merge 2026-12-15T01:15:09Z UTC, main `cf3f85de1c479034c3dfa11bab67bb834814447a` |
| 2026-12-14 | Revert "Add the December rollback drill marker". | PR #91; merge 2026-12-15T01:25:03Z UTC, main `43dd82bcd8564863127d9d5e302e357ec93a77b4` |
| 2026-12-15 | Record the completed release-control rollback drill. | PR #92; merge 2026-12-15T21:12:49Z UTC, main `6f93756017bb96a92c45186e8b68d794663b4641` |
| 2026-12-15 | Stabilize Windows preflight and provider budget tests. | PR #93; merge 2026-12-15T23:05:25Z UTC, main `18fc4c7c75d7cad71fa210494c5efb2197288413` |
| 2026-12-15 | Prove History Worker evidence labeling and same-ledger replay. | PR #94; merge 2026-12-15T23:52:19Z UTC, main `45eaa0309aa9d2937886bceeb1576d2ed284d67b` |
| 2026-12-24 | Owner closed the trial; December 17 measurement withdrawn; first agent Sprint approved, held for cleanup. | Section 6, owner direction below |
| 2026-12-26 | Cleanup merged and Sprint 0 closed. First agent Sprint released. | PR #95, main `108efe7798573624ac27a1aa776862e7f4ec02cd` |
| 2026-12-26 | First agent loop and owner-local broker merged. | PR #96, main `7118a1cd270672addcd4cabefcbe0fd15f652709` and PR #97, main `7c7660655e34a869ac3f9fb1731aed8aae2b91e2` |
| 2026-12-28 | PR #98 merged. First graded evaluation failed on M1. Owner chose to seek another source. | Main `b80935c0a512c3fc204048859a42a66d7f4b86fc`, [diagnostic and ruling](agent-loop.md#first-live-evaluation-and-wrong-period-ruling) |
| 2026-12-28 | PR #99 merged. Corrected fictional evaluation passed G1–G6. | Main `2ee0cf703faf971b94134e300cadffd8262c3bcb` |
| 2026-12-28 | Robert accepted Sprint 1 and waived the Windows gate for this documents-only closeout. | PR #100, [results and questions](agent-loop.md#second-live-evaluation-and-sprint-1-closure) |
| 2026-12-28 | Sprint 2 released. Owner approved the shorter Windows check, backlog, research scope and grading. | PR #100 main `ff7a3e92f88344131cb203fd4ff85a13e1e1a6d4` is the baseline. PRs #101 and #102 merged. Robert approved [ADR-020](decisions/agent-loop-public-data-adr.md) separately from any run. |

## 8. Future add-ons (ideas only)

Except the completed first agent Sprint, nothing in this section is designed, scheduled or authorized. Each item needs its own entry criteria, ADR, review and owner authorization.

From the Phase 1 extension points:
- RAG and knowledge layer
- Security and policy agents
- Debugging and reliability agents
- Controlled learning
- Postmortem automation
- Model governance
- Live and material-event monitoring

From the owner's product vision (2026-11-19):
- An internal "clinical doctor" for operational self-awareness, where "unknown" is an acceptable diagnosis
- Self-healing: detect, diagnose, select an approved response, remediate, verify recovery, record, learn
- A reusable Cyrus Failure Intelligence Catalog, where a similar past failure is a reason to investigate and not proof
- Technology horizon monitoring
- A sandboxed Evolution Lab kept separate from production
- A protected, signed core with a customer extension layer
- Tiered autonomy

Deferred by the Doctrine (section 12):
- Health agents, autonomous remediation, horizon-monitoring agents, a shared machine-readable Failure Intelligence platform, customer plugin execution, production signing infrastructure, staged deployment automation, multi-tenant services, multi-provider orchestration

2026-12-24: agent implementation is removed from the Foundation deferral for the owner-directed agent build. Only the first bounded Sprint is currently authorized; health/security and other agents require their own approved scope. All non-agent deferred capabilities retain their classifications.

Deferred from earlier phases:
- Automatic recovery (P4-RECOVERY-001)
- A second provider Worker
- A real reviewer workflow

Infrastructure candidates raised for Sprint 7 and later:
- Network acquisition for capture (needs its own decision and a rights classification)
- A read-only status report from the ledger
- Separating prompt and adapter from the provider worker
- Dispatch-time request evidence (needs an ADR-010 revision and the freeze lifted)
- Cost-on-read
- Prediction, Outcome and Grade records

## 9. Where things live

| Need | Location |
|---|---|
| The standard every engine inherits | docs/architecture/cyrus-engineering-doctrine.md |
| Architecture and contracts | docs/architecture/phase-1.md, docs/architecture/contracts.md |
| Decisions (ADR-001 to ADR-019) | docs/decisions/ |
| Owner authorizations for live actions | docs/decisions/phase-6d-*.md |
| Phase write-ups | docs/phase-2-skeleton.md through docs/phase-6-provider-worker.md |
| Live pilot and preflight records | docs/pilot/ |
| Failure records | docs/failure-intelligence/ |
| Milestone table and maturity labels | docs/project-status.md |
| Model role cards and catch-up prompts | docs/onboarding/ |
| Capture receipts and the artifact store | docs/capture.md, docs/decisions/sprint-7-adrs.md, docs/decisions/sprint-10-adrs.md |
| Required Linux CI check on main and completed rollback drill | Robert reports that he switched the required check to `Linux full suite (required)` before merging PR #89. The rollback drill passed, and Claude verified that PR #91 restored the pre-marker tree exactly. See the [release-control decision record](decisions/release-control-rollback-drill.md), docs/ci.md, .github/workflows/tests.yml, and .github/scripts/ci_tests.py. |
| Offline Infrastructure Phase exit record | docs/offline-infrastructure-phase-exit.md |
| Proposal grounding | docs/grounding.md, docs/decisions/source-interpretation-sprint-1-adrs.md |
| Semantic review | docs/semantic-review.md, docs/decisions/source-interpretation-sprint-2-adrs.md |
| Reasoning envelope | docs/reasoning-envelope.md, docs/decisions/source-interpretation-sprint-2-adrs.md |
| Governed Source Interpretation Phase exit record | docs/governed-source-interpretation-phase-exit.md |
| Governed reader path | docs/reader-path.md, docs/decisions/reader-path-sprint-1-adrs.md, docs/decisions/reader-path-sprint-2-adrs.md |
| Governed Reader Path Phase exit record | docs/governed-reader-path-phase-exit.md |
| Source datasets (Layer 1) | docs/source-datasets.md, docs/decisions/source-dataset-sprint-1-adrs.md |
| Source Dataset Provenance Phase exit record | docs/source-dataset-provenance-phase-exit.md |
| Dataset-reader composition guard | tests/test_dataset_reader_composition.py, docs/source-datasets.md |
| Windows expected-skip gate | docs/ci.md, .github/scripts/ci_tests.py |

## 10. Keeping this file current

- ChatGPT updates sections 6 and 7 in every sprint closeout PR.
- Claude checks the update during review.
- Sections 1 to 5 and 8 change only by owner decision.
- Update the "Last updated" line with the date and the main commit.

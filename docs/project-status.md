# Project status and known limitations

Recorded: 2026-11-04  
Scope: approved Phase 1 documentation handoff for Ibmcleaner/Ripley-1.

## Milestones

| Milestone | Status and evidence basis |
|---|---|
| Phase 0: Inventory & Salvage | COMPLETE, per owner; prior inventories are not re-audited or imported by this change |
| Phase 1 architecture decisions | COMPLETE, per approved owner handoff following reported Copilot/Claude review |
| Phase 1 documentation | Captured in this documentation branch; merge status is tracked by the pull request |
| Phase 2 implementation | NOT STARTED |
| Phase 6A ADR-010 | COMPLETE (PR #11, main a7cbfd2) |
| Phase 6B + 6C | ACCEPTED (mock transport only; PR #12, PR #15) |
| Phase 6D-prep (packet + runner, mock-only) | ACCEPTED (mock-only; PR #17) |
| Phase 6D live pilot | ACCEPTED by owner 2026-11-27 after bounded Dispatch #3; no further dispatch authorized |
| Phase 6D dispatch #1 | auth_rejected (failed_after_send); cause: abbreviated credential stored; remediated; no further dispatch authorized |
| Phase 6D credential check #1 | HTTP 200, model available; dispatch #2 not authorized |
| Phase 6D dispatch #2 | invalid_request (HTTP 400, failed_after_send); request schema fix required; no further dispatch authorized |
| Sprint 5 — output schema + provider error diagnostics | ACCEPTED (mock-only; PR #27) |
| FI-001 — dispatch #2 HTTP 400 root-cause analysis | Historical schema defect PROVEN; live recovery OBSERVED ONCE through Dispatch #3; historical cause INFERRED, not directly confirmed. Provider could not retrieve historical error. No further diagnostic/provider call required for this historical pilot |
| Phase 6D dispatch #3 | Completed once, sent, validated, governed task APPROVED; authorization CONSUMED; Stage 6D owner accepted |
| Stage 6E | ACCEPTED BY OWNER 2026-11-27 under ADR-010 revision 12; documentary field-level grade explicitly accepted; final repository acceptance complete (PR #63 merged) |
| Phase 6 / Foundation Exit | Phase 6 CLOSED AND MERGED 2026-11-27; final repository acceptance complete (PR #63 merged); Foundation Exit RELEASED BY OWNER; Foundation Exit itself authorized no Milestone 2B, NFL Worker/agent implementation or provider activity |
| Milestone 2A | ACCEPTED AND CLOSED by owner; repository reconciliation merged through PR #68. Category A R2 23 expected answers OWNER APPROVED; B-R&D PASS — bounded private mapping/format realism only; B-PRODUCTION NOT CLEARED (hard production gate). See docs/nfl-milestone-2a-domain-package.md and docs/ripley-2a-option-b-addendum-2026-12-01.md. APPROVE ALL+ date UNRESOLVED — NOT GUESSED. Stage 2B-A ACCEPTED AND CLOSED through owner merge of PR #71; independently reviewed offline Player Availability logic and bounded nflverse mapping proof only; no production-provider reliance established. Stage 2B-B ACCEPTED AND CLOSED upon owner merge of PR #73 as the bounded fictional inline Player Availability hosting proof only. Governed executions 25/25, direct/governed equivalence 25/25 exact, Category A 23/23 STRICT PASS, and hosted and independent exact-head regression PASS. Core unchanged, no new Worker registration, and no real or private data in the proof. B-PRODUCTION remains NOT CLEARED. SportsDataIO capture remains separate private owner-local research outside Ripley runtime. New Worker registration, live acquisition in Ripley, production use, database and agent implementation remain outside this release; generic infrastructure CLOSED |
| Cyrus Engineering Doctrine v1 | ACCEPTED by owner 2026-11-19 (docs/architecture/cyrus-engineering-doctrine.md). A standard for future ADRs and engines. Adoption does not certify that Ripley conforms; no Ripley runtime requirement is created by this document |
| Sprint 6 — offline dispatch identity preflight | ACCEPTED (PR #31, merged fa44976). Offline only; Linux 185/0 skips, Windows 185/4 skips, preflight 12 of 12 matched. Passing it does not authorize dispatch or establish provider acceptance |
| Sprint 7 — offline capture receipt (ADR-011) | ACCEPTED (PR #34, merged 86012c8). Offline, local-file intake only. Linux 202/0 skips, Windows 202/4 expected skips, focused capture tests 17/17. No network acquisition, no provider activity |
| SportsDataIO weekly injury reader | PR #75 merged the offline SportsDataIO weekly injury reader and its fictional proof. The reader uses caller-supplied captures. Private owner-local SportsDataIO research remains outside Ripley runtime, GitHub and CI. B-PRODUCTION remains NOT CLEARED. See docs/sportsdataio-injury-reader-fictional-proof.md |
| SportsDataIO game association and partition | Upon owner merge of PR #76, the accepted fictional proof covers game association with the owner-approved bye rule, league-wide partitioning, and per-game assembly, all outside Ripley runtime. |
| SportsDataIO game history | PR #77 merged the independently accepted SportsDataIO Game History V1-R1 fictional proof. It assembles per-game histories from accepted captures using one shared schedule snapshot and the existing Stage A rules. Status is PARTIALLY VERIFIED (fictional only). B-PRODUCTION remains NOT CLEARED. |
| Option C offline reporting | Upon owner merge of PR #85, Ripley One publishes the independently accepted Option C reporting proof. Status is PARTIALLY VERIFIED (fictional only). See [the decision record](decisions/option-c-offline-fictional-proof.md). B-PRODUCTION NOT CLEARED. |
| Restricted evidence-fed Worker environment | Upon owner merge of PR #86, Ripley One publishes the independently accepted fictional launch proof. Status is PARTIALLY VERIFIED (fictional only). See [the decision record](decisions/restricted-worker-environment.md). B-PRODUCTION NOT CLEARED. |
| Registered Availability History Worker | Upon owner merge of the History Worker pull request, Ripley One publishes the independently accepted governed Option C history proof for one game. Status is PARTIALLY VERIFIED (fictional only). D1 uses manifest response-received time. D4 is closed for current Workers within the existing limits. Independent nested-output validation remains open. See [the decision record](decisions/availability-history-worker-fictional-proof.md). B-PRODUCTION NOT CLEARED. |
| Player Availability Rule Change Bundle | Upon owner merge, Ripley One publishes the independently accepted fictional rule attribution, supplier-assigned Probable behavior, and closed nested structural validation on three availability adapters. Robert approves the rule table before merge. Category A R2 stays frozen and R3 adds rule IDs. Status is PARTIALLY VERIFIED (fictional only). See [the decision record](decisions/player-availability-rule-bundle.md). B-PRODUCTION NOT CLEARED. |
| History Worker evidence policy and replay | Upon owner merge, Ripley One publishes a second History Worker policy label and a same-ledger output replay proof under fictional fixtures. Status is PARTIALLY VERIFIED (fictional only). Real-run requirements are listed in [the decision record](decisions/availability-history-evidence-policy-and-replay.md). B-PRODUCTION NOT CLEARED. |
| First registered Availability Worker | Upon owner merge of PR #80, Ripley One publishes the independently accepted fictional proof of the first registered deterministic Availability Worker, limited to one week and four captures. D2 and D3 were owner-authorized. D1, D4, and independent runtime validation of nested fields remain open. See [the decision record](decisions/evidence-fed-worker-fictional-proof.md). B-PRODUCTION NOT CLEARED. |
| Sprint 8 — advisory CI on pull requests | ACCEPTED (PR #36, merged ddb23be). One advisory Linux check: full suite, pinned SDK, zero skips, disposable copy. Independent reproduction 202 run / 0 skips; hosted runs 1 and 2 green. Not a merge gate; no secrets; no provider activity |
| Sprint 9 — capture and CI runner corrections | ACCEPTED (PR #38, merged 697680b). Seven known items from Sprints 7 and 8 corrected; no new capability. Linux 206/0 skips, Windows 206/4 expected skips, focused capture tests 21/21; seven mutation checks detected. Capture is sequential-only. Advisory CI; no provider activity |
| Sprint 10 — Snapshot-to-capture linking (ADR-012) | ACCEPTED (PR #40, merged aca9d4d). Capture references on the Snapshot, verified before every worker attempt; local workers only; task key unchanged. Linux 231/0 skips, Windows 231/4 expected skips, focused link tests 25/25; fifteen mutation checks detected; provider pins unchanged. Completes the engineering exit gate of the Offline Infrastructure Phase; the phase itself closes only with the owner-merged phase-exit record |
| Ripley One Offline Infrastructure Phase | Exit record: docs/offline-infrastructure-phase-exit.md. Exit gate conditions 1 to 6 satisfied; condition 7 and formal acceptance are the owner's merge of that record. Not production readiness, provider readiness or modeling readiness. Dispatch #3 remains paused and unauthorized |
| Governed Source Interpretation Phase, Sprint 1 — proposal contract and grounding validator (ADR-013) | ACCEPTED (PR #43, merged 4e10661). Deterministic grounding of hand-written proposals against captured bytes. Linux 285/0 skips, Windows 285/4 expected skips, focused grounding tests 54/54; twenty-nine mutation checks detected. Grounded is not semantically accepted. No model, provider, network or agent; not part of the Core flow |
| Governed Source Interpretation Phase, Sprint 2 — semantic review record and bounded reasoning envelope (ADR-014, ADR-015) | ACCEPTED (PR #45, merged 2a4d606). Human semantic review bound to exact grounding evidence; fixed attempt, size, deadline and budget limits recorded offline. Linux 351/0 skips, Windows 351/4 expected skips, semantic review 33/33, reasoning envelope 33/33; fifty-two mutation checks detected. No model, provider or network; nothing is executed; no authentication; no spending authorized. Sprint 2 is closed by the owner's merge of the phase exit record |
| Ripley One Governed Source Interpretation Phase | Exit record: docs/governed-source-interpretation-phase-exit.md. Exit gate conditions 1 to 5 satisfied; condition 6 and formal acceptance are the owner's merge of that record. Not production readiness, provider readiness or modeling readiness. No source reader, model or agent exists. Dispatch #3 remains paused and unauthorized |
| Governed Reader Path Phase, Sprint 1 — reader contract and deterministic isolated reader (ADR-016) | ACCEPTED (PR #47, merged 1374b2f). A deterministic reader Worker receives verified captured bytes in the isolated process and returns observations; Core sets the producer, reserves and closes the envelope attempt, grounds the proposal and holds the task for human semantic review. Linux 396/0 skips, Windows 396/4 expected skips, focused reader tests 45/45; forty-nine mutation checks detected. No model, provider or network; no path to approval yet. Sprint 1 is closed by the owner's merge of its closeout pull request |
| Governed Reader Path Phase, Sprint 2 — reader semantic release and explicit owner approval (ADR-017) | ACCEPTED (PR #49, merged faeabd3). A person releases a grounded, independently reviewed reader proposal; Core derives the approval scope and holds it for the owner; the owner approves or rejects by a separate explicit act. A negative semantic review blocks the task. Linux 428/0 skips, Windows 428/4 expected skips, focused release tests 32/32; fifty mutation checks detected on both ledgers. No model, provider or network; approval authorizes no downstream action. Sprint 2 is closed by the owner's merge of the phase exit record |
| Ripley One Governed Reader Path Phase | Exit record: docs/governed-reader-path-phase-exit.md. Exit gate conditions 1 to 6 satisfied; condition 7 and formal acceptance are the owner's merge of that record. Not production readiness, provider readiness or modeling readiness. Deterministic reader only; no model or agent exists; approved readings have no consumer. Dispatch #3 remains paused and unauthorized |
| Source Dataset Provenance Phase, Sprint 1 — immutable source membership (ADR-018) | ACCEPTED (PR #53, merged 8a3c331). One new record kind, `source_dataset`, records an exact, task-independent membership of capture receipts; a read-only check rebuilds and verifies it from the ledger and the stored bytes. Verification is an integrity result only. Linux 450/0 skips, Windows 450/4 expected skips (owner-reported), focused source dataset tests 22/22; thirty mutation checks detected on both ledgers under the owner-approved revised SM19 (the original SM19 survived because of a mutation-specification defect; production code unchanged). Sequential single-writer use; at most 16 members; no time claim, name or lineage; no consumer. No model, provider or network. Sprint 1 is closed by the owner's merge of the phase exit record |
| Ripley One Source Dataset Provenance Phase | Exit record: docs/source-dataset-provenance-phase-exit.md. Exit gate conditions 1 to 6 satisfied; condition 7 and formal acceptance are the owner's merge of that record. Layer 1 only; Layer 2 is deferred and not automatically next; a source dataset has no consumer. Not production readiness, provider readiness or modeling readiness. Dispatch #3 remains paused and unauthorized |

## Maturity vocabulary

These labels describe different evidence states; one does not automatically imply another.

| Label | Meaning in project documentation |
|---|---|
| PLANNED | Intended future work without an implementation claim |
| DESIGNED | Documented architecture/contracts; not proof of runtime behavior |
| RECOVERED | Located historical material; requires assessment before reuse |
| IMPLEMENTED | Actual code exists for the stated scope; no automatic test or readiness claim |
| TESTED | Specific verification was performed with recorded results and limitations |
| PRODUCTION VALIDATED | Evidence supports the stated behavior in the defined production environment |

Current Ripley architecture and conceptual contracts are **DESIGNED**. Future extension capabilities remain **PLANNED** except for the architectural guardrails documented here. No component is promoted to IMPLEMENTED, TESTED, or PRODUCTION VALIDATED by this handoff. Phase 0 completion does not make recovered code production-ready.

## Known limitations and deferred detail

- No production code, executable skeleton, runtime tests, deployment, or production validation is included.
- Conceptual fields are not executable schemas. Types, serialization, persistence, retention, identifier formats, and migration details are unspecified.
- Lifecycle states, dependency execution semantics, retry/recovery mechanics, worker selection, and cost-ceiling enforcement are not defined here.
- Complete Validation, Review, Decision, Prediction, Outcome, Grade, and Classification contracts are not supplied in this handoff.
- Concrete independence enforcement for validation, approval authority, and security-policy enforcement remain unspecified.
- Materiality criteria and domain grading rules require domain-specific design outside Core.
- RAG, controlled learning, debugging/reliability, postmortem automation, model governance, and live-event monitoring are not implemented.
- This documentation does not claim historical model accuracy, backtest performance, operational reliability, or test results.
- The owner reports the Copilot/Claude architecture review; their underlying review artifacts are not included.

These are explicit documentation boundaries, not silently resolved design choices.

## History and handoff record

The repository was inspected before this documentation change. At inspection, main contained only README.md at initial commit `9b8b5cb93efa129e002d2fc7c5549d1b2400bb4f`; there were no open pull requests and no repository instruction files.

This change preserves that parent history, expands the README, corrects its leaked ampersand HTML entity in the same documentation commit, and adds the architecture, conceptual contracts, ADRs, and this status record. No other Cyrus repository is in scope.

Future work should document actual decisions, implementation, tests, failures, debugging, postmortems, lessons, improvements, demonstrations, and limitations as they occur. Protect secrets, credentials, personal information, and sensitive system details. Preserve useful failures and their resolutions.

Microsoft Copilot maintains architecture continuity. ChatGPT supports approved GitHub documentation and independently raises technical concerns with reasoning and alternatives; it must not silently redesign Ripley.

Note (2026-11-20): role statements above reflect 2026-11-04. Current roles are in docs/PROJECT_STATE.md section 4.

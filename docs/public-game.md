# Sprint 2 · One public game

**PARTIALLY VERIFIED. B-PRODUCTION NOT CLEARED.** Robert approved [ADR-020](decisions/agent-loop-public-data-adr.md) on 2026-12-28 at 7:03 PM Central. Approval authorizes no run. Each run requires Robert’s separate authorization naming the game.

PR #102 passed offline tests and the owner Windows check. Claude also tested saved public copies with simulated replies. The live public-data grade, Robert’s inspection of the real result and his decision are still outstanding. See [verification evidence](PROJECT_STATE.md#sprint-2-closed-items).

## Evidence boundary

The operator uses the reviewed archive and independently pinned manifest digest. The private console verifies the manifest and every listed file before publishing one complete package. Archive size checks still apply. Unlisted files contribute only to the preflight count UNLISTED_IGNORED. Their contents are never opened or stored. Duplicate listed names and duplicate manifests remain refusals. It reads ZIP members directly, requires unique names and Drive IDs, and checks the declared Central time against the title and UTC retrieval minute. Drive creation time remains a separate cross-check. The archive is an owner-supplied input. Copies, detailed results and the self-contained view stay private. Never paste them into an issue or chat.

Public injury CSVs must have the exact v1 header. The reviewed range is 2026–2027 for the 2026 regular season. Extraction keeps the original matching CSV record bytes and a mapping to logical row numbers with the header counted as row 1. Schedule extraction uses only the nine [identity fields](shared-evidence-contract.md#public-game-reference). The game must be unique for each team and week. Its Eastern kickoff literal and UTC cutoff are both retained. Reject missing spring times and repeated autumn times. Exclude post-cutoff copies with AFTER_CUTOFF. No source time is invented.

Uncompressed input is limited to 256 MiB in aggregate and the existing 10 MiB per-file limit. Each captured object must fit the existing 1 MiB evidence limit. Source Dataset v1 holds the package manifest, the projected schedule row and up to 14 distinct injury slices. Equal slices share one member. The manifest retains each original copy's retrieval time, name, digest, size and row references. TOO_MANY_MEMBERS refuses overflow. A private refusal record retains a fixed cause on build failure. Staging, the capture store and the ledger are all under the private research folder.

The approved operator uses a trusted local, unsynchronized folder. The console checks local storage, known sync locations, repository ancestry and links. No filesystem check proves the absence of third-party synchronization. A Windows file lock serializes console actions. The owner keeps the existing private bounds and reservation store. This workload supplies no setup or reset action.

## Decisions and time

Fixed code compares each identified subject's observations within this game and field. First observed means the earliest admissible retrieval of the exact value, including a return to a previous value. A disappearance leaves history and two explicit missing results. Blank identifiers never join. A blank field has no value. No participation is inferred for another day.

Only eligible latest fields reach the broker. Each stage receives one field for an opaque subject with a source pointer, digest and times. Descriptions are display-only source wording. Closed model replies follow the registered Collector, Reviewer and Manager path in the restricted subprocess. The gate rereads the verified capture and applies the exact six-literal map. A mismatch is terminal even if the Manager requests another source. Other retryable failures have no alternate. SOURCE_TIME_UNKNOWN stays diagnostic under public-injury-v1.

The Worker registry selects a stage policy only for the public-injury-v1 domain version. Unregistered versions retain the existing owner approval path. The coordinator binds the registered Worker, adapter, run, dataset, item and capture before Core execution. Validated stages wait for the gate. Each completed stage gets one typed stage_release linked to the disposition and Evidence. Ledger and SQLiteLedger derive policy_released without adding a general transition or making an owner approval. Only the pending run decision accepts Robert's final choice. The view identifies the run and exposes the original values, provenance and earlier sightings. A decision requires the matching local view. The fictional replay and approval path continues unchanged.

The owner supplies the duration and authorizes one interactive start before kickoff. The preflight reserves nothing. Bound at most three broker calls per eligible field. Every attempted send must pass the existing reservation check. The monotonic deadline is checked before items, stages and sends. Discard late replies, retain their reservations, preserve completed results and mark unfinished items RUN_TIME_EXCEEDED. A socket timeout cannot establish a maximum wall-clock overrun. P3 discloses the measured overrun in seconds and the private report identifies each unfinished item.

P1 rereads the cited source with an independent lookup. P2 compares the complete target set against final dispositions. P3 checks reservation accounting, elapsed time and explicit cutoffs. P4 fails if the run stops early for any reason except the owner’s time limit. STOPPED reports the first stopping code or NONE. A later timeout cannot erase an earlier failure. PASS requires P1 through P4. Unresolved counts are reported by reason. The grade measures fidelity and accounting, without claiming completeness of the source. A new evaluation always requires fresh authorization.

When the console next opens the package, it writes one INCOMPLETE report with RUN_INTERRUPTED for each run lacking a report. The preflight prints PRIOR_RUN_INTERRUPTED with the cumulative number for that package. Reservations remain charged. No owner decision is created for an interrupted run. Recovery never resumes work or authorizes another run.

## Offline evidence

The suite in `tests/test_public_game.py` uses `tests/fixtures/public_game/v1` and a simulated transport. No real rows, live credentials or network calls are required.

| Cases | Test methods or scope |
|---|---|
| R1–R3 | test_r01_practice, test_r02_designation, test_r03_both_fields |
| R4–R7 | test_r04_r05_structural_blanks, test_r06_exact_unsupported, test_r07_mismatch_terminal_for_every_action |
| R8–R11 | test_r08_revisions_and_return_to_a_prior_value, test_r09_first_observed_deduplication, test_r10_no_carry_from_earlier_only, test_r11_cutoff |
| R12–R15 | test_r12_manifest_and_member_integrity, test_r13_header_order, test_r14_absent_or_ambiguous_schedule, test_r15_identity_only |
| R16 | test_r16_late_reply_charged_and_discarded, test_r16_deadline_between_reservation_and_send, test_r16_late_manager_does_not_accept |
| R17–R19 | test_r17_unknown_source_time, test_r18_description_never_dispatched, test_r19_no_name_join. Existing Sprint 1 D4 and D4b remain in the full suite. |
| R20 | test_r20_policy_release_and_owner_decision, test_r20_scope_and_release_integrity and existing other-Worker regression tests |
| R21 | test_r21_private_boundary_and_display and simulated owner-console checks |
| P1–P3 | test_p1_p2_p3_independent_failures and R16 tests |
| C1 / P4 | test_c1_transport_and_execution_stops_fail_p4, test_c1_normal_and_time_limit_stops |
| C2 | test_c2_fifth_call_interruption_recovered_once |
| C3 | test_c3_core_and_storage_are_policy_neutral, R20 and Sprint 1 test_d1_governed_replay_after_restart |
| C4 | test_c4_only_pinned_members_are_read, test_c4_duplicate_listed_name_and_manifest_refused and R12 |

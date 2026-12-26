# Ripley One — Milestone 2A controlled-answer approval and owner decisions

Status: PROPOSED DOCUMENTATION FOR INDEPENDENT REVIEW — NOT PUBLISHED.
Owner: Robert Legorreta, Cyrus Forge Systems, LLC.
Decision dates: November 28, 2026 (domain refinements); December 1, 2026 (controlled expected-answer approval).

## 1. Controlled expected-answer approval

Owner decision: **APPROVE 23 CONTROLLED EXPECTED ANSWERS**.

The approval applies exclusively to the 23 fictional controlled expected answers in the corrected R2 package, bound to manifest SHA-256 `ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da` (8,296 bytes). Archive: `ripley-2a-controlled-review-r2.zip`, 44,831 bytes, SHA-256 `cf046a82b162167bbc2a03ad7c52311479bc58ed5788e1b67ccaf6a61848a803`. Contract: `nfl-player-availability / version 1`; rubric: `nfl-availability-offline / version 1`. The archive contains 23 fixtures, 23 expected-answer files and one manifest. Claude's reported independent verdict: APPROVE FOR OWNER EXPECTED-ANSWER DECISION.

This external approval record binds the existing bytes without modifying the archive, manifest or answer keys, whose proposal labels describe their status when prepared. Category A is owner-approved at expected-answer level only. No Worker execution or test pass is claimed. Category B remains HOLD. No real NFL data, production nflverse use, provider acquisition, live ingestion, database work, Worker implementation or Milestone 2B is authorized.

## 2. November 28 domain decisions

**Dropped player (F06).** When a player is absent from a later complete comparable report, retain the earlier supported value in observation history only. Current governing status becomes UNKNOWN / no longer listed; the previous status does not continue governing. Do not infer health, inactivity, release, reserve placement or any other cause. Where no observation governs, the governing observation reference and its captured_at are null; retain the later report's capture time in the supporting absence evidence.

**Same-source later reading (F16).** For the same source, player and field, within the same applicable game and comparable observation context, the latest eligible reading captured at or before cutoff governs. Preserve earlier eligible readings in history. No explicit source-authored update relationship is required. A routine same-source change does not require human review. Cross-source disagreement with unresolved relative chronology remains conflict/review; capture order alone does not resolve it. F07 and N01 retain their substantive behavior. Distinct practice dates remain distinct observations.

**Governing-value time display.** Every governing observation carries `captured_at`, meaning when Ripley captured/read that observation. It is not automatically publication time, report-issuance time or source-update time. Use `updated_at` terminology only for a confirmed source-supplied update timestamp with established semantics. nflverse `date_modified` remains semantically UNKNOWN unless NV-04 is separately resolved. Capture-time precedence within the same source does not prove upstream publication chronology.

**F16 addition.** Controlled same-source later eligible reading without explicit update relation: two different literal values for the same fictional player and field, both captured by cutoff, with unambiguous capture order. Later reading governs with its captured_at; earlier reading remains history; no unresolved conflict or routine human review. This proves contract behavior if a future evaluation passes, not actual NFL history, upstream publication timing or nflverse revision retention. The controlled set is F01–F16 and N01–N07.

## 3. Claude's nonblocking R2 documentation notes

**Note 1 — flag comparison.** For exact comparison, flag identity is established by stable flag code and relevant attribution. Free-text explanatory reason text is explanatory unless the controlling specification explicitly makes exact reason text normative. This addresses F06's explanatory sentence without changing R2 or relaxing STRICT PASS.

**Note 2 — F12 auxiliary representation.** F12's auxiliary `early_only_supported_values` block retains the earlier R1 item shape. Its values were independently reviewed as correct. Align that auxiliary representation only at the next answer-key version or later approved maintenance point. Do not change the approved R2 files in this assignment.

## 4. Preserved governance

Inactive-list extraction remains excluded from the first Worker. Each cutoff is game-specific and may never exceed scheduled kickoff. STRICT PASS remains controlling: every required case must meet its approved expected result; no partial-credit milestone pass. Controlled evidence does not establish real-source mapping. Category B remains HOLD pending source-rights/provenance reconciliation. Milestone 2A remains ACTIVE; Milestone 2B remains NOT AUTHORIZED. Generic infrastructure remains closed. No publication or implementation is authorized by this record.

Original APPROVE ALL+ decision date: UNRESOLVED — NOT GUESSED. MISSING DATE — OWNER/CHAIR RECORD REQUIRED. Do not infer from PR, merge, artifact or surrounding conversation dates.

Status annotation (2026-12-26): December 24 owner disposition: original decision date unrecoverable, not inferred; item closed. See docs/nfl-milestone-2a-domain-package.md.


## 5. Publication boundary

Independent review of this exact documentation wording is required before repository publication. Reconcile affected domain-package wording with these owner decisions at a separately authorized publication step; do not modify the approved R2 answers or manifest. No repository edit, branch or PR is part of this assignment.

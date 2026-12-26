# Ripley One — Milestone 2A Option B owner-decision addendum

Owner: Robert Legorreta, Cyrus Forge Systems, LLC.
Decision date: December 1, 2026.
Decision: **OPTION B — DRAFT INQUIRIES**.
Publication baseline: `3e7d8c3db645437d2b738319f0c1583b2c426e8e` (PR #67 merge).

## Controlling evidence and exit boundary

The independently reviewed 5,584-byte [controlled-answer owner-decision record](ripley-2a-controlled-answer-owner-decision-2026-12-01.md), SHA-256 `f9d2605c38501d5b8a4353f7a277b39e0b224674daeb6a8f64a7004da58e9356`, is retained byte-for-byte. Its earlier publication-boundary language describes the assignment under which it was prepared; this separate owner decision authorizes bounded documentation publication only.

Category A is OWNER APPROVED at expected-answer level: Robert accepted 23 fictional controlled expected answers bound to R2 manifest SHA-256 `ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da`. The R2 archive and its 23 answer keys remain unchanged. No Worker execution or evaluation pass is claimed.

## Reconciled owner decisions and exit

The earlier Option B single Category B gate is superseded by APPROVE CATEGORY B TWO-GATE MODEL. Owner decisions: APPROVE 23 CONTROLLED EXPECTED ANSWERS; OPTION B; APPROVE CATEGORY B TWO-GATE MODEL; APPROVE BOUNDED NFLVERSE R&D ACQUISITION AND REVIEW PLAN; APPROVE ONE RECOVERY RETRIEVAL FOR VERIFICATION ONLY (completed successfully); MILESTONE 2A — ACCEPTED AND CLOSED.

2A completed source-neutral correctness and evidence boundaries for the first NFL Player Availability Worker: domain contract, 23 approved controlled answers, STRICT PASS, cutoff/kickoff protection, dropped-player and same-source later-reading behavior, conflict and missing-data rules, provenance/evidence semantics, Category A acceptance, two-gate model and bounded B-R&D mapping evidence. No successful Worker execution, 2B authorization, production nflverse clearance, commercial deployment, production provider selection or live ingestion is implied. Original APPROVE ALL+ date UNRESOLVED — NOT GUESSED.

Status annotation (2026-12-26): December 24 owner disposition: original decision date unrecoverable, not inferred; item closed. See docs/nfl-milestone-2a-domain-package.md.


B-R&D: bounded private/offline research clearance; PASS for the accepted research sample only. Controlled fixtures cannot substitute for real mapping evidence. B-PRODUCTION: NOT CLEARED; separate hard gate before live production acquisition, production pilots, customer-facing provider-data use, commercial deployment, long-term production dependency or production claims based on the provider. Passing B-R&D never implies B-PRODUCTION clearance.

Milestone 2B remains NOT AUTHORIZED. Future release must define exact repository baseline, bounded implementation scope, permitted files, source/evidence boundary, tests, STRICT PASS, independent review and owner acceptance/merge gate. Game-specific cutoff no later than kickoff and inactive-list exclusion remain controlling. No new acquisition authorized.

## B-R&D completion evidence

Classification: NON-PRODUCTION RESEARCH / ENGINEERING EVIDENCE
Purpose: MAPPING / FORMAT REALISM ONLY

Claude's independent review of non-reconstructive evidence: PASS (extractor summary, verifier Run 1, verifier Run 2 and recovery account). B-R&D PASS — bounded research evidence, MAPPING / FORMAT REALISM ONLY.

Tools used (neither tool is committed to the repository):

| Tool | Bytes | SHA-256 |
|---|---:|---|
| extract_nflverse_research_sample_v2.py | 18,415 | 095d11397e70734437c1aee5ac707b1fcf286d7b2ce3d668f21c178f2bce1df7 |
| verify_nflverse_research_sample_v2.py | 17,064 | e550b37b0cc0b804165333858a1ded06df670e4573e372c5faac242df77562ce |

Parent retrievals: 2 — accepted. Retrieval 1 was the authorized B-R&D acquisition and produced the bounded subset and immutable initial manifest. The temporary parent was deleted before independent verifier Run 1 actually occurred. Apparent PASS lines manually entered afterward were shell-echoed text and were rejected as evidence. Read-only recovery inspection established that Run 1 and Run 2 logs were missing.

Under the separate owner decision APPROVE ONE RECOVERY RETRIEVAL FOR VERIFICATION ONLY, retrieval 2 obtained the same named parent solely to verify the already-created subset. The extractor was NOT rerun; the subset and manifest were NOT regenerated.

| Parent retrieval | Filename | Bytes | SHA-256 |
|---|---|---:|---|
| 1 | injuries_2025.csv | 696,006 | 873ca1606dd575bd01152508a243ef6b3a0f8f97b90b707217e62ee8c7ceb735 |
| 2 | injuries_2025.csv | 696,006 | 873ca1606dd575bd01152508a243ef6b3a0f8f97b90b707217e62ee8c7ceb735 |

Parent identities MATCH. Verifier Run 1 passed against retrieval 2. Only after Run 1 PASS was the recovery parent deleted. Verifier Run 2 confirmed parent path ABSENT and unchanged subset identity. No recurring acquisition was performed or authorized.

Retained sample: 2 records / 2 distinct non-missing gsis_id players. Eligible filter population: 4 rows / 4 distinct non-missing gsis_id players. Observed bounded shapes: 2 distinct non-missing practice_status values; missing report_status shape PRESENT; non-missing secondary-injury shape ABSENT. Secondary-injury columns existed in the parent and sample structure, but the bounded eligible/retained evidence contained no non-missing secondary-injury value. Secondary-injury mapping is NOT exercised by this real sample; it remains governed by controlled-domain evidence.

The verified parent header contained 16 columns, including season_type, first_name and last_name. Raw missing representation observed in bounded eligible/sample data: empty cells; literal NA count zero. No source values are disclosed.

| Approved non-reconstructive identity | Bytes | SHA-256 |
|---|---:|---|
| Retained private subset | 425 | 672d3cf42547e8200b178c0ae19d7d30fd100fb5c86d1cf958c4a8bd5ebbab67 |
| Immutable private initial manifest | 3,985 | ce801b5027cac786b22b4d4bf8dd4032b245999b903564e512c9878761596718 |
| Run 1 log | — | df6c05d65e7c6f300ed51c5db65918ce07e01160a397385dc111e24f12609a85 |
| Run 2 log | — | f43eac445f7af9c2848dfd155c1975229b3d229b7c3689cf9d593abfd81e0b25 |

Mapping of a bounded real nflverse sample was verified locally by owner-executed checks authored by an independent reviewer. Actual source content was not examined by Claude, ChatGPT, or Copilot. Research evidence only.

Actual source content examined: Claude NO; ChatGPT NO; Copilot NO. These are reported owner-executed evidence identities, not independent inspection of private bytes by this author.

Limitations: no official-report accuracy, source completeness, update latency, original publication time, historical revision retention, per-day practice history, pre-kickoff knowledge, prospective prediction validity, representativeness of two records (maximum sampling bound five), current-season schema equivalence, production-source approval or commercial-source clearance established. The date_modified column was absent from the header of the parent CSV used for this bounded sample. This is a finding about that file only; no equivalent was fabricated and it is not evidence about other seasons or releases. date_modified semantics remain UNKNOWN generally; the provider-neutral domain contract is unchanged. Retrospective mapping evidence is not ordinary cutoff-eligible evidence absent independently supported pre-cutoff availability.

Private boundary: never commit the subset CSV, private manifest contents, real player rows, names, GSIS IDs, injury descriptions, reconstructive excerpts or private local evidence files to GitHub. Only approved non-reconstructive identities/results above may be published.

Provider-specific boundary: nflverse CSV reader/mapping, columns, GSIS namespace binding, raw missing representations, timestamp extraction, source row locators, registration and real-source mapping evidence. Provider-neutral: domain observation contract, cutoff/eligibility, missing-state semantics, observation history, supersession, conflict handling, human-review rules, provenance requirements, controlled evaluation and STRICT PASS. A future provider's format alone does not change the domain contract.

## Source rights and existing Cyrus workload

Current public [nflverse organization material](https://github.com/nflverse) states that the majority of release datasets are broadly CC BY 4.0, identifies exceptions separately, permits commercial use from nflverse's perspective subject to applicable license and attribution obligations, and disclaims warranty/legal responsibility. This strengthens the published licensing evidence. It does not identify the private upstream injury API/operator, establish the complete upstream permission chain, or establish clearance for every intended Ripley commercial use. NV-01, NV-02, NV-03 and NV-07 remain PARTIAL; NV-04 OPEN, NV-05 PARTIAL, NV-06 OPEN and NV-08 OPEN carry forward unchanged. No B-PRODUCTION clearance follows from the licensing statement alone.

KNOWN OPEN SOURCE-RIGHTS / PROVENANCE QUESTION: the same unresolved upstream-rights question applies to the existing Cyrus touchdown/passing-yards workload's nflverse injury source (repository `Ibmcleaner/cyrus-nfl-analytics`, historical commit `715d5c66c038857419efcbc5c847fd311f0c7621`, `weekly_props.py`, blob `36ce8d033d538a1726c67030c78c9ab07cc773ba`). This is a recorded source question, not a Ripley blocker independent of the existing source-rights questions, not a finding of unlawful use, and not authorization to audit or modify the historical workload.

## Inquiry boundary

Historical drafting authorization was superseded by owner-submitted inquiries. SportsDataIO: OWNER INQUIRY SUBMITTED; first reply received; owner-authorized follow-up submitted; COMMERCIAL CANDIDATE — FOLLOW-UP PENDING. Sportradar: OWNER INQUIRY SUBMITTED; COMMERCIAL CANDIDATE — RESPONSE PENDING at last owner report. No account/trial/purchase created as part of either inquiry. nflverse: NOT CONTACTED. Vendor responses are future B-PRODUCTION evaluation input, not 2A acceptance or provider selection. No private correspondence or personal contact details recorded. No additional contact, acquisition, Worker/adapter implementation, database work, Foundation reopening or Milestone 2B authorization granted.

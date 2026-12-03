# Milestone 2B prerequisite — Category A R2 evidence and acceptance oracle

PR #70 published the evidence and acceptance oracle only, without implementation authority. Milestone 2A is ACCEPTED AND CLOSED. Stage 2B-A is now separately OWNER AUTHORIZED for the offline rules and mapping proof; the exact corrected Round 1 candidate is submitted in a Draft PR, NOT YET ACCEPTED. Stage 2B-B is NOT AUTHORIZED. B-R&D is PASS for bounded mapping/format realism only; B-PRODUCTION NOT CLEARED. No registered Worker or runtime integration is authorized.

## Frozen corpus and approval

Source: `ripley-2a-controlled-review-r2.zip`, 44,831 bytes, SHA-256 `cf046a82b162167bbc2a03ad7c52311479bc58ed5788e1b67ccaf6a61848a803`. The extracted corpus at `fixtures/nfl-availability/category-a-r2/` consists of manifest.json (8,296 bytes, SHA-256 `ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da`), 23 fictional controlled fixtures F01–F16/N01–N07 and 23 separately approved expected answers. All 46 manifest member identities and 23 case pair bindings must match. The archive itself is not committed. Scoped Git attributes disable text conversion for this corpus; the JSON files must never be reserialized or normalized.

External owner approval of the 23 expected answers is bound to the above manifest, recorded in [the reviewed owner-decision record](ripley-2a-controlled-answer-owner-decision-2026-12-01.md). Historical preparation-state labels including proposal wording and owner_approved: false are preserved byte-exact; they do not negate the later external approval. This is Category A only, not actual NFL history.

## Independent comparator

`tests/availability_acceptance_comparator.py` (availability_acceptance_comparator / version 1), 27,329 bytes, SHA-256 `22e639408fd4968516593d2480025c0c93a9b167b725ac6cd0f3ea2958ff233f`, authored independently by Claude, standard library only, Python 3.9+. Owner-reported Windows Python 3.14.0 compile PASS and self-test 78 checks, 0 misses, PASS. Frozen comparator semantics; do not modify it for publication. Its self-test is comparator/evidence sensitivity only, NOT Stage A actual-result acceptance.

From repository root: `python tests/availability_acceptance_comparator.py --evidence fixtures/nfl-availability/category-a-r2 --self-test`. The new unittest integrity test checks comparator and manifest identities, exact filesystem population and the unchanged comparator's 78-check self-test, which authenticates member byte counts, hashes and case bindings. It is included by ordinary test discovery without changing CI configuration.

## Controlling comparison rulings

- F06 absence-flag capture-time gap is a known Category A coverage limitation. STRICT PASS does not independently check that capture time on the F06 absence flag. Do not edit R2 or comparator.
- N07 player_evaluation_performed and eligibility_evaluation_performed are normative. For other cases they are optional, Boolean if supplied, and nonnormative unless defined by the approved expected answer.
- The timestamps block is optional for actual results; if supplied it must exactly match the approved timestamp block.
- N03-A, N03-B and N03-C require three independent domain executions assembled by test-harness plumbing into the N03 actual-result structure. Case/subcase identifiers are harness metadata only, never domain behavioral inputs.

## Future implementation separation

Stage A production and result-producing harness must not import the comparator, call reference_actual(), read expected-answer files, generate actual results from expected answers or branch on fixture/case IDs. The independent comparator consumes completed actual-result files outside production execution. Neutral rules must not import/use the source mapper or depend on DAL, Week 1 or the private sample. Reviewer-held fictional perturbations remain outside the frozen corpus and outside STRICT PASS. Exact 23/23 controlled acceptance remains required for the separately authorized Stage 2B-A implementation.

No private real-source rows, private manifest, real mapping values or research utilities are published or used in hosted CI. The sample is mapping/format realism only, not cutoff-eligible historical evidence. No live acquisition, production use, new infrastructure or Stage 2B-B implementation is authorized.

## Stage 2B-A corrected candidate publication status (2026-12-03)

The owner released publication of the exact corrected Round 1 candidate (19,098 bytes, SHA-256 `1f62ecefee39e516c6805bad575ade767234c2a297cafbc14080cb95ce369a81`) on baseline `3e4f54c8e29c3b04314d9b4703e1291993d9307a`. Category A 23/23 STRICT PASS; 37/37 focused tests; Comparator V1 78 checks / 0 misses / PASS. The Chair accepted Claude's independent Linux Python 3.13 regression (500 tests OK, 39 skipped) on the baseline plus the six authenticated files only for publication entry, not final-head regression. Reviewer-held perturbations reported 414 runs, 0 failures. The publication requires green hosted full regression and Claude independent exact-head review and full regression including status-document changes, then explicit owner acceptance and merge. No acceptance or merge is claimed.

The byte-exact candidate document (docs/nfl-availability-2b-a.md) records the earlier local verification and A4 hold as historical context. The subsequent owner/Chair disposition supersedes that hold: Oracle V1's observation-shape expectation lacked the approved C5 value_not_established field; Oracle V2 (verify_nflverse_mapper_private_a4 / version 2, 23,914 bytes, SHA-256 `840c644d66cc44f8af4e1869c6a257a3fabd5d3a2f0c16ce36952b2536eec800`) is owner-reported PASS, exit 0, bound to corrected mapper SHA-256 `64d2afaf3e5b14a2c9a61fdf97c3ac98aff69bca17d475831edd2114c04ab41b`. Neither oracle is published. One implementation correction round consumed; no Round 2 consumed by the oracle correction. No private evidence or source values published, no new acquisition. Real secondary-injury mapping NOT EXERCISED. Vocabulary coverage: 2 of 3 outside current canonical vocabulary; an owner-approved source vocabulary table is a future decision prerequisite before real-data use, not an authorized implementation change. Stage 2B-B NOT AUTHORIZED; B-PRODUCTION NOT CLEARED.

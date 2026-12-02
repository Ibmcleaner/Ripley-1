# Milestone 2B prerequisite — Category A R2 evidence and acceptance oracle

This publication is evidence and acceptance-oracle only. Milestone 2A is ACCEPTED AND CLOSED; Stage 2B-A and Stage 2B-B are NOT AUTHORIZED. B-R&D is PASS for bounded mapping/format realism only; B-PRODUCTION NOT CLEARED. No Worker, adapter, production result generator or runtime integration is included.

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

Stage A production and result-producing harness must not import the comparator, call reference_actual(), read expected-answer files, generate actual results from expected answers or branch on fixture/case IDs. The independent comparator consumes completed actual-result files outside production execution. Neutral rules must not import/use the source mapper or depend on DAL, Week 1 or the private sample. Reviewer-held fictional perturbations remain outside this PR and outside STRICT PASS. Exact 23/23 controlled acceptance remains required in the future separately authorized implementation.

No private real-source rows, private manifest, real mapping values or research utilities are published or used in hosted CI. The sample is mapping/format realism only, not cutoff-eligible historical evidence. No acquisition, production use, new infrastructure or implementation authorized.

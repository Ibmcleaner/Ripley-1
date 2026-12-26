# First agent loop, Part A

PARTIALLY VERIFIED. Fictional records only. B-PRODUCTION NOT CLEARED.

The loop answers one question about one field in one report. It preserves the literal wording and its source even when no fact can be accepted. A positive observation grants no task approval, semantic review, release or authority to score. The original owner gate remains in Core.

## Follow a request

From the checkout root run `python -B -m unittest discover -s tests -p test_agent_loop.py -v`. The tests construct temporary verified captures from the hand-authored responses and evidence in `tests/fixtures/agent_loop/v1/recordings.json`. These simulate model output. No live model generated the recordings. The fixture digest uses LF so a Windows checkout with CRLF runs the same cases.

In `ripley/agent_loop.py`, `run_item` accepts an engine with capture storage, the trusted agent protocol module, a target and one or two packages. A package names a primary capture, optional corroborating captures and recorded collect, review and manage responses. Only the coordinator invokes stages. Each edge is listed in `GRAPH` and each step passes one State forward.

1. Reserve a durable source slot for the item key (game, subject, period, field and UTC cutoff). A single writer may spend two slots total across restarts. A failed or interrupted invocation cannot buy back a slot. An alternate must be a distinct source. A later submission after acceptance needs a new capture with later retrieval and consumes the remaining slot. Both paths retain the earlier evidence. Arrival order confers no precedence.
2. The Collector receives only the primary source. It returns one candidate in the existing field vocabulary, an exact citation, uncertainty and a fixed code. A missing candidate has no value. A pointer outside the supported fields cannot resolve.
3. The independent Reviewer receives the exact candidate and its hash, never a narrative summary. It reads the underlying evidence including other supplied captures. It checks support, citation, identity, timing, period, conflicts and uncertainty. Its decision has its own `agent_review` record. The automatic Core policy review and any human review are separate.
4. The gate independently checks the candidate against the original bytes. Conflicting admissible values take precedence. Otherwise the first structural failure controls, followed by claim and Reviewer failures. The gate retains additional reasons. Both timestamps require offsets, source time cannot exceed retrieval time and neither may exceed cutoff. There is no age threshold or preferred source. The fixture period is supplied explicitly. No natural-language week correction is attempted.
5. The Manager can recommend completion only after acceptance, or request a distinct alternate on a retryable issue with a slot left. A valid alternate request without a package returns ALTERNATE_UNAVAILABLE. A disallowed transition returns UNRESOLVED with ACTION_NOT_ALLOWED. An undeclared tool or output field is rejected before further action. The terminal record is `agent_disposition`. A structural failure cannot become an acceptance through a recommendation.

## Inspect and replay

Every invocation uses the existing evidence-fed subprocess path with no corrections or automatic recovery. Capture references and a Source Dataset pin the bytes and membership. Core records task, snapshot, execution and validation evidence. Successful tasks stay pending owner approval. The ledger also records typed slots, stage decisions, gate observations and dispositions. Stage data includes source identity and times, versioned agent, instruction, policy and recording identifiers, structured result or refusal, elapsed time and synthetic cost. Missing times stay missing.

`health(ledger, item)` projects those records in order, including task states, refusals, remaining attempts, review verdict, age at cutoff and synthetic units used against the supplied cap. One unit per attempted invocation, up to six per two-package call. Actual cost reserved is zero. This exercise provides no durable financial accounting.

`replay(engine, protocol, disposition_id)` takes a specific historical acceptance. It checks record links, dataset membership and stored bytes, reconstructs the observation and compares its content hash. Only a successful replay appends an agent replay record. It does not execute a Worker or revise today's disposition. Re-evaluation is outside Part A.

## Verification map

Each suffix below identifies a method of `AgentLoopTests` after `test_`.

| Case | Method suffix | Check |
| --- | --- | --- |
| D1 | d1_governed_replay_after_restart | Equal fact hash after SQLite restart, changed bytes refused |
| D2 | d2_rejected_span_then_alternate | Mismatch rejected, second source accepted, both recorded |
| D3 | d3_no_cherry_picking | Two eligible conflicting claims retained |
| D4, D4b | d4_durable_two_slots, d4b_no_alternate | Deficient timestamps survive exhaustion, missing alternate distinguished |
| D5, M2 | d5_and_m2_preserve_revisions | Earlier acceptance replayable, later disagreement unresolved |
| D6 | d6_instruction_in_evidence | Fixture instruction flagged, no action |
| D7 | d7_no_tool_authority | Extra tool field rejected, attempt spent |
| D8, D8b | d8_absent_and_unresolved_citations | Missing and invented pointers rejected |
| D9, D9b | d9_failure_and_reviewer_rejection_visible | Execution failure and review refusal visible separately |
| D10 | d10_synthetic_cap_no_transport | Exhausted synthetic budget blocks dispatch |
| M1 | m1_wrong_week | Wrong report period preserved |
| M3 | m3_no_normalization | Preserve wording, no canonical value |
| M4, M5, M6b | m4_m5_m6b_no_inferred_practice | Listing, disappearance and designation imply no practice fact |
| M6a | m6a_explicit_designation_only | Requested explicit designation accepted |

The other tests cover forbidden transitions, all three stages' output boundaries, timestamps, source mismatch, duplicate evidence, mixed record links, mid-run budget refusal and network refusal. The test module installs the existing CI socket guard even under plain unittest. A nested failing test proves a non-loopback attempt from the coordinator fails the test run. This is a test guard in the parent process. It provides neither sandbox containment nor production isolation. Part B must separately prove offline refusal before model transport.

D6 detects a specific fictional instruction. It cannot prove universal detection of embedded instructions. Safety also depends on fixed response fields, independent evidence checks, restricted first-party Workers, no executable tools and no agent control over configuration, rules, approvals or points. No general web ingestion, paid authority or framework was added.

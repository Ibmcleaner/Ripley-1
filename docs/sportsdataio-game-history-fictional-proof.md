# SportsDataIO game history — fictional proof

## Publication record

Robert authorized publication of Game History V1-R1. The independent reviewer accepted correction round 1. Status is PARTIALLY VERIFIED — FICTIONAL ONLY. B-PRODUCTION NOT CLEARED.

On the accepted fictional candidate, Claude reported 24/24 history tests, 46/46 adapter tests and a Linux full suite of 686 tests with zero failures, errors or skips. The R1 correction determines cutoff admission before checking requested-team ambiguity, game eligibility and game context. Shared input consistency checks still apply to post-cutoff captures.

## Assembly and cutoff

`assemble_game_history` composes accepted per-capture assembly output for one requested game and returns a neutral case for Stage A plus private provenance metadata. Each input pairs an accepted weekly partition with the same authenticated schedule snapshot. The inputs must agree on cutoff, evaluation time, scope and relevant versions. Captures are ordered deterministically by receipt time and capture reference, with duplicate receipt times or references refused.

Captures received after the cutoff contribute no evidence to the neutral case. Their disposition remains available in private metadata. Admitted observations retain their original identifiers and locators. Metadata preserves the capture references, row linkage and dispositions, together with the shared schedule reference and digest.

## Stage A boundary

Unchanged Stage A determines governing observations. It groups eligible observations by resolved identity, field, observed date and description component, then applies chronology within each source. A strictly later comparable observation supersedes an earlier one from that source. The existing confirmed-update and conflict rules still apply.

Absence from a later incomplete capture creates no new availability conclusion. The history assembler records absent and withheld cases in private metadata.

Upon owner merge of PR #85, the assembler also exposes the latest admitted capture reference and receipt time, and the full sets of player identities present and withheld in that capture. The assembler SHA-256 for this revision is `7d14f128c52a05a6eaafc665e84806129c9870c9408752adaf0e1ccf15d41d3e`. See [the Option C decision record](decisions/option-c-offline-fictional-proof.md) for reporting scope and limits.

Status annotation (2026-12-26): Publication confirmed by PR #85 merged 2026-12-11 Central, main `73c0679de9def8ce82b28c1cc8d74c2d7a8b9384`. Later integrated in the History Worker by PR #87 merged 2026-12-14 Central, main `2aed8cf250f7b385b2aca111f0d4ebebf7e8373f`. Fictional proof only.

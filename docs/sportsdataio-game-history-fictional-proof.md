# SportsDataIO game history — fictional proof

## Publication record

Robert authorized publication of Game History V1-R1. The independent reviewer accepted correction round 1. Status is PARTIALLY VERIFIED — FICTIONAL ONLY. B-PRODUCTION NOT CLEARED.

On the accepted fictional candidate, Claude reported 24/24 history tests, 46/46 adapter tests and a Linux full suite of 686 tests with zero failures, errors or skips. The R1 correction determines cutoff admission before checking requested-team ambiguity, game eligibility and game context. Shared input consistency checks still apply to post-cutoff captures.

## Assembly and cutoff

`assemble_game_history` composes accepted per-capture assembly output for one requested game and returns a neutral case for Stage A plus private provenance metadata. Each input pairs an accepted weekly partition with the same authenticated schedule snapshot. The inputs must agree on cutoff, evaluation time, scope and relevant versions. Captures are ordered deterministically by receipt time and capture reference, with duplicate receipt times or references refused.

Captures received after the cutoff contribute no evidence to the neutral case. Their disposition remains available in private metadata. Admitted observations retain their original identifiers and locators. Metadata preserves the capture references, row linkage and dispositions, together with the shared schedule reference and digest.

## Stage A boundary

Unchanged Stage A determines governing observations. It groups eligible observations by resolved identity, field, observed date and description component, then applies chronology within each source. A strictly later comparable observation supersedes an earlier one from that source. The existing confirmed-update and conflict rules still apply.

Absence from a later incomplete capture creates no new availability conclusion. The history assembler records absent and withheld cases in private metadata. The owner decision about how to report an earlier governing designation when a later incomplete capture omits the player or withholds the status remains unresolved.

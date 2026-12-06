# Ripley One Workstream 2 fictional partition proof

Overlay the three modules under ripley/ and tests/test_partition.py onto the
accepted Ripley checkout. The bundled weekly reader is byte-identical to the
accepted reader. Run the focused tests from the checkout root with
python -B -m unittest discover -s tests -p test_partition.py.

Call partition_batch_games with the original accepted weekly reader batch,
an authenticated ScheduleSnapshot, a cutoff and evaluation time. The frozen
result is keyed by integer provider GameID. Its games use the existing
AssociationResult type. Its bye, no-game and ambiguous tuples hold original
injury IDs, capture row ordinals and team IDs. Whole-partition refusals raise
ScheduleError with a fixed diagnostic and return no partial results.

Call assemble_partitioned_case with the same original batch object, the
partition, the integer GameID, and the existing evidence policy. The frozen
partition records cutoff and evaluation_at; assembly uses its recorded cutoff
and accepts no independent cutoff.
The neutral case has one league-wide snapshot and the eligible game's linked
observations in original reader order. Metadata records the selected source
ordinals, unselected row count and selected withheld-status count. The
partition also exposes withheld-status counts for ineligible games. A
withheld-only game remains ineligible with NO_DESIGNATION_OBSERVATIONS.

A reordered source capture gives the same game assignments by injury and
team identity. Ordinals and locators follow each capture's own reader output.
Ordinal equality across differently ordered captures would corrupt provenance.

The standalone schedule parser and resolver retain their existing contract.
The eligibility/context builder is shared by the resolver and the new
partition function. Closed-scope assembly delegates to the original reader
assembler. Multi-game assembly uses the partition's validated row links
and the original assembler's neutral projection and input checks.

Fictional verification only. No owner-local runner is included.
B-PRODUCTION NOT CLEARED.

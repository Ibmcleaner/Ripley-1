# Decision record for the Availability History evidence policy and replay proof

Upon owner merge, Ripley One publishes this History Worker proof. Status is PARTIALLY VERIFIED (fictional only). B-PRODUCTION NOT CLEARED.

## Owner authorization

Claude relayed Robert's authorization to build on December 15, 2026. Claude is to supply Robert's exact words and time before merge.

## Evidence policy

The History adapter admits the existing `fictional-availability-history` policy with its original input keys. The `owner-local-licensed-availability-history` policy additionally requires `authorization_ref` in the canonical UTC format `YYYY-MM-DDTHH:MM:SSZ`. The timestamp references the owner's written GO in the Chair's records. The adapter verifies presence and format only. It cannot verify the decision, license, or source of the evidence.

The policy and authorization reference are preserved in the task-key inputs and in the ledger's snapshot and execution request. Snapshot metadata labels the fictional policy `fictional-controlled` and the owner-local policy `owner-local-unreviewed`. Both policies use the same closed findings schema, reader, assembler, rules, report, and bundle limits. The proof uses fictional fixtures under both labels and carries no real-run authorization.

## Replay

Replay resubmits identical inputs and capture references on the same ledger, under the same reviewed code commit, after the owner has recorded an approval or rejection on the first task. The new task links to the first. Compare the canonical content hashes of the outputs. The full result records have distinct task, attempt, and snapshot identifiers. A changed authorization reference creates a different task key. A pending identical submission records a duplicate, and a different payload reference under the same pending task key records a conflict. Neither starts another execution.

The proof establishes repeatability for the selected inputs and existing references on one ledger. Fresh intake can mint different capture identifiers and change the cited output. Cross-ledger equivalence is outside this proof.

## Real-run gates

- Signed license covering permitted use and retention.
- Decision 7, including the timezone for S-1, treatment of a day without a qualifying capture, deduplication when the final pre-kickoff selection repeats a daily selection, and the schedule snapshot's as-of rule.
- Mixed-row frequency evidence reviewed as required by the real-run design.
- Owner-local runner built, reviewed, and accepted.
- Robert's written GO naming the game.

The real-run checklist stops on attempts detected by the existing socket guard. The guard covers its reviewed connection interfaces. Filesystem access, child processes, name lookups, and other network mechanisms remain outside that guarantee.

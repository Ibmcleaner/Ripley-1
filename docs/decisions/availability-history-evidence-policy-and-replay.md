# Decision record for the Availability History evidence policy and replay proof

Upon owner merge, Ripley One publishes this History Worker proof. Status is PARTIALLY VERIFIED (fictional only). B-PRODUCTION NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #94, merged 2026-12-15 Central (2026-12-15T23:52:19Z UTC), main `45eaa0309aa9d2937886bceeb1576d2ed284d67b`.

## Owner authorization

Claude recorded Robert's reply to him on Tuesday December 15, 2026, 5:12 PM Central.

> yes approved

Claude's question

> do you approve building the fictional proof now, and do you approve installing the capture extension on Wednesday after your morning run.

This record applies the reply to the first part of Claude's question. It authorizes building the fictional proof in the [assignment file](https://drive.google.com/file/d/1G7W2T9cyC76Dkyu8NoZ0GosfnxNUXEj1/view), SHA-256 `74a586d12afc95ac9e07df3df36f7f1094b3ad7d1e9e8e028281d6899358d44b`, on base `18fc4c7c75d7cad71fa210494c5efb2197288413`. Real evidence and any real run require separate authorization.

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

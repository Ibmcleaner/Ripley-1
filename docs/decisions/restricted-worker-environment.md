# Decision record: restricted evidence-fed Worker environment

Upon owner merge of PR #86, the restricted environment proof is PARTIALLY VERIFIED (fictional only). B-PRODUCTION NOT CLEARED.

Status annotation (2026-12-26): Published by PR #86 merged 2026-12-14 Central, main `5d7a138c895fb29d640636e969ef74d0c791117c`. PARTIALLY VERIFIED (fictional only); B-PRODUCTION NOT CLEARED.


## Owner authorization

Robert Legorreta provided this ruling directly in the Codex implementation chat on Monday, December 14, 2026 at 11:22:10 AM Central:

> GO — RESTRICTED WORKER ENVIRONMENT

The release instructions accompanying the ruling authorize an evidence-fed Worker launch correction and fictional verification. The provider Worker launch retains its existing behavior.

## Guarantee and limits

An evidence-fed Worker's child process starts with an allowlisted environment: SystemRoot on Windows and nothing else, plus the test switch for the explicitly enabled `test-availability-worker` and `test-availability-history-worker` identities only. Credential variables present in the parent are not passed to it. This restricts environment inheritance only. It does not restrict file access, child processes or name lookups, and it is not a sandbox.

The test switch is `RIPLEY_ENABLE_TEST_WORKERS=1`. It is forwarded only when one of those two exact fictional test identities is selected and enabled. On Linux the ordinary evidence-fed launch receives an empty environment. On Windows it receives `SystemRoot` when defined for process startup. The socket guard retains its existing limits.

With the cleared environment, run from the repository root or use an installed copy of Ripley. The child does not inherit a parent `PYTHONPATH`. When the child cannot resolve the `ripley` package, the launch fails closed as a host failure.

Evidence-fed execution requests record the exact Python version, platform, OS release and dependency versions. The current Worker uses the standard library, so the third-party dependency-version map is empty. These fields are recorded in the ledger outside the child packet.

# Decision record: deterministic evidence-fed Worker

Claude approved PR #80 at head `1c61ea3fbc7a0a4e06356e4267e6022e0093d7b3` and verified merge commit `4b67d2745e243795b8cbf3c37d14cc5af0e54f1f` on December 11, 2026. B-PRODUCTION NOT CLEARED.

Robert Legorreta confirmed his exact authorization words on Friday December 11, 2026, at 1:44 PM Central.

> APPROVE D2 AND D3

**Instruction relayed to the implementation chat at 1:06 PM Central.** GO on D2 and D3 for the single-week, four-capture fictional Worker proof. Implement on a branch, open a draft PR, and report the head SHA, changed files, and test counts for Claude. Keep D1 and D4 open and B-PRODUCTION NOT CLEARED.

## Execution contract

An adapter declares that it requires evidence. The Core and host match that declaration to the registered deterministic evidence-fed Worker kind. The Core requires capture references and subprocess execution. It verifies each pinned receipt and object, then delivers UTF-8 text to the host. The host re-encodes the text and verifies size and SHA-256 before invocation. The execution request records the capture ID, receipt hash, content hash, and byte count. Payload text remains outside that ledger record. The evidence loader caps each artifact at 1,048,576 bytes and the Snapshot accepts at most 16 capture references.

The first proof is limited to one game in one fictional week. It uses weekly injuries, timeframe, schedule, and acquisition record captures. The Worker matches the three payloads one-to-one to acquisition entries by SHA-256 and byte count, builds descriptors from the verified acquisition record, and invokes the existing reader, schedule, partition, and Stage A code. Callers supply closed parameters, including which receipt contains the acquisition record. Results cite Core capture IDs and acquisition references. The Core receipt remains domain-neutral.

The host installs the in-process socket guard for this kind. It refuses `connect`, `connect_ex`, and `create_connection` and fails the run when an attempt is recorded. The fictional test exercises `create_connection` on loopback. Name lookups, sends without connect, child processes, native code, and file access are outside this guarantee. It is not sandbox containment.

Independent runtime validation checks exact top-level output keys and types. The adapter's nested key check is a self-check. Fictional re-derivation and expected answers are separate evidence. Independent runtime validation of nested fields is open under the closed-schema work in the bundled rule change.

Status annotation (2026-12-26): synchronization: PR #88, merged 2026-12-14 Central (2026-12-15T00:54:00Z UTC), main `0c380f49f652a65a657c5a0e9647be0f1a915cba`. Independent nested structural validation closed within the fictional scope.

D1 (authority for real acquisition times) and D4 (owner-side artifact sizes against 1 MiB) remain open and gate real-data work. Game history, dataset wiring, and Option C reporting are deferred.

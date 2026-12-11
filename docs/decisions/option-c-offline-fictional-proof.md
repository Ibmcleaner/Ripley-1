# Decision record: Option C fictional offline reporting

Upon owner merge of PR #85, status is PARTIALLY VERIFIED (fictional only). B-PRODUCTION NOT CLEARED.

## Owner record

The owner chat is the authorization source. [Issue #84](https://github.com/Ibmcleaner/Ripley-1/issues/84) tracks the scope and relays the build and mixed-row rulings. The accepted policy artifact has SHA-256 `7bac2da3f5c45a36131ef95d7a9b116d8fa3b37f8c03caddc8c9ca08e26b291e`.

- Decisions 1–3 and the fictional expected answers were approved, as relayed by Copilot. The verbatim text for those two rulings is pending reconciliation to the original chat.
- M5 team-change ruling, quoted in Copilot's handoff to Claude: “APPROVE M5 as proposed,”
- Mixed-row ruling, in Robert's own Copilot message: “APPROVE the mixed-row-state rule”.
- Build authorization, quoted verbatim in Copilot's implementation handoff: “GO OPTION C OFFLINE PROOF”.

## Reporting contract

The history assembler supplies the latest admitted capture reference and receipt time, with every identity present and withheld in that capture. Option C projects a current state from that evidence, preserving historical accepted designations and separately recording literal supplier-assigned Probable. Stage A values and observation history supply eligible evidence. Its governing projection is never used as the current state.

If the latest admitted capture contains both an accepted designation and a withheld row for one identity, the report emits `MIXED_ROW_STATE_UNRESOLVED` for that identity, with no current state and its history preserved. It reports unaffected players normally. The existing duplicate and conflict rules remain in force.

## Known limits

- A game with no eligible observation refuses with `HISTORY_NO_ADMITTED_OBSERVATIONS`. F09 and F10 supply a second eligible fictional player so the report can exercise the target player's state while preserving this refusal.
- A designation carrying a non-null `observed_for_date` refuses with `OPTION_C_DATED_OBSERVATION_UNSUPPORTED`. The proof assumes one comparable designation group per identity. Multi-source identities are outside its scope.
- An ambiguous identity refuses the whole report. This is separate from the per-identity refusal for an accepted and a withheld row.
- An accepted designation and Probable in the same capture can produce `UNRESOLVED_CONFLICT` under the existing Stage A comparison. Decision 3 calls for a supplier-only observation. Reconcile the difference in the separately gated rule bundle. A later capture containing only supplier-assigned Probable follows the approved Option C rule.
- A capture rejected by the reader never enters the history and does not create a reporting gap. A `NO_ROWS_FOR_GAME` capture after a player's first accepted observation does count as a designation gap by design. Historical gaps record the lack of an accepted observation. Row-level absence and withholding are classified for the latest admitted capture.
- The report is offline and is not Worker-fed. The counts-only mixed-row frequency check is required before real-data reporting.

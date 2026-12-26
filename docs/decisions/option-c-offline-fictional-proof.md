# Decision record: Option C fictional offline reporting

Upon owner merge of PR #85, status is PARTIALLY VERIFIED (fictional only). B-PRODUCTION NOT CLEARED.

Status annotation (2026-12-26): synchronization: PR #85, merged 2026-12-11 Central (2026-12-11T23:25:42Z UTC), main `73c0679de9def8ce82b28c1cc8d74c2d7a8b9384`.

## Owner record

The owner chat is the authorization source. [Issue #84](https://github.com/Ibmcleaner/Ripley-1/issues/84) tracks the scope and relays the build and mixed-row rulings. The accepted policy artifact has SHA-256 `7bac2da3f5c45a36131ef95d7a9b116d8fa3b37f8c03caddc8c9ca08e26b291e`.

- The Chair relayed approval of Decisions 1–3 and the fictional expected answers on December 11, 2026. Robert’s exact words are not held in this record.

2026-12-24 owner record: the December 11 owner chat approved Decisions 1, 2 and 3, M5 as proposed, and the fictional expected answers. A verbatim December 11 sentence was not preserved. The owner re-affirmed the approval at 1:59 PM Central on December 24: “appprove all”.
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
- A capture rejected by the reader never enters the history and does not create a reporting gap. A `NO_ROWS_FOR_GAME` capture after a player's first accepted observation does count as a designation gap by design. Historical gaps record the lack of an accepted observation. Row-level absence and withholding are classified for the latest admitted capture.
- The report is offline and is not Worker-fed. The counts-only mixed-row frequency check is required before real-data reporting.

Status annotation (2026-12-26): synchronization: PR #87, merged 2026-12-14 Central (2026-12-15T00:10:43Z UTC), main `2aed8cf250f7b385b2aca111f0d4ebebf7e8373f`. Option C was integrated into the registered History Worker within fictional scope. Real-data gates remain.

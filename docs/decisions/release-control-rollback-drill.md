# Decision record: required Linux check and rollback drill

The rollback drill PASSED on December 14, 2026. Robert merged the marker and its revert through the protected pull-request path, and Claude verified that `main` returned to the exact pre-marker tree. This record was completed in PR D after the drill. B-PRODUCTION NOT CLEARED.

## Owner ruling and reported protection

Robert through the Chair, Monday, December 14, 2026, about 1:09 PM Central, said “Yes to 1, 4, 5”. Item 4 authorized the rollback drill. Claude assigned the check rename to the same release-control work. [Chair handoff](https://docs.google.com/document/d/1OKWF4P-Ge6v7tDr2DpSRnkVldnq3Jlcf/edit)

The Chair reported a December 14 API read at 1:18 PM Central: `main` required a pull request and the GitHub Actions check `Linux full suite (advisory)`, with zero required approvals. The settings applied to administrators with no bypass and blocked force pushes and branch deletion. The independent review and Robert's merge decision remain required by project governance.

Robert reports that he changed the required status check on `main` to `Linux full suite (required)` on December 14, 2026, before merging PR 89. Consistent with his report, only that check reported on PRs 90 and 91, and both merged. Neither Claude nor the ChatGPT connector read the settings page directly. The check runs the existing full Linux suite with the pinned SDK and grants no dispatch or merge authority.

## Drill evidence

| Pull request | Claude-approved head | Owner merge commit | Merge time on December 14, 2026 (Central) |
| --- | --- | --- | --- |
| [PR 89](https://github.com/Ibmcleaner/Ripley-1/pull/89) — rename the required check | `3b054c51b800065816e1cfbee7556a01790bc8d0` | `e006dd607761bab10670add557d15b7deee1c229` | 7:11 PM |
| [PR 90](https://github.com/Ibmcleaner/Ripley-1/pull/90) — add the marker | `3b9d931068a6a6d006a901f5ef43eb9365095634` | `cf3f85de1c479034c3dfa11bab67bb834814447a` | 7:15 PM |
| [PR 91](https://github.com/Ibmcleaner/Ripley-1/pull/91) — revert the marker merge | `97272fdfe008d2f3f5425da1e82812d1a08f7865` | `43dd82bcd8564863127d9d5e302e357ec93a77b4` | 7:25 PM |

Robert created PR 91 through GitHub's Revert button at 7:21 PM Central. Command-line authentication had failed in ChatGPT's session at about 7:17 PM Central, with fixed codes `GIT_CREDENTIAL_HELPER_START_FAILED` then `GH_AUTH_INVALID`. ChatGPT's local revert commit `5475c1e5c2c767d6f6b7a8d287f757b754fdfdd2` produced the same tree and was never published.

Claude verified that the tree of `main` before PR 90 and after PR 91 was identical: `13aba803381987b88a4a4ad7db88559dd6da28be`.

The drill covered a harmless Markdown marker only. It did not exercise rollback of data, the ledger, capture files on the owner's PC, or a change later commits depend on.

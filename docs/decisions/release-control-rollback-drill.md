# Decision record: required Linux check and rollback drill

Upon owner merge of PR A, the protected Linux check on `main` is named `Linux full suite (required)`. The rollback drill remains pending until the owner merges the marker and its revert through the protected pull-request path, and Claude verifies that the final tree matches the pre-marker tree. B-PRODUCTION NOT CLEARED.

## Owner ruling and reported protection

Robert through the Chair, Monday, December 14, 2026, about 1:09 PM Central, said “Yes to 1, 4, 5”. Item 4 authorized the rollback drill. Claude assigned the check rename to the same release-control work. [Chair handoff](https://docs.google.com/document/d/1OKWF4P-Ge6v7tDr2DpSRnkVldnq3Jlcf/edit)

The Chair reported a December 14 API read at 1:18 PM Central: `main` required a pull request and the GitHub Actions check `Linux full suite (advisory)`, with zero required approvals. The settings applied to administrators with no bypass and blocked force pushes and branch deletion. The independent review and Robert's merge decision remain required by project governance.

PR A changes the job name to `Linux full suite (required)`. The old-named check does not report on PR A. After the new-named check passes and Claude approves the exact head, the Chair walks Robert through swapping the required check in branch protection. Robert then makes the merge decision. The check runs the existing full Linux suite with the pinned SDK and grants no dispatch or merge authority.

## Drill evidence to complete after the owner merges

| Pull request | Claude-approved head | Owner merge commit |
| --- | --- | --- |
| A — rename the required check | Pending exact-head review | Pending |
| B — add the marker | Pending PR A merge and verification | Pending |
| C — revert the PR B merge through a protected pull request | Pending PR B merge and verification | Pending |

Record the tree hash of `main` immediately before PR B and the tree hash of the approved PR C head. They must match. This drill uses a harmless Markdown marker. It does not exercise rollback of data, the ledger, capture files on the owner's PC, or changes that later commits depend on.

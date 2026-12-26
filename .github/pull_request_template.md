# Ripley One - Pull Request Closeout Checklist

- [ ] Register: docs/open-items.md is updated in this pull request; each affected item shows state, owner, originating Sprint and what closes it.
- [ ] Sprint closure: the originating Sprint's OPEN count is stated; a Sprint is closed only at zero.
- [ ] Deferrals: nothing is deferred without Robert's ruling quoted, its date, the destination Sprint and the owner. Without a ruling the item stays OPEN.
- [ ] Independent closeout: ChatGPT and Claude each ran the closeout check against this exact head; the results agree.
- [ ] Change-only summary: the description states what changed since the last accepted report; completed work is not reopened without new evidence.
- [ ] Verification: tests and hosted checks pass; changed files and the exact head commit are listed; protected files and accepted baselines are confirmed unchanged; known limits remain documented.
- [ ] Merge gate: Claude approved this exact head; hosted checks are green; Robert merges. An approval does not carry over when the head changes.
- [ ] After merge: the merge commit and resulting main are verified; docs/open-items.md reflects the completed work.

## Sprint Review

Sprint:
Open items:
Verified closed items:
Owner-approved deferrals:
Independent checks agree:
Sprint closed (YES / NO):

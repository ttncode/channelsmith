# 20261125-build-phase-4-docs-design-md — phase 4: analyze, weekly review, drop-offs

## Change
- Added: `showrunner analyze pull|dropoffs|review` (YouTube Analytics on the yutu sign-in, retention drop-offs against the channel's median curve, weekly review numbers against the launch KPIs, TikTok Studio export), the analyze skill behind `/channel report`, and open questions 3 and 10 resolved in the design.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 611 tests passed (checked)
- [x] No migration; no new dependency; HTTP through the standard library (checked)
- [ ] The YouTube Analytics API is enabled in the Google Cloud project of the channel's OAuth client (confirm)
- [ ] One `analyze pull` on the owner's channel succeeds with the yutu sign-in (confirm)

## Release steps
1. Merge the pull request.
2. Update the plugin in Claude Code from this repository.

## After release
- [ ] `/channel report` writes `analytics/review-<week>.md` from real data (confirm)

## Rollback
- Trigger: `analyze` fails on the owner's channel in a way its error message does not fix.
- Steps: revert the merge commit with `git revert -m 1 <merge sha>`, then update the plugin.
- Time: one revert commit; files already in `analytics/` are plain files and stay.

# 20261128-pull-keyless-trend-signals-google-trends — keyless hot-topic signals

## Change
- Added: `channel-manager trends pull [--source google-trends|wikipedia|hacker-news …]` writes today's Google Trends searches per channel region, the channel language's Wikipedia top pages and the Hacker News front page into `trends/signals/<day>-<source>[-<region>].json`, each item with `rank` and a code-computed `share_of_top`. A run where every feed fails exits with an error.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 769 tests (checked)
- [x] Real pull on the owner's channel: three files, no errors (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] The first weekly trends brief cites `share_of_top` where it uses these feeds (confirm)

## Rollback
- Trigger: a feed changes shape and the pull fails every day.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.

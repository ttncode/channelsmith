# 20261128-fix-engage-post-moderate-run-forged — replies and moderation act only on the owner's approved items

## Change
- Fixed: `engage post` and `engage moderate` acted on any file that said "approved", even outside the channel's queue. They now act only on the channel's own queue, refuse an item whose payload changed after its decision, and check under the item's lock.
- Changed: both commands take no item path; each runs every approved item of its kind. Batches are spaced 20 s apart. A quota or sign-in error stops the run, so autopilot's brake fires.
- Changed: `manage apply` uses the same checks and also stops on a quota error.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 695 tests (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] Next work: harden the queue guard itself (the hook resolves paths; sandbox write-deny on `queue/`) (confirm)

## Rollback
- Trigger: approved reply or moderation items stop posting.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.

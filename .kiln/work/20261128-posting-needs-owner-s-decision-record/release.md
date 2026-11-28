# 20261128-posting-needs-owner-s-decision-record — posting needs the owner's decision record

## Change
- Changed: `channel-manager approve` writes a decision record outside the queue, in `<home>/.config/channel-manager/decisions/<channel-id>/`, bound to the item exactly as its card showed it. Every posting command needs that record; an item that only says "approved" is refused.
- Changed: approval cards show the payload itself, a batch's card each item it covers, with control characters as escapes; an item changed after its card was shown is not approved.
- Added: `channel-manager doctor` check `decisions-protected`, with the exact settings entries.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 733 tests (checked)

## Release steps
1. Merge the pull request.
2. The owner runs `channel-manager doctor` from an agent session and adds the two entries its `decisions-protected` fix prints to their own Claude Code settings.

## After release
- [ ] `decisions-protected` passes from an agent session (confirm)
- [ ] Next work: approve-and-post from the owner's terminal (confirm)

## Rollback
- Trigger: the owner's approvals stop posting.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.

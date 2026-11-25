# 20261125-fix-showrunner-approve-fails-owner-s — owner approvals work in a real terminal

## Change
- Fixed: `showrunner approve`, `consent faq-replies` and `brake clear` refused in the owner's own terminal ("this needs the owner, in your own terminal"), because `/dev/tty` was opened in text `r+` mode, which raises "not seekable" on a terminal.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0 (checked)
- [x] Regression test opens a real pseudo-terminal; it failed before the fix and passes after (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] The owner runs `showrunner approve` in their terminal and the competitor approval is recorded (confirm)

## Rollback
- Trigger: `showrunner approve` misbehaves in a terminal.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.

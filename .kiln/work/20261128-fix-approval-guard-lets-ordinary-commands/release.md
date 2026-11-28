# 20261128-fix-approval-guard-lets-ordinary-commands — the guard sees through file-path tricks

## Change
- Fixed: Write, Edit, MultiEdit and now NotebookEdit into a queue, a token or the brake were allowed through `./`, `//`, a symlinked folder, a relative path or `QUEUE/`. The hook now matches the path as typed, normalised and resolved.
- Changed: design §5.4 states what the hook and the payload hash do and do not protect, and that no OS-level rule is offered yet.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 702 tests (checked)

## Release steps
1. Merge the pull request.

## After release
- [ ] Next work: decisions in a directory only the owner's terminal writes, denied to the agent's sandbox (confirm)

## Rollback
- Trigger: the hook refuses a file write it should allow.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.

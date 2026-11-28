# 20261128-fix-doctor-reports-sandbox-read-only — doctor reads the sandbox's refusal right

## Change
- Fixed: `decisions-protected` reported "cannot test" inside the Linux sandbox, which refuses with EROFS, and counted a refused `mkdir` or `chmod` as protection. Now only the probe file's own write decides; EACCES, EPERM and EROFS mean refused, and a written probe means writable even if it cannot be removed. A pass still names the two settings entries.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 739 tests (checked)
- [x] On the owner's machine: `decisions-protected ok` inside the sandbox, `FAIL … writable` outside it (checked)

## Release steps
1. Merge the pull request.

## After release
- None.

## Rollback
- Trigger: doctor reports the wrong verdict.
- Steps: `git revert -m 1 <merge sha>`.
- Time: one revert commit.

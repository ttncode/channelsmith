# Brief — fix: doctor reports a sandbox's read-only refusal as unprotected

Follows `20261128-posting-needs-owner-s-decision-record` (PR #18, merged).

## What is asked

- `decisions-protected` must pass when the agent's sandbox refuses the write.

## What I found

- Run inside the Linux sandbox (bubblewrap) on the owner's machine, the probe fails with `[Errno 30] Read-only file system`, not `PermissionError`. The check counts only `PermissionError` as protected, so it reports "cannot test" for a directory that is in fact unwritable to the agent.
- Linux reports a write refusal as `EACCES`, `EPERM` or `EROFS`.

## Decisions taken (auto mode; overridable)

- Count `EACCES`, `EPERM` and `EROFS` as a refusal; any other OSError still fails with its message.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

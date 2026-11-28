# Brief — fix: the approval guard lets ordinary commands write into the queue

Follows `20261128-fix-engage-post-moderate-run-forged` (PR #16, merged), whose security reader found this (findings #8, #9).

## What is asked

- Keep an agent steered by hostile platform text from writing an "approved" item into a channel's `queue/`. Every posting command now reads only that directory, so it is the boundary.

## What I found

- `hooks/approval_guard.py` matches command and path text. The security reader showed seven ways past it, each returning ALLOW:
  - Bash: `cp /tmp/x.yaml queue` and `ln -st queue /tmp/x.yaml` from the channel directory (no `queue/…yaml` in the text); `tar -C <channel> -xf q.tar`; a path built from strings in `python3 -c`.
  - Write/Edit: `…/channels/b/./queue/x.yaml`, `…/channels//b/queue/x.yaml`, and a symlinked alias of the channel directory (no `channels/` in the path).
- The payload hash cannot help: it has no secret, so whoever writes the file can write a matching hash.
- Text matching on a shell cannot be complete. The OS sandbox can: Claude Code can deny writes to a path for the agent's Bash commands and file tools (answer pending from the docs).

## Decisions taken (auto mode; overridable)

- File tools: resolve the path (symlinks, `.`, `//`, relative to the event's `cwd`) before matching; deny any file whose parent directory is `queue` inside a channel-manager workspace. Same normalisation for token and brake paths.
- Bash, inside a workspace: deny any command that names `queue` as a word, unless it is one plain `channel-manager …` call with no shell operator. Deny archive extraction or copy into a channel directory (`tar`, `unzip`, `rsync`, `cp -r`, `ln` with a `channels/` target).
- Document the real boundary: the sandbox and permission rules the owner adds, in the design and in `/channel init`; `channel-manager doctor` says whether they are set (later work if it needs to read settings).
- Not here: signing decisions (HMAC). A key the CLI can read, the agent's shell can read too.

## Still unknown

- The exact settings syntax for a sandbox write-deny: asked of the docs; written into the design once confirmed.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

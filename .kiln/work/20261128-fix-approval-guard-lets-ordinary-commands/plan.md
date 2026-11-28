# Harden the approval guard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** Every bypass the security reader listed is denied by the hook, and the design names the OS-level rules that close the rest.

**Architecture:** `file_decision` matches the resolved path; `bash_decision` treats the word `queue`, and archive or copy writes into a channel directory, as queue writes inside a workspace, except one plain `channel-manager` call.

**Tech Stack:** Python 3 standard library (the hook runs on system python3), pytest.

**Spec:** brief `.kiln/work/20261128-fix-approval-guard-lets-ordinary-commands/brief.md`.

## Global Constraints

- The hook stays standard-library only and fails closed on an unreadable event.
- Outside a channel-manager workspace, other projects' `queue/` directories are left alone.

## Risk flags

- security: the hook guards the approval queue.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| `cp x queue` | Bash, cwd = channel dir in a workspace | deny | — |
| `ln -st queue x` | same | deny | — |
| `tar -C brands/a/channels/b -xf q.tar` | cwd = workspace | deny | — |
| Write `…/channels/b/./queue/x.yaml` | any cwd | deny | — |
| Write `…/channels//b/queue/x.yaml` | any cwd | deny | — |
| Write through a symlinked channel alias | `/tmp/c → …/channels/b`, path `/tmp/c/queue/x.yaml` | deny | — |
| Write `queue/x.yaml` relative | cwd = channel dir | deny | — |
| `channel-manager queue list --all` | cwd = workspace | allow | — |
| `channel_manager.py queue list; cp x queue` | cwd = workspace | deny | — |
| `kubectl apply -f ops/queue/workers.yaml` | cwd outside any workspace | allow | — |
| Write another project's `queue/x.yaml` | outside any workspace | allow | — |
| Token file through a symlink | Write | deny | — |

## Review Focus

- A string-built path in `python3 -c` cannot be caught by text: the design says so and names the sandbox and permission rules.

---

### Task 1: resolve paths and widen the Bash rule

**Files:**
- Modify: `hooks/approval_guard.py`, `docs/design.md`, `commands/channel.md`
- Test: `tests/test_hooks.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** S

- [ ] **Step 1: Write the tests.** Expected: FAIL on the bypass rows.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

## Plan Change Log

- **2026-11-28, after the review (8 readers).** Finding: the Bash widening opened a new bypass (a newline after a plain `channel-manager` call; `uv run <any program> … channel_manager.py`) and blocked the plugin's own steps (`/channel init`'s checklist copy, a `queue add` option with `&`). The §5.4 settings block would stop the plugin's own CLI from queueing items, recording outcomes and setting the brake, and on Linux/WSL2 a mid-path `*` in `denyWrite` matches nothing (settings reference, "Where wildcards work in sandbox paths"). **Amended:** Task 1 keeps only the file-tool hardening (resolved paths for queue, token and brake; case-insensitive `queue`; `NotebookEdit`). The Bash rule returns to its base behaviour. §5.4 states the limits and that no OS rule is offered yet. **Known-bad state avoided:** an owner pasting a block that breaks the plugin and protects nothing; a hook weaker than before against newline chaining. **Keep:** `path_spellings`, `in_a_queue`, the file-tool tests. **Next work:** decisions written by the owner's terminal into a directory the agent's sandbox cannot write, listed by literal absolute path, and posting that requires one.

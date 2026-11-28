# Engage posts only the owner's approved items Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `engage post` and `engage moderate` act only on items of the channel's own queue whose payload is the one the owner (or the FAQ rule) approved.

**Architecture:** Two helpers in `approval_queue` guard every apply path; `engage` gains `post_approved` and `moderate_approved`, which the CLI calls without an item path.

**Tech Stack:** Python 3.11+, pytest.

**Spec:** brief `.kiln/work/20261128-fix-engage-post-moderate-run-forged/brief.md`.

## Global Constraints

- Approval rules unchanged: terminal approval, or the FAQ auto-approve rule with every condition it already checks.
- An interrupted post resumes without reposting (existing behaviour).

## Risk flags

- security: the change is the gate on posting replies and moderating comments.
- public-api: `engage post` and `engage moderate` lose their item argument.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Forged reply item | approved YAML outside `queue/` | nothing posted | ValueError "not in this channel's queue" |
| Forged moderation item | same | nothing moderated | same |
| Other channel's item | item in channel A's queue, run for B | nothing posted | same |
| Payload edited after approval | reply text changed | nothing posted | ValueError "changed after" |
| Auto-approved FAQ batch | decided by the FAQ rule | posted | — |
| Decided before hashes | approved item with no `payload_sha256` | nothing posted | ValueError "changed after … queue it again" |
| Lock held | `.posting` present | nothing posted, item still approved | ValueError "already being posted" |
| `engage post` | 2 approved, 1 pending, 1 tampered | 1 posted batch, 1 error, pending untouched | per-item error |
| `engage moderate` | 1 approved | moderated | — |
| Interrupted post | KeyboardInterrupt mid-batch | resumes the rest | — |
| manage apply | forged / tampered | refused as before | — |

## Review Focus

- The hook must allow `engage post` and `engage moderate` with no path: added to `test_ordinary_commands_pass`.

---

### Task 1: guard every apply path

**Files:**
- Modify: `scripts/approval_queue.py`, `scripts/engage.py`, `scripts/youtube_manage.py`, `scripts/channel_manager.py`, `skills/engage/SKILL.md`, `skills/autopilot/SKILL.md`, `commands/channel.md`, `docs/design.md`
- Test: `tests/test_engage.py`, `tests/test_approval_queue.py`, `tests/test_cli.py`, `tests/test_hooks.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** M

**Interfaces:**
- Produces: `approval_queue.own_item(channel_dir: Path, item_path: Path) -> None`, `approval_queue.approved_payload(item: dict, item_path: Path) -> object`, `engage.post_approved(channel_md, *, client, now, sleep=time.sleep) -> dict`, `engage.moderate_approved(channel_md, *, client, now) -> dict`.

- [ ] **Step 1: Write the tests.** Expected: FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

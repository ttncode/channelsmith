# Doctor counts every write refusal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `decisions-protected` passes when the sandbox refuses the probe with EACCES, EPERM or EROFS.

**Architecture:** One errno set in `doctor.decisions_check`.

**Tech Stack:** Python 3.11+, pytest.

**Spec:** brief `.kiln/work/20261128-fix-doctor-reports-sandbox-read-only/brief.md`.

## Global Constraints

- Any other OSError still fails the check with its message.

## Risk flags

- none

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Sandbox read-only | probe raises OSError(EROFS) | passes | — |
| Permission | PermissionError (EACCES) | passes | — |
| EPERM | OSError(EPERM) | passes | — |
| Disk full | OSError(ENOSPC) | fails, names the error | — |

## Review Focus

- none found: the change is one condition, every input is a row above.

---

### Task 1: count every refusal

**Files:**
- Modify: `scripts/doctor.py`
- Test: `tests/test_doctor.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** XS

- [ ] **Step 1: Write the test.** Expected: FAIL on EROFS and EPERM.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

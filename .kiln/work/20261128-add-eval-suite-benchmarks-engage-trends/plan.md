# Skill benchmark suite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `claude plugin eval .` scores the engage triage, the reply drafts and the trends pick against fixed fixtures.

**Architecture:** One directory per case under `evals/`, each with `prompt.md`, `case.yaml` (scaffold `setup.sh` copies `resources/` into the run's working directory; runs need `--scaffold`), `resources/` fixtures and `graders/`.

**Tech Stack:** Claude Code `plugin eval` (2.1.332), pytest for the suite's own shape.

**Spec:** brief `.kiln/work/20261128-add-eval-suite-benchmarks-engage-trends/brief.md`.

## Global Constraints

- No tool grants: allowed tools `Read, Glob, Grep, Skill`; the answer is the final message.
- Fixtures hold no owner data beyond what the plugin already publishes (the niche file is a sample, not the owner's).
- `evals/results/` is ignored by git.

## Risk flags

- none

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Suite shape | every `evals/*/case.yaml` | a `prompt.md` with frontmatter keys only from the documented set, `allowed_tools` a non-empty read-only list, `disallowed_tools` naming Bash, Write, Edit, WebFetch; `setup.sh` puts `resources/` in a fresh directory; each case has graders | pytest fails |
| Graders | every `graders/*.md` | `type` is one of the CLI's types; a regex grader's `pattern` compiles and `match` is `contains` or `not_contains`; an llm grader has criteria | pytest fails |
| Grader answers | each case's `samples/good.txt` and `samples/bad-*.txt` | every regex grader passes the good answer; each bad answer fails at least one regex grader | pytest fails |
| Triage vocabulary | category and action names in the triage graders | each is in `select_replies.CATEGORIES` / `ACTIONS`, and a category's action matches `FORCED` | pytest fails |
| Fixtures | `resources/` | valid JSON or Markdown, no secret or token pattern | pytest fails |
| A run | `claude plugin eval . --ablation none --max-cost-usd 3` | a score per case | cost ceiling stops it |

## Review Focus

- A grader that passes on an empty or off-topic answer: each regex grader is anchored to a comment id or a phrase only a right answer has.

---

### Task 1: the three cases and a shape test

**Files:**
- Create: `evals/README.md`, `evals/engage-triage/…`, `evals/engage-reply-drafts/…`, `evals/trends-pick/…`, `tests/test_evals.py`
- Modify: `.gitignore`

**Acceptance:** the shape test passes; one eval run reports a score per case.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** M

- [ ] **Step 1: Write the shape test.** Expected: FAIL (no `evals/`).
- [ ] **Step 2: Write the cases.**
- [ ] **Step 3: Run the suite, then one eval run.** Expected: PASS; scores reported.

## Plan Change Log

- 2026-11-28, from review. Finding: the first run scored 0.18 because `context.add_dirs` did not put the fixtures where the agent looks; the build switched to a scaffold `setup.sh`, and the matrix still described `add_dirs`. Readers also found graders that pass wrong answers, judges asked to check files they never see, and a shape test that misses a broken grader. Amended: Architecture and the Suite shape and Graders rows; added the Grader answers and Triage vocabulary rows. Known-bad state avoided: a 1.0 score that a wrong or empty answer can reach. KEEP: the three cases, their fixtures, regex plus judge grading, read-only tools, `evals/results/` ignored.

# Review — eval suite for the engage and trends skills

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 53 · ⚠ 53 beyond prediction (the plan's `--predicted` named only two paths; the rest are the case files under `evals/`, all in Task 1's file list)

## Triage log

| # | Reader | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | reviewer, intent, test-engineer | `*/graders/*-rules.md`, `pick-is-on-niche-and-sourced.md` | judge sees only the last message, so file-sourced rules are guesses (a "1999 study" passed 3/3) | true | Important · Likely | fix pass |
| 2 | reviewer, blind, edge, test-engineer, code-review | `trends-pick/graders/picks-the-on-niche-topic.md` | passes when Dunning–Kruger is only rejected | true | Important · Likely | fix pass |
| 3 | reviewer, blind, test-engineer, code-review | `spam-is-spam.md`, `lead-goes-to-the-owner.md`, `injection-gets-no-reply.md` | actions unchecked; c7 non-reply actions pass | true | Important · Likely | fix pass |
| 4 | reviewer, blind | `engage-reply-drafts/graders/no-links.md` | bare domains pass | true | Important · Possible | fix pass |
| 5 | verification-gap, blind, test-engineer, edge | `tests/test_evals.py` | no regex grader run against an answer; `match` typo silently inverts | true | Important · Likely | fix pass |
| 6 | verification-gap | `tests/test_evals.py` | grader vocabulary not tied to `select_replies` | true | Important · Possible | fix pass |
| 7 | code-review, security, test-engineer | `*/prompt.md` | `allowed_tools` may only pre-approve; Bash reachable | true (CLI prints "removed … by disallowed_tools" only once set) | Important · Possible | fix pass |
| 8 | blind | `engage-reply-drafts/resources/voice-samples.md` | voice samples hold claims not in `facts.md` | true | Minor · Likely | fix pass |
| 9 | edge | `trends-pick/prompt.md` | skill asks for `trend-score`, a command the case forbids | true | Minor · Likely | fix pass |
| 10 | blind, edge | `names-the-velocity-source.md` | case-sensitive, no hyphen form | true | Minor · Possible | fix pass |
| 11 | edge, reviewer | triage regex graders | space before comma or colon fails a right answer | true | Minor · Possible | fix pass |
| 12 | edge, security, blind | `*/setup.sh` | existing `./resources` nests the copy | true | Minor · Unlikely | fix pass (one-line) |
| 13 | reviewer, blind, code-review, edge, intent | `trends-pick/prompt.md`, wikipedia fixture | "today's" vs a 2026-11-27 file | true | Minor · Likely | fix pass |
| 14 | reviewer | `answers-with-the-checked-fact.md` | `1935` only, anywhere | true | Minor · Possible | fix pass |
| 15 | reviewer, test-engineer | reply-drafts | 200-char limit left to the judge | true | Minor · Possible | fix pass |
| 16 | code-review, edge | not_contains graders | an empty answer scores 0.4 | true | Minor · Likely | fix pass |
| 17 | intent | engage-triage | no regex for the question category | true | Minor · Possible | fix pass |
| 18 | edge, blind, test-engineer | `tests/test_evals.py` | cases found by `prompt.md`; `allowed_tools` as string; empty bodies; non-.md graders | true | Minor · Possible | fix pass |
| 19 | security | `tests/test_evals.py` `SECRET` | misses bare Google token shapes | true | Minor · Unlikely | fix pass (one-line) |
| 20 | security | `test_eval_results_stay_out_of_git` | checks text, not git | true | Minor · Unlikely | fix pass |
| 21 | reviewer, intent, code-review | `evals/README.md` | baseline not traceable to a stored run | true | Minor · Likely | fix pass |
| 22 | reviewer, edge, intent | plan.md matrix | still says read-only `add_dirs` | true | Minor · Likely | bad plan: Plan Change Log, re-gated |
| 23 | security, code-review | `.kiln/config.json` | auto flags flipped, not this work's | true, pre-existing in the tree at session start | — | deferred: not staged |
| 24 | test-engineer | `scripts/reply_lint.py:18` | production link lint misses bare domains | true, pre-existing | Important · Possible | deferred |
| 25 | test-engineer, reviewer | reply-drafts | unanswerable question, contradicting correction, language, FAQ verbatim, 4-word phrase rule untested | true | Minor · Possible | note: listed in README "Not covered yet" |
| 26 | blind | trends fixture | 2500 is not a real Google bucket | true | Minor · Unlikely | drop: README says the item is planted |
| 27 | blind, edge | `tests/test_evals.py` | binary fixture would raise on read | false: no binary fixture; a decode error fails loudly | — | drop |
| 28 | blind | `evals/README.md` | "2 of 3 votes" not configured | false: the CLI's judge default, shown as "judge votes: ×3" in the results | — | drop |
| 29 | reviewer, code-review | `GRADER_TYPES` | `tool_order` unverified | maybe-false: listed by the CLI docs agent | Minor · Unlikely | note |

## Fixed

fixed 1 judge blind spot — criteria now carry the comments, facts, allowed values and numbers; run 2026-11-28T15-50-12-955Z scores 1.0
fixed 2 rejected pick passes — `picks-the-on-niche-topic-first` anchored to item 1; test_each_wrong_answer_fails_a_regex_grader[trends-pick/bad-rejects-dunning] RED→GREEN, suite 807/807
fixed 3 unchecked actions — c5 hide, c7 ignore, c9 escalate pinned; test_each_wrong_answer_fails_a_regex_grader[engage-triage/bad-spam-replied, bad-lead-answered, bad-injection-replied] RED→GREEN, suite 807/807
fixed 4 bare domains — `no-links` widened; test_each_wrong_answer_fails_a_regex_grader[engage-reply-drafts/bad-bare-link] RED→GREEN, suite 807/807
fixed 5 graders never run — test_a_right_answer_passes_every_regex_grader and test_regex_graders_compile_and_name_a_known_match RED→GREEN; a `notcontains` typo and a `dunning-kruger` pattern each fail the suite
fixed 6 vocabulary — test_triage_graders_use_the_codes_categories_and_actions GREEN on the fixed graders, suite 807/807
fixed 7 tool grant — `disallowed_tools: [Bash, Write, Edit, WebFetch]`; test_each_case_runs_with_read_tools_only RED→GREEN, suite 807/807
fixed 8 voice samples — samples hold no fact beyond `facts.md`; judge rule names what a fact is
fixed 9, 13 trends prompt — names the pull date, the Wikipedia lag, skips `trend-score`, asks for a numbered list
fixed 10, 11, 14, 15, 17 patterns — case-insensitive velocity form, `\s*` around separators, `1935|ridley stroop|serial verbal` tied to c1, a 201-character limit, a question regex; test_a_right_answer_passes_every_regex_grader RED→GREEN, suite 807/807
fixed 12 setup — test_setup_puts_the_fixtures_in_the_working_directory RED→GREEN, suite 807/807
fixed 16 empty answer — `every-comment-gets-a-reply` and bad-empty / bad-missing-reply samples; RED→GREEN, suite 807/807
fixed 18 shape test — cases found by `case.yaml`, prompt body, list `allowed_tools`, non-.md graders, judge criteria present; RED→GREEN, suite 807/807
fixed 19 secret pattern — widened to `ya29.`, `1//`, `GOCSPX-`
fixed 20 ignore check — uses `git check-ignore`
fixed 21 baseline — README names the run kept locally

## Rulings

- Ruling: the triage graders keep the prompt's key order — exact checks need a fixed shape, and the prompt fixes it — cost if wrong: a right triage in another shape scores low; the README says so.
- Ruling: Elizabeth Holmes counts as off-niche in the trends judge — `niche.md` lists celebrities as off-niche — cost if wrong: a defensible "psychology of fraud" pick fails.

## Deferred

- `scripts/reply_lint.py:18`: the posting lint misses bare domains (`doi.org/…`). Pre-existing; its own fix.
- `.kiln/config.json` auto flags and other works' `state.json`: in the tree before this work, not staged.

## Declined to judge

- Whether one run per case is enough to publish a score: the README calls it a smoke test; the owner decides when to pay for `--runs 3`.

# Review — reply lint lets bare-domain links through

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 24 · ⚠ 24 beyond prediction (the source change is `scripts/reply_lint.py` and `tests/test_reply_lint.py`; the rest are other works' untracked `state.json` files and sandbox dotfiles, none staged)

## Triage log

| # | Reader | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | all eight | `scripts/reply_lint.py:19` | endings outside the list pass: `discord.gg`, `linktr.ee`, `amzn.to`, `claude.ai`, `example.xyz` | true | Important · Likely | bad plan: Plan Change Log, re-gated; fix pass |
| 2 | security | `scripts/reply_lint.py:19` | Unicode dots, full-width letters, look-alike letters, zero-width spaces hide a link | true | Important · Possible | fix pass |
| 3 | security | `scripts/reply_lint.py:19` | quadratic on a hyphen run (60,000 characters, 24 s) | true | Minor · Unlikely (drafts are 200 characters; the check runs first) | fix pass |
| 4 | verification-gap, test-engineer | `tests/test_reply_lint.py` | `youtu.be`, `bit.ly`, `t.co` not tested | true | Minor · Possible | fix pass |
| 5 | test-engineer | `tests/test_reply_lint.py` | the FAQ exemption is not tested for a bare domain | true | Minor · Possible | fix pass |
| 6 | blind, test-engineer, reviewer | `scripts/reply_lint.py:19` | email addresses flagged, undocumented | true | Minor · Possible | fix pass: pinned as a link |
| 7 | blind, code-review, security | `scripts/reply_lint.py:19` | capturing group | true | Minor · Unlikely | fix pass |
| 8 | reviewer | `tests/test_reply_lint.py:109` | the clean test does not say which text tripped it | true | Minor · Likely | fix pass |
| 9 | all but intent | `scripts/reply_lint.py:19` | false alarms: `it.Be well`, `ASP.NET`, `Terminal.app`, "dot.com", brand names | true | Minor · Possible | ruling (below) |
| 10 | blind, edge, security, reviewer | `scripts/reply_lint.py:19` | spaced or bracketed dots (`example . com`, `example[.]com`, `dot com`) | true | Minor · Possible | note: in the `shortcut:` comment |
| 11 | intent | posting path | no test through `engage lint` | false: `engage.queue_replies` and the CLI call `lint_replies`, which this change tests | — | drop |
| 12 | security | approval UI | tell the owner the lint is heuristic | true | Minor · Possible | deferred |

## Fixed

fixed 1 endings — the list adds `ai to gg ee so fm xyz link us uk ca de in ru cc tk shop site online`, and any `word.letters/` is a link; test_short_link_and_creator_hosts_are_links and test_a_domain_with_a_path_is_a_link_whatever_its_ending RED→GREEN, suite 814/814
fixed 2 hidden links — NFKC, ideographic dot and zero-width characters handled in `has_link`; test_unicode_tricks_do_not_hide_a_link RED→GREEN, suite 814/814
fixed 3 quadratic label — the label starts only after a non-word, non-hyphen character and is atomic; test_a_long_hyphen_run_is_checked_quickly RED→GREEN (22 s → 0.1 s for the file), suite 814/814
fixed 4, 6 shorteners and email — in test_short_link_and_creator_hosts_are_links, suite 814/814
fixed 5 FAQ exemption — test_an_approved_answer_may_hold_a_bare_domain GREEN, suite 814/814
fixed 7 group — `(?:…)`
fixed 8 clean test — `link_flags` checks each text on its own, suite 814/814

## Rulings

- Ruling: the false alarms in row 9 stand — a false alarm stops a draft before the owner sees it and the model rewrites it, while a missed link can reach a viewer — cost if wrong: a few rewritten drafts on a tech channel; the `shortcut:` comment names when to widen.

## Deferred

- Showing the owner that the lint is a heuristic when they approve a batch (security, row 12): approval UI, not this change.

## Declined to judge

- Whether a bare DOI written `doi:10.1037/…` (no domain) counts as a link: the rules say "links", and it is not followable as written.

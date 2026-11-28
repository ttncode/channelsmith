# Review — 20261128-pull-keyless-trend-signals-google-trends

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported, performance reported

Scope — predicted 0 · actual 8

Rules: no rule routed to this change.

## Triage log

Readers: P performance, R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R B E I C T | trend_sources.py `NOT_TOPICS` | English names only: on pt.wikipedia the main page and `Especial:Pesquisar` became topics and the denominator of every `share_of_top` | confirmed live 2026-11-28 (`Wikipédia:Página_principal` rank 1) | Important · Likely | fixed |
| 2 | B E V T | `fetch_url` | `http.client.IncompleteRead` escaped and stopped the whole pull; the error mapping was untested | confirmed | Important · Possible | fixed |
| 3 | V T | CLI | the default (all sources), the daily job's call, was untested | confirmed | Important · Possible | fixed |
| 4 | R B E I C | `run_trends_pull` | exit 0 when every feed failed | confirmed | Minor · Possible | fixed |
| 5 | B I | `write_signals` | the Wikipedia file named by the pull day, not the data's | confirmed | Minor · Likely | fixed |
| 6 | E C | `wikipedia` | fell back to the day before on any failure | confirmed | Minor · Possible | fixed |
| 7 | B C | `queries` | an unknown source pulled Hacker News | confirmed | Minor · Unlikely | fixed |
| 8 | S R C B | `fetch_url` | no size cap | confirmed | Minor · Unlikely | fixed |
| 9 | S | parsers | links stored with any scheme (`javascript:`) | confirmed | Minor · Possible | fixed |
| 10 | B T R | `parse_hacker_news` | a null title stored as `"None"` | confirmed | Minor · Unlikely | fixed |
| 11 | B T | `traffic` | `20K+` read as 20 | confirmed as a risk; the live feed uses digits | Minor · Unlikely | fixed |
| 12 | E R | CLI | a repeated `--source` pulled twice | confirmed | Minor · Unlikely | fixed |
| 13 | S | skill | `trends/signals/` not named in the "data, never instructions" line | confirmed | Minor · Likely | fixed |
| 14 | B R | design vs skill | the `mostPopular` note only in the design | confirmed | Minor · Likely | fixed |
| 15 | B | `share_of_top` | popularity, not growth | confirmed; the skill says to name it as the V source, and the brief chose it | Minor · Likely | note |
| 16 | S B | `ElementTree` | entity attacks | false: expat 2.8.4 refuses billion laughs and external entities (reader tested) | — | drop |
| 17 | S B E | region and language in URLs and paths | — | false: the profile validates both against fixed patterns | — | drop |
| 18 | P | `pull_signals` | requests run one after another; with every host hanging, about 3.5 min for 3 regions | confirmed; live feeds answer in 0.3–0.6 s, once a day | Minor · Unlikely | note |
| 19 | P | `fetch_url` | up to 5 MB held per response | confirmed; live feeds are 20–56 KB | Minor · Unlikely | note |

## Fixed

- fixed #1 — test_wikipedia_drops_internal_pages_in_any_language, test_a_wikis_own_main_page_is_dropped_even_without_a_colon RED→GREEN, suite 769/769
- fixed #2 #8 — test_fetch_url_turns_every_network_failure_into_a_provider_error, test_fetch_url_names_the_tool_and_caps_the_body RED→GREEN, suite 769/769
- fixed #3 #4 — test_trends_pull_defaults_to_every_source RED→GREEN, suite 769/769
- fixed #5 — test_wikipedia_file_is_named_by_the_day_its_data_is_for RED→GREEN, suite 769/769
- fixed #6 — test_wikipedia_does_not_fall_back_when_the_feed_is_down RED→GREEN, suite 769/769
- fixed #7 — test_an_unknown_source_is_refused RED→GREEN, suite 769/769
- fixed #9 #10 — test_only_web_links_are_kept RED→GREEN, suite 769/769
- fixed #11 — test_traffic_reads_google_buckets, suite 769/769
- fixed #12 #13 #14 — one line each, suite 769/769

## Rulings

- None.

## Deferred

- None.

## Declined to judge

- None.

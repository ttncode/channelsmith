# Keyless trend signals Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `channel-manager trends pull` writes the day's Google Trends, Wikipedia and Hacker News signals into `trends/signals/`, with a code-computed share of the top item.

**Architecture:** `scripts/trend_sources.py` holds one parser per feed and a `pull_signals` that fetches through an injectable `fetch`; the CLI writes one JSON file per source and query.

**Tech Stack:** Python 3.11+ standard library (`urllib`, `xml.etree`), pytest.

**Spec:** brief `.kiln/work/20261128-pull-keyless-trend-signals-google-trends/brief.md`.

## Global Constraints

- Feeds: `https://trends.google.com/trending/rss?geo=<CC>`, `https://wikimedia.org/api/rest_v1/metrics/pageviews/top/<lang>.wikipedia/all-access/<yyyy>/<mm>/<dd>`, `https://hn.algolia.com/api/v1/search?tags=front_page`.
- User-Agent `channel-manager/0.0.1 (trend research)`; timeout 30 s.
- At most 25 items per source and query.

## Risk flags

- none

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Google Trends RSS | two items, traffic `200+` and `1,000+` | items ranked by value, values 1000 and 200, `share_of_top` 1.0 and 0.2, news titles kept | — |
| Several regions | `regions: [US, GB]` | one Google Trends file per region | — |
| Wikipedia | top list with `Main_Page`, `Special:Search`, two articles | the two articles, titles with spaces, URLs on `<lang>.wikipedia.org` | — |
| Wikipedia not ready | 404 for yesterday | the day before is used | ProviderError when both fail |
| Language with region | `language: pt-BR` | `pt.wikipedia` | — |
| Hacker News | hits with points; one without URL | ranked by points; the URL falls back to the item page | — |
| A feed fails | HTTP 500 or unreachable | that source in `errors`; the others written | — |
| Malformed feed | XML or JSON that does not parse | that source in `errors` | — |
| Unknown source | `--source reddit` | — | argparse refuses |
| File | written | `trends/signals/<YYYY-MM-DD>-<source>[-<region>].json` | — |

## Review Focus

- A title with control characters or markup is stored as text, never followed.

---

### Task 1: parse, pull and write the signals

**Files:**
- Create: `scripts/trend_sources.py`, `tests/test_trend_sources.py`
- Modify: `scripts/channel_manager.py` (`trends pull`), `tests/test_cli.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** M

**Interfaces:**
- Produces: `parse_google_trends(xml: bytes) -> list[dict]`, `parse_wikipedia(body: bytes, *, lang: str) -> list[dict]`, `parse_hacker_news(body: bytes) -> list[dict]`, `pull_signals(profile: dict, *, sources: list[str], fetch: Fetch, now: datetime) -> dict`, `write_signals(channel_dir: Path, pulled: dict, *, now: datetime) -> list[Path]`.

- [ ] **Step 1: Write the tests.** Expected: FAIL.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

### Task 2: skill and design

**Files:**
- Modify: `skills/research-trends/SKILL.md`, `docs/design.md` (§4, §8.3), `skills/autopilot/SKILL.md` (daily light pass)
- Test: `tests/test_plugin_files.py`

**Acceptance:** the skill names `trends pull`, the hosts and `share_of_top` as V for these sources.
**Verification:** as Task 1.
**Depends on:** 1 · **Size:** XS

- [ ] **Step 1: Write the test.** Expected: FAIL.
- [ ] **Step 2: Write the text.**
- [ ] **Step 3: Run the suite.** Expected: PASS.

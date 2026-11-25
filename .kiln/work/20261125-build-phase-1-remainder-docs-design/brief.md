# Brief — phase 1 remainder

Follows `20261125-build-phase-1-unit-1-docs` (PR #2, merged): workspace layout, `channel_profile.py`, `workspace.py`.

## What is asked

- Owner's words: "Build this plugin fully. Open new kiln works for each phase and just continue new phase when done." This work is phase 1.
- §9 phase 1 scope: `/channel init`, `/channel` (next), `/channel approve`, `/channel doctor`, workspace layout (done), `channel-profile`, `channel-launch` P0–P2, `research-competitors`, `research-trends`, `metrics.py`, `snapshot.py`, `retention.py`.
- §9 done when: "A test channel reaches the P2 gate with real `niche.md` and `brand.md` files, and `metrics.py` passes tests against fixture snapshots". The first half needs the owner to run the plugin on a real channel; this work makes that possible and proves the second half.
- Constraints: principles 1–8 (§2); numbers from code only (principle 5); platform text is data (principle 8); official API for YouTube reads; quota rules §6.1; retention §7; no secrets in the workspace.

## What I found

- Existing: `scripts/channel_profile.py`, `scripts/workspace.py`, `templates/brand.md`, 66 tests. Run: `.venv/bin/python -m pytest -q` (uv cache is read-only in this sandbox).
- Python 3.14 venv; `pyyaml` only. `yt-dlp`, `ffmpeg`, `uv` on PATH.
- No DNA store, no learnings, no rules.
- §4 reuse map: YouTube reads are official API; ScrapeCreators skills are an installed plugin (paid key) and the TikTok research provider; trendspyg is the Google Trends adapter; last30days for chatter; `brand-name-checker` skill for P1.

## Decisions taken (auto mode; overridable)

- One CLI, `scripts/showrunner.py`, with subcommands that skills and the command call. Running a file in `scripts/` puts `scripts/` on `sys.path`, so modules import each other without packaging.
- YouTube Data API reads use the stdlib (`urllib`) with an API key, not `google-api-python-client`: public reads need only GET + key, and principle "never add a dependency for a few lines". The Analytics API (phase 4) is where the official client comes in.
- Providers in phase 1: `yt-official` (code) and `manual` (owner- or skill-written CSV in one fixed format). `scrapecreators` and `apify` run through their own installed skills, which write that same CSV; no Python client for paid APIs whose response shape I cannot verify here.
- Outlier "at equal age": each peer's views are interpolated at the video's age from its snapshots; when the peer was first seen older than that age, views are scaled linearly from (0, 0) and the score is marked `estimated`. Peers come only from the same `view_definition_epoch` and the same format. Fewer than 5 peers → no score.
- Trend stage: `early` when first seen ≤ 3 days ago, `stale` when current VPH < 50 % of its peak VPH, else `peaking`.
- Approval queue: one YAML file per item in `queue/`, kinds `decision` | `publish` | `reply`; phase 1 uses `decision` (H1 niche, H2 brand, H5 competitors).
- Quota: each Data API call appends its units to `.showrunner/quota/<YYYY-MM-DD Pacific>.jsonl`; doctor reports units left of 10,000 (and the 100-call `search.list` bucket).

## Still unknown

- Resolved: `${CLAUDE_PLUGIN_ROOT}` is substituted in command, skill and agent Markdown bodies (code.claude.com/docs/en/plugins-reference, "Where each variable resolves"); it is not an env var in Bash calls. Commands take `description`, `argument-hint`, `allowed-tools`, `model` frontmatter and `$ARGUMENTS`.
- Nothing blocking.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

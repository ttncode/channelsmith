# Brief — chore: rename to channelsmith, prepare the 0.1.0 public release

## What is asked

- The owner, 2026-11-29: "Let's handle any remaining point and release this plugin right now."
- Answers in the owner's question box: license "MIT (Recommended)"; release "Make the repo public", then "New public repo. But, Can we choose a professional name instead of channel-manager. It seems like a task instead of a tool or plugin."; name "channelsmith"; author "ttncode".

## What I found

- `claude plugin validate . --strict` (2026-11-28) fails on a missing README and LICENSE and warns on the missing author; the icon is a directory warning only.
- `plugin.json` and `pyproject.toml` still describe "YouTube and TikTok channels"; version 0.0.1.
- The old name appears as `channel-manager` (243), `channel_manager` (79) and `CHANNEL_MANAGER_*` (9) in 53 tracked files outside `.kiln/work/`; the CLI is `scripts/channel_manager.py`.
- Live data under the old name: the workspace state folder `~/workspace/showrunner-channels/.channel-manager/` (config, quota) and an empty `~/.config/channel-manager/decisions/`. The owner's API key sits in `~/.config/showrunner/…`, which `channel.md` names explicitly.
- No secret or token pattern in the 47 commits; 24 commits carry the owner's work email, so the public repo gets a re-authored copy of the history (a separate step after this change merges).

## Decisions taken (auto mode; overridable)

- Every spelling becomes `channelsmith`: plugin name, CLI `scripts/channelsmith.py`, workspace state `.channelsmith/`, default credentials and decisions under `~/.config/channelsmith/`, env var `CHANNELSMITH_AUTOPILOT`. Past `.kiln/work/` records keep the old name: they are history.
- The owner's workspace state folder is moved to `.channelsmith/`; the empty old decisions folder is left alone.
- MIT license, copyright "2026 ttncode"; `NOTICE` keeps the vendored tt-humanizer credit.
- `plugin.json`: version 0.1.0, author ttncode, license MIT, homepage and repository `https://github.com/ttncode/channelsmith`, a description naming YouTube, TikTok, Bluesky and Mastodon. `pyproject.toml` matches.
- `.claude-plugin/marketplace.json` lists the plugin from its own repo, so `/plugin marketplace add ttncode/channelsmith` installs it.
- README: what it does, install, first run, the approval model, platforms, safety limits, tests and benchmarks, status (not checked live on Bluesky or Mastodon; P2 pending).
- No icon in this release.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

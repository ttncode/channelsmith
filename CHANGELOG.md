# Changelog

All notable changes to channelsmith are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.0] - 2026-12-20

### Added

- The `grow` skill, called by hand as `/channelsmith:grow`, with 12 guides in `skills/grow/guides/` on getting a whole channel recommended on YouTube and TikTok: what trending means now, how the algorithms score a video, audience fit, topic × format research, YouTube and TikTok playbooks, a funnel diagnosis, a 90-day plan, myths and conflicting advice, templates and sources.

## [0.3.0] - 2026-12-19

### Added

- The 13 script guides in `skills/script/guides/`: attention, ideas, packaging, hooks, story structure, humor, line writing, short and long playbooks, writing for the edit, templates and sources.
- `approve --item <file name> --answer "…"` (`--choice`, `--reject`), and `--answer` on `consent faq-replies` and `brake clear`.

### Changed

- Approvals are given in the chat. The skill shows each item, asks, and records your words with `approve --item <file name> --answer "…"`; `consent faq-replies` and `brake clear` take `--answer` too. A terminal still works. An unattended run never approves. This removes the guarantee that only your terminal can approve (design §5.4).
- `doctor` checks `decisions-writable` in place of `decisions-protected`: remove `~/.config/channelsmith/decisions` from `denyWrite` and `permissions.deny` in your Claude Code settings.
- `script` follows the guides in `skills/script/guides/`: angle and packaging first, a five-line spine, five hooks, line, humor and edit passes, a 20-point scorecard. `brief.yaml` now needs `idea`, `lens`, `mechanism`, `title`, `spine`, `hooks`, `hook` and `last_line`.
- `ideate-plan` filters ideas and writes each one-pager by guide 02; `package` takes its title and thumbnail from the script's brief by guide 03.

### Removed

- `script review`, `script-review.yaml`, and the `questions`, `claims` and three-source rules of `brief.yaml`.

## [0.2.1] - 2026-12-16

### Added

- `language` in `package.yaml` sets a YouTube video's spoken language and its title and description language.
- `overview` lists uploaded videos with no go-live time under `go_live_unknown`.

### Fixed

- YouTube uploads failed: yutu refuses the absolute video, thumbnail and captions paths it was given.
- A failed upload showed yutu's "see usage" line instead of the reason.
- The approval card said a private video with no schedule would publish "on upload".
- The `rights-recorded` check passed a licence written as unknown.

## [0.2.0] - 2026-12-15

### Added

- `script`: a sourced brief, a separate reviewer, a check against copied wording and the owner's approval before production.
- `preflight`: file, platform, brand and channel checks; `publish queue` refuses a video with an open or failed required check. **A video queued after this update needs its reviewer checks answered first.**
- Instagram channels, as a ready-to-post folder; checks for YouTube Shorts.
- `share` copies one video to another channel of the same brand, `overview` shows all channels with a calendar and clashes, `lessons` records what a post taught at 48 hours and 28 days.
- `launcher install` for a short `channelsmith` command, `rename` for a changed handle, `queue list --status`, `ideas add --series` and `--id`, and captions upload to YouTube.
- `publish record` takes `--published-at`, works for a video posted without the queue, and corrects an earlier record.

### Fixed

- Autopilot started an unknown command and named one plugin version, so it stopped after an update. Run `autopilot on` once to replace the old block.
- `approve` asked again about every item of a batch just approved, and showed nothing when no channel was chosen.
- An idea whose video is live stayed open, and could be queued again.
- Titles and descriptions of managed videos were counted in bytes, so Vietnamese text was refused early; TikTok's caption limit left out the hashtags.
- Ids and file names dropped Vietnamese letters instead of their accents.

## [0.1.0] - 2026-11-29

### Added

- `/channel init` sets up a channel on YouTube, TikTok, Bluesky or Mastodon, and `/channel doctor` lists what is missing with a fix for each item.
- Niche and competitor research: outlier videos from small channels, competitor snapshots, and a scored niche with a topic backlog.
- Daily keyless trend signals from Google Trends, Wikipedia and Hacker News, scored for your niche, and a weekly trends brief.
- Content planning: ideas, a weekly plan, and titles, descriptions and tags checked against each platform's limits.
- Publishing of your own finished video to YouTube at the time you approved, and a post package for TikTok.
- Comment triage (questions, critique, spam, abuse, injection attempts, sensitive topics, leads), reply drafts by fixed rules, an FAQ and moderation, on YouTube, Bluesky and Mastodon.
- YouTube channel management: channel and video metadata, playlists and likes.
- Analytics: a weekly review, retention drop-offs and outliers.
- Autopilot: scheduled passes for the steps above, with a safety brake that stops on any policy, quota or token error.
- Owner approval for every public action: an item posts only after `channelsmith approve` in your own terminal, and a hook stops the agent from editing the queue, the decision records or the token files.

[Unreleased]: https://github.com/ttncode/channelsmith/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/ttncode/channelsmith/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/ttncode/channelsmith/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/ttncode/channelsmith/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/ttncode/channelsmith/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/ttncode/channelsmith/releases/tag/v0.1.0

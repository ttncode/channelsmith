# Changelog

All notable changes to channelsmith are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://github.com/ttncode/channelsmith/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ttncode/channelsmith/releases/tag/v0.1.0

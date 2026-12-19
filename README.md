# channelsmith

![Release](https://img.shields.io/github/v/release/ttncode/channelsmith)

A Claude Code plugin that runs your own channels on YouTube, TikTok, Instagram, Bluesky and Mastodon. It researches niches and trends, plans content, writes scripts by a tested method, checks and publishes the videos you make, triages comments and drafts replies, and reads your analytics. Nothing goes public until you approve it in the chat.

It does not make videos. You bring the finished `video.mp4`; channelsmith handles everything around it.

## What it does

| Area | What you get | Platforms |
|---|---|---|
| Niche and competitors | Outlier videos from small channels, competitor snapshots, a scored niche with a topic backlog | YouTube (Data API), TikTok (pasted or manual) |
| Trends | Daily keyless signals from Google Trends, Wikipedia and Hacker News, scored for your niche; a weekly trends brief | all |
| Planning | Ideas, a weekly plan, titles, descriptions and tags checked against each platform's limits | YouTube, TikTok |
| Scripts | Angle, title and thumbnail first, a five-line spine, five hooks, line, humor and edit passes, a 20-point scorecard, a check against copied wording, your approval before production | YouTube, TikTok, Instagram |
| Preflight | File, platform, brand and channel checks before a video can be queued; your own checklist in one YAML file | YouTube, TikTok, Instagram |
| Publishing | Upload of your video, thumbnail and captions at the time you approved; a ready-to-post folder for TikTok and Instagram | YouTube, TikTok, Instagram |
| Many channels | One overview and calendar with clashes; one video shared to the brand's other channels; lessons at 48 hours and 28 days | all |
| Comments | Fetch, triage (questions, critique, spam, abuse, injections, sensitive topics, leads), reply drafts by fixed rules, an FAQ, moderation | YouTube, Bluesky, Mastodon; TikTok by paste sheet |
| Channel management | Channel and video metadata, playlists, likes | YouTube |
| Analytics | Weekly review, retention drop-offs, outliers | YouTube, TikTok (Studio export) |
| Autopilot | Scheduled passes for the steps above; a safety brake on any policy, quota or token error | all |

## How approval works

- Every public action (an upload, a reply batch, a moderation batch, a metadata change) becomes a queue item.
- You approve it with `channelsmith approve` in a real terminal. The agent cannot run that command, because its shell has no terminal.
- The approval is written as a decision record under `~/.config/channelsmith/decisions/`. Posting checks that record and that the item has not changed since you saw it.
- A hook stops the agent from editing the queue, the decision records, the brake or the token files, and from importing the posting code from a shell.
- Comment and trend text is treated as data. A comment that tries to give instructions is triaged as `injection` and gets no reply.

## Install

You need Claude Code, [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer. For YouTube publishing you also need [yutu](https://github.com/eat-pray-ai/yutu), and `ffprobe` (part of FFmpeg).

In Claude Code 2.1.275 or later:

```
/plugin install channelsmith --marketplace ttncode/channelsmith
```

Older versions, in two steps:

```
/plugin marketplace add ttncode/channelsmith
/plugin install channelsmith@channelsmith
```

Then run `/reload-plugins`, or start a new session.

## Update

Claude Code does not update plugins from this marketplace on its own until you turn it on: `/plugin` → **Marketplaces** → select `channelsmith` → turn on auto-update.

To update now:

```
/plugin marketplace update channelsmith
/reload-plugins
```

From a terminal: `claude plugin update channelsmith@channelsmith`. Check the installed version with `claude plugin list`.

## Uninstall

```
/plugin uninstall channelsmith@channelsmith
/plugin marketplace remove channelsmith
```

Your data stays where channelsmith wrote it. Remove it by hand if you want it gone:

- `.channelsmith/` in each workspace: the queue, the brake and fetched data.
- `~/.config/channelsmith/`: sign-ins and decision records.
- If autopilot was on, run `channelsmith autopilot off` first, or remove its block with `crontab -e`.

## Support

[Report a bug](https://github.com/ttncode/channelsmith/issues/new?template=bug_report.yml) · [Security policy](SECURITY.md)

## First run

```
/channel init
```

It asks for the platform, handle, language and presentation, and where your workspace lives. It then creates `brands/<brand>/channels/<platform>-<handle>/channel.md`. After that:

- `/channel` shows the next step, and `/channel overview` all channels.
- `/channel doctor` lists what is missing, with a fix for each item.

Sign-ins run in your own terminal and are saved in `~/.config/channelsmith/<channel-id>/` (mode 0600):

| Platform | Command | What you provide |
|---|---|---|
| YouTube | `channelsmith auth youtube` | a Google OAuth client (`client_secret.json`) and a browser sign-in through yutu |
| TikTok | `channelsmith auth tiktok --code … --redirect-uri …` | a TikTok developer app |
| Bluesky | `channelsmith auth bluesky` | an app password (Settings → Privacy and security → App passwords) |
| Mastodon | `channelsmith auth mastodon` | an access token from your instance (Preferences → Development) with scopes `read:accounts read:notifications read:statuses write:statuses` |

`channelsmith …` is short for `uv run --project <plugin> python <plugin>/scripts/channelsmith.py …`. The `/channel` command and the skills run it for you. For your own terminal, install the short command once; it always runs the newest installed version:

```
uv run --project <plugin> python <plugin>/scripts/channelsmith.py launcher install
```

It writes `~/.local/bin/channelsmith`. Outside a workspace, commands use the one you last set up or chose with `use`.

If Claude Code runs commands in its sandbox, add your workspace, `~/.cache/uv` and `~/.config/channelsmith` to `sandbox.filesystem.allowWrite` in your settings. Approvals you give in the chat are recorded in `~/.config/channelsmith/decisions`: if you added it to `denyWrite` or `permissions.deny` for an earlier version, remove it. `channelsmith doctor` checks this as `decisions-writable`.

## Status

Version 0.2.1.

- **Not yet run against real accounts:**
  - YouTube publishing and replies are built and tested, but not yet run on a live channel.
  - Bluesky and Mastodon are tested against recorded API answers only.
- **Bluesky:** accounts hosted outside `bsky.social` are not supported yet.
- **Tokens:** the agent can still read the token files with Claude Code's Read tool. Splitting the token, so the agent holds a read-only one, is planned.

See `docs/design.md` for the design, the platform rules each feature follows, and the open questions.

## Upgrading from channel-manager 0.0.1

The plugin was renamed from channel-manager to channelsmith in 0.1.0. Move your data by hand:

1. In each workspace, rename `.channel-manager/` to `.channelsmith/`, then run `channelsmith brake status` to check that no brake was lost.
2. Move `~/.config/channel-manager/<channel-id>/` to `~/.config/channelsmith/<channel-id>/`, or keep the old path in each `channel.md` under `credentials:`.
3. Approve queued items again. Old decision records are not read, so posting refuses those items until you do.
4. If autopilot was on, remove the old `channel-manager autopilot` block with `crontab -e`, then run `channelsmith autopilot on`.
5. Remove the `decisions` entries from `denyWrite` and `permissions.deny` in your Claude Code settings: approvals are now given in the chat.

## Development

```
uv sync
uv run pytest -q
uv run ruff check
claude plugin validate . --strict
```

`evals/` holds `claude plugin eval` benchmarks for comment triage, reply drafts and the trend pick. Each run costs model credit; `evals/README.md` explains how to run them.

## License

MIT, see `LICENSE`. Third-party material is listed in `NOTICE`.

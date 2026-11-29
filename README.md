# channelsmith

A Claude Code plugin that runs your own channels on YouTube, TikTok, Bluesky and Mastodon. It researches niches and trends, plans content, publishes the videos you make, triages comments and drafts replies, and reads your analytics. Nothing goes public until you approve it in your own terminal.

It does not make videos. You bring the finished `video.mp4`; channelsmith handles everything around it.

## What it does

| Area | What you get | Platforms |
|---|---|---|
| Niche and competitors | Outlier videos from small channels, competitor snapshots, a scored niche with a topic backlog | YouTube (Data API), TikTok (pasted or manual) |
| Trends | Daily keyless signals from Google Trends, Wikipedia and Hacker News, scored for your niche; a weekly trends brief | all |
| Planning | Ideas, a weekly plan, titles, descriptions and tags checked against each platform's limits | YouTube, TikTok |
| Publishing | Upload of your video at the time you approved; a TikTok post package | YouTube, TikTok |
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

```
/plugin marketplace add ttncode/channelsmith
/plugin install channelsmith@channelsmith
```

## First run

```
/channel init
```

It asks for the platform, handle, language and presentation, and where your workspace lives. It then creates `brands/<brand>/channels/<platform>-<handle>/channel.md`. After that:

- `/channel` shows the next step.
- `/channel doctor` lists what is missing, with a fix for each item.

Sign-ins run in your own terminal and are saved in `~/.config/channelsmith/<channel-id>/` (mode 0600):

| Platform | Command | What you provide |
|---|---|---|
| YouTube | `channelsmith auth youtube` | a Google OAuth client (`client_secret.json`) and a browser sign-in through yutu |
| TikTok | `channelsmith auth tiktok --code … --redirect-uri …` | a TikTok developer app |
| Bluesky | `channelsmith auth bluesky` | an app password (Settings → Privacy and security → App passwords) |
| Mastodon | `channelsmith auth mastodon` | an access token from your instance (Preferences → Development) with scopes `read:accounts read:notifications read:statuses write:statuses` |

`channelsmith …` is short for `uv run --project <plugin> python <plugin>/scripts/channelsmith.py …`. The `/channel` command and the skills run it for you.

## Status

Version 0.1.0.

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
5. Update the `decisions-protected` entry in your Claude Code settings to the new path. `channelsmith doctor` prints the exact entry.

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

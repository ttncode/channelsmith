---
name: channel-launch
description: Launch a channelsmith channel from zero through gated phases P0 niche, P1 brand and P2 accounts (later phases P3–P5 come with the ideate-plan, publish and analyze skills). Use when the owner starts a new channel, runs /channel launch, or /channel next finds a channel in P0–P2.
---

# Channel launch

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

The phase lives in the front matter of the channel's `launch-checklist.md` (`phase: P0`). `channelsmith status` reads it, and says at least P4 once a video is live. `channelsmith init` creates the file with the platform's own steps; for an older channel without one, copy them from `${CLAUDE_PLUGIN_ROOT}/templates/launch-checklist.md`.

**A channel that already exists** (it has videos, a brand or a niche) does not start at P0. Ask the owner what is settled, write it into `niche.md` and `brand.md` in their words, set `phase:` to the first gate that is not met, and record each earlier post that matters: create `videos/<idea-id>/` (put its `video.mp4` there if you have it), then `channelsmith publish record <idea-id> --url … --video-id … --published-at …`.

A phase moves on only when every gate item is met and the owner approved its decision. Then set `phase:` to the next phase and say so.

| Phase | Gate before the next phase | Who | Output |
|---|---|---|---|
| P0 Niche | 3+ outliers from channels under 50k subs; a backlog of 50 topics; RPM tier known; sensitive-topic check passed | Agent researches, owner picks (H1) | `brands/<brand>/niche.md` |
| P1 Brand | One-line positioning; name and handles free; bio ≤ 80 chars; avatar and banner; voice profile | Agent drafts, owner approves (H2) | `brands/<brand>/brand.md` |
| P2 Accounts | YouTube: Brand Account, phone verification, 2FA, upload and AI defaults. TikTok: Personal account with its own email and phone. Instagram: a professional account. Bluesky: an app password, saved with `channelsmith auth bluesky` in the owner's terminal. Mastodon: an access token (Preferences → Development, scopes `read:accounts read:notifications read:statuses write:statuses`), saved with `channelsmith auth mastodon`. OAuth or API key connected; `channelsmith doctor` passes | **Owner only** (H3, H4) | `channel.md`, `launch-checklist.md` |

## P0 — niche

1. Ask the owner for 3–5 candidate niches or seed topics, or propose some from their interests.
2. For each candidate, follow `research-competitors` in order: discover (§1), queue the competitor approval (§2, H5), and after `/channel approve` snapshot (§3) and score (§4). Outliers exist only after a snapshot, and a snapshot only after H5. Then run the `research-trends` light pass.
3. Use only numbers the scripts printed: `score`, `level` and `subscribers` from `research/outliers.csv` (the "channels under 50k subs" gate reads `subscribers`), fit from `channelsmith trend-score`. Never estimate a number.
4. Write a shortlist from `${CLAUDE_PLUGIN_ROOT}/templates/niche.md`, one section per candidate, every gate field filled or marked missing.
5. Queue the pick (H1): write the shortlist to a file, then `channelsmith queue add --kind decision --title "Pick the niche" --origin channel-launch:P0 --body-file <file> --option <niche 1> --option <niche 2> …`.
6. After `/channel approve`, read the decided item's `choice`: write that niche to `brands/<brand>/niche.md`. Move to P1 when its gate items are all met.

## P1 — brand

1. Draft positioning (one line), name and handle options, a bio of 80 characters or less, the voice profile and an avatar and banner brief into the body of `brand.md`.
2. Check names and handles with the `brand-name-checker` skill.
3. Queue the approval (H2) with `channelsmith queue add --kind decision --title "Approve the brand" --origin channel-launch:P1 …`. On approval, keep the approved text in `brand.md`. Move to P2.

## P2 — accounts

1. Show the owner the P2 items of `launch-checklist.md`. The owner creates the accounts and ticks each box; never create an account or sign in for them.
2. Walk through the credentials setup that `channelsmith doctor` asks for.
3. When every P2 box is ticked and `channelsmith doctor` passes, set `phase: P3` and tell the owner phase 1 of the launch is done. In P3 the owner makes the first videos (5 long or 10 Shorts) from the approved plan and scripts; the plugin plans, scripts, checks, packages and publishes them.

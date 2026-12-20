---
name: grow
description: Grow a whole channelsmith channel so the platforms recommend it to strangers again and again on YouTube and TikTok — what "trending" means since YouTube dropped its Trending page, how the algorithms score a video, one audience and 3–4 pillars, topic × format research, YouTube and TikTok playbooks, a funnel diagnosis, a 90-day plan, myths and conflicting advice, and templates. Use only when the owner calls /channelsmith:grow.
disable-model-invocation: true
---

# Grow

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

The method is the guides in `${CLAUDE_PLUGIN_ROOT}/skills/grow/guides/`. Read `00-START-HERE.md` first, then the guide that matches what the owner asked. These guides cover the whole channel; making one good video is the `script` skill's guides in `${CLAUDE_PLUGIN_ROOT}/skills/script/guides/`.

- Never invent a number, study or quote. A creator's number is what worked on their channel: say whose it is.
- Where sources disagree, follow `09-Myths-and-Conflicting-Advice.md`: the platform's own docs, then what several independent sources agree on, then one person's experience.
- Platform features and eligibility (Hype, Creator Rewards, TikTok settings) change often. Tell the owner to check the current help page before acting on them.

## 1. Read the channel first

`brand.md`, `niche.md`, `research/patterns.md`, `learnings.md` and `channelsmith profile` for the platforms and formats. Answer for this channel, not in general.

## 2. Pick the guide

| The owner asks | Guide |
|---|---|
| Why no views, what is wrong | 07 diagnosis table, then 03 if the last 20 videos do not speak to one viewer |
| What to make next | 04 topic × format, with `channelsmith outliers` and the `research-trends` brief as the data |
| How to set up or clean up the channel | 03 profile steps; 06 §1 for TikTok settings |
| A video took off | 10 §G, within 24 hours |
| A plan | 08, with the cadence from `channelsmith profile` |
| "Should I…" on a disputed tactic | 09 |

## 3. Use the plugin's own numbers

- Outliers: `channelsmith outliers` scores views against the median of a channel's recent uploads (3× `notable`, 5× `study`). Guide 04's 2.5× average is a quick manual check; when both exist, cite the plugin's score.
- The 48-hour and monthly reviews of guide 07: `channelsmith lessons add … --stage 48h` and `channelsmith analyze review`. CTR and impressions are not in the Analytics API: ask the owner to read them in YouTube Studio.

## 4. Answer

One diagnosis or plan for this channel, each step naming its guide. When it changes what the channel makes next, offer to hand it to the `ideate-plan` skill.

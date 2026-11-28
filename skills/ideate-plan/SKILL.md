---
name: ideate-plan
description: Turn channel-manager research into a dated plan — ideas from gaps, trends, comment themes and learnings, each with a pillar, a format and a target date — and queue the weekly plan for the owner's approval. Use for /channel plan, the weekly planning run, or when the owner asks what to make next.
---

# Ideate and plan

Every `channel-manager …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channel_manager.py" …
```

## Inputs

- `research/gaps.md`, `trends/trends-YYYY-Www.md`, `comments/themes-*.md` (phase 5), `learnings.md`.
- `brands/<brand>/pillars.md`: every idea belongs to one pillar (Hub, Hero or Help).
- The channel's `formats` and `presentation` from `channel-manager profile`.

## Steps

1. Read `channel-manager ideas list`; never add an idea already there under another title.
2. For each new idea run `channel-manager ideas add --title … --pillar … --format short|long --target-date YYYY-MM-DD --source <file it came from>`.
3. For the week, pick ideas to fill the channel's cadence. For each, draft the hook (a tt-hook-scripter code T1–T10) and a 3–6 line outline.
4. Write the plan to a file and queue it: `channel-manager queue add --kind decision --title "Plan for week YYYY-Www" --origin ideate-plan --body-file <file>`. The owner approves the plan, including each hook and outline, in the weekly batch (design §8.4 step 1).
5. After approval, `channel-manager ideas status <id> approved` for each idea the owner kept, `dropped` for the rest. The owner makes the videos: the plugin does not script or render. When a finished video is in `videos/<id>/video.mp4`, set the idea to `ready` and go to the `package` skill.

Never invent a number for an idea (expected views, RPM); cite the outlier score or trend fit the scripts printed, with its file.

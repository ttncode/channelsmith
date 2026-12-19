---
name: ideate-plan
description: Turn channelsmith research into a dated plan — ideas from gaps, trends, comment themes and learnings, each with a pillar, a format and a target date — and queue the weekly plan for the owner's approval. Use for /channel plan, the weekly planning run, or when the owner asks what to make next.
---

# Ideate and plan

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

## Inputs

- `research/gaps.md`, `trends/trends-YYYY-Www.md`, `comments/themes-*.md` (phase 5), `learnings.md`, and `channelsmith lessons list`: what earlier hooks, topics and lengths did.
- `brands/<brand>/pillars.md`: every idea belongs to one pillar (Hub, Hero or Help).
- The channel's `formats` and `presentation` from `channelsmith profile`.

## Steps

1. Read `channelsmith ideas list`; never add an idea already there under another title.
2. For each new idea run `channelsmith ideas add --title … --pillar … --format short|long --target-date YYYY-MM-DD --source <file it came from>`. `--series` keeps the owner's own series name, and `--id` their own video number. `channelsmith overview` shows what the other channels already plan: avoid its `clashes`.
3. Run each idea through the filter of `${CLAUDE_PLUGIN_ROOT}/skills/script/guides/02-Idea-Angle-Research.md`, in order, and drop it at the first "no". For the week, pick survivors to fill the channel's cadence. For each, write the guide's idea one-pager (viewer, idea, lens, expectation, beat it with, mechanism, last line), a draft title, and one hook in a pattern of `${CLAUDE_PLUGIN_ROOT}/skills/script/guides/04-Hooks.md`.
4. Write the plan to a file and queue it: `channelsmith queue add --kind decision --title "Plan for week YYYY-Www" --origin ideate-plan --body-file <file>`. The owner approves the plan, including each one-pager and hook, in the chat (see `/channel approve`; design §8.4 step 1).
5. After approval, `channelsmith ideas status <id> approved` for each idea the owner kept, `dropped` for the rest. Write each kept idea's script with the `script` skill. The owner makes the videos: the plugin does not render. When a finished video is in `videos/<id>/video.mp4`, set the idea to `ready` and go to the `package` skill. Posting sets it to `published` by itself.

Never invent a number for an idea (expected views, RPM); cite the outlier score or trend fit the scripts printed, with its file.

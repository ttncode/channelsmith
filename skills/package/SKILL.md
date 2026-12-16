---
name: package
description: Package the owner's finished video for publishing — YouTube title, description, tags and a thumbnail brief scrubbed with humanizer, or the TikTok or Instagram caption — ready for the weekly approval batch. Use when the owner adds a video, for /channel publish, or when the owner asks to rework a title.
---

# Package

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

The owner's video is `videos/<idea-id>/video.mp4`; ask what it covers when the idea's outline does not say. Write `videos/<idea-id>/package.md` for the owner to read, and `videos/<idea-id>/package.yaml`, which `publish` reads and checks:

```yaml
# YouTube
title: "…"
description: "…"          # promise first, then the owner's chapters, then sources
tags: [trees, forests]
category_id: 27            # YouTube category number (27 Education, 28 Science & Technology, …)
language: en               # optional, BCP 47: the language of the voice, title and description
privacy: private           # private | unlisted | public; scheduled videos must be private
publish_at: 2026-12-01T15:00:00Z   # optional, future
made_for_kids: false
ai_disclosure: true        # realistic altered or synthetic content (design §6.1); the owner's answer, never a guess
thumbnail: thumbnail.png   # optional, relative to the video's folder
captions: captions.srt     # optional, relative to the video's folder
captions_language: en      # needed with captions
playlist_id: PL…           # optional
```

```yaml
# TikTok
caption: "…"
hashtags: [trees]
privacy_level: SELF_ONLY   # the owner picks: PUBLIC_TO_EVERYONE | MUTUAL_FOLLOW_FRIENDS | FOLLOWER_OF_CREATOR | SELF_ONLY
allow_comment: false       # comment, Duet and Stitch start off (design §6.2)
allow_duet: false
allow_stitch: false
cover_time_s: 1.5
ai_disclosure: true
```

```yaml
# Instagram Reel
caption: "…"
hashtags: [trees]
share_to_feed: true
cover_time_s: 1.5
ai_disclosure: true
```

The limits are in `${CLAUDE_PLUGIN_ROOT}/platforms/` (one file per platform); a caption and its hashtags count together.

For a video shared from another channel, write this channel's own text from the script: the same words pasted everywhere read as spam to the platforms and to followers of both.

## YouTube

- **Title**: keeps the hook's promise; draw on `research/patterns.md` title patterns, never copy a competitor's title.
- **Description**: the first two lines carry the promise; then chapter lines when the owner gives the times (long videos only; never guess a time); then sources for any fact.
- **Tags**: a few, specific to the topic.
- **Thumbnail brief**: one subject, at most 4 words of text, and what makes it different from the outliers' thumbnails.
- Scrub the title and description with the `humanizer` skill; it is for written copy.
- **Go-live time**: ask the owner when the video should go public and write it as `publish_at`, with its time zone. Without it a private video stays private until the owner changes it in Studio, and the plugin does not know when it went live.

## TikTok

- **Caption** with the `tt-caption-writer` skill, hashtags, and the cover frame time.
- The full post package (privacy choice, Duet/Stitch settings, the music-usage line) is built by the `publish` skill.

Ask the owner whether the video has realistic altered or synthetic content before writing `ai_disclosure`; without their answer, leave the field out so `publish queue` refuses the package.

Next: the `preflight` skill. The owner approves the package with the video in the weekly batch.

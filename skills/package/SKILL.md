---
name: package
description: Package a showrunner video that passed QC — YouTube title, description with code-computed chapters, tags and a thumbnail brief scrubbed with humanizer, or the TikTok caption — ready for the weekly approval batch. Use after QC passes, for /channel make, or when the owner asks to rework a title.
---

# Package

Every `showrunner …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/showrunner.py" …
```

Write `renders/<idea-id>/package.md`.

## YouTube

- **Title**: keeps the hook's promise; draw on `research/patterns.md` title patterns, never copy a competitor's title.
- **Description**: the first two lines carry the promise; then the chapters from `showrunner chapters <idea-id>` (long videos only, pasted as printed; none when it prints an empty list); then sources for any fact.
- **Tags**: a few, specific to the topic.
- **Thumbnail brief**: one subject, at most 4 words of text, and what makes it different from the outliers' thumbnails.
- Scrub the title and description with the `humanizer` skill; it is for written copy, not the spoken script.

## TikTok

- **Caption** with the `tt-caption-writer` skill, hashtags, and the cover frame time.
- The full post package (privacy choice, Duet/Stitch settings, the music-usage line) is built by the `publish` skill.

The owner approves the package with the video in the weekly batch.

---
name: channel-profile
description: Create, edit and validate a channelsmith brand.md and channel.md — the profile every other channelsmith skill reads first (language, presentation, formats, regions, voice, providers, credentials). Use when setting up a brand or channel, changing a channel setting, or when another skill reports an invalid profile.
---

# Channel profile

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

## Where things live

- `brands/<brand>/brand.md` — brand-wide defaults in its front matter, and positioning, voice, audience and visual identity in its body. Started from `${CLAUDE_PLUGIN_ROOT}/templates/brand.md`.
- `brands/<brand>/channels/<platform>-<handle>/channel.md` — the channel's own fields. Any field it leaves out is inherited from `brand.md` through `extends: ../../brand.md`.

## Fields

`id`, `platform` (`youtube` | `tiktok`), `handle` (starts with `@`), `language` (BCP 47), `regions` (country codes), `presentation` (`faceless` | `on-camera` | `hybrid`), `formats` (`short` ≤ 180 s, `long`), `voice.persona`, `account`, `auto_approve.replies` (only `[faq]`, off by default), `auto_approve.publish` (`after-batch` | `never`), `notify` (`slack` | `ntfy` | `none`), `providers.research`, `providers.transcripts`, `credentials`.

## Steps

1. Read the current profile: `channelsmith profile`. On exit 2, its `error` lists every field that is wrong.
2. Make a change by editing the front matter of `channel.md` (one channel) or `brand.md` (every channel of the brand). Keep YAML comments.
3. Validate again with `channelsmith profile` and show the owner the fields that changed.

## Rules

- Never write a secret into `brand.md`, `channel.md` or anywhere in the workspace. Tokens and API keys live in the `credentials` directory (`~/.config/channelsmith/<channel-id>/`), which must stay outside the workspace.
- `id` must equal the channel directory name, `<platform>-<handle without @>`. When the owner changed the handle on the platform, run `channelsmith rename --handle <new>`: it moves the directory and keeps the sign-in.
- Turning on `auto_approve.replies: [faq]` needs the owner's explicit words, and the date they said it goes in the body of `channel.md` (design §5.2).

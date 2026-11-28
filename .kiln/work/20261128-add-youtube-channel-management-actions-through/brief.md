# Brief — feat: YouTube channel management through the approval queue

Follows `20261128-rename-plugin-showrunner-channel-manager` (PR #14, merged).

## What is asked

- The owner's purpose for the plugin, 2026-11-28: "Create and manage channels on social media platforms" and "react to posts".

## What I found

- The plugin can upload a video, reply to comments and moderate held comments. It cannot change anything else on a channel: the channel's description and keywords, a published video's title, description, tags or privacy, playlists, or a like on a video.
- yutu v0.11.1 has these commands (read in its source, `cmd/` and `pkg/`): `channel update` (`--id`, `--title`, `--description`, `--keywords`, `--country`, `--defaultLanguage`), `video update` (`--id`, `--title`, `--description`, `--tags`, `--categoryId`, `--privacy`, `--playlistId`), `video rate` (`--ids`, `--rating like|dislike|none`), `playlist insert` (`--title`, `--description`, `--privacy`, `--channelId`), `playlistItem insert` (`--kind video`, `--kVideoId`, `--playlistId`, `--channelId`, `--privacy`). Each write takes `--yes` and `--output json`. `channel update` and `video update` read the current values first, so a field left out is kept.
- Each of these API writes costs 50 quota units (YouTube quota table, checked 2026-11-28).
- YouTube's developer policy asks for the user's "prior specific and express consent" for automated likes and other actions. The queue's terminal approval, one item per action, is that consent.
- No API exists for creator hearts, pinning a comment or community posts (posts: launch partners only until 2027).

## Decisions taken (auto mode; overridable)

- One queue kind, `manage`, one action per item: `channel-update`, `video-update`, `video-like`, `playlist-create`, `playlist-add`. The owner approves each in their terminal; `manage apply` runs yutu only for an approved item.
- `video-like` takes `like` or `none` (undo). No dislike. The design's non-goal "liking automatically" stays: a like is never auto-approved.
- The action comes as a YAML file the skill writes; code validates it before it is queued. YouTube only.
- Not built here: other platforms, deleting a video or playlist, channel banner and watermark.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

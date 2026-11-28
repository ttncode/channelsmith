# Brief — feat: Bluesky and Mastodon channels

## What is asked

- The owner's purpose, 2026-11-28: "Create and manage channels on social media platforms … Respond to comments, react to posts, answer questions".
- The owner, 2026-11-28, on the next step (Bluesky and Mastodon, #20): "Go ahead".

## What I found

- Research (2026-11-28): both are free and need no app review. Bluesky signs in with an app password (`com.atproto.server.createSession`); Mastodon with an access token the owner makes under Preferences → Development.
- Bluesky lexicons (read from `bluesky-social/atproto` `packages/api/lexicons`, 2026-11-28): `app.bsky.notification.listNotifications` takes `reasons[]`, `limit` ≤ 100 and `cursor`; a notification has `uri`, `cid`, `author`, `reason`, `record`, `indexedAt`. `app.bsky.feed.getPosts` takes up to 25 `uris`. A reply record carries `reply.root` and `reply.parent`, each `{uri, cid}`; post text is at most 300 graphemes.
- Mastodon docs (read 2026-11-28): `GET /api/v1/notifications` takes `types[]`, `max_id`, `limit` ≤ 80; a `mention` carries `account.acct` and `status`. `POST /api/v1/statuses` takes `status`, `in_reply_to_id`, `visibility` (public, unlisted, private, direct) and an `Idempotency-Key` header (kept 1 hour); scope `write:statuses`. `GET /api/v1/accounts/verify_credentials` needs `read:accounts`. The docs do not say whether a reply without an @mention notifies the author.
- The engage flow already separates the platform-free parts (triage, select, lint, queue, owner approval) from two client calls: fetch comments and `client.reply(comment_id, text)`. YouTube is the only platform with a client; TikTok uses a paste sheet.
- Video commands (publish, weekly review) assume `youtube` or `tiktok`.

## Decisions taken (auto mode; overridable)

- `platform` accepts `bluesky` and `mastodon`. Handles: `@name.bsky.social` (any Bluesky handle) and `@user@instance`; the channel id stays `<platform>-<handle without @>`.
- `channel-manager auth bluesky` and `auth mastodon` run in the owner's terminal: they read the app password or token without echo, check it against the platform, and save `bluesky.json` or `mastodon.json` (0600) in the credentials directory. The agent never sees or types the secret.
- `engage fetch` on these platforms writes the same comments file as YouTube: replies and mentions from the last days (Bluesky reasons `reply`, `mention`, `quote`; Mastodon type `mention`), without the channel's own posts. Mastodon HTML is turned into plain text.
- `engage post` replies through the platform: Bluesky looks up the parent post and its thread root at posting time; Mastodon looks up the status, starts the reply with `@author`, and keeps the parent's visibility (a reply to a private or direct post never becomes public). Mastodon gets an `Idempotency-Key` per comment, so a retried reply is not posted twice within an hour.
- Reply cap per run: 15 on both.
- `doctor` checks the credentials file is present and private, and that a sign-in works.
- Publish, weekly review and moderation refuse these platforms with a plain message: they have no videos and no moderation in this change.
- Likes (the `heart` action), text posts and Bluesky and Mastodon trends are later works.

## Still unknown

- Whether the live APIs answer as the docs say: no test account exists; every test uses recorded answers. The first real fetch is the check.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

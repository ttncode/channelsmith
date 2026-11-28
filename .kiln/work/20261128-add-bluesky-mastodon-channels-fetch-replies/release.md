# Release — Bluesky and Mastodon channels

- `platform: bluesky` (handle `@name.bsky.social`) and `platform: mastodon` (handle `@user@instance`, a plain domain) are comment channels: `engage fetch` reads replies, mentions and quotes (Bluesky) or mentions without DMs (Mastodon); `engage post` posts the batches the owner approved.
- Each reply goes only to the comment the owner approved: the client reads the post at posting time and refuses when its text is not the approved quote. Mastodon replies start with `@author`, keep the parent's visibility and content warning, and may mention no one else. A retried reply is not posted twice (Mastodon `Idempotency-Key`; Bluesky reads the thread first).
- `channel-manager auth bluesky|mastodon`, run in the owner's terminal, reads the app password or token without echo, checks it signs in as the channel's handle (Mastodon: after the owner types the instance back), and saves it 0600.
- Requests that carry a token never follow a redirect. The approval guard refuses shell commands that import either client or `channel_manager`, or name `bluesky.json` / `mastodon.json`.
- `doctor` checks the saved sign-in; publish, weekly review, analyze and moderation refuse these platforms; FAQ auto-approve stays off on them.
- Not checked live: no test account; every test uses recorded answers.

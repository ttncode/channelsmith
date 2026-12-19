---
name: publish
description: Publish approved channelsmith videos — queue the owner's finished videos, batch the week for the owner's approval, upload to YouTube through yutu, and hand TikTok and Instagram videos over as a ready-to-post package; log every post. Use for /channel publish, after the weekly batch is approved, or when the owner asks what is scheduled.
---

# Publish

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

Nothing goes public without the owner's approval (design principle 3). Ask the owner in the chat and record their answer with `channelsmith approve` (see `/channel approve`); `publish run` posts only items approved that way. A plugin hook also refuses edits to queue files, yutu write commands and yutu MCP write tools: every approval goes through that one command.

## 1. Queue

The plugin does not make videos. The owner puts the finished file at `videos/<idea-id>/video.mp4`; mark the idea with `channelsmith ideas status <idea-id> ready`. For every ready idea with a `videos/<idea-id>/package.yaml` (the `package` skill writes it):

`channelsmith publish queue <idea-id>` — refused unless `video.mp4` exists, `package.yaml` is valid and the `preflight` skill's checks pass. Each refusal names what is missing: fix that, don't work around it. The item records the video's length and pins `video.mp4`, the thumbnail and the captions by SHA-256; a file changed after approval is refused at posting time.

After a failed YouTube upload, the idea is queued again only with `--retry`, once the owner has checked YouTube Studio that no copy went up.

## 2. Batch

`channelsmith publish batch --week YYYY-Www` lists every pending publish item in one decision. The owner sees it in `/channel approve` with everything each item will post, what the preflight skipped or advises, and what approving confirms.

- `auto_approve.publish: after-batch`: approving the batch approves every item it lists; the items are then not asked about again.
- `auto_approve.publish: never`: the owner also approves each item.

## 3. Post

`channelsmith publish run --all` posts every approved item and reports the ones that were not approved. One failure does not stop the rest; a failed item is marked `failed` with its error.

- **YouTube** — yutu uploads with the package's privacy, or privately with `publish_at` for a scheduled release, and sets the AI-disclosure flag, the thumbnail and the playlist in the same call. Captions named in `package.yaml` go up right after (400 quota units); when `captions` in the result says they were not uploaded, the video itself is up: the owner adds them in Studio. 100 uploads a day at most (own quota bucket). Uploads from unverified API projects are no longer locked private (YouTube, 2026-11-02), but the owner's account settings may still default some to private.
  When `go_live_at` in the result is empty, the video is private with no schedule. If the owner schedules or publishes it in Studio, wait until it is public, then run `channelsmith publish record <idea-id> --url <url> --video-id <id> --published-at <the time it went public>`. Without `--published-at` the current time is saved, and the early comment passes and lessons count from the wrong hour.
- **TikTok, `publish.tiktok_mode: package`** (the default): `queue/tiktok-<idea-id>/` gets the video, caption, cover and a checklist. Tell the owner to post it in the app (touchpoint W2), then record it: `channelsmith publish record <idea-id> --url <post url> --video-id <id>`.
- **TikTok, `publish.tiktok_mode: inbox`**: the video goes to the owner's TikTok inbox; they finish the post in the app, then `publish record` as above. TikTok allows at most 5 pending inbox shares in 24 h.

- **Instagram** is always a package: `queue/instagram-<idea-id>/` gets the video, caption, cover and a checklist; the owner posts the Reel in the app, then `publish record` as above. (Posting a local file through Instagram's API needs a Facebook Login app and a linked Page; not built.)

`publish record` also works for a video the owner posted without the queue, as long as `videos/<idea-id>/` exists. When it went live earlier, add `--published-at 2026-12-02T16:26:15Z`: the early comment passes and the 48-hour lesson count from that time. Recording the same video id again corrects the record.

Every post is logged in `published/<idea-id>.yaml` and `published/publish-log.md` with its id, URL and go-live time; the go-live time starts the early comment passes (phase 5).

## Sign-in (owner, once per channel)

- **YouTube**: create a Google Cloud OAuth client of type "Desktop app", save it as `<credentials>/client_secret.json`, then the owner runs in a terminal: `! uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" auth youtube`. While the Google app is in Testing, its tokens expire after 7 days: `channelsmith doctor` says when to sign in again. Set `youtube: {oauth_testing: false}` in `channel.md` once the app is verified.
- **TikTok (inbox mode only)**: save `{client_key, client_secret}` as `<credentials>/tiktok-app.json`, sign in on TikTok's authorize page with the `video.upload` scope, then `channelsmith auth tiktok --code <code> --redirect-uri <the registered URI>`. TikTok's PKCE and redirect rules for desktop apps were not verified; if the exchange fails, keep package mode.
- `channelsmith mcp-config --write` adds one yutu MCP server per YouTube channel to the workspace `.mcp.json`, for reading in chat; the hook refuses its write tools, and every upload goes through `publish run`.

Never sign in for the owner, never print a token, and never post an item the owner has not approved.

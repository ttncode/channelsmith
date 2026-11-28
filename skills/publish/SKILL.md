---
name: publish
description: Publish approved channel-manager videos — queue the owner's finished videos, batch the week for the owner's approval, upload to YouTube through yutu, and hand TikTok videos over as a package or an inbox draft; log every post. Use for /channel publish, after the weekly batch is approved, or when the owner asks what is scheduled.
---

# Publish

Every `channel-manager …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channel_manager.py" …
```

Nothing goes public without the owner's approval (design principle 3). The owner approves in their own terminal with `channel-manager approve` (see `/channel approve`); `publish run` posts only items approved there. A plugin hook also refuses edits to queue files, yutu write commands and yutu MCP write tools: it is defence in depth, not the boundary.

## 1. Queue

The plugin does not make videos. The owner puts the finished file at `videos/<idea-id>/video.mp4`; mark the idea with `channel-manager ideas status <idea-id> ready`. For every ready idea with a `videos/<idea-id>/package.yaml` (the `package` skill writes it):

`channel-manager publish queue <idea-id>` — refused unless `video.mp4` exists and `package.yaml` is valid. Each refusal names what is missing: fix that, don't work around it. The item records the video's length and pins `video.mp4` by SHA-256; a video changed after approval is refused at posting time.

After a failed YouTube upload, the idea is queued again only with `--retry`, once the owner has checked YouTube Studio that no copy went up.

## 2. Batch

`channel-manager publish batch --week YYYY-Www` lists every pending publish item in one decision. The owner sees it in `/channel approve` with each item's title, privacy, schedule, AI disclosure, length and file.

- `auto_approve.publish: after-batch`: approving the batch approves every item it lists.
- `auto_approve.publish: never`: the owner also approves each item.

## 3. Post

`channel-manager publish run --all` posts every approved item and reports the ones that were not approved. One failure does not stop the rest; a failed item is marked `failed` with its error.

- **YouTube** — yutu uploads with the package's privacy, or privately with `publish_at` for a scheduled release, and sets the AI-disclosure flag, the thumbnail and the playlist in the same call. 100 uploads a day at most (own quota bucket). Uploads from unverified API projects are no longer locked private (YouTube, 2026-11-02), but the owner's account settings may still default some to private.
- **TikTok, `publish.tiktok_mode: package`** (the default): `queue/tiktok-<idea-id>/` gets the video, caption, cover and a checklist. Tell the owner to post it in the app (touchpoint W2), then record it: `channel-manager publish record <idea-id> --url <post url> --video-id <id>`.
- **TikTok, `publish.tiktok_mode: inbox`**: the video goes to the owner's TikTok inbox; they finish the post in the app, then `publish record` as above. TikTok allows at most 5 pending inbox shares in 24 h.

Every post is logged in `published/<idea-id>.yaml` and `published/publish-log.md` with its id, URL and go-live time; the go-live time starts the early comment passes (phase 5).

## Sign-in (owner, once per channel)

- **YouTube**: create a Google Cloud OAuth client of type "Desktop app", save it as `<credentials>/client_secret.json`, then the owner runs in a terminal: `! uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channel_manager.py" auth youtube`. While the Google app is in Testing, its tokens expire after 7 days: `channel-manager doctor` says when to sign in again. Set `youtube: {oauth_testing: false}` in `channel.md` once the app is verified.
- **TikTok (inbox mode only)**: save `{client_key, client_secret}` as `<credentials>/tiktok-app.json`, sign in on TikTok's authorize page with the `video.upload` scope, then `channel-manager auth tiktok --code <code> --redirect-uri <the registered URI>`. TikTok's PKCE and redirect rules for desktop apps were not verified; if the exchange fails, keep package mode.
- `channel-manager mcp-config --write` adds one yutu MCP server per YouTube channel to the workspace `.mcp.json`, for reading in chat; the hook refuses its write tools, and every upload goes through `publish run`.

Never sign in for the owner, never print a token, and never post an item the owner has not approved.

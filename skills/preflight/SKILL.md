---
name: preflight
description: Check a finished channelsmith video before it is queued — measured file checks, platform rules, the brand's and channel's own checklist, a separate reviewer's answers with evidence, and the owner's confirmations on the approval card. Use for /channel preflight <idea-id>, before every `publish queue`, and when the owner wants to add a check to a channel.
---

# Preflight

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

`publish queue` runs the same checks and refuses a video with a failed or unanswered `blocker` or `required` check.

## Run it

1. `channelsmith preflight run <idea-id>`. It needs `video.mp4` and a valid `package.yaml`. Fix every `fail`; `recommended` ones are advice.
2. For the `open` checks, start a fresh agent (the Agent tool) that did not make the video. Give it the list of open checks, `video.mp4`, `package.yaml`, the script, and the channel's last five videos. It looks at frames and listens or reads the captions, then writes one answer per check:

   ```yaml
   honest-packaging: {result: pass, note: "title's promise is paid off at 0:41"}
   no-third-party: {result: fail, note: "news photo at 0:12 has no licence"}
   ```

   A check it cannot judge is a `fail` with the reason. Never answer these yourself, and never copy an old answer.
3. `channelsmith preflight answer <idea-id> --file <file>`, then run step 1 again.
4. Checks marked `owner` are not yours to answer: the approval card lists them, and approving confirms them.

Changing the video, package, script, thumbnail, captions or `rights.yaml` cancels every answer. So finish the files first.

A `required` check can be skipped for one video when the owner says so: `channelsmith preflight waive <idea-id> <check-id> --reason "<the owner's words>"`. The reason is printed on their card. A `blocker` cannot be skipped. Never waive on your own judgement.

## A channel's own checklist

Later files add to the earlier ones:

1. `${CLAUDE_PLUGIN_ROOT}/platforms/common.yaml` and the platform's file (do not edit; a plugin update replaces them)
2. `brands/<brand>/preflight.yaml`
3. `brands/<brand>/channels/<id>/preflight.yaml`

```yaml
include:                             # optional: an existing handbook of checklists
  - file: assets/handbook/checklists.json
    stages: [C6, C8]                 # checklist ids to use
    skip: [C8-1]                     # items that can only be answered after posting
    owner: [C8-3]                    # items only a person can answer
checks:
  - {id: vertical, severity: blocker}          # a plugin check: its severity can only go up
  - id: no-cure-words
    who: code                        # code | reviewer | owner
    severity: blocker                # blocker | required | recommended
    rule: banned_words
    value: [cure, heal]
    formats: [short]                 # optional; default both
    text: No promise of a cure.
```

Rules for `who: code`: `min_seconds`, `max_seconds`, `max_megabytes`, `min_short_side` (pixels), `shape` (list of `vertical`, `square`, `landscape`), `video_codec` (list), `has_audio`, `loudness_lufs` (`[quietest, loudest]`), `max_true_peak` (dBFS), `has_thumbnail`, `has_captions`, `no_placeholders`, `banned_words` (list, title, caption, description and tags only), `not_posted_before`, `format_as_planned`, `script_approved`, `rights_recorded`.

Ask the owner before adding or changing a check in their files.

## Keep the platform rules true

`channelsmith overview` lists under `rules_to_recheck` each platform file not compared with the official pages for 31 days. Open its `sources`, compare the numbers, and tell the owner what changed. The files belong to the plugin: the fix is a plugin change, not an edit in place.

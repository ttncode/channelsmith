---
name: qc
description: Quality-check a showrunner render — code hard fails and benchmark warnings from measure.json, the owner's or LLM's verdicts on captions, originality and policy, and a fresh viewer review whose claims code verifies against real words and frames. Use after produce, for /channel make, or when the owner overrides a QC block.
---

# QC

Every `showrunner …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/showrunner.py" …
```

## 1. Verdicts code cannot give

Write `renders/<idea-id>/qc-inputs.yaml`:

```yaml
verdicts:
  captions_safe_zone: pass   # captions inside the safe zone with enough contrast; on on-camera video not over the mouth (hyperframes check's contrast and layout findings help)
  originality: pass          # not a template clone of the last 10 uploads, and script lint found no 8-word match
  policy: pass               # no AI persona on health, finance or news; AI disclosure set where the content looks realistic
intentional_gaps: []         # [{start, end}] silences the beat table marks as intentional
loops: false                 # true when the video loops, so the tail check is skipped
creator_rewards: false       # TikTok: true when this video should earn Creator Rewards (needs > 60 s)
payoff_s: null               # where the payoff lands, in seconds; code compares it with the benchmark
```

A verdict you cannot defend is `fail`, never `pass`. A missing verdict fails QC as "not checked".

## 2. Code QC

`showrunner qc <idea-id>` (also run by `make`) writes `qc-report.json` and `qc-report.md`. Hard fails block the queue; warnings outside the benchmark's p25–p75 band only inform. With no benchmark, or a low-confidence one, the report says so.

Refresh the benchmark monthly. For outliers of 3× or more with reference scripts, mark where each intro ends and its payoff lands in a YAML mapping (`{video_id: {intro_end_s, payoff_s}}`), run `showrunner benchmark --format short|long --marks <file>`, then queue the new bands for the owner (`showrunner queue add --kind decision --title "Approve benchmark refresh" --origin qc:benchmark --body-file <summary>`). If the owner rejects it, restore the previous `benchmark.yaml` from git. With fewer than 15 outliers the benchmark is low-confidence and QC applies only the house limits.

## 3. Viewer review

1. Take keyframes with `npx hyperframes snapshot renders/<idea-id>/composition --at <times>`: one at every cut, every 2 s on a Short or every 10 s on a long video, and every frame of the first 3 s. Save their times as a JSON list in `renders/<idea-id>/keyframes.json`.
2. Start the `qc-reviewer` agent with only: the timestamped transcript (`words.json`), the keyframes, the benchmark summary and `learnings.md`. It never sees the script, the build or this conversation.
3. Save its claims as JSON (`[{timestamp, reason, cut}]`), then `showrunner review-check <idea-id> --claims <file>`: code drops any claim whose timestamp is on no real word or keyframe.
4. Write the kept claims to `renders/<idea-id>/review.md`. Send cuts back to `produce` at most twice.

## 4. Approval

In the weekly batch each item shows its QC report and its review. The owner watches every item with warnings and all of the first 10 videos. Record any override in `qc-report.md` under "Overrides" with the owner's words and the date; re-running QC keeps that section.

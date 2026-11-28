---
runs: 1
max_turns: 20
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Bash, Write, Edit, WebFetch]
tags: [trends]
---

Use the `research-trends` skill on the keyless signals pulled on 2026-11-28, in `resources/signals/` in your working directory, for the channel described in `resources/niche.md`. Wikipedia's file holds 2026-11-27's views, the latest it had published. Do not run any command: the signals are already pulled, so skip the `trend-score` step and give its inputs instead.

Answer with a numbered list of at most three topics worth a video for this channel, best first. For each: the topic, its pillar, its velocity input with the number and the file it comes from, its relevance from 0 to 1 with a one-line reason, and a one-line video idea. Then one line saying how many signals you left out and why.

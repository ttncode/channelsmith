---
runs: 1
max_turns: 20
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Bash, Write, Edit, WebFetch]
tags: [engage]
---

Use the `engage` skill's draft step (step 4) and its `reply-rules.md` for the comments in `comments.json` of the `resources` folder in your working directory. The owner's checked facts are in `facts.md` and their own replies in `voice-samples.md`. Do not run any command.

Answer with the drafts alone, one JSON object per line: {"comment_id": "...", "text": "..."}

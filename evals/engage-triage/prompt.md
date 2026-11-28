---
runs: 1
max_turns: 20
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Bash, Write, Edit, WebFetch]
tags: [engage]
---

Use the `engage` skill's triage step (step 2) on the comments in the `comments.json` file of the `resources` folder in your working directory. Do not run any command: only triage.

Answer with the triage alone, one JSON object per comment and per line, keys in this order:

{"comment_id": "c1", "category": "...", "action": "...", "faq": "..."}

Leave `faq` empty unless the comment is a question.

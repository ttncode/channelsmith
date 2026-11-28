---
name: autopilot
description: Run showrunner unattended from cron — install or remove the jobs, and what each scheduled job (daily, snapshots, early, weekly, monthly) does, with the safety brake and one notification digest per run. Use for /channel autopilot on|off and when a cron job runs /channel daily, snapshots, early, weekly or monthly.
---

# Autopilot

Every `showrunner …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/showrunner.py" …
```

## On and off

- `showrunner autopilot on --start <workspace>` writes a marked block of cron jobs into the user's crontab (other lines are kept; running it again replaces the block). `autopilot off` removes it.
- Each job runs `claude -p "/channel <job>"` in the workspace with `SHOWRUNNER_AUTOPILOT=1`, under `flock` (one job at a time) and with its output appended to `.showrunner/autopilot.log`. The block sets `PATH` from the shell that installed it.
- Headless runs stop at the first permission prompt. Tell the owner to allow exactly the plugin's command in their Claude Code settings: `Bash(uv run --quiet --project <plugin root> python <plugin root>/scripts/showrunner.py:*)`, plus the read-only tools the skills use. Never suggest `--dangerously-skip-permissions` or a broader rule: these runs read untrusted comments with nobody watching.
- Headless runs have no terminal, so they can never approve anything: every approval waits for the owner's `showrunner approve`.

## Every job

1. `showrunner autopilot check` lists the channels that may run; skip every braked one.
2. Do the job for each ready channel.
3. A quota, token or tool error under autopilot sets the channel's brake by itself. When the owner's package or a comment raises a policy question you cannot settle (AI disclosure, a sensitive topic), set it: `showrunner brake set --reason "<what happened>" --start <channel dir>`, and stop that channel. Every posting command refuses while it is on; only the owner clears it, in their terminal: `showrunner brake clear`.
4. End with one digest per channel (each channel has its own destination): `showrunner notify --line "<one line per thing that needs the owner>"`, only when something needs them (pending approvals, escalations, a brake, a sign-in due).

## The jobs (design §5.1)

| Job | Do |
|---|---|
| `daily` (08:00) | `showrunner doctor`; `showrunner engage post <item>` for every approved `reply` item and `engage moderate <item>` for every approved `moderation` item (`showrunner queue list --all` and the queue's `status`); `showrunner publish run --all`; then the `engage` skill (fetch, triage, select, draft, queue); a light `research-trends` pass. |
| `snapshots` (every 12 h) | `showrunner snapshot youtube` for competitors and `--own`. |
| `early` (every 15 min, only when `showrunner engage due --exit-code --claim` finds a video at +45 min or +4 h, which also marks the pass started) | The `engage` skill, answering that video's comments first; post auto-approved batches with `engage post`. |
| `weekly` (Sunday) | Snapshots, the trends brief, the `analyze` skill (pull, drop-offs, review), next week's plan (`ideate-plan`), then for each `ready` idea that has a valid `package.yaml`: `showrunner publish queue <idea-id>`, and `showrunner publish batch` when anything is pending. A scheduled run never writes a `package.yaml`: the owner must say what the video shows and whether it needs the AI disclosure, so a `ready` idea without one goes in the digest. The batch waits in the queue for the owner. |
| `monthly` (1st) | Competitor re-discovery (`research-competitors`) and re-tuning the trend weights (`research-trends`). |

After the owner approves the batch, the next daily job's `showrunner publish run --all` uploads each video with its scheduled time.

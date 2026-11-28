---
name: autopilot
description: Run channel-manager unattended from cron — install or remove the jobs, and what each scheduled job (daily, snapshots, early, weekly, monthly) does, with the safety brake and one notification digest per run. Use for /channel autopilot on|off and when a cron job runs /channel daily, snapshots, early, weekly or monthly.
---

# Autopilot

Every `channel-manager …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channel_manager.py" …
```

## On and off

- `channel-manager autopilot on --start <workspace>` writes a marked block of cron jobs into the user's crontab (other lines are kept; running it again replaces the block). `autopilot off` removes it.
- Each job runs `claude -p "/channel <job>"` in the workspace with `CHANNEL_MANAGER_AUTOPILOT=1`, under `flock` (one job at a time) and with its output appended to `.channel-manager/autopilot.log`. The block sets `PATH` from the shell that installed it.
- Headless runs stop at the first permission prompt. Tell the owner to allow exactly the plugin's command in their Claude Code settings: `Bash(uv run --quiet --project <plugin root> python <plugin root>/scripts/channel_manager.py:*)`, plus the read-only tools the skills use. Never suggest `--dangerously-skip-permissions` or a broader rule: these runs read untrusted comments with nobody watching.
- Headless runs have no terminal, so they can never approve anything: every approval waits for the owner's `channel-manager approve`.

## Every job

1. `channel-manager autopilot check` lists the channels that may run; skip every braked one.
2. Do the job for each ready channel.
3. A quota, token or tool error under autopilot sets the channel's brake by itself. When the owner's package or a comment raises a policy question you cannot settle (AI disclosure, a sensitive topic), set it: `channel-manager brake set --reason "<what happened>" --start <channel dir>`, and stop that channel. Every posting command refuses while it is on; only the owner clears it, in their terminal: `channel-manager brake clear`.
4. End with one digest per channel (each channel has its own destination): `channel-manager notify --line "<one line per thing that needs the owner>"`, only when something needs them (pending approvals, escalations, a brake, a sign-in due).

## The jobs (design §5.1)

| Job | Do |
|---|---|
| `daily` (08:00) | `channel-manager doctor`; `channel-manager engage post` and `channel-manager engage moderate` (each runs every approved item of its kind in the channel's queue); `channel-manager publish run --all`; `channel-manager manage apply`; then the `engage` skill (fetch, triage, select, draft, queue); a light `research-trends` pass, starting with `channel-manager trends pull`. |
| `snapshots` (every 12 h) | `channel-manager snapshot youtube` for competitors and `--own`. |
| `early` (every 15 min, only when `channel-manager engage due --exit-code --claim` finds a video at +45 min or +4 h, which also marks the pass started) | The `engage` skill, answering that video's comments first; post auto-approved batches with `engage post`. |
| `weekly` (Sunday) | Snapshots, the trends brief, the `analyze` skill (pull, drop-offs, review), next week's plan (`ideate-plan`), then for each `ready` idea that has a valid `package.yaml`: `channel-manager publish queue <idea-id>`, and `channel-manager publish batch` when anything is pending. A scheduled run never writes a `package.yaml`: the owner must say what the video shows and whether it needs the AI disclosure, so a `ready` idea without one goes in the digest. The batch waits in the queue for the owner. |
| `monthly` (1st) | Competitor re-discovery (`research-competitors`) and re-tuning the trend weights (`research-trends`). |

After the owner approves the batch, the next daily job's `channel-manager publish run --all` uploads each video with its scheduled time.

---
name: autopilot
description: Run channelsmith unattended from cron — install or remove the jobs, and what each scheduled job (daily, snapshots, early, weekly, monthly) does, with the safety brake and one notification digest per run. Use for /channel autopilot on|off and when a cron job runs /channel daily, snapshots, early, weekly or monthly.
---

# Autopilot

Every `channelsmith …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" …
```

## On and off

- `channelsmith autopilot on --start <workspace>` writes a marked block of cron jobs into the user's crontab (other lines are kept; running it again replaces the block). `autopilot off` removes it.
- Each job runs `claude -p "/channelsmith:channel <job>"` in the workspace with `CHANNELSMITH_AUTOPILOT=1`, under `flock` (one job at a time; a daily or weekly job waits up to an hour for a running one) and with its output appended to `.channelsmith/autopilot.log`. The block sets `PATH` from the shell that installed it and looks up the newest installed plugin version at run time. A block installed by 0.1.0 does neither: run `autopilot on` once after updating.
- Headless runs stop at the first permission prompt. Tell the owner to allow exactly the plugin's command in their Claude Code settings: `Bash(uv run --quiet --project <plugin root> python <plugin root>/scripts/channelsmith.py:*)`, plus the read-only tools the skills use. Never suggest `--dangerously-skip-permissions` or a broader rule: these runs read untrusted comments with nobody watching.
- Headless runs have no owner in the chat, so they never approve anything, give consent or clear a brake: the code refuses under `CHANNELSMITH_AUTOPILOT`, and every approval waits for the owner's next `/channel approve`.

## Every job

1. `channelsmith autopilot check` lists the channels that may run; skip every braked one.
2. Do the job for each ready channel.
3. A quota, token or tool error under autopilot sets the channel's brake by itself. When the owner's package or a comment raises a policy question you cannot settle (AI disclosure, a sensitive topic), set it: `channelsmith brake set --reason "<what happened>" --start <channel dir>`, and stop that channel. Every posting command refuses while it is on; only the owner clears it: in a chat session, tell them the reason, ask, and record their yes with `channelsmith brake clear --answer "<their words>"`.
4. End with one digest per channel (each channel has its own destination): `channelsmith notify --line "<one line per thing that needs the owner>"`, only when something needs them (pending approvals, escalations, a brake, a sign-in due).

## The jobs (design §5.1)

| Job | Do |
|---|---|
| `daily` (08:00) | `channelsmith doctor`; `channelsmith engage post` and `channelsmith engage moderate` (each runs every approved item of its kind in the channel's queue); `channelsmith publish run --all`; `channelsmith manage apply`; `channelsmith overview` and `channelsmith lessons list` for the digest; then the `engage` skill (fetch, triage, select, draft, queue); a light `research-trends` pass, starting with `channelsmith trends pull`. |
| `snapshots` (every 12 h) | `channelsmith snapshot youtube` for competitors and `--own`. |
| `early` (every 15 min, only when `channelsmith engage due --exit-code --claim` finds a video at +45 min or +4 h, which also marks the pass started) | The `engage` skill, answering that video's comments first; post auto-approved batches with `engage post`. |
| `weekly` (Sunday) | Snapshots, the trends brief, the `analyze` skill (pull, drop-offs, review), next week's plan (`ideate-plan`), then for each `ready` idea that has a valid `package.yaml`: the `preflight` skill, then `channelsmith publish queue <idea-id>`, and `channelsmith publish batch` when anything is pending. A scheduled run never writes a `package.yaml`: the owner must say what the video shows and whether it needs the AI disclosure, so a `ready` idea without one goes in the digest, as does one whose preflight fails. It never waives a check. The batch waits in the queue for the owner. |
| `monthly` (1st) | Competitor re-discovery (`research-competitors`) and re-tuning the trend weights (`research-trends`). |

After the owner approves the batch, the next daily job's `channelsmith publish run --all` uploads each video with its scheduled time.

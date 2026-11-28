# Brief — chore: rename the plugin to channel-manager

Follows `20261128-remove-video-production-plugin-script-produce` (PR #13, merged).

## What is asked

- The owner, 2026-11-28: "Change the plugin name if necessary. I think showrunner is not a good name and not related to this purpose".

## What I found

- The name is in 233 places: the manifest, `pyproject.toml`, `scripts/showrunner.py` (the CLI and its `prog`), the workspace state directory `.showrunner/`, the default credentials directory `~/.config/showrunner/<channel-id>/`, the env var `SHOWRUNNER_AUTOPILOT`, the hook's patterns, every skill's command line and the design.
- A channel's credentials path is written in its own `channel.md`, so an existing channel keeps reading its keys where they are.
- One workspace exists (the owner's). No cron job is installed.

## Decisions taken (auto mode; overridable)

- New name: `channel-manager`. It says what the plugin does and matches the `/channel` command. A showrunner makes a show; this plugin no longer makes anything.
- CLI file `scripts/channel_manager.py`, shown in skills as `channel-manager …`. Workspace state `.channel-manager/`. Default credentials for a new channel `~/.config/channel-manager/<channel-id>/`. Env var `CHANNEL_MANAGER_AUTOPILOT`.
- No fallback to the old names: the one workspace is moved by hand after the merge (`mv .showrunner .channel-manager`). Its credentials stay where `channel.md` points.
- The GitHub repository and the local folder keep their names; renaming them is the owner's.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.

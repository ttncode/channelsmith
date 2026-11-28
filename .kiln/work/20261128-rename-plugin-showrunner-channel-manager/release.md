# 20261128-rename-plugin-showrunner-channel-manager — the plugin is named channel-manager

## Change
- Renamed: the plugin, its CLI file (`scripts/channel_manager.py`, shown as `channel-manager …`), the workspace state directory (`.channel-manager/`), the default credentials directory for a new channel (`~/.config/channel-manager/<channel-id>/`) and the autopilot env var (`CHANNEL_MANAGER_AUTOPILOT`).

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 598 tests (checked)
- [x] `crontab -l` holds no autopilot block under the old markers (checked)

## Release steps
1. Merge the pull request.
2. The owner, in their own terminal, in the channels workspace: rename the state directory to `.channel-manager` (the agent's hook refuses that move).
3. The owner re-enables the plugin under its new name in Claude Code and updates any permission rule that names the old CLI file.

## After release
- [ ] `channel-manager doctor` runs on the owner's workspace (confirm)

## Rollback
- Trigger: the plugin fails to load under the new name.
- Steps: `git revert -m 1 <merge sha>`, and rename the state directory back.
- Time: one revert commit.

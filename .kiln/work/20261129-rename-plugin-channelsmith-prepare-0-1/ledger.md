Task 1: complete (tests: .venv/bin/python -m pytest -q -p no:cacheprovider → exit 0)
Task 1: Ruling: `test_the_new_name_keeps_one_spelling_per_use` now catches misspellings of the new name (`channel-smith`, `ChannelSmith`) — the rename made its old pattern match only correct text — cost if wrong: none; the old-name check lives in test_plugin_manifest.
Task 1: Ruling: no icon — the directory profile wants one only for a directory submission, which was not asked — cost if wrong: a warning when submitting.
Task 1: Ruling: the owner workspace state folder was moved to `.channelsmith/` (agent-writable workspace data); the empty `~/.config/channel-manager/decisions/` is left for the owner — cost if wrong: none; nothing reads it.

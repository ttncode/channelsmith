# Release — channelsmith 0.1.0

- The plugin is now **channelsmith**: CLI `scripts/channelsmith.py`, workspace state `.channelsmith/`, credentials and decision records under `~/.config/channelsmith/`, env var `CHANNELSMITH_AUTOPILOT`. The README's "Upgrading from channel-manager 0.0.1" lists the by-hand moves.
- Release files: README, MIT LICENSE, `plugin.json` with author, license, homepage and repository, and `.claude-plugin/marketplace.json` so `/plugin marketplace add ttncode/channelsmith` installs it.
- The approval guard refuses only code that imports the posting modules; prose such as "from channelsmith" in a commit message passes.
- `/channel init` offers Bluesky and Mastodon.
- `claude plugin validate . --strict` passes; 903 tests pass.

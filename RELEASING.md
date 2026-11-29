# Releasing channelsmith

channelsmith is a Claude Code plugin. Users get a new version when `.claude-plugin/plugin.json` changes on `main` and they update; the tag and GitHub release record it.

## Steps

1. `bash scripts/bump-version.sh <version>`, then `bash scripts/bump-version.sh --check`, then `uv lock`.
2. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [<version>] - <YYYY-MM-DD>` and add the compare links.
3. `uv run pytest -q`, `uv run ruff check`, `claude plugin validate . --strict`.
4. Commit `chore(release): v<version>`, annotated tag `v<version>` with message `channelsmith <version>`.
5. Push `main`, then the tag. `.github/workflows/release.yml` creates the release from the changelog section.
6. As a user: `/plugin marketplace update channelsmith`, then `claude plugin list` shows the new version.

## Skipped checklist items

- **`.githooks/pre-push`**: not added. The project's kiln setup owns git's hooks and refuses a change to `core.hooksPath`; `validate.yml` runs the same version check and `claude plugin validate . --strict` on every push and pull request.
- **Icon** (`.claude-plugin/icon.png`): not added yet. It is needed only for a plugin directory submission, which has not been made; add the final icon before the first one.

# Install — the status hub on a new PC


1. Clone the hub to `<workspace>\hub` (private git: `git clone <your private hub repo URL>`). This PC only pulls from now on — `git pull`; changes are made on the editor PC only (README "Changing the hub"). Workspace = the folder holding your project folders.
2. Back up `~/.claude/CLAUDE.md` (`CLAUDE.md.bak_<date>`) and replace it with `install\global_CLAUDE.md`.
3. **Merge** `permissions.additionalDirectories` · `hooks.SessionStart` · `hooks.SessionEnd` · `hooks.PostToolUse` · `language` from `install\settings_example.json` into `~/.claude/settings.json`. Use this PC's paths and your language.
   - The global-config copy (`tools/sync_global.py`) runs only on the PC that edits the hub — `editor` in `tools/hub_pc.json`. When the editor PC changes, set that line to the new PC name (`echo %COMPUTERNAME%`); add it to `folders` to keep using the same copy folder.
   - Moving an existing PC as-is: in step 2 use `knowhow\<folder>\global_CLAUDE.md` (full copy) instead of the install version, and fill only the `<removed>` slots from `settings.sanitized.json`.
4. Test: `python -I tests\test_hub.py` → `ALL PASS`.
   - Status check (pre-commit: every § in the status file's next / waiting items must be in the todo file): in each git project run `python -I tools\check_status_coverage.py --install <repo>` (the hub repo too). Test `python -I tests\test_status_coverage.py`. A project without a matching todo file (`todo.md` · `남은작업_현황.md`) is not checked.
5. Open a new session in any project → ask "status" and check that "[hub] Project status: …" reached the context.

## Moving existing projects
- git projects: leave them. The first session creates the cell (`location.md`) and the CLAUDE.md pointer. A legacy root `현황.md` is used as the status file (`status.md` wins if both exist).
- A non-git project's root `현황.md`: **the user decides** whether to move it into the cell. The hook never moves or deletes files. If moved, check the project CLAUDE.md pointer points at the cell.

## Revert
- Restore the global CLAUDE.md from `.bak_*` and remove the added keys from settings. The hub folder and the `hub:begin~end` block in project CLAUDE.md files do no harm if left (remove just that block if you want).

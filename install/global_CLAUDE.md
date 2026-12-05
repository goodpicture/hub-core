# Global rules (all projects)

- **Reply in the user's language** — the language of the user's messages, or `language` in `~/.claude/settings.json`. Records and commit messages too (code, commands and file names stay as they are).

## Records — the status hub (hub)
With several projects, records are kept in one place: the workspace **hub** (`<workspace>\hub\`). The rules are the hub's `README.md`.
Here "status" means `status.md` (legacy projects: the root `현황.md`).

- **Session start:** the start hook names the location in one line ("[hub] Project status: …"). **Read that status file first.** A bare "status" is answered from that file.
- No hook line: look at the `hub:begin` block in the project CLAUDE.md → else the project root `status.md` → else the root `현황.md`.
- **Reading more of the detailed records:** if the status file answers it, stop there. Otherwise, in order:
  1. Find only the section you need with `index.md` (legacy `색인.md`) or `grep`.
  2. Read only that section. Never read a whole `progress_*.md`. Two or three sections at a time.
  3. Before reading, say in one line what you are looking for. If you can't, ask the user instead. If two or three look too few, ask first.
  4. If you can't find it, say "not found in the detailed records" — don't guess.
- **Wrap-up:** "wrap up", "session close", "clear" → update the status file. Details go as a new section in that cell's (or the git project's) `progress_*.md` (legacy `진행현황_*.md`); the status file only says where.
- **Wrap-up checklist — run it before saying the records are done** (even if the user only asks "can I clear now?"). One line per item: updated / no change / not applicable.
  ① status file ② new progress section + handoff section ③ todo ④ index — register sections written and looked up ⑤ files the project says to update at wrap-up ⑥ commit the record files. Say what was skipped.
- The status file stays under 60 lines: last updated · now · next · waiting on the user · lines to keep · run lines · where table. No past history or long explanations; remove finished items.
- Don't write "done" for a test you didn't run or something you didn't check.
- Other record rules (source tags · replacement · index) follow the hub `README.md`. Open it only when needed.

## Know-how (hub\knowhow\)
- Reading: only when new work or an error overlaps a topic in `knowhow\index.md` — read just that entry. Not at session start.
- Writing: at wrap-up, add anything reusable across projects (pitfalls · fixes · verified settings). Only what was checked. Format and upkeep follow the hub `README.md`.

## Process rules — enforce rules with checks, not sentences
Enforcement and the directory boundary table live per project (project CLAUDE.md or `.claude/`). A rule with an empty enforcement slot is unfinished.
- R1 If the same correction comes twice, don't add a sentence — propose a lint · type · test · hook that blocks it.
- R2 No stopgaps (TODO · FIXME · HACK · sleep/timers to fix timing · comments justifying temporary code). If one seems needed, stop and report. Don't copy existing stopgaps; report where they are.
- R3 Directories are dependency boundaries. If an import must cross one, report instead of working around it.
- R4 Never make checks pass by editing check configs, tests or boundary definitions. If a check looks wrong, report it with evidence.
- R5 A "done" report carries evidence (run log · test output · screenshot, whichever applies). The person reviews evidence, boundary violations and changes to R4 paths rather than every line.

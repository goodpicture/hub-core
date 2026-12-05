# hub-core

by gray

**Give Claude Code a memory that survives `/clear` — one status file per project, read first at every session start.**

Plain Markdown files and a few Python hooks (standard library only). No server, no database, no extra model.

## Before / after

| Without | With hub-core |
|---|---|
| Every new session starts from zero — you explain the project again. | The session-start hook names the project's `status.md` and Claude reads it first. |
| Notes end up scattered across chats, files and memory. | One place per project: `status.md` (now · next · waiting on you, under 60 lines) + `progress_*.md` (details). |
| Claude reads whole log files and burns context. | Details are found by section through `index.md` or `grep`, two or three at a time. |
| "Done" with nothing to show for it. | A wrap-up checklist before every clear, and "done" needs evidence (test output · log · screenshot). |
| Many projects or PCs drift apart. | `list.md` shows every project in one line; the hub is a git repo you sync between PCs. |

## Install in 3 steps

Needs: Claude Code and Python 3 on `PATH`.

1. **Clone** this repo as `<workspace>\hub` — the folder that holds your project folders — and push it to a **private** repo of your own: your project records will live here.
2. **Wire it up**: back up `~/.claude/CLAUDE.md`, replace it with `install/global_CLAUDE.md`, then merge the hooks from `install/settings_example.json` into `~/.claude/settings.json` (replace `<workspace>` with your path).
3. **Check**: open Claude Code in any project and type `status`. You should see `[hub] Project status: …`, and the project gets its own cell in the hub.

Details, moving existing projects and how to revert: `install/INSTALL.md`. The full rules follow below.

---

# Status hub (hub) — the rules

These are the record-keeping rules for every project. The global CLAUDE.md and each project CLAUDE.md only point here.
"Status" means `status.md` (legacy projects: `현황.md`).

## Language

- English is the default. **Reply and write records in the user's language** — the language of the user's messages, or `language` in `~/.claude/settings.json` when it is set.
- The session-start hook picks the same language for its messages and for new cell templates: `HUB_LANG` env var → `language` in `~/.claude/settings.json` → English. Templates in another language go in `templates/<lang>/` (Korean included).
- Installing: copy `install/global_CLAUDE.md`.
- File and folder names stay as they are (English, or the legacy Korean names below).

## Layout

```
<workspace>\
├── hub\                  ← this folder (the hub). A private git repo kept in sync between PCs
│   ├── README.md         the rules (this file)
│   ├── list.md           one line per project (generated)
│   ├── templates\  tools\  tests\  install\
│   └── <project>\        a cell with the same name as the project folder
│       ├── status.md      current state · next steps (under 60 lines)
│       ├── todo.md        list and section numbers only
│       ├── index.md       section lookup (generated)
│       └── progress_*.md  detailed records (the canonical record)
└── <projects>\           code
```

- **git projects** (have .git) keep records inside the project, so records and code share commits. The cell holds only `location.md`.
- **Legacy names**: for git projects the status file is the root `status.md`, or the old `현황.md` if there is none. Old detailed records `진행현황_*.md` and index `색인.md` keep their names; the tools read both. Don't rename them.
- The session-start hook (`tools/session_start.py`) creates the cell the first time a session opens, and appends a pointer block (`<!-- hub:begin -->` … `<!-- hub:end -->`) to the project CLAUDE.md.
- **Moving a project to another PC**: git projects carry their records already (the cell is recreated). For other projects the hook keeps a copy of the cell in `<project>\.hub\` (written at session start and end; the hub cell stays the original). On a PC where the cell is missing, the hook restores it from that copy — just move the project folder. If the copy is newer than an existing cell, it is not overwritten and the user is asked.
- Memory inside local-model apps (`memory/`, `memory_graph/` …) belongs to that app. Don't mix it with the hub.

## Session

- **Start**: read the status file the hook names (`status.md`, legacy `현황.md`) first. A bare "status" (Korean: 「현황」「진행현황」) is answered from this file. If it answers the question, stop there.
- **Reading more**: ① find the section with `index.md` (legacy `색인.md`) or grep ② read only that section — never a whole `progress_*.md`, two or three sections at a time ③ before reading, say in one line what you are looking for; if you can't, ask the user instead; if two or three sections look too few, ask first ④ if you can't find it, say "not found in the detailed records" — don't guess.
- **Wrap-up**: on "wrap up", "session close", "clear" (Korean: 「세션 정리」「정리해줘」「마무리」「세션 클리어」) run the **wrap-up checklist** below.
- **Ending**: when a track is done or the context is getting long, write a handoff section (next start step 1 · left unchanged · how to revert) and open a new session.

## Wrap-up checklist

Run this **before saying the records are done** — including when the user only asks "can I clear now?". Report one line per item: updated / no change / not applicable.

1. **Status file** — "Last updated", "Now", "Next", "Waiting on the user" match what happened this session. Finished items removed.
2. **Progress** — a new section for each decision or result, and a handoff section (next start step 1 · left unchanged · how to revert).
3. **Todo** — items started, finished or parked this session are updated.
4. **Index** — sections written *or looked up* this session are registered (`build_index.py --add …`).
5. **Extra files the project names** — any file the project CLAUDE.md or the status file's "Where" table says to update at wrap-up (e.g. a plain-language summary).
6. **Commit** — record files are committed (git projects). Unrelated changes are left alone and named.

If an item was skipped or could not be checked, say so — don't report it as done.

## status.md (under 60 lines)

Put in: ① last updated date ② current state in a line or two ③ next steps in order ④ what waits on the user ⑤ lines to keep and decisions ⑥ how to run and test, one line each ⑦ a table of where the detailed documents are.
Leave out: past history · anything code or git already tells · long explanations. Remove finished items.
Don't write "done" for a test you didn't run or something you didn't check. Say what was not checked.

## Progress (canonical record, progress_*.md)

- Records go only here. Not in Claude memory (memory goes stale and still gets recalled as if true).
- Never edit the text of a past section. Write a new section + a one-line pointer at the end of the old one.
- Section header: `### number. Title (YYYY-MM-DD, user|AI)`.
- Start item lines with the source: `Observed:` `User:` `Proposal:` `Inference:` `Not observed:` (Korean records: `관측:` `사람:` `제안:` `추론:` `미관측:`). Don't cite `Inference:` or `Proposal:` as fact until a later `Observed:` backs it.
- Replacing: `Replaces: §X` in the new section and `→ Replaced by: §Z` at the end of the old one, at the same time.
- Index: whenever you write or look up a section, `python <hub>/tools/build_index.py --dir <cell> --add <number>`. Staleness: `--check`. Default index file is `index.md` (legacy projects: `--out 색인.md`).
- Judgments and reports claim only what was observed. "Pass" means pass within the tests that were run.
- Grep the progress records before asking the user or searching the web. Don't ask again for what the user already gave.

## New PC

`install\INSTALL.md`. In short: clone the hub to `<workspace>\hub` → replace the global CLAUDE.md with `install\global_CLAUDE.md` → merge the hook, the hub folder permission and `language` into the global settings (`install\settings_example.json`).

## Know-how (hub\knowhow\)

- Only what is reusable across projects: pitfalls · fixes · verified settings. History and project-specific detail stay in `progress_*.md`.
- Layout: `knowhow\index.md` (entry id · file · one line) + topic files (`gpu.md`, `python.md` …). PC setup and global-config copies live in `knowhow\pc_<name>\`.
- Entry header: `id` · `tags` · `verified` (date · what was checked) · `source` (project · section).
- Only what was actually run and checked. No guesses.
- If an entry on the same topic exists, rewrite it instead of appending. Delete entries shown to be wrong.
- Reading: only when new work or an error overlaps an index topic — read just that entry. Not at session start.
- Writing: at wrap-up, add anything reusable.
- Tool catalog: `knowhow\catalog.md` — every outside tool · skill · MCP server · engine that was installed, tried or reviewed (address · what · where · state · source). The `tools/catalog_lookup.py` prompt hook shows the matching row when a pasted address or name is in it, and says "not in the catalog" otherwise. Add or fix one row in the session that looked at it.
- Global-config copies: on the editor PC (`tools/hub_pc.json`) the `tools/sync_global.py` hook updates them. Other PCs' versions are uploaded by the person and added by hand.

## Changing the hub — on the editor PC only

- The hub's rules, tools and templates (`README*.md` · `tools/` · `templates/` · `install/` · `tests/`) are changed **only on the editor PC (`<workspace>\hub`)** → test → commit → `git push`.
- Other PCs (laptop, this-PC) **only pull**: `git pull` in the hub folder. Don't edit, commit or push there. If something needs fixing, note it for the editor PC.
- When `install/global_CLAUDE*.md` changes, the receiving PC also replaces `~\.claude\CLAUDE.md` with it (back up first).

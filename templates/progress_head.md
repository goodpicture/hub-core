# progress — __NAME__ volume 1 (__DATE__)

> This project's records are written **only here**. Numbers, conclusions and state all live in this file (and later volumes).
> Memory (the Claude memory folder) holds **one pointer** to this file, nothing else.

## Discipline

- Never edit the text of a past section. If something changes, write **a new section + a one-line pointer at the end of the old one**.
- Section header (indented example):

        ### <number>. Title (YYYY-MM-DD, user|AI)

  Number is an integer or a sub-number like `594-3`. `user` = decided by the user, `AI` = written by the AI.
- Start each item line with its **source**. Don't mix.
  - `Observed:` what you ran or read yourself. Say where.
  - `User:` what the user said.
  - `Proposal:` not decided yet.
  - `Inference:` a thought drawn from observations. Don't cite it as fact until a later `Observed:` backs it.
  - `Not observed:` what you did not check. "Pass" only means pass within what was run.
- When replacing something: `Replaces: §X` in the new section and `→ Replaced by: §Z` at the end of the old one, **in the same commit**.
  Free-text corrections are not read by the index. Only these fixed lines are.
- Append new sections at the **end** of this file. When it gets long (about 6000 lines) open a new volume `progress_<date>.md`.
  The index treats the last volume by date as current.

## Handoff section

Write it when ending a session. The next session reads from here.

        ### <number>. Handoff (YYYY-MM-DD, AI)

        - Next start, step 1: ...
        - Left unchanged: ...
        - How to revert: ...

---

### 1. Start (__DATE__, user)

Observed: the status hub session-start hook created this cell.
Observed: created `status.md` · `todo.md` · this file. Index: `python ../tools/build_index.py --dir . --add 1`.

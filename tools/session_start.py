"""session_start.py — Claude Code 세션 시작 훅(SessionStart). 표준 라이브러리만.

하는 일 (워크스페이스 아래 프로젝트에서 세션이 열릴 때만):
  1. 허브에 그 프로젝트 칸이 없으면 템플릿으로 만든다.
     - git 프로젝트(.git 있음): 칸에 `location.md` 만. 기록은 프로젝트 안에 남는다.
     - 그 밖: 칸에 `status.md` · `todo.md` · `progress_<날짜>.md`.
  2. 프로젝트 CLAUDE.md 에 「hub:begin/end」 포인터 블록이 없으면 덧붙인다(없으면 새로 만든다).
     이미 있는 내용은 안 건드린다.
  3. `list.md` 를 다시 쓴다.
  4. 표준출력 한두 줄 = 세션 컨텍스트에 들어간다: 이 프로젝트 현황 파일 위치(git 프로젝트는 루트 status.md, 없으면 옛 현황.md).
허브 = 이 파일의 상위 폴더, 워크스페이스 = 허브의 상위 폴더.
어떤 오류가 나도 세션을 막지 않는다(항상 exit 0). 두 번 돌려도 결과가 같다.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.dirname(HERE)
WS = os.path.dirname(HUB)
TPL = os.path.join(HUB, "templates")
BEGIN, END = "<!-- hub:begin -->", "<!-- hub:end -->"

sys.path.insert(0, HERE)
import hub_list  # noqa: E402


def fill(name: str, text: str, **kw: str) -> str:
    text = text.replace("__NAME__", name).replace("__DATE__", date.today().isoformat())
    for k, v in kw.items():
        text = text.replace("__%s__" % k, v)
    return text


def tpl(fn: str) -> str:
    """Template in the user's language (templates/<lang>/), else the English default (templates/)."""
    loc = os.path.join(TPL, hub_list.lang(), fn)
    return io.open(loc if os.path.isfile(loc) else os.path.join(TPL, fn), encoding="utf-8").read()


MSG = {
    "en": {"status": "[hub] Project status: %s%s — read it first at session start. Never read the detailed records whole; "
                     "find sections with index.md (legacy 색인.md) or grep, two or three at a time. Reply in the user's language. Rules: %s",
           "missing": " (not yet — create it)",
           "made": "[hub] Created: %s%s", "cell": "hub cell ", "ptr": "CLAUDE.md pointer",
           "legacy": "[hub] Old records inside the project: %s — read these first if the cell status.md is empty. "
                     "The user decides whether to move them into the cell (nothing moved or deleted).",
           "err": "[hub] Hook error (session continues): %s",
           "restored": "[hub] Restored this project's hub cell from the copy inside the project: %s (project moved from another PC?).",
           "newer": "[hub] The copy inside the project (%s) is newer than the hub cell — not overwritten. "
                    "Ask the user which one to keep."},
    "ko": {"status": "[hub] 이 프로젝트 현황: %s%s — 세션 시작에 가장 먼저 읽는다. 상세 기록은 통째로 읽지 말고 index.md(옛 색인.md)·grep 으로 절만(한 번에 두세 개). 규칙: %s",
           "missing": " (아직 없음 — 만들 것)",
           "made": "[hub] 새로 만듦: %s%s", "cell": "허브 칸 ", "ptr": "CLAUDE.md 포인터",
           "legacy": "[hub] 옛 기록이 프로젝트 안에 있음: %s — 칸 status.md 가 비어 있으면 이것부터 읽는다. "
                     "칸으로 옮길지는 사람이 정한다(옮기거나 지우지 않음).",
           "err": "[hub] 훅 오류(세션은 계속): %s",
           "restored": "[hub] 프로젝트 안 사본으로 허브 칸을 되살림: %s (다른 PC에서 옮겨 온 프로젝트?).",
           "newer": "[hub] 프로젝트 안 사본(%s)이 허브 칸보다 새로움 — 덮지 않음. 어느 쪽을 쓸지 사람에게 묻는다."},
}


def put(path: str, text: str) -> bool:
    """없을 때만 쓴다. 썼으면 True."""
    if os.path.exists(path):
        return False
    io.open(path, "w", encoding="utf-8").write(text)
    return True


def project_of(cwd: str) -> str | None:
    """cwd 가 워크스페이스 아래 프로젝트 안이면 프로젝트 이름(첫 칸), 아니면 None."""
    try:
        rel = os.path.relpath(os.path.abspath(cwd), WS)
    except ValueError:  # 다른 드라이브
        return None
    if rel == "." or rel.startswith(".."):
        return None
    name = rel.split(os.sep)[0]
    if os.path.normcase(os.path.join(WS, name)) == os.path.normcase(HUB) or name.startswith("."):
        return None
    return name


def ensure_cell(name: str, is_git: bool) -> bool:
    cell = os.path.join(HUB, name)
    made = not os.path.isdir(cell)
    os.makedirs(cell, exist_ok=True)
    if is_git:
        status_rel = name + "\\" + os.path.basename(hub_list.find_status(os.path.join(WS, name)))
        put(os.path.join(cell, "location.md"), fill(name, tpl("location.md"), STATUS=status_rel))
    else:
        put(os.path.join(cell, "status.md"), fill(name, tpl("status.md")))
        put(os.path.join(cell, "todo.md"), fill(name, tpl("todo.md")))
        if not any(f.startswith("progress_") for f in os.listdir(cell)):
            put(os.path.join(cell, "progress_%s.md" % date.today().isoformat()), fill(name, tpl("progress_head.md")))
    return made


def ensure_pointer(name: str, is_git: bool) -> bool:
    """프로젝트 CLAUDE.md 에 포인터 블록을 덧붙인다. 덧붙였으면 True."""
    hub_rel = os.path.join("..", os.path.basename(HUB))
    status = (os.path.basename(hub_list.find_status(os.path.join(WS, name))) if is_git
              else os.path.join(hub_rel, name, "status.md"))
    block = fill(name, tpl("CLAUDE_block.md"), STATUS=status, HUB=hub_rel).strip() + "\n"
    path = os.path.join(WS, name, "CLAUDE.md")
    cur = io.open(path, encoding="utf-8", errors="replace", newline="").read() if os.path.isfile(path) else ""
    if BEGIN in cur:
        return False
    sep = "" if not cur else ("\n" if cur.endswith("\n") else "\n\n")
    nl = "\r\n" if "\r\n" in cur else "\n"  # 원래 파일의 줄바꿈을 따른다
    io.open(path, "a", encoding="utf-8", newline="").write((sep + block).replace("\n", nl))
    return True


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cwd = os.getcwd()
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        if raw.strip():
            cwd = json.loads(raw).get("cwd") or cwd
    except Exception:
        pass
    name = project_of(cwd)
    if not name:
        return 0
    proj = os.path.join(WS, name)
    is_git = os.path.exists(os.path.join(proj, ".git"))
    lg = hub_list.lang()
    M = MSG[lg]
    if "--end" in sys.argv:  # SessionEnd: 사본만 새로 쓴다(조용히)
        if not is_git:
            snapshot(name)
        return 0
    restored = (not is_git) and restore(name)
    made = ensure_cell(name, is_git) and not restored
    added = ensure_pointer(name, is_git)
    hub_list.write(HUB)
    if restored:
        print(M["restored"] % os.path.join(proj, SNAP))
    if not is_git:
        if snapshot(name) == "newer":
            print(M["newer"] % os.path.join(proj, SNAP))
    status = hub_list.find_status(proj) if is_git else os.path.join(HUB, name, "status.md")
    note = "" if os.path.isfile(status) else M["missing"]
    rules = os.path.join(HUB, "README.ko.md" if lg == "ko" else "README.md")
    if not os.path.isfile(rules):  # 공개판(hub-core)은 영문 README 만 있음
        rules = os.path.join(HUB, "README.md")
    print(M["status"] % (status, note, rules))
    if made or added:
        print(M["made"] % (M["cell"] if made else "", M["ptr"] if added else ""))
    if not is_git:
        old = legacy_records(proj)
        if old:
            print(M["legacy"] % " · ".join(old))
    return 0


SNAP = ".hub"  # 프로젝트 안 사본 폴더(git 아닌 프로젝트만). 원본은 늘 허브 칸이다.
SNAP_NOTE = ("Copy of this project's hub cell, written by the hub session hook. The hub cell is the original; "
             "don't edit here. On a new PC with no cell, the hook restores the cell from this copy.\n")


def _md_files(d: str) -> list[str]:
    try:
        return sorted(f for f in os.listdir(d) if f.endswith(".md") and os.path.isfile(os.path.join(d, f)))
    except OSError:
        return []


def restore(name: str) -> bool:
    """칸이 없고 프로젝트 안 사본이 있으면 사본으로 칸을 되살린다. 되살렸으면 True."""
    cell, snap = os.path.join(HUB, name), os.path.join(WS, name, SNAP)
    if os.path.isdir(cell) or not os.path.isfile(os.path.join(snap, "status.md")):
        return False
    os.makedirs(cell)
    for f in _md_files(snap):
        shutil.copy2(os.path.join(snap, f), os.path.join(cell, f))
    return True


def snapshot(name: str) -> str:
    """칸 → 프로젝트 안 사본(한 방향). 사본 쪽 「마지막 갱신」이 더 새로우면 덮지 않고 "newer"."""
    cell, snap = os.path.join(HUB, name), os.path.join(WS, name, SNAP)
    if not os.path.isfile(os.path.join(cell, "status.md")):
        return "skip"
    if os.path.isfile(os.path.join(snap, "status.md")):
        c = hub_list.read_status(os.path.join(cell, "status.md"))[0]
        s = hub_list.read_status(os.path.join(snap, "status.md"))[0]
        if s != "-" and c != "-" and s > c:
            return "newer"
    os.makedirs(snap, exist_ok=True)
    keep = set(_md_files(cell))
    for f in keep:
        shutil.copy2(os.path.join(cell, f), os.path.join(snap, f))
    for f in _md_files(snap):
        if f not in keep:
            os.remove(os.path.join(snap, f))
    io.open(os.path.join(snap, "README.txt"), "w", encoding="utf-8").write(SNAP_NOTE)
    return "ok"


LEGACY_FIXED = ("현황.md", "status.md", "상태.md", "색인.md", "ai.md", "AI.md")
LEGACY_PREFIX = ("로그_", "진행현황_", "progress_")


def legacy_records(proj: str) -> list[str]:
    """허브 칸을 쓰는 프로젝트의 루트에 남은 옛 기록 파일 — 「이름(수정일)」 목록."""
    out = []
    try:
        names = sorted(os.listdir(proj))
    except OSError:
        return out
    for fn in names:
        p = os.path.join(proj, fn)
        if os.path.isfile(p) and fn.endswith(".md") and (fn in LEGACY_FIXED or fn.startswith(LEGACY_PREFIX)):
            out.append("%s(%s)" % (fn, date.fromtimestamp(os.path.getmtime(p)).isoformat()))
    return out


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # 세션을 막지 않는다
        try:
            print(MSG[hub_list.lang()]["err"] % e)
        except Exception:
            print("[hub] Hook error (session continues): %s" % e)
    raise SystemExit(0)

"""hub_list.py — 현황 허브의 전체 목록(list.md) 생성기. 표준 라이브러리만.

허브 = 이 파일의 상위 폴더(`<워크스페이스>\\hub`). 허브 안 칸 폴더마다 한 줄:
프로젝트 · 종류(git / hub) · 마지막 갱신 · 지금 상태 첫 줄 · 기록 위치.
git 칸(location.md 가 있음)은 프로젝트 루트의 현황 파일을 읽는다: `status.md` 먼저, 없으면 옛 `현황.md`.
사실은 현황 파일에서 옮겨 올 뿐 새로 안 만든다.

Usage:  python tools/hub_list.py        (list.md 다시 씀)
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(HUB)
SKIP = {"templates", "tools", "tests", "install", "backups"}
STATUS_NAME = "status.md"
LEGACY_STATUS_NAME = "현황.md"
RE_DATE = re.compile(r"(?:마지막 갱신|Last updated)\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})")


def lang() -> str:
    """Language for hub messages and templates: HUB_LANG env -> ~/.claude/settings.json "language" -> "en"."""
    v = os.environ.get("HUB_LANG", "")
    if not v:
        try:
            p = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
            v = str(json.load(io.open(p, encoding="utf-8")).get("language", ""))
        except Exception:
            v = ""
    v = v.strip().lower()
    return "ko" if v.startswith("ko") or v.startswith("한국") else "en"


LIST_TEXT = {
    "en": {"missing": "⚠️ project folder missing (renamed or moved?) · ",
           "head": ["# List — all projects", "",
                    "> Generated. Don't edit by hand — `tools/hub_list.py` rebuilds it from each status file.",
                    "> Locations are relative to the workspace (the workspace path may differ per PC).", "",
                    "| Project | Kind | Last updated | Now | Status file |", "|---|---|---|---|---|"],
           "none": "| (none) | | | | |"},
    "ko": {"missing": "⚠️ 프로젝트 폴더 없음(이름 바뀜·이동?) · ",
           "head": ["# 목록 — 전체 프로젝트", "",
                    "> 자동 생성이다. 손으로 고치지 마라 — `tools/hub_list.py` 가 각 현황 파일에서 다시 뽑는다.",
                    "> 위치는 워크스페이스 기준이다(PC마다 워크스페이스 경로가 달라도 된다).", "",
                    "| 프로젝트 | 종류 | 마지막 갱신 | 지금 상태 | 현황 위치 |", "|---|---|---|---|---|"],
           "none": "| (없음) | | | | |"},
}


def find_status(proj_dir: str) -> str:
    """git 프로젝트 루트의 현황 파일 경로. status.md 우선, 없으면 옛 현황.md, 둘 다 없으면 (만들) status.md."""
    new = os.path.join(proj_dir, STATUS_NAME)
    old = os.path.join(proj_dir, LEGACY_STATUS_NAME)
    if os.path.isfile(new):
        return new
    if os.path.isfile(old):
        return old
    return new


def read_status(path: str) -> tuple[str, str]:
    """현황 파일에서 (마지막 갱신 날짜, 「지금 상태」 첫 항목) 을 읽는다. 없으면 ('-', '-')."""
    if not os.path.isfile(path):
        return "-", "(%s 없음)" % os.path.basename(path)
    date, state, in_state = "-", "-", False
    for line in io.open(path, encoding="utf-8", errors="replace"):
        m = RE_DATE.search(line)
        if m and date == "-":
            date = m.group(1)
        if line.startswith("## "):
            in_state = "지금 상태" in line or line.strip() == "## Now"
            continue
        if in_state and line.strip() and state == "-":
            state = line.strip().lstrip("-* ").strip()
    return date, state


def cells(hub: str = HUB) -> list[str]:
    return sorted(d for d in os.listdir(hub)
                  if os.path.isdir(os.path.join(hub, d)) and d not in SKIP and not d.startswith("."))


def build(hub: str = HUB) -> str:
    ws = os.path.dirname(hub)
    T = LIST_TEXT[lang()]
    rows = []
    for name in cells(hub):
        cell = os.path.join(hub, name)
        if os.path.isfile(os.path.join(cell, "location.md")):
            st = find_status(os.path.join(ws, name))
            kind, where = "git", name + "\\" + os.path.basename(st)
            date, state = read_status(st)
        else:
            kind, where = "hub", "hub\\" + name + "\\status.md"
            date, state = read_status(os.path.join(cell, "status.md"))
        if not os.path.isdir(os.path.join(ws, name)):
            state = T["missing"] + state
        rows.append("| %s | %s | %s | %s | `%s` |" % (name, kind, date, state.replace("|", "/")[:90], where))
    L = list(T["head"])
    L += rows or [T["none"]]
    return "\n".join(L) + "\n"


def write(hub: str = HUB) -> str:
    out = os.path.join(hub, "list.md")
    io.open(out, "w", encoding="utf-8").write(build(hub))
    return out


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("[hub] " + write())

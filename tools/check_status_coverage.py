"""git pre-commit 검사 — 현황을 줄여도 할 일이 사라지지 않게 한다. 표준 라이브러리만.

검사 (커밋될 내용 = git index 기준, 현황이나 할 일 파일이 커밋에 들 때만):
  A. 현황의 「바로 할 일」「사람 답 대기」(영문 Next · Waiting on the user) 항목 줄은 모두 § 번호를 적는다.
  B. 그 § 번호는 모두 같은 폴더의 할 일 파일에 있다 → 현황은 할 일 파일의 부분집합.
     현황에서 줄을 지워도 할 일 파일에 남는다. 진짜로 지우는 곳은 할 일 파일 한 곳뿐.
  C. 할 일 파일에 「최종 갱신」(Last updated) 줄이 있으면, 그 파일을 고친 커밋은 그 줄도 바꾼다.
  D. 두 파일에 제어 글자(\\a \\v 등)가 없다 — Git Bash heredoc 함정(knowhow win-003).
범위 표기 `§594-644~649` 는 644..649 전부로 펼친다.

짝: status.md ↔ todo.md · 현황.md ↔ 남은작업_현황.md (같은 폴더).

Usage:
  python -I tools/check_status_coverage.py                  # pre-commit 로 (저장소 루트에서)
  python -I tools/check_status_coverage.py --install <저장소>  # 그 저장소 .git/hooks/pre-commit 을 깐다
"""
from __future__ import annotations

import os
import posixpath
import re
import subprocess
import sys

PAIRS = {"status.md": ("todo.md",), "현황.md": ("남은작업_현황.md", "todo.md")}
TODO_NAMES = {t for ts in PAIRS.values() for t in ts}
SECTIONS = ("## 바로 할 일", "## 사람 답 대기", "## Next", "## Waiting on the user")
HEADER_KEYS = ("최종 갱신", "Last updated")
SEC = re.compile(r"§(\d+)(?:-(\d+))?(?:~(\d+))?")
ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
MARK = "# hub check_status_coverage"
# 빈 칸 자리표 — 「(없음)」「없음.」「(첫 할 일)」「(none)」 같은 줄은 항목이 아니다
PLACEHOLDER = re.compile(r"^\s*(?:[-*]|\d+\.)\s+\(?\s*(?:없음|none|첫 할 일|first task)\b", re.I)


def refs(text: str) -> set:
    out = set()
    for m in SEC.finditer(text):
        major, minor, end = m.group(1), m.group(2), m.group(3)
        if minor is None:
            if end is None:
                out.add(major)
            else:
                out.update(str(i) for i in range(int(major), int(end) + 1))
        elif end is None:
            out.add(f"{major}-{minor}")
        else:
            out.update(f"{major}-{i}" for i in range(int(minor), int(end) + 1))
    return out


def section_items(status: str) -> list:
    items, on = [], False
    for line in status.splitlines():
        if line.startswith("## "):
            on = line.strip().startswith(SECTIONS)
            continue
        if on and ITEM.match(line) and not PLACEHOLDER.match(line):
            items.append(line.strip())
    return items


def check(status: str, todo: str) -> list:
    errs = []
    have = refs(todo)
    for line in section_items(status):
        r = refs(line)
        if not r:
            errs.append(f"§ 번호 없음: {line[:80]}")
            continue
        miss = sorted(r - have)
        if miss:
            errs.append(f"할 일 파일에 없음 {', '.join('§' + x for x in miss)}: {line[:80]}")
    return errs


def header(todo: str) -> str | None:
    for line in todo.splitlines():
        if any(k in line for k in HEADER_KEYS):
            return line.strip()
    return None


def git_text(spec: str) -> str | None:
    p = subprocess.run(["git", "show", spec], capture_output=True)
    return p.stdout.decode("utf-8", "replace").replace("\r", "") if p.returncode == 0 else None


def pairs_for(staged: list) -> list:
    """커밋에 든 파일에서 검사할 (현황 경로, 할 일 경로) 짝을 고른다."""
    dirs = {}
    for path in staged:
        d, name = posixpath.split(path)
        if name in PAIRS or name in TODO_NAMES:
            dirs.setdefault(d, set()).add(name)
    out = []
    for d in sorted(dirs):
        join = (lambda n: posixpath.join(d, n)) if d else (lambda n: n)
        for st, todos in PAIRS.items():
            if git_text(f":{join(st)}") is None:
                continue
            for td in todos:
                if git_text(f":{join(td)}") is not None:
                    out.append((join(st), join(td)))
                    break
    return out


def run(staged: list) -> list:
    errs = []
    for st_path, td_path in pairs_for(staged):
        status, todo = git_text(f":{st_path}"), git_text(f":{td_path}")
        errs += [f"{st_path}: {e}" for e in check(status, todo)]
        for path, text in ((st_path, status), (td_path, todo)):
            for i, line in enumerate(text.splitlines(), 1):
                if CTRL.search(line):
                    errs.append(f"{path}:{i} 제어 글자 {CTRL.findall(line)!r}")
        if td_path in staged:
            new, old = header(todo), git_text(f"HEAD:{td_path}")
            if new is not None and old is not None and header(old) == new:
                errs.append(f"{td_path}: 고쳤는데 「최종 갱신」 줄이 그대로다")
    return errs


def install(repo: str) -> int:
    hooks = subprocess.run(["git", "-C", repo, "rev-parse", "--git-path", "hooks"],
                           capture_output=True, text=True)
    if hooks.returncode != 0:
        sys.stderr.write(f"git 저장소가 아니다: {repo}\n")
        return 1
    hdir = hooks.stdout.strip()
    if not os.path.isabs(hdir):
        hdir = os.path.join(repo, hdir)
    path = os.path.join(hdir, "pre-commit")
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            if MARK not in f.read():
                sys.stderr.write(f"다른 pre-commit 이 이미 있다 — 안 덮는다: {path}\n")
                return 1
    me = os.path.abspath(__file__).replace(os.sep, "/")
    py = sys.executable.replace(os.sep, "/")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f'#!/bin/sh\n{MARK} — 본문은 허브 tools/check_status_coverage.py\nexec "{py}" -I "{me}"\n')
    print(f"깔았다: {path}")
    return 0


def main(argv: list) -> int:
    for s in (sys.stdout, sys.stderr):   # Windows 기본 cp949 대신 — git 창은 UTF-8 로 읽는다
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if len(argv) >= 2 and argv[0] == "--install":
        return install(argv[1])
    out = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "--cached", "--name-only", "-z"],
                         capture_output=True).stdout.decode("utf-8")
    errs = run([p for p in out.split("\0") if p])
    if errs:
        sys.stderr.write("현황 검사 실패 — 현황 줄을 지우기 전에 할 일 파일에 넣는다:\n")
        for e in errs:
            sys.stderr.write(f"  - {e}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

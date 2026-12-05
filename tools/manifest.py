"""
manifest.py — PC 간 기억 파일 비교용 목록(manifest) 생성·비교 도구. 읽기 전용(파일을 고치지 않는다).

사용법 (표준 라이브러리만 사용, Python 3.8+):
  # 1) 각 PC에서 목록 만들기 (PC 이름은 직접 지정)
  python manifest.py make --pc 두PC --root C:/workspace/Project
  python manifest.py make --pc 편집 PC --root D:/Project --out 편집 PC.json

  # 2) 두 목록 비교 (표준출력 = 마크다운, --out 으로 파일 저장)
  python manifest.py diff 이PC.json 편집 PC.json --out 비교결과.md

해시는 줄바꿈(CRLF/LF) 차이를 무시하도록 정규화해서 계산한다.
수정시각(mtime)은 복사·압축해제로 바뀔 수 있으니 '힌트'일 뿐, 최신 판정의 근거로 단독 사용하지 않는다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import sys
from datetime import datetime
from pathlib import Path

# 비교 대상 파일 이름 (정확히 일치) / 접두어 일치
TARGET_NAMES = {
    "현황.md", "status.md", "상태.md", "색인.md", "ai.md", "AI.md", "CLAUDE.md",
    "init_memory.py", "memory_manager.py", "skill_manager.py",
    "graph_engine.py", "graph.json", "patterns.json",
    "containment.py", "registry.py", "tag_router.py", "설계_독립모드.md",
}
TARGET_PREFIXES = ("로그_",)  # 로그_2026.md 등
# 판본 계보를 따로 묶어 보여 줄 파일 (이름이 같고 내용이 다른 것이 문제 되는 것들)
LINEAGE_NAMES = (
    "init_memory.py", "memory_manager.py", "skill_manager.py", "graph_engine.py",
    "graph.json", "patterns.json", "containment.py", "registry.py", "tag_router.py",
)
SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".pytest_cache", ".venv", "venv",
    "claude-code-main", ".claude", "sessions", "snapshots", "기억프로젝트갱신",
    "site-packages", "Lib", "Scripts",
}
SKIP_DIR_PREFIXES = ("llama-",)


def is_target(name: str) -> bool:
    return name in TARGET_NAMES or name.startswith(TARGET_PREFIXES)


def norm_hash(path: Path) -> tuple[str, int]:
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.md5(data).hexdigest()[:10], data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def entry(project: str, rel: str, path: Path) -> dict:
    h, lines = norm_hash(path)
    st = path.stat()
    return {
        "project": project,
        "rel": rel,
        "size": st.st_size,
        "lines": lines,
        "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
        "hash": h,
    }


def scan(root: Path, max_depth: int) -> list[dict]:
    out: list[dict] = []
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).relative_to(root).parts)
        dirnames[:] = [
            d for d in dirnames
            if d not in SKIP_DIRS and not d.startswith(SKIP_DIR_PREFIXES) and depth < max_depth
        ]
        for fn in filenames:
            if not is_target(fn):
                continue
            if fn == "registry.py" and Path(dirpath).name != "tools":  # 흔한 이름이라 tools/ 것만
                continue
            p = Path(dirpath) / fn
            parts = p.relative_to(root).parts
            if len(parts) < 2:  # 루트 바로 아래 파일은 프로젝트가 아님
                continue
            out.append(entry(parts[0], "/".join(parts[1:]), p))
    return out


def cmd_make(args: argparse.Namespace) -> None:
    root = Path(args.root)
    if not root.is_dir():
        sys.exit(f"[오류] 루트 폴더가 없습니다: {root}")
    items = scan(root, args.depth)
    g = Path.home() / ".claude" / "CLAUDE.md"
    if g.is_file():
        items.append(entry("(전역)", "~/.claude/CLAUDE.md", g))
    items.sort(key=lambda e: (e["project"], e["rel"]))
    pc = args.pc or socket.gethostname()
    out = Path(args.out or f"manifest_{pc}.json")
    out.write_text(
        json.dumps({"pc": pc, "root": str(root), "made": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "items": items}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    projects = sorted({e["project"] for e in items})
    print(f"[완료] {pc}: 파일 {len(items)}개 / 프로젝트 {len(projects)}개 -> {out}")


def load(p: str) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def cmd_diff(args: argparse.Namespace) -> None:
    a, b = load(args.a), load(args.b)
    A = {(e["project"], e["rel"]): e for e in a["items"]}
    B = {(e["project"], e["rel"]): e for e in b["items"]}
    na, nb = a["pc"], b["pc"]
    L: list[str] = [f"# 기억 파일 비교: {na} ↔ {nb}", "",
                    f"- {na}: {a['made']} 수집, 루트 `{a['root']}`, 파일 {len(A)}개",
                    f"- {nb}: {b['made']} 수집, 루트 `{b['root']}`, 파일 {len(B)}개",
                    "- 같은 `프로젝트/상대경로`끼리 비교. 프로젝트 폴더 이름이 두 PC에서 다르면 'A만/B만'으로 나온다.",
                    "- 해시는 줄바꿈 무시. mtime은 힌트일 뿐(복사로 바뀜).", ""]

    same, diff, only_a, only_b = [], [], [], []
    for k in sorted(set(A) | set(B)):
        ea, eb = A.get(k), B.get(k)
        if ea and eb:
            (same if ea["hash"] == eb["hash"] else diff).append((k, ea, eb))
        elif ea:
            only_a.append((k, ea))
        else:
            only_b.append((k, eb))

    L += [f"## 요약", f"- 같음 {len(same)} / 내용 다름 {len(diff)} / {na}에만 {len(only_a)} / {nb}에만 {len(only_b)}", ""]

    L += ["## 내용이 다른 파일 (사람이 보고 판단)", "",
          f"| 프로젝트 | 파일 | {na} (줄/수정) | {nb} (줄/수정) | mtime 힌트 |", "|:--|:--|:--|:--|:--|"]
    for (proj, rel), ea, eb in diff:
        hint = na if ea["mtime"] > eb["mtime"] else nb if eb["mtime"] > ea["mtime"] else "동일"
        L.append(f"| {proj} | `{rel}` | {ea['lines']}줄 · {ea['mtime']} | {eb['lines']}줄 · {eb['mtime']} | {hint} 쪽이 새것처럼 보임 |")
    if not diff:
        L.append("| (없음) | | | | |")
    L.append("")

    for title, rows, pc in ((f"{na}에만 있는 파일", only_a, na), (f"{nb}에만 있는 파일", only_b, nb)):
        L += [f"## {title}", "", "| 프로젝트 | 파일 | 줄 | 수정 |", "|:--|:--|:--|:--|"]
        for (proj, rel), e in rows:
            L.append(f"| {proj} | `{rel}` | {e['lines']} | {e['mtime']} |")
        if not rows:
            L.append("| (없음) | | | |")
        L.append("")

    L += ["## 핵심 도구 판본 계보 (파일명이 같은데 해시가 다르면 갈라진 것)", ""]
    for name in LINEAGE_NAMES:
        groups: dict[str, list[tuple[str, dict]]] = {}
        for pc, items in ((na, a["items"]), (nb, b["items"])):
            for e in items:
                if e["rel"].split("/")[-1] == name:
                    groups.setdefault(e["hash"], []).append((pc, e))
        if not groups:
            continue
        flag = "⚠ 갈라짐" if len(groups) > 1 else "동일"
        L.append(f"### `{name}` — 판본 {len(groups)}종 ({flag})")
        for h, members in sorted(groups.items(), key=lambda kv: max(m[1]["mtime"] for m in kv[1]), reverse=True):
            newest = max(m[1]["mtime"] for m in members)
            L.append(f"- `{h}` ({members[0][1]['lines']}줄, 최종 수정 {newest}): " +
                     ", ".join(f"{pc}:{e['project']}/{e['rel']}" for pc, e in members))
        L.append("")

    text = "\n".join(L)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"[완료] 비교 결과 저장 -> {args.out}")
    else:
        print(text)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="기억 파일 manifest 생성/비교 (읽기 전용)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="이 PC의 기억 파일 목록 만들기")
    m.add_argument("--root", default="C:/workspace/Project", help="프로젝트들이 모여 있는 상위 폴더")
    m.add_argument("--pc", help="PC 이름(비교표에 표시)")
    m.add_argument("--out", help="저장할 json 경로 (기본: manifest_<PC>.json)")
    m.add_argument("--depth", type=int, default=5, help="탐색 깊이(기본 5)")
    m.set_defaults(func=cmd_make)
    d = sub.add_parser("diff", help="두 manifest 비교")
    d.add_argument("a")
    d.add_argument("b")
    d.add_argument("--out", help="마크다운으로 저장")
    d.set_defaults(func=cmd_diff)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

"""test_hub.py — 현황 허브(hub) 시험. 임시 워크스페이스에서만 돈다. 표준 라이브러리만.

Usage:  python -I tests/test_hub.py
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

SRC_HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAIL = []


def check(no: int, name: str, ok: bool, detail: str = "") -> None:
    print("%s %d %s%s" % ("PASS" if ok else "FAIL", no, name, "" if ok else " — " + detail))
    if not ok:
        FAIL.append(no)


def run_hook(hub: str, cwd: str, via_stdin: bool = True, lang: str = "ko", args: list | None = None) -> str:
    script = os.path.join(hub, "tools", "session_start.py")
    inp = json.dumps({"cwd": cwd, "hook_event_name": "SessionStart"}) if via_stdin else ""
    env = dict(os.environ, HUB_LANG=lang)
    r = subprocess.run([sys.executable, "-I", script] + (args or []), input=inp.encode("utf-8"),
                       cwd=cwd if os.path.isdir(cwd) else None, capture_output=True, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout.decode("utf-8")


def read(p: str) -> str:
    return io.open(p, encoding="utf-8").read()


def write(p: str, text: str) -> None:
    io.open(p, "w", encoding="utf-8").write(text)


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="hubtest_")
    try:
        ws = os.path.join(tmp, "ws")
        hub = os.path.join(ws, "hub")
        shutil.copytree(SRC_HUB, hub, ignore=shutil.ignore_patterns("__pycache__", "list.md", ".git"))
        for d in list(os.listdir(hub)):
            if d not in ("README.md", "templates", "tools", "tests", "install"):
                p = os.path.join(hub, d)
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        plain = os.path.join(ws, "plain_proj")
        gitp = os.path.join(ws, "git_proj")
        legacy = os.path.join(ws, "legacy_proj")
        os.makedirs(os.path.join(plain, "sub"))
        os.makedirs(os.path.join(gitp, ".git"))
        os.makedirs(os.path.join(legacy, ".git"))
        write(os.path.join(gitp, "CLAUDE.md"), "# 원래 규칙\n그대로 둔다.\n")
        write(os.path.join(gitp, "status.md"),
              "# 현황\n\n마지막 갱신: 2026-10-18\n\n## 지금 상태\n- 깃 프로젝트 시험 중.\n")
        write(os.path.join(legacy, "현황.md"),
              "# 현황\n\n마지막 갱신: 2026-10-17\n\n## 지금 상태\n- 옛 이름 프로젝트.\n")

        # 1 일반 프로젝트: 칸 3파일 + CLAUDE.md 새로 + 출력 한 줄
        out = run_hook(hub, os.path.join(plain, "sub"))
        cell = os.path.join(hub, "plain_proj")
        files = sorted(os.listdir(cell)) if os.path.isdir(cell) else []
        ok = (os.path.isfile(os.path.join(cell, "status.md")) and os.path.isfile(os.path.join(cell, "todo.md"))
              and any(f.startswith("progress_") for f in files))
        check(1, "plain cell created", ok, str(files))
        cl = read(os.path.join(plain, "CLAUDE.md")) if os.path.isfile(os.path.join(plain, "CLAUDE.md")) else ""
        check(2, "plain CLAUDE.md pointer",
              "<!-- hub:begin -->" in cl and os.path.join("..", "hub", "plain_proj", "status.md") in cl, cl)
        check(3, "hook prints status path",
              "[hub] 이 프로젝트 현황:" in out and os.path.join(cell, "status.md") in out, out)
        check(4, "template filled", "__NAME__" not in read(os.path.join(cell, "status.md"))
              and "plain_proj" in read(os.path.join(cell, "status.md")))

        # 5 git 프로젝트: 칸엔 location.md 만, 원래 CLAUDE.md 보존 + 블록 한 번
        out = run_hook(hub, gitp)
        gcell = os.path.join(hub, "git_proj")
        check(5, "git cell has only location.md", sorted(os.listdir(gcell)) == ["location.md"], str(os.listdir(gcell)))
        gcl = read(os.path.join(gitp, "CLAUDE.md"))
        check(6, "git CLAUDE.md kept + pointer",
              gcl.startswith("# 원래 규칙\n그대로 둔다.\n") and gcl.count("<!-- hub:begin -->") == 1
              and "<!-- hub:end -->" in gcl, gcl)
        check(7, "git status path is project root status.md", os.path.join(gitp, "status.md") in out, out)

        # 8 멱등: 두 번 더 돌려도 같다
        before = (read(os.path.join(gitp, "CLAUDE.md")), read(os.path.join(plain, "CLAUDE.md")), sorted(os.listdir(cell)))
        run_hook(hub, gitp)
        out2 = run_hook(hub, plain)
        after = (read(os.path.join(gitp, "CLAUDE.md")), read(os.path.join(plain, "CLAUDE.md")), sorted(os.listdir(cell)))
        check(8, "idempotent", before == after and "새로 만듦" not in out2, out2)

        # 9 list.md: 프로젝트 행, git 은 프로젝트 현황 파일의 상태 줄
        lst = read(os.path.join(hub, "list.md"))
        check(9, "list rows", "| plain_proj | hub |" in lst
              and "| git_proj | git | 2026-10-18 | 깃 프로젝트 시험 중." in lst, lst)

        # 10 워크스페이스 밖 · 워크스페이스 자체 · 허브 안 → 아무것도 안 함
        outside = tempfile.mkdtemp(prefix="hubout_")
        n0 = sorted(os.listdir(hub))
        o = run_hook(hub, outside) + run_hook(hub, ws) + run_hook(hub, os.path.join(hub, "tools"))
        shutil.rmtree(outside, ignore_errors=True)
        check(10, "silent outside / ws / hub", o == "" and sorted(os.listdir(hub)) == n0, o)

        # 11 stdin 없이(cwd 로) 동작
        os.makedirs(os.path.join(ws, "nostdin"))
        o = run_hook(hub, os.path.join(ws, "nostdin"), via_stdin=False)
        check(11, "works from cwd without stdin", os.path.isdir(os.path.join(hub, "nostdin")) and "[hub]" in o, o)

        # 12 프로젝트 폴더가 사라지면 목록에 경고
        shutil.rmtree(os.path.join(ws, "nostdin"))
        run_hook(hub, plain)
        check(12, "missing project flagged", "⚠️ 프로젝트 폴더 없음" in read(os.path.join(hub, "list.md")))

        # 13 색인: 칸의 progress 에서 --add 1 → index.md, --check exit 0
        bi = os.path.join(hub, "tools", "build_index.py")
        r1 = subprocess.run([sys.executable, "-I", bi, "--dir", cell, "--add", "1"], capture_output=True)
        idx = os.path.join(cell, "index.md")
        r2 = subprocess.run([sys.executable, "-I", bi, "--dir", cell, "--check"], capture_output=True)
        ok = r1.returncode == 0 and os.path.isfile(idx) and "| §1 |" in read(idx) and r2.returncode == 0
        check(13, "build_index on cell", ok, (r1.stdout + r1.stderr + r2.stdout).decode("utf-8", "replace"))

        # 14 옛 이름 git 프로젝트: 루트 현황.md 를 현황 파일로 쓴다 (status.md 를 새로 만들지 않는다)
        out = run_hook(hub, legacy)
        lcl = read(os.path.join(legacy, "CLAUDE.md"))
        lloc = read(os.path.join(hub, "legacy_proj", "location.md"))
        check(14, "legacy 현황.md used",
              os.path.join(legacy, "현황.md") in out and not os.path.exists(os.path.join(legacy, "status.md"))
              and "`현황.md` — 세션 시작" in lcl and "legacy_proj\\현황.md" in lloc, out + lcl + lloc)
        lst = read(os.path.join(hub, "list.md"))
        check(15, "list row reads legacy 현황.md",
              "| legacy_proj | git | 2026-10-17 | 옛 이름 프로젝트. | `legacy_proj\\현황.md` |" in lst, lst)

        # 16 둘 다 있으면 status.md 가 이긴다
        write(os.path.join(legacy, "status.md"),
              "# 현황\n\n마지막 갱신: 2026-10-18\n\n## 지금 상태\n- 새 이름이 이김.\n")
        out = run_hook(hub, legacy)
        check(16, "status.md wins over 현황.md", os.path.join(legacy, "status.md") in out
              and "새 이름이 이김." in read(os.path.join(hub, "list.md")), out)

        # 17 build_index 옛 이름: 진행현황_*.md 를 읽고 --out 색인.md 로 쓴다 (index.md 는 안 만든다)
        old = os.path.join(ws, "old_vol")
        os.makedirs(old)
        write(os.path.join(old, "진행현황_2026-09-01.md"),
              "# 진행현황\n\n### 1. 시작 (2026-09-01, 사람)\n\n사람: 옛 이름 시험.\n")
        r1 = subprocess.run([sys.executable, "-I", bi, "--dir", old, "--add", "1", "--out", "색인.md"], capture_output=True)
        r2 = subprocess.run([sys.executable, "-I", bi, "--dir", old, "--check", "--out", "색인.md"], capture_output=True)
        lidx = os.path.join(old, "색인.md")
        check(17, "build_index legacy names", r1.returncode == 0 and r2.returncode == 0 and os.path.isfile(lidx)
              and "| §1 |" in read(lidx) and not os.path.exists(os.path.join(old, "index.md")),
              (r1.stdout + r1.stderr + r2.stdout).decode("utf-8", "replace"))

        # 18 출력이 파이프(cp949 콘솔 대용)로 나가도 build_index 가 죽지 않는다
        r = subprocess.run([sys.executable, "-I", bi, "--dir", old, "--check", "--out", "색인.md"],
                           capture_output=True, env=dict(os.environ, PYTHONIOENCODING="cp949"))
        check(18, "build_index survives cp949 pipe", r.returncode == 0, r.stderr.decode("utf-8", "replace"))

        # 19 git 아닌 프로젝트 루트의 옛 기록(상태.md · 로그_*) 을 알린다 · 안 옮긴다
        legacy = os.path.join(ws, "legacy_l1")
        os.makedirs(legacy)
        for fn in ("상태.md", "로그_2026.md", "색인.md"):
            io.open(os.path.join(legacy, fn), "w", encoding="utf-8").write("# old\n")
        o = run_hook(hub, legacy)
        check(19, "legacy records reported", "옛 기록이 프로젝트 안에 있음" in o and "상태.md(" in o and "로그_2026.md(" in o
              and os.path.isfile(os.path.join(legacy, "상태.md")), o)
        # 20 git 프로젝트와 옛 기록 없는 프로젝트에는 안 뜬다
        o = run_hook(hub, gitp) + run_hook(hub, plain)
        check(20, "no legacy line when none / git", "옛 기록" not in o, o)
        # 21 영어 기본: 새 프로젝트 칸은 영어 틀 · 훅 줄 영어 · 목록 날짜 · 상태 읽힘
        en = os.path.join(ws, "en_proj")
        os.makedirs(en)
        o = run_hook(hub, en, lang="en")
        st = read(os.path.join(hub, "en_proj", "status.md"))
        lst = read(os.path.join(hub, "list.md"))
        check(21, "english default", "[hub] Project status:" in o and "README.md" in o and st.startswith("# Status — en_proj")
              and "## Now" in st and "| en_proj | hub | " in lst and "New cell. No records yet." in lst
              and "# List — all projects" in lst, o + st + lst)
        # 22 영어 CLAUDE.md 블록
        ecl = read(os.path.join(en, "CLAUDE.md"))
        check(22, "english pointer block", "## Records (status hub)" in ecl and ecl.count("<!-- hub:begin -->") == 1, ecl)
        # 23 git 아닌 프로젝트: 칸 사본이 프로젝트 안 .hub/ 에 생긴다 · git 프로젝트엔 안 생긴다
        snap = os.path.join(plain, ".hub")
        check(23, "snapshot in project", os.path.isfile(os.path.join(snap, "status.md"))
              and os.path.isfile(os.path.join(snap, "todo.md")) and not os.path.exists(os.path.join(gitp, ".hub")),
              str(os.listdir(plain)))
        # 24 다른 PC로 옮김 흉내: 칸을 지우고 훅 → 사본으로 칸 복구 · 내용 같음
        cell = os.path.join(hub, "plain_proj")
        write(os.path.join(cell, "status.md"), read(os.path.join(cell, "status.md")) + "- 옮기기 전 기록.\n")
        run_hook(hub, plain)  # 사본 갱신
        shutil.rmtree(cell)
        o = run_hook(hub, plain)
        check(24, "cell restored from project copy", "사본으로 허브 칸을 되살림" in o
              and "옮기기 전 기록." in read(os.path.join(cell, "status.md")), o)
        # 25 사본이 칸보다 새로우면 덮지 않고 알린다
        write(os.path.join(snap, "status.md"),
              read(os.path.join(snap, "status.md")).replace("마지막 갱신: ", "마지막 갱신: 2999-01-01 ", 1))
        o = run_hook(hub, plain)
        check(25, "newer copy not overwritten", "덮지 않음" in o and "2999-01-01" in read(os.path.join(snap, "status.md")), o)
        # 26 세션 끝(--end): 조용히 사본만 쓴다
        write(os.path.join(snap, "status.md"), read(os.path.join(cell, "status.md")))
        write(os.path.join(cell, "status.md"), read(os.path.join(cell, "status.md")) + "- 끝 직전 기록.\n")
        o = run_hook(hub, plain, args=["--end"])
        check(26, "session end snapshot", o.strip() == "" and "끝 직전 기록." in read(os.path.join(snap, "status.md")), o)
        # 27 전역 설정 사본: CLAUDE.md 그대로 · settings 비밀 값 제거 · 안 바뀌면 안 씀
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import sync_global
        home, dest = os.path.join(tmp, "home"), os.path.join(tmp, "dest")
        os.makedirs(home, exist_ok=True)
        md_text = "# 전역\n- 규칙\n"
        write(os.path.join(home, "CLAUDE.md"), md_text)
        write(os.path.join(home, "settings.json"), json.dumps({"openAiApiKey": "sk-x", "hooks": {"a": [1]}, "language": "korean"}))
        from pathlib import Path
        d1 = sync_global.sync(Path(home), Path(dest))
        d2 = sync_global.sync(Path(home), Path(dest))
        san = read(os.path.join(dest, "settings.sanitized.json"))
        check(27, "global config copy", d1 == ["global_CLAUDE.md", "settings.sanitized.json"] and d2 == []
              and read(os.path.join(dest, "global_CLAUDE.md")) == md_text
              and "sk-x" not in san and "<removed>" in san and "korean" in san, str(d1) + str(d2) + san)
        # 28 편집 PC 만 사본을 쓴다 · 폴더 이름표 · 없으면 pc_<이름>
        conf = os.path.join(tmp, "hub_pc.json")
        write(conf, json.dumps({"editor": "PC-A", "folders": {"PC-A": "pc_main"}}))
        from pathlib import Path as _P
        a = sync_global.dest_for("PC-A", _P(conf))
        b = sync_global.dest_for("PC-B", _P(conf))
        write(conf, json.dumps({"editor": "PC-B"}))
        c = sync_global.dest_for("PC-B", _P(conf))
        check(28, "editor pc only", a is not None and a.name == "pc_main" and b is None
              and c is not None and c.name == "pc_pc-b", "%s %s %s" % (a, b, c))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL PASS" if not FAIL else "FAILED: %s" % FAIL)
    return 1 if FAIL else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

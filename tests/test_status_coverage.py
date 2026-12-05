"""test_status_coverage.py — tools/check_status_coverage.py 시험. 임시 git 저장소에서 실제 커밋으로. 표준 라이브러리만.

일부러 고장 낸 경우를 막는지, 정상 경우는 통과하는지 본다.
Usage:  python -I tests/test_status_coverage.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HUB, "tools", "check_status_coverage.py")

STATUS = "# 현황\n## 바로 할 일\n1. 가 작업(§594-10)\n2. 나 작업(§594-20~21)\n## 사람 답 대기\n- 다 결정(§594-30)\n## 지킬 선\n- 번호 없음 괜찮음\n"
TODO = "# 남은\n> 최종 갱신: 1\n| 1 | 가 | §594-10 |\n| 2 | 나 | §594-20~22 |\n| 3 | 다 | §594-30 |\n"
EN_STATUS = "# Status\n## Next\n1. a (§3)\n## Waiting on the user\n- b (§4)\n"
EN_TODO = "# Todo\n## Next\n| 1 | a | §3 |\n| 2 | b | §4 |\n"


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def write(d, name, text):
    path = os.path.join(d, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def attempt(d, base, files):
    for name, text in files.items():
        write(d, name, text)
    git(d, "add", "-A")
    ok = git(d, "commit", "-q", "-m", "t").returncode == 0
    if base:
        git(d, "reset", "-q", "--hard", base)   # 판마다 기준 상태에서 시작
    return ok


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    d = tempfile.mkdtemp()
    try:
        git(d, "init", "-q")
        git(d, "config", "user.email", "t@t")
        git(d, "config", "user.name", "t")
        r = subprocess.run([sys.executable, "-I", TOOL, "--install", d], capture_output=True, text=True)
        if r.returncode != 0:
            print("FAIL 깔기:", r.stderr)
            return 1
        again = subprocess.run([sys.executable, "-I", TOOL, "--install", d], capture_output=True, text=True)
        base_files = {"현황.md": STATUS, "남은작업_현황.md": TODO,
                      "proj/status.md": EN_STATUS, "proj/todo.md": EN_TODO}
        if not attempt(d, None, base_files):
            print("FAIL 기준 상태 커밋 안 됨")
            return 1
        base = git(d, "rev-parse", "HEAD").stdout.strip()
        cases = [
            ("현황 줄 지움(할 일엔 있음)", True, {"현황.md": STATUS.replace("1. 가 작업(§594-10)\n", "")}),
            ("현황에 할 일에 없는 § 추가", False, {"현황.md": STATUS.replace("§594-30)", "§594-30) · 라(§594-99)")}),
            ("현황 항목에 § 없음", False, {"현황.md": STATUS.replace("- 다 결정(§594-30)", "- 다 결정")}),
            ("범위 끝이 할 일 범위 밖", False, {"현황.md": STATUS.replace("§594-20~21", "§594-20~23")}),
            ("할 일에서 현황이 쓰는 항목 지움 · 갱신 줄 바꿈", False,
             {"남은작업_현황.md": TODO.replace("| 1 | 가 | §594-10 |\n", "").replace("최종 갱신: 1", "최종 갱신: 2")}),
            ("할 일 고침 · 갱신 줄 그대로", False, {"남은작업_현황.md": TODO + "| 4 | 라 | §594-40 |\n"}),
            ("할 일 고침 · 갱신 줄 바꿈", True,
             {"남은작업_현황.md": TODO.replace("최종 갱신: 1", "최종 갱신: 2") + "| 4 | 라 | §594-40 |\n"}),
            ("현황에 제어 글자(\\a)", False, {"현황.md": STATUS.replace("가 작업", "tools\x07ngmyeong")}),
            ("하위 폴더 status.md 에 없는 §", False, {"proj/status.md": EN_STATUS.replace("(§4)", "(§4) · c (§9)")}),
            ("하위 폴더 todo.md 고침(갱신 줄 없는 양식)", True, {"proj/todo.md": EN_TODO + "| 3 | c | §5 |\n"}),
            ("하위 폴더 todo.md 에서 쓰는 항목 지움", False, {"proj/todo.md": EN_TODO.replace("| 2 | b | §4 |\n", "")}),
            ("빈 칸 자리표(없음 · 첫 할 일)는 § 안 요구", True,
             {"proj/status.md": EN_STATUS + "## 사람 답 대기\n- (없음)\n- 없음. (설명)\n## 바로 할 일\n1. (첫 할 일)\n"}),
            ("자리표처럼 시작해도 다른 말이면 § 요구", False,
             {"proj/status.md": EN_STATUS.replace("- b (§4)", "- 없는 기능 만들기")}),
            ("관계없는 파일만 커밋", True, {"other.txt": "x"}),
        ]
        fails = 0
        print(("PASS" if again.returncode == 0 else "FAIL") + "  다시 깔기(같은 훅은 덮어씀)")
        fails += again.returncode != 0
        for name, want, files in cases:
            got = attempt(d, base, files)
            mark = "PASS" if got == want else "FAIL"
            fails += mark == "FAIL"
            print(f"{mark}  {name}: 커밋 {'됨' if got else '막힘'} (기대 {'됨' if want else '막힘'})")
        print("ALL PASS" if not fails else f"{fails} FAIL")
        return 1 if fails else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

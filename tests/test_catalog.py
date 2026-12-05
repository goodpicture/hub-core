"""test_catalog.py — 도구 목록 훅(tools/catalog_lookup.py) 시험. 임시 목록 파일로만 돈다. 표준 라이브러리만.

Usage:  python -I tests/test_catalog.py
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile

SRC_HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(SRC_HUB, "tools", "catalog_lookup.py")
FAIL = []

CATALOG = """# 목록

| 이름 | 주소 | 무엇 | 어디 · 어떻게 | 상태 | 근거 | 확인 |
|---|---|---|---|---|---|---|
| gortex | https://github.com/zzet/gortex | 코드 그래프 | x | 시험 중 | A §29 | d |
| llama.cpp (llama-server 라우터) | https://github.com/ggml-org/llama.cpp | 서버 | x | 씀 | - | d |
| Tavily | https://tavily.com | 검색 API | x | 씀 | - | d |
| uv | - | 짧은 이름 | x | 씀 | - | d |
"""


def check(no: int, name: str, ok: bool, detail: str = "") -> None:
    print("%s %d %s%s" % ("PASS" if ok else "FAIL", no, name, "" if ok else " — " + detail))
    if not ok:
        FAIL.append(no)


def run(prompt: str, catalog: str) -> str:
    r = subprocess.run([sys.executable, "-I", SCRIPT, "--catalog", catalog],
                       input=json.dumps({"prompt": prompt}).encode("utf-8"), capture_output=True)
    assert r.returncode == 0, r.stderr
    out = r.stdout.decode("utf-8").strip()
    return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    d = tempfile.mkdtemp(prefix="cat_")
    cat = os.path.join(d, "catalog.md")
    io.open(cat, "w", encoding="utf-8").write(CATALOG)

    o = run("https://github.com/zzet/gortex 여기 체크해서", cat)
    check(1, "주소로 찾음", "| gortex |" in o and "목록에 있음" in o, o)
    o = run("https://github.com/zzet/gortex/blob/main/docs/llm.md 봐", cat)
    check(2, "저장소 안 하위 주소도 같은 줄", "| gortex |" in o, o)
    o = run("https://github.com/ZZET/gortex.git", cat)
    check(3, "대소문자 · .git 무시", "| gortex |" in o, o)
    o = run("https://github.com/someone/newtool 어때", cat)
    check(4, "없는 주소는 목록에 없음", "목록에 없음" in o and "someone/newtool" in o and "| gortex |" not in o, o)
    o = run("llama-server 다시 띄워", cat)
    check(5, "괄호 안 별칭 이름으로 찾음", "| llama.cpp" in o, o)
    o = run("tavily 키 확인", cat)
    check(6, "이름 대소문자 무시", "| Tavily |" in o, o)
    o = run("uv 로 깔아", cat)
    check(7, "4자 미만 이름은 안 걸림", o == "", o)
    o = run("그냥 현황", cat)
    check(8, "걸린 것 없으면 아무것도 안 찍음", o == "", o)
    o = run("gortexx 라는 것", cat)
    check(9, "낱말 경계 — 이름 일부만 같으면 안 걸림", "| gortex |" not in o, o)
    o = run("https://github.com/zzet/gortex 그리고 gortex", cat)
    check(10, "같은 줄 두 번 안 찍음", o.count("| gortex |") == 1, o)
    o = run("x", os.path.join(d, "none.md"))
    check(11, "목록 파일 없으면 조용히", o == "", o)
    o = run("https://github.com/someone/newtool, https://github.com/zzet/gortex.", cat)
    check(12, "끝 쉼표 · 마침표는 주소에서 뺌", "someone/newtool ·" not in o and "newtool," not in o and "| gortex |" in o, o)
    print("RESULT:", "GO" if not FAIL else "NO-GO %s" % FAIL)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

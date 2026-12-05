"""catalog_lookup.py — 사람이 붙인 주소 · 이름을 도구 목록(knowhow/catalog.md)에서 찾아 문맥으로 넣는 UserPromptSubmit 훅.

목적: 같은 도구를 두 번 조사하지 않는다. 목록에 있으면 그 줄을, 없으면 「목록에 없음 — 보면 한 줄 추가」를 띄운다.
Usage(훅):  python -I tools/catalog_lookup.py      (stdin: {"prompt": "..."})
Usage(시험): python -I tools/catalog_lookup.py --catalog <파일>  (stdin 같음)
표준 라이브러리만. 아무것도 안 걸리면 아무것도 안 찍는다.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(HUB, "knowhow", "catalog.md")
URL_RE = re.compile(r"https?://[^\s<>()\"'`|]+")
TRAIL = ".,;:!?)」』"
MIN_NAME = 4  # 이보다 짧은 이름은 낱말로 잘못 걸리기 쉬워 이름 대조에서 뺀다


def norm_url(u: str) -> str:
    u = u.strip().rstrip(TRAIL).split("#")[0].split("?")[0].lower()
    u = re.sub(r"^https?://(www\.)?", "", u).rstrip("/")
    if u.endswith(".git"):
        u = u[:-4]
    m = re.match(r"(github\.com|gitlab\.com|huggingface\.co)/([^/]+)/([^/]+)", u)
    return "/".join(m.groups()) if m else u  # 저장소 주소는 소유자/이름까지만 본다


def rows(path: str) -> list[tuple[str, str, str]]:
    """(이름, 정규화 주소, 원문 줄). 머리 줄 · 구분 줄은 뺀다."""
    out = []
    for line in io.open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.startswith("| ") or line.startswith("| 이름 ") or set(line) <= set("|- "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        url = norm_url(cells[1]) if cells[1] not in ("", "-") else ""
        out.append((cells[0], url, line))
    return out


def name_keys(name: str) -> list[str]:
    """「llama.cpp (llama-server 라우터)」 → ["llama.cpp", "llama-server"]. 괄호 안 영문 별칭도 이름으로 본다."""
    keys = [re.sub(r"\s*\(.*?\)\s*", " ", name).strip()]
    keys += re.findall(r"\(([A-Za-z0-9._-]+)", name)
    return [k for k in keys if len(k) >= MIN_NAME]


def lookup(prompt: str, catalog: str) -> str:
    if not os.path.isfile(catalog):
        return ""
    table = rows(catalog)
    hits: list[str] = []
    missing: list[str] = []
    for u in URL_RE.findall(prompt):
        u = u.rstrip(TRAIL)  # 목록 · 문장 끝 쉼표 · 마침표는 주소가 아니다
        n = norm_url(u)
        found = [r[2] for r in table if r[1] and (r[1] == n or n.startswith(r[1] + "/"))]
        if found:
            hits += [f for f in found if f not in hits]
        elif u not in missing:
            missing.append(u)
    low = prompt.lower()
    for name, _url, line in table:
        if line in hits:
            continue
        for k in name_keys(name):
            if re.search(r"(?<![A-Za-z0-9])" + re.escape(k.lower()) + r"(?![A-Za-z0-9])", low):
                hits.append(line)
                break
    if not hits and not missing:
        return ""
    parts = []
    if hits:
        parts.append("[catalog] 도구 목록에 있음 — 다시 조사하기 전에 이 줄부터 본다(" + catalog + "):\n" + "\n".join(hits))
    if missing:
        parts.append("[catalog] 도구 목록에 없음: " + " · ".join(missing)
                     + " — 살펴보면 그 세션에서 " + catalog + " 에 한 줄 추가한다.")
    return "\n".join(parts)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    catalog = CATALOG
    if "--catalog" in sys.argv:
        catalog = sys.argv[sys.argv.index("--catalog") + 1]
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    try:
        prompt = json.loads(raw).get("prompt", "") if raw.strip() else ""
    except ValueError:
        prompt = ""
    ctx = lookup(prompt, catalog)
    if ctx:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

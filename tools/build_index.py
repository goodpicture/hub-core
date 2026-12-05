"""build_index.py — 색인 생성기 (현황 허브 공용 한 벌).

<칸> 폴더의 `progress_*.md` (옛 이름 `진행현황_*.md` 도 읽는다) 를 이름순 = 날짜순 권으로 읽고,
등록된 절만 담은 `index.md` 를 그 폴더에 쓴다. 등록부는 index.md 자신이다. 사실은 안 담는다.

Usage:  python tools/build_index.py --dir <칸 또는 프로젝트 폴더> [--out index.md] [--check] [--add 1 2 3]
        --check 는 안 쓴다; 색인이 낡았으면 exit 1.
바뀐 것: --dir · 파일 이름(progress/index, 옛 진행현황 호환).
옛 프로젝트는 `--out 색인.md` 로 옛 이름을 그대로 쓴다.
"""
from __future__ import annotations

import io
import os
import re
import sys
from datetime import datetime

ROOT = os.getcwd()
if "--dir" in sys.argv:
    ROOT = os.path.abspath(sys.argv[sys.argv.index("--dir") + 1])
OUT_DEFAULT = os.path.join(ROOT, "index.md")
RE_VOL = re.compile(r"(진행현황|progress)_.*\.md$")

def find_volumes(root: str) -> list:
    """progress_*.md in root, date order. Range text is filled from the scanned sections."""
    names = sorted(f for f in os.listdir(root) if RE_VOL.match(f))
    vols = []
    for i, fn in enumerate(names, 1):
        secs = scan(os.path.join(root, fn))
        nums = [int(re.match(r"\d+", x["no"]).group()) for x in secs]
        rng = ("§%d~§%d" % (min(nums), max(nums))) if nums else "-"
        if i == len(names):
            rng += " (★현재)"
        vols.append((fn, "%d권" % i, rng))
    return vols


# 1·2권은 `## 12. 제목`, 3권 이후는 `## §133. 제목` — 둘 다 잡는다.
RE_HEAD = re.compile(r"^#{2,3}\s+§?(\d+(?:-[A-Za-z0-9]+)*)\.\s*(.+?)\s*$")
# ★§594-284: `### 594-284.` 소절도 절로 읽는다(번호에 대시가 여럿이어도 된다, 예 594-52-1).
RE_HEAD3 = re.compile(r"^###\s+§?(\d+(?:-[A-Za-z0-9]+)+)\.\s*(.+?)\s*$")
# 본문 줄 머리 출처 표시 — `관측:` `사람:` `제안:` `추론:` (앞에 `- `·번호·강조는 허용)
RE_MARK = re.compile(r"^\s*(?:[-*]\s+|\d+[.)]\s+)?(?:\*\*|★|⚠️)*\s*(관측|사람|제안|추론)\s*[0-9a-zA-Z]*\s*:")
# 정형 대체 줄만 읽는다 — 자유 문장의 「정정·대체」 는 안 읽는다(틀린 연결 방지).
RE_SUPER = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?대체\s*:(.*)$")
RE_SUPERSEDED = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?→\s*대체됨\s*:(.*)$")
RE_REF = re.compile(r"§(\d+(?:-[A-Za-z0-9]+)*)")
RE_PAREN = re.compile(r"\(([^)]*)\)")
RE_DATE = re.compile(r"\((\d{4}-\d{2}-\d{2})[^)]*\)\s*$")
RE_FLAG = re.compile(r"`(--[a-z0-9-]{3,})`")
RE_PROBE = re.compile(r"`?(probe_[a-z0-9_]+)\.py`?")

# 절의 **성격** — 제목에서 결정론으로 읽는다. 요약이 아니라 **분류**다.
KINDS = [
    ("자", ("잣대 동결", "자 —", "자를 동결", "잣대를 동결", "의 자 —")),
    ("판정", ("판정", "GO", "NO-GO", "실측")),
    ("사람결정", ("사람 결정", "사람이 정", "사람 지시")),
    ("배선", ("배선", "집행", "수리", "제거")),
    ("기록", ("기록용", "참고 절", "보관")),
    ("사고", ("작업 사고", "정정", "오진", "틀렸")),
]


def kind_of(title: str) -> str:
    for name, keys in KINDS:
        if any(k in title for k in keys):
            return name
    return "-"


def strip_deco(t: str) -> str:
    """★·** 같은 강조만 걷어낸다. **낱말은 안 바꾼다**(요약 금지)."""
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    return t.replace("★", "").replace("⚠️", "").strip()


def source_of(raw_title: str) -> str:
    """제목 괄호 안 또는 제목의 「사람 결정·사람 지시」 → 사람. 없고 Opus/Sonnet 이면 AI, 없으면 -.

    §594-286: 사람이 정하고 AI 가 받아 적은 절을 AI 로 표시하면 출처가 섞인다.
    """
    paren = " ".join(RE_PAREN.findall(raw_title))
    if "사람" in paren or "사람 결정" in raw_title or "사람 지시" in raw_title:
        return "사람"
    if "Opus" in paren or "Sonnet" in paren or re.search(r"AI", paren):
        return "AI"
    return "-"


def scan(path: str) -> list:
    if not os.path.isfile(path):
        return []
    out, cur = [], None
    for i, line in enumerate(io.open(path, encoding="utf-8", errors="replace"), 1):
        m = RE_HEAD.match(line) or RE_HEAD3.match(line)
        if m:
            title = m.group(2)
            d = RE_DATE.search(title)
            cur = {"no": m.group(1), "line": i,
                   "title": strip_deco(RE_DATE.sub("", title)).rstrip(" ("),
                   "date": d.group(1) if d else "",
                   "kind": kind_of(title), "flags": set(), "probes": set(),
                   "src": source_of(title), "marks": {}, "replaces": [], "replaced_by": []}
            out.append(cur)
        elif cur is not None:
            cur["flags"].update(RE_FLAG.findall(line))
            cur["probes"].update(RE_PROBE.findall(line))
            mm = RE_MARK.match(line)
            if mm:
                cur["marks"][mm.group(1)] = cur["marks"].get(mm.group(1), 0) + 1
            ms = RE_SUPER.match(line)
            if ms:
                cur["replaces"] += [r for r in RE_REF.findall(ms.group(1)) if r not in cur["replaces"]]
            ms = RE_SUPERSEDED.match(line)
            if ms:
                cur["replaced_by"] += [r for r in RE_REF.findall(ms.group(1)) if r not in cur["replaced_by"]]
    return out


def source_cell(s: dict) -> str:
    order = ("관측", "사람", "제안", "추론")
    marks = "·".join("%s%d" % (k, s["marks"][k]) for k in order if k in s["marks"])
    if s["src"] == "-" and not marks:
        return "-"
    return (s["src"] + (" " + marks if marks else "")) if s["src"] != "-" else marks


def chain_heads(no: str, bysec: dict) -> list:
    """`→ 대체됨` 포인터를 끝까지 따라가 머리(더 이상 대체됨이 아닌 절) 목록을 돌려준다."""
    heads, seen, stack = [], {no}, [no]
    while stack:
        cur = stack.pop()
        nxt = bysec.get(cur, {}).get("replaced_by", [])
        if not nxt and cur != no and cur not in heads:
            heads.append(cur)
        for n in nxt:
            if n not in seen:
                seen.add(n)
                stack.append(n)
    return heads


RE_ROW = re.compile(r"^\|\s*§(\d+(?:-[A-Za-z0-9]+)?)\s*\|")
NL = chr(10)


def registered(path: str) -> list:
    """★등록부는 출력 색인 파일 자신이다 — 이미 실린 절 번호를 그대로 읽는다.

    별도 등록 파일을 **안 만든다**: 파일이 둘이면 갈라질 수 있고, 그게 §8-b 가 경계한 것이다.
    """
    if not os.path.isfile(path):
        return []
    out = []
    for line in io.open(path, encoding="utf-8", errors="replace"):
        m = RE_ROW.match(line.strip())
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


def build(keys: list, root: str = None, volumes: list = None) -> str:
    """등록된 절 `keys` 만 progress 권에서 다시 뽑아 색인 본문을 만든다."""
    root = root or ROOT
    allsecs = [(fn, vol, rng, scan(os.path.join(root, fn))) for fn, vol, rng in (volumes or find_volumes(root))]
    bysec: dict = {}
    for _fn, _vol, _rng, _secs in allsecs:
        for _s in _secs:
            bysec.setdefault(_s["no"], _s)
    # ★대체됨 절이 등록돼 있으면 사슬 머리까지 자동 등록한다(§594-284).
    keys = list(keys)
    for k in list(keys):
        for h in chain_heads(k, bysec) if k in bysec else []:
            if h not in keys:
                keys.append(h)
        for r in bysec.get(k, {}).get("replaced_by", []):
            if r in bysec and r not in keys:
                keys.append(r)
    L = ["# 색인 — `progress_*.md` (옛 `진행현황_*.md`) 위치표",
         "",
         "> ★**자동 생성이다. 손으로 고치지 마라** — `tools/build_index.py --dir <칸>` 이 progress 권에서 다시 뽑는다.",
         "> ★**사실을 저장하지 않는다.** 제목과 위치만 옮긴다(요약을 만들면 낡는 순간 거짓이 된다).",
         "> 지워져도 잃는 것은 **시간**이지 정보가 아니다 — progress 를 다시 읽으면 복구된다.",
         "",
         "> ★★**증분이다**: 과거를 한 번에 넣지 않고 **찾으면 그때그때 추가한다**.",
         "> ⇒ 여기 실린 절은 ★**실제로 찾아 쓴 것**이다. **전체 목록이 아니다.**",
         "> 추가:  `python tools/build_index.py --dir <칸> --add 3 5`",
         "",
         "> 생성: %s · 등록 %d절" % (datetime.now().strftime("%Y-%m-%d %H:%M"), len(keys)),
         ""]
    L += ["## 권 (전체 규모 — 등록과 별개)", "",
          "| 권 | 파일 | 범위 | 절 수 |", "|---|---|---|---|"]
    for fn, vol, rng, secs in allsecs:
        L.append("| %s | `%s` | %s | %d |" % (vol, fn, rng, len(secs)))
    L.append("")

    want = set(keys)
    picked, missing = [], set(want)
    for fn, vol, rng, secs in allsecs:
        rows = [s for s in secs if s["no"] in want]
        missing -= {s["no"] for s in rows}
        if rows:
            picked.append((vol, fn, rows))

    L += ["## 등록된 절", ""]
    if not picked:
        L += ["*(아직 없다 — `--add` 로 찾은 절을 그때그때 넣는다)*", ""]
    for vol, fn, rows in picked:
        L += ["### %s — `%s`" % (vol, fn), "",
              "| 절 | 성격 | 제목 | 날짜 | 줄 | 출처 | 대체 |", "|---|---|---|---|---|---|---|"]
        for s in sorted(rows, key=lambda r: int(re.match(r"\d+", r["no"]).group())):
            sup = []
            if s["replaces"]:
                sup.append("대체: " + " ".join("§" + r for r in s["replaces"]))
            if s["replaced_by"]:
                hs = chain_heads(s["no"], bysec) or s["replaced_by"]
                sup.append("⚠️ 대체됨 → " + " ".join("§" + r for r in hs))
            L.append("| §%s | %s | %s | %s | %d | %s | %s |"
                     % (s["no"], s["kind"], s["title"].replace("|", "/")[:88],
                        s["date"], s["line"], source_cell(s), " ".join(sup) or "-"))
        L.append("")
    if missing:
        L += ["> ⚠️ progress 에서 못 찾은 등록: %s — 번호를 확인하라" % sorted(missing), ""]

    # ── 역색인 — ★**등록된 절 안에서만** 센다(전체를 훑지 않는다) ──────────────
    def rev(key: str, label: str) -> None:
        idx: dict = {}
        for vol, fn, rows in picked:
            for s in rows:
                for k in s[key]:
                    idx.setdefault(k, []).append("§" + s["no"])
        if not idx:
            return
        L.append("## 역색인 — %s (등록된 절 안)" % label)
        L.append("")
        L.append("| %s | 나오는 절 |" % label)
        L.append("|---|---|")
        for k in sorted(idx):
            L.append("| `%s` | %s |" % (k, " ".join(idx[k][:14])))
        L.append("")

    rev("flags", "CLI 플래그")
    rev("probes", "프로브")
    return NL.join(L) + NL


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out = OUT_DEFAULT
    if "--out" in sys.argv:
        out = os.path.join(ROOT, sys.argv[sys.argv.index("--out") + 1])  # 상대 경로는 --dir 기준
    keys = registered(out)
    if "--add" in sys.argv:
        for a in sys.argv[sys.argv.index("--add") + 1:]:
            if a.startswith("--"):
                break
            k = a.lstrip("§")
            if k not in keys:
                keys.append(k)
    text = build(keys)
    if "--check" in sys.argv:
        cur = io.open(out, encoding="utf-8").read() if os.path.isfile(out) else ""

        def strip(t):
            return NL.join(l for l in t.splitlines() if not l.startswith("> 생성:"))

        same = strip(cur) == strip(text)
        print("✅ 색인이 progress 와 맞다" if same else
              "⛔ 색인이 낡았다 — python tools/build_index.py --dir <칸>")
        return 0 if same else 1
    io.open(out, "w", encoding="utf-8").write(text)
    print("[index] %s — 등록 %d절 · %d줄" % (out, len(keys), len(text.splitlines())))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

"""전역 Claude 설정 → hub knowhow 사본 자동 갱신.

언제: SessionStart · SessionEnd 훅, 그리고 PostToolUse(Edit|Write) 훅 — 고친 파일이
      ~/.claude/CLAUDE.md 나 ~/.claude/settings.json 일 때만 일한다.
어디서: hub 를 고치는 PC 에서만 — `tools/hub_pc.json` 의 "editor"(PC 이름, COMPUTERNAME/HOSTNAME).
      다른 PC 는 pull 만 하므로 아무것도 안 쓴다. 편집 PC 를 바꾸면 그 한 줄만 고친다.
      "folders" 에 PC 이름 → 사본 폴더 이름. 없으면 `pc_<PC 이름 소문자>`.
무엇을:
  ~/.claude/CLAUDE.md      → knowhow/<폴더>/global_CLAUDE.md (그대로)
  ~/.claude/settings.json  → knowhow/<폴더>/settings.sanitized.json
                             (key · token · secret · password 가 이름에 든 값은 "<removed>")
커밋은 안 한다 — 세션 정리 ⑥ 에서 사람 지시로.
"""
import json
import os
import re
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parent.parent
CONF = HUB / "tools" / "hub_pc.json"
HOME = Path(os.path.expanduser("~")) / ".claude"
SRC_MD = HOME / "CLAUDE.md"
SRC_SET = HOME / "settings.json"
SECRET = re.compile(r"key|token|secret|password", re.I)


def scrub(v):
    if isinstance(v, dict):
        return {k: ("<removed>" if SECRET.search(k) and not isinstance(x, (dict, list)) else scrub(x))
                for k, x in v.items()}
    if isinstance(v, list):
        return [scrub(x) for x in v]
    return v


def write_if_changed(path: Path, text: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def pc_name() -> str:
    return (os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "").upper()


def dest_for(pc: str, conf_path: Path = CONF):
    """편집 PC 면 사본 폴더, 아니면 None."""
    try:
        conf = json.loads(conf_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not pc or pc != str(conf.get("editor", "")).upper():
        return None
    folder = {k.upper(): v for k, v in (conf.get("folders") or {}).items()}.get(pc) or "pc_" + pc.lower()
    return HUB / "knowhow" / folder


def sync(home: Path, dest: Path) -> list:
    done = []
    md = home / "CLAUDE.md"
    if md.exists() and write_if_changed(dest / "global_CLAUDE.md", md.read_text(encoding="utf-8")):
        done.append("global_CLAUDE.md")
    st = home / "settings.json"
    if st.exists():
        try:
            data = json.loads(st.read_text(encoding="utf-8"))
        except ValueError:
            data = None
        if data is not None:
            text = json.dumps(scrub(data), ensure_ascii=False, indent=2) + "\n"
            if write_if_changed(dest / "settings.sanitized.json", text):
                done.append("settings.sanitized.json")
    return done


def relevant(stdin_text: str) -> bool:
    """PostToolUse 입력이면 고친 파일이 전역 둘 중 하나일 때만."""
    try:
        data = json.loads(stdin_text) if stdin_text.strip() else {}
    except ValueError:
        return True
    fp = (data.get("tool_input") or {}).get("file_path")
    if not fp:
        return True
    p = os.path.normcase(os.path.abspath(fp))
    return p in (os.path.normcase(str(SRC_MD)), os.path.normcase(str(SRC_SET)))


def main() -> int:
    dest = dest_for(pc_name())
    if dest is None:
        return 0
    stdin_text = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    if not relevant(stdin_text):
        return 0
    try:
        sync(HOME, dest)
    except OSError:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())

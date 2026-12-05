"""한국어 검사 훅 — 전역(모든 프로젝트).

- `post`(PostToolUse): 도구가 끝난 직후 그 호출 바로 앞 어시스턴트 글에 영어 줄이 있으면 그 자리에서 되돌려 보낸다(종료 2).
  사람이 「30번 넘게 봤다」 · 「뒤에서 적으면 어떤 타이밍인지 우째 아냐」(2026-12-04).
  PreToolUse 로 막는 판은 못 씀 — 관측(2026-12-04): 앞에 글이 있으면 훅이 불린 때 기록 파일에 그 글 · tool_use 줄이 아직 없음(4초 기다려도) ·
  PostToolUse 때는 0.03초 안에 있음.
- 인자 없음(Stop): 이번 차례(마지막 사람 말 뒤) 어시스턴트 글 — 도구 사이 짧은 글까지 — 에서
한글 없이 영어 낱말만 이어진 줄을 찾으면 한 번 되돌려 보낸다.

- 사람 지시(전역 CLAUDE.md 「답은 사용자의 언어로」)를 세 번 넘게 어겨서 문장 대신 검사로(전역 R1).
- 백틱 · 코드 블록 · 주소 · 경로는 안 본다 — 코드 · 명령 · 파일명은 원문이 규칙.
- 같은 끝에서 두 번 막지 않는다(`stop_hook_active`).
- 스스로 시험: `python lang_check.py --selftest`.
"""
import json
import re
import sys

CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
NOISE = re.compile(r"https?://\S+|[A-Za-z]:[\\/]\S*|\S*[\\/]\S+|\S+\.\w{1,5}\b|§[\w\-·]+")
HANGUL = re.compile(r"[\uac00-\ud7a3]")
WORD = re.compile(r"\b[A-Za-z]{2,}\b")
MIN_WORDS = 8  # 짧은 영어 줄은 안 봄 — 사람 「작은 영문은 신경 쓰지 마라, 토큰만 매번 더 먹네」(2026-12-04)


def turn_texts(path: str) -> list:
    """마지막 사람 말(도구 결과가 아닌 user 글) 뒤의 어시스턴트 글 조각 전부."""
    try:
        with open(path, encoding="utf-8") as f:
            recs = [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError):
        return []
    out = []
    for rec in recs:
        msg = rec.get("message") or {}
        content = msg.get("content")
        if rec.get("type") == "user":
            human = isinstance(content, str) or any(
                isinstance(c, dict) and c.get("type") == "text" for c in content or [])
            if human:
                out = []
        elif rec.get("type") == "assistant":
            if isinstance(content, str):
                out.append(content)
            else:
                out += [c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text"]
    return out


def recent_texts(path: str, tool_id: str = "") -> list:
    """마지막 user 기록(사람 말 · 도구 결과 모두) 뒤의 어시스턴트 글 — 지금 도구 호출 바로 앞 글. tool_id 를 주면 그 tool_use 줄에서 멈춤."""
    try:
        with open(path, encoding="utf-8") as f:
            recs = [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError):
        return []
    out = []
    for rec in recs:
        content = (rec.get("message") or {}).get("content")
        if rec.get("type") == "user":
            out = []
        elif rec.get("type") == "assistant":
            if tool_id and isinstance(content, list) and any(isinstance(c, dict) and c.get("id") == tool_id for c in content):
                out += [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
                break
            out += [content] if isinstance(content, str) else [c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text"]
    return out


def _wait_for(path: str, tool_id: str, limit: float = 4.0) -> float:
    """기록 파일은 늦게 써진다(2026-12-04 관측: 훅이 불린 때 바로 앞 글 · 이번 tool_use 줄이 아직 없음).
    이번 tool_use 줄이 나타날 때까지 기다린다 — 조건 기다림 · 상한 limit 초. 돌려주는 값은 기다린 초(-1 = 못 봄)."""
    import time
    if not tool_id:
        return -1
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        try:
            with open(path, encoding="utf-8") as f:
                if tool_id in f.read():
                    return round(time.monotonic() - t0, 2)
        except OSError:
            return -1
        time.sleep(0.1)
    return -1


def post() -> int:
    """PostToolUse: 도구가 끝난 직후 — 이번 호출 바로 앞 글에 영어 줄이 있으면 바로 되돌려 보냄(종료 2 → 모델이 그 자리에서 받음)."""
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    path, tid = data.get("transcript_path") or "", data.get("tool_use_id") or ""
    _wait_for(path, tid, 2.0)
    texts = recent_texts(path, tid)
    hits = [h for t in texts for h in english_lines(t)]
    if not hits:
        return 0
    sys.stderr.write("바로 앞 글이 영어: " + " · ".join(f"「{h}」" for h in hits[:3])
                     + " — 다시 쓰지 말고 다음 글부터 한국어로.\n")
    return 2


def english_lines(text: str) -> list:
    plain = CODE.sub(" ", text)
    hits = []
    for line in plain.splitlines():
        rest = NOISE.sub(" ", line)
        if HANGUL.search(rest):
            continue
        if len(WORD.findall(rest)) >= MIN_WORDS:
            hits.append(line.strip()[:80])
    return hits


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if data.get("stop_hook_active"):
        return 0
    texts = turn_texts(data.get("transcript_path") or "")
    if not texts and isinstance(data.get("last_assistant_message"), str):
        texts = [data["last_assistant_message"]]
    hits = [h for t in texts for h in english_lines(t)]
    if not hits:
        return 0
    sys.stderr.write("영어 문장: " + " · ".join(f"「{h}」" for h in hits[:3])
                     + " — 다시 쓰지 말고 다음부터 한국어로(답은 한 줄도 더 쓰지 않아도 됨).\n")
    return 2


def selftest() -> None:
    assert english_lines("Now the newfile validator default is set for every new file.") == ["Now the newfile validator default is set for every new file."]
    assert english_lines("Default is already 27b-think for all three models here. Now the edits.")
    assert not english_lines("Freeze the design first.")                    # 짧은 줄은 안 봄(2026-12-04)
    assert not english_lines("기본값은 이미 `qwen3.8-27b-think` 입니다.")
    assert not english_lines("```\nthis is a long english code block line\n```")
    assert not english_lines("`venv\\Scripts\\python.exe probes\\run_agent_routine.py --no-feel`")
    assert not english_lines("| `model-alias-c128` | Flash |")
    assert not english_lines("<workspace>\\my_project\\tools\\llama_router.ps1")
    import os
    import tempfile
    t = os.path.join(tempfile.mkdtemp(), "t.jsonl")
    rows = [{"type": "user", "message": {"content": "해 줘"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Now implement the server side."}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "서버 쪽을 만듭니다."}, {"type": "tool_use"}]}}]
    with open(t, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    assert recent_texts(t) == ["서버 쪽을 만듭니다."]          # 도구 결과 앞의 영어 글은 지난 일 — 다시 안 막음
    assert len(turn_texts(t)) == 2                              # Stop 은 차례 전체
    rows[3]["message"]["content"][0]["text"] = "Fix the fake agent and restart the whole server again now."
    with open(t, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    assert [h for x in recent_texts(t) for h in english_lines(x)] == ["Fix the fake agent and restart the whole server again now."]
    rows[3]["message"]["content"] = [{"type": "text", "text": "Now run the tests again and check every single result line."}, {"type": "tool_use", "id": "T9"}]
    rows.append({"type": "assistant", "message": {"content": [{"type": "text", "text": "Later english text after it."}]}})
    with open(t, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    assert recent_texts(t, "T9") == ["Now run the tests again and check every single result line."]  # post: 이번 tool_use 앞 글만
    print("selftest OK")


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")  # python -I 는 PYTHONUTF8 을 안 봄 — 윈도 cp949 로 나가면 Claude Code 가 깨진 글을 받음
    if sys.argv[1:] == ["--selftest"]:
        selftest()
        sys.exit(0)
    sys.exit(post() if sys.argv[1:] == ["post"] else main())

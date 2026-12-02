"""장면 텍스트 → 이미지 프롬프트. ANTHROPIC_API_KEY 가 있으면 Claude 로 영어 프롬프트 생성, 없으면 규칙 기반."""
from __future__ import annotations
import json, os, re

STYLE_DEFAULT = "clean modern editorial illustration, soft cinematic lighting, 16:9, no text, no watermark"


def heuristic(scene, style: str) -> str:
    subject = scene.chapter or scene.lines[0]["text"][:80]
    return f"{subject}. {scene.lines[0]['text'][:120]}. {style}"


def claude_prompts(scenes, style: str, topic: str = "", model: str = "claude-haiku-5-5", batch: int = 12):
    import requests
    key = os.environ["ANTHROPIC_API_KEY"]
    for i in range(0, len(scenes), batch):
        chunk = scenes[i:i + batch]
        items = [{"id": s.index, "chapter": s.chapter, "text": s.text[:600]} for s in chunk]
        msg = (f"다음은 영상의 장면별 내레이션입니다. 주제: {topic or '(없음)'}\n"
               f"각 장면에 어울리는 이미지 생성 프롬프트를 영어로 한 문장씩 만드세요. 공통 스타일: {style}.\n"
               "규칙: 이미지 속에 글자/로고/실존 인물 얼굴을 넣지 말 것, 장면의 핵심 사물·분위기를 구체적으로, "
               "전체 영상에서 스타일이 일관되게.\n"
               'JSON 배열만 출력: [{"id":0,"prompt":"..."}]\n\n' + json.dumps(items, ensure_ascii=False))
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=120,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                          json={"model": model, "max_tokens": 3000, "messages": [{"role": "user", "content": msg}]})
        r.raise_for_status()
        text = r.json()["content"][0]["text"]
        data = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
        by_id = {d["id"]: d["prompt"] for d in data}
        for s in chunk:
            s.prompt = f'{by_id[s.index]} {style}' if s.index in by_id else heuristic(s, style)


def make_prompts(scenes, style: str = STYLE_DEFAULT, topic: str = ""):
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            claude_prompts(scenes, style, topic); return "claude"
        except Exception as e:  # noqa
            print(f"[경고] Claude 프롬프트 생성 실패({e}) → 규칙 기반으로 대체")
    for s in scenes:
        s.prompt = heuristic(s, style)
    return "heuristic"

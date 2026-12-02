"""대본 파서: 화자 태그, 챕터, 쉼 표시, 문장 단위 분할.

대본 문법 (모두 선택사항)
  # 챕터 제목            -> 챕터 시작 (긴 무음 + 챕터 마커)
  [진행자] 안녕하세요.    -> 화자 지정 (이후 줄에 계속 적용)
  진행자: 안녕하세요.     -> 위와 동일
  (쉼 1.5)               -> 1.5초 무음 삽입 (한 줄 단독)
  빈 줄                  -> 문단 구분 (문단 간 무음)
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

_SPEAKER_BRACKET = re.compile(r"^\[([^\]\n]{1,20})\]\s*(.*)$")
_SPEAKER_COLON = re.compile(r"^([가-힣A-Za-z0-9_]{1,12})\s*[:：]\s*(.+)$")
_PAUSE = re.compile(r"^\(\s*(?:쉼|pause)\s*([0-9.]+)\s*(?:초|s)?\s*\)$", re.I)
_SENT_END = re.compile(r"(?<=[.!?。！？…])[\"'”’)\]]*\s+|(?<=다\.)\s+")


@dataclass
class Segment:
    kind: str                     # "speech" | "pause" | "chapter"
    text: str = ""
    speaker: str = "default"
    seconds: float = 0.0
    chapter: str = ""
    para_end: bool = False        # 문단 끝이면 더 긴 무음


def split_sentences(text: str, max_chars: int = 220) -> list[str]:
    """문장 단위로 쪼개고, 너무 긴 문장은 쉼표/공백 기준으로 추가 분할."""
    parts = [p.strip() for p in _SENT_END.split(text) if p and p.strip()]
    out: list[str] = []
    for p in parts:
        while len(p) > max_chars:
            cut = max(p.rfind(c, 0, max_chars) for c in (",", "，", "、", " "))
            cut = cut if cut > max_chars // 3 else max_chars
            out.append(p[:cut].strip())
            p = p[cut:].strip(" ,，、")
        if p:
            out.append(p)
    return out


def merge_sentences(sentences: list[str], max_chars: int = 220) -> list[str]:
    """짧은 문장을 합쳐 호출 수를 줄이되 max_chars는 넘기지 않는다."""
    out: list[str] = []
    buf = ""
    for s in sentences:
        if buf and len(buf) + 1 + len(s) > max_chars:
            out.append(buf)
            buf = s
        else:
            buf = f"{buf} {s}".strip()
    if buf:
        out.append(buf)
    return out


def parse_script(raw: str, max_chars: int = 220) -> list[Segment]:
    segs: list[Segment] = []
    speaker = "default"
    chapter = ""
    para: list[str] = []

    def flush(end_para: bool = True):
        if not para:
            return
        text = " ".join(para).strip()
        para.clear()
        pieces = merge_sentences(split_sentences(text, max_chars), max_chars)
        for i, piece in enumerate(pieces):
            segs.append(Segment("speech", piece, speaker, chapter=chapter,
                                para_end=end_para and i == len(pieces) - 1))

    for line in raw.replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if not s:
            flush()
            continue
        if s.startswith("#"):
            flush()
            chapter = s.lstrip("#").strip()
            segs.append(Segment("chapter", chapter, chapter=chapter))
            continue
        m = _PAUSE.match(s)
        if m:
            flush()
            segs.append(Segment("pause", seconds=float(m.group(1))))
            continue
        m = _SPEAKER_BRACKET.match(s) or _SPEAKER_COLON.match(s)
        if m:
            flush(end_para=False)
            speaker = m.group(1).strip()
            s = m.group(2).strip()
            if not s:
                continue
        para.append(s)
    flush()
    return segs


def speakers_in(segs: list[Segment]) -> list[str]:
    seen: list[str] = []
    for s in segs:
        if s.kind == "speech" and s.speaker not in seen:
            seen.append(s.speaker)
    return seen


def estimate_minutes(segs: list[Segment], chars_per_min: int = 330) -> float:
    return sum(len(s.text) for s in segs if s.kind == "speech") / chars_per_min

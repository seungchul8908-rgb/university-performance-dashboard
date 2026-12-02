"""타임라인을 '장면'(슬라이드 한 장이 유지되는 구간)으로 묶는다."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Scene:
    index: int
    start: float
    end: float = 0.0
    chapter: str = ""
    lines: list = field(default_factory=list)     # timeline 항목들
    prompt: str = ""
    image: str = ""

    @property
    def text(self) -> str:
        return " ".join(l["text"] for l in self.lines)


def build_scenes(timeline: list[dict], total: float, target: float = 25.0,
                 min_len: float = 10.0, max_len: float = 45.0) -> list[Scene]:
    """챕터 경계는 항상 끊고, 목표 길이(target)를 넘으면 문장/문단 경계에서 끊는다."""
    scenes: list[Scene] = []
    cur: Scene | None = None
    for it in timeline:
        brk = cur is None or it["chapter"] != cur.chapter
        if not brk:
            prev = cur.lines[-1]
            played = prev["end"] - cur.start
            if it["end"] - cur.start > max_len:
                brk = True
            elif played >= target and prev.get("para_end"):
                brk = True                       # 목표 길이를 넘기고 문단이 끝났으면 끊기
            elif played >= target + 8:
                brk = True                       # 문단이 너무 길면 문장 경계에서 끊기
        if brk:
            cur = Scene(len(scenes), it["start"], chapter=it["chapter"])
            scenes.append(cur)
        cur.lines.append(it)
    # 너무 짧은 마지막/중간 장면은 앞 장면에 합친다 (챕터가 같을 때만)
    merged: list[Scene] = []
    for sc in scenes:
        sc_len = sc.lines[-1]["end"] - sc.start
        if merged and sc_len < min_len and merged[-1].chapter == sc.chapter:
            merged[-1].lines += sc.lines
        else:
            merged.append(sc)
    # 연속 구간으로: 장면 i 는 다음 장면 시작까지(무음 포함), 마지막은 전체 길이까지
    if merged:
        merged[0].start = 0.0
    for i, sc in enumerate(merged):
        sc.index = i
        sc.end = merged[i + 1].start if i + 1 < len(merged) else total
    return merged

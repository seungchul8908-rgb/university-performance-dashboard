"""장면 이미지 + 음성 + 자막 → mp4. 장면별 클립(자막 포함)을 병렬 렌더링한 뒤 이어붙이고 오디오를 입힌다."""
from __future__ import annotations
import json, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from .images import make_image
from .pipeline import fmt_ts, _run
from .prompts import STYLE_DEFAULT, make_prompts
from .scenes import build_scenes

SIZES = {"1080p": (1920, 1080), "720p": (1280, 720), "480p": (854, 480)}


def _wrap(text: str, width: int = 24) -> str:
    out, line = [], ""
    for w in text.split(" "):
        if line and len(line) + 1 + len(w) > width:
            out.append(line); line = w
        else:
            line = f"{line} {w}".strip()
    if line: out.append(line)
    return "\\N".join(out[:3])


def _scene_ass(scene, path: Path, size: tuple[int, int]):
    w, h = size
    fs = int(h * 0.052)
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\n\n[V4+ Styles]\n"
            "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,"
            "ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
            f"Style: Default,Malgun Gothic,{fs},&H00FFFFFF,&H000000FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,1,3,1,2,{int(w*0.06)},{int(w*0.06)},{int(h*0.07)},1\n\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    def ts(t):
        t = max(0, t); h_, r = divmod(t, 3600); m, s = divmod(r, 60)
        return f"{int(h_)}:{int(m):02d}:{s:05.2f}"
    ev = []
    for l in scene.lines:
        # 긴 문장은 두 줄 단위로 쪼개 시간 비례 배분
        words = l["text"].split(" "); chunks, cur = [], ""
        for wd in words:
            if len(cur) + len(wd) > 44 and cur: chunks.append(cur); cur = wd
            else: cur = f"{cur} {wd}".strip()
        if cur: chunks.append(cur)
        tot = sum(len(c) for c in chunks) or 1
        t0 = l["start"] - scene.start; dur = l["end"] - l["start"]
        for c in chunks:
            d = dur * len(c) / tot
            ev.append(f"Dialogue: 0,{ts(t0)},{ts(t0 + d)},Default,,0,0,0,,{_wrap(c)}")
            t0 += d
    path.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")


def _render_clip(scene, frames: int, fps: int, size, motion: str, work: Path, subtitles: bool) -> str:
    w, h = size
    out = work / f"clip_{scene.index:03d}.mp4"
    if subtitles:
        _scene_ass(scene, work / f"clip_{scene.index:03d}.ass", size)
    if motion == "zoom":
        zin = scene.index % 2 == 0
        z = f"min(1.0+0.0006*on,1.15)" if zin else f"max(1.15-0.0006*on,1.0)"
        vf = (f"scale={w*2}:{h*2},zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}")
    else:
        vf = f"scale={w}:{h}"
    if subtitles:
        vf += f",subtitles=clip_{scene.index:03d}.ass"
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", scene.image, "-vf", vf + ",format=yuv420p",
           "-frames:v", str(frames), "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
           "-pix_fmt", "yuv420p", out.name]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"장면 {scene.index + 1} 렌더링 실패: {r.stderr[-500:]}")
    return str(out)


def make_video(out_dir: str | Path, name: str = "output", provider: str = "card", style: str = STYLE_DEFAULT,
               topic: str = "", resolution: str = "720p", fps: int = 24, motion: str = "zoom",
               subtitles: bool = True, scene_seconds: float = 25.0, workers: int = 3,
               progress: Callable[[str, int, int], None] | None = None) -> dict:
    out_dir = Path(out_dir).resolve()
    timeline = json.loads((out_dir / "timeline.json").read_text(encoding="utf-8"))
    audio = out_dir / f"{name}.mp3"
    from .pipeline import _duration
    total = _duration(str(audio))
    size = SIZES[resolution]
    scenes = build_scenes(timeline, total, target=scene_seconds)
    pm = make_prompts(scenes, style, topic)
    (out_dir / "scenes.json").write_text(json.dumps(
        [{"index": s.index, "start": s.start, "end": s.end, "chapter": s.chapter, "prompt": s.prompt} for s in scenes],
        ensure_ascii=False, indent=1), encoding="utf-8")

    # 이미지 (공급자별 동시 호출 수 제한)
    n = len(scenes); done = 0
    img_workers = 1 if provider == "pollinations" else (3 if provider == "openai" else workers)
    with ThreadPoolExecutor(img_workers) as ex:
        futs = {ex.submit(make_image, provider, s, out_dir / "images"): s for s in scenes}
        for f in as_completed(futs):
            futs[f].image = f.result(); done += 1
            if progress: progress("이미지", done, n)

    # 프레임 경계를 누적 반올림 → 오디오와 드리프트 없음
    bounds = [round(s.start * fps) for s in scenes] + [round(total * fps)]
    work = out_dir / "clips"; work.mkdir(exist_ok=True)
    done = 0; clips: dict[int, str] = {}
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(_render_clip, s, max(1, bounds[i + 1] - bounds[i]), fps, size, motion, work, subtitles): s
                for i, s in enumerate(scenes)}
        for f in as_completed(futs):
            clips[futs[f].index] = f.result(); done += 1
            if progress: progress("영상 렌더링", done, n)

    lst = work / "list.txt"
    lst.write_text("".join(f"file '{clips[i]}'\n" for i in range(n)), encoding="utf-8")
    mp4 = out_dir / f"{name}.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(audio),
          "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
          "-movflags", "+faststart", str(mp4)])
    return {"mp4": str(mp4), "scenes": n, "prompt_mode": pm, "duration_sec": total}

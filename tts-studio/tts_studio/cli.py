from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .engines import Voice, make_engine
from .pipeline import Options, synthesize
from .script import estimate_minutes, parse_script, speakers_in

DEFAULT_EDGE = {"default": "ko-KR-SunHiNeural"}


def load_voices(path: str | None, engine: str, voice: str | None) -> dict[str, Voice]:
    if path:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return {k: Voice(**(v if isinstance(v, dict) else {"id": v})) for k, v in raw.items()}
    if voice:
        return {"default": Voice(voice)}
    if engine == "edge":
        return {"default": Voice(DEFAULT_EDGE["default"])}
    if engine == "dummy":
        return {"default": Voice("dummy")}
    sys.exit("--voice 또는 --voices voices.json 이 필요합니다 (ElevenLabs voice_id)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tts-studio", description="대본 → 롱폼 음성(mp3) 변환기")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="대본을 음성으로 변환")
    r.add_argument("script"); r.add_argument("-o", "--out", default="out")
    r.add_argument("-e", "--engine", default="edge", choices=["edge", "elevenlabs", "dummy"])
    r.add_argument("--voice"); r.add_argument("--voices", help="화자별 음성 JSON")
    r.add_argument("--no-loudnorm", action="store_true"); r.add_argument("--workers", type=int)
    r.add_argument("--name", default="output")
    r.add_argument("--video", action="store_true", help="음성 뒤에 슬라이드 영상(mp4)까지 제작")
    r.add_argument("--images", default="card", choices=["card", "pollinations", "openai"], help="이미지 공급자")
    r.add_argument("--style", default=None, help="이미지 스타일 문구"); r.add_argument("--topic", default="")
    r.add_argument("--resolution", default="720p", choices=["480p", "720p", "1080p"])
    r.add_argument("--motion", default="zoom", choices=["zoom", "none"]); r.add_argument("--no-subs", action="store_true")
    r.add_argument("--scene-seconds", type=float, default=25.0)
    c = sub.add_parser("check", help="대본 분석 (화자/예상 길이/청크 수)"); c.add_argument("script")
    sub.add_parser("serve", help="웹 UI 실행").add_argument("--port", type=int, default=7860)
    a = ap.parse_args(argv)

    if a.cmd == "check":
        segs = parse_script(Path(a.script).read_text(encoding="utf-8"))
        n = sum(s.kind == "speech" for s in segs)
        print(f"청크 {n}개 · 화자 {speakers_in(segs)} · 예상 길이 약 {estimate_minutes(segs):.1f}분")
        return
    if a.cmd == "serve":
        from .web import app
        app.run(host="0.0.0.0", port=a.port); return

    text = Path(a.script).read_text(encoding="utf-8")
    eng = make_engine(a.engine)
    voices = load_voices(a.voices, a.engine, a.voice)
    opts = Options(loudnorm=not a.no_loudnorm, workers=a.workers)
    def prog(d, t, s): print(f"\r[{d}/{t}] {s:<40}", end="", flush=True)
    res = synthesize(text, eng, voices, a.out, opts, prog, a.name)
    print(f"\n음성 완료: {res['mp3']}  ({res['duration_sec']/60:.1f}분)")
    if a.video:
        from .prompts import STYLE_DEFAULT
        from .video import make_video
        def vp(stage, d, t): print(f"\r{stage} [{d}/{t}]{' '*20}", end="", flush=True)
        v = make_video(a.out, a.name, a.images, a.style or STYLE_DEFAULT, a.topic, a.resolution, 24, a.motion,
                       not a.no_subs, a.scene_seconds, progress=vp)
        print(f"\n영상 완료: {v['mp4']}  (장면 {v['scenes']}개, 프롬프트: {v['prompt_mode']})")


if __name__ == "__main__":
    main()

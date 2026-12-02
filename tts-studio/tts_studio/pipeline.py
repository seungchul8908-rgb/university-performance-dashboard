"""롱폼 합성 파이프라인: 청크별 합성 → 디스크 캐시(중단 후 이어하기) → 무음 삽입 → 이어붙이기 → 라우드니스 정규화 → SRT/챕터."""
from __future__ import annotations
import hashlib, json, os, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .engines import Ctx, Engine, Voice
from .script import Segment, parse_script, speakers_in

SR = 44100


@dataclass
class Options:
    gap_sentence: float = 0.25     # 문장(청크) 사이 무음
    gap_paragraph: float = 0.7     # 문단 사이
    gap_chapter: float = 1.8       # 챕터 앞
    gap_speaker: float = 0.4       # 화자 교체 시
    loudnorm: bool = True          # -16 LUFS (유튜브/팟캐스트 표준)
    bitrate: str = "192k"
    retries: int = 4
    workers: int | None = None


def _run(cmd: list[str]):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} 실패: {r.stderr[-600:]}")


def _duration(path: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def _silence(path: str, sec: float):
    _run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=mono",
          "-t", f"{sec:.3f}", "-c:a", "pcm_s16le", path])


def _to_wav(src_bytes: bytes, dst: str):
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(src_bytes); tmp = f.name
    try:
        # 앞뒤 무음 트림 + 통일 포맷(mono 44.1k PCM)으로 변환
        _run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-ar", str(SR), "-ac", "1",
              "-af", "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,"
                     "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse",
              "-c:a", "pcm_s16le", dst])
    finally:
        os.unlink(tmp)


def fmt_ts(t: float, vtt: bool = False) -> str:
    h, rem = divmod(t, 3600); m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", "." if vtt else ",")


def synthesize(script_text: str, engine: Engine, voices: dict[str, Voice], out_dir: str | Path,
               opts: Options | None = None, progress: Callable[[int, int, str], None] | None = None,
               name: str = "output") -> dict:
    opts = opts or Options()
    out_dir = Path(out_dir).resolve(); (out_dir / "cache").mkdir(parents=True, exist_ok=True)
    segs = parse_script(script_text)
    speech = [(i, s) for i, s in enumerate(segs) if s.kind == "speech"]
    if not speech:
        raise ValueError("대본에서 읽을 텍스트를 찾지 못했습니다")
    for sp in speakers_in(segs):
        if sp not in voices and "default" not in voices:
            raise ValueError(f"화자 '{sp}' 의 음성이 지정되지 않았습니다 (voices 에 '{sp}' 또는 'default' 필요)")
    vfor = lambda sp: voices.get(sp) or voices["default"]

    # ── 1) 청크별 합성 (병렬 + 캐시 + 재시도) ──
    done = 0
    total = len(speech)
    wav_of: dict[int, str] = {}

    def work(idx: int, pos: int, seg: Segment):
        voice = vfor(seg.speaker)
        key = hashlib.sha1(f"{engine.cache_key(voice)}|{seg.text}".encode()).hexdigest()[:20]
        wav = out_dir / "cache" / f"{key}.wav"
        if not wav.exists():
            ctx = Ctx(prev_text=speech[pos - 1][1].text if pos else "",
                      next_text=speech[pos + 1][1].text if pos + 1 < total else "")
            last = None
            for a in range(opts.retries):
                try:
                    _to_wav(engine.synth(seg.text, voice, ctx), str(wav)); break
                except Exception as e:  # noqa
                    last = e; time.sleep(min(30, 2 ** a * 1.5))
            else:
                raise RuntimeError(f"청크 {pos + 1}/{total} 합성 실패: {last}")
        return idx, str(wav)

    workers = opts.workers or engine.max_parallel
    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(work, i, p, s) for p, (i, s) in enumerate(speech)]
        for f in as_completed(futs):
            i, w = f.result(); wav_of[i] = w; done += 1
            if progress: progress(done, total, segs[i].text[:40])

    # ── 2) 타임라인 조립 ──
    sil_cache: dict[float, str] = {}
    def sil(sec: float) -> str:
        sec = round(sec, 2)
        if sec not in sil_cache:
            p = str(out_dir / "cache" / f"sil_{sec}.wav")
            if not os.path.exists(p): _silence(p, sec)
            sil_cache[sec] = p
        return sil_cache[sec]

    seq: list[str] = []; subs: list[tuple[float, float, str, str]] = []; timeline: list[dict] = []; chapters: list[tuple[float, str]] = []
    t = 0.0; prev_sp = None
    for i, s in enumerate(segs):
        if s.kind == "chapter":
            if t > 0: seq.append(sil(opts.gap_chapter)); t += opts.gap_chapter
            chapters.append((t, s.text)); prev_sp = None
        elif s.kind == "pause":
            seq.append(sil(s.seconds)); t += s.seconds
        else:
            if prev_sp and prev_sp != s.speaker:
                seq.append(sil(opts.gap_speaker)); t += opts.gap_speaker
            d = _duration(wav_of[i]); seq.append(wav_of[i])
            subs.append((t, t + d, s.speaker, s.text))
            timeline.append({"start": t, "end": t + d, "speaker": s.speaker, "text": s.text, "chapter": s.chapter, "para_end": s.para_end}); t += d
            gap = opts.gap_paragraph if s.para_end else opts.gap_sentence
            seq.append(sil(gap)); t += gap; prev_sp = s.speaker

    # ── 3) 이어붙이기 + 정규화 + 인코딩 ──
    listfile = out_dir / "concat.txt"
    listfile.write_text("".join(f"file '{p}'\n" for p in seq), encoding="utf-8")
    mp3 = out_dir / f"{name}.mp3"
    af = ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"] if opts.loudnorm else []
    meta = out_dir / "chapters.ffmeta"
    lines = [";FFMETADATA1"]
    for n, (st, title) in enumerate(chapters):
        en = chapters[n + 1][0] if n + 1 < len(chapters) else t
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(st*1000)}", f"END={int(en*1000)}", f"title={title}"]
    meta.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listfile)]
    if chapters: cmd += ["-i", str(meta), "-map_metadata", "1"]
    cmd += af + ["-ar", str(SR), "-c:a", "libmp3lame", "-b:a", opts.bitrate, str(mp3)]
    _run(cmd)

    # ── 4) 자막 (SRT / VTT) + 챕터 목록(유튜브 설명란용) ──
    srt = out_dir / f"{name}.srt"; vtt = out_dir / f"{name}.vtt"
    srt.write_text("\n".join(f"{n}\n{fmt_ts(a)} --> {fmt_ts(b)}\n{x}\n" for n, (a, b, _, x) in enumerate(subs, 1)), encoding="utf-8")
    vtt.write_text("WEBVTT\n\n" + "\n".join(f"{fmt_ts(a, True)} --> {fmt_ts(b, True)}\n{x}\n" for a, b, _, x in subs), encoding="utf-8")
    yt = out_dir / f"{name}.chapters.txt"
    def yts(x): h, r = divmod(int(x), 3600); m, s = divmod(r, 60); return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    yt.write_text("\n".join(f"{yts(a)} {c}" for a, c in ([(0, "시작")] if chapters and chapters[0][0] > 5 else []) + chapters) + "\n", encoding="utf-8")

    (out_dir / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    result = {"mp3": str(mp3), "srt": str(srt), "vtt": str(vtt), "chapters": str(yt),
              "duration_sec": _duration(str(mp3)), "chunks": total}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result

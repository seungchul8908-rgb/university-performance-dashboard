"""TTS 엔진 어댑터. 모든 엔진은 synth(text, voice, ctx) -> mp3 bytes 를 구현한다."""
from __future__ import annotations
import asyncio, math, os, struct, subprocess, tempfile, time
from dataclasses import dataclass, field


@dataclass
class Voice:
    id: str
    rate: str = "+0%"       # edge: "+10%" / elevenlabs: speed 계산에 사용
    pitch: str = "+0Hz"
    stability: float = 0.5  # elevenlabs
    similarity: float = 0.75
    style: float = 0.0


@dataclass
class Ctx:
    prev_text: str = ""
    next_text: str = ""


class Engine:
    name = "base"
    max_parallel = 4
    def synth(self, text: str, voice: Voice, ctx: Ctx) -> bytes: raise NotImplementedError
    def cache_key(self, voice: Voice) -> str: return f"{self.name}:{voice}"


class EdgeEngine(Engine):
    """Microsoft Edge 신경망 음성 (무료, API 키 불필요). 한국어: ko-KR-SunHiNeural, InJoonNeural, HyunsuMultilingualNeural"""
    name = "edge"
    max_parallel = 3

    def synth(self, text, voice, ctx):
        import edge_tts
        async def run():
            c = edge_tts.Communicate(text, voice.id, rate=voice.rate, pitch=voice.pitch)
            buf = bytearray()
            async for ch in c.stream():
                if ch["type"] == "audio":
                    buf += ch["data"]
            return bytes(buf)
        data = asyncio.run(run())
        if not data:
            raise RuntimeError("edge-tts 가 빈 오디오를 반환했습니다")
        return data


class ElevenLabsEngine(Engine):
    """ElevenLabs API. 환경변수 ELEVENLABS_API_KEY 필요. 앞뒤 문맥(previous_text/next_text)을 전달해 억양 연속성을 높인다."""
    name = "elevenlabs"
    max_parallel = 2
    URL = "https://api.elevenlabs.io/v1/text-to-speech/{id}"

    def __init__(self, model: str = "eleven_multilingual_v2"):
        self.key = os.environ.get("ELEVENLABS_API_KEY")
        if not self.key:
            raise RuntimeError("ELEVENLABS_API_KEY 환경변수가 필요합니다")
        self.model = model

    def cache_key(self, voice): return f"{self.name}:{self.model}:{voice}"

    def synth(self, text, voice, ctx):
        import requests
        speed = 1.0
        if voice.rate.endswith("%"):
            speed = min(1.2, max(0.7, 1 + float(voice.rate[:-1]) / 100))
        body = {
            "text": text, "model_id": self.model,
            "voice_settings": {"stability": voice.stability, "similarity_boost": voice.similarity,
                               "style": voice.style, "use_speaker_boost": True, "speed": speed},
        }
        if ctx.prev_text: body["previous_text"] = ctx.prev_text[-300:]
        if ctx.next_text: body["next_text"] = ctx.next_text[:300]
        r = requests.post(self.URL.format(id=voice.id), json=body, timeout=120,
                          params={"output_format": "mp3_44100_128"},
                          headers={"xi-api-key": self.key})
        if r.status_code == 429:
            raise RuntimeError("rate limited (429)")
        r.raise_for_status()
        return r.content


class DummyEngine(Engine):
    """오프라인 테스트용: 글자 수에 비례한 길이의 톤을 생성 (ffmpeg 필요)."""
    name = "dummy"
    max_parallel = 4

    def synth(self, text, voice, ctx):
        dur = max(0.6, len(text) / 5.5)
        freq = 180 + (sum(map(ord, voice.id)) % 200)
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "o.mp3")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"sine=frequency={freq}:duration={dur:.2f}:sample_rate=44100",
                            "-af", "volume=0.3", "-ac", "1", "-b:a", "128k", out], check=True)
            return open(out, "rb").read()


def make_engine(name: str, **kw) -> Engine:
    name = name.lower()
    if name == "edge": return EdgeEngine()
    if name in ("elevenlabs", "11labs"): return ElevenLabsEngine(**kw)
    if name == "dummy": return DummyEngine()
    raise ValueError(f"알 수 없는 엔진: {name} (edge | elevenlabs | dummy)")

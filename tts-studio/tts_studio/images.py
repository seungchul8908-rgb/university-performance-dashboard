"""장면별 16:9 이미지 생성. 공급자: card(무료·오프라인) / pollinations(무료·키없음) / openai(유료)."""
from __future__ import annotations
import base64, hashlib, io, json, os, platform, textwrap, time
from pathlib import Path

W, H = 1920, 1080
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\malgunbd.ttf", r"C:\Windows\Fonts\malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/Library/Fonts/AppleGothic.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
PALETTES = [((20, 30, 60), (60, 90, 160)), ((40, 20, 50), (150, 70, 120)), ((15, 50, 50), (50, 140, 130)),
            ((50, 35, 20), (170, 120, 60)), ((25, 25, 35), (90, 90, 130)), ((20, 40, 30), (80, 150, 90))]


def _font(size: int):
    from PIL import ImageFont
    for f in FONT_CANDIDATES:
        if os.path.exists(f):
            try: return ImageFont.truetype(f, size)
            except Exception: pass
    return ImageFont.load_default()


def _fit(img, w=W, h=H):
    from PIL import Image
    r = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    l, t = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((l, t, l + w, t + h)).convert("RGB")


def make_card(scene, path: Path, title_hint: str = ""):
    """그라디언트 배경 + 챕터 제목 + 핵심 문장. API 없이 항상 동작."""
    from PIL import Image, ImageDraw
    a, b = PALETTES[hash(scene.chapter or "x") % len(PALETTES)]
    img = Image.new("RGB", (W, H), a)
    px = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        px.line([(0, y), (W, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    d = ImageDraw.Draw(img)
    d.rectangle([120, 330, 132, 760], fill=(255, 255, 255))
    title = scene.chapter or title_hint
    if title:
        d.text((170, 330), title, font=_font(84), fill=(255, 255, 255))
    key = scene.lines[0]["text"] if scene.lines else ""
    key = textwrap.fill(key[:70] + ("…" if len(key) > 70 else ""), width=26)
    d.multiline_text((170, 470), key, font=_font(52), fill=(225, 232, 245), spacing=18)
    d.text((W - 260, H - 90), f"{scene.index + 1:03d}", font=_font(40), fill=(200, 210, 230))
    img.save(path, quality=92)


def _save(raw: bytes, path: Path):
    from PIL import Image
    _fit(Image.open(io.BytesIO(raw))).save(path, quality=92)


def make_pollinations(prompt: str, path: Path):
    import requests, urllib.parse
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:900])
    r = requests.get(url, params={"width": W, "height": H, "nologo": "true", "seed": abs(hash(prompt)) % 10**6}, timeout=180)
    r.raise_for_status(); _save(r.content, path)


def make_openai(prompt: str, path: Path, model: str = "gpt-image-1"):
    import requests
    key = os.environ.get("OPENAI_API_KEY")
    if not key: raise RuntimeError("OPENAI_API_KEY 환경변수가 필요합니다")
    r = requests.post("https://api.openai.com/v1/images/generations", timeout=240,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "prompt": prompt, "size": "1536x1024", "n": 1})
    r.raise_for_status()
    d = r.json()["data"][0]
    raw = base64.b64decode(d["b64_json"]) if d.get("b64_json") else requests.get(d["url"], timeout=120).content
    _save(raw, path)


def make_image(provider: str, scene, out_dir: Path, retries: int = 3) -> str:
    out_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{provider}|{scene.prompt}|{scene.chapter}|{scene.text[:60]}".encode()).hexdigest()[:16]
    path = out_dir / f"{scene.index:03d}_{key}.jpg"
    if path.exists():
        return str(path)
    last = None
    for a in range(retries):
        try:
            if provider == "card": make_card(scene, path)
            elif provider == "pollinations": make_pollinations(scene.prompt, path)
            elif provider == "openai": make_openai(scene.prompt, path)
            else: raise ValueError(f"알 수 없는 이미지 공급자: {provider}")
            return str(path)
        except Exception as e:  # noqa
            last = e; time.sleep(2 ** a * 2)
    # 이미지 생성이 끝내 실패해도 영상 제작이 멈추지 않도록 카드로 대체
    make_card(scene, path)
    print(f"\n[경고] 장면 {scene.index + 1} 이미지 생성 실패({last}) → 카드 이미지로 대체")
    return str(path)

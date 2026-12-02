"""간단한 웹 UI: 대본 붙여넣기 → 화자별 음성 지정 → 변환 → 다운로드."""
from __future__ import annotations
import threading, uuid
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from .engines import Voice, make_engine
from .pipeline import Options, synthesize
from .script import estimate_minutes, parse_script, speakers_in

app = Flask(__name__)
JOBS: dict[str, dict] = {}
ROOT = Path("web_out")

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>TTS Studio</title>
<style>body{font:15px system-ui;max-width:860px;margin:24px auto;padding:0 16px}textarea{width:100%;height:320px;font:14px monospace}
input,select,button{padding:6px;margin:3px 0}button{padding:10px 18px;font-weight:600}.row{display:flex;gap:8px;align-items:center}
#bar{height:10px;background:#ddd;border-radius:5px;overflow:hidden}#bar i{display:block;height:100%;width:0;background:#4a7}</style>
<h2>TTS Studio — 대본 → 롱폼 음성</h2>
<p><small>문법: <code># 챕터</code> · <code>[화자] 대사</code> · <code>(쉼 1.5)</code> · 빈 줄=문단</small></p>
<textarea id=t autofocus placeholder="# 1장&#10;[진행자] 안녕하세요..."></textarea>
<div class=row>엔진 <select id=e><option>edge<option>elevenlabs<option>dummy</select>
<button onclick=an()>대본 분석</button><span id=info></span></div>
<div class=row><label><input type=checkbox id=vid checked> 영상(mp4)도 만들기</label>
이미지 <select id=im><option value=card>카드(무료·오프라인)<option value=pollinations>AI 무료(Pollinations)<option value=openai>AI 유료(OpenAI 키 필요)</select>
화질 <select id=rs><option>720p<option>1080p<option>480p</select></div>
<div class=row>스타일 <input id=sty size=60 value="clean modern editorial illustration, soft cinematic lighting"></div>
<div id=v></div><br><button onclick=go()>음성 만들기</button>
<p><div id=bar><i></i></div><div id=st></div><div id=dl></div>
<script>
const $=i=>document.getElementById(i);let sp=[];
async function an(){const r=await(await fetch('/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:$('t').value})})).json();
sp=r.speakers;$('info').textContent=`청크 ${r.chunks}개 · 예상 ${r.minutes.toFixed(1)}분`;
$('v').innerHTML=sp.map(s=>`<div class=row><b style="width:90px">${s}</b>voice id <input data-s="${s}" value="ko-KR-SunHiNeural" size=34> 속도 <input data-r="${s}" value="+0%" size=5></div>`).join('')}
async function go(){await an();const voices={};document.querySelectorAll('[data-s]').forEach(i=>{voices[i.dataset.s]={id:i.value,rate:document.querySelector(`[data-r="${i.dataset.s}"]`).value}});
const j=await(await fetch('/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:$('t').value,engine:$('e').value,voices,video:$('vid').checked,images:$('im').value,res:$('rs').value,style:$('sty').value})})).json();
if(j.error){$('st').textContent=j.error;return}poll(j.id)}
async function poll(id){const j=await(await fetch('/status/'+id)).json();$('bar').firstChild.style.width=(100*j.done/Math.max(1,j.total))+'%';
$('st').textContent=(j.stage||'')+' '+j.state+` ${j.done}/${j.total}`+(j.error?' '+j.error:'');
if(j.state=='done'){$('dl').innerHTML=['mp4','mp3','srt','vtt','chapters.txt'].map(x=>`<a href="/files/${id}/output.${x}">${x}</a>`).join(' · ')}
else if(j.state!='error')setTimeout(()=>poll(id),1500)}
</script>"""


@app.get("/")
def index(): return PAGE


@app.post("/analyze")
def analyze():
    segs = parse_script(request.json.get("text", ""))
    return jsonify(speakers=speakers_in(segs) or ["default"], chunks=sum(s.kind == "speech" for s in segs),
                   minutes=estimate_minutes(segs))


@app.post("/start")
def start():
    d = request.json
    jid = uuid.uuid4().hex[:10]
    job = JOBS[jid] = {"state": "running", "done": 0, "total": 1, "error": ""}
    try:
        eng = make_engine(d["engine"])
        voices = {k: Voice(**v) for k, v in d["voices"].items()}
        voices.setdefault("default", next(iter(voices.values())))
    except Exception as e:
        return jsonify(error=str(e))

    def run():
        try:
            def prog(done, total, _): job.update(stage="음성", done=done, total=total)
            synthesize(d["text"], eng, voices, ROOT / jid, Options(), prog)
            if d.get("video"):
                from .video import make_video
                def vprog(stage, done, total): job.update(stage=stage, done=done, total=total)
                make_video(ROOT / jid, "output", d.get("images", "card"), d.get("style") or "clean modern illustration",
                           "", d.get("res", "720p"), 24, "zoom", True, 25.0, progress=vprog)
            job["state"] = "done"
        except Exception as e:
            job.update(state="error", error=str(e))
    threading.Thread(target=run, daemon=True).start()
    return jsonify(id=jid)


@app.get("/status/<jid>")
def status(jid): return jsonify(JOBS.get(jid, {"state": "error", "error": "unknown job", "done": 0, "total": 1}))


@app.get("/files/<jid>/<path:f>")
def files(jid, f): return send_from_directory((ROOT / jid).resolve(), f, as_attachment=True)

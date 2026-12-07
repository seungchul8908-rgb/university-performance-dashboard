"""[그림 1.4-2] 중장기 발전계획 성과평가 추진체계 (초안). 아래 TEXT 사전의 문구만 고쳐서 다시 실행하면 SVG가 갱신됩니다.
   python make_fig_1_4_2.py  ->  fig_1_4_2.svg"""
FONT = "Pretendard, 'Malgun Gothic', 'Noto Sans CJK KR', 'Nanum Gothic', 'WenQuanYi Zen Hei', sans-serif"
NAVY, TEAL, TEAL_L, AMBER, INK, GRAY = "#1F3A5F", "#2A7F8E", "#EAF3F5", "#E9A23B", "#1B2733", "#5B6B7A"

TEXT = {
    "tab1": "의사결정", "tab2": "총괄·평가", "tab3": "실행", "tab4": "추진 절차",
    "b_committee": ("대학발전계획위원회", "발전계획 심의·의결"),
    "b_president": ("총장", "성과관리 최종 책임"),
    "b_eval": ("성과평가위원회", "성과평가 심의·확정"),
    "b_office": ("기획처", "성과평가 총괄·간사"),
    "l_v1": "평가결과 보고 / 심의·의결", "l_v2": "추진현황 보고 / 지시·승인",
    "l_h": "평가 요청 / 결과 제출",
    "container": "성과지표 책임 단위",
    "units": [("단과대학·학과", "교육·연구 지표 실적"), ("행정·지원부서", "행정·재정 지표 실적"), ("부설·연구기관", "산학·연구 지표 실적")],
    "l_down": "목표·지표 배정", "l_up": "실적 입력·제출",
    "steps": [("① 계획 수립", "발전계획·성과지표 확정"), ("② 실적 점검", "연 단위 실적 입력·검증"),
              ("③ 성과 평가", "평가위원회 심의·평가"), ("④ 환류·개선", "결과 보고·차기 계획 반영")],
}

o = []
def add(s): o.append(s)
def box(x, y, w, h, fill, title, sub, tc="#fff", sc="#E3EEF3", stroke="none", ts=36, ss=22):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>')
    add(f'<text x="{x+w/2}" y="{y+h/2-6}" text-anchor="middle" font-size="{ts}" font-weight="700" fill="{tc}">{title}</text>')
    add(f'<text x="{x+w/2}" y="{y+h/2+32}" text-anchor="middle" font-size="{ss}" fill="{sc}">{sub}</text>')
def arrow(x1, y1, x2, y2, both=True, col=GRAY):
    ms = ' marker-start="url(#a)"' if both else ''
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="3.5" marker-end="url(#a)"{ms}/>')
def tab(y, h, txt, fill):
    add(f'<rect x="40" y="{y}" width="150" height="{h}" rx="12" fill="{fill}"/>')
    add(f'<text x="115" y="{y+h/2+9}" text-anchor="middle" font-size="26" font-weight="700" fill="#fff">{txt}</text>')
def label(x, y, txt, anchor="middle", size=21, col=GRAY, halo="#fff"):
    add(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{col}" stroke="{halo}" stroke-width="12" stroke-linejoin="round" paint-order="stroke">{txt}</text>')

add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000" width="1600" height="1000" font-family="{FONT}">')
add(f'<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{GRAY}"/></marker></defs>')
add('<rect width="1600" height="1000" fill="#fff"/>')
# 좌측 단계 탭 + 가로 구분선
tab(50, 150, TEXT["tab1"], NAVY); tab(300, 150, TEXT["tab2"], TEAL); tab(560, 200, TEXT["tab3"], "#6FA9B5"); tab(830, 130, TEXT["tab4"], AMBER)
for y in (250, 505, 790):
    add(f'<line x1="40" y1="{y}" x2="1560" y2="{y}" stroke="#D5DEE5" stroke-width="2" stroke-dasharray="6 8"/>')
# 1단: 의사결정
box(360, 50, 400, 150, NAVY, *TEXT["b_committee"]); box(990, 50, 400, 150, NAVY, *TEXT["b_president"])
arrow(760, 125, 990, 125); label(875, 108, "심의·보고")
# 2단: 총괄·평가
box(360, 300, 400, 150, TEAL, *TEXT["b_eval"]); box(990, 300, 400, 150, TEAL, *TEXT["b_office"])
arrow(760, 375, 990, 375); label(875, 350, TEXT["l_h"], size=19)
# 1단↔2단
arrow(560, 200, 560, 300); label(580, 258, TEXT["l_v1"], "start"); arrow(1190, 200, 1190, 300); label(1210, 258, TEXT["l_v2"], "start")
# 3단: 실행 컨테이너
add(f'<rect x="230" y="560" width="1290" height="200" rx="20" fill="{TEAL_L}" stroke="{TEAL}" stroke-width="2.5" stroke-dasharray="10 7"/>')
label(260, 592, TEXT["container"], "start", 21, TEAL, halo=TEAL_L)
for i, (t, s) in enumerate(TEXT["units"]):
    box(260 + i * 435, 612, 360, 120, "#fff", t, s, tc=INK, sc=GRAY, stroke=TEAL, ts=32, ss=21)
arrow(1130, 450, 1130, 560, both=False); label(1115, 512, TEXT["l_down"], "end")
arrow(1250, 560, 1250, 450, both=False); label(1265, 512, TEXT["l_up"], "start")
# 추진 절차 (셰브론)
for i, (t, s) in enumerate(TEXT["steps"]):
    x = 230 + i * 325
    add(f'<path d="M{x},830 L{x+285},830 L{x+325},895 L{x+285},960 L{x},960 L{x+40},895 z" fill="{["#FBE3B8","#F7D08E","#F2BD64",AMBER][i]}"/>')
    add(f'<text x="{x+170}" y="885" text-anchor="middle" font-size="30" font-weight="700" fill="{INK}">{t}</text>')
    add(f'<text x="{x+170}" y="923" text-anchor="middle" font-size="19" fill="{INK}">{s}</text>')
add('</svg>')
open("fig_1_4_2.svg", "w", encoding="utf-8").write("\n".join(o))
print("saved fig_1_4_2.svg")

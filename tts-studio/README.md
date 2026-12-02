# TTS Studio — 대본 → 1시간 롱폼 음성

대본 파일 하나로 mp3 + 자막(SRT/VTT) + 유튜브 챕터 목록을 만듭니다.

## 설치 (ffmpeg 필요)
```bash
pip install -r requirements.txt
```

## 사용
```bash
python -m tts_studio check script.txt                              # 길이/화자 분석
python -m tts_studio run script.txt -e edge --voices voices.json -o out   # 무료 (Edge 신경망 음성)
ELEVENLABS_API_KEY=... python -m tts_studio run script.txt -e elevenlabs --voices voices.json
python -m tts_studio serve                                         # 웹 UI http://localhost:7860
```

## 대본 문법
`# 챕터` · `[화자] 대사` 또는 `화자: 대사` · `(쉼 1.5)` · 빈 줄=문단 구분

## 엔진
| 엔진 | 품질 | 비용 | 비고 |
|---|---|---|---|
| edge | 좋음(자연스러운 낭독체) | 무료 | 키 불필요, 한국어 SunHi/InJoon/Hyunsu |
| elevenlabs | 최상 | 유료 | 앞뒤 문맥 전달로 억양 연속성 확보, voice_id는 대시보드에서 복사 |
| dummy | - | - | 오프라인 파이프라인 테스트용 톤 |

## 롱폼 안정성
문장 단위 병렬 합성 · 청크별 디스크 캐시(중단 후 같은 명령 재실행 시 이어하기) · 지수 백오프 재시도 · 앞뒤 무음 트림 · -16 LUFS 정규화 · MP3 챕터 메타데이터.

## 바로가기 (더블클릭 실행)
- Windows: `TTS-Studio.bat` 더블클릭 → 우클릭 > 보내기 > 바탕 화면에 바로 가기 만들기
- macOS: `TTS-Studio.command` 더블클릭 (처음 한 번은 우클릭 > 열기)
- 바탕화면 바로가기: `Install-Shortcut.bat`(Windows) / `Install-Shortcut.command`(macOS) 를 한 번 실행
- 처음 실행 시 필요한 라이브러리를 자동 설치하고, 브라우저가 `http://localhost:7860` 으로 열립니다.

## 영상(슬라이드 + 자막) 자동 제작
```bash
python -m tts_studio run script.txt -e edge --voices voices.json -o out --video --images card --resolution 720p
```
- 음성 길이에 맞춰 장면(기본 약 25초)으로 나누고, 장면마다 16:9 이미지를 만들어 천천히 줌인/아웃하는 슬라이드 영상을 만듭니다. 자막은 영상에 입혀집니다.
- `--images card`: 무료·오프라인(챕터 제목 + 핵심 문장 카드). `pollinations`: 무료 AI 이미지(키 불필요, 느리고 품질 편차). `openai`: `OPENAI_API_KEY` 필요(유료, 고품질).
- `ANTHROPIC_API_KEY` 가 있으면 Claude 가 장면별 영어 이미지 프롬프트를 만들어 이미지가 내용과 더 잘 맞습니다. 없으면 규칙 기반.
- 결과: `out/output.mp4`, `scenes.json`(장면별 프롬프트 — 고쳐서 이미지를 다시 만들 수 있음), `images/`(캐시, 재실행 시 이어하기).

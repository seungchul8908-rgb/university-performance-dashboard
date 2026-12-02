#!/bin/bash
# macOS: 더블클릭 실행 / Linux: ./TTS-Studio.command
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3가 필요합니다 (https://www.python.org)"; read -p "엔터로 종료"; exit 1; }
command -v ffmpeg >/dev/null || { echo "ffmpeg가 필요합니다: brew install ffmpeg"; read -p "엔터로 종료"; exit 1; }
python3 -c "import flask, edge_tts, requests" 2>/dev/null || { echo "처음 실행: 라이브러리 설치 중..."; python3 -m pip install -r requirements.txt; }
python3 -m pip install -q -U "edge-tts>=7.4.2" >/dev/null 2>&1
(sleep 3; (open http://localhost:7860 || xdg-open http://localhost:7860) 2>/dev/null) &
echo "TTS Studio 실행 중 (종료: Ctrl+C)"
python3 -m tts_studio serve

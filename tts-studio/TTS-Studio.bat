@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo Python이 설치되어 있지 않습니다. https://www.python.org 에서 설치 후 다시 실행하세요. & pause & exit /b 1)
where ffmpeg >nul 2>nul || (echo ffmpeg가 없습니다. 명령 프롬프트에서 "winget install ffmpeg" 실행 후 다시 열어 주세요. & pause & exit /b 1)
python -c "import flask, edge_tts, requests" >nul 2>nul || (echo 처음 실행: 라이브러리 설치 중... & python -m pip install -r requirements.txt)
python -m pip install -q -U "edge-tts>=7.4.2" >nul 2>nul
echo TTS Studio 시작 중... 이 창을 닫으면 종료됩니다.
start "" cmd /c "timeout /t 3 >nul & (start msedge --app=http://localhost:7860 || start http://localhost:7860)"
python -m tts_studio serve
pause

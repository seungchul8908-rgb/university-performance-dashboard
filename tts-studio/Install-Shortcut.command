#!/bin/bash
# 바탕화면에 "TTS Studio.command" 바로가기를 만든다 (macOS / Linux)
cd "$(dirname "$0")"
chmod +x TTS-Studio.command
ln -sf "$PWD/TTS-Studio.command" "$HOME/Desktop/TTS Studio.command"
echo "바탕화면에 'TTS Studio' 바로가기를 만들었습니다."
read -p "엔터로 종료"

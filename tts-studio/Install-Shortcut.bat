@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut($d+'\TTS Studio.lnk'); $s.TargetPath='%~dp0TTS-Studio.bat'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Description='대본 입력 → 롱폼 음성 만들기'; $s.Save()"
echo.
echo 바탕화면에 "TTS Studio" 바로가기를 만들었습니다. 이제 그걸 더블클릭하세요.
pause

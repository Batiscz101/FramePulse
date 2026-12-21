@echo off
setlocal

echo === Aktualizace FramePulseAgent.exe ===
taskkill /F /IM FramePulseAgent.exe >nul 2>&1
call "E:\Kodovani\f\pc-agent\build_exe.bat"
start "" "E:\Kodovani\f\pc-agent\dist\FramePulseAgent.exe"

echo.
echo HOTOVO! Novy FramePulseAgent.exe uz bezi v liste.
pause
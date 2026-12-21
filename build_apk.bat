@echo off
setlocal

cd /d "%~dp0m"

set "DEFAULT_VERSION=0.0.0"
for /f "delims=" %%i in ('node -p "require('./app.json').expo.version"') do set "DEFAULT_VERSION=%%i"

set "VERSION="
set /p "VERSION=Zadej verzi APK [%DEFAULT_VERSION%]: "
if not defined VERSION set "VERSION=%DEFAULT_VERSION%"
set "VERSION=%VERSION:v=%"
set "VERSION=%VERSION:V=%"

echo [1/2] Kontrola TypeScriptu...
call npx.cmd tsc --noEmit
if errorlevel 1 (
  echo CHYBA: TypeScript nasel chyby, build se rusi.
  pause
  exit /b 1
)

echo [2/2] Sestavovani FramePulse-v%VERSION%.apk pres EAS Build...
call npx.cmd --yes eas-cli build -p android --profile preview --non-interactive --wait
if errorlevel 1 (
  echo CHYBA: Build APK selhal.
  pause
  exit /b 1
)

echo.
echo HOTOVO: Stahni APK z odkazu nebo QR kodu vyse a prejmenuj na FramePulse-v%VERSION%.apk
pause
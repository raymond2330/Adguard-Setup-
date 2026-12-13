@echo off
setlocal
rem Re-launch this script as Administrator if it is not already elevated.
net session >nul 2>&1
if errorlevel 1 (
  echo Requesting administrator rights...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
set "AGH_DIR=%~dp0..\AdGuardHome"
pushd "%AGH_DIR%"
echo Restarting AdGuard Home...
"%AGH_DIR%\AdGuardHome.exe" -s restart
popd
echo.
sc query AdGuardHome | findstr /i "STATE"
echo.
pause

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
echo Stopping and removing the AdGuard Home Windows service (settings are kept)...
"%AGH_DIR%\AdGuardHome.exe" -s uninstall
popd
echo.
sc query AdGuardHome | findstr /i "STATE"
echo.
pause

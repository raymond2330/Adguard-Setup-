@echo off
rem No admin rights needed. Shows service state, listening ports and a test lookup.
echo === Windows service ===
sc query AdGuardHome | findstr /i "STATE SERVICE_NAME"
echo.
echo === Listening on DNS port 53 / web port 80 ===
netstat -ano | findstr /r /c:":53 " /c:":80 " | findstr /i "LISTENING UDP"
echo.
echo === Test lookup through AdGuard Home (doubleclick.net should be 0.0.0.0) ===
nslookup doubleclick.net 127.0.0.1
echo.
echo Admin panel: http://127.0.0.1/
pause

@echo off
setlocal
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_windows.ps1" %*
set "result=%errorlevel%"
if not "%~1"=="" goto done
powershell -NoProfile -Command "if ([Console]::IsInputRedirected) { exit 1 }"
if not errorlevel 1 pause
:done
exit /b %result%

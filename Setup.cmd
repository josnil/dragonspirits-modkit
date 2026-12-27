@echo off
setlocal
pushd "%~dp0" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "ModKit\setup.ps1" -Install
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" pause
exit /b %rc%

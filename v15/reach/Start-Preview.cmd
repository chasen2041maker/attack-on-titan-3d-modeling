@echo off
setlocal
set "AOT_V15_MATERIAL_PREVIEW=1"
call "%~dp0Start-Detail.cmd"
exit /b %errorlevel%

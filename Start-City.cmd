@echo off
setlocal
cd /d "%~dp0"
set "PROJECT=%~dp0models\shiganshina-walk-v11.blend"
set "TOOLS=%~dp0scripts\visit.py"
if not exist "%PROJECT%" goto missing
for %%I in ("%PROJECT%") do if %%~zI LSS 1000000 goto missing
if not exist "%TOOLS%" goto missing
set "APP="
if exist "%ProgramFiles%\Blender Foundation\Blender 4.5\blender-launcher.exe" set "APP=%ProgramFiles%\Blender Foundation\Blender 4.5\blender-launcher.exe"
if not defined APP for %%I in (blender.exe) do set "APP=%%~$PATH:I"
if not defined APP for /d %%I in ("%ProgramFiles%\Blender Foundation\Blender *") do if exist "%%~I\blender-launcher.exe" set "APP=%%~I\blender-launcher.exe"
if not defined APP goto choose
:launch
start "" "%APP%" "%PROJECT%" -P "%TOOLS%"
exit /b 0
:choose
echo Drag blender.exe into this window, then press Enter.
set /p "APP=Blender: "
set "APP=%APP:"=%"
if not exist "%APP%" exit /b 1
for %%I in ("%APP%") do if /i not "%%~nxI"=="blender.exe" exit /b 1
goto launch
:missing
echo Missing project files. Extract the full release ZIP or run git lfs pull.
pause
exit /b 1

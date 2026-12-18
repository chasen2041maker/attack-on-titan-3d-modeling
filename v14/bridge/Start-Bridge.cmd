@echo off
setlocal
set "ROOT=%~dp0"
set "MODE=optimized"
if /i "%~1"=="original" set "MODE=original"
if defined BLENDER_EXE goto launch
for %%B in ("%ROOT%..\..\..\work\blender-4.5.17-windows-x64\blender.exe" "%ROOT%blender-4.5.17-windows-x64\blender.exe" "%ROOT%..\blender-4.5.17-windows-x64\blender.exe" "%ProgramFiles%\Blender Foundation\Blender 4.5\blender.exe") do (
    if exist "%%~fB" (
        set "BLENDER_EXE=%%~fB"
        goto launch
    )
)
for %%B in (blender.exe) do set "BLENDER_EXE=%%~$PATH:B"
:launch
if not exist "%BLENDER_EXE%" goto missing
if not exist "%ROOT%sample\shiganshina-m4.blend" goto incomplete
if not exist "%ROOT%sample\walk\controls.py" goto incomplete
if not exist "%ROOT%sample\navigation.json" goto incomplete
"%BLENDER_EXE%" --factory-startup --disable-autoexec "%ROOT%sample\shiganshina-m4.blend" --python-exit-code 2 -P "%ROOT%start.py" -- "%MODE%"
if not errorlevel 1 exit /b 0
echo Launch failed. See the Blender log above.
goto failed
:missing
echo Blender 4.5.17 LTS required. Set BLENDER_EXE to the full path of blender.exe.
goto failed
:incomplete
echo Extract the entire bridge package first.
:failed
pause
exit /b 1

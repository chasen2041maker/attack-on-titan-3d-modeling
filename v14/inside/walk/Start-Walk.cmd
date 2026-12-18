@echo off
setlocal
set "ROOT=%~dp0"
if defined BLENDER_EXE goto launch
for %%B in ("%ROOT%..\..\work\blender-4.5.17-windows-x64\blender.exe" "%ROOT%blender-4.5.17-windows-x64\blender.exe" "%ROOT%..\blender-4.5.17-windows-x64\blender.exe" "%ProgramFiles%\Blender Foundation\Blender 4.5\blender.exe") do (
  if exist "%%~fB" (
    set "BLENDER_EXE=%%~fB"
    goto launch
  )
)
for %%B in (blender.exe) do set "BLENDER_EXE=%%~$PATH:B"
:launch
if not exist "%BLENDER_EXE%" goto missing
if /i "%~1"=="detail" goto detail
if not exist "%ROOT%shiganshina-walk.blend" goto incomplete
if not exist "%ROOT%walk\inside.json" goto incomplete
if not exist "%ROOT%walk\start.py" goto incomplete
"%BLENDER_EXE%" --factory-startup --disable-autoexec "%ROOT%shiganshina-walk.blend" --python-exit-code 2 -P "%ROOT%walk\start.py"
goto result
:detail
if not exist "%ROOT%shiganshina-inside.blend" goto incomplete
if not exist "%ROOT%walk\detail.py" goto incomplete
"%BLENDER_EXE%" --factory-startup --disable-autoexec "%ROOT%shiganshina-inside.blend" --python-exit-code 2 -P "%ROOT%walk\detail.py"
:result
if not errorlevel 1 exit /b 0
echo Blender startup failed. Check the console log above.
goto failed
:missing
echo Blender 4.5.17 LTS required. Set BLENDER_EXE to its full path or add Blender to PATH.
goto failed
:incomplete
echo Missing model or navigation data. Extract the complete archive first.
:failed
pause
exit /b 1

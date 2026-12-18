@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ROOT=%~dp0"
set "MODEL=%ROOT%models\attack-on-titan-world-v12.blend"
set "TOOLS=%ROOT%scripts\visit.py"
if not exist "%MODEL%" goto missing
for %%I in ("%MODEL%") do if %%~zI LSS 10000000 goto missing
if not exist "%TOOLS%" goto missing
if not exist "%ROOT%scripts\stream.py" goto missing
set "APP="
if /I "%~nx1"=="blender.exe" if exist "%~f1" set "APP=%~f1"
if not defined APP if exist "%ProgramFiles%\Blender Foundation\Blender 4.5\blender-launcher.exe" set "APP=%ProgramFiles%\Blender Foundation\Blender 4.5\blender-launcher.exe"
if not defined APP if exist "%ROOT%Blender\blender-launcher.exe" set "APP=%ROOT%Blender\blender-launcher.exe"
if not defined APP for %%I in (blender.exe) do set "APP=%%~$PATH:I"
if not defined APP for /d %%I in ("%ProgramFiles%\Blender Foundation\Blender *") do if exist "%%~fI\blender-launcher.exe" set "APP=%%~fI\blender-launcher.exe"
if not defined APP if exist "%ROOT%..\..\work\blender-4.5.17-windows-x64\blender-launcher.exe" set "APP=%ROOT%..\..\work\blender-4.5.17-windows-x64\blender-launcher.exe"
if not defined APP goto choose
start "" "%APP%" --disable-autoexec --window-maximized "%MODEL%" -P "%TOOLS%" -- --overview
if errorlevel 1 goto choose
exit /b 0
:choose
echo Install Blender 4.5 LTS, or drag blender.exe onto this launcher.
pause
exit /b 1
:missing
echo Extract the full v12 release ZIP before launching. For Git checkouts, run git lfs pull.
pause
exit /b 1

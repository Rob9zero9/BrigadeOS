@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem 0.3.22: put a BrigadeOS shortcut with the toque icon on the Desktop.
rem Double-click this file once. If you move the BrigadeOS folder, run it again.

if not exist "%~dp0run_brigadeos.bat" (
  echo.
  echo Could not find run_brigadeos.bat next to this file.
  echo Keep this file inside the unzipped BrigadeOS folder, then try again.
  echo.
  pause
  exit /b 1
)
if not exist "%~dp0brigadeos\assets\icon\brigadeos.ico" (
  echo.
  echo Could not find the BrigadeOS icon in brigadeos\assets\icon.
  echo Unzip the whole BrigadeOS folder again, then try again.
  echo.
  pause
  exit /b 1
)

rem The paths go to PowerShell through these names, so spaces in folder names are fine.
set "BOS_DIR=%~dp0"
set "BOS_TARGET=%~dp0run_brigadeos.bat"
set "BOS_ICON=%~dp0brigadeos\assets\icon\brigadeos.ico"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$desk = [Environment]::GetFolderPath('Desktop'); $lnk = Join-Path $desk 'BrigadeOS.lnk'; $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk); $s.TargetPath = $env:BOS_TARGET; $s.WorkingDirectory = $env:BOS_DIR; $s.IconLocation = $env:BOS_ICON + ',0'; $s.Description = 'BrigadeOS'; $s.Save()"

if errorlevel 1 (
  echo.
  echo The shortcut could not be made.
  echo You can still start BrigadeOS with run_brigadeos.bat in this folder.
  echo.
  pause
  exit /b 1
)

echo.
echo Done. A BrigadeOS shortcut with the toque icon is now on your Desktop.
echo Double-click it to start BrigadeOS.
echo Leave this folder where it is. If you move it, double-click this file again.
echo.
pause
exit /b 0

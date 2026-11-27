@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem Try the usual Windows Python commands, windowed first so a console
rem does not stay open once BrigadeOS starts.
set "PYW="
set "PY="

where pyw >nul 2>&1
if not errorlevel 1 set "PYW=pyw -3"
where py >nul 2>&1
if not errorlevel 1 set "PY=py -3"

if not defined PYW (
  where pythonw >nul 2>&1
  if not errorlevel 1 set "PYW=pythonw"
)
if not defined PY (
  where python >nul 2>&1
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  where python3 >nul 2>&1
  if not errorlevel 1 set "PY=python3"
)

if defined PY (
  %PY% -c "import tkinter" >nul 2>&1
  if not errorlevel 1 (
    if defined PYW (
      start "" %PYW% "%~dp0run_brigadeos.pyw"
    ) else (
      start "" %PY% "%~dp0run_brigadeos.pyw"
    )
    exit /b 0
  )
)

echo.
echo BrigadeOS needs Python 3.9 or later, with the window toolkit (tkinter).
echo.
echo 1. Open https://www.python.org/downloads/
echo 2. Run the installer.
echo 3. On the first screen, tick "Add python.exe to PATH".
echo 4. Leave the tcl/tk option ticked (it is included by default).
echo 5. Then double-click this file again.
echo.
echo If Python is already installed, open the installer again, choose Modify,
echo and make sure tcl/tk is ticked and "Add python.exe to PATH" is on.
echo.
pause
exit /b 1

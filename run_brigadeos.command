#!/bin/sh
# macOS launcher: double-click this file to start BrigadeOS.
cd "$(dirname "$0")" || exit 1

if command -v python3 >/dev/null 2>&1; then
  exec python3 run_brigadeos.pyw
fi

if command -v osascript >/dev/null 2>&1; then
  osascript <<'APPLESCRIPT'
display dialog "BrigadeOS needs Python 3.9 or later, with the window toolkit (tkinter).

Install Python from https://www.python.org/downloads/
Then double-click this file again." buttons {"OK"} default button 1 with title "BrigadeOS"
APPLESCRIPT
else
  echo "BrigadeOS needs Python 3.9 or later, with the window toolkit (tkinter)."
  echo "Install Python from https://www.python.org/downloads/"
  echo "Then double-click this file again."
fi
exit 1

#!/bin/sh
# Linux launcher: run this (or double-click it and choose "Run").
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 run_brigadeos.pyw
fi
echo "BrigadeOS needs Python 3.9 or later, with the window toolkit (tkinter)."
echo "On Ubuntu or Debian:  sudo apt install python3 python3-tk"
echo "On Fedora:            sudo dnf install python3 python3-tkinter"
echo "Then run this file again."
exit 1

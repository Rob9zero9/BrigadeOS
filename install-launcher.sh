#!/bin/sh
# Add BrigadeOS to the Ubuntu / Linux applications menu.
# Run this from the unzipped BrigadeOS folder:  ./install-launcher.sh
set -e
DIR=$(cd "$(dirname "$0")" && pwd)
APPDIR="$HOME/.local/share/applications"
mkdir -p "$APPDIR"
DEST="$APPDIR/BrigadeOS.desktop"
cat > "$DEST" <<END
[Desktop Entry]
Type=Application
Name=BrigadeOS
Comment=Chef recipe, inventory and costing
Exec=python3 "$DIR/run_brigadeos.pyw"
Path=$DIR
Icon=$DIR/brigadeos/assets/icon/brigadeos-256.png
Terminal=false
Categories=Office;
StartupNotify=true
END
chmod +x "$DEST"
echo "BrigadeOS is now in your applications menu. Search for BrigadeOS to open it."
echo "Leave this unzipped folder where it is; the menu item starts the app from here."

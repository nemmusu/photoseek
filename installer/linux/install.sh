#!/usr/bin/env bash
# Installs PhotoSeek for the current user (no root needed):
#   program   ~/.local/lib/photoseek
#   launcher  ~/.local/bin/photoseek, plus an entry in the applications menu
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$HOME/.local/lib/photoseek"
BIN_DIR="$HOME/.local/bin"

if [ ! -x "$HERE/app/photoseek" ]; then
    echo "Run this script from the unpacked PhotoSeek folder." >&2
    exit 1
fi
if pgrep -u "$(id -u)" -f "$APP_DIR/photoseek" >/dev/null 2>&1; then
    echo "PhotoSeek is running: close it, then run the installer again." >&2
    exit 1
fi

echo "Installing PhotoSeek in $APP_DIR"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$BIN_DIR" "$DATA_HOME/applications" "$DATA_HOME/icons/hicolor/256x256/apps"
cp -a "$HERE/app/." "$APP_DIR/"
cp "$HERE/uninstall.sh" "$APP_DIR/uninstall.sh"
chmod +x "$APP_DIR/uninstall.sh"
ln -sf "$APP_DIR/photoseek" "$BIN_DIR/photoseek"
cp "$HERE/photoseek.png" "$DATA_HOME/icons/hicolor/256x256/apps/photoseek.png"

cat > "$DATA_HOME/applications/photoseek.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PhotoSeek
GenericName=Photo search
Comment=Find photos by describing them, privately on this computer
Exec="$APP_DIR/photoseek"
Icon=photoseek
Terminal=false
Categories=Graphics;Photography;Utility;
Keywords=photo;picture;image;search;find;AI;
StartupWMClass=photoseek
EOF

update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
gtk-update-icon-cache -q "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true

echo
echo "PhotoSeek is installed. Open it from the applications menu, or run: photoseek"
echo "To uninstall it: $APP_DIR/uninstall.sh"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "(Note: $BIN_DIR is not in your PATH; the menu entry works anyway.)";; esac

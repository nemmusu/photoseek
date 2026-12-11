#!/usr/bin/env bash
# Removes PhotoSeek for the current user. Asks before deleting the downloaded AI
# components, settings and saved searches. Photos are never touched.
set -euo pipefail
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$HOME/.local/lib/photoseek"
DATA_DIR="$DATA_HOME/PhotoSeek"

if pgrep -u "$(id -u)" -f "$APP_DIR/photoseek" >/dev/null 2>&1; then
    echo "PhotoSeek is running: close it, then run the uninstaller again." >&2
    exit 1
fi

rm -f "$DATA_HOME/applications/photoseek.desktop" \
      "$DATA_HOME/icons/hicolor/256x256/apps/photoseek.png"
if [ "$(readlink "$HOME/.local/bin/photoseek" 2>/dev/null)" = "$APP_DIR/photoseek" ]; then
    rm -f "$HOME/.local/bin/photoseek"
fi
rm -rf "$APP_DIR"
update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
echo "PhotoSeek has been removed."

if [ -d "$DATA_DIR" ]; then
    answer="n"
    if [ "${1:-}" = "--all" ]; then
        answer="y"
    elif [ -t 0 ]; then
        read -r -p "Also remove the downloaded AI components (several GB), settings and saved searches in $DATA_DIR? Your photos are never touched. [y/N] " answer || true
    fi
    case "$answer" in
        [yY]*) rm -rf "$DATA_DIR"; echo "Removed $DATA_DIR." ;;
        *) echo "Kept $DATA_DIR." ;;
    esac
fi

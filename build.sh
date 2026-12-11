#!/usr/bin/env bash
# Builds PhotoSeek for Linux (x86-64):
#   1. a standalone application (PyInstaller)       -> build/linux/dist/photoseek/
#   2. a portable single executable                 -> dist/PhotoSeek-<version>-linux-x64
#   3. a package with installer and uninstaller     -> dist/PhotoSeek-<version>-linux-x64.tar.gz
#   4. a Debian/Ubuntu package                      -> dist/photoseek_<version>_amd64.deb
# Needs Python 3.9+ with venv. Build on the oldest distribution you want to support:
# the result runs on that one and on newer ones.
#
#   ./build.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

step() { printf '\n== %s\n' "$1"; }

step "Build environment"
VENV="$ROOT/.venv-build-linux"
if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv "$VENV" || { echo "Python venv is missing: install python3-venv"; exit 1; }
fi
PY="$VENV/bin/python"
"$PY" -m pip install --disable-pip-version-check --quiet --upgrade pip
"$PY" -m pip install --disable-pip-version-check --quiet -r requirements.txt pyinstaller
VERSION="$("$PY" -c 'import engine; print(engine.__version__)')"
echo "PhotoSeek $VERSION"

step "Application (PyInstaller)"
"$PY" -m PyInstaller --noconfirm --clean --log-level WARN --windowed --name photoseek \
    --add-data "$ROOT/assets/icon.png:assets" \
    --collect-all pillow_heif \
    --exclude-module tkinter --exclude-module unittest --exclude-module pydoc \
    --distpath build/linux/dist --workpath build/linux/work --specpath build/linux \
    photoseek.py
[ -x build/linux/dist/photoseek/photoseek ] || { echo "photoseek was not produced"; exit 1; }

step "Portable single executable (PyInstaller --onefile)"
"$PY" -m PyInstaller --noconfirm --clean --log-level WARN --windowed --onefile --name photoseek \
    --add-data "$ROOT/assets/icon.png:assets" \
    --collect-all pillow_heif \
    --exclude-module tkinter --exclude-module unittest --exclude-module pydoc \
    --distpath build/linux/onefile --workpath build/linux/work-onefile --specpath build/linux/onefile-spec \
    photoseek.py
mkdir -p dist
cp build/linux/onefile/photoseek "dist/PhotoSeek-$VERSION-linux-x64"
chmod +x "dist/PhotoSeek-$VERSION-linux-x64"

step "Package"
NAME="PhotoSeek-$VERSION-linux-x64"
STAGE="build/linux/$NAME"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -a build/linux/dist/photoseek "$STAGE/app"
cp assets/icon.png "$STAGE/photoseek.png"
cp installer/linux/install.sh installer/linux/uninstall.sh "$STAGE/"
chmod +x "$STAGE/install.sh" "$STAGE/uninstall.sh"
mkdir -p dist
tar -C build/linux -czf "dist/$NAME.tar.gz" "$NAME"

step "Debian package (.deb)"
DEB="build/linux/deb"
rm -rf "$DEB"
mkdir -p "$DEB/DEBIAN" "$DEB/opt" "$DEB/usr/bin" "$DEB/usr/share/applications" \
         "$DEB/usr/share/icons/hicolor/256x256/apps"
cp -a build/linux/dist/photoseek "$DEB/opt/photoseek"
ln -s /opt/photoseek/photoseek "$DEB/usr/bin/photoseek"
cp assets/icon.png "$DEB/usr/share/icons/hicolor/256x256/apps/photoseek.png"
cat > "$DEB/usr/share/applications/photoseek.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PhotoSeek
GenericName=Photo search
Comment=Find photos by describing them, privately on this computer
Exec=/opt/photoseek/photoseek
Icon=photoseek
Terminal=false
Categories=Graphics;Photography;Utility;
Keywords=photo;picture;image;search;find;AI;
StartupWMClass=photoseek
EOF
GLIBC="$(ldd --version | head -1 | grep -oE '[0-9]+\.[0-9]+$')"
cat > "$DEB/DEBIAN/control" <<EOF
Package: photoseek
Version: $VERSION
Section: graphics
Priority: optional
Architecture: amd64
Depends: libc6 (>= $GLIBC), libgl1, libegl1, libfontconfig1
Recommends: mesa-vulkan-drivers
Installed-Size: $(du -sk "$DEB" | cut -f1)
Maintainer: PhotoSeek <https://github.com/nemmusu/photoseek>
Homepage: https://github.com/nemmusu/photoseek
Description: Find photos by describing them, privately on this computer
 PhotoSeek looks through folders and zip archives with a vision AI model that
 runs locally (llama.cpp). Photos are never uploaded. On first start it
 downloads the AI engine and the vision model for the current user.
EOF
cat > "$DEB/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
update-desktop-database -q /usr/share/applications 2>/dev/null || true
gtk-update-icon-cache -q /usr/share/icons/hicolor 2>/dev/null || true
EOF
cp "$DEB/DEBIAN/postinst" "$DEB/DEBIAN/postrm"
chmod 755 "$DEB/DEBIAN/postinst" "$DEB/DEBIAN/postrm"
dpkg-deb --root-owner-group -Zxz --build "$DEB" "dist/photoseek_${VERSION}_amd64.deb" >/dev/null

echo
echo "Done:"
echo "  $ROOT/dist/PhotoSeek-$VERSION-linux-x64 ($(du -m "dist/PhotoSeek-$VERSION-linux-x64" | cut -f1) MB, portable)"
echo "  $ROOT/dist/$NAME.tar.gz ($(du -m "dist/$NAME.tar.gz" | cut -f1) MB)"
echo "  $ROOT/dist/photoseek_${VERSION}_amd64.deb ($(du -m "dist/photoseek_${VERSION}_amd64.deb" | cut -f1) MB)"

#!/bin/sh
# Build "PDF Tools.app" and install it into ~/Applications. The bundle is self-contained.
set -eu
cd "$(dirname "$0")"

APP="$HOME/Applications/PDF Tools.app"
STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT
BUNDLE="$STAGING/PDF Tools.app"

mkdir -p "$BUNDLE/Contents/MacOS" "$BUNDLE/Contents/Resources"
swiftc -O -target "$(uname -m)-apple-macosx13.0" macos/MenuBar.swift -o "$BUNDLE/Contents/MacOS/PDFTools"
cp macos/Info.plist "$BUNDLE/Contents/"
cp src/*.py src/*.js src/*.html src/*.css src/*.qfilter "$BUNDLE/Contents/Resources/"
codesign --force --sign - "$BUNDLE"

# Replace the installed copy only after the new one built successfully.
pkill -x PDFTools 2>/dev/null || true
curl -s -m 2 -X POST -H 'Content-Type: application/pdf' http://127.0.0.1:8790/quit >/dev/null 2>&1 || true
mkdir -p "$HOME/Applications"
rm -rf "$APP"
mv "$BUNDLE" "$APP"
echo "Installed: $APP"

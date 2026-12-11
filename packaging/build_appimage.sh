#!/usr/bin/env bash
# Build the Linux AppImage (one file, Python inside, nothing to install).
#
# Run on a Linux x86_64 machine (or WSL) that has git, curl, python3 and tar:
#   packaging/build_appimage.sh [--smoke]
#
# What it does (the same idea as build_windows.ps1):
#   1. stages the COMMITTED repo tree via `git archive` - untracked files (saves, caches) cannot get in;
#   2. strips development-only files and runs the data-hygiene check on the stage;
#   3. adds a pinned, relocatable CPython (python-build-standalone, checksum verified) + lz4 + xxhash;
#   4. packs AppDir -> packaging/dist/NHL24-Roster-Editor-v<version>-x86_64.AppImage with appimagetool;
#   5. with --smoke: starts the result and polls /api/meta.
#
# Network use at build time only: GitHub (Python build, appimagetool) and PyPI (lz4, xxhash).
set -euo pipefail

PY_VER=3.12.16
PBS_TAG=20261208
PBS_SHA256=806a07aa04d11dc3d630be26c1b17b282a87b306044dd5c21adaea0a43f05998
PBS_FILE="cpython-${PY_VER}+${PBS_TAG}-x86_64-unknown-linux-gnu-install_only.tar.gz"
APPIMAGETOOL_URL=https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage

ROOT=$(cd "$(dirname "$0")/.." && pwd)
DIST="$ROOT/packaging/dist"
# build on the Linux side: file modes and speed are poor on /mnt/c under WSL
WORK=${APPIMAGE_WORK:-$HOME/.cache/nhl24-appimage-build}
mkdir -p "$DIST" "$WORK"

VER=$(sed -n "s/^__version__ *= *['\"]\([^'\"]*\)['\"].*/\1/p" "$ROOT/tool/gui/version.py")
SHA=$(git -C "$ROOT" -c safe.directory='*' rev-parse --short HEAD)
OUT="$DIST/NHL24-Roster-Editor-v${VER}-x86_64.AppImage"
APPDIR="$WORK/NHL24-Roster-Editor.AppDir"
echo "Building NHL 24 Roster Editor v$VER ($SHA) with Python $PY_VER ..."

rm -rf "$APPDIR"; mkdir -p "$APPDIR/usr/share/nhl24/app"
APP="$APPDIR/usr/share/nhl24/app"

# 1+2. exactly what is committed, minus development-only files
git -C "$ROOT" -c safe.directory='*' archive --format=tar HEAD | tar -x -C "$APP"
( cd "$APP" && rm -rf .github .pytest_cache .ruff_cache packaging tests issues .qwen scripts \
    AGENTS.md CLAUDE.md FINDINGS_AND_FIX.md GUI_PLAN.md requirements-dev.txt ROADMAP.md DATA_POLICY.md .gitignore .gitattributes run_gui.bat run_gui.sh
  if [ -d docs ]; then find docs -type f ! -name verification.md ! -name offseason.md ! -name leagues.md -delete; fi )
echo "$VER+$SHA" > "$APP/BUILD_ID"
cp "$ROOT/packaging/appimage/launch.py" "$APPDIR/usr/share/nhl24/launch.py"

# 3. pinned Python, checksum verified
PBS="$WORK/$PBS_FILE"
if [ ! -f "$PBS" ]; then
  echo "Downloading Python $PY_VER ..."
  curl -fL -o "$PBS" "https://github.com/astral-sh/python-build-standalone/releases/download/${PBS_TAG}/${PBS_FILE//+/%2B}"
fi
echo "$PBS_SHA256  $PBS" | sha256sum -c - >/dev/null || { echo "Python download checksum mismatch; delete $PBS and retry"; exit 1; }
tar -xzf "$PBS" -C "$APPDIR/usr"                       # unpacks to usr/python
PY="$APPDIR/usr/python/bin/python3"
"$PY" -m pip install --no-warn-script-location --disable-pip-version-check lz4 xxhash
rm -rf "$APPDIR/usr/python/lib/python3.12/test" "$APPDIR/usr/python/lib/python3.12/idlelib"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +

# the hygiene gate on what will ship (EA data must never get in)
python3 "$ROOT/packaging/check_stage.py" "$APPDIR/usr/share/nhl24/app"

# AppRun, desktop entry, icon
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/python/bin/python3" "$HERE/usr/share/nhl24/launch.py" "$@"
RUN
chmod +x "$APPDIR/AppRun"
cat > "$APPDIR/nhl24-roster-editor.desktop" <<'DESK'
[Desktop Entry]
Type=Application
Name=NHL 24 Roster Editor
Comment=Edit NHL 24 custom-roster saves in your browser
Exec=AppRun
Icon=nhl24-roster-editor
Categories=Game;Utility;
Terminal=true
DESK
python3 - "$APPDIR/nhl24-roster-editor.png" <<'PNG'
import struct, sys, zlib
n = 256; rows = []
for y in range(n):
    row = bytearray([0])
    for x in range(n):
        edge = min(x, y, n - 1 - x, n - 1 - y) < 12
        puck = (x - 128) ** 2 + (y - 128) ** 2 < 70 ** 2
        row += bytes((235, 240, 245) if edge or puck else (20, 55, 110))
    rows.append(bytes(row))
def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
open(sys.argv[1], 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', n, n, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b''.join(rows), 9)) + chunk(b'IEND', b''))
PNG
cp "$APPDIR/nhl24-roster-editor.png" "$APPDIR/.DirIcon"

# 4. pack
TOOL="$WORK/appimagetool-x86_64.AppImage"
[ -f "$TOOL" ] || { echo "Downloading appimagetool ..."; curl -fL -o "$TOOL" "$APPIMAGETOOL_URL"; chmod +x "$TOOL"; }
rm -f "$OUT"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT"
chmod +x "$OUT"
echo "Done: $OUT ($(du -h "$OUT" | cut -f1))"

# 5. optional smoke test: the built image, with a throwaway data folder
if [ "${1:-}" = "--smoke" ]; then
  SM=$(mktemp -d); LOG="$SM/log"
  XDG_DATA_HOME="$SM" setsid "$OUT" --appimage-extract-and-run --no-browser >"$LOG" 2>&1 &
  PID=$!; ok=0
  for _ in $(seq 1 60); do
    if curl -fs http://127.0.0.1:8765/api/meta >/dev/null 2>&1; then ok=1; break; fi
    sleep 0.5
  done
  kill -- -"$PID" 2>/dev/null || true      # the whole process group: the runtime, AppRun and the server it became
  if [ $ok = 1 ]; then echo "Smoke test passed: the AppImage started and answered /api/meta"; else echo "Smoke test FAILED:"; cat "$LOG"; exit 1; fi
fi

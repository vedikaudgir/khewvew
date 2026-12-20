#!/bin/bash
set -euo pipefail

repository_root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repository_root"

architecture="${1:-$(uname -m)}"
actual_architecture="$(uname -m)"
if [[ "$architecture" != "arm64" && "$architecture" != "x86_64" ]]; then
  echo "Architecture must be arm64 or x86_64." >&2
  exit 1
fi
if [[ "$architecture" != "$actual_architecture" ]]; then
  echo "Build on a native $architecture Mac; this runner is $actual_architecture." >&2
  exit 1
fi

if [[ -x ".venv/bin/python" ]]; then
  python=".venv/bin/python"
else
  python="$(command -v python3)"
fi

version="$("$python" -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
dist_directory="$repository_root/dist"
work_directory="$repository_root/build/pyinstaller"
spec_directory="$repository_root/build/spec"
icon_directory="$repository_root/build/icons"
application_path="$dist_directory/KhewVew.app"
archive_path="$dist_directory/KhewVew-macos-$architecture.zip"
asset_directory="$repository_root/src/khewvew/assets"

"$python" -m pip install -e ".[packaging]"
"$python" tools/build_icons.py --output-dir "$icon_directory"
iconutil -c icns "$icon_directory/KhewVew.iconset" \
  -o "$icon_directory/KhewVew.icns"
mkdir -p "$dist_directory"
rm -rf "$application_path" "$archive_path" "$work_directory" "$spec_directory"

"$python" -m PyInstaller \
  --noconfirm \
  --clean \
  --windowed \
  --onedir \
  --name KhewVew \
  --osx-bundle-identifier com.khewvew.desktop \
  --icon "$icon_directory/KhewVew.icns" \
  --paths src \
  --distpath "$dist_directory" \
  --workpath "$work_directory" \
  --specpath "$spec_directory" \
  --add-data "$asset_directory:khewvew/assets" \
  --hidden-import khewvew.platforms.macos \
  --hidden-import Quartz \
  --collect-all AppKit \
  --collect-all Quartz \
  --collect-all objc \
  src/khewvew/__main__.py

app_executable="$application_path/Contents/MacOS/KhewVew"
smoke_home="$(mktemp -d "${TMPDIR:-/tmp}/khewvew-smoke.XXXXXX")"
trap 'rm -rf "$smoke_home"' EXIT
if [[ ! -x "$app_executable" ]]; then
  echo "PyInstaller did not create the expected app bundle: $application_path" >&2
  exit 1
fi

HOME="$smoke_home" QT_QPA_PLATFORM=offscreen "$app_executable" &
application_pid=$!
sleep 6
if ! kill -0 "$application_pid" 2>/dev/null; then
  wait "$application_pid" || true
  echo "Packaged KhewVew exited during its launch smoke test." >&2
  exit 1
fi
kill "$application_pid"
wait "$application_pid" || true

ditto -c -k --sequesterRsrc --keepParent \
  "$application_path" "$archive_path"
echo "Built and smoke-tested KhewVew $version ($architecture): $archive_path"

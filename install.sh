#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
LIB_DIR="$HOME/.local/lib"
POLYBAR_DIR="$HOME/.config/polybar"
HELPER_DIR="$POLYBAR_DIR/helpers"

mkdir -p "$BIN_DIR" "$LIB_DIR" "$HELPER_DIR"

install -m 755 "$ROOT"/bin/* "$BIN_DIR"/
install -m 644 "$ROOT"/lib/*.py "$LIB_DIR"/

for name in colors.json colors.ini; do
    if [ ! -e "$POLYBAR_DIR/$name" ]; then
        install -m 644 "$ROOT/examples/$name" "$POLYBAR_DIR/$name"
        echo "Installed default $name"
    fi
done

if command -v gcc >/dev/null 2>&1; then
    if gcc -O2 -o "$HELPER_DIR/x11-above" "$ROOT/helpers/x11-above.c" -lX11; then
        chmod 755 "$HELPER_DIR/x11-above"
        echo "Built x11-above helper"
    else
        echo "Warning: could not build x11-above. Install libx11-dev or skip this helper." >&2
    fi
else
    echo "Warning: gcc not found; skipping x11-above helper." >&2
fi

python3 - <<'PY'
missing = []
try:
    import psutil  # noqa: F401
except Exception:
    missing.append("psutil")
try:
    import gi  # noqa: F401
except Exception:
    missing.append("PyGObject (python3-gi)")
if missing:
    print("Warning: missing Python modules: " + ", ".join(missing))
PY

echo
echo "Installed scripts to $BIN_DIR"
echo "Installed libraries to $LIB_DIR"
echo "Start the host with: ~/.local/bin/polybar-tui --daemon >/dev/null 2>&1 &"
echo "See README.md for the Polybar snippet and shortcut commands."

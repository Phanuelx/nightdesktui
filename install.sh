#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
LIB_DIR="$HOME/.local/lib"
POLYBAR_DIR="$HOME/.config/polybar"
HELPER_DIR="$POLYBAR_DIR/helpers"

mkdir -p "$BIN_DIR" "$LIB_DIR" "$HELPER_DIR"

find "$ROOT/bin" -maxdepth 1 -type f -exec install -m 755 {} "$BIN_DIR"/ \;
find "$ROOT/lib" -maxdepth 1 -type f -name '*.py' -exec install -m 644 {} "$LIB_DIR"/ \;

for name in colors.json colors.ini; do
    if [ ! -e "$POLYBAR_DIR/$name" ]; then
        install -m 644 "$ROOT/examples/$name" "$POLYBAR_DIR/$name"
        echo "Installed default $name"
    fi
done

if command -v gcc >/dev/null 2>&1; then
    if gcc -O2 -o "$HELPER_DIR/x11-above" "$ROOT/helpers/x11-above.c" -lX11 2>/dev/null; then
        chmod 755 "$HELPER_DIR/x11-above"
        echo "Built x11-above helper"
    else
        echo "Warning: could not build x11-above. Install libx11 headers or skip this helper." >&2
    fi
else
    echo "Warning: gcc not found; skipping x11-above helper." >&2
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required." >&2
    exit 1
fi

if ! python3 - <<'PY'
import sys

failed = False
try:
    import psutil  # noqa: F401
except Exception as exc:
    print(f"Error: missing psutil ({exc})", file=sys.stderr)
    failed = True

try:
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Vte", "2.91")
    from gi.repository import Gtk, Vte  # noqa: F401
except Exception as exc:
    print(f"Error: missing PyGObject with GTK 3 and VTE 2.91 ({exc})", file=sys.stderr)
    failed = True

if failed:
    sys.exit(1)
PY
then
    echo "Install incomplete: install the required packages listed in README.md." >&2
    exit 1
fi

missing_optional=""
for tool in gio xdg-open udisksctl wpctl ncdu nvidia-smi nmcli xprop xfconf-query polybar-msg timedatectl xwininfo; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        missing_optional="${missing_optional:+$missing_optional, }$tool"
    fi
done

has_terminal=0
for tool in ptyxis xfce4-terminal gnome-terminal kgx konsole kitty alacritty wezterm foot xterm; do
    if command -v "$tool" >/dev/null 2>&1; then
        has_terminal=1
    fi
done
if [ "$has_terminal" -eq 0 ]; then
    missing_optional="${missing_optional:+$missing_optional, }terminal (ptyxis/xfce4-terminal/gnome-terminal/alacritty/kitty/xterm)"
fi

has_clipboard=0
for tool in xclip xsel wl-copy; do
    if command -v "$tool" >/dev/null 2>&1; then
        has_clipboard=1
    fi
done
if [ "$has_clipboard" -eq 0 ]; then
    missing_optional="${missing_optional:+$missing_optional, }clipboard (xclip/xsel/wl-copy)"
fi

if ! python3 -c 'import PIL' >/dev/null 2>&1; then
    missing_optional="${missing_optional:+$missing_optional, }Pillow"
fi

if [ -n "$missing_optional" ]; then
    echo "Note: optional packages not found: $missing_optional" >&2
fi

echo
echo "Installed scripts to $BIN_DIR"
echo "Installed libraries to $LIB_DIR"
echo "Start the host with: ~/.local/bin/polybar-tui --daemon >/dev/null 2>&1 &"
echo "See README.md for the Polybar snippet and shortcut commands."

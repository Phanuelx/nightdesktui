# Night Desk

TUI panel and file manager for a Polybar/XFCE desktop.

The project runs one GTK/VTE terminal in an always-on-top window. A small
socket server switches the visible view between the dashboard, file manager,
app launcher, NetworkManager TUI and calendar. Polybar buttons and XFCE
keyboard shortcuts send commands to that host.

## Views

### Dashboard

- Storage usage for mounted filesystems (up to four shown, with an overflow count), with bars, used and free space.
- Places list for common home folders, plus bookmarks shared with Files.
- Palette card showing the current colors read from `colors.json`.
- Live CPU, RAM, swap, GPU temperature/utilization/power, load and uptime.
- Network summary: hostname, interface, IPv4, Wi-Fi SSID, gateway.
- Action list: Files, Applications, Wi-Fi, Calendar, Terminal, ncdu, Close.

### Files

- Directory browser with preview pane and storage panel.
- Mouse: click to select, double-click to open, checkbox to multi-select,
  right-click context menu, wheel scroll, clickable toolbar, sortable column
  headers, clickable sidebar places/mounts and storage rows.
- Keyboard: arrows/j/k, Enter, Backspace, Tab, Space, `/` filter, `.` hidden,
  `F2` rename, `F7` new folder, `F8`/Delete trash, `c`/`x`/`v` copy/cut/paste,
  `b` bookmark, `s` sort, `d` ncdu, `?` help, `q` quit.
- Trash uses `gio trash`. Files are moved to trash only after confirmation.

### Other views

The existing `apps`, `wifi` and `calendar` views are still available from the
same host.

## Requirements

- Python 3.9 or newer
- PyGObject with GTK 3, VTE 2.91 and Pango
- `psutil`
- `xprop`, `xfconf-query` and `polybar-msg` for wallpaper palette sync
- Optional packages:
  - Pillow (`PIL`) for `polybar-wallpaper-theme`
  - `nvidia-smi` for GPU stats
  - `nmcli` for the Wi-Fi name in the dashboard
  - `timedatectl` for the calendar timezone display
  - `gio` for moving files to trash
  - `xclip`, `xsel` or `wl-clipboard` for copying paths to the clipboard
  - `ncdu` for the disk analyzer action
  - `ptyxis` for Terminal and ncdu actions
  - `xdg-open` for opening files
  - `gcc` and libX11 headers to build `x11-above`
- Nerd Font patched monospace font, currently `BlexMono Nerd Font`

On Debian/Ubuntu:

```sh
sudo apt install python3 python3-gi python3-psutil python3-pil \
  gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-pango-1.0 \
  libx11-dev gcc x11-utils xclip
```

## Install

```sh
git clone <your-repo-url> nightdesktui
cd nightdesktui
./install.sh
```

`install.sh` copies:

- `bin/*` to `~/.local/bin`
- `lib/*.py` to `~/.local/lib`
- builds `helpers/x11-above.c` to `~/.config/polybar/helpers/x11-above`
- copies default `colors.json` and `colors.ini` only if those files do not
  already exist in `~/.config/polybar`

Start the resident host with:

```sh
~/.local/bin/polybar-tui --daemon >/dev/null 2>&1 &
```

To start it on login, copy `examples/polybar-tui.desktop` to
`~/.config/autostart/`.

## Polybar setup

Add the modules from `examples/polybar-modules.ini` to your Polybar config
and add `panel` and `files` to `modules-left`, for example:

```ini
modules-left = menu sep panel sep files sep workspaces sep taskbar
```

The modules use `${colors.pink}` and `${colors.green}`, so your Polybar
config needs the `colors.ini` file included (the example palette is installed
if you do not have one).

## Shortcuts

```sh
xfconf-query -c xfce4-keyboard-shortcuts \
  -p '/commands/custom/<Super>d' -n -t string \
  -s "$HOME/.local/bin/polybar-tui dashboard"

xfconf-query -c xfce4-keyboard-shortcuts \
  -p '/commands/custom/<Super>e' -n -t string \
  -s "$HOME/.local/bin/polybar-tui files"
```

Remove `-n` if a property already exists. On a default XFCE desktop
`<Super>e` traditionally opens Thunar; this shortcut replaces it with Files.

## Palette

The TUI apps and host read `~/.config/polybar/colors.json`. If the file is
missing, the built-in fallback palette is used.

`bin/polybar-wallpaper-theme` can generate `colors.ini`, `colors.json` and
`colors.sh` from the current desktop wallpaper and restart Polybar and the
TUI host when the wallpaper changes. It detects monitor names from
`xfce4-desktop`. Set `POLYBAR_THEME_MONITOR` to limit it to one output:

```sh
POLYBAR_THEME_MONITOR=HDMI-0 ~/.local/bin/polybar-wallpaper-theme --once
```

## Keyboard reference

### Dashboard

| Key | Action |
| --- | --- |
| `Tab` / `Shift+Tab` | switch between Storage, Places and Actions |
| `Up` / `Down` or `j` / `k` | move selection in the focused card |
| `Enter` or click | open selected item |
| `1`-`9` | open the matching mount point in Files |
| `F` | open Files in home |
| `A` | open Applications |
| `W` | open Wi-Fi |
| `C` | open Calendar |
| `T` | open a terminal |
| `D` | launch ncdu on home |
| `R` | refresh stats |
| `Q` or `Esc` | close panel |

### Files

| Key | Action |
| --- | --- |
| `Up` / `Down` or `j` / `k` | move selection |
| `Enter` or double-click | open folder or file |
| `Backspace` or `Left` | parent folder |
| `Tab` | switch focus between Files and Places |
| `Space` | toggle multi-select |
| `Ctrl+A` | select all |
| `/` | filter current folder |
| `.` | show or hide dotfiles |
| `F2` | rename |
| `F7` | new folder |
| `F8` or `Delete` | move to trash after confirmation |
| `c` / `x` / `v` | copy / cut / paste |
| `y` | copy path of selected items to clipboard |
| `b` | bookmark or unbookmark current folder |
| `s` | cycle sort order |
| `d` | open ncdu in current folder |
| `?` | help |
| `q` or `Esc` | close panel (Esc clears filter or selection first) |

## Repository layout

```text
bin/       polybar-tui, dashboard, files, apps, calendar, palette helper
lib/       tui_theme.py, polybar_apps.py
helpers/   x11-above.c
examples/  Polybar modules, default palette files, autostart desktop entry
```

## License

MIT. See `LICENSE`.

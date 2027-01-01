# Night Desk

TUI panel and file manager for a Polybar/XFCE desktop.

Night Desk runs one always-on-top GTK/VTE terminal and switches its contents
over a local Unix socket. Polybar buttons and keyboard shortcuts can open the
dashboard, file manager, app launcher, NetworkManager TUI and clock without
spawning a new window each time.

![Night Desk dashboard](docs/screenshots/dashboard.png)

| Files | Applications |
| --- | --- |
| ![Files](docs/screenshots/files.png) | ![Applications](docs/screenshots/apps.png) |

![Calendar](docs/screenshots/calendar.png)

Screenshots use a demo home directory with sample files.

## Views

### Dashboard

- Storage cards for mounted filesystems with bars, used and free space.
- Places and bookmarks shared with Files.
- Palette card showing the colors read from `colors.json`.
- CPU, RAM, swap, optional GPU stats, load and uptime, sampled in the
  background.
- Network summary: hostname, interface, IPv4, Wi-Fi SSID and gateway.
- Action list: Files, Applications, Wi-Fi, Calendar, Terminal, ncdu, Close.
- Places scroll with the selection, and the System and Network cards share
  space at smaller panel heights.

### Files

- Directory browser with an async preview pane and storage panel.
- Mounted drives and unmounted filesystem devices (for example an internal HDD
  labelled `Drive D`) appear in the sidebar and storage card. Click an unmounted
  drive or press its `1`-`9` number to mount it with `udisksctl` and open it.
- Async folder scanning, async previews and background mount refreshes keep
  the interface responsive on large folders and slow mounts.
- Copy, cut, paste and trash run in the background with a progress dialog and
  `Esc` to cancel.
- Paste conflicts offer Replace, Skip or Keep both. Trash asks for confirmation
  and defaults to cancel.
- Mouse: click to select, double-click to open, checkbox to multi-select,
  right-click context menu, wheel scroll, clickable toolbar, sortable column
  headers, clickable sidebar places/mounts, and clickable storage rows.
- Keyboard: arrows or `j`/`k`, Enter, Backspace, Tab, Space, `/` filter,
  `.` hidden files, `F2` rename, `F7` new folder, `F8`/Delete trash,
  `c`/`x`/`v` copy/cut/paste, `y` copy path, `b` bookmark, `s` sort, `d` ncdu,
  `?` help, `q` quit.
- Cut/copy clipboard, multi-selection, last folder, filter, sort, hidden-file
  toggle and selected item are restored the next time Files opens.
- File prompts accept Unicode names and support cursor editing keys.
- Trash uses `gio trash`. Copy path uses the first available of `wl-copy` on
  Wayland, then `xclip`, `xsel` or `wl-copy`.

### Applications

- Search installed desktop entries, filter by category and launch apps.
- Remembers the last search, category and selected app.
- Terminal apps use the detected terminal emulator (`ptyxis`, `xfce4-terminal`,
  `gnome-terminal`, `kgx`, `konsole`, `kitty`, `alacritty`, `wezterm`, `foot`
  or `xterm`).
- Launch errors are shown in the status line.

### Calendar

- Large clock, month view and timezone settings summary.
- Remembers the last viewed month and refreshes today's highlight at midnight.

### Volume

- Simple PipeWire/WirePlumber output control: shows all audio outputs, default
  output, volume levels, mute state and a visual level bar.
- Adjust the selected output by 5% with `Left`/`Right` or `-`/`+`, mute with
  `m`, make selected output the default with `Enter`, and refresh with `r`.
  Volume stops at 150%; levels above 100% are shown as boosted in orange.
- The Polybar volume icon opens this panel instead of toggling mute directly;
  right-click still opens `pavucontrol` when installed, and scrolling on the
  icon adjusts volume by 5% up to the same 150% limit.
- Muted outputs stay visible in Polybar with a mute icon and percentage.

### Wi-Fi

- Simple NetworkManager manager with nearby networks and saved profiles in one
  list, including saved connections that are currently out of range.
- Shows signal strength, security lock, connected state, saved state, device
  and IPv4 address.
- Connect to open or secured networks, disconnect, rescan, turn the radio on or
  off, edit saved profile name, SSID, password and autoconnect, or forget a
  saved profile.
- NetworkManager operations run in the background with a progress dialog.

## Requirements

- Python 3.9 or newer
- PyGObject with GTK 3, VTE 2.91 and Pango
- `psutil`
- A Nerd Font patched monospace font, currently `BlexMono Nerd Font`
- One terminal emulator for File/terminal/ncdu actions (`ptyxis` is the
  fallback; see the supported list above)
- Optional:
  - `xprop`, `xfconf-query` and `polybar-msg` for wallpaper palette sync
  - `xwininfo` to detect the Polybar window inset (falls back to 34 px)
  - Pillow (`PIL`) for `polybar-wallpaper-theme`
  - `nvidia-smi` for GPU stats
  - `nmcli` for the Wi-Fi view and dashboard Wi-Fi name
  - `wpctl` (WirePlumber/PipeWire) for the Volume view and Polybar volume
    module; `pavucontrol` for advanced routing from the bar right-click
  - `timedatectl` for the calendar timezone display
  - `gio` for moving files to Trash
  - `xclip`, `xsel` or `wl-clipboard` for copying paths to the clipboard
  - `ncdu` for the disk analyzer action
  - `xdg-open` for opening files
  - `udisks2` (`udisksctl`) for mounting unmounted drives from Files
  - `gcc` and libX11 headers to build the `x11-above` helper

On Debian/Ubuntu:

```sh
sudo apt install python3 python3-gi python3-psutil python3-pil \
  gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-pango-1.0 \
  libx11-dev gcc x11-utils xclip
```

## Install

```sh
git clone https://github.com/Phanuelx/nightdesktui.git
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

Add the modules from `examples/polybar-modules.ini` to your Polybar config.
The example defines the left launchers, the fixed-width taskbar and the
right-side status group:

```ini
modules-left = menu sep panel sep files sep workspaces sep taskbar
modules-right = cpu memory gpu sep wifi pulseaudio sep clock sep tray power
```

The modules use colors from `${colors.*}`, so your Polybar config needs the
`colors.ini` file included (the example palette is installed if you do not
have one). All icons come from the Nerd Font Material Design set and use the
large icon font (`font-3 = "BlexMono Nerd Font Mono:style=Bold:size=18;6"`);
`install.sh` puts the CPU, GPU, Wi-Fi, clock and volume scripts in
`~/.local/bin`.

The right side uses thin separators only between logical groups: CPU, memory
and GPU statistics, Wi-Fi and volume, the clock, then the tray and power
button. Values stay in the foreground color while icons are dim, and accent
colors are kept for state changes: temperature warnings, weak Wi-Fi, muted
audio and the power button. Wi-Fi uses signal-strength icons, volume uses
level icons from `wpctl` capped at 150% on the bar (scroll to adjust by 5%,
boosted values turn orange), and the GPU module shows every NVIDIA GPU in
index order as utilization and temperature pairs. Clicking CPU or memory
opens `btop`, GPU opens `nvtop`, and the network, volume and clock icons open
the Night Desk panels.

The optional `polybar-taskbar` module displays compact app icons for windows on
the current workspace instead of long window titles. The active window is
highlighted, minimized windows are dimmed, and clicking an icon focuses or
minimizes that window. At most five icons are shown, followed by a `+N` count
when more windows are open; clicking `+N` focuses the next hidden window. This
keeps the taskbar width fixed so it never pushes the right side of the bar off
screen.

## Commands and desktop shortcuts

`polybar-tui` is the command that talks to the resident host:

```sh
~/.local/bin/polybar-tui dashboard
~/.local/bin/polybar-tui files
~/.local/bin/polybar-tui files /path/to/folder
~/.local/bin/polybar-tui apps
~/.local/bin/polybar-tui wifi
~/.local/bin/polybar-tui volume
~/.local/bin/polybar-tui calendar
```

Running the same command again toggles the panel. Passing a folder after
`files` opens Files at that path. Starting `polybar-tui --daemon` runs the
resident host in the foreground; use the desktop entry or a background job to
start it at login.

XFCE keyboard shortcuts:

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

Clicking another window hides the panel. It can also be closed from the
dashboard or with `q` / `Esc` in the focused view.

## Keyboard reference

The panel is keyboard-first. All keys below are built in and work without
configuration.

### Dashboard

| Key | Action |
| --- | --- |
| `Tab` / `Shift+Tab` | switch between Storage, Places and Actions |
| `Up` / `Down` or `j` / `k` | move selection in the focused card |
| `Enter` or click | open the selected storage, place or action |
| `1`-`4` | open the matching visible mount point in Files |
| `F` | open Files in the home folder |
| `A` | open Applications |
| `W` | open Wi-Fi |
| `C` | open Calendar |
| `V` | open Volume |
| `T` | open a terminal |
| `D` | launch ncdu on the home folder |
| `R` or `F5` | refresh stats and places |
| `Q` or `Esc` | close the panel |

### Files

| Key | Action |
| --- | --- |
| `Up` / `Down` or `j` / `k` | move selection |
| `PgUp` / `PgDn` | move by one page |
| `Home` / `End` | first or last item |
| `Enter`, `l` or `Right` | open folder or file |
| Double-click | open folder or file |
| `Backspace` or `Left` | parent folder |
| `Tab` / `Shift+Tab` | switch focus between Files and Places |
| `Space` | toggle multi-select and move down |
| `Ctrl+A` | select all items in the current listing |
| `/` | filter the current folder |
| `Esc` | clear filter, then selection, then close the panel |
| `.` | show or hide dotfiles |
| `F2` | rename selected item |
| `F7` | new folder |
| `F8` or `Delete` | move selection to Trash after confirmation |
| `c` / `x` / `v` | copy / cut / paste |
| `y` | copy selected paths to the clipboard |
| `b` | bookmark or unbookmark current folder |
| `s` | cycle sort: name, size, modified |
| `d` | open ncdu in the current folder |
| `r` or `F5` | refresh folder, mounts and places |
| `~` | go to the home folder |
| `1`-`9` | open a mount point or mount an unmounted drive |
| `?` | open the help overlay |
| `q` | close the panel |
| Right-click | context actions for the clicked item |

Sidebar Places focus accepts the arrow keys, `j`/`k`, `Home`/`End`, `Enter`
to open a place, `Left`/`Backspace` for the parent folder, `y` to copy a
place path, `b` to bookmark the current folder, and `f` to return to Files.
Other Files shortcuts switch focus back to the Files pane and run there.

Prompts (rename, new folder, filter):

| Key | Action |
| --- | --- |
| `Left` / `Right` | move the text cursor |
| `Home` / `Ctrl+A` | start of line |
| `End` / `Ctrl+E` | end of line |
| `Backspace` / `Delete` | delete before or at the cursor |
| `Ctrl+U` | clear the prompt |
| `Enter` | apply |
| `Esc` | cancel |

Trash confirmation dialog:

| Key | Action |
| --- | --- |
| `y` | confirm moving to Trash |
| `n`, `Esc` or `Enter` | cancel |

Paste conflict dialog:

| Key | Action |
| --- | --- |
| `r` | replace existing items |
| `s` or `Enter` | skip existing items |
| `k` | keep both (adds ` (copy)` to the new name) |
| `Esc` | cancel the paste |

Background operation dialog:

| Key | Action |
| --- | --- |
| `Esc`, `q` or `Ctrl+C` | request cancel |

Help overlay:

| Key | Action |
| --- | --- |
| `Up` / `Down` or `k` / `j` | scroll one line |
| `PgUp` / `PgDn` or `Space` | scroll one page |
| `Home` / `End` | top or bottom |
| any other key or click | close help |

### Applications

| Key | Action |
| --- | --- |
| type printable characters | search application names and descriptions |
| `Backspace` | delete the last search character |
| `Esc` | clear search first, then close the view |
| `Up` / `Down` | move selection |
| `PgUp` / `PgDn` | move by ten items |
| `Home` / `End` | first or last item |
| `Tab` / `Right` / `Shift+Tab` / `Left` | next or previous category |
| `Enter` | launch selected application |

### Calendar

| Key | Action |
| --- | --- |
| `Left` / `Right` | previous or next month |
| `Up` / `Down` | previous or next year |
| `Home` | jump to today's month |
| `s` | show timezone and NTP settings |
| any key in settings | return to the calendar |
| `q` or `Esc` | close the view |

### Volume

| Key | Action |
| --- | --- |
| `Up` / `Down` or `j` / `k` | move selection between audio outputs |
| `PgUp` / `PgDn` | move by six outputs |
| `Home` / `End` | first or last output |
| `Left` or `-` | lower selected output volume by 5% |
| `Right` or `+` | raise selected output volume by 5% |
| `m` | mute or unmute selected output |
| `Enter` | make selected output the system default |
| `r` or `F5` | refresh outputs and volume levels |
| `?` | open help |
| `q` or `Esc` | close the view |

### Wi-Fi

| Key | Action |
| --- | --- |
| `Up` / `Down` or `j` / `k` | move selection |
| `PgUp` / `PgDn` | move by a page |
| `Home` / `End` | first or last entry |
| `Enter` | connect to the selected network |
| `e` | edit saved profile (name, SSID, password, autoconnect) |
| `d` or `Delete` | forget selected saved profile |
| `x` | disconnect current Wi-Fi connection |
| `r` or `F5` | rescan nearby networks |
| `w` | turn the Wi-Fi radio on or off |
| `?` | open help |
| `q` or `Esc` | close the view |

Secured networks without a saved profile ask for a password. Editing a saved
profile with the password field left blank keeps the existing secret.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `POLYBAR_THEME_MONITOR` | limit wallpaper palette detection to one monitor |
| `POLYBAR_TUI_FONT` | VTE font name, defaults to `BlexMono Nerd Font 11` |
| `POLYBAR_TUI_TOP_GAP` | top bar inset in pixels, overrides detection |
| `POLYBAR_TUI_BOTTOM_GAP` | bottom bar inset in pixels, overrides detection |
| `POLYBAR_TERMINAL` | terminal emulator command to use for app launches |
| `POLYBAR_TUI_STATE_DIR` | view state directory, defaults to `$XDG_CACHE_HOME/polybar-tui/state` or `~/.cache/polybar-tui/state` |

## Palette

The TUI apps and host read `~/.config/polybar/colors.json`. If the file is
missing, the built-in fallback palette is used.

`bin/polybar-wallpaper-theme` can generate `colors.ini`, `colors.json` and
`colors.sh` from the current desktop wallpaper and restart Polybar and the
TUI host when the wallpaper changes. It detects monitor names from
`xfce4-desktop`, watches for wallpaper changes, and only imports Pillow when
a palette needs to be extracted. Set `POLYBAR_THEME_MONITOR` to limit it to
one output:

```sh
POLYBAR_THEME_MONITOR=HDMI-0 ~/.local/bin/polybar-wallpaper-theme --once
```

When Ptyxis is present (`~/.local/share/org.gnome.Ptyxis`), the palette helper
also refreshes `~/.local/share/org.gnome.Ptyxis/palettes/Night Desk.palette`
with a pure black `#000000` terminal background, the same foreground and ANSI
accent colors, and matching titlebar colors. Select `Night Desk` as the palette
in the Ptyxis profile; the terminal then matches the bar, TUI panel and Files
while keeping its canvas pitch black.

## Tests

The test suite covers theme and width helpers, file operations, async
previews and scans, state restore, terminal command selection, view state and
PTY smoke tests for each curses view.

```sh
python3 -m unittest discover -s tests -v
```

## Repository layout

```text
bin/              polybar-tui host, dashboard, files, apps, calendar, volume, taskbar, status scripts, palette helper
lib/              tui_theme.py, tui_audio.py, tui_wifi.py, tui_taskbar.py, tui_ops.py, tui_state.py, tui_terminal.py, polybar_apps.py
helpers/          x11-above.c
examples/         Polybar modules, default palette files, autostart desktop entry
docs/screenshots/ README screenshots
tests/            unittest suite and PTY smoke tests
```

## License

MIT. See `LICENSE`.

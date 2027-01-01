"""Formatting helpers for the compact icon-only Polybar taskbar."""
import shlex

ICON_WINDOW = "\uf2d0"
MAX_VISIBLE = 5
STICKY_DESKTOP = 0xFFFFFFFF

DEFAULT_COLORS = {
    "pink": "#dda6d1",
    "green": "#97d8cc",
    "fg_alt": "#aeb8c2",
    "dim": "#7d98b0",
    "separator": "#2f465b",
    "surface_hi": "#1e2c39",
}

COLOR_KEYS = {
    "C_PINK": "pink",
    "C_GREEN": "green",
    "C_FG_ALT": "fg_alt",
    "C_DIM": "dim",
    "C_SEP": "separator",
    "C_SURFACE_HI": "surface_hi",
}

ICON_RULES = (
    ("\uf120", (
        "ptyxis", "terminal", "alacritty", "kitty", "wezterm", "konsole",
        "xterm", "tilix", "terminator", "foot", "kgx", "warp", "ghostty",
    )),
    ("\uf120", ("code", "vscodium", "sublime", "zed", "neovim", "nvim",
                "gvim", "emacs", "cursor", "jetbrains", "idea", "pycharm",
                "webstorm", "clion", "goland", "rider", "studio", "godot")),
    ("\uf07b", (
        "thunar", "nautilus", "dolphin", "nemo", "pcmanfm", "caja",
        "filemanager", "file manager", "files",
    )),
    ("\uf0ac", (
        "firefox", "librewolf", "chromium", "chrome", "brave", "vivaldi",
        "opera", "edge", "epiphany", "qutebrowser", "floorp", "waterfox",
        "zen",
    )),
    ("\uf1c6", ("file-roller", "ark", "xarchiver", "peazip", "engrampa")),
    ("\uf03e", (
        "gimp", "inkscape", "krita", "blender", "darktable", "shotwell",
        "eog", "ristretto", "imagemagick", "photoshop", "krita", "obs",
    )),
    ("\uf001", (
        "spotify", "rhythmbox", "audacious", "clementine", "strawberry",
        "elisa", "lollypop", "amberol", "tauon", "cmus", "mpd",
    )),
    ("\uf008", ("vlc", "mpv", "celluloid", "totem", "kodi", "handbrake")),
    ("\uf11b", (
        "steam", "heroic", "lutris", "bottles", "wine", "retroarch",
        "dolphin-emu", "pcsx2", "ryujinx", "yuzu", "minecraft",
    )),
    ("\uf075", (
        "discord", "telegram", "slack", "whatsapp", "signal", "element",
        "matrix", "hexchat", "pidgin", "teams",
    )),
    ("\uf0e0", ("thunderbird", "evolution", "geary", "mail")),
    ("\uf15c", (
        "libreoffice", "soffice", "writer", "calc", "impress", "evince",
        "okular", "zathura", "xpdf", "pdf", "abiword", "gnumeric",
        "onlyoffice", "obsidian", "typora", "notes",
    )),
    ("\uf1ec", ("calculator", "qalculate", "galculator", "kcalc")),
    ("\uf013", (
        "settings", "xfce4-settings-manager", "gnome-control-center",
        "systemsettings", "pavucontrol", "timeshift", "kdeconnect",
    )),
    ("\uf0e4", (
        "htop", "btop", "system-monitor", "taskmanager", "missioncenter",
        "psensor", "ncdu", "gparted",
    )),
)


def parse_colors(text):
    colors = dict(DEFAULT_COLORS)
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key not in COLOR_KEYS:
            continue
        value = value.strip().strip("'\"")
        if value:
            colors[COLOR_KEYS[key]] = value
    return colors


def icon_for(class_name, title=""):
    for value in (class_name, title):
        key = (value or "").casefold()
        if not key:
            continue
        for icon, tokens in ICON_RULES:
            if any(token in key for token in tokens):
                return icon
    return ICON_WINDOW


def _window_id(window):
    value = window.get("id")
    if isinstance(value, int):
        return hex(value)
    return str(value)


def select_visible(windows, active_id, max_visible=MAX_VISIBLE):
    """Keep the taskbar width fixed while keeping the active window visible."""
    if max_visible < 1:
        return [], list(windows)
    visible = list(windows[:max_visible])
    active_id = str(active_id) if active_id is not None else None
    if (len(windows) > max_visible and active_id is not None and
            active_id not in {_window_id(item) for item in visible}):
        match = next((item for item in windows
                      if _window_id(item) == active_id), None)
        if match is not None and visible:
            visible[-1] = match
    shown = {_window_id(item) for item in visible}
    hidden = [item for item in windows if _window_id(item) not in shown]
    return visible, hidden


def render(windows, active_id, colors=None, command="polybar-taskbar",
           max_visible=MAX_VISIBLE):
    if not windows:
        return ""
    colors = colors or DEFAULT_COLORS
    active_id = str(active_id) if active_id is not None else None
    visible, hidden = select_visible(windows, active_id, max_visible)
    cmd = shlex.quote(command)
    parts = []
    for entry in visible:
        wid = _window_id(entry)
        is_active = wid == active_id
        is_minimized = bool(entry.get("minimized")) and not is_active
        if is_active:
            fg = colors.get("pink", DEFAULT_COLORS["pink"])
            bg = colors.get("surface_hi", DEFAULT_COLORS["surface_hi"])
        elif is_minimized:
            fg = colors.get("dim", DEFAULT_COLORS["dim"])
            bg = ""
        else:
            fg = colors.get("fg_alt", DEFAULT_COLORS["fg_alt"])
            bg = ""
        action = "minimize" if is_active else "focus"
        click = f"{cmd} {action} {wid}"
        icon = icon_for(entry.get("class"), entry.get("title"))
        style = f"%{{F{fg}}}"
        if bg:
            style += f"%{{B{bg}}}"
        reset = "%{F-}" + ("%{B-}" if bg else "")
        parts.append(
            f"%{{A1:{click}:}}{style} %{{T4}}{icon}%{{T-}} {reset}%{{A}}"
        )
    if hidden:
        next_id = _window_id(hidden[0])
        dim = colors.get("dim", DEFAULT_COLORS["dim"])
        parts.append(
            f"%{{A1:{cmd} focus {next_id}:}}%{{F{dim}}} +{len(hidden)}%{{F-}}%{{A}}"
        )
    return "".join(parts)

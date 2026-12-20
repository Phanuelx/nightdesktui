"""Shared application discovery and launching for the Polybar launchers."""
import configparser
import os
import re
import shlex
import subprocess

import tui_terminal as term

HOME = os.path.expanduser("~")

PINNED = {
    "google-chrome.desktop",
    "firefox.desktop",
    "ptyxis.desktop",
    "thunar.desktop",
    "code.desktop",
    "steam.desktop",
    "gnome-calculator.desktop",
    "xfce4-settings-manager.desktop",
    "steam_steam.desktop",
}

CATEGORY_ICONS = {
    "All": "\uf00a",
    "TUI": "\uf120",
    "Internet": "\uf0ac",
    "Development": "\uf121",
    "Multimedia": "\uf03d",
    "Graphics": "\uf1fc",
    "Office": "\uf0f6",
    "Games": "\uf11b",
    "System": "\uf013",
    "Utilities": "\uf0ad",
}

CATEGORIES = [
    ("All", None),
    ("TUI", {"TUI"}),
    ("Internet", {"Network", "WebBrowser", "Email", "Chat", "FileTransfer", "RemoteAccess"}),
    ("Development", {"Development", "IDE", "WebDevelopment", "Debugger"}),
    ("Multimedia", {"AudioVideo", "Audio", "Video", "Player", "Recorder"}),
    ("Graphics", {"Graphics", "Photography", "2DGraphics", "VectorGraphics", "RasterGraphics"}),
    ("Office", {"Office", "WordProcessor", "Spreadsheet", "Presentation", "Calendar"}),
    ("Games", {"Game"}),
    ("System", {"System", "Settings", "PackageManager", "Security"}),
    ("Utilities", {"Utility", "Accessories", "FileTools", "Archiving", "Compression"}),
]


def parse_desktop(path):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        cp.read(path, encoding="utf-8")
    except Exception:
        return None
    if not cp.has_section("Desktop Entry"):
        return None
    d = cp["Desktop Entry"]
    if d.get("Type", "Application") != "Application":
        return None
    if d.get("NoDisplay", "false").strip().lower() == "true":
        return None
    if d.get("Hidden", "false").strip().lower() == "true":
        return None
    if "XFCE" in d.get("NotShowIn", ""):
        return None
    name = d.get("Name", "").strip()
    exec_line = d.get("Exec", "").strip()
    if not name or not exec_line:
        return None
    categories = {c.strip() for c in d.get("Categories", "").split(";") if c.strip()}
    if d.get("X-TUI", "false").strip().lower() == "true":
        categories.add("TUI")
    return {
        "name": name,
        "comment": d.get("Comment", "").strip(),
        "generic": d.get("GenericName", "").strip(),
        "keywords": d.get("Keywords", "").replace(";", " "),
        "exec": exec_line,
        "icon": d.get("Icon", "").strip(),
        "terminal": d.get("Terminal", "false").strip().lower() == "true",
        "categories": categories,
        "path": path,
    }


def scan_apps():
    dirs = [
        os.path.join(HOME, ".local/share/applications"),
        os.path.join(HOME, ".local/share/flatpak/exports/share/applications"),
        "/var/lib/flatpak/exports/share/applications",
        "/var/lib/snapd/desktop/applications",
        "/usr/local/share/applications",
        "/usr/share/applications",
    ]
    seen = set()
    apps = []
    for folder in dirs:
        if not os.path.isdir(folder):
            continue
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for filename in names:
            if not filename.endswith(".desktop"):
                continue
            key = filename.lower()
            if key in seen:
                continue
            app = parse_desktop(os.path.join(folder, filename))
            if app:
                seen.add(key)
                app["id"] = filename
                apps.append(app)
    apps.sort(key=lambda a: (0 if a["id"] in PINNED else 1, a["name"].casefold()))
    for app in apps:
        app["haystack"] = " ".join((
            app["name"], app["comment"], app["generic"],
            app["keywords"], app["exec"],
        )).casefold()
    return apps


def app_group(app):
    cats = app["categories"]
    # Steam is both a network client and a game store; keep it under Games.
    if "Game" in cats and "steam" in (app["id"] + " " + app["name"]).lower():
        return "Games"
    for label, members in CATEGORIES:
        if members is None:
            continue
        if cats & members:
            return label
    return "Utilities"


def launch_app(app):
    cmd = re.sub(r"%[fFuUdDnNickvm]", "", app["exec"]).replace("%%", "%").strip()
    try:
        args = shlex.split(cmd)
    except ValueError:
        return "invalid command"
    if not args:
        return "empty command"
    if app["terminal"]:
        return term.launch_terminal(args)
    try:
        subprocess.Popen(args, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as exc:
        return str(exc)
    return None

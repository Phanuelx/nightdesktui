"""Terminal emulator detection and launching for the TUI panel."""
import os
import shutil
import subprocess


def _argv_for(name, args):
    args = list(args)
    if name == "ptyxis":
        return ["ptyxis"] + (["--"] + args if args else [])
    if name == "xfce4-terminal":
        return (["xfce4-terminal", "--disable-server", "-x"] + args
                if args else ["xfce4-terminal"])
    if name in ("gnome-terminal", "kgx"):
        return [name] + (["--"] + args if args else [])
    if name == "konsole":
        return ["konsole"] + (["-e"] + args if args else [])
    if name == "kitty":
        return ["kitty"] + (["--"] + args if args else [])
    if name == "alacritty":
        return ["alacritty"] + (["-e"] + args if args else [])
    if name == "wezterm":
        return ["wezterm", "start"] + (["--"] + args if args else [])
    if name == "foot":
        return ["foot"] + args
    if name == "xterm":
        return ["xterm"] + (["-e"] + args if args else [])
    return [name] + (["--"] + args if args else [])


TERMINALS = [
    "ptyxis", "xfce4-terminal", "gnome-terminal", "kgx", "konsole",
    "kitty", "alacritty", "wezterm", "foot", "xterm",
]


def detect_terminal():
    override = os.environ.get("POLYBAR_TERMINAL", "").strip()
    if override and shutil.which(override):
        return os.path.basename(override)
    for name in TERMINALS:
        if shutil.which(name):
            return name
    return ""


def terminal_argv(args=(), terminal=None):
    name = terminal or detect_terminal() or "ptyxis"
    return _argv_for(name, args)


def launch_terminal(args=(), terminal=None, new_session=True):
    if args and args[0] == "ncdu" and not shutil.which("ncdu"):
        return "ncdu is not installed"
    argv = terminal_argv(args, terminal)
    try:
        subprocess.Popen(argv, start_new_session=new_session,
                         stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    except Exception as exc:
        return str(exc)
    return None

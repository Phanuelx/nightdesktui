"""Small per-view state files for the TUI apps."""
import json
import os

HOME = os.path.expanduser("~")
CACHE_ROOT = os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache")
STATE_DIR = os.environ.get("POLYBAR_TUI_STATE_DIR") or os.path.join(
    CACHE_ROOT, "polybar-tui", "state")


def _path(name):
    return os.path.join(STATE_DIR, name + ".json")


def load(name):
    try:
        with open(_path(name), encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def save(name, data):
    tmp = None
    try:
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        target = _path(name)
        tmp = target + f".{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, target)
        return True
    except OSError:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return False

"""Theme loading and drawing helpers for the TUI apps."""
import curses
import json
import os
import shutil
import subprocess
import unicodedata

HOME = os.path.expanduser("~")
COLORS_JSON = os.path.join(HOME, ".config", "polybar", "colors.json")

DEFAULT_ROLES = {
    "background": "#0d1319",
    "background-alt": "#121a21",
    "surface": "#17222c",
    "surface-hi": "#1e2c39",
    "foreground": "#e6e8ea",
    "foreground-alt": "#aeb8c2",
    "dim": "#7c94ab",
    "separator": "#2f465b",
    "blue": "#96afd9",
    "sky": "#a6e2e7",
    "pink": "#dda6d1",
    "rose": "#dd9488",
    "orange": "#e1b18e",
    "amber": "#e7dda6",
    "green": "#97d8cc",
    "teal": "#a6e2e7",
    "violet": "#cba3dc",
    "magenta": "#cba3dc",
    "red": "#dd9488",
    "cyan": "#a6e2e7",
    "lavender": "#dda6d1",
}

DEFAULT_ANSI = [
    "#0d1319", "#dd9488", "#97d8cc", "#e7dda6",
    "#96afd9", "#cba3dc", "#a6e2e7", "#e6e8ea",
    "#7c94ab", "#dd9488", "#b1e2d9", "#efe8c2",
    "#b0c3e2", "#dda6d1", "#c2ebef", "#ffffff",
]

ROLE_ORDER = [
    "background", "background-alt", "surface", "surface-hi",
    "foreground", "foreground-alt", "dim", "separator",
    "blue", "sky", "pink", "rose", "orange", "amber",
    "green", "teal", "violet", "magenta", "red", "cyan", "lavender",
]

_ANSI16 = [
    (0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0),
    (0, 0, 238), (205, 0, 205), (0, 205, 205), (229, 229, 229),
    (127, 127, 127), (255, 0, 0), (0, 255, 0), (255, 255, 0),
    (92, 92, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255),
]


def _parse_hex(value):
    try:
        value = value.strip().lstrip("#")
        if len(value) == 3:
            value = "".join(ch * 2 for ch in value)
        if len(value) >= 6:
            return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, AttributeError):
        pass
    return (255, 255, 255)


def _xterm_table(ansi_hex):
    table = {}
    for i in range(16):
        try:
            table[i] = _parse_hex(ansi_hex[i])
        except (IndexError, TypeError):
            table[i] = _ANSI16[i]
    levels = (0, 95, 135, 175, 215, 255)
    idx = 16
    for r in levels:
        for g in levels:
            for b in levels:
                table[idx] = (r, g, b)
                idx += 1
    for i in range(232, 256):
        v = 8 + (i - 232) * 10
        table[i] = (v, v, v)
    return table


def _nearest_xterm(rgb, table):
    r, g, b = rgb
    best, best_dist = 7, None
    for idx, (cr, cg, cb) in table.items():
        dr, dg, db = r - cr, g - cg, b - cb
        dist = 2 * dr * dr + 4 * dg * dg + 3 * db * db
        if best_dist is None or dist < best_dist:
            best, best_dist = idx, dist
            if dist == 0:
                break
    return best


class Theme:
    def __init__(self, path=COLORS_JSON):
        self.path = path
        self.data = {}
        try:
            with open(path, encoding="utf-8") as fh:
                self.data = json.load(fh)
        except Exception:
            pass
        roles = dict(DEFAULT_ROLES)
        raw_roles = self.data.get("roles") if isinstance(self.data, dict) else None
        if isinstance(raw_roles, dict):
            roles.update({k: v for k, v in raw_roles.items() if isinstance(v, str)})
        for key in ("background", "foreground", "separator"):
            val = self.data.get(key) if isinstance(self.data, dict) else None
            if isinstance(val, str):
                roles[key] = val
        self.roles = roles
        ansi = self.data.get("ansi") if isinstance(self.data, dict) else None
        self.ansi = ansi if isinstance(ansi, list) and len(ansi) >= 16 else list(DEFAULT_ANSI)
        self._table = _xterm_table(self.ansi)
        self._slots = {}
        self._pairs = {}
        self._next_pair = 1
        self._initialized = False
        self.exact = False

    def init(self):
        if self._initialized:
            return self
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass
        can_exact = (
            curses.has_colors() and curses.can_change_color() and
            curses.COLORS >= 256
        )
        for pos, role in enumerate(ROLE_ORDER):
            rgb = _parse_hex(self.roles.get(role, DEFAULT_ROLES.get(role, "#ffffff")))
            if can_exact:
                slot = 232 + pos
                if slot < curses.COLORS:
                    try:
                        curses.init_color(
                            slot,
                            round(rgb[0] * 1000 / 255),
                            round(rgb[1] * 1000 / 255),
                            round(rgb[2] * 1000 / 255),
                        )
                        self._slots[role] = slot
                        continue
                    except curses.error:
                        pass
            self._slots[role] = _nearest_xterm(rgb, self._table)
        self.exact = can_exact and all(role in self._slots for role in ROLE_ORDER)
        self._initialized = True
        return self

    def idx(self, role):
        if isinstance(role, int):
            return role
        if role in self._slots:
            return self._slots[role]
        return self._slots.get("foreground", 7)

    def attr(self, fg="foreground", bg="background", bold=False, dim=False,
             underline=False, reverse=False, italic=False, blink=False):
        fg_i, bg_i = self.idx(fg), self.idx(bg)
        key = (fg_i, bg_i)
        pair = self._pairs.get(key)
        if pair is None:
            if self._next_pair >= getattr(curses, "COLOR_PAIRS", 256):
                pair = 0
            else:
                try:
                    curses.init_pair(self._next_pair, fg_i, bg_i)
                    pair = self._next_pair
                    self._next_pair += 1
                except curses.error:
                    pair = 0
            self._pairs[key] = pair
        a = curses.color_pair(pair)
        if bold:
            a |= curses.A_BOLD
        if dim:
            a |= curses.A_DIM
        if underline:
            a |= curses.A_UNDERLINE
        if reverse:
            a |= curses.A_REVERSE
        if italic:
            a |= getattr(curses, "A_ITALIC", 0)
        if blink:
            a |= curses.A_BLINK
        return a


def clean_text(text):
    """Replace control characters so a name cannot break the TUI layout."""
    out = []
    for ch in str(text):
        code = ord(ch)
        if ch == "\t":
            out.append(" ")
        elif code < 32 or 127 <= code < 160:
            out.append("?")
        else:
            out.append(ch)
    return "".join(out)


def char_width(ch):
    if unicodedata.combining(ch):
        return 0
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def display_width(text):
    return sum(char_width(ch) for ch in clean_text(text))


def clip(text, width):
    """Cut text to at most width terminal cells."""
    if width <= 0:
        return ""
    out = []
    used = 0
    for ch in clean_text(text):
        cw = char_width(ch)
        if used + cw > width:
            break
        out.append(ch)
        used += cw
    return "".join(out)


def put(scr, y, x, text, attr=0, max_w=None):
    if not text:
        return
    try:
        h, w = scr.getmaxyx()
        if y < 0 or y >= h or x < 0 or x >= w:
            return
        limit = w - x
        if max_w is not None:
            limit = min(limit, max_w)
        if limit <= 0:
            return
        text = clip(str(text), limit)
        if text:
            scr.addnstr(y, x, text, len(text), attr)
    except curses.error:
        pass


def fit(text, width, ellipsis="..."):
    text = clean_text(text)
    if width <= 0:
        return ""
    if display_width(text) <= width:
        return text
    ew = display_width(ellipsis)
    if width <= ew:
        return clip(ellipsis, width)
    return clip(text, width - ew) + ellipsis


def fit_path(path, width, home=HOME):
    shown = path
    if home and (shown == home or shown.startswith(home + os.sep)):
        shown = "~" + shown[len(home):]
    return fit(shown, width)


def get_key(scr):
    """Read a key with get_wch and normalize control/special keys to ints."""
    try:
        ch = scr.get_wch()
    except curses.error:
        return None
    except KeyboardInterrupt:
        return 3
    if isinstance(ch, str):
        if ch == "\x1b":
            return 27
        if ch in ("\n", "\r"):
            return 10
        if ch == "\x7f":
            return 127
        if ch == "\t":
            return 9
        if ch == "\x03":
            return 3
        return ch
    return ch


def read_pid_file(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return int(fh.read().strip())
    except Exception:
        return 0


def pid_matches(pid, needle):
    if pid <= 1:
        return False
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            args = [a.decode("utf-8", "ignore") for a in fh.read().split(b"\0") if a]
    except OSError:
        return False
    if not args:
        return False
    exe = os.path.basename(args[0])
    if exe == needle:
        return True
    if exe.startswith("python") and len(args) > 1:
        return os.path.basename(args[1]) == needle
    return False


def wallpaper_watcher_running():
    pid = read_pid_file(os.path.join(HOME, ".cache", "polybar-wallpaper-theme.lock"))
    return pid_matches(pid, "polybar-wallpaper-theme")


def fill_line(scr, y, x, width, attr):
    if width <= 0:
        return
    put(scr, y, x, " " * width, attr)


def draw_card(scr, theme, y, x, h, w, title, accent="pink",
              bg="surface", focused=False, title_right=None):
    """Draw a rounded themed card. Returns inner (x, y, w, h)."""
    if h < 3 or w < 8:
        return None
    border = theme.attr(accent if focused else "separator", bg)
    fill = theme.attr("surface", bg)
    for row in range(y, y + h):
        put(scr, row, x, " " * w, fill)
    put(scr, y, x, "╭", border)
    put(scr, y, x + 1, "─", border)
    put(scr, y, x + 2, " ", fill)
    tmax = max(1, w - 7)
    ttext = fit(title, tmax)
    put(scr, y, x + 3, ttext, theme.attr(accent, bg, bold=True))
    tx = x + 3 + display_width(ttext)
    put(scr, y, tx, " ", fill)
    tx += 1
    right_text = ""
    if title_right:
        right_text = fit(title_right, max(0, w - 8 - display_width(ttext)))
        rx = x + w - 2 - display_width(right_text)
        if right_text and rx > tx:
            put(scr, y, rx, right_text, theme.attr("dim", bg))
            tx_end = rx - 1
        else:
            tx_end = x + w - 2
    else:
        tx_end = x + w - 2
    if tx_end > tx:
        put(scr, y, tx, "─" * (tx_end - tx), border)
    put(scr, y, x + w - 2, "─", border)
    put(scr, y, x + w - 1, "╮", border)
    for row in range(y + 1, y + h - 1):
        put(scr, row, x, "│", border)
        put(scr, row, x + w - 1, "│", border)
    put(scr, y + h - 1, x, "╰", border)
    put(scr, y + h - 1, x + 1, "─" * (w - 2), border)
    put(scr, y + h - 1, x + w - 1, "╯", border)
    return (x + 2, y + 1, w - 4, h - 2)


def hsize(n, compact=True):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return ""
    if n < 0:
        return ""
    if n < 1024:
        return f"{int(n)}B" if compact else f"{int(n)} B"
    units = ["K", "M", "G", "T", "P"]
    val = n
    unit = "K"
    for u in units:
        val /= 1024.0
        unit = u
        if val < 1024 or u == units[-1]:
            break
    if compact:
        if val >= 100:
            return f"{val:.0f}{unit}"
        if val >= 10:
            return f"{val:.1f}{unit}".replace(".0", "")
        return f"{val:.2f}{unit}".replace(".00", "").replace("0" + unit, unit)
    if val >= 100:
        return f"{val:.0f} {unit}B"
    return f"{val:.1f} {unit}B"


def hsize_gib(n):
    try:
        return f"{n / (1024 ** 3):.1f} GiB"
    except (TypeError, ValueError):
        return "0 GiB"


def progress_bar(fraction, width, full="█", empty="░"):
    if width <= 0:
        return ""
    fraction = max(0.0, min(1.0, fraction))
    filled = int(round(fraction * width))
    return full * filled + empty * (width - filled)


def bar_fraction(frac, width):
    frac = max(0.0, min(1.0, frac))
    return int(round(frac * width))


EXCLUDE_FS = {
    "squashfs", "tmpfs", "devtmpfs", "efivarfs", "overlay", "aufs",
    "proc", "sysfs", "cgroup", "cgroup2", "pstore", "debugfs",
    "tracefs", "securityfs", "autofs", "mqueue", "hugetlbfs",
    "fusectl", "configfs", "binfmt_misc", "rpc_pipefs", "nsfs",
    "ramfs", "iso9660", "udf",
}


def disk_mounts():
    try:
        import psutil
    except Exception:
        return []
    out = []
    seen = set()
    try:
        parts = psutil.disk_partitions(all=False)
    except Exception:
        return []
    for p in parts:
        mp = p.mountpoint
        dev = p.device or ""
        fstype = p.fstype or ""
        if mp in seen:
            continue
        if fstype in EXCLUDE_FS or dev.startswith("/dev/loop"):
            continue
        if not (dev.startswith("/dev/") or mp == "/"):
            continue
        try:
            usage = shutil.disk_usage(mp)
        except OSError:
            continue
        total = usage.total or 0
        used = usage.used
        free = usage.free
        if total <= 0:
            continue
        seen.add(mp)
        out.append({
            "device": dev,
            "mountpoint": mp,
            "fstype": fstype,
            "total": total,
            "used": used,
            "free": free,
            "percent": int(round(used / total * 100)),
        })
    out.sort(key=lambda m: (0 if m["mountpoint"] == "/" else
                            1 if m["mountpoint"].startswith("/boot") else 2,
                            m["mountpoint"]))
    return out


def _flatten_lsblk(devices):
    nodes = []

    def walk(items):
        for item in items or []:
            if not isinstance(item, dict):
                continue
            nodes.append(item)
            walk(item.get("children"))

    walk(devices)
    return nodes


def _lsblk_nodes():
    if not shutil.which("lsblk"):
        return []
    try:
        result = subprocess.run(
            ["lsblk", "-J", "-b", "-o",
             "NAME,PATH,TYPE,FSTYPE,LABEL,SIZE,UUID,MOUNTPOINTS"],
            capture_output=True, text=True, timeout=4, check=False)
        data = json.loads(result.stdout or "{}")
        return _flatten_lsblk(data.get("blockdevices", []))
    except Exception:
        return []


def _node_path(node):
    path = node.get("path") or ""
    if not path and node.get("name"):
        path = "/dev/" + str(node["name"])
    return path


def disk_snapshot():
    """Mounted filesystems plus unmounted filesystem devices for Files."""
    mounts = disk_mounts()
    nodes = _lsblk_nodes()
    labels = {}
    for node in nodes:
        path = _node_path(node)
        label = (node.get("label") or "").strip()
        if path and label:
            labels[path] = label
    for mount in mounts:
        mount["label"] = labels.get(mount["device"], "")
    unmounted = []
    seen = set()
    for node in nodes:
        fstype = (node.get("fstype") or "").strip()
        if not fstype or fstype in EXCLUDE_FS or fstype in ("swap", "crypto_LUKS"):
            continue
        path = _node_path(node)
        if not path.startswith("/dev/") or path.startswith("/dev/loop"):
            continue
        mountpoints = [mp for mp in (node.get("mountpoints") or []) if mp]
        if mountpoints or path in seen:
            continue
        seen.add(path)
        label = (node.get("label") or "").strip() or node.get("name") or path
        try:
            size = int(node.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        unmounted.append({
            "device": path,
            "name": node.get("name") or os.path.basename(path),
            "label": label,
            "fstype": fstype,
            "size": size,
            "uuid": node.get("uuid") or "",
        })
    unmounted.sort(key=lambda d: (d["label"].casefold(), d["device"]))
    return {"mounts": mounts, "unmounted": unmounted}


def _mountpoint_for_device(device):
    for node in _lsblk_nodes():
        if _node_path(node) == device:
            for mountpoint in node.get("mountpoints") or []:
                if mountpoint:
                    return mountpoint
    return ""


def _error_text(result):
    lines = [line.strip() for line in
             ((result.stderr or "") + "\n" + (result.stdout or "")).splitlines()
             if line.strip()]
    if not lines:
        return "command failed"
    message = lines[-1]
    if message.startswith("Error: "):
        message = message[7:]
    return message


def mount_device(device):
    if not shutil.which("udisksctl"):
        return "", "udisksctl is not installed"
    try:
        result = subprocess.run(
            ["udisksctl", "mount", "-b", device],
            capture_output=True, text=True, timeout=25, check=False)
    except Exception as exc:
        return "", str(exc)
    if result.returncode != 0:
        target = _mountpoint_for_device(device)
        if target:
            return target, ""
        return "", _error_text(result)
    target = _mountpoint_for_device(device)
    if not target:
        text = (result.stdout or "").strip()
        if " at " in text:
            target = text.split(" at ", 1)[1].rstrip(".")
    return target, ""


def unmount_device(device):
    if not shutil.which("udisksctl"):
        return False, "udisksctl is not installed"
    try:
        result = subprocess.run(
            ["udisksctl", "unmount", "-b", device],
            capture_output=True, text=True, timeout=25, check=False)
    except Exception as exc:
        return False, str(exc)
    if result.returncode == 0:
        return True, ""
    return False, _error_text(result)


def mount_for_path(path, mounts):
    best = None
    path = os.path.abspath(path)
    for m in mounts:
        mp = m["mountpoint"]
        if path == mp or path.startswith(mp.rstrip("/") + "/"):
            if best is None or len(mp) > len(best["mountpoint"]):
                best = m
    if best is None and mounts:
        return mounts[0]
    return best


def clock_text(now=None):
    import datetime
    now = now or datetime.datetime.now()
    return now.strftime("%a %d %b  %H:%M:%S").lower()


def local_ipv4():
    try:
        import psutil
        import socket
        for name, addrs in psutil.net_if_addrs().items():
            for a in addrs:
                if a.family == socket.AF_INET and not a.address.startswith("127."):
                    return name, a.address
    except Exception:
        pass
    return "", ""

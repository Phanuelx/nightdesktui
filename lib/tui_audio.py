"""WirePlumber/PipeWire helpers for the Night Desk Volume view."""
import re
import shutil
import subprocess

STEP_PERCENT = 5
MAX_VOLUME = 1.5


def have_wpctl():
    return shutil.which("wpctl") is not None


def _run(args, timeout=6):
    try:
        result = subprocess.run(
            ["wpctl"] + list(args), capture_output=True, text=True,
            timeout=timeout)
    except Exception as exc:
        return 1, "", str(exc)
    return result.returncode, result.stdout, result.stderr


def _first_line(text):
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return "wpctl failed"
    message = " ".join(lines[:2])
    if message.startswith("Error: "):
        message = message[7:]
    return message


def _result(rc, out, err):
    if rc == 0:
        return True, ""
    return False, _first_line(err or out)


def parse_status(text):
    """Return audio output sinks and filter sinks with their WirePlumber ids."""
    entries = []
    section = ""
    for line in text.splitlines():
        header = re.search(r"[├└]─\s*([A-Za-z]+):", line)
        if header:
            section = header.group(1)
            continue
        if section not in ("Sinks", "Filters"):
            continue
        match = re.match(
            r"^\s*[│ ]*\s*(\*)?\s*(\d+)\.\s+(.*?)\s*(?:\[(.*?)\])?\s*$",
            line)
        if not match:
            continue
        default_mark, number, name, tag = match.groups()
        tag = (tag or "").strip()
        if section == "Filters" and "Audio/Sink" not in tag:
            continue
        entries.append({
            "id": int(number),
            "name": name.strip(),
            "is_default": bool(default_mark),
            "from_filter": section == "Filters",
        })
    return entries


def parse_volume(text):
    match = re.search(r"Volume:\s*([0-9.]+)", text or "")
    if not match:
        return None, False
    try:
        volume = float(match.group(1))
    except ValueError:
        return None, False
    return max(0.0, min(MAX_VOLUME, volume)), "[MUTED]" in (text or "")


def _default_sink_id():
    rc, out, _err = _run(["inspect", "@DEFAULT_AUDIO_SINK@"], timeout=4)
    if rc != 0:
        return None
    match = re.search(r"^id\s+(\d+),", out, re.M)
    return int(match.group(1)) if match else None


def _node_description(device_id):
    rc, out, _err = _run(["inspect", str(device_id)], timeout=4)
    if rc != 0:
        return ""
    for key in ("node.description", "node.nick", "device.description"):
        match = re.search(
            r'^\s*\*?\s*' + re.escape(key) + r'\s*=\s*"(.*)"\s*$',
            out, re.M)
        if match and match.group(1).strip():
            return match.group(1).strip()
    return ""


def get_volume(device_id):
    rc, out, _err = _run(["get-volume", str(device_id)], timeout=4)
    if rc != 0:
        return None, False
    return parse_volume(out)


def collect_outputs():
    state = {"ok": True, "error": "", "outputs": []}
    if not have_wpctl():
        state["ok"] = False
        state["error"] = "wpctl is not installed (install wireplumber)"
        return state
    rc, out, err = _run(["status"], timeout=6)
    if rc != 0:
        state["ok"] = False
        state["error"] = _first_line(err or out)
        return state
    entries = parse_status(out)
    default_id = _default_sink_id()
    outputs = []
    seen = set()
    for raw in entries:
        device_id = raw["id"]
        if device_id in seen:
            continue
        seen.add(device_id)
        volume, muted = get_volume(device_id)
        if volume is None:
            continue
        name = raw["name"]
        if raw["from_filter"]:
            description = _node_description(device_id)
            if description:
                name = description
        if default_id is not None:
            is_default = device_id == default_id
        else:
            is_default = raw["is_default"]
        outputs.append({
            "id": device_id,
            "name": name,
            "volume": volume,
            "muted": muted,
            "is_default": is_default,
            "from_filter": raw["from_filter"],
        })
    if outputs and not any(item["is_default"] for item in outputs):
        outputs[0]["is_default"] = True
    outputs.sort(key=lambda item: (not item["is_default"], item["name"].casefold()))
    state["outputs"] = outputs
    return state


def set_volume(device_id, delta):
    step = f"{STEP_PERCENT}%+" if delta > 0 else f"{STEP_PERCENT}%-"
    rc, out, err = _run(
        ["set-volume", "-l", f"{MAX_VOLUME:g}", str(device_id), step],
        timeout=5)
    return _result(rc, out, err)


def set_mute(device_id, mode="toggle"):
    rc, out, err = _run(["set-mute", str(device_id), str(mode)], timeout=5)
    return _result(rc, out, err)


def set_default(device_id):
    rc, out, err = _run(["set-default", str(device_id)], timeout=5)
    return _result(rc, out, err)

"""NetworkManager helpers for the Night Desk Wi-Fi view."""
import os
import shutil
import subprocess

NM_ENV = dict(os.environ, LC_ALL="C")


def have_nmcli():
    return shutil.which("nmcli") is not None


def _run(args, timeout=15):
    try:
        result = subprocess.run(
            ["nmcli"] + list(args), capture_output=True, text=True,
            timeout=timeout, env=NM_ENV)
    except Exception as exc:
        return 1, "", str(exc)
    return result.returncode, result.stdout, result.stderr


def split_terse(line):
    """Split a terse (-t) nmcli line on unescaped colons."""
    fields = []
    current = []
    escaped = False
    for ch in line:
        if escaped:
            current.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(ch)
    if escaped:
        current.append("\\")
    fields.append("".join(current))
    return fields


def parse_wifi_list(text):
    networks = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = split_terse(line)
        if len(fields) < 4:
            continue
        in_use = fields[0].strip() == "*"
        ssid = fields[1]
        if not ssid or ssid == "--":
            continue
        try:
            signal = int(fields[2])
        except ValueError:
            signal = 0
        security = fields[3].strip()
        if security == "--":
            security = ""
        previous = networks.get(ssid)
        if (previous is None or (in_use and not previous["in_use"]) or
                (in_use == previous["in_use"] and signal > previous["signal"])):
            networks[ssid] = {
                "ssid": ssid,
                "signal": max(0, min(100, signal)),
                "security": security,
                "in_use": in_use,
            }
    return list(networks.values())


def parse_connection_list(text):
    profiles = []
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = split_terse(line)
        if len(fields) < 4:
            continue
        name, uuid, ctype, device = fields[0], fields[1], fields[2], fields[3]
        if ctype != "802-11-wireless":
            continue
        profiles.append({
            "name": name,
            "uuid": uuid,
            "device": device,
            "ssid": "",
            "key_mgmt": "",
            "autoconnect": True,
        })
    return profiles


def profile_details(uuid):
    rc, out, _err = _run(
        ["-t", "-f",
         "802-11-wireless.ssid,802-11-wireless-security.key-mgmt,"
         "connection.autoconnect",
         "connection", "show", "uuid", uuid],
        timeout=6)
    details = {"ssid": "", "key_mgmt": "", "autoconnect": True}
    if rc != 0:
        return details
    for line in out.splitlines():
        fields = split_terse(line)
        if len(fields) < 2:
            continue
        key, value = fields[0], fields[1]
        if key == "802-11-wireless.ssid":
            details["ssid"] = value
        elif key == "802-11-wireless-security.key-mgmt":
            details["key_mgmt"] = "" if value in ("", "--", "none") else value
        elif key == "connection.autoconnect":
            details["autoconnect"] = value.strip().lower() == "yes"
    return details


def parse_device_status(text):
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = split_terse(line)
        if len(fields) < 4:
            continue
        device, dtype, state, connection = fields[0], fields[1], fields[2], fields[3]
        if dtype == "wifi":
            return device, state, connection if state.startswith("connected") else ""
    return "", "", ""


def build_entries(networks, profiles, active_connection):
    by_ssid = {}
    for profile in profiles:
        ssid = profile.get("ssid")
        if ssid:
            by_ssid.setdefault(ssid, profile)
    entries = []
    seen = set()
    for network in sorted(
            networks,
            key=lambda n: (not n["in_use"], -n["signal"], n["ssid"].casefold())):
        profile = by_ssid.get(network["ssid"])
        active = bool(
            network["in_use"] or
            (profile is not None and profile["name"] == active_connection))
        entries.append({
            "ssid": network["ssid"],
            "name": profile["name"] if profile else network["ssid"],
            "uuid": profile["uuid"] if profile else "",
            "signal": network["signal"],
            "security": network.get("security") or (
                profile.get("key_mgmt", "") if profile else ""),
            "in_use": active,
            "saved": profile is not None,
            "saved_only": False,
            "autoconnect": profile.get("autoconnect", True) if profile else True,
        })
        seen.add(network["ssid"])
    for profile in sorted(
            profiles,
            key=lambda p: ((p.get("ssid") or p["name"]).casefold(), p["name"].casefold())):
        ssid = profile.get("ssid") or profile["name"]
        if ssid in seen:
            continue
        entries.append({
            "ssid": ssid,
            "name": profile["name"],
            "uuid": profile["uuid"],
            "signal": None,
            "security": profile.get("key_mgmt", ""),
            "in_use": profile["name"] == active_connection,
            "saved": True,
            "saved_only": True,
            "autoconnect": profile.get("autoconnect", True),
        })
        seen.add(ssid)
    return entries


def collect_state(rescan=False):
    state = {
        "ok": True,
        "error": "",
        "radio": False,
        "device": "",
        "connection": "",
        "ip": "",
        "networks": [],
        "profiles": [],
        "entries": [],
    }
    if not have_nmcli():
        state["ok"] = False
        state["error"] = "nmcli is not installed (install network-manager)"
        return state
    rc, out, _err = _run(["radio", "wifi"], timeout=5)
    state["radio"] = rc == 0 and out.strip().lower() == "enabled"
    warning = ""
    if rescan:
        rc, _out, err = _run(["device", "wifi", "rescan"], timeout=10)
        if rc != 0:
            warning = _first_line(err)
    rc, out, _err = _run(
        ["-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"],
        timeout=8)
    device, _dstate, connection = parse_device_status(out)
    state["device"] = device
    state["connection"] = connection
    if device:
        rc, out, _err = _run(
            ["-t", "-f", "IP4.ADDRESS", "device", "show", device], timeout=8)
        for line in out.splitlines():
            fields = split_terse(line)
            if len(fields) >= 2 and fields[0].startswith("IP4.ADDRESS"):
                state["ip"] = fields[1].split("/")[0]
                break
    networks = []
    if state["radio"]:
        rc, out, err = _run(
            ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY",
             "device", "wifi", "list", "--rescan", "no"],
            timeout=10)
        if rc == 0:
            networks = parse_wifi_list(out)
        elif not warning:
            warning = _first_line(err)
    profiles = []
    rc, out, _err = _run(
        ["-t", "-f", "NAME,UUID,TYPE,DEVICE", "connection", "show"],
        timeout=8)
    if rc == 0:
        for profile in parse_connection_list(out):
            profile.update(profile_details(profile["uuid"]))
            profiles.append(profile)
    state["networks"] = networks
    state["profiles"] = profiles
    state["entries"] = build_entries(networks, profiles, connection)
    if not state["radio"]:
        warning = ""
    if warning and not state["entries"]:
        state["error"] = warning
    return state


def _first_line(text):
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return "nmcli failed"
    msg = " ".join(lines[:2])
    if msg.startswith("Error: "):
        msg = msg[7:]
    return msg


def _result(rc, out, err):
    if rc == 0:
        return True, ""
    return False, _first_line(err or out)


def connect_network(ssid, uuid="", password=""):
    if uuid:
        args = ["--wait", "30", "connection", "up", "uuid", uuid]
    else:
        args = ["--wait", "30", "device", "wifi", "connect", ssid]
        if password:
            args += ["password", password]
    rc, out, err = _run(args, timeout=35)
    return _result(rc, out, err)


def disconnect_device(device):
    if not device:
        return False, "No Wi-Fi device found"
    rc, out, err = _run(["--wait", "10", "device", "disconnect", device],
                        timeout=15)
    return _result(rc, out, err)


def delete_connection(uuid):
    if not uuid:
        return False, "No saved profile selected"
    rc, out, err = _run(["connection", "delete", "uuid", uuid], timeout=15)
    return _result(rc, out, err)


def modify_connection(uuid, name, ssid, password="", autoconnect=True):
    args = [
        "connection", "modify", "uuid", uuid,
        "connection.id", name,
        "802-11-wireless.ssid", ssid,
        "connection.autoconnect", "yes" if autoconnect else "no",
    ]
    if password:
        args += ["802-11-wireless-security.psk", password]
    rc, out, err = _run(args, timeout=12)
    return _result(rc, out, err)


def set_radio(enabled):
    rc, out, err = _run(["radio", "wifi", "on" if enabled else "off"],
                        timeout=12)
    return _result(rc, out, err)

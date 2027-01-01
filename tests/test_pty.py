import fcntl
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = {
    "files": ("polybar-files-curses", 38, 132, 1.0, "CONTENTS"),
    "dashboard": ("polybar-dashboard-curses", 35, 120, 1.2, "NIGHT DESK"),
    "apps": ("polybar-apps-curses", 32, 84, 0.8, "Applications"),
    "calendar": ("polybar-calendar-curses", 21, 52, 0.9, "Date & Time"),
}


def _drain(fd, seconds):
    end = time.time() + seconds
    out = b""
    while time.time() < end:
        ready, _, _ = select.select([fd], [], [], 0.05)
        if ready:
            try:
                out += os.read(fd, 65536)
            except OSError:
                break
    return out


def _plain(data):
    return re.sub(rb"\x1b(?:\[[0-9;?]*[A-Za-z]|\([A-Z0-9]|[=>])", b"",
                  data).decode("utf-8", "replace")


class PtySmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="nightdesk-pty-")
        cls.empty = os.path.join(cls.home, "empty")
        os.makedirs(cls.empty)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.home, ignore_errors=True)

    def spawn(self, script, rows, cols, args=(), extra_env=None):
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", rows, cols, 0, 0))
        env = dict(os.environ, HOME=self.home,
                   XDG_CACHE_HOME=os.path.join(self.home, ".cache"),
                   TERM="xterm-256color", ESCDELAY="25",
                   LANG="C.UTF-8", LC_ALL="C.UTF-8",
                   DISPLAY="", WAYLAND_DISPLAY="")
        if extra_env:
            env.update(extra_env)
        argv = [os.path.join(ROOT, "bin", script)] + list(args)
        proc = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave,
                                env=env, preexec_fn=os.setsid)
        os.close(slave)
        return proc, master

    def test_views_start_and_quit(self):
        for name, (script, rows, cols, wait, marker) in SCRIPTS.items():
            with self.subTest(view=name):
                args = (self.empty,) if name == "files" else ()
                proc, master = self.spawn(script, rows, cols, args=args)
                try:
                    out = _drain(master, wait)
                    self.assertIsNone(proc.poll(), _plain(out)[-400:])
                    self.assertIn(marker, _plain(out))
                    os.write(master, b"q")
                    out += _drain(master, 0.4)
                    if proc.poll() is None:
                        os.write(master, b"\x1b")
                        _drain(master, 0.3)
                        if proc.poll() is None:
                            os.write(master, b"\x1b")
                    self.assertEqual(proc.wait(timeout=3), 0)
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                        proc.wait(timeout=2)
                    os.close(master)

    def test_wifi_view_with_fake_nmcli(self):
        bin_dir = os.path.join(self.home, "wifi-bin")
        os.makedirs(bin_dir, exist_ok=True)
        fake = os.path.join(bin_dir, "nmcli")
        with open(fake, "w", encoding="utf-8") as fh:
            fh.write("""#!/bin/sh
case "$*" in
  "radio wifi") echo enabled;;
  "device wifi rescan") :;;
  "-t -f DEVICE,TYPE,STATE,CONNECTION device status") echo "wlan0:wifi:connected:Home";;
  "-t -f IP4.ADDRESS device show wlan0") echo "IP4.ADDRESS[1]:192.168.1.20/24";;
  "-t -f IN-USE,SSID,SIGNAL,SECURITY device wifi list --rescan no") printf '*:Home:72:WPA2\n :Cafe:44:WPA2\n';;
  "-t -f NAME,UUID,TYPE,DEVICE connection show") printf 'Home:u-home:802-11-wireless:wlan0\nOld:u-old:802-11-wireless:\n';;
  *"connection show uuid u-home") printf '802-11-wireless.ssid:Home\n802-11-wireless-security.key-mgmt:wpa-psk\nconnection.autoconnect:yes\n';;
  *"connection show uuid u-old") printf '802-11-wireless.ssid:Old\n802-11-wireless-security.key-mgmt:wpa-psk\nconnection.autoconnect:no\n';;
  *) echo ok;;
esac
""")
        os.chmod(fake, 0o755)
        proc, master = self.spawn(
            "polybar-wifi-curses", 30, 88,
            extra_env={"PATH": bin_dir + os.pathsep + os.environ.get("PATH", "")})
        try:
            out = _drain(master, 0.9)
            text = _plain(out)
            self.assertIsNone(proc.poll(), text[-400:])
            self.assertIn("Home", text)
            self.assertIn("Cafe", text)
            self.assertIn("Old", text)
            self.assertIn("Not in range", text)
            os.write(master, b"?")
            out = _drain(master, 0.4)
            self.assertIn("HELP", _plain(out))
            os.write(master, b"q")
            _drain(master, 0.2)
            os.write(master, b"q")
            self.assertEqual(proc.wait(timeout=3), 0)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=2)
            os.close(master)

    def test_volume_view_with_fake_wpctl(self):
        bin_dir = os.path.join(self.home, "volume-bin")
        os.makedirs(bin_dir, exist_ok=True)
        log = os.path.join(self.home, "wpctl.log")
        fake = os.path.join(bin_dir, "wpctl")
        with open(fake, "w", encoding="utf-8") as fh:
            fh.write("""#!/bin/sh
case "$*" in
  "status")
    printf 'PipeWire \'pipewire-0\'\nAudio\n ├─ Sinks:\n │      54. Test Sink [vol: 0.80]\n │      71. Second Sink [vol: 0.50]\n ├─ Filters:\n │  *   35. combined_speakers [Audio/Sink]\n └─ Streams:\n';;
  "inspect @DEFAULT_AUDIO_SINK@") echo "id 35, type PipeWire:Interface:Node";;
  "inspect 35") echo '  * node.description = "All Speakers (Both Monitors)"';;
  "get-volume 35") echo "Volume: 0.45";;
  "get-volume 54") echo "Volume: 0.80";;
  "get-volume 71") echo "Volume: 0.50 [MUTED]";;
  *) echo "$*" >> "$FAKE_WPCTL_LOG"; echo ok;;
esac
""")
        os.chmod(fake, 0o755)
        proc, master = self.spawn(
            "polybar-volume-curses", 27, 84,
            extra_env={"PATH": bin_dir + os.pathsep + os.environ.get("PATH", ""),
                       "FAKE_WPCTL_LOG": log})
        try:
            out = _drain(master, 0.9)
            text = _plain(out)
            self.assertIsNone(proc.poll(), text[-400:])
            self.assertIn("All Speakers (Both Monitors)", text)
            self.assertIn("Test Sink", text)
            self.assertIn("Second Sink", text)
            self.assertIn("default", text)
            os.write(master, b"+")
            out = _drain(master, 0.5)
            with open(log, encoding="utf-8") as fh:
                writes = fh.read()
            self.assertIn("set-volume -l 1.5 35 5%+", writes)
            os.write(master, b"m")
            _drain(master, 0.5)
            with open(log, encoding="utf-8") as fh:
                writes = fh.read()
            self.assertIn("set-mute 35 toggle", writes)
            os.write(master, b"j")
            _drain(master, 0.2)
            os.write(master, b"\r")
            _drain(master, 0.5)
            with open(log, encoding="utf-8") as fh:
                writes = fh.read()
            self.assertIn("set-default 71", writes)
            os.write(master, b"?")
            out = _drain(master, 0.4)
            self.assertIn("HELP", _plain(out))
            os.write(master, b"q")
            _drain(master, 0.2)
            os.write(master, b"q")
            self.assertEqual(proc.wait(timeout=3), 0)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=2)
            os.close(master)

    def test_files_help_stays_open(self):
        proc, master = self.spawn("polybar-files-curses", 38, 132,
                                  args=(self.empty,))
        try:
            _drain(master, 0.8)
            os.write(master, b"?")
            out = _drain(master, 0.5)
            self.assertIn("HELP", _plain(out))
            _drain(master, 0.8)
            self.assertIsNone(proc.poll())
            os.write(master, b"q")
            _drain(master, 0.3)
            self.assertIsNone(proc.poll())
            os.write(master, b"q")
            self.assertEqual(proc.wait(timeout=3), 0)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=2)
            os.close(master)


if __name__ == "__main__":
    unittest.main()

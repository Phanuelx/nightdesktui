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

    def spawn(self, script, rows, cols, args=()):
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", rows, cols, 0, 0))
        env = dict(os.environ, HOME=self.home,
                   XDG_CACHE_HOME=os.path.join(self.home, ".cache"),
                   TERM="xterm-256color", ESCDELAY="25",
                   LANG="C.UTF-8", LC_ALL="C.UTF-8",
                   DISPLAY="", WAYLAND_DISPLAY="")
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

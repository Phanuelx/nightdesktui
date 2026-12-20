import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import tui_ops as ops  # noqa: E402
import tui_state as ts  # noqa: E402
import tui_terminal as term  # noqa: E402


class FakeTask:
    def __init__(self):
        self.cancel = threading.Event()
        self.progress_calls = []

    def progress(self, current, total, status=None):
        self.progress_calls.append((current, total, status))


class OpsTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="nightdesk-ops-")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def make_tree(self):
        src = os.path.join(self.root, "src")
        sub = os.path.join(src, "sub")
        os.makedirs(sub)
        with open(os.path.join(src, "a.txt"), "w", encoding="utf-8") as fh:
            fh.write("alpha")
        with open(os.path.join(sub, "b.bin"), "wb") as fh:
            fh.write(b"x" * 2048)
        os.symlink("a.txt", os.path.join(src, "link"))
        return src

    def test_copy_conflict_policies(self):
        src = self.make_tree()
        dest = os.path.join(self.root, "dest")
        os.makedirs(dest)
        task = FakeTask()
        result = ops.paste_items(task, "copy", [src], dest, "skip")
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["done"], 1)
        with open(os.path.join(dest, "src", "a.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "alpha")
        self.assertTrue(os.path.islink(os.path.join(dest, "src", "link")))

        result = ops.paste_items(task, "copy", [src], dest, "skip")
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["done"], 1)

        result = ops.paste_items(task, "copy", [src], dest, "keep")
        self.assertEqual(result["failed"], [])
        self.assertTrue(os.path.isdir(os.path.join(dest, "src (copy)")))

        with open(os.path.join(dest, "src", "a.txt"), "w", encoding="utf-8") as fh:
            fh.write("changed")
        result = ops.paste_items(task, "copy", [src], dest, "replace")
        self.assertEqual(result["failed"], [])
        with open(os.path.join(dest, "src", "a.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "alpha")

    def test_same_folder_and_inside_itself(self):
        src = self.make_tree()
        file_path = os.path.join(src, "a.txt")
        task = FakeTask()
        result = ops.paste_items(task, "copy", [file_path], src, "skip")
        self.assertIn("same folder", result["failed"][0])
        result = ops.paste_items(task, "copy", [src], os.path.join(src, "sub"), "skip")
        self.assertIn("inside itself", result["failed"][0])

    def test_cut_moves(self):
        src = self.make_tree()
        dest = os.path.join(self.root, "dest")
        os.makedirs(dest)
        task = FakeTask()
        result = ops.paste_items(task, "cut", [src], dest, "skip")
        self.assertEqual(result["moved"], [src])
        self.assertFalse(os.path.exists(src))
        with open(os.path.join(dest, "src", "sub", "b.bin"), "rb") as fh:
            self.assertEqual(fh.read(), b"x" * 2048)

    def test_replace_failure_keeps_original(self):
        dest = os.path.join(self.root, "dest")
        os.makedirs(dest)
        target = os.path.join(dest, "file.txt")
        with open(target, "w", encoding="utf-8") as fh:
            fh.write("original")
        missing = os.path.join(self.root, "missing")
        result = ops.paste_items(FakeTask(), "copy", [missing], dest, "replace")
        self.assertTrue(result["failed"])
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "original")

    def test_replace_copy_failure_keeps_original(self):
        src = os.path.join(self.root, "broken.txt")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write("new")
        dest = os.path.join(self.root, "dest")
        os.makedirs(dest)
        target = os.path.join(dest, "broken.txt")
        with open(target, "w", encoding="utf-8") as fh:
            fh.write("original")
        original = ops.copy_path

        def failing_copy(path, dst, task=None, state=None):
            raise OSError("simulated copy failure")

        ops.copy_path = failing_copy
        try:
            result = ops.paste_items(FakeTask(), "copy", [src], dest, "replace")
        finally:
            ops.copy_path = original
        self.assertIn("simulated copy failure", result["failed"][0])
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "original")
        self.assertFalse(any(n.startswith(".broken.txt.nightdesk") for n in os.listdir(dest)))

    def test_long_filename_replace_uses_short_staging_name(self):
        name = "x" * 240 + ".txt"
        src = os.path.join(self.root, "src-long")
        dest = os.path.join(self.root, "dest-long")
        os.makedirs(src)
        os.makedirs(dest)
        with open(os.path.join(src, name), "w", encoding="utf-8") as fh:
            fh.write("new")
        with open(os.path.join(dest, name), "w", encoding="utf-8") as fh:
            fh.write("old")
        result = ops.paste_items(FakeTask(), "copy", [os.path.join(src, name)],
                                 dest, "replace")
        self.assertEqual(result["failed"], [])
        with open(os.path.join(dest, name), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "new")

    def test_cut_inside_itself_rejected(self):
        src = self.make_tree()
        task = FakeTask()
        result = ops.paste_items(task, "cut", [src], os.path.join(src, "sub"), "skip")
        self.assertIn("inside itself", result["failed"][0])
        self.assertTrue(os.path.isdir(src))

    def test_cancelled_before_start(self):
        src = self.make_tree()
        dest = os.path.join(self.root, "dest")
        os.makedirs(dest)
        task = FakeTask()
        task.cancel.set()
        result = ops.paste_items(task, "copy", [src], dest, "keep")
        self.assertTrue(result["cancelled"])
        self.assertEqual(result["done"], 0)
        self.assertEqual(os.listdir(dest), [])

    def test_trash_fallback_per_item(self):
        paths = []
        for i in range(3):
            path = os.path.join(self.root, f"f{i}.txt")
            open(path, "w").close()
            paths.append(path)
        calls = []

        def fake_gio(batch, task=None):
            calls.append(list(batch))
            if len(batch) > 1:
                raise RuntimeError("batch rejected")
            if batch[0].endswith("f1.txt"):
                raise RuntimeError("permission denied")

        original = ops._gio_trash
        ops._gio_trash = fake_gio
        try:
            result = ops.trash_items(FakeTask(), paths)
        finally:
            ops._gio_trash = original
        self.assertEqual(len(result["trashed"]), 2)
        self.assertEqual(len(result["failed"]), 1)
        self.assertIn("permission denied", result["failed"][0])
        self.assertTrue(calls and len(calls[0]) == 3)


class StateAndTerminalTests(unittest.TestCase):
    def test_state_roundtrip(self):
        tmp = tempfile.mkdtemp(prefix="nightdesk-state-")
        old = ts.STATE_DIR
        ts.STATE_DIR = tmp
        try:
            self.assertEqual(ts.load("files"), {})
            self.assertTrue(ts.save("files", {"cwd": "/tmp"}))
            self.assertEqual(ts.load("files"), {"cwd": "/tmp"})
            self.assertFalse(os.path.exists(os.path.join(tmp, "files.json.tmp")))
        finally:
            ts.STATE_DIR = old
            shutil.rmtree(tmp, ignore_errors=True)

    def test_terminal_argv(self):
        self.assertEqual(term.terminal_argv(["echo", "hi"], "ptyxis"),
                         ["ptyxis", "--", "echo", "hi"])
        self.assertEqual(term.terminal_argv([], "ptyxis"), ["ptyxis"])
        self.assertEqual(term.terminal_argv(["echo", "hi"], "xfce4-terminal"),
                         ["xfce4-terminal", "--disable-server", "-x", "echo", "hi"])
        self.assertEqual(term.terminal_argv(["echo", "hi"], "gnome-terminal"),
                         ["gnome-terminal", "--", "echo", "hi"])
        self.assertEqual(term.terminal_argv(["echo", "hi"], "alacritty"),
                         ["alacritty", "-e", "echo", "hi"])
        self.assertEqual(term.terminal_argv(["echo", "hi"], "xterm"),
                         ["xterm", "-e", "echo", "hi"])
        self.assertEqual(term.terminal_argv(["ncdu", "/tmp"], "kitty"),
                         ["kitty", "--", "ncdu", "/tmp"])
        from unittest import mock
        with mock.patch.dict(os.environ, {"POLYBAR_TERMINAL": "/usr/bin/kitty"}):
            with mock.patch("shutil.which", return_value="/usr/bin/kitty"):
                self.assertEqual(term.detect_terminal(), "kitty")
        with mock.patch.dict(os.environ, {"POLYBAR_TERMINAL": "st"}):
            with mock.patch("shutil.which", return_value="/usr/bin/st"):
                self.assertEqual(term.terminal_argv(["echo", "hi"]),
                                 ["st", "--", "echo", "hi"])


if __name__ == "__main__":
    unittest.main()

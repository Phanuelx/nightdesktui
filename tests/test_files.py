import importlib.machinery
import importlib.util
import json
import os
import shutil
import stat
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="nightdesk-home-")
os.environ["HOME"] = TMP
os.environ["XDG_CACHE_HOME"] = os.path.join(TMP, ".cache")
os.environ["POLYBAR_TUI_STATE_DIR"] = os.path.join(TMP, "state")
sys.path.insert(0, os.path.join(ROOT, "lib"))

loader = importlib.machinery.SourceFileLoader(
    "nightdesk_files", os.path.join(ROOT, "bin", "polybar-files-curses"))
spec = importlib.util.spec_from_loader("nightdesk_files", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)


def wait_for(predicate, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


class FilesTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="nightdesk-files-")
        self.good = os.path.join(self.work, "good")
        os.makedirs(os.path.join(self.good, "sub"))
        for name in ("a.txt", "b.txt"):
            with open(os.path.join(self.good, name), "w", encoding="utf-8") as fh:
                fh.write(name)
        with open(os.path.join(self.good, "sub", "c.txt"), "w", encoding="utf-8") as fh:
            fh.write("c")
        self.empty = os.path.join(self.work, "empty")
        os.makedirs(self.empty)
        self.locked = os.path.join(self.work, "locked")
        os.makedirs(self.locked)
        os.chmod(self.locked, 0)
        self.old_state_dir = fm.ts.STATE_DIR
        fm.ts.STATE_DIR = os.path.join(self.work, "state")

    def tearDown(self):
        fm.ts.STATE_DIR = self.old_state_dir
        os.chmod(self.locked, 0o755)
        shutil.rmtree(self.work, ignore_errors=True)

    def make(self, start):
        manager = fm.FileManager(start_path=start)
        self.assertTrue(wait_for(lambda: (manager._poll_background(), not manager.scanning)[1]))
        return manager

    def test_scan_rollback_and_empty(self):
        manager = self.make(self.good)
        self.assertEqual([e.name for e in manager.entries],
                         ["..", "sub", "a.txt", "b.txt"])
        manager.selected = 2
        manager.toggle_multi()
        before = ([e.path for e in manager.entries], set(manager.multi), list(manager.back))
        self.assertFalse(manager.navigate_to(self.locked))
        self.assertEqual(manager.cwd, self.good)
        self.assertEqual(([e.path for e in manager.entries], manager.multi, manager.back), before)
        self.assertEqual(manager.msg_role, "red")
        self.assertIn("Cannot open folder", manager.msg)
        empty = self.make(self.empty)
        self.assertEqual([e.name for e in empty.entries], [".."])
        self.assertEqual(sum(1 for e in empty.entries if not e.is_parent), 0)

    def test_go_up_selects_previous_folder(self):
        manager = self.make(self.good)
        manager.navigate_to(os.path.join(self.good, "sub"))
        self.assertTrue(wait_for(lambda: (manager._poll_background(), not manager.scanning)[1]))
        self.assertEqual(manager.current_entry().name, "c.txt")
        manager.go_up()
        self.assertTrue(wait_for(lambda: (manager._poll_background(), not manager.scanning)[1]))
        self.assertEqual(manager.current_entry().name, "sub")

    def test_state_restore(self):
        manager = self.make(self.good)
        a_path = os.path.join(self.good, "a.txt")
        manager.filter_query = "txt"
        manager.refresh(select_first=True)
        self.assertTrue(wait_for(lambda: (manager._poll_background(), not manager.scanning)[1]))
        manager.show_hidden = True
        manager.sort_key = "size"
        manager.sort_reverse = True
        manager.clipboard = {"op": "copy", "paths": [a_path]}
        manager.multi = set()
        manager.selected = [i for i, e in enumerate(manager.entries) if e.name == "a.txt"][0]
        manager.toggle_multi()
        manager._maybe_save_state(force=True)

        restored = fm.FileManager()
        self.assertTrue(wait_for(lambda: (restored._poll_background(), not restored.scanning)[1]))
        self.assertEqual(restored.cwd, self.good)
        self.assertEqual(restored.filter_query, "txt")
        self.assertTrue(restored.show_hidden)
        self.assertEqual((restored.sort_key, restored.sort_reverse), ("size", True))
        self.assertEqual(restored.clipboard, {"op": "copy", "paths": [a_path]})
        self.assertEqual(restored.multi, {a_path})
        self.assertEqual(restored.current_entry().name, "a.txt")

    def test_selection_moves_to_next_item_after_removal(self):
        manager = self.make(self.good)
        manager.selected = [i for i, e in enumerate(manager.entries)
                            if e.name == "a.txt"][0]
        os.unlink(os.path.join(self.good, "a.txt"))
        manager.refresh(select_first=False)
        self.assertTrue(wait_for(lambda: (manager._poll_background(), not manager.scanning)[1]))
        self.assertEqual(manager.current_entry().name, "b.txt")

    def test_explicit_path_ignores_saved_filter_and_multi(self):
        saved = {
            "cwd": self.good,
            "filter_query": "zzz",
            "multi": [os.path.join(self.good, "a.txt")],
            "selected_path": os.path.join(self.good, "a.txt"),
            "focus": "places",
        }
        self.assertTrue(fm.ts.save("files", saved))
        manager = self.make(self.good)
        self.assertEqual(manager.filter_query, "")
        self.assertEqual(manager.multi, set())
        self.assertEqual(manager.focus, "files")
        self.assertIn("a.txt", [e.name for e in manager.entries])

    def test_invalid_start_path(self):
        manager = self.make(os.path.join(self.work, "missing"))
        self.assertEqual(manager.cwd, TMP)
        self.assertIn("Not a folder", manager.msg)

    def test_context_menu_targets_clicked_item(self):
        manager = self.make(self.good)
        idx_a = [i for i, e in enumerate(manager.entries) if e.name == "a.txt"][0]
        idx_b = [i for i, e in enumerate(manager.entries) if e.name == "b.txt"][0]
        manager.selected = idx_a
        manager.toggle_multi()
        manager.selected = idx_b
        manager.open_context_menu(5, 5, idx_b)
        labels = [label for label, _ in manager.menu["items"]]
        self.assertIn("Copy", labels)
        self.assertIn("Cut", labels)
        self.assertIn("Copy path", labels)
        captured = []
        manager.copy_to_clipboard = lambda text: (captured.append(text), True)[1]
        manager.copy_paths = lambda paths=None: captured.append("\n".join(paths or []))
        cb = dict(manager.menu["items"])["Copy path"]
        manager.menu = None
        cb()
        self.assertEqual(captured[-1], os.path.join(self.good, "b.txt"))
        manager.multi = {os.path.join(self.good, "a.txt"),
                         os.path.join(self.good, "b.txt")}
        manager.selected = idx_a
        manager.open_context_menu(5, 5, idx_a)
        labels = [label for label, _ in manager.menu["items"]]
        self.assertIn("Copy path (2)", labels)
        self.assertIn("Move to Trash (2)", labels)

    def test_preview_is_async_and_safe(self):
        fifo = os.path.join(self.work, "pipe")
        os.mkfifo(fifo)
        st = os.lstat(fifo)
        entry = fm.Entry("pipe", fifo, False, False, st.st_size, st.st_mtime, st.st_mode)
        manager = self.make(self.empty)
        first = manager.preview_data(entry)
        self.assertEqual(first["kind"], "loading")
        self.assertTrue(wait_for(lambda: (manager._poll_background(),
                                          manager.preview_data(entry).get("kind") == "special")[1]))
        big = os.path.join(self.work, "big.txt")
        with open(big, "w", encoding="utf-8") as fh:
            fh.write("a" * 50000)
        st = os.lstat(big)
        entry = fm.Entry("big.txt", big, False, False, st.st_size, st.st_mtime, st.st_mode)
        manager.preview_data(entry)
        self.assertTrue(wait_for(lambda: (manager._poll_background(),
                                          manager.preview_data(entry).get("kind") == "text")[1]))
        data = manager.preview_cache[next(reversed(manager.preview_cache))]
        self.assertEqual(len(data["lines"][0]), fm.PREVIEW_LINE_CHARS)

    def test_preview_cache_bound(self):
        manager = self.make(self.empty)
        for i in range(40):
            path = os.path.join(self.good, f"f{i}.txt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("x")
            st = os.lstat(path)
            entry = fm.Entry(f"f{i}.txt", path, False, False, st.st_size,
                             st.st_mtime, st.st_mode)
            key = (entry.path, entry.mtime, entry.size, entry.is_dir,
                   entry.is_link, entry.is_parent, manager.show_hidden, entry.mode)
            manager.preview_data(entry)
            self.assertTrue(wait_for(
                lambda key=key: (manager._poll_background(),
                                 key in manager.preview_cache)[1]))
        self.assertEqual(len(manager.preview_cache), fm.PREVIEW_CACHE_SIZE)

    def test_clipboard_copy_async_message(self):
        manager = self.make(self.good)
        original = fm.ops.write_clipboard
        fm.ops.write_clipboard = lambda text: True
        try:
            manager.copy_paths([os.path.join(self.good, "a.txt")])
            self.assertTrue(wait_for(lambda: (manager._poll_background(),
                                              not manager.clip_pending)[1]))
        finally:
            fm.ops.write_clipboard = original
        self.assertEqual(manager.msg, "Copied 1 path to clipboard")
        self.assertEqual(manager.msg_role, "green")

    def test_icon_uses_entry_mode(self):
        self.assertEqual(fm.icon_and_role("x", False, False, False, 0o100755)[0], "\uf120")
        self.assertEqual(fm.icon_and_role("x", False, False, False, 0o100644)[0], "\uf15b")


if __name__ == "__main__":
    unittest.main()

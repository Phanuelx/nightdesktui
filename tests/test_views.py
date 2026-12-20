import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="nightdesk-views-")
os.environ["HOME"] = TMP
os.environ["XDG_CACHE_HOME"] = os.path.join(TMP, ".cache")
os.environ["POLYBAR_TUI_STATE_DIR"] = os.path.join(TMP, "state")
sys.path.insert(0, os.path.join(ROOT, "lib"))

import tui_state as ts  # noqa: E402


def load_script(name, filename):
    path = os.path.join(ROOT, "bin", filename)
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


apps = load_script("nightdesk_apps", "polybar-apps-curses")
calendar = load_script("nightdesk_calendar", "polybar-calendar-curses")


class ViewStateTests(unittest.TestCase):
    def setUp(self):
        self.old_state_dir = ts.STATE_DIR
        ts.STATE_DIR = tempfile.mkdtemp(prefix="nightdesk-view-state-")

    def tearDown(self):
        ts.STATE_DIR = self.old_state_dir
        shutil.rmtree(ts.STATE_DIR, ignore_errors=True)

    def test_apps_state_roundtrip(self):
        launcher = apps.Launcher()
        if len(launcher.categories) < 2:
            self.skipTest("only one application category available")
        category = launcher.categories[1][0]
        launcher.category = category
        launcher.query = "a"
        launcher.refresh()
        if not launcher.filtered:
            launcher.query = ""
            launcher.refresh()
        self.assertTrue(launcher.filtered)
        launcher.selected = min(1, len(launcher.filtered) - 1)
        selected_id = launcher.filtered[launcher.selected]["id"]
        launcher._maybe_save_state(force=True)

        restored = apps.Launcher()
        self.assertEqual(restored.category, category)
        self.assertEqual(restored.query, launcher.query)
        if restored.filtered:
            self.assertEqual(restored.filtered[restored.selected]["id"], selected_id)

    def test_calendar_state_roundtrip(self):
        panel = calendar.CalendarPanel()
        panel.year, panel.month = 2024, 2
        panel._maybe_save_state(force=True)
        restored = calendar.CalendarPanel()
        self.assertEqual((restored.year, restored.month), (2024, 2))
        self.assertTrue(ts.save("calendar", {"year": "bad", "month": 99}))
        fallback = calendar.CalendarPanel()
        self.assertTrue(1900 <= fallback.year <= 2200)
        self.assertTrue(1 <= fallback.month <= 12)

    def test_calendar_home_resets_to_today(self):
        panel = calendar.CalendarPanel()
        import datetime
        today = datetime.date.today()
        panel.year, panel.month = today.year - 1, 1
        panel._maybe_save_state(force=True)
        restored = calendar.CalendarPanel()
        self.assertEqual((restored.year, restored.month), (today.year - 1, 1))


if __name__ == "__main__":
    unittest.main()

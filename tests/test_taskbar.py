import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import tui_taskbar as taskbar  # noqa: E402


WINDOWS = [
    {"id": "0x1", "class": "ptyxis", "title": "Terminal", "minimized": False},
    {"id": "0x2", "class": "firefox", "title": "Browser", "minimized": False},
    {"id": "0x3", "class": "Thunar", "title": "Files", "minimized": True},
    {"id": "0x4", "class": "Code", "title": "Editor", "minimized": False},
    {"id": "0x5", "class": "Spotify", "title": "Music", "minimized": False},
    {"id": "0x6", "class": "Steam", "title": "Games", "minimized": False},
    {"id": "0x7", "class": "Unknown", "title": "Something", "minimized": False},
    {"id": "0x8", "class": "Discord", "title": "Chat", "minimized": False},
]


class TaskbarTests(unittest.TestCase):
    def test_icons_by_class(self):
        self.assertEqual(taskbar.icon_for("ptyxis"), "\uf120")
        self.assertEqual(taskbar.icon_for("Firefox"), "\uf0ac")
        self.assertEqual(taskbar.icon_for("Thunar"), "\uf07b")
        self.assertEqual(taskbar.icon_for("Code"), "\uf120")
        self.assertEqual(taskbar.icon_for("Unknown"), taskbar.ICON_WINDOW)

    def test_parse_colors(self):
        colors = taskbar.parse_colors(
            "C_PINK='#112233'\nC_DIM=\"#445566\"\nC_SEP=#778899\n")
        self.assertEqual(colors["pink"], "#112233")
        self.assertEqual(colors["dim"], "#445566")
        self.assertEqual(colors["separator"], "#778899")
        self.assertEqual(colors["green"], taskbar.DEFAULT_COLORS["green"])

    def test_empty_render(self):
        self.assertEqual(taskbar.render([], None, command="/tmp/taskbar"), "")

    def test_fixed_width_and_overflow(self):
        output = taskbar.render(WINDOWS, "0x1", command="/tmp/taskbar")
        self.assertEqual(output.count("%{T4}"), 5)
        self.assertIn("+3", output)
        self.assertIn("/tmp/taskbar minimize 0x1", output)
        self.assertIn("/tmp/taskbar focus 0x2", output)
        self.assertIn("/tmp/taskbar focus 0x6", output)
        self.assertNotIn("focus 0x7", output)
        self.assertNotIn("focus 0x8", output)
        self.assertNotIn("Terminal", output)
        self.assertNotIn("Firefox", output)

    def test_active_window_replaces_last_visible(self):
        output = taskbar.render(WINDOWS, "0x8", command="/tmp/taskbar")
        self.assertEqual(output.count("%{T4}"), 5)
        self.assertIn("%{A1:/tmp/taskbar minimize 0x8:}", output)
        self.assertIn("%{A1:/tmp/taskbar focus 0x4:}", output)
        self.assertNotIn("%{A1:/tmp/taskbar focus 0x6:", output)
        self.assertIn("%{A1:/tmp/taskbar focus 0x5:}%{F#7d98b0} +3", output)

    def test_minimized_and_active_styles(self):
        output = taskbar.render(WINDOWS[:3], "0x1",
                                command="/tmp/taskbar")
        self.assertIn("%{F#dda6d1}%{B#1e2c39}", output)
        self.assertIn("%{F#7d98b0}", output)
        self.assertNotIn("hidden", output)

    def test_selection_keeps_all_hidden_reachable(self):
        visible, hidden = taskbar.select_visible(WINDOWS, "0x8")
        self.assertEqual(len(visible), taskbar.MAX_VISIBLE)
        self.assertEqual(visible[-1]["id"], "0x8")
        self.assertEqual(hidden[0]["id"], "0x5")
        self.assertEqual({w["id"] for w in visible + hidden},
                         {w["id"] for w in WINDOWS})


if __name__ == "__main__":
    unittest.main()

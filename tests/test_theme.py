import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import tui_theme as tt  # noqa: E402


def _luminance(value):
    value = value.lstrip("#")
    channels = [int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    channels = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


class ThemeTests(unittest.TestCase):
    def test_display_width(self):
        self.assertEqual(tt.display_width("abc"), 3)
        self.assertEqual(tt.display_width("中文"), 4)
        self.assertEqual(tt.display_width("e\u0301"), 1)
        self.assertEqual(tt.display_width("\uf07b"), 1)
        self.assertEqual(tt.display_width("a\nb"), 3)
        self.assertEqual(tt.clip("a\tb\x1bc", 10), "a b?c")
        self.assertEqual(tt.fit("x\ty", 10), "x y")

    def test_clip_and_fit(self):
        self.assertEqual(tt.clip("a中b", 3), "a中")
        self.assertEqual(tt.clip("abcdef", 0), "")
        self.assertEqual(tt.fit("abcdef", 4), "a...")
        self.assertEqual(tt.fit("中文", 4), "中文")
        self.assertLessEqual(tt.display_width(tt.fit("中文测试", 5)), 5)
        self.assertEqual(tt.fit_path("/home/demo/projects", 20, home="/home/demo"),
                         "~/projects")

    def test_dim_contrast(self):
        dim = tt.DEFAULT_ROLES["dim"]
        for background in ("background", "surface", "surface-hi"):
            bg = tt.DEFAULT_ROLES[background]
            a, b = _luminance(dim), _luminance(bg)
            ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
            self.assertGreaterEqual(ratio, 4.5, background)
        self.assertEqual(tt.DEFAULT_ANSI[8], dim)

    def test_theme_fallback_without_file(self):
        tmp = tempfile.mkdtemp(prefix="nightdesk-theme-")
        try:
            theme = tt.Theme(path=os.path.join(tmp, "missing.json"))
            self.assertEqual(theme.roles["dim"], tt.DEFAULT_ROLES["dim"])
            self.assertEqual(theme.ansi[8], tt.DEFAULT_ANSI[8])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_pid_validation(self):
        self.assertFalse(tt.pid_matches(1, "polybar-tui"))
        self.assertFalse(tt.pid_matches(os.getpid(), "polybar-tui"))
        self.assertTrue(tt.pid_matches(os.getpid(), os.path.basename(sys.executable)))


if __name__ == "__main__":
    unittest.main()

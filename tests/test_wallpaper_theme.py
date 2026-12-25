import importlib.machinery
import importlib.util
import os
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_theme_module(home):
    old_home = os.environ.get("HOME")
    os.environ["HOME"] = home
    try:
        path = os.path.join(ROOT, "bin", "polybar-wallpaper-theme")
        loader = importlib.machinery.SourceFileLoader("nightdesk_wallpaper_theme", path)
        spec = importlib.util.spec_from_loader("nightdesk_wallpaper_theme", loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        if old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old_home


class TerminalPaletteTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="nightdesk-palette-")
        os.makedirs(os.path.join(
            self.home, ".local", "share", "org.gnome.Ptyxis"))

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def test_ptyxis_palette_written_from_roles(self):
        module = load_theme_module(self.home)
        colors = dict(module.FALLBACK)
        ansi = [
            colors["background"], colors["red"], colors["green"],
            colors["amber"], colors["blue"], colors["magenta"],
            colors["cyan"], colors["foreground"], colors["dim"],
            colors["rose"], "#a8e6cf", "#ffe0a3", "#a9c7ff",
            colors["pink"], "#b5e8f5", "#ffffff",
        ]
        module.write_ptyxis_palette(colors, ansi)
        path = os.path.join(
            self.home, ".local", "share", "org.gnome.Ptyxis",
            "palettes", "Night Desk.palette")
        self.assertTrue(os.path.isfile(path))
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("Name=Night Desk", text)
        self.assertIn("Background=#000000", text)
        self.assertIn("Color0=#000000", text)
        self.assertIn("TitlebarBackground=" + colors["surface"].upper(), text)
        self.assertIn("Color13=" + colors["pink"].upper(), text)
        self.assertIn("Color15=#FFFFFF", text)

    def test_ptyxis_palette_skipped_without_ptyxis_dir(self):
        shutil.rmtree(os.path.join(
            self.home, ".local", "share", "org.gnome.Ptyxis"))
        module = load_theme_module(self.home)
        module.write_ptyxis_palette(dict(module.FALLBACK),
                                    ["#000000"] * 16)
        self.assertFalse(os.path.exists(os.path.join(
            self.home, ".local", "share", "org.gnome.Ptyxis")))


if __name__ == "__main__":
    unittest.main()

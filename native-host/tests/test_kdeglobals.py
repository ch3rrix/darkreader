import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from kde_colors_host import (  # noqa: E402
    kdeglobals_layers,
    load_kdeglobals,
    parse_color,
    parse_ini,
    read_scheme,
)

# Trimmed from a real Plasma 6 dark ~/.config/kdeglobals.
FIXTURE = """\
# comment
[Colors:Button]
BackgroundNormal=30,47,50
ForegroundNormal=239,255,255

[Colors:Header][Inactive]
BackgroundNormal=21,38,40

[Colors:Selection]
BackgroundNormal=6,101,101
ForegroundNormal=255,255,255

[Colors:View]
BackgroundNormal=9,25,26
ForegroundNormal[$e]=239,255,255

[Colors:Window]
BackgroundNormal=21,38,40
ForegroundNormal=239,255,255

[General]
AccentColor=1,135,134
"""


class ParseTests(unittest.TestCase):
    def test_read_scheme_dark_fixture(self):
        scheme = read_scheme(parse_ini(FIXTURE))
        self.assertEqual(scheme["view"], {"bg": "#09191a", "fg": "#efffff"})
        self.assertEqual(scheme["window"], {"bg": "#152628", "fg": "#efffff"})
        self.assertEqual(scheme["selection"], {"bg": "#066565", "fg": "#ffffff"})
        self.assertEqual(scheme["button"]["bg"], "#1e2f32")

    def test_nested_group_name(self):
        ini = parse_ini(FIXTURE)
        self.assertEqual(ini["Colors:Header][Inactive"]["BackgroundNormal"], "21,38,40")

    def test_parse_color_forms(self):
        self.assertEqual(parse_color("9,25,26"), "#09191a")
        self.assertEqual(parse_color("9,25,26,255"), "#09191a")
        self.assertEqual(parse_color(" 9, 25, 26 "), "#09191a")
        self.assertEqual(parse_color("#09191A"), "#09191a")
        self.assertIsNone(parse_color("abc"))
        self.assertIsNone(parse_color("300,0,0"))
        self.assertIsNone(parse_color(""))

    def test_fallbacks(self):
        ini = parse_ini(
            "[Colors:View]\nBackgroundNormal=9,25,26\nForegroundNormal=239,255,255\n"
            "[General]\nAccentColor=1,135,134\n"
        )
        scheme = read_scheme(ini)
        view = {"bg": "#09191a", "fg": "#efffff"}
        self.assertEqual(scheme["window"], view)
        self.assertEqual(scheme["button"], view)
        self.assertEqual(scheme["selection"], {"bg": "#018786", "fg": "#efffff"})

    def test_missing_view_is_error(self):
        self.assertEqual(read_scheme({}), {"error": "kdeglobals has no [Colors:View] colors"})

    def test_view_with_garbage_is_error(self):
        ini = parse_ini("[Colors:View]\nBackgroundNormal=oops\nForegroundNormal=1,2,3\n")
        self.assertEqual(read_scheme(ini), {"error": "kdeglobals has no [Colors:View] colors"})


class LayerTests(unittest.TestCase):
    def test_layers_honour_xdg_config_home(self):
        self.assertEqual(
            kdeglobals_layers({"XDG_CONFIG_HOME": "/x"}),
            ["/etc/xdg/kdeglobals", "/x/kdedefaults/kdeglobals", "/x/kdeglobals"],
        )
        self.assertEqual(
            kdeglobals_layers({"HOME": "/h"}),
            ["/etc/xdg/kdeglobals", "/h/.config/kdedefaults/kdeglobals", "/h/.config/kdeglobals"],
        )

    def test_layers_later_wins(self):
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, "a")
            b = os.path.join(d, "b")
            with open(a, "w") as f:
                f.write("[Colors:View]\nBackgroundNormal=1,1,1\nForegroundNormal=2,2,2\n")
            with open(b, "w") as f:
                f.write("[Colors:View]\nBackgroundNormal=3,3,3\n")
            ini = load_kdeglobals([a, os.path.join(d, "missing"), b])
            self.assertEqual(ini["Colors:View"], {"BackgroundNormal": "3,3,3", "ForegroundNormal": "2,2,2"})

    def test_unreadable_layer_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            locked = os.path.join(d, "locked")
            good = os.path.join(d, "good")
            with open(locked, "w") as f:
                f.write("[Colors:View]\nBackgroundNormal=1,1,1\n")
            os.chmod(locked, 0)
            with open(good, "w") as f:
                f.write("[Colors:View]\nBackgroundNormal=3,3,3\nForegroundNormal=2,2,2\n")
            ini = load_kdeglobals([locked, good])
            self.assertEqual(ini["Colors:View"]["BackgroundNormal"], "3,3,3")

    def test_only_unreadable_layers_is_error(self):
        with tempfile.TemporaryDirectory() as d:
            locked = os.path.join(d, "locked")
            with open(locked, "w") as f:
                f.write("[Colors:View]\n")
            os.chmod(locked, 0)
            with self.assertRaises(PermissionError):
                load_kdeglobals([locked])

    def test_non_utf8_bytes_are_tolerated(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "kdeglobals")
            with open(path, "wb") as f:
                f.write(b"[General]\nfont=Caf\xe9\n[Colors:View]\nBackgroundNormal=9,25,26\nForegroundNormal=239,255,255\n")
            ini = load_kdeglobals([path])
            self.assertEqual(read_scheme(ini)["view"]["bg"], "#09191a")

    def test_no_files_is_error(self):
        self.assertIsNone(load_kdeglobals(["/nonexistent/kdeglobals"]))


if __name__ == "__main__":
    unittest.main()

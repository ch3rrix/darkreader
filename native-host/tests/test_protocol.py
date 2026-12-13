import json
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from kde_colors_host import VIEW_ERROR, Watcher, encode_message, load_kdeglobals  # noqa: E402

DARK = "[Colors:View]\nBackgroundNormal=9,25,26\nForegroundNormal=239,255,255\n"
LIGHT = "[Colors:View]\nBackgroundNormal=255,255,255\nForegroundNormal=35,38,41\n"


class EncodeTests(unittest.TestCase):
    def test_encode_message(self):
        self.assertEqual(encode_message({"a": 1}), b'\x07\x00\x00\x00{"a":1}')

    def test_encode_message_utf8_length(self):
        data = encode_message({"m": "ё"})
        (length,) = struct.unpack("<I", data[:4])
        self.assertEqual(length, len(data) - 4)
        self.assertEqual(json.loads(data[4:].decode("utf-8")), {"m": "ё"})


class WatcherTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "kdeglobals")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, text, mtime=None):
        with open(self.path, "w") as f:
            f.write(text)
        if mtime is not None:
            os.utime(self.path, (mtime, mtime))

    def test_first_poll_sends_colors(self):
        self.write(DARK)
        msg = Watcher([self.path]).poll()
        self.assertEqual(msg["type"], "colors")
        self.assertEqual(msg["colors"]["view"], {"bg": "#09191a", "fg": "#efffff"})

    def test_unchanged_file_sends_nothing(self):
        self.write(DARK)
        w = Watcher([self.path])
        w.poll()
        self.assertIsNone(w.poll())

    def test_touch_without_change_sends_nothing(self):
        self.write(DARK, mtime=1000)
        w = Watcher([self.path])
        w.poll()
        os.utime(self.path, (2000, 2000))
        self.assertIsNone(w.poll())

    def test_change_sends_new_colors(self):
        self.write(DARK, mtime=1000)
        w = Watcher([self.path])
        w.poll()
        self.write(LIGHT, mtime=2000)
        msg = w.poll()
        self.assertEqual(msg["colors"]["view"]["bg"], "#ffffff")

    def test_error_then_recovery(self):
        w = Watcher([self.path])
        self.assertEqual(w.poll(), {"type": "error", "message": "kdeglobals not found"})
        self.assertIsNone(w.poll())
        self.write("[General]\nfoo=1\n", mtime=1000)
        self.assertEqual(w.poll(), {"type": "error", "message": VIEW_ERROR})
        self.write(DARK, mtime=2000)
        self.assertEqual(w.poll()["type"], "colors")

    def test_read_error_is_skipped(self):
        self.write(DARK)
        calls = {"n": 0}

        def flaky(paths):
            calls["n"] += 1
            if calls["n"] == 1:
                raise OSError("busy")
            return load_kdeglobals(paths)

        w = Watcher([self.path], read=flaky)
        self.assertIsNone(w.poll())
        self.assertEqual(w.poll()["type"], "colors")

    def test_repeated_read_error_reports_error(self):
        self.write(DARK)

        def broken(paths):
            raise PermissionError(13, "Permission denied", self.path)

        w = Watcher([self.path], read=broken)
        self.assertIsNone(w.poll())
        msg = w.poll()
        self.assertEqual(msg["type"], "error")
        self.assertIn("Permission denied", msg["message"])
        self.assertTrue(msg["message"].startswith("cannot read kdeglobals: "))
        self.assertIsNone(w.poll())

    def test_recovers_after_reported_read_error(self):
        self.write(DARK)
        state = {"broken": True}

        def flaky(paths):
            if state["broken"]:
                raise OSError("busy")
            return load_kdeglobals(paths)

        w = Watcher([self.path], read=flaky)
        w.poll()
        self.assertEqual(w.poll()["type"], "error")
        state["broken"] = False
        self.assertEqual(w.poll()["type"], "colors")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Native messaging host for Dark Reader KDE.

Reads the active KDE Plasma color scheme from kdeglobals and sends it to the
extension. Standard library only.
"""

import json
import os
import re
import struct
import sys
import threading
import time

_KEY_FLAGS = re.compile(r"\[\$[a-z]+\]")
_HEX = re.compile(r"^#([0-9a-fA-F]{6})$")

VIEW_ERROR = "kdeglobals has no [Colors:View] colors"


def parse_ini(text, into=None):
    """Minimal KConfig parser.

    Nested group headers like ``[Colors:Header][Inactive]`` become the section
    ``Colors:Header][Inactive``. Key flags like ``[$e]`` are stripped. Comment
    and blank lines are ignored.
    """
    ini = {} if into is None else into
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = ini.setdefault(line[1:-1], {})
            continue
        eq = line.find("=")
        if eq <= 0 or current is None:
            continue
        key = _KEY_FLAGS.sub("", line[:eq].strip())
        current[key] = line[eq + 1:].strip()
    return ini


def kdeglobals_layers(env):
    """KConfig layers in increasing priority (later wins)."""
    config_home = env.get("XDG_CONFIG_HOME") or os.path.join(
        env.get("HOME") or os.path.expanduser("~"), ".config"
    )
    return [
        "/etc/xdg/kdeglobals",
        os.path.join(config_home, "kdedefaults", "kdeglobals"),
        os.path.join(config_home, "kdeglobals"),
    ]


def load_kdeglobals(paths):
    """Read and merge the existing layers.

    Missing layers are skipped. Unreadable layers are skipped too, unless no
    layer could be read at all: then the last error is raised. Returns None if
    no layer exists.
    """
    ini = {}
    found = False
    error = None
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except FileNotFoundError:
            continue
        except OSError as e:
            error = e
            continue
        found = True
        parse_ini(text, ini)
    if not found and error is not None:
        raise error
    return ini if found else None


def parse_color(value):
    """KConfig color (``r,g,b``, ``r,g,b,a`` or ``#rrggbb``) -> ``#rrggbb``."""
    value = (value or "").strip()
    m = _HEX.match(value)
    if m:
        return "#" + m.group(1).lower()
    parts = [p.strip() for p in value.split(",")]
    if len(parts) not in (3, 4):
        return None
    try:
        rgb = [int(p) for p in parts[:3]]
    except ValueError:
        return None
    if any(c < 0 or c > 255 for c in rgb):
        return None
    return "#%02x%02x%02x" % tuple(rgb)


def _color_set(ini, name):
    section = ini.get("Colors:" + name) or {}
    bg = parse_color(section.get("BackgroundNormal", ""))
    fg = parse_color(section.get("ForegroundNormal", ""))
    return {"bg": bg, "fg": fg}


def read_scheme(ini):
    """Merged kdeglobals -> {view, window, selection, button} of {bg, fg}."""
    view = _color_set(ini, "View")
    if not view["bg"] or not view["fg"]:
        return {"error": VIEW_ERROR}

    def with_fallback(name, fallback):
        s = _color_set(ini, name)
        return {"bg": s["bg"] or fallback["bg"], "fg": s["fg"] or fallback["fg"]}

    accent = parse_color((ini.get("General") or {}).get("AccentColor", ""))
    selection = with_fallback("Selection", {"bg": accent or view["bg"], "fg": view["fg"]})
    return {
        "view": view,
        "window": with_fallback("Window", view),
        "selection": selection,
        "button": with_fallback("Button", view),
    }


POLL_SECONDS = 1.0
NOT_FOUND = "kdeglobals not found"


def encode_message(obj):
    """Chrome native messaging frame: 4-byte little-endian length + UTF-8 JSON."""
    data = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return struct.pack("<I", len(data)) + data


def _stamp(paths):
    stamp = []
    for path in paths:
        try:
            st = os.stat(path)
            stamp.append((st.st_mtime_ns, st.st_size, st.st_ino))
        except OSError:
            stamp.append(None)
    return tuple(stamp)


class Watcher:
    """Turns kdeglobals into messages, only when the result changes."""

    def __init__(self, paths, read=load_kdeglobals):
        self.paths = paths
        self.read = read
        self.stamp = object()  # never equal to a real stamp: first poll always reads
        self.last = None
        self.failures = 0

    def poll(self):
        stamp = _stamp(self.paths)
        if stamp == self.stamp:
            return None
        try:
            ini = self.read(self.paths)
        except Exception as e:
            # The stamp is left as it is, so the files are read again next tick:
            # a permission fix does not change mtime. One failure may be a file
            # caught mid-write; a second one in a row is reported.
            self.failures += 1
            if self.failures < 2:
                return None
            return self._send({"type": "error", "message": "cannot read kdeglobals: %s" % e})
        self.failures = 0
        self.stamp = stamp
        if ini is None:
            msg = {"type": "error", "message": NOT_FOUND}
        else:
            scheme = read_scheme(ini)
            if "error" in scheme:
                msg = {"type": "error", "message": scheme["error"]}
            else:
                msg = {"type": "colors", "colors": scheme}
        return self._send(msg)

    def _send(self, msg):
        if msg == self.last:
            return None
        self.last = msg
        return msg


def _exit_on_stdin_eof():
    stdin = sys.stdin.buffer
    while stdin.read(4096):
        pass  # the extension never sends anything we need
    os._exit(0)


def main():
    threading.Thread(target=_exit_on_stdin_eof, daemon=True).start()
    out = sys.stdout.buffer
    watcher = Watcher(kdeglobals_layers(os.environ))
    while True:
        msg = watcher.poll()
        if msg is not None:
            try:
                out.write(encode_message(msg))
                out.flush()
            except (BrokenPipeError, OSError):
                os._exit(0)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

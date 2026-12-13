#!/usr/bin/env python3
"""Native messaging host for Dark Reader KDE.

Reads the active KDE Plasma color scheme from kdeglobals and sends it to the
extension. Standard library only.
"""

import os
import re

INI = dict  # section name -> {key: value}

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
    """Read and merge the existing layers; None if none of them exists."""
    ini = {}
    found = False
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            continue
        found = True
        parse_ini(text, ini)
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

#!/usr/bin/env python3
"""Print the Chrome extension ID that follows from the "key" in the MV3 manifest."""

import base64
import hashlib
import json
import os

MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "manifest-chrome-mv3.json")


def extension_id(key_b64):
    digest = hashlib.sha256(base64.b64decode(key_b64)).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


def manifest_extension_id(path=MANIFEST):
    with open(path, encoding="utf-8") as f:
        return extension_id(json.load(f)["key"])


if __name__ == "__main__":
    print(manifest_extension_id())

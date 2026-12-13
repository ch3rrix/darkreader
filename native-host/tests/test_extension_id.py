import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from extension_id import extension_id, manifest_extension_id  # noqa: E402

# Computed independently: echo KEY | base64 -d | sha256sum | head -c32 | tr 0-9a-f a-p
SAMPLE_KEY = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA"
SAMPLE_ID = "himfjfcnnedcelepkkffilgmkcmklefn"


class ExtensionIdTests(unittest.TestCase):
    def test_extension_id_known_vector(self):
        self.assertEqual(extension_id(SAMPLE_KEY), SAMPLE_ID)

    def test_manifest_has_key(self):
        self.assertRegex(manifest_extension_id(), re.compile(r"^[a-p]{32}$"))


if __name__ == "__main__":
    unittest.main()

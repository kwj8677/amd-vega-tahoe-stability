import base64
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


class Settings(unittest.TestCase):
    def test_values(self):
        doc = (Path(__file__).resolve().parents[1] / "config/recommended-snippets.md").read_text()
        nodes = [ET.fromstring(x) for x in re.findall(r"```xml\n(.*?)```", doc, re.S)]
        self.assertEqual([n.tag for n in nodes], ["true", "false", "false", "string", "data", "data"])
        self.assertEqual(nodes[3].text, "-NRedDisplayFix")
        self.assertEqual([base64.b64decode(n.text, validate=True).hex() for n in nodes[4:]],
                         ["430a0000", "00000000"])

import re
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ROUNDS = ROOT / "docs/sleep-bluetooth-rounds.md"


class SleepRounds(unittest.TestCase):
    def test_round_evidence(self):
        body = ROUNDS.read_text(encoding="utf-8")
        sections = re.split(r"^## ", body, flags=re.M)
        figures = {
            "70": ("3.488 s", "2.840 s", "7.334 s", "7.962 s"),
            "71": ("2 entry", "23 return", "25 transitions", "1–43 ms"),
            "72": ("3.3 s", "2.577 s", "5.385 s", "+74 s", "+81 s"),
            "73": ("8.806 µs", "0x2f58494", "+0x580=1", "3.246 s", "0x0A43"),
            "74": ("1.237 ms", "28.002 µs", "0x0a0206e1", "PED=0", "480 Mbps"),
            "75": ("3.484 s", "2.757 s", "SIGBUS", "01:43:49.1784"),
            "76": ("battery-to-AC", "No marker", "S3 were not re-tested"),
        }
        for number, expected in figures.items():
            with self.subTest(round=number):
                section = next(s for s in sections if s.startswith(number + " ·"))
                for item in expected:
                    self.assertIn(item, section)

    def test_relative_links(self):
        for name in ("README.md", "README.ko.md", "CHANGELOG.md",
                     "docs/README.md", "docs/sleep-bluetooth.md", ROUNDS):
            page = ROOT / name
            body = page.read_text(encoding="utf-8")
            for href in re.findall(r"\]\(([^)]+)\)", body):
                url = urlsplit(href)
                if url.scheme or url.netloc:
                    continue
                target = page.parent / unquote(url.path) if url.path else page
                with self.subTest(page=name, href=href):
                    self.assertTrue(target.exists())
                    if url.fragment:
                        self.assertIn(f'id="{url.fragment}"', target.read_text(encoding="utf-8"))

    def test_publication(self):
        subprocess.run([sys.executable, "tests/publication.py"], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)

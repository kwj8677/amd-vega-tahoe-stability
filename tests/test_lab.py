import io
import pathlib
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from tools import pressure, timer

ROOT = pathlib.Path(__file__).resolve().parents[1]


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "tools/pressure.py"), *args],
                          text=True, capture_output=True, timeout=15)


class PressureTests(unittest.TestCase):
    def test_preview(self):
        with patch.object(pressure.mmap, "mmap") as mapping, redirect_stdout(io.StringIO()):
            self.assertEqual(pressure.main([]), 0)
            mapping.assert_not_called()

    def test_ceiling(self):
        result = cli("--mib", "14336", "--extreme", "--dry-run")
        self.assertEqual(result.returncode, 0)
        self.assertIn("DRY RUN", result.stdout)

    def test_reject(self):
        for args in [("--mib", "257"), ("--mib", "14337", "--extreme"),
                     ("--seconds", "0"), ("--workers", "9"), ("--rounds", "-1"),
                     ("--mib", "1.5"), ("--dry-run", "--run")]:
            with self.subTest(args=args):
                self.assertEqual(cli(*args).returncode, 2)

    def test_uneven_slices(self):
        result = cli("--mib", "1", "--workers", "3", "--rounds", "2", "--run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS | 6/6", result.stdout)

    def test_mismatch(self):
        class BadRead:
            def __setitem__(self, index, value):
                pass

            def __getitem__(self, index):
                return b""

        import threading
        with self.assertRaisesRegex(ValueError, "mismatch"):
            pressure.sweep(BadRead(), 0, pressure.BLOCK, 0, threading.Event())

    def test_failure_status(self):
        for failure, code in [(MemoryError(), 1), (KeyboardInterrupt(), 130)]:
            with patch.object(pressure, "run_round", side_effect=failure), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(pressure.main(["--run"]), code)


class ClockTests(unittest.TestCase):
    def test_boot_pairs(self):
        for hz, forward, reference in [
                (104803221, 40981252818, 450126406),
                (2096064426, 2049062635, 9002528160),
                (104803210, 40981257119, 450126359),
                (2096064216, 2049062840, 9002527259),
                (104803212, 40981256337, 450126368),
                (2096064240, 2049062816, 9002527365)]:
            self.assertEqual(timer.factors(hz, 500000000)[:3], (forward, hz, reference))

    def test_rounding(self):
        self.assertEqual(timer.factors(2096058287, 500000000)[3:], (244013300, 1048029143))
        self.assertEqual(timer.factors(100000000, 1000000)[3:], (23283, 99999))


class PublicationTests(unittest.TestCase):
    def test_links(self):
        for page in ROOT.rglob("*.md"):
            for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if not link.startswith("https://"):
                    relative, _, anchor = link.partition("#")
                    path = (page.parent / relative).resolve() if relative else page
                    if anchor:
                        self.assertIn(f'<a id="{anchor}"></a>', path.read_text(encoding="utf-8"))
                    self.assertIn(ROOT, path.parents)
                    self.assertTrue(path.is_file(), link)

    def test_benchmark_attribution(self):
        expected = [
            ("1,067", "1,770", "3,571", "648,378"),
            ("2,172", "2,573", "2,802", "476,958"),
            ("574", "2,330", "3,638", "294,464"),
            ("1,118", "1,187", "2,808", "474,047"),
        ]
        for name in ("README.md", "README.ko.md", "docs/screen.md"):
            page = (ROOT / name).read_text(encoding="utf-8")
            rows = [line.split("|") for line in page.splitlines() if line.endswith("24/24 |")]
            self.assertEqual(len(rows), 4, name)
            for row, values in zip(rows, expected):
                self.assertEqual(row[4].strip(), " → ".join(("0", *values[:3])), name)
                self.assertEqual(row[5].strip(), values[3], name)
            self.assertIn("507,767", page)

    def test_rename(self):
        rows = (ROOT / "docs/wake.md").read_text().splitlines()
        before, after = [bytes.fromhex(row) for row in rows if re.fullmatch("[0-9A-F]{54}", row)]
        self.assertEqual(before[13:17], b"_PRW")
        self.assertEqual(before.replace(b"_PRW", b"ZPRW"), after)


if __name__ == "__main__":
    unittest.main()

import json
import unittest

from tools.panic import analyze


class PanicTests(unittest.TestCase):
    def test_deferred(self):
        body = ("panic(cpu 4 caller 0x0): Uninterruptible processor(s): CPU bitmap: 0x88, "
                "NMIPI acks: 0x0\nSystem uptime in nanoseconds: 100")
        result = analyze('{}\n' + json.dumps({"macOSPanicString": body}))
        self.assertEqual(result["waiting_for"], [3, 7])
        self.assertEqual(result["panic_cpu"], 4)
        self.assertEqual(result["uptime_ns"], 100)

    def test_extra_snapshots(self):
        body = ("panic(cpu 6 caller 0x0): IPI timeout, unresponsive CPU bitmap: 0x8, "
                "NMIPI acks: 0x0\nPanic(CPU 3, time 1)\nPanic(CPU 1, time 2)")
        result = analyze(body)
        self.assertEqual(result["waiting_for"], [3])
        self.assertEqual(len(result["snapshots"]), 2)

    def test_truncated(self):
        result = analyze("Panic(CPU 7, time 10)\nPanic(CPU 0, time 20)")
        self.assertIsNone(result["final_mask"])
        self.assertIsNone(result["panic_cpu"])

    def test_unrelated(self):
        self.assertIsNone(analyze("panic(cpu 0 caller 0x0): watchdog")["waiting_for"])
        for sample in ["", "{}", "panic(cpu 0 caller 0x0): a\npanic(cpu 1 caller 0x0): b"]:
            with self.assertRaises(ValueError):
                analyze(sample)

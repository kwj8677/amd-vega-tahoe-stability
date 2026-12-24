"""Extract only CPU roles and timing from one local x86 panic on stdin."""
import json
import re
import sys


def analyze(body):
    # A modern report may have a separate single-line metadata object.
    if body.lstrip().startswith("{"):
        decoder = json.JSONDecoder()
        body = body.strip()
        reports = []
        while body:
            item, end = decoder.raw_decode(body)
            if isinstance(item, dict) and isinstance(item.get("macOSPanicString"), str):
                reports.append(item["macOSPanicString"])
            body = body[end:].strip()
        if len(reports) != 1:
            raise ValueError
        body = reports[0]

    requests = re.findall(r"panic\(cpu (\d{1,3}) caller [^)]+\):([^\n]*)", body)
    snapshots = re.findall(r"Panic\(CPU (\d{1,3}), time (\d{1,20})\)", body)
    if len(requests) > 1 or not (requests or snapshots):
        raise ValueError
    cpu, message = requests[0] if requests else (None, "")
    bitmap = re.search(r"(?:IPI timeout, unresponsive|Uninterruptible processor\(s\):) CPU bitmap: "
                       r"0x([a-fA-F0-9]{1,16})\b", message)
    mask = int(bitmap[1], 16) if bitmap else None
    uptime = re.search(r"System uptime in nanoseconds:\s*(\d{1,20})\b", body)
    return {
        "panic_cpu": int(cpu) if cpu else None,
        "final_mask": hex(mask) if mask is not None else None,
        "waiting_for": [i for i in range(64) if mask & (1 << i)] if mask is not None else None,
        "snapshots": [{"cpu": int(index), "time_ns": int(ns)} for index, ns in snapshots],
        "uptime_ns": int(uptime[1]) if uptime else None,
    }


if __name__ == "__main__":
    try:
        raw = sys.stdin.buffer.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError
        print(json.dumps(analyze(raw.decode("utf-8")), indent=2))
    except (ValueError, OSError, RecursionError):
        sys.exit("Expected one readable panic body or report up to 8 MiB.")

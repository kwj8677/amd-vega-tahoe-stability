"""Dirty and verify process-local anonymous pages. Python 3.9+, Unix."""
import argparse
import concurrent.futures
import mmap
import os
import sys
import threading
import time

MIB = 1 << 20
BLOCK = 64 * 1024


def plan(args):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mib", type=int, default=64, help="total MiB across workers (default 64)")
    parser.add_argument("--workers", type=int, default=2, help="threads per round (default 2)")
    parser.add_argument("--rounds", type=int, default=1, help="fresh mappings (default 1)")
    parser.add_argument("--seconds", type=int, default=1, help="shared time target per round (default 1)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print plan only (default)")
    mode.add_argument("--run", action="store_true", help="allocate memory and start")
    parser.add_argument("--extreme", action="store_true", help="allow above 256 MiB, up to 14 GiB")
    opts = parser.parse_args(args)
    for name, limit in (("mib", 14336), ("workers", 8), ("rounds", 100), ("seconds", 3600)):
        if not 1 <= getattr(opts, name) <= limit:
            parser.error(f"--{name} must be in 1..{limit}")
    if opts.mib > 256 and not opts.extreme:
        parser.error("above 256 MiB requires --extreme (system may freeze or reboot)")
    return opts


def sweep(region, start, end, deadline, cancelled):
    # A distinct repeated block per worker keeps the expected data small.
    pattern = os.urandom(BLOCK)
    cycles = 0
    while cycles == 0 or time.monotonic() < deadline:
        for offset in range(start, end, BLOCK):
            if cancelled.is_set():
                return 0
            region[offset:offset + BLOCK] = pattern
        for offset in range(start, end, BLOCK):
            if cancelled.is_set():
                return 0
            if region[offset:offset + BLOCK] != pattern:
                raise ValueError(f"readback mismatch at byte {offset}")
        cycles += 1
    return cycles


def run_round(opts):
    size = opts.mib * MIB
    blocks = size // BLOCK
    cancelled = threading.Event()
    with mmap.mmap(-1, size, flags=mmap.MAP_PRIVATE | mmap.MAP_ANON,
                   prot=mmap.PROT_READ | mmap.PROT_WRITE) as region:
        with concurrent.futures.ThreadPoolExecutor(opts.workers) as pool:
            deadline = time.monotonic() + opts.seconds
            jobs = []
            try:
                for index in range(opts.workers):
                    start = blocks * index // opts.workers
                    end = blocks * (index + 1) // opts.workers
                    jobs.append(pool.submit(sweep, region, start * BLOCK, end * BLOCK,
                                            deadline, cancelled))
                for job in concurrent.futures.as_completed(jobs):
                    job.result()
                return [job.result() for job in jobs]
            finally:
                cancelled.set()


def main(args=None):
    opts = plan(args)
    print(f"{opts.mib} MiB total | {opts.workers} workers | rounds={opts.rounds} | "
          f"{opts.seconds} s target per round", flush=True)
    if not opts.run:
        print("DRY RUN | no mapping created")
        return 0
    started = time.monotonic()
    completed = 0
    try:
        for number in range(1, opts.rounds + 1):
            print(f"Round {number}/{opts.rounds} | mapping", flush=True)
            cycles = run_round(opts)
            completed += len(cycles)
            print(f"Verified sweeps by worker: {cycles}", flush=True)
    except KeyboardInterrupt:
        print("Interrupted | round incomplete", file=sys.stderr)
        return 130
    except (OSError, MemoryError, ValueError, OverflowError, RuntimeError) as error:
        print(f"FAIL | {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(f"PASS | {completed}/{opts.rounds * opts.workers} worker results | "
          f"{time.monotonic() - started:.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# A pressure screen you can audit

[Results](screen.md) · [Python source](../tools/pressure.py)

The original test varied its touch target under a 14 GiB ceiling. Its precise adaptive rule and worker implementation are unavailable. This reconstruction uses **fixed total sizes**. It exercises dirty anonymous pages, compression and potentially swap. It cannot guarantee a particular shootdown path, GPU load or comparable worker speed.

## Before pressing Return

Use a disposable session, local console, AC power, backups, ample free disk and independent recovery. Close other work. A large run can trigger heavy SSD writes, process eviction, a frozen interface, panic or data loss. Skip it on a machine with limited headroom. The cap is an input limit, not a free-memory check. Never use elevated privileges.

```sh
sysctl -n hw.memsize
df -h /
vm_stat
python3 tools/pressure.py --help
python3 tools/pressure.py --mib 128 --workers 8 --seconds 5 --rounds 3 --run
vm_stat
```

Use a second terminal for `vm_stat 5`. Compare initial and final single snapshots within one boot. Read the reported page size before converting counts. Keep Pageouts and Swapouts separate. Watch the compressor and UI as well. Stop with Ctrl-C at the first sustained stall, display corruption, repeated resets or unexpected disk depletion. A wedged kernel may prevent cancellation. A missing summary is incomplete, even when earlier rounds passed.

## High pressure · opt in twice

Preview only. On a prepared test system, adding `--run` allocates the full requested size each round. Try smaller targets first. A fixed 14 GiB sweep can exceed both observed runs.

```sh
python3 tools/pressure.py --mib 14336 --workers 8 --seconds 60 --rounds 3 --extreme --dry-run
```

Each round opens a fresh process-local anonymous mapping. Threads partition 64 KiB blocks without overlap. Each writes a random block repeatedly across its slice and then checks every block. Repetition allows compression and cannot detect swaps of identical blocks within one slice. Python threads share the interpreter lock. Eight results do not imply eight saturated cores. The shared deadline starts before submission and every worker performs at least one full sweep. Slow sweeps can overrun. No hard timeout or automatic reboot is provided.

Exit codes are 0 for a plan or completed verification, 2 for invalid inputs, 1 for caught runtime failures and 130 for interruption during the load. External termination may leave no summary.

## Compare boots

Record workload start relative to boot, power source, graphics activity and the same VM counters each time. Between trials check the preceding boot for newly saved reports. Count completed rounds, stalls, crashes and incomplete observations separately. Keep any incomplete trace on the test machine. Report only aggregates using the [submission format](../CONTRIBUTING.md).

[Full investigation](deep-root-cause-analysis.md) · [Documentation](README.md)

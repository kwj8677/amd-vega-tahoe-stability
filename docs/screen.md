# What actually survived?

[Overview](../README.md) · [Settings](../reference/screen.toml) · [Protocol](pressure.md)

One X512DA, BIOS 318, Tahoe 26.7.4 build 25G429, OpenCore 1.0.8. The pressure records below count eight worker completions in each of three waves per boot. Durations exclude startup. Uptime is the observation endpoint.

| NootedRed | Short / extreme · 14 GiB cap | Metal | Uptime at failure (s) |
| --- | --- | --- | --- |
| Fork pre-release.4 + display flag + CSR change | **2/2 PASS** | Metal 3 | — |
| Acceleration off | **2/2 PASS** | Limited UI, lower throughput | — |
| Local 0.9.0 | **FAIL** | Accelerated | 93.78 / 103.59 / 120.03 |
| Upstream v0.8.10 | **FAIL** | Metal 3 | 111.342 |

| Run | Load / uptime (s) ≈ | Touched (GiB) | Pageouts | Final Swapouts | Workers |
| --- | --- | --- | --- | ---: | --- |
| Fork 1 | 287 / 390 | 9 → 10.5 → 12 | 0 → 1,067 → 1,770 → 3,571 | 648,378 | 24/24 |
| Fork 2 | 295 / 383 | 9 → 10.5 → 12 | 0 → 2,172 → 2,573 → 2,802 | 476,958 | 24/24 |
| Off 1 | — | — | 0 → 574 → 2,330 → 3,638 | 294,464 | 24/24 |
| Off 2 | — | — | 0 → 1,118 → 1,187 → 2,808 | 474,047 | 24/24 |

The 1,118 → 1,187 → 2,808 series with 474,047 swapouts belongs to the second unaccelerated reference. The subsequent upstream accelerated boot had an empty initial trace. The 24 results per boot are nested observations.

Both fork runs showed Metal 3 and an active Radeon accelerator, with no new panic observed during the screen. Swapouts started at zero. The first run ended with 507,767 logical pages stored in the compressor and 101,267 physical pages occupied by it. These are system counters. The 14 GiB upper bound does not describe residency. A 12 GiB touch is 12,884,901,888 bytes. The two passing accelerated boots were separated by the upstream trial.

### The failed controls matter

| Condition | Last reliable evidence |
| --- | --- |
| Earlier local 0.9.0, AMD power and sensor pair disabled | TLB timeout at 120.031665298 s. Another boot reached initial zero pageouts and later yielded a TLB panic at 103.591047359 s |
| Same local branch with the pair enabled | TLB timeout at 93.781399879 s |
| Acceleration disabled | 24/24 results, pageouts 0 → 574 → 2,330 → 3,638 and 294,464 swapouts. Reduced throughput and limited UI. Two boots with 24/24 each. Second totals appear above |
| [Upstream v0.8.10 RELEASE](https://github.com/ChefKissInc/NootedRed/releases/tag/v0.8.10) | Metal 3, lost remote session, empty initial trace. Next boot recovered a TLB panic at 111.341533493 s in pid 0 `kernel_task` with CPU 2 reporting and spinlock timeouts on 0 and 5 |

The two off trials completed with limited UI. The second recorded 10.5, 10.5 and 12 GiB touched, with 99,947 pages occupied by the compressor. The upstream trial changed the graphics extension alone relative to its local baseline. It was **not** a single-variable comparison with the passing fork. A report written eight seconds into the following boot described the previous failure. Match uptime and boot chronology before assigning a crash. The logging harness gained per-worker flushing and sync between campaigns, so worker rates across those campaigns are confounded.

At 103.591 s, the local build failed at `pmap.c:3101` with an IPI timeout. CPU 4 reported an NMIPI TLB timeout in the graphics recovery path. The observed chain was `AMDRadeonX5000 getHardwareDiagnosisReport → IOAccelEventMachine2::hardwareErrorEvent → restart_channel(IOAccelFIFOChannel)`. This is a sampled recovery context. The first stalled instruction is unknown. At 93.78 s the AMD pair was enabled. At 103.59 and 120.03 s it was disabled. The local version label cannot establish binary equivalence to a published tag.

### The bundle and its cost

1. [Fork v1.0.0-pre-release.4](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4) in place of the local variant. The published backlight and video recovery changes suggest tests. Their effect on Picasso is unknown.
2. The trial added `-NRedDisplayFix`. Earlier testing with the display flag and zero CSR bytes saw a WindowServer code-signing termination. Distinguish that from a GPU queue timeout, a dark panel with a working external monitor and an application-only freeze.
3. The trial set `csr-active-config` to Data bytes `43 0A 00 00`, little-endian **0xA43**. Bits 0, 1, 6, 9 and 11 relax restrictions on untrusted extensions, filesystem writes, NVRAM, unapproved extensions and authenticated root. This weakens protection against persistent changes. The mask alone says nothing about actual volume modifications. [XNU definitions](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/sys/csr.h)

Treat this as a lab observation. Prefer the protected baseline (four zero bytes) for routine use. The campaign recorded restoration to zeros. Check effective state locally after reboot. Omit identifying fields from any shared notes.

```sh
csrutil status
csrutil authenticated-root status
sysctl -n kern.bootargs
kmutil showloaded | grep -Ei 'Lilu|NootedRed|AMDRyzenCPUPowerManagement|SMCAMDProcessor'
system_profiler SPDisplaysDataType | grep -Ei 'Metal|Radeon'
```

The reference records only the known argument delta. An earlier panic cohort used `npci=0x2000 alcid=13 -vi2c-force-polling keepsyms=1 -v debug=1048576 panic_restart_timeout=30`. The full argument string for the two successful boots was not captured in the summary. Keep board-specific audio and input settings local. Leave Lilu ahead of NootedRed and avoid concurrent WhateverGreen. DummyPowerManagement stayed true with both AMD extensions off. That quirk alone does not establish who controls idle.

### Next comparison

Use separate recoverable boot copies. Keep power, display, login delay, logging, memory schedule and CPU settings fixed. Start with the fork and the protected baseline, then compare the display argument alone under the same protection. Stop on a signing failure and restore the working boot and protection state. Compare binaries under identical flags only where both support them. A failed boot is an outcome. Record it separately from a pressure failure. No single component has earned credit for the two passes.

Before claiming sustained stability require at least 30 continuous minutes per trial, repeated cold starts, UI and video activity, final counters and a subsequent panic check. The observed recovery timer started at 1,198 s, too short for that experiment. A concatenation of short runs cannot satisfy it.

[Full investigation](deep-root-cause-analysis.md) · [Documentation](README.md)

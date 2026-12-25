# Vega on Tahoe · Stability toolkit

![Tahoe](https://img.shields.io/badge/macOS-Tahoe_26.x-171717)
![Vega](https://img.shields.io/badge/AMD-Ryzen_Vega_iGPU-b52623)
![Scope](https://img.shields.io/badge/tested-ASUS_VivoBook_X512DA-166354)
[![OpenCore](https://img.shields.io/badge/OpenCore-1.0.8-295b89)](https://github.com/acidanthera/OpenCorePkg/releases)
[![NootedRed](https://img.shields.io/badge/NootedRed_fork-pre.4-8538ac)](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4)
[![MIT](https://img.shields.io/badge/license-MIT-21735e)](LICENSE)
[![CI](https://github.com/kwj8677/amd-vega-tahoe-stability/actions/workflows/ci.yml/badge.svg)](https://github.com/kwj8677/amd-vega-tahoe-stability/actions/workflows/ci.yml)
[![한국어](https://img.shields.io/badge/docs-KO-315898)](README.ko.md)

[Full investigation](docs/deep-root-cause-analysis.md) · [한국어](README.ko.md) · [v1.0.0](CHANGELOG.md)

Metal 3 was working. At 111 seconds the kernel lost contact with another CPU. Follow the evidence from the last interrupt to the next boot, compare four graphics configurations and run a small offline check before changing your boot setup.

> **Only verified system** · ASUS VivoBook X512DA · Ryzen 5 3500U · Vega 8 · BIOS 318 · Tahoe 26.7.4 / 25G429 · OpenCore 1.0.8
>
> The pressure protocol, panic decoder and clock arithmetic transfer to other Ryzen Vega systems. The XHC1 namespace and rename are specific to this firmware.

**TL;DR** — Two short accelerated passes. Check the next boot before calling a run clean.

## Where the timeout surfaces

```mermaid
flowchart LR
    OC["OpenCore 1.0.8"] --> K["XNU · pmap and TSC"]
    K --> D["NootedRed"]
    D --> M["Metal 3"]
    M --> W["WindowServer"]
    F["-NRedDisplayFix"] --> D
    C["CSR 430A0000"] --> P["System integrity policy"]
    P --> W
    A["Anonymous mmap pressure"] --> V["VM faults and reclamation"]
    V --> K
    K -->|IPI timeout| H["pmap.c:3101"]
```

Arrows show dependencies and observation points. A timeout identifies the waiter. The event that delayed the peer remains open.

## Choose the next measurement

```mermaid
flowchart TD
    S{Symptom} -->|TLB| P[Decode sender and final bitmap]
    P -->|Truncated| N[Keep NMI samples separate]
    P -->|Complete| G[Compare acceleration on and off]
    S -->|WindowServer| W[Check signing before GPU resets]
    S -->|Early wake| X[Pair PMCSR reads and sleep clocks]
    S -->|en0| E[Measure switch ingress]
    S -->|Timer drift| T[Compare both inverse factors]
```

## Benchmark ledger

Anonymous mmap with a variable target. The second acceleration-off control appears once even though its counters were later cited again. [Upstream release](https://github.com/ChefKissInc/NootedRed/releases/tag/v0.8.10)

### Before / After

| Phase | Configuration | Short screen | Evidence |
| --- | --- | --- | --- |
| Before | Local 0.9.0 | **FAIL** | 93.78 / 103.59 / 120.03 s |
| Before | ChefKissInc/NootedRed v0.8.10 | **FAIL** | 111.342 s · CPU 2 TLB flush timeout · CPU 0/5 spinlock timeout · pid 0 `kernel_task` |
| After | [NootedRed v1.0.0-pre-release.4](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4) + `-NRedDisplayFix` + `csr-active-config 430A0000` | **2/2 PASS** · 24/24 × 2 | Metal 3 + AMDRadeonX5000MTLDriver · 0 panics observed |
| Control | Acceleration off | **2/2 PASS** · 24/24 × 2 | Limited UI and lower throughput |

Short/extreme anonymous mmap · 14 GiB ceiling. Three changes confound the accelerated comparison.

| Run | Load / uptime (s) ≈ | Touched (GiB) | Pageouts | Final Swapouts | Workers |
| --- | --- | --- | --- | ---: | --- |
| Fork 1 | 287 / 390 | 9 → 10.5 → 12 | 0 → 1,067 → 1,770 → 3,571 | 648,378 | 24/24 |
| Fork 2 | 295 / 383 | 9 → 10.5 → 12 | 0 → 2,172 → 2,573 → 2,802 | 476,958 | 24/24 |
| Off 1 | — | — | 0 → 574 → 2,330 → 3,638 | 294,464 | 24/24 |
| Off 2 | — | — | 0 → 1,118 → 1,187 → 2,808 | 474,047 | 24/24 |

Peak touched per wave was 12,884,901,888 B. Fork 1 stored 507,767 compressor pages. Fork 2 recorded zero new panics. Each wave had eight workers. Dashes mean unavailable or inapplicable. [Controls and failure stacks](docs/screen.md)

> [!IMPORTANT]
> **n=2** per passing configuration. The fork binary, display argument and SIP mask changed together. Their individual effects remain unknown. Earlier DisplayFix with 00000000 triggered WindowServer code-signing kills. Sustained validation ≥30 minutes is pending.
>
> SSDT-X1PRW has static evidence only, live S3 pending. Wired en0 ingress at the first switch is unverified. The OpenCore coefficient mismatch has no demonstrated causal link to panics.

**S3 field update · 2026-12-26** · Round 65 stopped early wake in two RTC trials (151 s and 149 s). The 67b Bluetooth Off → On workaround passed twice. Even a successful XHC1 restore lost the hub. Faster scans took about 3.3–3.5 s from wake. In round 75 a replacement daemon did the scanning. The battery-only guard passed a harness test, with lid-close S3 still pending. [Rounds 70–76](docs/sleep-bluetooth-rounds.md)

**Failure fingerprints** · The local 103.591 s IPI timeout at `pmap.c:3101` captured a CPU 4 NMIPI TLB flush timeout during GPU recovery. Upstream hit a CPU 2 TLB flush timeout with spinlock timeouts on CPUs 0 and 5 in pid 0 `kernel_task`. [Stack and recovery chronology](docs/screen.md)

[OpenCore snippets and rollback](config/recommended-snippets.md)

## Quick Start

Python 3.9+ from the repository root. Preview the ceiling, save work, then run a small check. The fixed-size reconstruction differs from the adaptive field harness.

```sh
python3 tools/pressure.py --dry-run --mib 14336 --workers 8 --rounds 3 --seconds 60 --extreme
python3 tools/pressure.py --run --mib 16 --workers 2 --seconds 1
python3 tools/timer.py
```

### Observed settings · reduced protection

Use a recoverable lab copy only. The mask relaxes filesystem, extension, NVRAM and authenticated-root checks. Keep an independent protected boot path.

[Audit](docs/screen.md) · [TOML](reference/screen.toml) · [Fork](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4)

```text
Kernel / Emulate / DummyPowerManagement = true
Kernel / Add / AMDRyzenCPUPowerManagement.kext / Enabled = false
Kernel / Add / SMCAMDProcessor.kext / Enabled = false
NVRAM / Add / boot-args (append only) = -NRedDisplayFix
NVRAM / Add / csr-active-config (Data, hex) = 430A0000
```

Check effective state after boot. Confirm Radeon and Metal, then compare loaded extensions with the intended configuration.

```sh
csrutil status
csrutil authenticated-root status
nvram boot-args | grep -o -- '-NRedDisplayFix'
nvram csr-active-config | tail -n 1
sysctl -n kern.bootargs
kmutil showloaded | grep -Ei 'Lilu|NootedRed|AMDRyzenCPUPowerManagement|SMCAMDProcessor'
system_profiler SPDisplaysDataType | grep -Ei 'Metal|Radeon'
```

Exact macOS output was unavailable. Look for the display flag, Data bytes 43 0A 00 00 (possibly escaped), both AMD helpers absent, and an active Radeon Metal driver. Check both SIP reports separately.

## Terminal notebook

Captured locally on Linux. Sweep counts and elapsed time vary. The parser input is synthetic.

```console
$ python3 tools/pressure.py --dry-run --mib 14336 --workers 8 --rounds 3 --seconds 60 --extreme
14336 MiB total | 8 workers | rounds=3 | 60 s target per round
DRY RUN | no mapping created

$ python3 tools/pressure.py --run --mib 16 --workers 2 --seconds 1
16 MiB total | 2 workers | rounds=1 | 1 s target per round
Round 1/1 | mapping
Verified sweeps by worker: [441, 431]
PASS | 2/2 worker results | 1.00 s

$ printf '%s\n' 'panic(cpu 4 caller 0x0): Uninterruptible processor(s): CPU bitmap: 0x88, NMIPI acks: 0x0' | python3 tools/panic.py
{
  "panic_cpu": 4,
  "final_mask": "0x88",
  "waiting_for": [
    3,
    7
  ],
  "snapshots": [],
  "uptime_ns": null
}

$ python3 tools/timer.py
Hz t2n AMD_n2t reference_n2t AMD_ticks reference_ticks ratio
104803221 40981252818 104803221 450126406 12200700 52401610 0.2328306440
2096064426 2049062635 2096064426 9002528160 244014014 1048032213 0.2328306437
```

**Field excerpts · anonymized and normalized from recovered reports**

```text
103.591 s   pmap.c:3101   IPI timeout
CPU 4       NMIPI TLB flush timeout
AMDRadeonX5000 getHardwareDiagnosisReport
  → IOAccelEventMachine2::hardwareErrorEvent
  → restart_channel(IOAccelFIFOChannel)

111.342 s   CPU 2 TLB flush timeout
CPU 0 / 5   spinlock timeout
pid 0       kernel_task
```

## Repository layout

```text
.github/workflows/   Ubuntu CI
docs/                Investigation, ledger and protocols
config/              OpenCore XML
reference/           TOML + ASL
tools/               pressure · panic · timer
tests/               Unit tests and publication checks
```

## How to report your result

Include both successes and failures, boot count, completed work and the next-boot check. Keep full reports local. [CONTRIBUTING](CONTRIBUTING.md)

## Documentation

- [Investigation · 15 panics and five experiments](docs/deep-root-cause-analysis.md)
- [Pressure and stop rules](docs/pressure.md) · [Panic parser](docs/panic.md) · [Timer math](docs/timer.md)
- [Wake](docs/wake.md) · [S3 sleep and Bluetooth follow-up](docs/sleep-bluetooth.md) · [Rounds 70–76](docs/sleep-bluetooth-rounds.md) · [USB Ethernet](docs/wired.md) · [All docs](docs/README.md)

## Credits and acknowledgements

- **Graphics** · [steve12311/NootedRed](https://github.com/steve12311/NootedRed) · [ChefKissInc/NootedRed](https://github.com/ChefKissInc/NootedRed)
- **Boot and injection** · [acidanthera/OpenCorePkg](https://github.com/acidanthera/OpenCorePkg) · [acidanthera/Lilu](https://github.com/acidanthera/Lilu)
- **CPU and power** · [acidanthera/CpuTscSync](https://github.com/acidanthera/CpuTscSync) · [ChefKissInc/ForgedInvariant](https://github.com/ChefKissInc/ForgedInvariant) · [AMD-OSX/AMD_Vanilla](https://github.com/AMD-OSX/AMD_Vanilla) · [DrogaBox/ryzenstatus-utils](https://github.com/DrogaBox/ryzenstatus-utils) · [trulyspinach/SMCAMDProcessor](https://github.com/trulyspinach/SMCAMDProcessor)
- **Kernel and networking** · [apple-oss-distributions/xnu](https://github.com/apple-oss-distributions/xnu) · [torvalds/linux](https://github.com/torvalds/linux) · [AmeerJ97/rtl8153-macos-legacy-ecm-workaround](https://github.com/AmeerJ97/rtl8153-macos-legacy-ecm-workaround)

[MIT](LICENSE) · [Contribute](CONTRIBUTING.md) · Source only. Compute a local SHA-256 inventory of the tools and references.

```sh
shasum -a 256 tools/*.py reference/*
```

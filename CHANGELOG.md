# Release notes

## v1.1.0 · 2026-12-26

- Added [rounds 70–76](docs/sleep-bluetooth-rounds.md). A successful XHC1 restore still left the hub port disabled before Run. Physical power and reset timing remain open.
- Compared scan times from wake and USB enumeration. The round-75 daemon crash ruled out adoption. The battery-only guard passed simulated checks, with real lid sleep pending.
- Updated the [baseline](docs/sleep-bluetooth.md), both introductions and the index. Added timing, link and publication checks.

## Field update · 2026-12-25

- Added [S3 sleep and Bluetooth follow-up](docs/sleep-bluetooth.md): PME-disabled XHCI sleep trials (151 s and 149 s), daemon crash timeline, a no-popup workaround passing twice, and the read-only analysis separating host USB teardown from a claimed hardware power loss.

## v1.0.0 · 2026-12-25

First public source release for AMD Ryzen Vega on Tahoe.

- [Two accelerated short passes](docs/screen.md) with per-wave touches, VM counters and a later-recovered upstream failure. The graphics build, display option and relaxed SIP setting changed together.
- [Memory pressure CLI](docs/pressure.md) with preview, explicit high-load opt-in and worker readback.
- [Panic analysis](docs/panic.md) and [integer clock comparison](docs/timer.md) for the OpenCore 1.0.8 AMD path. The conversion discrepancy has no established causal link to the failures.
- [X512DA wake experiment](docs/wake.md), [USB Ethernet decision procedure](docs/wired.md) and [Korean guide](README.ko.md).

Only the X512DA with BIOS 318 was screened. Sustained 30-minute validation, the new wrapper's live S3 behavior and first-switch ingress remain open. No boot image or compiled driver is included.

- [Technical edition](docs/deep-root-cause-analysis.md) with the historical failure cohort, five controlled experiments and a [documentation index](docs/README.md). The reference counters belong to the second acceleration-off pass.
- Added [Ubuntu verification](.github/workflows/ci.yml), bilingual terminal transcripts and a [follow-up assessment](docs/deep-root-cause-analysis.md#followup) separating the later bundle from the initial cohort.

# Documentation · v1.0.0

[English](../README.md) · [한국어](../README.ko.md) · [Release history](../CHANGELOG.md)

**[Deep root cause analysis](deep-root-cause-analysis.md)** follows a shootdown through the kernel, traces a USB transfer to the first missing observation and evaluates firmware wake methods. Includes five falsifiable experiments and a 15-report denominator.

| Task | Method | Offline artifact |
| --- | --- | --- |
| Compare builds | [Run ledger](screen.md) | [Partial settings](../reference/screen.toml) |
| Exercise VM | [Pressure protocol](pressure.md) | [Anonymous mapping](../tools/pressure.py) |
| Read a timeout | [Panic anatomy](panic.md) | [CPU parser](../tools/panic.py) |
| Check clock units | [Integer derivation](timer.md) | [Calculator](../tools/timer.py) |
| Evaluate wake policy | [Firmware scope](wake.md) | [X512DA ASL](../reference/X1PRW.dsl) |
| Diagnose asymmetric traffic | [Ingress experiment](wired.md) | Local and peer counts |

[Submit an observation](../CONTRIBUTING.md)

[OpenCore settings and rollback](../config/recommended-snippets.md)

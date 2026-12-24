# Why 244 million ticks show up in a half-second budget

**Log + static evidence · OpenCore 1.0.8**. No replacement was booted. The coefficient discrepancy is reproducible. Its effect on the panics remains a hypothesis.

## Trace the units

[ProvideCurrentCpuInfo](https://github.com/acidanthera/OpenCorePkg/blob/1.0.8/Docs/Configuration.tex) also changes clock conversion. Inspect [CpuidPatches.c, lines 1647–1740](https://github.com/acidanthera/OpenCorePkg/blob/1.0.8/Library/OcAppleKernelLib/CpuidPatches.c#L1647-L1740) where the patch prepares values for `_tsc_init`. For base family 0xF and extended family 8, A or B, both bus and TSC use the same numerator in both directions. This happens even with nonzero frequencies. The inspected debug binary had the family gate near offset 0x7b750 and both numerator sites at 0x7b7d5 and 0x7b7f3. Offsets vary by build.

For frequency f in Hz and Q = 2³², use integer floor division at each step.

| Quantity | Calculation |
| --- | --- |
| ticks → ns coefficient | (1,000,000,000 × Q) // f |
| AMD ns → ticks coefficient | (1,000,000,000 × Q) // forward coefficient |
| [XNU reference](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/tsc.c#L259-L298) | (2⁶⁴ − 1) // forward coefficient |
| ticks for an interval | (ns × inverse coefficient) >> 32 |

The inverse ratio approaches **10⁹ / 2³² ≈ 0.23283064**. The forward coefficient is common. Three boot-log pairs matched the AMD expression exactly. Recompute the first pair, then a frequency inferred from a panic and a nominal bus example.

```sh
python3 tools/timer.py
python3 tools/timer.py 2096058287
python3 tools/timer.py 100000000 --ns 1000000
```

| Logged Hz | Forward | Logged inverse | Reference inverse |
| ---: | ---: | ---: | ---: |
| 104,803,221 | 40,981,252,818 | 104,803,221 | 450,126,406 |
| 2,096,064,426 | 2,049,062,635 | 2,096,064,426 | 9,002,528,160 |

## A cross-check, with limits

Four [KDP messages](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L1705-L1785) gave 244,013,471 / 244,014,009 / 244,013,498 / 244,013,300 ticks. The printed value is the configured LockTimeOutTSC budget. At **2,096,058,287 Hz inferred from the last value**, the two formulas yield 244,013,300 and 1,048,029,143 ticks for 500 ms. This inversion alone is circular. Independent boot-frequency pairs provide the scale check.

In the 0x88 case, 500 ms plus two modeled 116.415 ms waits gives about 732.83 ms versus 733.701 ms from deadline to reported uptime. This fit describes a possible sequence. The [pmap and NMI waits](panic.md) compare absolute times and do not directly inherit the inverse scale.

The [local timer path](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/rtclock_native.c#L81-L195) makes early interrupts plausible. For a nominal 100 MHz bus, a 1 ms interval converts to 23,283 vs 99,999 ticks. Actual clock, divider, active mode and compensation are unknown.

## Test the explanation without inducing a panic

Compare the four logged conversion fields with the calculator. Check `sysctl -n machdep.tsc.frequency` independently for frequency only. Before any experimental comparison require a reproducible unchanged build, independent boot recovery and identical instrumentation. Measure requested vs delivered timer deadlines per vector and interrupts per second. If only debugger budgets move, downgrade the timing hypothesis. A consistent change in delivery and failure frequency under matched exposure would warrant a larger trial.

[Full investigation](deep-root-cause-analysis.md) · [Documentation](README.md)

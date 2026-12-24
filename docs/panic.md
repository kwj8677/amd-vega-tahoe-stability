# Read the waiter before the stacks

A CPU changing mappings needs peers to stop using stale translations. XNU sets invalidation state, signals selected CPUs and polls for progress. The thread doing the waiting may be completely healthy.

**Earlier cohort** — 11 TLB-related reports among 15 unique panic bodies. Tahoe contributed 9/13 and Darwin 23.6 contributed 2/2. The other four were a watchdog, a connector routing failure and two graphics page faults. Subsequent graphics trials are [counted separately](screen.md). This sample contains failures only. There is no denominator of healthy boots.

| Tahoe TLB uptime | ≤180 s | >180 to 600 s | >600 s |
| --- | ---: | ---: | ---: |
| Reports | 3 | 5 | 1 |

The last group includes a failure at 1,792.689 s uptime. Sleep can separate uptime from wall time. No sample establishes pure idle.

## Decode a report locally

For one UTF-8 panic body or a JSON report containing `macOSPanicString`, use the [offline extractor](../tools/panic.py). This synthetic example should return CPU 4 waiting for [3, 7]. Replace the pipe with local input redirection for your own report. Never upload the whole report.

```sh
printf '%s\n' 'panic(cpu 4 caller 0x0): Uninterruptible processor(s): CPU bitmap: 0x88, NMIPI acks: 0x0' | python3 tools/panic.py
```

The parser recognizes two x86 timeout formats and reads the bitmap on the sender line only. It outputs numeric fields, accepts at most 8 MiB and rejects multiple requesters. Missing fields are null. A partial snapshot can still produce output. Inspect unfamiliar formats locally before assigning a cause.

## Decode in this order

1. Match the build inside the panic body and the uptime against the prior boot. A filename can date recovery. The released kernel was Darwin 25.6.0, XNU 12377.161.15 · revision 702.20~3. The [public pmap comparison](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/x86_64/pmap.c#L2751-L3161) is a nearby revision.
2. Find the requesting `panic(cpu …)` and final wait bitmap. In the 164.453 s case, CPU 4 was waiting in the deferred flush path during VM synchronization. **0x88 = 8 + 128** leaves logical CPUs 3 and 7. Physical relationships require APIC mapping. Only one report had that confirmed mask.
3. Keep remote `Panic(CPU …)` snapshots separate. In the 550.129 s case CPU 6 printed **0x08** even though NMI snapshots showed CPUs 3, 1 and 0. In the 109.970 s truncated case snapshots of 7 and 0 were 12,954 ns apart. The final mask is unknown.
4. Separate global NMI counts from per-CPU acknowledgements. A zero-to-zero count can reflect late entry or a stall inside the handler. A later debugger rendezvous can collect additional stacks. A zero TLB state at capture cannot reconstruct earlier state.

## Two waits, then the debugger

In the public source, delayed invalidations accumulate targets for `pmap_flush`. Immediate invalidations select active peers by mapping context. A peer can drop out when its pending state clears, its address space becomes inactive or it stops running. Progress flags can change before the last hardware invalidation instruction.

For the observed RELEASE defaults, the first wait uses absolute time with a nominal **500 ms** budget. Remaining targets receive an NMI with another shared **500 ms** budget. Four immediate-path samples crossed the first deadline by 373, 506, 393 and 438 ns and then spent 500.001–500.002 ms in the next interval. The [debugger budget](timer.md) uses a different conversion. Disabling the timeout can leave an indefinite wait. See [NMI handling](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L584-L645) and [timeout initialization](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/machine_routines.c#L960-L997).

## Which subsystem stopped first?

Across four partial reports, the pairs were USB doorbell + GPU diagnostics, USB doorbell + AHCI, GPU diagnostics + AHCI and AHCI + local timer. The repeated `ProcessAHCIRequest+0xf3` in four storage stacks resolves to the **return site** after an indirect call in the comparison build. In the truncated case the interrupted instruction lay outside the driver. Removing storage support based on that frame would risk losing the boot volume.

GPU compute queue stalls preceded three incidents by roughly 110, 5–6 and 158 seconds respectively. Shared I/O delay, recovery locks and firmware stalls are competing explanations. To distinguish them, hold storage and power settings fixed, compare acceleration off/on with matched work completed, and order GPU recovery, interrupt progress and the first missing CPU response. An unaccelerated pass at lower throughput leaves the exposure unequal. Match symbols to the exact collection before assigning a lock owner.

[Full investigation](deep-root-cause-analysis.md) · [Documentation](README.md)

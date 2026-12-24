# What stopped responding first?

**Engineering report · December 2026**　[Project](../README.md) · [Benchmark ledger](screen.md) · [한국어](../README.ko.md)

[Q1 · TLB and clocks](#shootdown) → [Q2 · Ethernet](#ethernet) → [Q3 · Wake](#sleep) → [Q4 · Experiment cards](#cards)

[Appendix A · Fifteen panics](#corpus) · [Appendix B · Source index](#sources) · [Later findings](#followup)

> **Reading guide.** Start with A14 for the delayed path, A10 for the misleading NMI union and A15 for a truncated request. For a new capture, keep the original system configuration until you can name the measurement that would distinguish two explanations.

One Ryzen 5 3500U, four cores and eight logical processors, integrated Vega 8. The VivoBook X512DA ran BIOS 318 and OpenCore 1.0.8. The principal failure corpus comes from Tahoe 26.7.4 build 25G429. Two earlier Darwin 23.6 incidents serve as historical comparisons.

The first observable failure depends on the instrument. A waiting CPU sees a stale invalidation flag. A capture sees a frame accepted locally. A returning USB controller shows a pending power event. In each case there is a gap between the observation and the physical event we want to identify.

| Question | Strongest evidence | Missing measurement |
| --- | --- | --- |
| Q1 · Shootdown | A final wait mask survived in six cases | First instruction that stopped making progress |
| Q1 · Timebase | Six logged inverse factors match an AMD-specific expression | Interrupt delivery against requested deadlines |
| Q2 · Ethernet | A local eight-frame burst coincided with higher transmit counts | Valid frames at switch ingress |
| Q3 · Sleep | Six first-resume reads distinguish the controllers | Earliest wake assertion before status clearing |
| Q4 · Intervention | Two short accelerated passes in a later campaign | Single-variable attribution and sustained exposure |

**Observed** means field measurements on this machine. **Static** means firmware evaluation, source inspection, binary comparison or arithmetic. **Inference** connects observations under stated assumptions. **Hypothesis** includes a test that could change the ranking. **Pending** means a required observation is missing. The public edition retains derived values and source locations. Raw captures stay local.


<a id="shootdown"></a>

**Log** identifies a value printed by the system, including configured budgets and late samples. **Pending** requires new data. A hypothesis remains open when a measurement cannot discriminate between causes.

## Q1 · From a stale translation to panic

### 1 · Three clocks and two CPU roles

**Observed.** Fifteen distinct reports yielded eleven TLB incidents. Nine of thirteen Tahoe reports and both earlier reports contained TLB evidence. The cohort was selected for failure. A count among failures cannot estimate risk per boot. Later graphics trials are a separate series.

Start with the interior build and uptime. The two older bodies identify 23J631 and XNU 10063.141.1 · revision 713.39~1. The other thirteen identify Darwin 25.6.0 and XNU 12377.161.15 · revision 702.20~3. The report writer can run on the next boot. Adding boot time to uptime approximates the failure epoch only within clock precision and accumulated sleep. The moment a CPU stopped, the moment XNU declared failure and the moment the body reached storage can be far apart.

The deferred case at 164.453 seconds is the cleanest example. The chain passes through advice and synchronization of mapped pages, a page-list wait and `pmap_flush+0x43f`. CPU 4 issued the panic. The surviving bitmap 0x88 selects bits 3 and 7. Neither their task names nor their physical relationship follows from those bits.

Contrast the 109.970-second case. CPU 7 and CPU 0 entered the diagnostic handler 12,954 ns apart. Their sampled TLB fields were zero. The initiating line is missing. Combining snapshots gives 0x81 as a set of observed CPUs only. A complete counterexample at 550.129 seconds has samples from 3, 1 and 0 but a final mask of just 0x08. Applying the same union would incorrectly yield 0x0B. No definite 0x0C was established. The [local decoder](panic.md) deliberately leaves truncated fields empty.

### 2 · Immediate and deferred invalidations

**Static.** This reading uses the [x86 pmap implementation](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/x86_64/pmap.c#L2751-L3161). The deployed kernel is a later revision. Matching panic locations support the comparison but cannot establish instruction identity.

| Source lines | State transition | Consequence for interpretation |
| --- | --- | --- |
| 2924–3007 | Compare running CPUs, task and active CR3, shared mappings and kernel scope. Account for PCID generations and global invalidation | A CPU can be relevant through its task even while handling kernel work. EPT follows a different path |
| 2993–2999, 3040–3042 | A delayed request accumulates target and global bits in the flush context | The eventual waiter may represent several mapping changes |
| 2786–2847 | Drain the context, publish local or global invalidation state and generations, fence, flush locally and signal active peers | The delayed path has its own final diagnostic at 2888 |
| 2853–2888 | Remove peers as progress becomes visible, then escalate for the residual set | A zero timeout can enter the trace-and-continue path at 2874 |
| 3001–3056 | Immediate path publishes pending state and signals relevant active peers directly | A match depends on the current address space and sharing |
| 3060–3101 | Poll the residual set and record the deadline, pre-NMIPI and current values | The immediate diagnostic carries more timing information |
| 3117–3161 | Drain pending work and validate translation context | Software acknowledgement can precede the last hardware operation |

A global flush-generation increment satisfies either request. A local increment satisfies only a non-global request. A CPU can leave the wait if its invalidation field clears, if the active address-space marker becomes idle or if it ceases running. The remote handler can update generation state and clear its pending flag before completing the architectural flush. A late zero therefore cannot prove prompt receipt. A change in the global generation qualifies for either kind of request. A local generation change only satisfies a non-global request. The global indicator describes this request. It cannot establish system-wide PCID policy.

In [mp.c](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L538-L541), publication of a software signal and delivery of the interrupt are separate steps. A core servicing a pending invalidation may also make progress without the expected interrupt ordering. Distinguish a signal waiting to be processed from a vector known to have reached the handler.

### 3 · Two half-second windows

**Static + observed.** The [machine timeout setup](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/machine_routines.c#L960-L997) defaults to half a second for RELEASE and a quarter for development or debug kernels. Boot diagnostics do not select the kernel build. The cohort lacked explicit lock and TLB timeout overrides. Virtualization adjustments and suspended timeouts can change behavior elsewhere.

After the local flush, the sender compares absolute time with the TLB deadline, falling back to the lock interval where appropriate. On failure it snapshots the global count and initiates an NMIPI rendezvous. The [sender at 1089–1117](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L1089-L1117) clears target acknowledgement flags and shares one further lock interval among all targets. Eight targets do not receive eight consecutive budgets.

The [handler at 584–645](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L584-L645) can stall before incrementing the global count. The increment around 599 precedes diagnostic output at 618–622 and the per-CPU acknowledgement around 639. A debugger rendezvous can generate further snapshots with the previous reason. Printed order alone cannot recover the original target set.

| Appendix row | Mask | Global ACK change | Pre minus deadline | Current minus pre |
| --- | --- | --- | ---: | ---: |
| 03 | 04 | 0 → 1 | 501.795 ms | 0.641 ms |
| 07 | 50 | 0 → 0 | 373 ns | 500.001 ms |
| 10 | 08 | 0 → 0 | 506 ns | 500.001 ms |
| 12 | 45 | 0 → 0 | 393 ns | 500.002 ms |
| 13 | 05 | 0 → 0 | 438 ns | 500.001 ms |
| 14 | 88 | 0 → 0 | absent | absent |

Row A03 already overshot the first deadline substantially before escalation. Rows 07, 10, 12 and 13 reached escalation almost immediately and consumed the second window. Row A10 captured remote state about 19 ms later. The debugger in row A14 obtained two of eight participants and listed 0, 1, 2, 3, 6 and 7 as pending. That set belongs to a later collection phase. The observed count changes and the truncated final case rule out a universal failure to enter NMI handling.

### 4 · The asymmetric conversion

**Static + log.** In [OpenCore 1.0.8](https://github.com/acidanthera/OpenCorePkg/blob/1.0.8/Library/OcAppleKernelLib/CpuidPatches.c#L1647-L1740), the AMD branch recognizes base family F and extended families 8, A and B. Bus and timestamp frequency fallbacks are 100 MHz and 1 GHz respectively. Nonzero measured inputs still encounter the same inverse numerator. The two debug-image sites and the [calculator derivation](timer.md) allow a comparison without booting a modified image.

For a frequency in Hz define Q as 4,294,967,296. The forward factor is floor(Q × one billion / Hz). Divide Q × one billion by that forward factor in the AMD branch. Divide Q² minus one by it in the comparison branch. Multiply the resulting integer by nanoseconds and shift right 32 bits. The inverse outputs differ by roughly **0.23283064×**. Integer truncation matters even at nominal frequencies.

| Pair | Domain | Frequency | Forward | Logged inverse | Reference inverse |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Bus | 104803221 | 40981252818 | 104803221 | 450126406 |
| 1 | TSC | 2096064426 | 2049062635 | 2096064426 | 9002528160 |
| 2 | Bus | 104803210 | 40981257119 | 104803210 | 450126359 |
| 2 | TSC | 2096064216 | 2049062840 | 2096064216 | 9002527259 |
| 3 | Bus | 104803212 | 40981256337 | 104803212 | 450126368 |
| 3 | TSC | 2096064240 | 2049062816 | 2096064240 | 9002527365 |

```sh
python3 tools/timer.py 104803221 2096064426 104803210 2096064216 104803212 2096064240
python3 tools/timer.py 2096058287 2100000000 100000000
```

The [debugger loop, lines 1705–1785](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L1705-L1785) prints a configured tick budget. The four values 244,013,471, 244,014,009, 244,013,498 and 244,013,300 imply about 2.09606 GHz under the AMD expression or about 488 MHz under the reference expression. The last value implies 2,096,058,287 Hz. Using that inferred frequency to regenerate the last value checks arithmetic only. The independent boot pairs carry the empirical weight.

| Hz | AMD ticks for 500 ms | Reference ticks for 500 ms |
| ---: | ---: | ---: |
| 2096058287 | 244013300 | 1048029143 |
| 2100000000 | 244472175 | 1050000000 |
| 100000000 | 11641532 | 49999999 |

Row A14 leaves 733.701 ms between the first deadline and the uptime line. One ordinary NMIPI window plus two modeled debugger waits gives 732.830 ms. The gap is about 0.87 ms. That agreement cannot determine the number of actual interrupts. The first two waits use absolute time. The [native timer implementation](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/rtclock_native.c#L81-L195) uses a bus inverse for one-shot operation or a TSC inverse for deadline operation. A 1 ms request on an uncompensated 100 MHz clock would produce 23,283 rather than 99,999 ticks. Mode, divisor and any correction further down the stack remain unknown.

**Hypothesis.** Extra interrupts and repeated programming could increase contention. Shorter debugger windows could also make a pre-existing hang look worse without changing its incidence. Card 5 separates those predictions.

#### Follow the truncation

Let $Q=2^{32}$, $B=10^9$ and $f$ be the measured frequency in Hz. Each division rounds down independently. Using floating point until the final step can hide a one-tick discrepancy.

$$
F=\left\lfloor\frac{BQ}{f}\right\rfloor,\qquad
R_{AMD}=\left\lfloor\frac{BQ}{F}\right\rfloor,\qquad
R_{XNU}=\left\lfloor\frac{Q^2-1}{F}\right\rfloor
$$

$$
N(t,R)=\left\lfloor\frac{tR}{Q}\right\rfloor
$$

Use $t$ in nanoseconds. For 500,000,000 ns, multiplying by the inverse factor requires more than a signed 32-bit intermediate. Compare the full product before the shift. The distinction between elapsed ticks and a limit printed in ticks matters whenever a debugger fails to collect all participants.

### 5 · Map topology before reading masks

**Static.** Four physical cores and eight threads call for four in the physical-core replacement. Under a contiguous APIC enumeration starting at zero with two siblings per core, adjacent pairs share a core. Logical 3 and 7 then occupy different cores. This conditional mapping requires the boot processor, MADT order and extended CPUID leaf 8000001E. Compare per-thread EAX and EBX with the kernel's [topology construction](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/cpu_topology.c#L78-L154). The shared last-level cache cannot select two particular victims by itself.

The four inspected configurations agreed on the patch array. Only the physical count in the first four entries differed from the comparison array. Fifteen entries qualify by version and enabled state. A qualifying expression can still miss the executable.

| Index | Darwin 25.6 selection | What to check in the executable |
| --- | --- | --- |
| 0–2 | Out | Early core-count replacements use different registers and instruction lengths through 22.3 |
| 3 | In | The 22.4+ five-byte move supplies four in EDX. Eight would erase the intended two threads per core |
| 4 | In | Commpage skips the Intel miscellaneous-enable read. RDTSC remains available |
| 5 | In | Cache enumeration selects extended leaf 8000001D instead of leaf 4 |
| 6–7 | In | Skip signature preparation and provide a synthetic revision of 186 for the microcode query |
| 8 | In | Supply a low processor flag byte of one in place of platform identification |
| 9 / 10 | Out / in | Leaf-seven checks use distinct displacements across Darwin 24. Verify actual feature enumeration separately |
| 11 / 12 | Out / in | Old vendor text replacement gives way to a branch bypass in CPU identification |
| 13 / 14 | Out / in | Later path selects the Penryn signature 78EA4FBC. Confirm the inlined match |
| 15 | In | Early init skips Intel performance-register work. Two reads are recognizable despite the three-read description |
| 16 | In | A version comparison becomes padding. Inspect the enclosing branch before assigning intent |
| 17 | In | PCI probing changes a condition nibble to avoid ten-bit tags |
| 18 | Disabled | AM5 hotplug enumeration bypass has no control here |
| 19 | In | Three scheduler matches expected around quantum expiry, unblock and invocation |
| 20 | In | Two matches expected around invocation and dispatch. Inspect displacement changes in the installed build |
| 21 / 22 | Out | Earlier PAT alternatives end before Darwin 24 |
| 23 / 24 | In / disabled | Mixed memory types selected. The alternative would make every slot write-back |

The [topology fallback](https://github.com/acidanthera/OpenCorePkg/blob/1.0.8/Library/OcAppleKernelLib/CpuidPatches.c#L2275-L2318) can synthesize 0x00040008 and bypass validation. A successful boot therefore cannot validate the input. Entries 19 and 20 suppress time-order checks. Suppression does not synchronize clocks. The mask on the displacement distinguishes 0x480 from 0x490. [Patch review 215](https://github.com/AMD-OSX/AMD_Vanilla/pull/215) provides a concrete alternative pattern for 25.4 onward. Reproduce search bounds, masks, counts and skip behavior against the matching executable and inspect both branch destinations. The exact kernel and matching symbols were missing. None of the 15 bodies reported a non-monotonic clock panic.

The [PAT initialization](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mtrr.c#L347-L362) touches slot six. Entry 23 instead writes both halves as 00070106, repeating WB, WC, UC-minus and UC. Slot six is UC-minus. Physical range attributes and page-table selection still determine actual caching. Treat a blanket WB change as a confounder, especially for MMIO.

#### PAT and MTRR · which mapping could falsify the idea?

**Static.** [XNU memory types, 347–362 and 690–710](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mtrr.c#L347-L362) separate PAT selection from range programming. Index the two sets of four entries using the mapping's page size and the PAT, PCD and PWT bits. Then intersect the selected type with the applicable physical MTRR. Reading the patch comment alone would miss the change to index six.

| Range to classify | What to collect | What a mismatch could explain |
| --- | --- | --- |
| Shared Vega memory backed by ordinary RAM | Physical range and every alias of the same frame | Unexpected cache traffic when CPU and graphics alternate ownership |
| Framebuffer or GART aperture | Effective write-combining policy and observed write throughput | Slow updates when a surface lands on a less cacheable slot |
| Device register BAR | Mapping length, ordering policy and paired issue and return times | Visibility and ordering errors under an unsuitable memory type |

**Hypothesis.** A slow MMIO read would support measuring the interconnect. It cannot select a PAT entry by itself. Capture the installed PAT, range policy and repeated execution site before associating this with half a second of lost progress. Keep entry 23 fixed during the graphics comparison.

### 6 · Three independent meanings of clock stability

**Static.** [ForgedInvariant 1.5.0](https://github.com/ChefKissInc/ForgedInvariant/blob/v1.5.0/ForgedInvariant/TSCSyncer.cpp#L14-L72) uses family 17h hardware control bit 21 to anchor the counter rate to P0. A rendezvous collects the largest per-thread reading and writes the synchronized target after a barrier. Rate stability, inter-thread alignment and conversion factors can fail independently. A constant offset cancels in a same-CPU deadline difference. A rewrite between reads does not. Cross-CPU ordering remains sensitive to residual offsets.

The power component can abort when its guarded register writer is missing. The dispatch table, removal routine and frequency symbol can independently gate initialization. Both source headers use dispatch revision 102. That number cannot establish the layout of kernel-internal structures on this build. Check that the legacy P-state profile is selected on family 17h models 10h through 2Fh and establish CPPC capabilities and requests separately.

An enabled policy can target P1 at 80% of P0 after validating both states. Its utilization thresholds are 38% and 12% with an accumulation interval around 150 ms. It favors already awake CPUs and includes a startup rendezvous without ordinary interrupts. A callbacks-only configuration using `-amdnoidle` still needs independent verification of the loaded policy. The `amdcstate=1` setting prevents the extension's CC6 transition. It does not disable firmware idle globally. DummyPowerManagement covers an older Intel provider. The driver power timeout quirk deals with setPowerState deadlines, and the local APIC quirk was off.

The [idle path](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/pmCPU.c#L103-L206) marks the address space idle before dispatch. The [low-bit convention](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/pmap.h#L834-L881) lets the sender retire such a CPU. The default idle loop enables interrupts and halts. Masking ordinary interrupts alone does not block NMI. A transition stuck before the marker, a slow device access, firmware execution or an already active NMI could still delay observation. INIT and SIPI belong to processor initialization.

The power comparison needs version discipline. The inspected 3.46.0 implementation differs from the older 0.7.2 lineage. Inspect registration against the dispatch interface revision 102, internal symbol resolution and actual callback entry. A sensor provider and a power provider have different roles. The examined dispatch supplies MachineIdle and CPU selection while leaving the PM IPI handler empty. With no C6 port it also enables interrupts and halts. The optional deeper path reads the C-state base from C0010073 and uses a port offset of one. Disabling that transition in software cannot prove a firmware-wide state change.

Processor selection, P-state changes and sensor transactions add further variables. On Picasso the power and graphics paths can both address the management unit. Shared mailbox traffic is a contention hypothesis. A later comparison should separate registration under idle suppression from the subsequent idle-policy change and record callback entry. The earlier 93.78-second failure with the pair enabled already argues against a simple missing-driver remedy. Keep the pair disabled for the graphics comparison.

#### Idle dispatch and the graphics mailbox

**Static.** Compare the power driver's initialization with the graphics library before assigning a shared lock. On Raven and Picasso the register triplets for command, argument and response are 3B10A20 / 3B10A88 / 3B10A80 for RSMU and 3B10528 / 3B10998 / 3B10564 for MP1, in hex. The comparison graphics path raises SDMA and graphics power through SMU9 messages. A mailbox diagnostic at startup can overlap a transition. The local binary's lock scope and message ordering have not been matched to the public tree.

**Hypothesis.** If contention starts before recovery, transaction latency should rise before the first compute-queue failure. If it appears only inside diagnosis, it may prolong collection. Capture timestamps for request, first response and reset separately. Disabling compute context save and restore does not cover every queue, page-table or power transition. Establish a matched active control before changing a second policy.

### 7 · A storage return address is not a lock owner

**Static + log.** The CtlnaAHCIPort comparison uses the 341.0.2 comparison image whose build identity matched A15. This cannot establish runtime byte identity. Four storage samples share `ProcessAHCIRequest+0xf3`. In the comparison image the entry sits at offset 0x64E0. A load at 0x65B7 prepares the gated action at 0x673A. The indirect call at 0x65CD leaves 0x65D3 on the stack. Stack cleanup starts there and the return follows at 0x65E1. The frame therefore admits the entire dynamic call beneath the gate.

In row A15 the saved action register also resolved to 0x673A. The interrupted instruction was in the kernel. Rows 09, 11 and 15 shared a position 0x7816 before the first interrupt return landmark. Four saved flags were 0x246 with IF set. A page fault through APFS, block storage and AHCI request submission can produce this stack without an NCQ completion handler spinning. Recover the matching kernel symbols and sample the owner and waiter together before naming a lock.

The device matched a generic AHCI description, yet removing the compatibility layer lost the boot volume. A single-CPU trial stopped during PCI configuration. Neither generated a valid workload control.

### 8 · Exposure and competing predictions

Of eleven TLB events, five occurred by 180 seconds, five more by 600 seconds and one later. For Tahoe alone those bins contain three, five and one. The long event at 1,792.689 seconds is why five minutes of survival has limited value. No event was proven to have occurred in uninterrupted idle.

| Rows | Simultaneous observations | What would weaken the interpretation |
| --- | --- | --- |
| 08, 09, 10 | Compute queue disruption roughly 110, 5–6 and 158 s earlier | Equal failure density without acceleration at matched work |
| 08, 09 | USB controller register access alongside GPU or storage | Normal doorbell completion before the first lost response |
| 02, 11 | GPU diagnostics with storage submission | Repeated stalls without either stack |
| 14, 15 | VM and file activity without a proven preceding reset | Ordered traces showing a graphics stall before both waits |

**Ranking.** Shared device delay or recovery is first because different paths recur in pairs. The inverse conversion is second because it predicts specific tick counts yet leaves the absolute waits intact. Firmware, idle transition and gate contention remain third. A matched symbol trace or an earlier independently timed interrupt stall can reorder all three. The [later screen](screen.md) strengthens the case for controlling graphics exposure but changes three inputs together.

<a id="ethernet"></a>

## Q2 · en0 receives, AppleUserECM burns CPU, peers hear nothing

### 1 · Locate the last positive observation

**Observed.** The USB 10/100 interface negotiated full duplex at 100 Mb/s. Wireless retained the default route. The wired trace had ten outgoing DHCP packets and no incoming DHCP. Without message classification these cannot be counted as ten independent discoveries. A later attempt had no DHCP packets in either direction. The same adapter under Windows obtained a lease and completed a bound web request. The reported Linux control lacks a matched descriptor trace.

The active USB configuration was the second of two. The station address matched the host and passed unicast and nonzero checks. Both transmit and receive were enabled, filters looked plausible and the maximum segment was 1,514 bytes. None establishes that the outgoing frame preserved those values. The configuration number has meaning only within this descriptor set.

Two local interfaces each injected and locally captured a 60-byte ARP probe. Wireless to Ethernet produced one cross-capture, the opposite direction zero. Gateway replies split the same way. Other unicast traffic reached wired receive. The stimulus used an unspecified sender address and required an exact first-42-byte match. The AP, tag insertion, source rewriting, duplicate suppression or observation window could break that match. The two interfaces shared a host, a particularly poor substitute for an ingress mirror.

**Observed.** In a separate control the cumulative transmit increments were 1, 9 and 3. Receive increments were 8, 7 and 8. The middle window carried eight submissions. Subtract the mean of the two idle windows and the excess is seven. A single background pair cannot support a packet success percentage.

The [three later repetitions](wired.md) gave 8/12/3, 0/10/0 and 4/8/2. The same estimator gives 6.5, 10 and 5. The second estimate exceeds the stimulus. That alone rules out treating the estimator as a delivery count. Local observation recovered all 24 probes and transmit errors stayed at zero. Two driver processes each had 36 CPU samples with medians 89.5% and 0%. No complete call graph or interval-specific attribution survived. The subsequent loss of remote control also coincided with a recovered kernel failure. It cannot classify the wire fault.

### 2 · Separate submission, completion and the line

**Static model.** CDC ECM commonly uses class 02 subclass 06 for control and class 0A for data. An alternate setting may expose the bulk pair only after the idle setting. Read actual descriptors before assuming alternate numbers. Notification interrupt IN, bulk IN and bulk OUT can each fail independently. NCM uses subclass 0D with transfer blocks. A vendor-specific interface may require a chip header and a different initialization sequence. Changing a driver name cannot change a device's framing contract.

```text
local capture → submission queue → buffer pool → bulk OUT request
                                              ↓
                               transfer ring → doorbell → device FIFO → MAC → PHY → ingress
                                      ↓
                              completion event → buffer returned
```

The two USB snapshots show AppleUserECM submitting an asynchronous bundled operation, enqueueing a descriptor, ringing the doorbell and entering the host controller's register read at +0x21. The sample does not identify endpoint direction or transfer completion. The public [submission](https://developer.apple.com/documentation/networkingdriverkit/iousernetworktxsubmissionqueue) and [completion](https://developer.apple.com/documentation/networkingdriverkit/iousernetworktxcompletionqueue) interfaces justify a queue model. Pool size, retry behavior and the actual hot callback remain unknown.

**Static comparison · RTL815x.** A reference adapter implementation separates the station register at 0xC000, receive policy at 0xC010 and enable flags at 0xE813. Bits 2 and 3 enable TX and RX. An empty transmit FIFO flag at 0xE610 and tally reset at 0xE800 have different meanings. A zero support flag in the CDC statistics descriptor indicates an unavailable statistic. It cannot count successful transmissions.

| Offset in the 64-byte PLA tally | Little-endian interpretation |
| --- | --- |
| 00, 08 | Two 64-bit packet counts, TX then RX |
| 10, 18 | TX errors in 64 bits and RX errors in 32 bits |
| 20, 24 | Two 32-bit collision categories |
| 3C, 3E | Two 16-bit counters for aborted transmissions and underruns |

The comparison driver reads from 0xE890 and separately advances software TX counts on USB completion by the number of frames in an aggregate. The field trace preserved a decoded value without the original reader, transfer index or raw bytes. Register identity, wrap, reset history and endian conversion remain conditional. Even a correct hardware tally might increment at FIFO acceptance. Its precise latch point needs independent observation. No register writes or counter resets are needed.

### 3 · Which mechanism would leave this trace?

| Rank · hypothesis | Prediction | Observation that changes the ranking |
| --- | --- | --- |
| 1 · ECM assembly or MAC/PHY transition | Bulk OUT arrives while segment size, tag, link power or physical signaling prevents valid ingress | Three complete, byte-matched bursts at the first switch move the search downstream |
| 2 · Driver completion or retry loop | A depleted pool or repeated notifications keep one service busy even without useful traffic | Distinct sleeping stacks and clean completion progress during the fault lower this explanation |
| 3 · Path or observer bias | Hub timing, bridge filtering, VLAN policy or forwarding isolation hides valid traffic | Independent direct receive with the same adapter shifts focus to the original network |

A single root for CPU load and packet loss is optional. If the hot process handles inbound notifications while outgoing frames fail at the PHY, the two outcomes will separate under load.

### 4 · Capture before changing the driver

Map both processes to their control and data services. Compare three five-second samples per process, one at a time, during idle and stimulus. Record only proportions in submit, completion, notification, wait and retry. A missing permission leaves stack attribution pending. Retain normal system protections. Compare the same physical port after one re-enumeration, then a new controller on a different trial. Record negotiated speed and alternate binding at every step.

The [wired worksheet](wired.md) covers local counters and capture. If a powered hub is present, removing it and changing the cable simultaneously destroys the contrast. A different NCM adapter is a practical fallback but changes both device and protocol. The same-build legacy comparison belongs after ingress observation.

<a id="sleep"></a>

## Q3 · Why does the system return immediately?

### 1 · Measure the transition before interpreting the reason

**Observed.** Two three-attempt series produced six first reads of 0x8000 on XHC1 and six zeros on XHC0. In the instrumented series both controllers requested 0x0103. Using each XHC1 request as its own epoch removes wall time and preserves ordering.

| Attempt | D3 logged (ms) | First ACPI return (ms) | Difference (ms) | First XHC1 read (ms) | First XHC0 read (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 1245 | 1235 | 2099 | 2105 |
| 2 | 10 | 1246 | 1236 | 2595 | 2594 |
| 3 | 11 | 1241 | 1230 | 2219 | 2214 |

The six-millisecond range is consistent with a repeatable event after power transition. Firmware entry and exit consume part of this interval. Identifying a USB timer from the delay alone would require the first port event. Both controllers reported loss of power and re-enumeration followed the status reads. A later enumeration cannot identify the first wake source.

All three returns preceded the programmed wake. The observed AC policy had standby, maintenance, network wake and keepalive enabled with hibernation mode 3. Sleep inhibition was cleared before the instrumented tests. To bound suspension bracket continuous time C with two awake-clock reads A1 and A2 at each endpoint. Convert to ns using the platform timebase.

- Lower bound = ΔC − (late A2 − early A1) = 3,482,251,666 ns.
- Upper bound = ΔC − (late A1 − early A2) = 3,482,252,337 ns.

Those bounds cover **all three attempts together**. The 4, 8 and 5 second transaction lengths include work while awake. A 45-second dark maintenance interval can likewise consume time with the CPU running.

### 2 · Evaluate the helper, including its fallback

**Static.** The bridge address is 0x00080001 with child functions 3 and 4 under GP17. The bridge requests GPE 0x19 and deepest state 4. Each child requests 0x19 and 3. Both values include S3. The second member specifies the wake-capable depth. It does not prioritize delivery.

The GPRW helper creates the package consumed by each _PRW method. The firmware advertises S3 and S4, giving a bit set of 0x18. Each normal call intersects the set, so the state passes through unchanged. The cached OS selection helper is bypassed on both paths. Its Windows tests and fallback cannot explain a branch that never ran. An OS-interface rename limited to the DSDT may also leave a separate definition block querying the original interface.

For a request of zero, bit zero fails. Shifting the supported mask right produces 0x0C. The firmware's left-bit scan returns four for OS selections one and two. The right-bit alternative returns three. Both restore eligibility. This is why the [scoped ASL](../reference/X1PRW.dsl) constructs its own package.

The Darwin override is checked in a separate table. The level handler for GPE 19 notifies the bridge, both controllers and the power button with value two. Logging three names cannot order those signals. Removing the shared handler also suppresses notification after wake and risks losing the button path. XHC1 already declares zero in its S0 wake method. That declaration concerns a device while the system stays in S0. The bridge's initial PME policy allows negotiation but does not show the final operating-system agreement.

### 3 · Trace remote wake through each permission layer

A device may have remote wake armed while the port lacks permission for a given link change. A controller may see that change while its PCI function cannot signal the bridge. A bridge may share a platform route with an independent wake source. Resume can itself leave status behind.

**Static.** PMCSR sits four bytes into the PCI power capability. Bit 15 is latched status with write-one-to-clear semantics, bit 8 allows PME, and the low pair encodes power state. The OFF request 0x0103 selects D3 with PME enabled. Reading 0x8000 sees D0 and pending status with enable clear. Writing that same number would clear status. Never infer an OFF write from a resume read.

[IOPCIDevice lines 653–706](https://github.com/apple-oss-distributions/IOPCIFamily/blob/IOPCIFamily-726.0.5/IOPCIDevice.cpp#L653-L706) explain how the first read can be logged even after D0 restoration and cleared before a later observer. The separate [reason update at 747–770](https://github.com/apple-oss-distributions/IOPCIFamily/blob/IOPCIFamily-726.0.5/IOPCIDevice.cpp#L747-L770) may use status alone or require enable as well. A missing reason string cannot certify silence at the input.

At the port, capture connected state bit 0 and link state bits 5–8 alongside change bits 17, 20 and 22. Connect, disconnect and overcurrent enables occupy 25–27. A connected port may watch disconnection while an empty port watches connection. USB2 resume has additional semantics. Several change flags clear on write. Preserve the first read before any acknowledgement. Bluetooth, fingerprint hardware, the reader and the internal hub have separate policies. Runtime remote wake, network magic-packet wake and physical link changes are different stimuli.

### 4 · What the earlier controls removed

| Intervention | Evidence | Residual exposure |
| --- | --- | --- |
| Shared wake package override | One match and empty displayed reason, followed by returns in 4 / 5 / 4 s | AC policy also changed. No paired OFF writes |
| Internal connector classification | Port two evaluated from type 00 to FF, still 0x0103 | Location metadata does not disable controller signaling |
| Hub visibility and reader matching | Firmware visibility changed and restoration was recorded | The isolated session lacked a sleep cycle. Sibling functions remained |
| Device-only remote wake attempt | Hub and reader started armed. Only 2,323 of 4,877 bytes were usable | Confirmation of disarm, scheduling, S3 and restoration was lost. The last two historical panics had zero last-sleep fields |

**Ranked hypotheses.** First inspect XHC1 resume or link change before software clears the port bitmap. Six matching status values make this a useful discriminator. Second inspect the bridge root status and requester information alongside the earliest enabled GPE. A firmware event could precede the visible controller state. Third remove only the external adapter while holding wireless and scheduling fixed. XHC0's clear return status and wake earlier than scheduled reduce support for that branch. They cannot eliminate a cleared event.

### 5 · Two different experiments

**Pending · A and B are mutually exclusive.** Keep an unmodified firmware baseline between the two. A tests a declaration. B would test the downstream power-management request directly.

**A · Declaration.** The [firmware review](wake.md) gives the complete scoped byte change. The original table passed checksum and had a single 27-byte match with no renamed collision. Only the connector edit among seven comparison patterns matched the rebuilt copy. Recompilation changed 45,858 bytes to 45,836. Six unresolved externals and 46 warnings limit that reconstruction. The earlier isolated build produced 141 bytes with no warnings or errors. That number describes the historical candidate, not a compilation of the distributed source.

Offline evaluation changed only the target package from (25,3) to (25,0) under Darwin, retaining the bridge and sibling. A subsequent field preparation also found a unique match and passed configuration validation. Full combined namespace, recovery during suspend and supervised S3 remained open. A control panic halted deployment. A disappearance of the reason accompanied by the same enable request would reject this approach.

**B · Output policy, design only.** Consider only after A has been removed. [PCI policy setup](https://github.com/apple-oss-distributions/IOPCIFamily/blob/IOPCIFamily-726.0.5/IOPCIDevice.cpp#L1466-L1563) translates a special all-ones input to a default state. Combining flags with that sentinel loses the distinction. A diagnostic would require one verified controller function, matching path and class, an explicit nonzero D3 request and a matching calling convention. The S3-disable option 0x10000 belongs to the software interface. It cannot fit a 16-bit hardware register. If the path only uses defaults the experiment has no treatment.

A useful observation would retain XHC0 at 0x0103 and remove XHC1 enable while preserving D3. A status-clear request might appear as 0x8003. If the machine still wakes early, prioritize the bridge and firmware. Losing USB input wake, Bluetooth unlock, reader recovery or display restoration is a failed outcome even if suspension lengthens. A power button and independent scheduled recovery must work first. No live driver or new firmware quirk was tested.

<a id="cards"></a>

## Q4 · Five experiments with exit criteria

### 1 · Prioritize what a result can distinguish

These are protocol designs. The later graphics campaign supplies partial follow-up, not automatic completion of the designs. Scores multiply ordinal information gain, feasibility and reversibility. They are planning weights, not probability estimates.

| Card | Change | Score | Observation window |
| --- | --- | ---: | --- |
| 1 | Submit a known Ethernet burst | 5 × 5 × 5 = 125 | 3–5 min after setup |
| 2 | Toggle graphics acceleration alone | 5 × 4 × 3 = 60 | 10–12 min |
| 3 | Change one ECM selection input | 3 × 4 × 3 = 36 | 5–8 min |
| 4 | Change one controller declaration | 3 × 3 × 2 = 18 | 5–10 min |
| 5 | Compare inverse conversion rules | 4 × 2 × 1 = 8 | Static first, then 10–12 min |

The recovery baseline lacked acceleration. The instrumented graphics candidate also changed audio, USB classification, shutdown handling, verbose logging and recovery timing. A power-on variant added two drivers to the baseline. Another added both to the graphics candidate and altered its recovery interval. Simply comparing the oldest and newest boot would change too many variables.

Construct the control from the graphics candidate with both AMD power and sensor entries absent. Confirm extension order after removal. Hold the independently proven recovery mechanism and its interval constant. This matched design is a proposal. Earlier successful validation of another configuration cannot validate it. The two later acceleration-off controls both completed 24/24. The first ended at 3,638 pageouts and the second at 2,808. The 2,808 endpoint is a useful cross-check when assigning the adjacent boot.

### 2 · Measurement and stop rules

Before boot, compare the effective configuration tree, extension order, build identities and recovery path locally. Validate a separate copy with the same OpenCore release. Preserve the original default and verify that the independent recovery route survives the test duration. A 1,198-second budget cannot cover 1,800 seconds plus startup and retrieval. Stop if the control fails, power is unstable or independent recovery cannot be demonstrated.

At startup record elapsed time, acceleration, power policy, attached devices, physical link and workload version. At every boundary record monotonic time, completed units, pageouts, swapouts, compressor occupancy and responsiveness. After return inspect the preceding body and compare uptime before assigning it. A lost session with no recovered evidence is censored. Restore the starting state after each arm. Separate boot failure, timeout, display-only failure and completed workload.

### Card 1 · Does en0 put a valid frame on the first link?

**Control.** Keep the NIC, cable, port and VLAN fixed. Validate a mirror with a working sender and collect ingress good, CRC, alignment, short-frame and discard deltas. A mirror that drops malformed frames needs hardware counters alongside it.

**Stimulus.** Run three sets of idle, burst and idle, two seconds each. Schedule eight 60-byte submissions 250 ms apart within the middle window with an independent receive loop. A sender that blocks five seconds for every response would invalidate this design. Match length, tag and the first 42 bytes at both observers. Sample both driver processes throughout.

**Decision.** Three independent 8/8 arrivals reject complete TX loss. Move to switch egress, AP isolation and lease policy. Rising errors without good ingress prioritize the physical link. Neither frames nor errors with higher tally counts calls for a direct tap and USB OUT trace. Flat tally plus repeatable hot stacks brings card 3 forward.

**Success and stop.** Require a valid lease with offer and acknowledgement, a round trip to the lab gateway and three bound HTTP 200 responses witnessed at the peer. Score each service separately against a median below 5% over 60 idle seconds. Stop if the wired link carries the only recovery channel. Without independent observation mark first-hop delivery unknown.

### Card 2 · Is acceleration required for this failure?

**Control.** Change only the graphics extension's enable flag. Retain the same CPU settings, storage, topology, memory types, audio and USB map. Avoid introducing a second fallback flag. Verify the accelerator actually disappears in the off arm.

**Stimulus.** The proposed file-backed arm uses eight independent 64 MiB scratch mappings. Touch, change protections, synchronize, revisit and release for three 45-second intervals separated by 30 seconds. Use identical time after login and include the subsequent quiet period. File mapping alone cannot prove actual page-in. Count completed cycles, faults and bytes. The later [anonymous pressure runs](pressure.md) used different backing, different sizes and different logging.

**Decision.** A matched failure without acceleration weakens necessity and advances timer and kernel symbol work. If only accelerated trials repeatedly show a GPU stall first, look for the first delay in GPU page-table invalidation, management traffic or register access. Lower throughput leaves the comparison unresolved. Restore the original flag after each arm. Limited desktop function makes the off arm unsuitable for the accelerated acceptance criterion.

**Follow-up observed.** The [four-build comparison](screen.md) includes a 103.591 s IPI timeout in a graphics recovery stack and a later upstream CPU 2 timeout with CPU 0 and 5 spinlock reports. A fork with display and protection changes passed twice. Hold the binary fixed for the next argument comparison. Separate protection effects only in recoverable lab conditions. A signing termination ends that trial immediately.

### Card 3 · Does the same adapter behave differently after rebinding?

**Pending prerequisite.** Inspect the exact installed build offline for legacy class and product matching and the debug argument branch in both user-driver components. Without both prerequisites the comparison has no defined intervention. The field team skipped this arm.

The candidate argument is `AppleUserECM-debug=0x1` on a separate boot copy. A proposed effect is early exit of control and data services allowing a legacy driver to bind. Preserve the normal security policy. Check effective arguments, parent and child services, driver start, a valid station address and an attached BSD interface. Argument delivery alone cannot certify a changed binding.

Repeat card 1. Recovery of both throughput and CPU after confirmed rebinding supports driver dependence. CPU improvement alone leaves transmission open. Missing interface, invalid station value or unchanged service makes the comparison invalid. If both bindings fail, hold the port fixed and compare a known NCM control. Remove the argument and verify the original services and wireless route.

### Card 4 · Did the declaration change actual PME policy?

**Gate.** Proceed only after the pressure control and independent wake recovery pass. Use the scoped rename and wrapper as a single treatment. Keep the same hub, wake permissions, AC conditions and idle eligibility. Preserve the original sleep policy and schedules. Arrange one supervised wake with enough margin for a measured 30-second entry delay and 90 seconds asleep.

```sh
pmset -g sched
pmset -g custom
pmset -g assertions
pmset -g log | grep -Ei 'Entering Sleep|DarkWake|Wake from|Wake reason|FullWake|SleepService|RTC'
```

Bracket each continuous reading with the two awake reads on both sides. Require one S3 entry and one resume in a single boot, at least 90 seconds to first dark or full return and at least 90 billion ns by the conservative lower bound. Verify the intended event, panel, input, Bluetooth, wireless, prior wired state and original policy. Require three out of three separate sessions with restoration checked between them.

Collect paired OFF writes and first ON reads per controller. The PM capability is ID 1 with PMCSR at offset four. Preserve unknowns if early recording is unavailable. An unchanged enable and missing reason rejects the declaration strategy. A genuine disable with the same delay raises the bridge hypothesis. Remove the two changes together and only the test schedule. Stop on any loss of recovery or input.

### Card 5 · Does timing correction change the original failure?

**Static design.** Compare two otherwise identical builds of 1.0.8. Only the two inverse numerators at 1697 and 1708 would differ. The proposed rule uses the largest unsigned 64-bit value for both. No modified image was booted. Turning off the entire CPU information quirk would also change topology.

First confirm the branch and four live factors independently. Rule out downstream compensation. Require a reproducible unmodified build, equivalent logging, an isolated recovery route and a driver inventory held constant. A source comparison alone cannot satisfy these conditions.

Measure requested and actual interrupt intervals by mode against an independent reference. Retain idle interrupts per second, latency quantiles, absolute elapsed time and the same completed workload as card 2. A wall clock matching another computer can coexist with early one-shot interrupts.

| Result | Update |
| --- | --- |
| Debugger interval changes alone | The anomaly changed what could be collected |
| Early firings disappear while TLB failures remain | The inverse conversion affects scheduling but cannot explain all failures |
| Early firing and failure frequency both fall with matched exposure | Repeat under a blinded boot order and increase duration |
| No coefficient change | Verify patch hits and the loaded path before interpreting the arm |

Any APIC, timekeeping, USB or boot regression ends the trial. Return to the verified original. Do not provoke a panic to obtain a timing sample. Defer the power comparison until a matching kernel kit can resolve the shared instruction and the dispatch layout.

<a id="corpus"></a>

## Appendix A · The fifteen earlier reports

Seconds are measured uptime. CPU and snapshot numbers are decimal. Masks are hexadecimal. A question mark means truncation. A dash means the field was absent or inapplicable. The diagnostic numbers are source lines in the panic, including older line 3092. The first three reports used verbose debug settings with a different debug mask. The next three changed input, audio or verbosity during startup. Rows 07–15 shared the later diagnostic argument set documented in the [ledger](screen.md). Full boot identity remains unresolved for rows 01–06 and 11. The last two share a configuration by boot reconstruction.

| Row | Uptime s | Build | Family / line | Mask | Panic CPU | NMI order | Context at collection |
| ---: | ---: | --- | --- | --- | --- | --- | --- |
| A01 | 208.893 | 25G429 | watchdog | — | 2 | — | WindowServer missed 121 seconds of check-ins |
| A02 | 114.366 | 23J631 | TLB | ? | ? | 4,2 | GPU diagnosis and restart paired with policy verification and AHCI |
| A03 | 127.531 | 23J631 | 3092 | 0x4 | 0 | 2 | Indexing with X6000 hardware validation and triage |
| A04 | 24.341 | 25G429 | NRed | — | 4 | — | Framebuffer connector route unavailable |
| A05 | 11.899 | 25G429 | #PF | — | 4 | — | Fault initializing Vega capabilities |
| A06 | 12.254 | 25G429 | #PF | — | 4 | — | Fault populating the hardware firmware directory |
| A07 | 464.150 | 25G429 | 3101 | 0x50 | 3 | — | Range removal while faulting compressed APFS data |
| A08 | 508.662 | 25G429 | TLB | ? | ? | 0,2 | ECM register read paired with X5000 diagnostics |
| A09 | 346.356 | 25G429 | TLB | ? | ? | 0,6 | ECM doorbell and AHCI submission |
| A10 | 550.129 | 25G429 | 3101 | 0x8 | 6 | 3,1,0 | Two user-mode samples plus X6000 interrupt. Requesting process truncated |
| A11 | 229.854 | 25G429 | TLB | ? | ? | 4,2 | GPU recovery and indexing I/O |
| A12 | 1792.689 | 25G429 | 3101 | 0x45 | 4 | — | Processor statistics and VM copy. Prior sleep makes wall-time inference uncertain |
| A13 | 150.703 | 25G429 | 3101 | 0x5 | 4 | — | Network slab release and page protection |
| A14 | 164.453 | 25G429 | 2888 | 0x88 | 4 | — | Memory advice, synchronization and page-list wait |
| A15 | 109.970 | 25G429 | TLB | ? | ? | 7,0 | AHCI page-in and local APIC timer |

Rows 03, 07, 10, 12, 13 and 14 preserve a final mask. Rows 02, 08, 09, 11 and 15 preserve only partial TLB evidence. Rows 01 and 04–06 belong to different failure classes. The recovered 111.342-second incident belongs to the later comparison and cannot retroactively fill row A15.

<a id="sources"></a>

## Appendix B · Public reference index and evidence legend

| Field series | Material retained in this edition | Limit |
| --- | --- | --- |
| U1 | Fifteen panic bodies reduced to relative times, CPU sets, paths and contexts | Selected failures, incomplete final lines |
| U2 | Four configuration comparisons, 25 patch entries and PM dispatch inspection | Runtime hits unresolved |
| U3 | Boot conversion pairs and debug instruction observations | Interrupt traces pending |
| U4 | DHCP counts, cross-capture, adapter state and four burst series | Ingress and raw counter layout pending |
| U5 | Controller transitions, clock brackets and namespace checks | No live test of the proposed pair |
| U6 | Later boot outcomes and pressure summaries | Variable touches, two fork successes and two reference successes |

### Kernel crosswalk

- [Earlier x86 pmap, 3086–3093](https://github.com/apple-oss-distributions/xnu/blob/xnu-10063.141.1/osfmk/x86_64/pmap.c#L3086-L3093) and [Tahoe comparison, 2751–3161](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/x86_64/pmap.c#L2751-L3161). Compare immediate and deferred diagnostics before matching line numbers.
- [Signal processing, 769–802](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/mp.c#L769-L802), [time conversion, 259–298](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/tsc.c#L259-L298) and [timescale, 324–351](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/rtclock.c#L324-L351).
- [CPU selection, 1002–1005](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/cpuid.c#L1002-L1005), [scheduler checks](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/kern/sched_prim.c#L3025) and [dispatch interface](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/pmCPU.h#L40).

### Boot and drivers

- [Versioned OpenCore specification](https://github.com/acidanthera/OpenCorePkg/blob/1.0.8/Docs/Configuration.tex#L1040-L1121) and [AMD comparison array](https://github.com/AMD-OSX/AMD_Vanilla/blob/eaf52ef292abf4ebec899df6d48626569ba50cc6/patches.plist). Compare ordered entries and actual match counts.
- [Clock synchronization](https://github.com/ChefKissInc/ForgedInvariant/blob/v1.5.0/ForgedInvariant/TSCSyncer.cpp#L14-L72) and [AMD power comparison source record](https://github.com/DrogaBox/ryzenstatus-utils/blob/v1.95.9/SMCAMDProcessor_Source/AMDRyzenCPUPowerManagement/AMDRyzenCPUPowerManagement.cpp). Compare initialization at 617–647 and dispatch at 745–779. Release labels alone cannot establish a local binary match.
- [Official graphics control](https://github.com/ChefKissInc/NootedRed/releases/tag/v0.8.10) and [fork release metadata](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4). Numeric release references keep personal account names out of the published text.

### Bus and power

- [USB transfer API](https://developer.apple.com/documentation/usbdriverkit/iousbhostpipe/asyncio) and [adapter source record](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/r8152.c). Compare register declarations at 40–102 and 282–302, tally layout at 805–819, host completion at 2257–2259 and hardware fetch at 9082–9103.
- [PCI wake options](https://github.com/apple-oss-distributions/IOPCIFamily/blob/IOPCIFamily-726.0.5/IOKit/pci/IOPCIFamilyDefinitions.h#L357-L368) and [controller transitions](https://github.com/apple-oss-distributions/IOPCIFamily/blob/IOPCIFamily-726.0.5/IOPCIDevice.cpp#L653-L706). Compare with [ACPICA tool releases](https://github.com/acpica/acpica/releases).

For the package contract, consult ACPI Specification 6.6, chapter 7, Power and Performance Management. For reproducibility, use the pinned tags or object revisions above. API records expose source or release metadata. Upstream projects retain their own licenses. The unresolved dependencies are the exact kernel symbols, complete firmware namespace, two driver executables with confirmed binding, first-switch measurements and independent timer trace.

### Additional comparison material

Source records below preserve public revisions and driver entry points. Community reports motivate controls and carry no weight in the measured success counts. The AMD family reference is the Processor Programming Reference companion OSRR 56255, page 76. The wake package definition is in ACPI 6.6 chapter 7. These two standards are cited by publication number because the original PDF endpoints refused automated retrieval.

- [XNU tags](https://github.com/apple-oss-distributions/xnu/tags)
- [Live pmap comparison](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/x86_64/pmap.c#L2909-L2910)
- [Assembly clock reader](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/x86_64/machine_routines_asm.s#L80-L88)
- [Processor numbering](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/cpu_threads.c#L180-L193)
- [Physical core replacement](https://github.com/AMD-OSX/AMD_Vanilla/blob/eaf52ef292abf4ebec899df6d48626569ba50cc6/README.md#L23-L35)
- [Proposed patch set](https://github.com/AMD-OSX/AMD_Vanilla/blob/a174cca80efe2377fde3b902666c70863ea66454/patches.plist)
- [Separate laptop comparison](https://github.com/Kingtous/thinkbook14p-Gen2-ACH-hackintosh/blob/main/docs/TAHOE-MAINTENANCE-2026-10-23.md)
- [Clock support notes](https://github.com/acidanthera/CpuTscSync#readme)
- [Native halt path](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/pal_native.h#L40)
- [Halt semantics](https://www.felixcloutier.com/x86/hlt)
- [OpenCore quirks](https://github.com/acidanthera/OpenCorePkg/blob/1.0.8/Docs/Configuration.tex#L2386-L2399)
- [Sensor tree](https://github.com/DrogaBox/ryzenstatus-utils/tree/v1.95.9)
- [Earlier power implementation](https://github.com/trulyspinach/SMCAMDProcessor)
- [Power profiles](https://github.com/DrogaBox/ryzenstatus-utils/blob/v1.95.9/SMCAMDProcessor_Source/AMDRyzenCPUPowerManagement/AMDRyzenCPUPowerManagement.hpp)
- [Registration checks](https://github.com/DrogaBox/ryzenstatus-utils/blob/v1.95.9/SMCAMDProcessor_Source/AMDRyzenCPUPowerManagement/AMDRyzenCPUPowerManagement.cpp)
- [Idle callbacks](https://github.com/DrogaBox/ryzenstatus-utils/blob/v1.95.9/SMCAMDProcessor_Source/AMDRyzenCPUPowerManagement/pmAMDRyzen.c)
- [Graphics management interface](https://github.com/steve12311/NootedRed/blob/v0.9.0/NootedRed/HWLibs.cpp)
- [CDC definitions](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/include/uapi/linux/usb/cdc.h)
- [USB network model](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/usbnet.c)
- [DriverKit presentation](https://devstreaming-cdn.apple.com/videos/wwdc/2019/702vygott3n041/702/702_system_extensions_and_driverkit.pdf#page=115)
- [Adapter registers](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/r8152.c)
- [Tally structure](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/r8152.c)
- [Tally retrieval](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/r8152.c)
- [Power filters](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/r8152.c)
- [CDC matching](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/net/usb/cdc_ether.c)
- [Device reset](https://developer.apple.com/documentation/usbdriverkit/iousbhostdevice/reset)
- [Legacy binding example](https://github.com/AmeerJ97/rtl8153-macos-legacy-ecm-workaround)
- [Driver investigation](https://github.com/AmeerJ97/rtl8153-macos-legacy-ecm-workaround/blob/main/docs/investigation.md)
- [Configuration selection](https://developer.apple.com/documentation/usbdriverkit/iousbhostdevice/setconfiguration)
- [Alternate setting](https://developer.apple.com/documentation/usbdriverkit/iousbhostinterface/selectalternatesetting)
- [Alternate adapter example](https://github.com/yutingli1123/RTL8156Kext)
- [Adapter specifications](https://www.asix.com.tw/en/product/USBEthernet/High-Speed_USB_Ethernet/AX88179A)
- [Community observation](https://discussions.apple.com/thread/256310012)
- [Port flags](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/usb/host/xhci-port.h)
- [Hub transition policy](https://github.com/torvalds/linux/blob/19ccdec18fd37b0d8444f1eccf231f2e344450a2/drivers/usb/host/xhci-hub.c)
- [Platform initialization](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/AT386/model_dep.c#L1186-L1189)
- [Clock reporting](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/bsd/dev/i386/sysctl.c#L837-L869)
- [Kernel tree](https://github.com/apple-oss-distributions/xnu/tree/xnu-12377.121.6/osfmk)
- [Prior mapping revision](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.101.15/osfmk/x86_64/pmap.c)
- [Commpage](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/i386/commpage/commpage.c#L394)
- [PCI tree](https://github.com/apple-oss-distributions/IOPCIFamily/tree/IOPCIFamily-726.0.5)
- [Patch array](https://raw.githubusercontent.com/AMD-OSX/AMD_Vanilla/eaf52ef292abf4ebec899df6d48626569ba50cc6/patches.plist)
- [Boot source](https://github.com/acidanthera/OpenCorePkg/tree/1.0.8)
- [Invariant release](https://github.com/ChefKissInc/ForgedInvariant/tree/v1.5.0)
- [Clock utility](https://github.com/acidanthera/CpuTscSync)
- [ACPICA package index](https://deb.debian.org/debian/pool/main/a/acpica-unix/)
- [Disassembly tooling](https://pypi.org/project/capstone/5.0.6/)

<a id="followup"></a>

## Addendum · What changed after the investigation?

**Observed · later campaign.** The [accelerated comparison](screen.md) produced two short passes with pre-release.4, `-NRedDisplayFix` and CSR Data `430A0000`. The first load lasted 287 seconds and the second 295. Each returned 24 worker results with no new panic observed. Each reached 12 GiB touched under a 14 GiB cap. The acceleration-off pair also completed. The intervening upstream failure at 111.342 seconds became attributable after the next boot.

**Inference.** This changes the operational choice of a candidate for retest. It cannot retrospectively prove that the X5000 diagnosis stack initiated a shootdown failure, or that the clock coefficient improved. The bootloader was held fixed throughout the later comparison.

**Pending.** Keep all five cards open. Separate the binary, argument and protection variables on a recoverable copy, then require at least 30 continuous minutes per trial. No live S3, first-hop ingress or corrected timer comparison has closed those questions. [Contribution protocol](../CONTRIBUTING.md)

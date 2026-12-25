# S3 and Bluetooth · rounds 70–76

**Field update · 2026-12-26 · X512DA · Tahoe 26.7.4 (25G429)**

The [round-65 PME change and 67b radio cycle](sleep-bluetooth.md) remain the baseline. The first stopped early wake in short trials. The second closes the old Bluetooth ports before sleep and opens new ones on return. Faster variants shortened the wait for scanning. None kept the original hub and radio objects alive.

| Round | Question | Measured result | Adopted? |
| --- | --- | --- | --- |
| 70 | Reopen when USB is ready? | First LE scan 3.488 s after wake, hub removed | No |
| 71 | Does a persistent state field explain the timeout? | Two entry halt failures and 23 return exceptions in 25 transitions | Analysis only |
| 72 | Does early reopen also work after a return exception? | About 3.3 s to scan, temporary lookup failures | No |
| 73 | Which call requests teardown? | Saved-state marker set, PMCS attribute read, then exception on the same thread | Probe only |
| 74 | Can a successful controller restore retain the hub? | Restore returned 0, port already disabled before Run | No |
| 75 | Can a shorter wait pass without a crash? | 3.484 s to scan with a replacement daemon | No |
| 76 | Can AC sleep notifications skip Bluetooth Off? | Three approvals, no Off call in the harness | Guard applied, real S3 pending |

## 70 · Wait for the replacement USB interfaces

F70 was one real S3 cycle. The agent waited for both interfaces on the new Bluetooth device to become active and idle. XHC1 timed out halting on entry and the hub disappeared. The first LE scan came **3.488 s** after the whole-second wake timestamp.

From USB re-enumeration to scan the interval was **2.840 s**, against **7.334 s** and **7.962 s** in 67b D and E. Those comparisons start at enumeration. Scanning does not measure first input. The trial missed the link-retention goal and 65 + 67b was restored.

## 71 · Two paths to removal

The persistent `+0x2b0` field explanation for an immediate timeout is excluded for D and F70. A state stuck outside 1 would take the HCE branch (exception `0x10`). Both timeouts took exception `0x02` after passing state 1 with HCE=0 and HCHalted=0 on the final checks. A transient change remains possible. The deadline itself was not timed.

Adding F70 to the earlier 24 transitions gives **2 entry halt failures and 23 return lost-power events**. Bluetooth re-enumerated in all 25 transitions. In all 23 return cases the D0 `0x8000` log followed the exception log by **1–43 ms**. That later line cannot identify the value used at the decision point.

## 72 · Repeat on the return path

In one RTC sleep (G72), the hub was removed again. Wake to first scan was about **3.3 s**. Re-enumeration to scan took **2.577 s**, 5.385 s less than E. System name lookup failed at +45 s and +74 s while direct DNS and fixed-IP TLS worked in follow-up checks. Ordinary requests succeeded at +81 s and +115 s. The cause is open. The faster agent was withdrawn.

The PCI property `IOPCIPMCSState` read `0x8000` about 16 s before sleep. The current value at the D3 write was 0. The return callback saw `0x8000` about 1.25 s after the exception log. Neither callback sampled the decision itself.

## 73 · Trace the first exception (J73)

At 23:58:39.019126716 the XHC1 parent’s `IOPCIPMCSState` attribute returned **0x8000** with PME enable clear. This was a property read. **8.806 µs** later the same thread entered `hardwareException(0x100)` for the first time with the saved-state marker `+0x580=1`. The call was at `0x2f58494`, with argument setup at `0x2f58423`. The alternate `0x2f58132` path was excluded. No XHC1 restore entry was seen in this trace.

`pmset` recorded 154 s of normal sleep with RTC wake. Clock corrections leave exact S3 residency uncertain. First LE scan was +3.246 s from system wake. The agent recorded wake without a matching new Off event. System lookup failed at 23:59:21 and 23:59:55. Ordinary HTTPS returned 200 at 00:00:21.

A single anomalous post-wake file hash for `bluetoothd` matched an anomaly seen again during early boot. Subsequent reads matched the baseline. A signature check also failed without a pre-test control. The cause remains unresolved.

The diagnostic probe temporarily relaxed the DTrace restriction in SIP, reducing kernel protection. The original custom SIP state (`0x0A43`) was restored and checked after reboot. Relaxing protection is not recommended for normal use.

## 74 · Restore succeeded, the port still lost its connection

E74 tested the native restore path with a temporary change to the decision traced above. The restore function and its error handling were intact.

1. At 01:05:56.016978001 XHC1 entered `restoreState`. RSS dropped after the restore request, SRE and HCE stayed zero and the function returned **0 after 1.237 ms**. No XHC1 reset or lost-power exception was observed.
2. **28.002 µs** after return, before the Run write, `PORTSC2 = 0x0a0206e1`. The port was disabled (PED=0), connection change was set (CSC=1) and PLS=7 meant Polling. D74 had the same value just before reset, after teardown had already been requested.
3. The system removed the PRT2 hub (`05e3:0608`) as `hardware connection lost` and enumerated it again at 480 Mbps. The XHC1 object ID stayed the same. Both hub and Bluetooth IDs changed.

Even a successful Apple controller restore did not preserve the port connection here. The power indicator in a port register cannot establish rail voltage or RESET# timing. The trial patch was discarded and 65 + 67b retained.

## 75 · A replacement daemon reached scanning

A75 lacked a wake and B75 lacked a recorded pre-sleep Off. Both were excluded from timing. In C75 the sleep request came at 01:43:47. The existing `bluetoothd` (PID 162) died with **SIGBUS** at 01:43:49.1784, before the accelerated wake branch ran.

The replacement reached scanning **3.484 s** from wake and **2.757 s** from enumeration. The no-crash condition failed regardless of the timing gain. The crash preceded acceleration, so its cause remains open. DNS failed at +26 s. The agent was rolled back to 67b.

## 76 · Check the power source before turning Bluetooth off

The revised sleep guard approves CanSystemSleep directly. On WillSleep it requires explicit Battery power on entry, after querying Bluetooth state and immediately before invoking Off. AC or unknown power skips Off. Only an On result with the second battery check passed creates a pending marker. A failed final check clears it. A power change during an already running action cannot cancel it.

The harness approved Can/Will twice on AC and once with a simulated battery-to-AC change. No marker remained and the test passed with an abort on any Off call. The guard was installed. **Real lid-close and S3 were not re-tested.** The power-mode daemon re-checks its `caffeinate` child on AC. It applies sleep policy at startup and source changes, so external policy edits can persist.

## Open measurements

- Capture hub and radio supplies, RESET# and USB signalling across entry and return. The traces establish host teardown but leave the physical cause open.
- Measure port status before teardown and isolate XHC1 from XHC0. Test whether the entry halt deadline actually expires.
- Repeat battery and lid cycles with a connected peripheral. Record daemon survival, first key or audio, Bluetooth wake and behaviour across login sessions.
- Pair system lookup, direct DNS and fixed-IP TLS before and after sleep. Repeat file integrity checks with a pre-sleep signature control.

[Baseline trials](sleep-bluetooth.md) · [Documentation index](README.md)

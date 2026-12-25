# X512DA · S3 sleep and built-in Bluetooth follow-up

**Field update · 2026-12-25 · Ryzen 5 3500U / Vega 8 · Tahoe 26.7.4 (25G429) · OpenCore 1.0.8**

Short S3 sleep works with the PCI PME-disabled XHCI patch. A clean return of the internal Bluetooth daemon does not follow from that alone. This page records six follow-up rounds — the successful sleep trials, the crash mechanism, a no-popup Bluetooth workaround that passed twice, and the read-only investigation that separated host USB teardown from a hardware power loss claim.

No boot image, patch binary or extracted Apple code is published here. Keep full logs and machine-specific identifiers local.

[Continue to rounds 70–76](sleep-bluetooth-rounds.md) · 2026-12-26

## Result in one table

| Question | Observed | Scope of the claim |
| --- | --- | --- |
| Can the laptop stay in S3 for 90 s or more? | **PASS 2/2** — 151 s and 149 s, RTC wake; PMCSR `0x8003` on entry | AC power, patched OpenCore setting, short run |
| Does the wake-GPRW filter stop the early wake? | **No** — 0.545 s return, XHC1 PMCSR `0x8000`; rolled back | One boot; same immediate-return signature as baseline |
| Does the XHCI patch stop the early wake? | **Yes in these trials** — both controllers entered with PME disabled | XHC0 and XHC1 were changed together; XHC1-only was not isolated |
| Does the internal Bluetooth daemon survive wake without the workaround? | **No** — 24 crash reports, mostly about 33 s after wake | Reports with detailed logs; earlier reports lack logs |
| Does the no-popup Bluetooth workaround pass? | **PASS 2/2** — same daemon PID for 337 s, zero new crash reports at 90 s and 305 s | One login session, two RTC sleeps, about 32 s each |
| Can normal S3, link retention, fast return, Bluetooth wake and no daemon crash all hold at once? | **Not with the current configuration** | Whether other software alone can achieve it remains open |
| Can the hub survive controller restore? | E74 returned 0 but the port was disabled 28.002 µs later | [Rounds 73–74](sleep-bluetooth-rounds.md), one restore trial |
| Can scanning start sooner? | F70, G72 and C75 reached scanning about 3.3–3.5 s after wake | C75 used a new daemon after SIGBUS |
| Does AC skip Off? | Round 76 passed the notification harness | Physical lid and S3 pending |

## 1. Wake filter and PME-disabled XHCI

The earlier [wake analysis](wake.md) found GP17, XHC0 and XHC1 sharing GPE `0x19`. In round 64 an SSDT plus a DSDT rename changed the Darwin `GPRW` return to S0-only. The wake reason changed from `GP17 XHC0 XHC1` to `?`, but the system still returned to D0 after 0.545 s with XHC1 PMCSR `0x8000`. The filter had no sleep benefit and removed the wake attribution, so the configuration was restored to the round-63 hash.

Round 65 instead patched four call sites in `AppleUSBXHCIPCI::enablePCIPowerManagement` so the argument is `0x10003` — D3 plus `kPCIPMCSPMEDisableInS3` — including the init, default and saved-state sites. A debug OpenCore build reported all four replacements at count 1. The release build was restored for the live trials.

| Field | Before filter | After PME-disable patch |
| --- | --- | --- |
| Config hash prefix | `6661013c` | `84a7ca2d` |
| OpenCore EFI hash prefix | `29a0d5ac` | `29a0d5ac` |
| XHC0/XHC1 PMCSR written on S3 entry | `0x0103` | `0x8003` |
| XHC1 PMCSR on the first return read | `0x8000` | `0x8000` |
| `pmset` sleep duration | 4–5 s, repeating | 151 s and 149 s, RTC wake |

`ocvalidate` 1.0.8 reported no issues for the final configuration. On both passing trials the boot session stayed the same, no dark-wake or reboot intervened, and there were no new panic or GPU-restart reports. Vega 8 stayed on Metal 3, Wi-Fi HTTPS returned 200, and the power assertion was restored afterwards.

**Reading the tiny timestamp blip.** A 0.34–0.39 s gap between the kernel's S3 WAKE line and the PMRD return line appears on returning trials. Pairing PMRD sleep completion, S3 WAKE and PMRD resume start across four intervals shows one wake per sleep: the real gaps were 9.47 s, 29.79 s, 146.2 s and 148.3 s. There was no second sleep or second ACPI WAKE. Treat this as a timestamp ordering artifact unless an independent clock disagrees.

**What the patch does not mean.** Rounds 64 and 65 show that `0x8000` is present on return even when `0x0103` was written on entry. The patch suppresses the normal PME wake path; it does not preserve the USB device objects. Removing it brings the early-return risk back.

## 2. Power-source policy daemon

A separate LaunchDaemon reads the power source every two seconds and applies one of two states:

- **AC power** — set `SleepDisabled 1` and keep a root `caffeinate -i` child alive, preserving remote access.
- **Battery power** — terminate that child and set `SleepDisabled 0`, so closing the lid can enter S3.

On AC it re-checks the managed child. Sleep policy is applied at startup and on power changes. The measured cost was about 0.2% of one core for the Bash loop plus about 1.5% of one core for the polling call. The battery branch, AC return, keep-alive restart and one-line `uninstall` path were exercised; physically unplugging the charger and closing the lid was not.

## 3. Why `bluetoothd` aborts about 33 seconds after wake

Rounds 65 and 66 collected the daemon timelines. On return, USB re-enumerates, but `bluetoothd` can stop after `trying to acquire USB Transport` without reaching `Acquired USB ports successfully`. Its LE Set Scan Parameters command (`0x200B`) then fails with `STATUS 1205`, leaving the scan state at `Idle → Starting`.

If the next sleep starts in that state, resume moves `Starting/Pausing → Resuming`, arms the 30-second manager watchdog and aborts when it expires:

```text
CBCrash ManagerStateWatchdog is expired.
client: LeObserver state:(Starting), ObserverState:(Resuming)
```

That is roughly three seconds of wake processing plus the 30-second watchdog — the common `+33 s` offset. On a return where port acquisition succeeded, the same daemon moved `Starting → Scanning` normally. The detailed reports fell into this path; older reports without detailed logs were not pooled into the same cause.

A first workaround app that requested Bluetooth access from a user daemon stopped at a TCC prompt. It was removed and backed up; the final design needs no permission prompt and no human click.

## 4. No-popup Bluetooth workaround (67b)

A per-user LaunchAgent subscribes to IOKit sleep notifications. If Bluetooth was On before sleep, it records that state, runs a local Shortcuts Bluetooth action to turn the radio Off so transfers finish and the old ports close, then allows sleep. Six seconds after a wake or sleep-cancel notification it requests Bluetooth On, checks the state and retries up to three times.

The two local WorkflowKit actions are marked local and excluded from sync. The Shortcuts database was backed up before the two actions were added. No EFI, NVRAM, TCC database or OS file was changed. A rollback script targets only the agent and the two actions.

| Measured item | Trial D | Trial E |
| --- | ---: | ---: |
| `pmset` sleep → RTC wake | 17:58:54 → 17:59:26 | 18:05:46 → 18:06:18 |
| Intel USB re-enumeration | 17:59:26.855 | 18:06:18.812 |
| Bluetooth open interval ends | 17:59:33.962 | 18:06:26.550 |
| First LE Scanning transition | 17:59:34.189 | 18:06:26.774 |
| Re-enumeration → Scanning | 7.334 s | 7.962 s |
| Daemon PID observations | 311 over 337 s, max gap 2 s | 311 over 337 s, max gap 3 s |
| New `bluetoothd` reports, panic, GPU restart at 90 s / 305 s | 0 / 0 | 0 / 0 |
| Return state | BT On · HTTPS 200 · Metal 3 | BT On · HTTPS 200 · Metal 3 |

The launchd run count stayed at 4 throughout. Both trials still showed the underlying host-side failures — D logged `XHC1 halt failed`, E logged `XHC1 lost power` — but both reopened the new port and reached LE Scanning in about 0.23 s.

**Limits.** This is a workaround, not a stock-equivalent fix. Bluetooth cannot wake the laptop during sleep, the first connection is delayed by roughly eight seconds on return, and the agent depends on the logged-in user session and private WorkflowKit behaviour. Login-before-window, another user account, long repeats and battery sleep were not tested. Turning the radio Off before sleep means existing links are closed by design.

## 5. Read-only deep dive and the confirmed teardown path

The later investigation took no new sleep. It combined live IORegistry and kernel logs from the same day with retained evidence. The device chain is:

```text
XHC1 (AMD 1022:15e1) → PRT2 hub (Genesys 05e3:0608) → Intel Bluetooth 8087:0a2b
                                                    → webcam
                                                    → fingerprint reader
PRT1 → card reader
```

### Every transition ends in the same object teardown

| PMCSR written on S3 entry | First D0 read on return | Transitions | Lost power | Halt failed | Hub removal + BT re-enumeration |
| --- | --- | ---: | ---: | ---: | ---: |
| `0x0103` | `0x8000` | 16 | 16 | 0 | 16 |
| `0x8003` | `0x8000` | 8 | 7 | 1 | 8 |

The 24 transitions include dark wake and re-sleep, so they are not 24 independent all-night trials. XHC0 stayed at `0x0`.

Two failure shapes were separated:

- **Entry failure (D).** About 3 ms before the PCI write, AppleUSBXHCI logged a halt timeout, returned `0xe00002e9` on a state transition and removed the hub. A power cut while already in S3 cannot explain an event before the S3 entry completed.
- **Return failure (E).** After the `0x8003` write, the hub and its children were removed on wake, XHC1 logged exception `0x100`, and PCI was already D0 with value `0x8000` before re-enumeration.

### Where the driver decides "lost power"

In the retained kernel collection, `AppleUSBXHCIPCI::maxCapabilityForDomainState` reads the saved PCI power state on a normal sleep return. If the relevant PME-enable bit is clear, the code path reports `lost power`, returns exception `0x100` and allows the upper layers to discard the child USB objects. XHC1 is sleep-capable in IORegistry. The argument is about the driver's interpretation of the PMCSR value and the resulting object teardown, not a measurement of the board rail.

### The Bluetooth firmware was probably still running

If the radio had lost power, macOS would have to send the firmware again. The public driver source compresses 38 firmware sections into the shipped image; the uncompressed payload is at least 583,976 bytes. Ignoring the 644-byte header and all USB overhead, 12 Mbps still requires:

```text
(583,976 − 644) × 8 / 12,000,000 = 388.888 ms
```

The observed IOService busy interval for the Bluetooth device was **22,199,546 ns**, about 17.5 times shorter, and the device opened 24 ms after configuration selection in D. The driver's `FirmwareLoaded` property can be set without a fresh full download. The strong reading is that the execution firmware survived and the operating system tore down and rebuilt its USB-side objects. This stops short of a physical voltage record or a raw HCI version reply; another actor could have initialised the radio before macOS observed it.

### Consequences

- **65 is not the sole cause.** All six round-64 A/B returns also read `0x8000`; the bit was already gone by return time even when `0x0103` was written on entry.
- **65 + 67b is the current working baseline.** The first keeps sleep stable; the second lets the daemon open a fresh port.
- **Ignoring exception `0x100` would be unsafe.** Reusing a controller state that may be invalid is worse than re-enumerating the port.
- **Software-only improvement is still possible in principle.** Remove the host halt failure first, verify that saved XHC state and port connect status are valid, and only then retain existing objects. A Bluetooth wake path also needs to block unrequested early wake while passing the chosen input; no live evidence for that exists yet.

The [restore trial and faster reopen variants](sleep-bluetooth-rounds.md) still required re-enumeration. Round 76 now limits the pre-sleep Off action to battery power. The earlier AC trials predate this change.

## 6. Open measurements

The following are not settled and should not be turned into a hardware verdict:

- Logic-level or current measurement of the hub VDD, Bluetooth module supply, RESET# and USB lines across S3 entry and return.
- Whether XHC0 can stay untouched while only XHC1 is controlled. The four-site patch changed both controllers.
- Whether a halt-before-suspend delay, or an earlier port intervention, removes the D and E failures.
- Whether the same board under another OS keeps an HID link across S3 and wakes from it.
- Long-run and repeated cycles, battery sleep, lid-close sleep, login window, other user accounts, and real first key or audio latency.
- Any other Bluetooth wake wiring. No separate GPIO or EC wake path was found in the table walk, but that is not proof one does not exist.

Until those measurements exist, do not promise stock Mac behaviour, and do not claim the board must be replaced.

## 7. Safe handling

- Keep an independent recovery path and a known-good EFI. One-shot recovery that depends on the sleeping kernel cannot guarantee return.
- Back up the EFI, the power-mode files and the user agent before changing them. Verify hashes before and after.
- Validate every configuration change with the matching OpenCore `ocvalidate`.
- Test under AC with the RTC wake scheduled before sleep, then confirm that the power daemon, `SleepDisabled 1` and `caffeinate -i` are restored.
- Do not patch OS binaries or remove daemon watchdogs to hide this failure.
- Fresh installs should re-check the patch match on every macOS update: an OS build change can change the matched code or widen the replacement count.

[Wake experiment](wake.md) · [Documentation index](README.md) · [Deep root cause analysis](deep-root-cause-analysis.md)

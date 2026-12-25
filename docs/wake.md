# X512DA BIOS 318 · follow the wake signal

**Static diagnostic only.** Three existing D3-completion to ACPI-wake intervals were **1.235, 1.236 and 1.230 s**. Across those attempts, a continuous clock minus an awake-only clock bounded cumulative suspension at 3.482251666–3.482252337 s. Neither the dark display nor the full wake transaction measures S3 residency.

Both controllers logged a pre-sleep request of 0x0103 (D3 with PME enabled). Across two sets of three resumes the first XHC1 read was 0x8000 and XHC0 read zero. XHC1 was already D0 with status set and enable clear. Status can persist and is write-one-to-clear. Later polling can miss it. See [IOPCIDevice power transitions](https://github.com/apple-oss-distributions/IOPCIFamily/blob/IOPCIFamily-726.0.5/IOPCIDevice.cpp#L653-L706).

## Why three names appear

GP17 declares GPE 0x19 with deepest wake state 4. XHC0 and XHC1 declare the same GPE with state 3. All permit S3. The level handler fans notifications out to all three plus the power button. A broad change previously cleared the reason while wake still followed in 4, 5 and 4 seconds. Preserve the shared handler.

The firmware helper can turn a zero state argument back into 3 or 4 through bit selection on 0x0C. The [diagnostic wrapper](../reference/X1PRW.dsl) returns a package directly for Darwin and delegates elsewhere. The field namespace simulation produced (0x19, 0) for XHC1 under Darwin and (0x19, 3) otherwise, with XHC0 and GP17 at 3 and 4. That simulation used a rebuilt 45,836-byte table. The original was 45,858 bytes. The new source has not run on hardware.

## Review offline

With ACPICA installed, from the repository root

```sh
iasl -p X1PRW reference/X1PRW.dsl
```

Keep generated output local. The candidate depends on a matching DSDT-only rename. Its 27-byte context includes the device, address and method body. In a copy of the original table **after preceding edits**, require exactly one occurrence of the first sequence and no existing ZPRW in that scope. Change byte index 13 only, from 5F to 5A.

```text
58484331085F4144520A04140F5F50525700A4475052570A190A03
58484331085F4144520A04140F5A50525700A4475052570A190A03
```

Use DSDT signature, OEM table ID `Notebook` and original length 45,858, full match, Count 1. The field check found one match and zero existing renamed methods. A rebuilt table fails that length filter. Validate the complete namespace with all prior patches, both OS branches and matching OpenCore ocvalidate. A missing rename makes the new definition collide. Treat wrapper and rename as an inseparable pair, including rollback.

For another board start from its own disassembly. Trace the controller address, bridge, GPE handler, helper and return shape. Preserve package-valued GPEs and resource references. Derive a fresh scope and unique context. A matching laptop label alone is insufficient.

## Acceptance still pending

Require supervised recovery that works during sleep. Compare baseline, isolated change and restored baseline. Pair the last OFF request with the earliest ON read for both controllers. An unchanged 0x0103 and a blank wake reason fail the policy test. Require a single sustained sleep interval of at least 90 seconds by the clock difference, intentional wake and working input, panel and USB on return. No such live trial of this pair has occurred.

Later live trials and the Bluetooth teardown path are in [S3 sleep and Bluetooth follow-up](sleep-bluetooth.md).

[Full investigation](deep-root-cause-analysis.md) · [Documentation](README.md)

# OpenCore 1.0.8 · observed settings

[English](../README.md) · [한국어](../README.ko.md) · [Run evidence](../docs/screen.md)

**Individual plist values for an existing configuration.** This page covers a few nodes in a working EFI. Keep your original platform data, extension order, device map and recovery boot. Each XML fence replaces the **value element only** at the path immediately above it. Expand self-closing containers in your editor if necessary. Do not append a duplicate dictionary or a second extension entry.

## 1 · Hold CPU policy constant

**Observed baseline.** Both AMD extensions were off in the accelerated passes. The dummy setting was retained. Its historical Intel behavior gives no evidence of a functioning AMD idle provider on Tahoe.

**Kernel → Emulate → DummyPowerManagement** · Boolean

```xml
<true/>
```

Locate each existing **Kernel → Add** dictionary by its BundlePath, regardless of array position. Preserve its executable, plist path and version bounds. If a bundle is already absent, leave it absent.

**Kernel → Add → BundlePath = AMDRyzenCPUPowerManagement.kext → Enabled**

```xml
<false/>
```

**Kernel → Add → BundlePath = SMCAMDProcessor.kext → Enabled**

```xml
<false/>
```

## 2 · Reconstruct the three simultaneous changes

**Observed together.** The [NootedRed fork release](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4), display option and protection change passed two short tests. Keep just one graphics build enabled after Lilu. The specific contribution of each change is unknown. Earlier DisplayFix testing at zero produced WindowServer signing failures.

Under **NVRAM → Add → `7C436110-AB2A-4BBB-A880-FE41995C9F82`**, the identifier is Apple's public variable namespace shared by systems. The next two fields belong to the same dictionary.

**boot-args** · String. If empty, paste this value. Otherwise insert one space and `-NRedDisplayFix` before the existing closing tag. Preserve the rest of the string. The complete passing argument list is unavailable.

```xml
<string>-NRedDisplayFix</string>
```

**csr-active-config** · Data. A hex editor displays `430A0000`. An XML plist stores those four bytes as Base64.

```xml
<data>QwoAAA==</data>
```

The little-endian mask is 0xA43. It relaxes checks for untrusted and unapproved extensions, filesystem writes, NVRAM and authenticated root. Keep an independent recovery route. Use this comparison only where reduced SIP is acceptable.

## 3 · Validate the complete copy

With the matching [OpenCore release](https://github.com/acidanthera/OpenCorePkg/releases) utility on PATH, run these from the folder containing the edited copy.

```sh
plutil -lint config.plist
ocvalidate config.plist
```

Require successful parsing and zero validation errors. Verify bundle presence, order and boot recovery separately. Check the effective state after reboot on the local console.

```sh
csrutil status
csrutil authenticated-root status
nvram boot-args | grep -o -- '-NRedDisplayFix'
nvram csr-active-config
kmutil showloaded | grep -Ei 'Lilu|NootedRed|AMDRyzenCPUPowerManagement|SMCAMDProcessor'
system_profiler SPDisplaysDataType | grep -Ei 'Metal|Radeon'
```

Expect the display flag once, the requested bytes (some may display as characters), neither AMD helper loaded and Metal 3 with Radeon acceleration. A loaded extension alone cannot identify its release. Confirm the selected file against the upstream release locally.

## 4 · Restore the protected control

Return to the saved graphics build and argument string together. For the four-zero baseline use **csr-active-config** Data `00000000`.

```xml
<data>AAAAAA==</data>
```

Validate again and reboot. If the prior value persists, check the effective variable and the matching OpenCore NVRAM replacement policy before repeating the comparison. Verify both protection reports and the original desktop. Resetting the mask alone cannot undo earlier changes to system files.

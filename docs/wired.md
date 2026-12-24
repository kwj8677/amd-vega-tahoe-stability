# USB Ethernet · where does TX disappear?

A 100baseTX full-duplex ECM link received traffic. One sample recorded ten outbound DHCP messages and zero inbound. In a cross-interface ARP check the wireless side reached wired capture, while the reverse direction was absent. Both interfaces belonged to the same machine. A separate OS on the same hardware obtained a lease and completed a bound HTTPS request.

| Two-second windows | Before | Eight submissions | After |
| --- | ---: | ---: | ---: |
| TX increments, series 1 | 8 | 12 | 3 |
| Series 2 | 0 | 10 | 0 |
| Series 3 | 4 | 8 | 2 |

Local capture saw 8/8 each time. TX errors stayed zero. Background frames count too. An earlier +1 / +9 / +3 trial gives a background-adjusted excess of seven. None of those deltas proves delivery. Two AppleUserECM processes had median CPU of 89.5% and 0% over 36 samples each. The samples cannot distinguish a busy completion loop from useful processing. The original counter reader was unavailable for audit. Even its register selection remains uncertain. Compare [submission](https://developer.apple.com/documentation/networkingdriverkit/iousernetworktxsubmissionqueue) and [completion](https://developer.apple.com/documentation/networkingdriverkit/iousernetworktxcompletionqueue) separately.

## Close the missing observation

1. Identify the USB Ethernet interface locally. On the study machine it was en0. Substitute the actual name below. Keep interface details and captures local.
2. On an isolated lab segment arrange a first-switch ingress mirror or independent tap and collect port error counters. Check that the observer sees a known working control. Some mirrors discard bad frames before capture.
3. Compare equal idle, stimulus and idle windows. For the original design submit eight identical lab ARP probes 250 ms apart in the middle two seconds. Count local submissions, adapter deltas, ingress frames and peer replies separately. A passive DHCP trace alone is a different experiment.
4. Match frame length, VLAN and the first 42 bytes after accounting for tagging. Valid ingress shifts attention to switching, filtering or reply handling. Missing ingress plus rising FCS errors favors a physical path fault. Missing ingress with clean counters leaves the adapter, cable and observer open.

```sh
networksetup -listallhardwareports | grep -E '^(Hardware Port|Device):'
netstat -I en0 -w 1 -b
```

In a separate terminal on the test segment, stop with Ctrl-C.

```sh
sudo tcpdump -ni en0 -e -tttt -s 96 'arp or (udp and (port 67 or 68)) or (vlan and arp)'
```

Capture and display only on the local console. The first-hop observation remains pending. A controller register read on a submission stack cannot identify transfer direction or completion. Confirm USB class and actual driver binding before comparing alternatives. ECM, NCM and vendor-specific framing differ.

[Full investigation](deep-root-cause-analysis.md) · [Documentation](README.md)

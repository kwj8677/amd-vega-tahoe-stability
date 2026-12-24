# Contributing

A negative run with a known endpoint is valuable. Use a short aggregate table in the issue body. Keep raw captures, reports, device dumps, complete boot settings and firmware images local.

| Field | What to record |
| --- | --- |
| Platform | Model, firmware revision, APU, RAM and OS build |
| Comparison | Baseline, one change, restored baseline, number of boots per condition |
| Graphics | Release tag, acceleration, display argument present, effective protection state |
| Load | Tool version, MiB total, rounds, workers, seconds, completed results |
| Observation | Elapsed and uptime seconds, VM counter deltas, UI response, next-boot check |
| Failure | Requester, final mask if printed, separate snapshot set and last complete stage |
| Interpretation | Observed, inferred, pending and what would disprove the interpretation |

For wake include the clock bound and controller pair. For wired tests include observer placement and aggregate port counts only. Keep submissions source-only and remove identifying details.

## Local checks

From the repository root with Python 3.9 or later

```sh
python3 -B -m unittest discover -s tests -v
```

The suite runs two small rounds of 1 MiB each. The CLI defaults to a preview outside the tests. For ASL changes follow the [offline review](docs/wake.md). State the compiler version and distinguish successful compilation from namespace evaluation and live results.

## Evidence review

Use the [experiment cards](docs/deep-root-cause-analysis.md) to define the one change and a result that would weaken your explanation. Keep the [ledger](docs/screen.md), [English](README.md) and [Korean](README.ko.md) tables synchronized. Distinguish pages stored from pages occupied and attach a recovered panic to its originating boot. Check the [index](docs/README.md) after moving pages.

## Reproduce CI

[Verify](.github/workflows/ci.yml) runs on pushes, pull requests and manual dispatch. It uses only the Python standard library. From a clean checkout on Python 3.9 or 3.12, run the following in Bash.

```sh
sed -n '/^        run: |/,$p' .github/workflows/ci.yml | tail -n +2 | sed 's/^          //' | bash -eo pipefail
```

Stage intended submissions before running the publication check. It reads the working copies of paths returned by Git so hidden workflows are in scope. Unit tests validate relative targets, explicit anchor IDs and the four ordered counter series. The publication check rejects unexpected file types, symlinks, non-text input and common identifying patterns. Review the surrounding prose manually for names and context. Keep upstream availability checks separate so a remote outage cannot invalidate a local pressure result.

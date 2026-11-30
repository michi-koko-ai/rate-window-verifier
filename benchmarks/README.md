# Reproducing the benchmark

```sh
python3 benchmarks/run.py --max-attempts 16
python3 benchmarks/run.py --verify-only --max-attempts 8
```

## Bounded correctness

The harness enumerates all valid (failures, attempts) pairs for each window and both coverage flags independently. The windows have the same signal, equal lengths and an adjacent boundary. The oracle computes the two rational rates independently, subtracts them, then multiplies by 100. The implementation uses cross multiplication. Each comparison checks the full public result including the normalized decimal strings and withholding status.

With a maximum of 16 attempts, each window has (17 × 18) / 2 = 153 count pairs. Pairing windows and the four possible coverage combinations yields 93,636 cases. The recorded run agreed on all 23,104 numeric changes, 305 zero-traffic outcomes and 70,227 incomplete-coverage outcomes. Other guard conditions are covered by tests and the symbolic proof. [Raw results](results/01-macos-arm64.json)

## Runtime

The same six requests run in both modes. They include increasing and decreasing rates, a change too small to distinguish after rounding both input rates to binary64, zero traffic and one coverage gap on either side. Encoded inputs and independent expected results are precomputed. Every timed call checks its output. The CLI mode includes interpreter startup, stdin/stdout, JSON decoding and process teardown. The in-process mode takes an already decoded request.

| Measured path | Calls per sample | Median time per call | Seven sample means, min–max |
| --- | ---: | ---: | ---: |
| Validated Python API | 6,000 | 2.969 µs | 2.911–3.296 µs |
| New Python process per request | 6 | 24.051 ms | 23.637–24.902 ms |

One warm-up sample per mode preceded seven measured samples per mode. Mode order alternated between rounds. Timing used a monotonic nanosecond clock on Darwin 25.6.0, arm64, CPython 3.9.6. The ranges describe means of samples, not latency percentiles. The machine was shared, with no CPU pinning or enforced cold filesystem cache. The second path is a cold interpreter launch on a warmed machine. These timings describe this run. The general arithmetic result comes from the symbolic proof. [Raw samples](results/01-macos-arm64.json) · [Proof and assumptions](../docs/proof.md)

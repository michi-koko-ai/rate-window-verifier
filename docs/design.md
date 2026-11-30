# Design

An operator has two observation windows and a claim such as “the failure rate rose by four percentage points.” The verifier should produce an exact, reproducible answer or explain why the available evidence cannot support one. A harness can also ask it to check a proposed answer. The tool operates on aggregate counters and performs no network requests.

## Implementation and acceptance plan

1. Specify a versioned JSON contract and an exact integer kernel. Check the worked 1/100 to 6/120 example, guard precedence and large counters.
2. Add a Miko collector adapter and a copyable Agent Skill. Exercise the same files through an import, stdin, a subprocess and an isolated skill installation.
3. Translate the actual arithmetic kernel to SMT-LIB and check counterexamples with Z3. Verify that each obligation is satisfiable before negation and that intentional faults invalidate corresponding checks.
4. Enumerate a bounded domain against an independent rational oracle. Benchmark in-process and cold command-line paths on the same declared workload and check every result.
5. Publish synthetic examples, source, proof programs, benchmark results and usage instructions to a public MIT repository. Repeat the release checks from a fresh clone.

## Boundaries

The collector owns measurement, signal identity, clock accuracy and coverage. An adapter selects a signal, checks applicable telemetry semantics and returns one normalized window. The kernel decides eligibility and returns an exact numerator and denominator. The serializer reduces the fraction and encodes both integers as decimal strings. The CLI is the subprocess interface. The skill teaches a host how to invoke it and interpret withheld results. The Python module exposes the same contract to embedded callers.

A numeric comparison operates on rates per attempt. Retried requests, failures and completed workflow turns have source-specific meanings. Choose the same signal and population in both windows. A change is descriptive. A causal or significance claim needs additional evidence.

## V1 contract

A request has schema `rate-window/v1`, a required `current` window, and a `baseline` window or null. Each window has exactly the following fields.

| Field | Meaning |
| --- | --- |
| signal | Stable, case-sensitive identifier, 1–128 ASCII letters, numbers, periods, underscores or hyphens |
| start_ms, end_ms | Nonnegative integer UTC epoch milliseconds delimiting [start, end), with start strictly earlier |
| failures, attempts | Nonnegative integer counts and failures ≤ attempts |
| covered | Boolean. True means the caller has sufficient coverage for this particular signal and window |

All input integers fit the portable JSON safe-integer range, up to 9007199254740991. Products are computed with arbitrary-precision integers. Unknown normalized fields and duplicate JSON keys are errors. A request may include `claim` only in check mode. A claim uses the result format, including the exact schema. Matching rational representations are equivalent when the denominator is positive. An abstention must carry a null delta.

Both CLI and Python return a result with schema `rate-window-result/v1`, a status, and `delta_pp`. For numeric answers delta_pp is an object with signed decimal-string numerator and positive decimal-string denominator. Otherwise it is null. A check returns schema `rate-window-check/v1`, `matches` and the independently computed `expected` result.

## Ordered decisions

1. Missing baseline → no_baseline.
2. Signal IDs differ → different_signal.
3. Baseline ends after the current window starts → overlap_or_reversed.
4. Window durations differ → unequal_duration.
5. Either source has incomplete coverage → incomplete_coverage.
6. Either attempt count is zero → no_traffic.
7. Otherwise → compared. For baseline (b, B) and current (c, C), the signed change is 100(cB − bC)/(BC) percentage points.

Equal-length windows may be separated in time. Only the matching signal's coverage controls a delta. Absent traffic and observed zero failures are distinct. Every binary result is returned only after validation of both supplied windows, including one with incomplete coverage.

## Evaluation limits

The proof targets the pure decision and arithmetic kernel on validated inputs. Separate tests exercise decoding, adapters, argument wiring, serialization and claim matching. Timing measurements cover declared synthetic workloads. Their values depend on the machine and interpreter. Separate demonstrations compare real Miko collector output locally without making it public.

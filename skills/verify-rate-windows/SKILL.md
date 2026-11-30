---
name: verify-rate-windows
description: Verify a claimed change in failure rate between two observation windows, including Miko collector reports. Use for exact percentage-point comparisons and coverage-aware abstentions.
license: MIT
---

Use Python 3.9 or newer with local command execution. Run the bundled `scripts/rate_window_verifier.py` relative to this skill's installed directory. Only the verifier and its adjacent Miko adapter are needed at runtime.

For two Miko collector JSON files, run the following with their real paths. Select the requested signal from `gateway`, `core` and `turns`.

```sh
python3 scripts/rate_window_verifier.py miko --signal gateway --baseline before.json --current after.json
```

For another collector, supply one `rate-window/v1` JSON object to `compare -` on stdin. Each window contains a case-sensitive signal identifier, UTC millisecond start and exclusive end, integer failures and attempts, and a boolean covered flag. Preserve the collector's actual coverage and denominator. If either is unknown, mark coverage false. Use null for an absent baseline.

```json
{"schema":"rate-window/v1","baseline":{"signal":"requests","start_ms":0,"end_ms":60000,"failures":1,"attempts":100,"covered":true},"current":{"signal":"requests","start_ms":60000,"end_ms":120000,"failures":6,"attempts":120,"covered":true}}
```

To verify an existing claim, include its full result object as `claim` and use `check -`. For Miko, add `--claim claim.json` to the command above. Numeric claims use an exact rational in percentage points. The example's result is `{"schema":"rate-window-result/v1","status":"compared","delta_pp":{"numerator":"4","denominator":"1"}}`.

Report the returned status, the exact delta when present and the source counts. Exit 1 means a valid claim disagreed. Exit 2 means the input or invocation was invalid. A successful abstention means the tool determined why a comparison must be withheld.

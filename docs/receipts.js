const receipts = {
  "compare": {
    "command": "rate-window compare examples/compare.json",
    "exit": 0,
    "output": {
      "schema": "rate-window-result/v1",
      "status": "compared",
      "delta_pp": {
        "numerator": "4",
        "denominator": "1"
      }
    }
  },
  "withhold": {
    "command": "rate-window compare examples/incomplete.json",
    "exit": 0,
    "output": {
      "schema": "rate-window-result/v1",
      "status": "incomplete_coverage",
      "delta_pp": null
    }
  },
  "disagree": {
    "command": "rate-window check examples/wrong-claim.json",
    "exit": 1,
    "output": {
      "schema": "rate-window-check/v1",
      "matches": false,
      "expected": {
        "schema": "rate-window-result/v1",
        "status": "compared",
        "delta_pp": {
          "numerator": "4",
          "denominator": "1"
        }
      }
    }
  },
  "proof": {
    "command": "python3 proof/check.py",
    "exit": 0,
    "output": "Z3 version 4.8.9 - 64 bit\nno_baseline: satisfiable premise, no counterexample\ndifferent_signal: satisfiable premise, no counterexample\noverlap_or_reversed: satisfiable premise, no counterexample\nunequal_duration: satisfiable premise, no counterexample\nincomplete_coverage: satisfiable premise, no counterexample\nno_traffic: satisfiable premise, no counterexample\ncomparison_iff_eligible: satisfiable premise, no counterexample\nwithheld_sentinel: satisfiable premise, no counterexample\npositive_denominator: satisfiable premise, no counterexample\nexact_delta: satisfiable premise, no counterexample\ndelta_in_range: satisfiable premise, no counterexample\nincrease_direction: satisfiable premise, no counterexample\nnegative control detected: exact_delta\nnegative control detected: incomplete_coverage\nPASS 12 obligations and 2 negative controls"
  }
};

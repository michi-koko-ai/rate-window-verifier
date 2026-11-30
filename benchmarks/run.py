"""Enumerate a bounded domain, then measure checked in-process and cold CLI calls."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/verify-rate-windows/scripts"
sys.path.insert(0, str(SCRIPTS))
from rate_window_verifier import evaluate


def request(b, c, b_covered=True, c_covered=True):
    def window(start, counts, covered):
        failed, total = counts
        return dict(signal="requests", start_ms=start, end_ms=start + 1000,
                    failures=failed, attempts=total, covered=covered)
    return {"schema": "rate-window/v1", "baseline": window(0, b, b_covered),
            "current": window(1000, c, c_covered)}


def expected(b, c, b_covered=True, c_covered=True):
    delta = None
    if not all((b_covered, c_covered)):
        status = "incomplete_coverage"
    elif 0 in (b[1], c[1]):
        status = "no_traffic"
    else:
        status = "compared"
        change = 100 * (Fraction(*c) - Fraction(*b))
        delta = {"numerator": str(change.numerator), "denominator": str(change.denominator)}
    return {"schema": "rate-window-result/v1", "status": status, "delta_pp": delta}


def verify(got, wanted):
    if got != wanted:
        raise ValueError(f"result {got!r} disagrees with oracle {wanted!r}")


def census(bound):
    pairs = [(f, n) for n in range(bound + 1) for f in range(n + 1)]
    counts = Counter()
    for b, c, bc, cc in product(pairs, pairs, (False, True), (False, True)):
        wanted = expected(b, c, bc, cc)
        verify(evaluate(request(b, c, bc, cc)), wanted)
        counts[wanted["status"]] += 1
    return {"max_attempts": bound, "cases": sum(counts.values()), "by_status": dict(counts),
            "mismatches": 0}


def benchmark():
    high = 2**53 - 1
    inputs = [((1, 100), (6, 120), True, True), ((2, 3), (1, 3), True, True),
              ((high-2, high-1), (high-1, high), True, True), ((0, 0), (0, 3), True, True),
              ((1, 3), (2, 4), False, True), ((1, 3), (2, 4), True, False)]
    batch = [(request(*args), expected(*args)) for args in inputs]
    encoded = [json.dumps(req).encode() for req, _ in batch]
    def sample(cold):
        repeats = 1 if cold else 1000
        start = perf_counter_ns()
        for _ in range(repeats):
            for i, (req, wanted) in enumerate(batch):
                if cold:
                    result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "rate_window_verifier.py"),
                                             "compare", "-"], input=encoded[i], capture_output=True, check=True)
                    got = json.loads(result.stdout)
                else:
                    got = evaluate(req)
                verify(got, wanted)
        return (perf_counter_ns() - start) / (repeats * len(batch)) / 1000

    for cold in (False, True):
        sample(cold)
    timings = {"in_process": [], "cold_cli": []}
    for i in range(7):
        for cold in ((False, True) if i % 2 == 0 else (True, False)):
            timings["cold_cli" if cold else "in_process"].append(round(sample(cold), 3))
    return {mode: {"calls_per_sample": 6 if mode == "cold_cli" else 6000,
                   "microseconds_per_call": samples, "median_us": statistics.median(samples)}
            for mode, samples in timings.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-attempts", type=int, default=8)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.max_attempts < 0:
        parser.error("max-attempts must be nonnegative")
    report = {"environment": {"os": platform.system(), "os_release": platform.release(),
                              "machine": platform.machine(), "python": platform.python_version()},
              "exhaustive": census(args.max_attempts)}
    if not args.verify_only:
        report["timings"] = benchmark()
    raw = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(raw, encoding="utf-8")
    print(raw, end="")


if __name__ == "__main__":
    main()

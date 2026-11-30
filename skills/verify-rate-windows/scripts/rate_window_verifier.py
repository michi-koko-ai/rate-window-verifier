"""Exact failure-rate comparisons and independent claim checking. Python 3.9+."""
import argparse
import json
import re
import sys
from fractions import Fraction

SCHEMA = "rate-window/v1"
RESULT = "rate-window-result/v1"
MAX_INT = 2**53 - 1
MAX_BYTES = 4 * 1024 * 1024
STATUSES = ("no_baseline", "different_signal", "overlap_or_reversed", "unequal_duration",
            "incomplete_coverage", "no_traffic", "compared")


def kernel(present, same_signal, b_start, b_end, c_start, c_end, b_covered, c_covered,
           b_fail, b_total, c_fail, c_total):
    """The proof translator accepts only guards, tuple returns and integer arithmetic."""
    if not present:
        return ("no_baseline", 0, 1)
    if not same_signal:
        return ("different_signal", 0, 1)
    if b_end > c_start:
        return ("overlap_or_reversed", 0, 1)
    if b_end - b_start != c_end - c_start:
        return ("unequal_duration", 0, 1)
    if not b_covered or not c_covered:
        return ("incomplete_coverage", 0, 1)
    if b_total == 0 or c_total == 0:
        return ("no_traffic", 0, 1)
    return ("compared", 100 * (c_fail * b_total - b_fail * c_total), b_total * c_total)


def fields(obj, names, where):
    if not isinstance(obj, dict) or set(obj) != set(names):
        raise ValueError(f"{where} requires exactly: {', '.join(sorted(names))}")


def count(value, name):
    if type(value) is not int or not 0 <= value <= MAX_INT:
        raise ValueError(f"{name} must be a nonnegative JSON safe integer")
    return value


def window(obj):
    fields(obj, ("signal", "start_ms", "end_ms", "failures", "attempts", "covered"), "window")
    if not isinstance(obj["signal"], str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", obj["signal"]):
        raise ValueError("invalid signal identifier")
    for name in ("start_ms", "end_ms", "failures", "attempts"):
        count(obj[name], name)
    if obj["start_ms"] >= obj["end_ms"] or obj["failures"] > obj["attempts"]:
        raise ValueError("invalid window bounds or failure count")
    if type(obj["covered"]) is not bool:
        raise ValueError("covered must be boolean")
    return obj


def compare(current, baseline):
    current = window(current)
    present = baseline is not None
    # An absent baseline reaches the first guard. Reuse validated inputs for unused arguments.
    before = window(baseline) if present else current
    status, num, den = kernel(present, before["signal"] == current["signal"],
                              before["start_ms"], before["end_ms"], current["start_ms"], current["end_ms"],
                              before["covered"], current["covered"], before["failures"], before["attempts"],
                              current["failures"], current["attempts"])
    delta = None
    if status == "compared":
        exact = Fraction(num, den)
        delta = {"numerator": str(exact.numerator), "denominator": str(exact.denominator)}
    return {"schema": RESULT, "status": status, "delta_pp": delta}


def claim_fraction(result):
    fields(result, ("schema", "status", "delta_pp"), "claim")
    if result["schema"] != RESULT or result["status"] not in STATUSES:
        raise ValueError("unsupported claim schema or status")
    if result["status"] != "compared":
        if result["delta_pp"] is not None:
            raise ValueError("a withheld claim requires null delta_pp")
        return None
    delta = result["delta_pp"]
    fields(delta, ("numerator", "denominator"), "delta_pp")
    n, d = delta["numerator"], delta["denominator"]
    if not isinstance(n, str) or not re.fullmatch(r"-?(0|[1-9][0-9]{0,127})", n):
        raise ValueError("invalid decimal-string numerator")
    if not isinstance(d, str) or not re.fullmatch(r"[1-9][0-9]{0,127}", d):
        raise ValueError("invalid positive decimal-string denominator")
    return Fraction(int(n), int(d))


def evaluate(request, check=False):
    names = ("schema", "current", "baseline") + (("claim",) if check else ())
    fields(request, names, "request")
    if request["schema"] != SCHEMA:
        raise ValueError("unsupported request schema")
    expected = compare(request["current"], request["baseline"])
    if not check:
        return expected
    claim = request["claim"]
    value = claim_fraction(claim)
    matches = claim["status"] == expected["status"] and value == claim_fraction(expected)
    return {"schema": "rate-window-check/v1", "matches": matches, "expected": expected}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("nonfinite JSON number")


def read_json(path):
    if path == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with open(path, "rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("JSON input exceeds 4 MiB")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_constant)
    except RecursionError as exc:
        raise ValueError("JSON input is too deeply nested") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("compare", "check"):
        sub.add_parser(command).add_argument("input", nargs="?", default="-", help="request JSON file or - for stdin")
    miko = sub.add_parser("miko", help="compare a signal in Miko incident collector JSON")
    miko.add_argument("--signal", required=True, choices=("core", "gateway", "turns"))
    miko.add_argument("--current", required=True)
    miko.add_argument("--baseline")
    miko.add_argument("--claim", help="check a proposed result from a JSON file")
    args = parser.parse_args(argv)
    try:
        if args.command == "miko":
            from rate_window_miko import project
            if [args.current, args.baseline, args.claim].count("-") > 1:
                raise ValueError("only one Miko argument can read stdin")
            request = {"schema": SCHEMA, "current": project(read_json(args.current), args.signal),
                       "baseline": project(read_json(args.baseline), args.signal) if args.baseline else None}
            if args.claim:
                request["claim"] = read_json(args.claim)
            result = evaluate(request, check=bool(args.claim))
        else:
            result = evaluate(read_json(args.input), check=args.command == "check")
    except (ValueError, OSError) as err:
        print(json.dumps({"error": str(err)}), file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 1 if result.get("matches") is False else 0


if __name__ == "__main__":
    sys.exit(main())

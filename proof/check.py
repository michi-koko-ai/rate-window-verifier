"""Translate the shipped straight-line Python kernel and check its counterexamples with Z3."""
import argparse
import ast
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "skills/verify-rate-windows/scripts/rate_window_verifier.py"
SORTS = {"present": "Bool", "same_signal": "Bool", "b_start": "Real", "b_end": "Real",
         "c_start": "Real", "c_end": "Real", "b_covered": "Bool", "c_covered": "Bool",
         "b_fail": "Real", "b_total": "Real", "c_fail": "Real", "c_total": "Real"}
CODES = {"no_baseline": 0, "different_signal": 1, "overlap_or_reversed": 2, "unequal_duration": 3,
         "incomplete_coverage": 4, "no_traffic": 5, "compared": 6}
OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Eq: "=", ast.NotEq: "distinct", ast.Gt: ">",
       ast.GtE: ">=", ast.Lt: "<", ast.LtE: "<=", ast.And: "and", ast.Or: "or"}


def expr(node):
    if isinstance(node, ast.Name) and node.id in SORTS:
        return node.id
    if isinstance(node, ast.Constant) and type(node.value) is int and node.value >= 0:
        return str(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return f"(not {expr(node.operand)})"
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        op, args = node.ops[0], [node.left, node.comparators[0]]
    elif isinstance(node, ast.BinOp):
        op, args = node.op, [node.left, node.right]
    elif isinstance(node, ast.BoolOp):
        op, args = node.op, node.values
    else:
        raise ValueError("unsupported kernel expression: " + ast.dump(node))
    if type(op) not in OPS:
        raise ValueError("unsupported kernel operator")
    return "(" + OPS[type(op)] + " " + " ".join(expr(a) for a in args) + ")"


def triple(stmt):
    if not isinstance(stmt, ast.Return) or not isinstance(stmt.value, ast.Tuple) or len(stmt.value.elts) != 3:
        raise ValueError("expected a three-field return")
    tag, num, den = stmt.value.elts
    if not isinstance(tag, ast.Constant) or tag.value not in CODES:
        raise ValueError("unknown decision")
    return str(CODES[tag.value]), expr(num), expr(den)


def translate(source):
    funcs = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "kernel"]
    if len(funcs) != 1:
        raise ValueError("expected exactly one kernel")
    fn = funcs[0]
    sig = fn.args
    if (fn.decorator_list or [a.arg for a in sig.args] != list(SORTS) or sig.vararg or sig.kwarg
            or sig.defaults or sig.kwonlyargs or sig.posonlyargs):
        raise ValueError("unexpected kernel signature")
    body = fn.body[1:] if ast.get_docstring(fn, clean=False) is not None else fn.body
    out = triple(body[-1])
    for guard in reversed(body[:-1]):
        if not isinstance(guard, ast.If) or guard.orelse or len(guard.body) != 1:
            raise ValueError("expected an early-return guard")
        condition = expr(guard.test)
        out = tuple(f"(ite {condition} {yes} {no})" for yes, no in zip(triple(guard.body[0]), out))
    return out


def obligations():
    # Independent eligibility predicate and failure precedence, written as a specification.
    permitted = ["present", "same_signal", "(<= b_end c_start)", "(= (- b_end b_start) (- c_end c_start))",
                 "(and b_covered c_covered)", "(and (> b_total 0) (> c_total 0))"]
    cases = []
    for i, name in enumerate(list(CODES)[:-1]):
        condition = "(and " + " ".join(permitted[:i] + [f"(not {permitted[i]})"]) + ")"
        cases.append((name, condition, f"(= status {CODES[name]})"))
    eligible = "(and " + " ".join(permitted) + ")"
    cases += [
        ("comparison_iff_eligible", "true", f"(= (= status 6) {eligible})"),
        ("withheld_sentinel", "(distinct status 6)", "(and (= num 0) (= den 1))"),
        ("positive_denominator", eligible, "(> den 0)"),
        ("exact_delta", eligible, "(= (* num b_total c_total) (* den 100 (- (* c_fail b_total) (* b_fail c_total))))"),
        ("delta_in_range", eligible, "(and (<= (* (- 100) den) num) (<= num (* 100 den)))"),
        ("increase_direction", eligible, "(= (> num 0) (> (* c_fail b_total) (* b_fail c_total)))"),
    ]
    return cases


def program(source, case):
    name, premise, property_ = case
    output = ["(set-logic QF_NRA)", "(set-option :timeout 20000)"]
    output += [f"(declare-const {n} {s})" for n, s in SORTS.items()]
    output += [f"(define-fun {n} () Real {e})" for n, e in zip(("status", "num", "den"), translate(source))]
    for prefix in ("b", "c"):
        output.append(f"(assert (and (<= 0 {prefix}_start) (< {prefix}_start {prefix}_end)"
                      f" (<= 0 {prefix}_fail) (<= {prefix}_fail {prefix}_total)))")
    output += [f"; {name}", f"(assert {premise})", "(check-sat)", f"(assert (not {property_}))", "(check-sat)"]
    return "\n".join(output) + "\n"


def verify(z3, source, case, emit=None):
    query = program(source, case)
    if emit is not None:
        (emit / (case[0] + ".smt2")).write_text(query)
    proc = subprocess.run([z3, "-in", "-smt2"], input=query, text=True, capture_output=True, timeout=50, check=True)
    return proc.stdout.split()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--z3", default=os.environ.get("Z3", "z3"))
    parser.add_argument("--emit", type=Path, help="also write each standalone SMT-LIB file here")
    args = parser.parse_args()
    if args.emit:
        args.emit.mkdir(exist_ok=True, parents=True)
    code = SOURCE.read_text()
    cases = obligations()
    print(subprocess.check_output([args.z3, "-version"], text=True).strip())
    for case in cases:
        result = verify(args.z3, code, case, args.emit)
        if result != ["sat", "unsat"]:
            raise SystemExit(f"{case[0]} failed: {result}")
        print(f"{case[0]}: satisfiable premise, no counterexample")
    # Negative controls exercise the same translator and solver on deliberately faulty kernels in memory.
    faults = [("c_fail * b_total - b_fail * c_total", "b_fail * c_total - c_fail * b_total", "exact_delta"),
              ("not b_covered or not c_covered", "not b_covered and not c_covered", "incomplete_coverage")]
    for old, new, name in faults:
        if code.count(old) != 1:
            raise SystemExit("negative control no longer matches the kernel")
        result = verify(args.z3, code.replace(old, new), next(c for c in cases if c[0] == name))
        if result != ["sat", "sat"]:
            raise SystemExit(f"negative control {name} did not produce a counterexample: {result}")
        print("negative control detected:", name)
    print(f"PASS {len(cases)} obligations and {len(faults)} negative controls")


if __name__ == "__main__":
    main()

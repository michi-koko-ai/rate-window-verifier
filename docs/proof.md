# What the verifier proves

Given validated window counts and timestamps, the comparison kernel returns a numeric answer exactly when the comparison is eligible. That answer equals the current failure rate minus the baseline failure rate, in percentage points. The executable proof reads the kernel from the distributed Python source. No solver is required to run the verifier.

## Domain and theorem

Let b and B be baseline failures and attempts, and c and C be the corresponding current counts. Inputs satisfy 0 ≤ b ≤ B and 0 ≤ c ≤ C. Each window has a nonnegative start strictly before its end. The caller supplies four Boolean facts about baseline presence, signal equality and each window’s coverage.

The eligibility predicate E is the conjunction of six conditions, in order.

1. A baseline exists.
2. Signal identifiers match.
3. The baseline end is at or before the current start.
4. Durations match.
5. Both windows have coverage.
6. Both attempt counts are positive.

**Decision theorem.** The first false condition determines the withholding status. The kernel returns the numeric status if and only if E holds. Each early return matches one false condition under the assumption that all earlier conditions held. Reaching the final return therefore establishes all six. The withheld kernel representation has numerator 0 and denominator 1. The serializer exposes a withheld result with a null delta, so it cannot be confused with measured equality.

**Arithmetic theorem.** Under E, the returned pair (N, D) represents the rational number 100(c/C − b/B). Multiplying both fractions by the other positive denominator gives N = 100(cB − bC), D = BC > 0. Both cB and bC belong to [0, BC]. It follows that −100D ≤ N ≤ 100D. The sign of N is positive exactly when cB > bC. Reduction by the positive greatest common divisor preserves this rational value. Python's Fraction performs that reduction. [Fraction reference](https://docs.python.org/3/library/fractions.html)

## Machine check

Run from the repository root with a Z3 executable on PATH.

```sh
python3 proof/check.py --emit /tmp/rate-window-smt
z3 /tmp/rate-window-smt/exact_delta.smt2
```

The standalone query prints `sat` then `unsat`. First Z3 finds a model for the premise. Next it seeks a model of the same premise and the negation of the required property. Unsatisfiability rules out a counterexample under the encoded assumptions. A timeout, unexpected output or unsupported kernel expression fails the run.

The translator parses the single kernel function, checks its signature and recognizes guards, tuple returns, comparisons, Boolean operations and polynomial arithmetic. It folds early returns into nested SMT `ite` terms for status, numerator and denominator. Its independently written predicates express the required statuses and relationships. The queries use quantifier-free nonlinear **real** arithmetic. The permitted Python operations on integers have the same values when those integers are embedded in the reals. Proving the property over the larger domain covers every valid integer counter, including inputs beyond the benchmark bound. [Z3 arithmetic guide](https://microsoft.github.io/z3guide/docs/theories/Arithmetic/)

| Obligations | Property |
| --- | --- |
| Six guard checks | Each first failing condition yields the specified status |
| Comparison iff eligible | Every numeric answer satisfies E, and every eligible input receives one |
| Withheld sentinel | Every withheld kernel result has the designated internal representation |
| Positive denominator | The represented rate change is defined |
| Exact delta | Cross multiplication equates the returned pair and the specified rational difference |
| Range | Change lies between −100 and +100 percentage points, inclusive |
| Direction | A reported increase agrees with strict ordering of the two rates |

Two negative controls use the same translator and solver. Reversing subtraction yields a counterexample to exactness. Replacing “either window lacks coverage” with “both windows lack coverage” yields a counterexample to the coverage guard. Both must be detected for the proof command to pass.

## Evidence outside the theorem

The trusted base includes Python integer semantics, the AST translator, the specification, SMT-LIB semantics and Z3. The result is solver-checked. It does not come with a separately checked proof certificate. Parsing, window validation, the Miko adapter, fraction serialization, subprocess behavior and host integration are exercised by tests. The oracle independently constructs and subtracts two Fraction values for each bounded case. Collector accuracy, causality, statistical significance, host permissions and the behavior of arbitrary agent programs are outside this theorem.

This project uses established Python, JSON and SMT-LIB. Its contribution is a portable, coverage-aware comparison contract and a proof tied to its shipped kernel. Miko’s existing TLA+/TLAPS publication proof addresses a different question about publication authority.

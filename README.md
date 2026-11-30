# Rate Window Verifier

Check a claim about how much a failure rate changed. Given one failure in 100 attempts followed by six in 120, the verifier returns **+4 percentage points**. A missing baseline, a coverage gap or zero attempts gets an explicit withholding reason. The same implementation runs as a CLI, Python module or portable Agent Skill.

[Interactive recorded demo](https://michi-koko-ai.github.io/rate-window-verifier/) · [Release downloads](https://github.com/michi-koko-ai/rate-window-verifier/releases) · [Design](docs/design.md) · [Machine-checked proof](docs/proof.md) · [Benchmark](benchmarks/README.md)

## Try it from source

```sh
git clone https://github.com/michi-koko-ai/rate-window-verifier.git
cd rate-window-verifier
python3 skills/verify-rate-windows/scripts/rate_window_verifier.py compare examples/compare.json
python3 skills/verify-rate-windows/scripts/rate_window_verifier.py check examples/check.json
```

Python 3.9+ suffices. The runtime uses the standard library and operates offline. To install the console command in a virtual environment, run `python -m pip install .` or install the wheel from the release. The first example prints the following result.

```json
{"schema":"rate-window-result/v1","status":"compared","delta_pp":{"numerator":"4","denominator":"1"}}
```

[Screenshot](docs/media/compare.png) · [Demo video](https://michi-koko-ai.github.io/rate-window-verifier/media/walkthrough.mp4)

## Use it with a harness

| Host | How to call it |
| --- | --- |
| Miko OS | Run `rate-window miko --signal gateway --baseline before.json --current after.json`. Supported signals are gateway REST, Core HTTP and workflow turns. |
| Agent Skills host | Copy the complete `skills/verify-rate-windows` folder to its skill directory, or unpack the release skill ZIP there. The skill includes both runtime modules. |
| Subprocess or CI | Pipe a versioned request to `rate-window compare -` or `rate-window check -`. Parse stdout JSON and inspect the status. |
| Python application | Install the wheel and call `from rate_window_verifier import evaluate`, then `evaluate(request, check=True)` for a claim check. Invalid input raises ValueError. |

A claim match exits 0, disagreement exits 1 and invalid input exits 2. A successful comparison command can report a withheld result. Numeric values are exact rational percentage-point differences. The producer is responsible for the measurement, signal identity and coverage of each window. The tool evaluates descriptive changes. [Input contract and decision order](docs/design.md)

### Miko skill installation

In an integration that already calls Miko Swarm Kit’s `installSkills`, include the absolute path of `skills/verify-rate-windows` in its `extraSkills` array. The installer copies the folder to the selected profile. You can also copy it directly to the project’s skill directory. The Codex and Gemini profiles use `.agents/skills`, the Claude profile uses `.claude/skills`, and the Cursor profile uses `.cursor/skills`. A host needs local command execution and Python. Automatic discovery depends on that host. [Agent Skills specification](https://agentskills.io/specification)

The optional integration check uses the real installer and incident review model in a Miko development checkout. From that checkout, run `node --import tsx /absolute/path/to/rate-window-verifier/integrations/miko-smoke.mjs`. It installs into four temporary profile directories and verifies the three signals in each. Add `--live` on the Miko host to check two adjacent local collector windows. Raw live reports stay in a private temporary directory removed on exit.

## Reproduce the evidence

```sh
python3 -m unittest discover -s tests -v
python3 proof/check.py
python3 benchmarks/run.py --max-attempts 16
```

The proof command requires a Z3 executable. It checks 12 properties of the shipped Python kernel and detects two deliberate faults. The independent bounded oracle compared 93,636 results with zero mismatches. The tests exercise parsing, adapter behavior, claim matching and CLI exit codes. Timing and proof answer different questions. [Proof details](docs/proof.md) · [Benchmark methodology and raw samples](benchmarks/README.md)

Released under the [MIT License](LICENSE).

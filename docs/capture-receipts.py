"""Capture the demo's public command outputs. Run from any directory."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
commands = [
    ("compare", "compare examples/compare.json", 0),
    ("withhold", "compare examples/incomplete.json", 0),
    ("disagree", "check examples/wrong-claim.json", 1),
    ("proof", "proof/check.py", 0),
]
receipts = {}
for name, args, code in commands:
    if name == "proof":
        cmd = [sys.executable, *args.split()]
        display = "python3 " + args
    else:
        cmd = [sys.executable, str(ROOT / "skills/verify-rate-windows/scripts/rate_window_verifier.py"), *args.split()]
        display = "rate-window " + args
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != code:
        raise SystemExit(result.stderr or result.stdout)
    output = result.stdout.rstrip() if name == "proof" else json.loads(result.stdout)
    receipts[name] = {"command": display, "exit": result.returncode, "output": output}
(ROOT / "docs/receipts.js").write_text("const receipts = " + json.dumps(receipts, indent=2) + ";\n")

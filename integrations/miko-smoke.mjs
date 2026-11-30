// Run from a Miko development checkout using its existing tsx dependency.
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const checkout = process.cwd();
const root = fileURLToPath(new URL("../", import.meta.url));
const skill = join(root, "skills/verify-rate-windows");
const load = path => import(pathToFileURL(resolve(checkout, path)).href);
const { installSkills } = await load("packages/swarm-kit/src/install.ts");
const { profileFor } = await load("packages/swarm-kit/src/profiles.ts");
const { readReport, compare, signals } = await load("tools/incident-review/model.ts");
const scratch = mkdtempSync(join(tmpdir(), "rate-window-smoke-"));
const python = process.env.PYTHON || "python3";
const reasons = new Map([
  ["", "compared"], ["No traffic in one or both windows", "no_traffic"],
  ["Incomplete coverage", "incomplete_coverage"], ["Different window lengths", "unequal_duration"],
  ["Baseline must end before or at the current start", "overlap_or_reversed"], ["No baseline", "no_baseline"],
]);

function parity(script, baseline, current) {
  const parse = path => readReport(JSON.parse(readFileSync(path, "utf8")));
  const before = parse(baseline), after = parse(current);
  for (const signal of signals) {
    const want = compare(signal, after, before);
    const got = JSON.parse(execFileSync(python, ["-B", script, "miko", "--signal", signal,
      "--baseline", baseline, "--current", current], { encoding: "utf8" }));
    assert.equal(got.status, reasons.get(want.reason));
    if (want.delta === null) assert.equal(got.delta_pp, null);
    else {
      const value = Number(got.delta_pp.numerator) / Number(got.delta_pp.denominator);
      assert.ok(Math.abs(value - want.delta) < 1e-12);
    }
  }
}

try {
  let lastScript;
  for (const harness of ["codex", "claude", "cursor", "gemini"]) {
    const dest = join(scratch, harness);
    const receipt = installSkills({ swarmDir: join(checkout, "swarm"), dest, profile: profileFor(harness),
      pstackSkills: [], extraSkills: [skill], rules: [] });
    assert.ok(receipt.skills.some(s => s.name === "verify-rate-windows"));
    lastScript = join(dest, receipt.skillsDir, "verify-rate-windows/scripts/rate_window_verifier.py");
    const fixtures = join(checkout, "tools/incident-review/examples");
    parity(lastScript, join(fixtures, "baseline.json"), join(fixtures, "current.json"));
    console.log(harness + ": skill installed, three example signals matched Miko");
  }
  if (process.argv.includes("--live")) {
    const end = Math.floor(Date.now() / 60000) * 60000;
    const paths = [];
    for (const until of [end - 900000, end]) {
      const proc = spawnSync(process.execPath, ["--import", "tsx", "scripts/incident-monitor.ts",
        "--since", new Date(until - 900000).toISOString(), "--until", new Date(until).toISOString()],
        { timeout: 45000, encoding: "utf8" });
      assert.ok([0, 1, 2].includes(proc.status), "collector failed to execute");
      const report = JSON.parse(proc.stdout);
      assert.equal(report.services.core.health, true, "core health evidence required");
      assert.ok(report.services.gateway && report.events?.rows, "service and event evidence required");
      const path = join(scratch, paths.length + ".json");
      writeFileSync(path, proc.stdout, { mode: 0o600 });
      paths.push(path);
    }
    parity(lastScript, ...paths);
    console.log("Live check: two adjacent collector windows, three signals matched Miko");
  }
} finally {
  rmSync(scratch, { recursive: true, force: true });
}

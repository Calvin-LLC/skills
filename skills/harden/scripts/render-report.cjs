#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { SafeOpenError, readJson, show } = require("./lib/check.cjs");

const usage = "usage: node render-report.cjs --dir <.tmp/harden dir> --project <name> [--out <REPORT.md>] [--validators-ran]";
const args = process.argv.slice(2);
let dir = null;
let project = null;
let out = null;
let validatorsRan = false;
while (args.length) {
  const flag = args.shift();
  if (flag === "--dir") dir = args.shift();
  else if (flag === "--project") project = args.shift();
  else if (flag === "--out") out = args.shift();
  else if (flag === "--validators-ran") validatorsRan = true;
  else {
    process.stderr.write(`unknown argument ${show(flag)}\n${usage}\n`);
    process.exit(2);
  }
}
if (!dir || !project) {
  process.stderr.write(`${usage}\n`);
  process.exit(2);
}

const SPECIALISTS = ["security", "reliability", "tests"];
const SEVS = ["critical", "high", "medium", "low", "info"];
const REVIEWED_STATUSES = new Set(["covered", "candidate", "not_applicable"]);
const INCOMPLETE_STATUSES = new Set(["planned", "in_progress", "blocked", "deferred"]);
const line = (text) => String(text).replace(/\s+/g, " ").trim();

function loadInputs(runDir) {
  const dirReal = fs.realpathSync.native(path.resolve(runDir));
  if (!fs.statSync(dirReal).isDirectory()) throw new Error(`${show(runDir)} is not a directory`);
  const ledger = readJson("coverage-ledger.json", { root: runDir, rootReal: dirReal });
  const profile = readJson("recon/profile.json", { root: runDir, rootReal: dirReal });
  const packets = [];
  const missingAgents = [];

  for (const agent of SPECIALISTS) {
    const agentDir = path.join(runDir, agent);
    let dirExists = true;
    try {
      const dstat = fs.lstatSync(agentDir);
      if (dstat.isSymbolicLink()) throw new SafeOpenError(`${agent} directory must not be a symlink`);
      if (!dstat.isDirectory()) throw new SafeOpenError(`${agent} is not a directory`);
    } catch (error) {
      if (error && (error.code === "ENOENT" || error.code === "ENOTDIR")) {
        dirExists = false;
      } else {
        throw error;
      }
    }
    if (!dirExists) {
      missingAgents.push(agent);
      continue;
    }
    const packetPath = path.join(agentDir, "findings.json");
    let fileExists = true;
    try {
      fs.lstatSync(packetPath);
    } catch (error) {
      if (error && (error.code === "ENOENT" || error.code === "ENOTDIR")) {
        fileExists = false;
      } else {
        throw error;
      }
    }
    if (!fileExists) {
      missingAgents.push(agent);
      continue;
    }
    packets.push(readJson(`${agent}/findings.json`, { root: runDir, rootReal: dirReal }));
  }

  return { ledger, profile, packets, missingAgents };
}

function collectGaps(ledger, packets, missingAgents, didValidate) {
  const gaps = [];

  for (const agent of missingAgents) {
    gaps.push(`Missing specialist packet: ${agent} (${agent}/findings.json not found).`);
  }
  for (const p of packets) {
    if ((p.coverage || []).length === 0 && (p.findings || []).length === 0) {
      gaps.push(`Empty specialist packet: ${p.agent} returned zero coverage rows and zero findings.`);
    }
  }
  if (!didValidate) {
    gaps.push("Validators did not run (--validators-ran was not set).");
  }

  const byStatus = { blocked: [], deferred: [], planned: [], in_progress: [] };
  for (const u of ledger.units) {
    if (Object.hasOwn(byStatus, u.status)) byStatus[u.status].push(u);
  }
  for (const status of ["blocked", "deferred"]) {
    if (byStatus[status].length > 0) {
      const detail = byStatus[status].map((u) => {
        const reasons = (u.unresolved || []).map(line).filter(Boolean);
        return reasons.length ? `${u.control} (${reasons.join("; ")})` : u.control;
      });
      gaps.push(`${status[0].toUpperCase()}${status.slice(1)} ledger units (${byStatus[status].length}): ${detail.join(", ")}.`);
    }
  }
  for (const status of ["planned", "in_progress"]) {
    if (byStatus[status].length > 0) {
      const names = byStatus[status].map((u) => u.control);
      gaps.push(`Unfinished ledger units with status ${status} (${names.length}): ${names.join(", ")}.`);
    }
  }

  const cg = ledger.checkout && ledger.checkout.coverage_gaps ? ledger.checkout.coverage_gaps : null;
  if (cg) {
    if (cg.sparse && cg.sparse.count > 0) {
      const sample = (cg.sparse.sample || []).slice(0, 5);
      const more = cg.sparse.count > sample.length ? `, and ${cg.sparse.count - sample.length} more` : "";
      gaps.push(`Sparse checkout: ${cg.sparse.count} tracked file${cg.sparse.count === 1 ? " is" : "s are"} omitted from the worktree${sample.length ? ` (${sample.join(", ")}${more})` : ""}.`);
    }
    if (cg.lfs_pointers && cg.lfs_pointers.count > 0) {
      const sample = (cg.lfs_pointers.sample || []).slice(0, 5);
      const more = cg.lfs_pointers.count > sample.length ? `, and ${cg.lfs_pointers.count - sample.length} more` : "";
      gaps.push(`Unsmudged Git LFS pointers: ${cg.lfs_pointers.count} file${cg.lfs_pointers.count === 1 ? " contains a pointer" : "s contain pointers"} instead of content${sample.length ? ` (${sample.join(", ")}${more})` : ""}.`);
    }
    if (Array.isArray(cg.empty_submodules) && cg.empty_submodules.length > 0) {
      const sample = cg.empty_submodules.slice(0, 10);
      const more = cg.empty_submodules.length > sample.length ? `, and ${cg.empty_submodules.length - sample.length} more` : "";
      gaps.push(`Empty or uninitialized submodules (${cg.empty_submodules.length}): ${sample.join(", ")}${more}.`);
    }
  }

  for (const p of packets) {
    for (const item of p.limitations || []) {
      if (/variant-search-skipped/i.test(String(item))) {
        gaps.push(`Variant search skipped (${p.agent}): ${line(item)}`);
      }
    }
  }

  return gaps;
}

let loaded;
try {
  loaded = loadInputs(dir);
} catch (error) {
  process.stdout.write(`fail report ${show(dir)}: ${error.message}\n`);
  process.exit(1);
}

const { ledger, profile, packets, missingAgents } = loaded;
const findings = packets.flatMap((p) => p.findings || []);
const gaps = collectGaps(ledger, packets, missingAgents, validatorsRan);
const incomplete = gaps.length > 0;
const reviewedUnits = ledger.units.filter((u) => REVIEWED_STATUSES.has(u.status));
const incompleteUnits = ledger.units.filter((u) => INCOMPLETE_STATUSES.has(u.status));
const shallow = Boolean(ledger.checkout && ledger.checkout.shallow === true);

const rows = [];
const commitShort = ledger.base_commit.slice(0, 7);
rows.push(
  incomplete
    ? `# Hardening Report (INCOMPLETE): ${project} @ ${commitShort}`
    : `# Hardening Report: ${project} @ ${commitShort}`,
  ""
);

if (incomplete) {
  rows.push(
    `Status: INCOMPLETE. ${reviewedUnits.length} of ${ledger.units.length} ledger units reviewed (${incompleteUnits.length} incomplete; ${gaps.length} gap${gaps.length === 1 ? "" : "s"}).`,
    ""
  );
  rows.push("## Gaps");
  for (const g of gaps) rows.push(`- ${g}`);
  rows.push("");
}

rows.push("## Safety contract");
rows.push("Skill: harden.");
rows.push(`Commit ${ledger.base_commit}. Absence of findings is not evidence of absence. Tree dirty: ${ledger.dirty}.`);
const injected = findings.filter((f) => f.control === "prompt-injection");
rows.push(injected.length ? `Injected instructions reported: ${injected.map((f) => f.id).join(", ")}.` : "No agent reported injected instructions.", "");

rows.push("## Project profile");
const flags = ["ai", "agent_loop", "mcp", "iac", "multi_tenant", "publishes"].map((k) => `${k} ${profile[k]}`).join(", ");
rows.push(`Languages: ${profile.languages.join(", ")}. Frameworks: ${profile.frameworks.join(", ") || "none"}.`);
rows.push(`Flags: ${flags}. Modules: ${profile.modules.map((m) => m.name).join(", ") || "none"}.`, "");
rows.push("```", profile.trust_boundary_diagram.trim(), "```", "");

rows.push("## Supply-chain inventory");
rows.push(`Lockfiles: ${profile.lockfiles.map((l) => `${l.path}${l.committed ? "" : " (not committed)"}`).join(", ") || "none"}.`);
rows.push(`CI: ${profile.ci.join(", ") || "none"}. SBOM files: ${profile.sbom_files.join(", ") || "none found"}. SECURITY.md: ${profile.security_md || "none"}.`, "");

rows.push("## Summary");
rows.push(`| Agent | ${SEVS.join(" | ")} | needs-validation | hardening notes |`);
rows.push(`|---|${SEVS.map(() => "---").join("|")}|---|---|`);
for (const p of packets) {
  const count = (pred) => (p.findings || []).filter(pred).length;
  const sev = SEVS.map((s) => count((f) => f.status === "open" && f.severity === s));
  rows.push(`| ${p.agent} | ${sev.join(" | ")} | ${count((f) => f.status === "needs-validation")} | ${count((f) => f.status === "hardening-note")} |`);
}
rows.push("");

const tags = new Map();
for (const f of findings) for (const t of f.regulatory || []) tags.set(t, [...(tags.get(t) || []), f.id]);
rows.push("## Regulatory context");
if (tags.size === 0) rows.push("No regulatory tags in this run.");
else {
  rows.push("| Tag | Findings | Open findings carrying it |", "|---|---|---|");
  for (const [t, ids] of tags) {
    const openCount = findings.filter((f) => f.status === "open" && (f.regulatory || []).includes(t)).length;
    rows.push(`| ${t} | ${ids.join(", ")} | ${openCount} |`);
  }
  rows.push("", "Each tag names a mandate that binds specific organizations. No tag changed a severity.");
}
rows.push("");

const counts = {};
for (const u of ledger.units) counts[u.status] = (counts[u.status] || 0) + 1;
const changed = ledger.units.filter((u) => /_changed_source$/.test(u.prior_status)).length;
rows.push("## Coverage");
rows.push(`Ledger: ${ledger.units.length} units (${reviewedUnits.length} reviewed). ${Object.entries(counts).map(([k, v]) => `${k} ${v}`).join(", ")}.`);
rows.push(ledger.run.prior_ledger ? `A prior ledger was used. ${changed} units had changed source.` : "No prior ledger: this is a first run, and one run does not exhaust the target.");
rows.push(validatorsRan ? "Validators ran with exit 0: validate-recon, validate-findings per packet, update-ledger, validate-ledger with --check-hashes and --packets. They prove format and ledger consistency only." : "validators not run");
if (shallow) {
  rows.push("Note: shallow clone detected (worktree files were reviewed, but git history checks are limited; run git fetch --unshallow for full history).");
}
const na = ledger.units.filter((u) => u.status === "not_applicable").map((u) => u.control);
if (na.length) rows.push(`Not applicable: ${na.join(", ")}.`);
rows.push("");

const open = findings.filter((f) => f.status === "open").sort((a, b) => SEVS.indexOf(a.severity) - SEVS.indexOf(b.severity));
rows.push("## Findings");
if (open.length === 0) {
  if (reviewedUnits.length === 0) rows.push("No units reviewed; findings unavailable.");
  else if (incomplete) rows.push("No open findings in reviewed units (audit incomplete; see Gaps).");
  else rows.push("No open findings.");
}
for (const f of open) {
  rows.push(`### ${f.id} [${f.severity}] ${f.control}: ${line(f.title)}`);
  rows.push(`Confidence ${f.confidence}, reachability ${f.reachability}, evidence ${f.evidence_quality}. Paths: ${f.affected.paths.join(", ")}.`);
  rows.push(`Impact: ${line(f.impact)}`);
  if (f.exploit_preconditions) rows.push(`Preconditions: ${line(f.exploit_preconditions)}`);
  rows.push(`Fix now: ${line(f.remediation.immediate || "")} Durable: ${line(f.remediation.durable || "")}`);
  rows.push(`Verify: ${line(f.verification)}`);
  if (f.false_positive_notes) rows.push(`Checked: ${line(f.false_positive_notes)}`);
  rows.push("");
}

const nv = findings.filter((f) => f.status === "needs-validation");
rows.push("## Needs validation");
if (nv.length === 0) rows.push("None.");
for (const f of nv) {
  rows.push(`### ${f.id} ${f.control}: ${line(f.title)}`);
  rows.push(`Paths: ${f.affected.paths.join(", ")}.`);
  rows.push(`Unresolved: ${f.blockers.map(line).join(" | ")}`);
  rows.push(`Check: ${line(f.validation_plan)}`, "");
}

const notes = findings.filter((f) => f.status === "hardening-note");
rows.push("## Hardening notes");
rows.push("No severity. Each note names the layer that already blocks the attack, or the mandate behind it.", "");
for (const f of notes) {
  rows.push(`- ${f.id} ${f.control}: ${line(f.title)}. ${f.upstream_control ? `Upstream: ${line(f.upstream_control)}` : `Tag: ${(f.regulatory || []).join(", ")}`}`);
}
rows.push("");

rows.push("## Execution trace");
rows.push(`Static review only. Packets loaded: ${packets.map((p) => p.agent).join(", ") || "none"}.${missingAgents.length ? ` Missing packets: ${missingAgents.join(", ")}.` : ""}`);
if (shallow) {
  rows.push("Checkout note: shallow clone (worktree files reviewed; git history limited).");
}
const profileLimits = (profile.limitations || []).map(line).filter(Boolean);
if (profileLimits.length > 0) {
  rows.push("Recon limitations:");
  for (const item of profileLimits) rows.push(`- ${item}`);
}
for (const p of packets) {
  const limits = (p.limitations || []).map(line).filter(Boolean);
  if (limits.length > 0) {
    rows.push(`Limitations (${p.agent}):`);
    for (const item of limits) rows.push(`- ${item}`);
  }
}
for (const p of packets) {
  const recs = (p.recommendations || []).map(line).filter(Boolean);
  if (recs.length > 0) {
    rows.push(`Recommendations (${p.agent}):`);
    for (const item of recs) rows.push(`- ${item}`);
  }
}
const unresolvedUnits = ledger.units.filter((u) => (u.unresolved || []).length > 0);
if (unresolvedUnits.length > 0) {
  rows.push("Unresolved ledger units:");
  for (const u of unresolvedUnits) {
    rows.push(`- ${u.control} [${u.status}]: ${u.unresolved.map(line).join(" | ")}`);
  }
}
rows.push("");

rows.push("## Remediation plan");
rows.push("No patches applied.");
for (const group of [["Immediate", (f) => f.remediation && f.remediation.immediate], ["Durable", (f) => f.remediation && f.remediation.durable]]) {
  rows.push(`${group[0]}:`);
  for (const f of open) if (group[1](f)) rows.push(`- [ ] ${f.id}: ${line(group[1](f))}`);
}

const text = `${rows.join("\n")}\n`;
if (out) {
  try {
    if (fs.lstatSync(out).isSymbolicLink()) {
      process.stdout.write(`fail report ${show(out)}: output path must not be a symlink\n`);
      process.exit(1);
    }
  } catch (error) {
    if (!error || error.code !== "ENOENT") {
      process.stdout.write(`fail report ${show(out)}: ${error.message}\n`);
      process.exit(1);
    }
  }
  fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
  fs.writeFileSync(out, text);
  const label = incomplete ? "incomplete" : "ok";
  process.stdout.write(`${label} report ${out} lines=${rows.length} gaps=${gaps.length} open=${open.length} needs-validation=${nv.length} notes=${notes.length}\n`);
} else {
  process.stdout.write(text);
}
process.exit(incomplete ? 3 : 0);

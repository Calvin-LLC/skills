#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {
  priorStatuses,
  readJson,
  readRepoFile,
  rethrowRefused,
  safeGit,
  safeRelativePath,
  validateAgainst,
  show,
} = require("./lib/check.cjs");

const usage = "usage: node seed-ledger.cjs <profile.json> --out <ledger.json> [--root <repo-dir>] [--prior <prior-ledger.json>]";
const args = process.argv.slice(2);
const profileFile = args.shift();
if (!profileFile || profileFile.startsWith("--")) {
  process.stderr.write(`${usage}\n`);
  process.exit(2);
}
let out = null;
let root = process.cwd();
let priorFile = null;
while (args.length) {
  const flag = args.shift();
  const value = args.shift();
  if (flag === "--out") out = value;
  else if (flag === "--root") root = path.resolve(value || ".");
  else if (flag === "--prior") priorFile = value;
  else {
    process.stderr.write(`unknown argument ${show(flag)}\n${usage}\n`);
    process.exit(2);
  }
}
if (!out) {
  process.stderr.write(`--out is required\n${usage}\n`);
  process.exit(2);
}

const LFS_PREFIX = Buffer.from("version https://git-lfs.github.com/spec/v1");
const LFS_MAX_BYTES = 1024;
const SAMPLE_LIMIT = 20;

const range = (prefix, n) => Array.from({ length: n }, (_, i) => `${prefix}${String(i + 1).padStart(2, "0")}`);
const CONTROLS = [
  { owner: "security", ids: range("A", 10) },
  { owner: "security", module: "ai-llm", ids: range("LLM", 10) },
  { owner: "security", module: "agentic", ids: range("ASI", 10).filter((id) => id !== "ASI08") },
  { owner: "reliability", module: "agentic", ids: ["ASI08", "agent-action-logging"] },
  { owner: "security", module: "iac", ids: ["IAC-IAM", "IAC-NETWORK", "IAC-CONTAINER", "IAC-SECRETS"] },
  { owner: "security", module: "tenant-isolation", ids: ["TEN-QUERY", "TEN-CACHE", "TEN-EXPORT", "TEN-DELETE"] },
  { owner: "security", module: "release-compliance", ids: ["REL-PROVENANCE", "REL-SBOM", "REL-VEX", "REL-AIBOM", "REL-CVD"] },
  { owner: "reliability", ids: ["structured-logging", "correlation", "redaction", "bounds", "idempotency", "races", "fail-closed"] },
  { owner: "tests", ids: ["tests"] },
];

function git(...cmd) {
  try {
    return safeGit(root, cmd, { encoding: "utf8" });
  } catch (error) {
    rethrowRefused(error);
    return null;
  }
}

function isEmptySubmodule(repoRoot, subPath) {
  const parts = subPath.split("/");
  if (parts.some((p) => p === "" || p === "." || p === "..")) return false;
  for (let i = 1; i < parts.length; i++) {
    const parent = path.join(repoRoot, ...parts.slice(0, i));
    let pstat;
    try {
      pstat = fs.lstatSync(parent);
    } catch (error) {
      return Boolean(error && error.code === "ENOENT");
    }
    if (pstat.isSymbolicLink() || !pstat.isDirectory()) return false;
  }
  const full = path.join(repoRoot, subPath);
  let stat;
  try {
    stat = fs.lstatSync(full);
  } catch (error) {
    return Boolean(error && error.code === "ENOENT");
  }
  if (stat.isSymbolicLink() || !stat.isDirectory()) return false;
  return fs.readdirSync(full).length === 0;
}

function detectCheckout(repoRoot) {
  const rootReal = fs.realpathSync.native(path.resolve(repoRoot));
  const shallow = (git("rev-parse", "--is-shallow-repository") || "").trim() === "true";
  const lsOut = git("ls-files", "-t", "-z");
  const sparseSet = new Set();
  const trackedSet = new Set();

  if (lsOut) {
    for (const entry of lsOut.split("\0")) {
      if (entry.length <= 2 || entry[1] !== " ") continue;
      const tag = entry[0];
      const rel = entry.slice(2);
      if (tag === "S") sparseSet.add(rel);
      else if (tag !== "R") trackedSet.add(rel);
    }
  }

  const lfsSet = new Set();
  for (const rel of trackedSet) {
    if (safeRelativePath(rel) !== rel) continue;
    let stat;
    try {
      stat = fs.lstatSync(path.join(repoRoot, rel));
    } catch {
      continue;
    }
    if (!stat.isFile() || stat.size < LFS_PREFIX.length || stat.size > LFS_MAX_BYTES) continue;
    try {
      const buf = readRepoFile(repoRoot, rel, { maxBytes: LFS_MAX_BYTES, rootReal });
      if (buf.length <= LFS_MAX_BYTES && buf.subarray(0, LFS_PREFIX.length).equals(LFS_PREFIX)) {
        lfsSet.add(rel);
      }
    } catch {
      continue;
    }
  }

  const emptySubmodules = new Set();
  let hasGitmodules = false;
  try {
    readRepoFile(repoRoot, ".gitmodules", { rootReal });
    hasGitmodules = true;
  } catch {
    hasGitmodules = false;
  }
  if (hasGitmodules) {
    const subOut = git("config", "--no-includes", "--file", ".gitmodules", "-z", "--get-regexp", "^submodule\\..*\\.path$");
    if (subOut) {
      for (const entry of subOut.split("\0")) {
        if (!entry) continue;
        const nl = entry.indexOf("\n");
        if (nl < 0) continue;
        const subPath = entry.slice(nl + 1).replace(/\r?\n$/, "");
        if (!subPath || safeRelativePath(subPath) !== subPath) continue;
        if (isEmptySubmodule(repoRoot, subPath)) emptySubmodules.add(subPath);
      }
    }
  }

  const sparseList = [...sparseSet].sort();
  const lfsList = [...lfsSet].sort();
  return {
    shallow,
    coverage_gaps: {
      sparse: { count: sparseList.length, sample: sparseList.slice(0, SAMPLE_LIMIT) },
      lfs_pointers: { count: lfsList.length, sample: lfsList.slice(0, SAMPLE_LIMIT) },
      empty_submodules: [...emptySubmodules].sort().slice(0, 100),
    },
  };
}

function unlinkIfSafeFile(filePath) {
  let stat;
  try {
    stat = fs.lstatSync(filePath);
  } catch {
    return false;
  }
  if (!stat.isFile() && !stat.isSymbolicLink()) return false;
  fs.unlinkSync(filePath);
  return true;
}

function isInsideDir(parentDir, childDir, strictChild) {
  let pReal;
  let cReal;
  try {
    pReal = fs.realpathSync.native(path.resolve(parentDir));
    cReal = fs.realpathSync.native(path.resolve(childDir));
  } catch {
    pReal = path.resolve(parentDir);
    cReal = path.resolve(childDir);
  }
  const rel = path.relative(pReal, cReal);
  if (strictChild && rel === "") return false;
  return !rel.startsWith("..") && !path.isAbsolute(rel);
}

function isSafeRunDir(runDir, repoRoot) {
  if (runDir.split(path.sep).includes(".tmp")) return true;
  return isInsideDir(os.tmpdir(), runDir, true) && !isInsideDir(repoRoot, runDir, false);
}

function clearStalePackets(outFile, repoRoot) {
  const runDir = path.dirname(path.resolve(outFile));
  if (!isSafeRunDir(runDir, repoRoot)) return [];
  let dirStat;
  try {
    dirStat = fs.lstatSync(runDir);
  } catch {
    return [];
  }
  if (dirStat.isSymbolicLink() || !dirStat.isDirectory()) return [];

  const cleared = [];
  for (const agent of ["security", "reliability", "tests"]) {
    const agentDir = path.join(runDir, agent);
    let astat;
    try {
      astat = fs.lstatSync(agentDir);
    } catch {
      continue;
    }
    if (astat.isSymbolicLink() || !astat.isDirectory()) continue;
    for (const name of ["findings.json", "verification.json", "verified.json"]) {
      if (unlinkIfSafeFile(path.join(agentDir, name))) cleared.push(`${agent}/${name}`);
    }
  }
  for (const vdir of ["verify", "verifier", "verification"]) {
    const verifyDir = path.join(runDir, vdir);
    let vstat;
    try {
      vstat = fs.lstatSync(verifyDir);
    } catch {
      continue;
    }
    if (vstat.isSymbolicLink() || !vstat.isDirectory()) continue;
    for (const entry of fs.readdirSync(verifyDir)) {
      if (!entry.endsWith(".json")) continue;
      if (unlinkIfSafeFile(path.join(verifyDir, entry))) cleared.push(`${vdir}/${entry}`);
    }
  }
  return cleared;
}

try {
  const profile = readJson(profileFile);
  const modules = new Set((profile.modules || []).map((m) => m.name));
  const units = [];
  for (const group of CONTROLS) {
    if (group.module && !modules.has(group.module)) continue;
    if (group.needs && !profile[group.needs]) continue;
    const ids = group.module === "release-compliance" && !profile.ai
      ? group.ids.filter((id) => id !== "REL-AIBOM")
      : group.ids;
    for (const control of ids) {
      units.push({
        control,
        owner: group.owner,
        status: "planned",
        prior_status: "none",
        reviewed_paths: [],
        deleted_paths: [],
        evidence_hash: {},
        fingerprints: [],
        unresolved: [],
      });
    }
  }

  const headRaw = git("rev-parse", "HEAD");
  const head = headRaw ? headRaw.trim() : null;
  const runDir = path.dirname(path.resolve(out));
  const excludeRepoTmp = isInsideDir(root, runDir, false) && runDir.split(path.sep).includes(".tmp");
  const statusOut = excludeRepoTmp
    ? git("status", "--porcelain", "--", ".", ":!.tmp")
    : git("status", "--porcelain", "--", ".");
  const dirty = (statusOut ? statusOut.trim() : "").length > 0;
  const checkout = detectCheckout(root);

  let priorInfo = null;
  if (priorFile) {
    priorInfo = priorStatuses(readJson(priorFile), root);
    for (const u of units) {
      const hit = priorInfo.out[u.control];
      if (hit) {
        u.prior_status = hit.prior_status;
        u.fingerprints = hit.fingerprints.slice();
      } else {
        u.prior_status = "none";
      }
    }
  }

  const ledger = {
    run: { prior_ledger: Boolean(priorFile) },
    base_commit: head || "none",
    dirty,
    checkout,
    profile: { modules: [...modules] },
    units,
  };

  const problems = validateAgainst(readJson(path.join(__dirname, "..", "schemas", "ledger.schema.json")), ledger);
  if (problems.length) {
    for (const p of problems.slice(0, 100)) process.stdout.write(`${p}\n`);
    process.exit(1);
  }

  try {
    if (fs.lstatSync(out).isSymbolicLink()) {
      process.stdout.write(`fail seed ${show(out)}: output path must not be a symlink\n`);
      process.exit(1);
    }
  } catch (error) {
    if (!error || error.code !== "ENOENT") throw error;
  }

  fs.mkdirSync(path.dirname(out), { recursive: true });
  const cleared = clearStalePackets(out, root);
  fs.writeFileSync(out, `${JSON.stringify(ledger, null, 1)}\n`);
  const counts = {};
  for (const u of units) counts[`${u.owner}:${u.status}`] = (counts[`${u.owner}:${u.status}`] || 0) + 1;
  const prefix = [
    priorInfo ? `prior ${JSON.stringify(priorInfo.counts)}` : "",
    cleared.length ? `cleared ${JSON.stringify(cleared)}` : "",
  ].filter(Boolean).join("\n");
  process.stdout.write(
    `${prefix ? `${prefix}\n` : ""}ok seed ${out} units=${units.length} base=${ledger.base_commit.slice(0, 7)} dirty=${dirty} ${JSON.stringify(counts)}\n`
  );
} catch (error) {
  process.stdout.write(`fail seed ${show(out)}: ${error.message}\n`);
  process.exit(1);
}

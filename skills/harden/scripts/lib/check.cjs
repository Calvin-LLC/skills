"use strict";

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const crypto = require("node:crypto");
const { execFileSync } = require("node:child_process");
const { TextDecoder } = require("node:util");

const LIMITS = Object.freeze({
  inputBytes: 5 * 1024 * 1024,
  depth: 64,
  objectFields: 1000,
  errors: 100,
  text: 4096,
  gitTimeoutMs: 60 * 1000,
  gitPrepareMs: 15 * 1000,
  gitOverrides: 1000,
});
const UNSAFE = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu;
const GIT_START_ERRORS = /^(EPERM|EACCES|ENOENT|EAGAIN)$/;
const GIT_DRIVER_KEY = /^(filter|diff|merge)\.(.*)\.(clean|smudge|process|required|textconv|command|driver)$/s;
const GIT_DRIVER_KEYS = Object.freeze({
  filter: ["clean", "smudge", "process"],
  diff: ["textconv", "command"],
  merge: ["driver"],
});
const GIT_NO_DIFF_DRIVERS = ["--no-ext-diff", "--no-textconv", "--no-color"];
const GIT_FIXED_CONFIG = Object.freeze([
  ["core.fsmonitor", "false"],
  ["core.hooksPath", os.devNull],
  ["core.sshCommand", ""],
  ["core.pager", "cat"],
  ["core.quotepath", "false"],
  ["protocol.file.allow", "never"],
  ["protocol.allow", "never"],
  ["diff.external", ""],
  ["log.showSignature", "false"],
  ["diff.submodule", "short"],
  ["submodule.recurse", "false"],
]);
const GIT_FIXED_ENV = Object.freeze({
  GIT_PAGER: "cat",
  PAGER: "cat",
  GIT_TERMINAL_PROMPT: "0",
  GIT_OPTIONAL_LOCKS: "0",
  GIT_ALLOW_PROTOCOL: "",
  GIT_NO_LAZY_FETCH: "1",
});
const GIT_UNSET_PATHSPECS = new Set([
  "GIT_LITERAL_PATHSPECS",
  "GIT_GLOB_PATHSPECS",
  "GIT_NOGLOB_PATHSPECS",
  "GIT_ICASE_PATHSPECS",
]);

class GitRefused extends Error {
  constructor(message) {
    super(message);
    this.name = "GitRefused";
    this.code = "EGITREFUSED";
  }
}

class SafeOpenError extends Error {
  constructor(message, code = "ESAFEOPEN") {
    super(message);
    this.name = "SafeOpenError";
    this.code = code;
  }
}

function rethrowRefused(error) {
  if (error instanceof GitRefused) throw error;
}

function show(value) {
  const text = typeof value === "string" ? value : JSON.stringify(value);
  const clipped = String(text).length > 120 ? `${String(text).slice(0, 120)}...` : String(text);
  return clipped.replace(UNSAFE, (c) => `\\u${c.codePointAt(0).toString(16).padStart(4, "0")}`);
}

function samePath(a, b) {
  return process.platform === "win32" ? a.toLowerCase() === b.toLowerCase() : a === b;
}

function isInsideRoot(rootReal, targetReal) {
  const normRoot = rootReal.endsWith(path.sep) ? rootReal : `${rootReal}${path.sep}`;
  if (process.platform === "win32") {
    const r = rootReal.toLowerCase();
    const nr = normRoot.toLowerCase();
    const t = targetReal.toLowerCase();
    return t === r || t.startsWith(nr);
  }
  return targetReal === rootReal || targetReal.startsWith(normRoot);
}

function sameFile(a, b) {
  return a.ino !== 0n && a.ino === b.ino && a.birthtimeNs === b.birthtimeNs && (a.dev === b.dev || a.dev === 0n || b.dev === 0n);
}

function hasFlag(value) {
  return Number.isInteger(value) && value !== 0;
}

function realOrNull(p) {
  try {
    return fs.realpathSync.native(p);
  } catch {
    return null;
  }
}

function closeQuietly(fd) {
  try {
    fs.closeSync(fd);
  } catch {
    return;
  }
}

function openSafeFd(file, options = {}) {
  const label = options.label || file;
  const raw = String(file);
  if (!raw || raw.includes("\0")) throw new SafeOpenError(`${show(label)} is not a valid path`);
  if (raw.startsWith("\\\\")) throw new SafeOpenError(`${show(label)} must not be a UNC or device path`);
  const resolved = path.resolve(raw);
  if (resolved.startsWith("\\\\")) throw new SafeOpenError(`${show(label)} must not be a UNC or device path`);

  const before = fs.lstatSync(resolved, { bigint: true });
  if (before.isSymbolicLink()) throw new SafeOpenError(`${show(label)} must not be a symlink`);
  if (!before.isFile()) throw new SafeOpenError(`${show(label)} is not a regular file`);
  if (before.ino === 0n) throw new SafeOpenError(`${show(label)} is on a filesystem without a file ID`);

  const flags =
    fs.constants.O_RDONLY |
    (hasFlag(fs.constants.O_NOFOLLOW) ? fs.constants.O_NOFOLLOW : 0) |
    (hasFlag(fs.constants.O_NONBLOCK) ? fs.constants.O_NONBLOCK : 0);

  let fd;
  try {
    fd = fs.openSync(resolved, flags);
  } catch (error) {
    if (error && (error.code === "ELOOP" || error.code === "EMLINK")) {
      throw new SafeOpenError(`${show(label)} must not be a symlink`);
    }
    throw error;
  }

  let after;
  let again;
  try {
    after = fs.fstatSync(fd, { bigint: true });
    again = fs.lstatSync(resolved, { bigint: true });
  } catch (error) {
    closeQuietly(fd);
    throw error;
  }

  if (!after.isFile() || !again.isFile()) {
    closeQuietly(fd);
    throw new SafeOpenError(`${show(label)} is not a regular file`);
  }
  if (after.ino === 0n || again.ino === 0n) {
    closeQuietly(fd);
    throw new SafeOpenError(`${show(label)} is on a filesystem without a file ID`);
  }
  if (!sameFile(after, before) || !sameFile(again, before) || again.dev !== before.dev) {
    closeQuietly(fd);
    throw new SafeOpenError(`${show(label)} changed while it was opened`);
  }
  return { fd, size: Number(after.size), stat: after, resolved };
}

function readFdBounded(fd, size, maxBytes, label) {
  if (size > maxBytes) throw new SafeOpenError(`${show(label)} is ${size} bytes; limit is ${maxBytes}`);
  const chunks = [];
  const chunk = Buffer.allocUnsafe(64 * 1024);
  let total = 0;
  for (;;) {
    const n = fs.readSync(fd, chunk, 0, chunk.length, total);
    if (n === 0) break;
    total += n;
    if (total > maxBytes) throw new SafeOpenError(`${show(label)} exceeds ${maxBytes} bytes`);
    chunks.push(Buffer.from(chunk.subarray(0, n)));
  }
  return Buffer.concat(chunks, total);
}

function readSafeFile(file, options = {}) {
  const maxBytes = options.maxBytes === undefined ? LIMITS.inputBytes : options.maxBytes;
  const label = options.label || file;
  const opened = openSafeFd(file, { label });
  try {
    return readFdBounded(opened.fd, opened.size, maxBytes, label);
  } finally {
    closeQuietly(opened.fd);
  }
}

function safeRelativePath(entry) {
  const file = String(entry).replace(/:\d+(-\d+)?$/, "");
  if (!file || file.startsWith("/") || /^[A-Za-z]:/.test(file) || file.split("/").includes("..") || /[\p{Cc}\\]/u.test(file)) return null;
  return file;
}

function checkParentDirs(root, rel) {
  const parts = rel.split("/");
  if (parts.some((p) => p === "" || p === "." || p === "..")) {
    throw new SafeOpenError(`${show(rel)} is not a normalized repository-relative path`);
  }
  for (let i = 1; i < parts.length; i++) {
    const parent = path.join(root, ...parts.slice(0, i));
    const pstat = fs.lstatSync(parent);
    if (pstat.isSymbolicLink()) throw new SafeOpenError(`${show(rel)} traverses a symlinked directory`);
    if (!pstat.isDirectory()) throw new SafeOpenError(`${show(rel)} has a non-directory parent`);
  }
}

function readRepoFile(root, rel, options = {}) {
  if (safeRelativePath(rel) !== rel) {
    throw new SafeOpenError(`${show(rel)} is not a safe repository-relative file path`);
  }
  const maxBytes = options.maxBytes === undefined ? LIMITS.inputBytes : options.maxBytes;
  const resolvedRoot = options.rootReal || fs.realpathSync.native(path.resolve(root));
  checkParentDirs(root, rel);
  const full = path.join(root, rel);
  const opened = openSafeFd(full, { label: rel });
  try {
    const realFull = fs.realpathSync.native(opened.resolved);
    if (samePath(resolvedRoot, realFull) || !isInsideRoot(resolvedRoot, realFull)) {
      throw new SafeOpenError(`${show(rel)} resolves outside repository root`);
    }
    return readFdBounded(opened.fd, opened.size, maxBytes, rel);
  } finally {
    closeQuietly(opened.fd);
  }
}

function isSafeRepoDir(root, rel, rootReal) {
  const resolvedRoot = rootReal || fs.realpathSync.native(path.resolve(root));
  if (rel === ".") {
    try {
      return fs.statSync(resolvedRoot).isDirectory();
    } catch {
      return false;
    }
  }
  if (safeRelativePath(rel) !== rel) return false;
  const parts = rel.split("/");
  if (parts.some((p) => p === "" || p === "." || p === "..")) return false;
  for (let i = 1; i <= parts.length; i++) {
    const segment = path.join(root, ...parts.slice(0, i));
    let stat;
    try {
      stat = fs.lstatSync(segment);
    } catch {
      return false;
    }
    if (stat.isSymbolicLink() || !stat.isDirectory()) return false;
  }
  const realDir = realOrNull(path.join(root, rel));
  return Boolean(realDir && isInsideRoot(resolvedRoot, realDir));
}

function validateJsonStructure(text, label) {
  const containers = [];
  let inString = false;
  let escaped = false;
  let keyStart = -1;

  const recordKey = (end) => {
    const top = containers[containers.length - 1];
    let key;
    try {
      key = JSON.parse(`"${text.slice(keyStart, end)}"`);
    } catch {
      return;
    }
    if (top.keys.has(key)) {
      throw new Error(`${show(label)} has duplicate object key ${show(key)}`);
    }
    top.keys.add(key);
  };

  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inString) {
      if (escaped) {
        escaped = false;
      } else if (c === "\\") {
        escaped = true;
      } else if (c === '"') {
        inString = false;
        if (keyStart !== -1) {
          recordKey(i);
          keyStart = -1;
        }
      }
      continue;
    }
    if (c === '"') {
      const top = containers[containers.length - 1];
      if (top && top.type === "object" && top.expectsKey) {
        top.expectsKey = false;
        top.fields++;
        if (top.fields > LIMITS.objectFields) {
          throw new Error(`${show(label)} exceeds ${LIMITS.objectFields} fields in an object`);
        }
        keyStart = i + 1;
      }
      inString = true;
    } else if (c === "{" || c === "[") {
      if (containers.length >= LIMITS.depth) {
        throw new Error(`${show(label)} nests deeper than ${LIMITS.depth} levels`);
      }
      containers.push(c === "{" ? { type: "object", expectsKey: true, fields: 0, keys: new Set() } : { type: "array" });
    } else if (c === "}" || c === "]") {
      containers.pop();
    } else if (c === ",") {
      const top = containers[containers.length - 1];
      if (top && top.type === "object") top.expectsKey = true;
    }
  }
}

function readJson(file, options = {}) {
  const buf = options.root
    ? readRepoFile(options.root, file, { maxBytes: LIMITS.inputBytes, rootReal: options.rootReal })
    : readSafeFile(file, { maxBytes: LIMITS.inputBytes, label: file });
  const text = new TextDecoder("utf-8", { fatal: true }).decode(buf);
  validateJsonStructure(text, file);
  return JSON.parse(text);
}

const preparedGit = new Map();

function discoveryRoot(dir) {
  for (let d = dir; ; d = path.dirname(d)) {
    try {
      fs.lstatSync(path.join(d, ".git"));
      return d;
    } catch {
      if (path.dirname(d) === d) return null;
    }
  }
}

function gitConfigEnv(base, config) {
  const env = { ...base };
  for (const key of Object.keys(env)) {
    if (GIT_UNSET_PATHSPECS.has(key.toUpperCase())) delete env[key];
  }
  Object.assign(env, GIT_FIXED_ENV);
  let countKey = "GIT_CONFIG_COUNT";
  for (const key of Object.keys(env)) {
    if (key.toUpperCase() === "GIT_CONFIG_COUNT") {
      countKey = key;
      break;
    }
  }
  const existing = env[countKey];
  if (countKey !== "GIT_CONFIG_COUNT") delete env[countKey];
  let n = /^\d+$/.test(existing || "") ? Number(existing) : 0;
  for (const [key, value] of config) {
    env[`GIT_CONFIG_KEY_${n}`] = key;
    env[`GIT_CONFIG_VALUE_${n}`] = value;
    n += 1;
  }
  env.GIT_CONFIG_COUNT = String(n);
  return env;
}

function gitTimedOut(error) {
  return Boolean(error) && (error.code === "ETIMEDOUT" || Boolean(error.signal));
}

function gitTimeoutError() {
  return new GitRefused(`git refused: git timed out after ${LIMITS.gitPrepareMs / 1000}s`);
}

function runPrepareGit(repo, args, env) {
  return execFileSync("git", ["-C", repo, ...args], {
    env,
    stdio: ["ignore", "pipe", "ignore"],
    timeout: LIMITS.gitPrepareMs,
    maxBuffer: 64 * 1024 * 1024,
  });
}

function gitDriverOverrides(repo, env) {
  let entries;
  try {
    const items = runPrepareGit(repo, ["config", "--list", "-z", "--show-scope"], env).toString("utf8").split("\0");
    entries = [];
    for (let i = 0; i + 1 < items.length; i += 2) entries.push([items[i], items[i + 1]]);
  } catch (error) {
    if (GIT_START_ERRORS.test(error.code || "")) throw error;
    if (gitTimedOut(error)) throw gitTimeoutError();
    try {
      entries = runPrepareGit(repo, ["config", "--list", "-z"], env)
        .toString("utf8")
        .split("\0")
        .map((item) => ["unknown", item]);
    } catch (again) {
      if (GIT_START_ERRORS.test(again.code || "")) throw again;
      throw gitTimedOut(again) ? gitTimeoutError() : new GitRefused("git refused: cannot inspect repository git configuration");
    }
  }

  const names = { filter: new Set(), diff: new Set(), merge: new Set() };
  for (const [scope, item] of entries) {
    const match = GIT_DRIVER_KEY.exec(item.split("\n")[0]);
    if (match && scope !== "global" && scope !== "system" && scope !== "command") {
      names[match[1]].add(match[2]);
    }
  }
  const overrides = [];
  for (const [section, set] of Object.entries(names)) {
    for (const name of set) {
      for (const key of GIT_DRIVER_KEYS[section]) overrides.push([`${section}.${name}.${key}`, ""]);
      if (section === "filter") overrides.push([`filter.${name}.required`, "false"]);
    }
  }
  if (overrides.length > LIMITS.gitOverrides) {
    throw new GitRefused(`git refused: repository defines more than ${LIMITS.gitOverrides} driver overrides`);
  }
  return overrides;
}

function gitWorktreeRefusal(repo, baseEnv) {
  let top = null;
  try {
    top = runPrepareGit(repo, ["rev-parse", "--show-toplevel"], baseEnv).toString("utf8").replace(/\r?\n$/, "");
  } catch (error) {
    if (GIT_START_ERRORS.test(error.code || "")) throw error;
    if (gitTimedOut(error)) return gitTimeoutError();
    return null;
  }
  if (!top) return null;
  const realRepo = realOrNull(repo);
  const discRoot = realRepo && discoveryRoot(realRepo);
  const realTop = realOrNull(top);
  if (!discRoot) {
    return new GitRefused(`git refused: ${show(repo)} has no .git entry but core.worktree points to ${show(top)}`);
  }
  if (!realTop || !samePath(realTop, discRoot) || !isInsideRoot(realTop, realRepo)) {
    return new GitRefused(`git refused: core.worktree points outside ${show(discRoot)} (${show(top)})`);
  }
  return null;
}

function prepareGit(root) {
  const key = path.resolve(root);
  if (preparedGit.has(key)) return preparedGit.get(key);
  if (!fs.existsSync(key)) return [...GIT_FIXED_CONFIG];
  const baseEnv = gitConfigEnv(process.env, GIT_FIXED_CONFIG);
  let result = gitWorktreeRefusal(key, baseEnv);
  if (!result) {
    try {
      result = [...GIT_FIXED_CONFIG, ...gitDriverOverrides(key, baseEnv)];
    } catch (error) {
      if (!(error instanceof GitRefused)) throw error;
      result = error;
    }
  }
  preparedGit.set(key, result);
  return result;
}

function safeGit(root, args, options = {}) {
  const config = prepareGit(root);
  if (config instanceof GitRefused) throw config;
  const [command, ...rest] = args;
  let full = args;
  if (command === "diff") full = [command, ...GIT_NO_DIFF_DRIVERS, "--ignore-submodules=dirty", ...rest];
  else if (command === "show" || command === "log") full = [command, ...GIT_NO_DIFF_DRIVERS, ...rest];
  const { env: extraEnv, config: extraConfig, ...execOptions } = options;
  const mergedConfig = [...(extraConfig || []), ...config];
  const env = { ...gitConfigEnv(process.env, mergedConfig), ...(extraEnv || {}) };
  try {
    return execFileSync("git", ["-C", path.resolve(root), ...full], {
      stdio: ["ignore", "pipe", "ignore"],
      timeout: LIMITS.gitTimeoutMs,
      maxBuffer: 64 * 1024 * 1024,
      ...execOptions,
      env,
    });
  } catch (error) {
    if (error && error.code === "E2BIG") {
      throw new GitRefused("git refused: repository driver overrides exceed environment size");
    }
    if (gitTimedOut(error)) {
      throw new GitRefused(`git refused: git timed out during ${show(command || "command")}`);
    }
    throw error;
  }
}

function typeOf(value) {
  if (value === null) return "null";
  if (Array.isArray(value)) return "array";
  return typeof value;
}

function matchesType(value, type) {
  const actual = typeOf(value);
  if (type === "integer") return Number.isInteger(value);
  if (type === "number") return actual === "number" && Number.isFinite(value);
  return actual === type;
}

function resolveRef(root, ref) {
  if (!ref.startsWith("#/")) throw new Error(`unsupported $ref ${ref}`);
  return ref.slice(2).split("/").reduce((node, key) => node[key], root);
}

function checkSchema(root, schema, value, at, errors) {
  if (errors.length >= LIMITS.errors) return;
  if (schema.$ref) return checkSchema(root, resolveRef(root, schema.$ref), value, at, errors);
  const push = (message) => {
    if (errors.length < LIMITS.errors) errors.push(`${at}: ${message}`);
  };
  if (schema.type) {
    const types = Array.isArray(schema.type) ? schema.type : [schema.type];
    if (!types.some((t) => matchesType(value, t))) return push(`expected ${types.join("|")}, got ${typeOf(value)}`);
  }
  if (schema.enum && !schema.enum.includes(value)) push(`${show(value)} is not one of ${schema.enum.map(show).join(", ")}`);
  if (typeof value === "string") {
    if (schema.minLength !== undefined && value.length < schema.minLength) push(`shorter than ${schema.minLength}`);
    if (schema.maxLength !== undefined && value.length > schema.maxLength) push(`longer than ${schema.maxLength}`);
    if (schema.pattern && !new RegExp(schema.pattern, "u").test(value)) push(`${show(value)} does not match ${schema.pattern}`);
  }
  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) push(`fewer than ${schema.minItems} items`);
    if (schema.maxItems !== undefined && value.length > schema.maxItems) push(`more than ${schema.maxItems} items`);
    if (schema.uniqueItems && new Set(value.map((v) => JSON.stringify(v))).size !== value.length) push("items are not unique");
    if (schema.items) value.forEach((item, i) => checkSchema(root, schema.items, item, `${at}[${i}]`, errors));
  }
  if (typeOf(value) === "object") {
    for (const key of schema.required || []) {
      if (!Object.hasOwn(value, key)) push(`missing required key ${key}`);
    }
    const props = schema.properties || {};
    for (const [key, child] of Object.entries(value)) {
      if (Object.hasOwn(props, key)) checkSchema(root, props[key], child, `${at}.${key}`, errors);
      else if (schema.additionalProperties === false) push(`unexpected key ${show(key)}`);
      else if (typeof schema.additionalProperties === "object") checkSchema(root, schema.additionalProperties, child, `${at}.${key}`, errors);
    }
  }
}

function validateAgainst(schema, value) {
  const errors = [];
  checkSchema(schema, schema, value, "$", errors);
  return errors;
}

function finish(label, file, errors) {
  if (errors.length === 0) {
    process.stdout.write(`ok ${label} ${file}\n`);
    process.exit(0);
  }
  for (const line of errors.slice(0, LIMITS.errors)) process.stdout.write(`${line}\n`);
  process.stdout.write(`fail ${label} ${file} (${errors.length} error${errors.length === 1 ? "" : "s"})\n`);
  process.exit(1);
}

function blobSha(content) {
  const hash = crypto.createHash("sha1");
  hash.update(`blob ${content.length}\0`);
  hash.update(content);
  return hash.digest("hex");
}

function priorStatuses(prior, root) {
  const rootReal = fs.realpathSync.native(path.resolve(root));
  const sameSource = (unit) =>
    unit.deleted_paths.length === 0 &&
    unit.reviewed_paths.every((p) => {
      try {
        return blobSha(readRepoFile(root, p, { rootReal })) === unit.evidence_hash[p];
      } catch {
        return false;
      }
    });
  const out = {};
  const counts = { same_source: 0, changed_source: 0, carried: 0 };
  for (const u of prior.units) {
    let status = "none";
    if (u.status === "covered" || u.status === "candidate" || u.status === "not_applicable") {
      const same = sameSource(u);
      const kind = { covered: "covered", candidate: "open", not_applicable: "not_applicable" }[u.status];
      status = `prior_${kind}_${same ? "same" : "changed"}_source`;
      counts[same ? "same_source" : "changed_source"]++;
    } else if (u.status === "blocked" || u.status === "deferred") {
      status = `prior_${u.status}`;
      counts.carried++;
    }
    out[u.control] = { prior_status: status, fingerprints: u.fingerprints, reviewed_paths: u.reviewed_paths };
  }
  return { out, counts };
}

module.exports = {
  GitRefused,
  LIMITS,
  SafeOpenError,
  blobSha,
  finish,
  isInsideRoot,
  isSafeRepoDir,
  priorStatuses,
  readJson,
  readRepoFile,
  readSafeFile,
  rethrowRefused,
  safeGit,
  safeRelativePath,
  sameFile,
  samePath,
  show,
  validateAgainst,
  validateJsonStructure,
};

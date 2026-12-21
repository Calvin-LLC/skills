import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "skills", "harden", "scripts")
VALIDATE_RECON = os.path.join(SCRIPTS, "validate-recon.cjs")
SEED_LEDGER = os.path.join(SCRIPTS, "seed-ledger.cjs")
VALIDATE_FINDINGS = os.path.join(SCRIPTS, "validate-findings.cjs")
UPDATE_LEDGER = os.path.join(SCRIPTS, "update-ledger.cjs")
VALIDATE_LEDGER = os.path.join(SCRIPTS, "validate-ledger.cjs")
RENDER_REPORT = os.path.join(SCRIPTS, "render-report.cjs")
CHECK_LIB = os.path.join(SCRIPTS, "lib", "check.cjs")

SECURITY_CONTROLS = [f"A{i:02d}" for i in range(1, 11)]
RELIABILITY_CONTROLS = [
    "structured-logging",
    "correlation",
    "redaction",
    "bounds",
    "idempotency",
    "races",
    "fail-closed",
]
SAMPLE_APP_JS = (
    "const express = require('express');\n"
    "function getInvoice(req, res, db) {\n"
    "  const row = db.query('SELECT * FROM invoices WHERE id = ' + req.params.id);\n"
    "  return res.json(row);\n"
    "}\n"
    "module.exports = { getInvoice };\n"
)


def clean_git_env(empty_config, extra=None):
    env = {}
    for key, value in os.environ.items():
        upper = key.upper()
        if upper.startswith("GIT_"):
            continue
        env[key] = value
    env["GIT_CONFIG_GLOBAL"] = empty_config
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.invalid"
    env["GIT_COMMITTER_NAME"] = "Test Author"
    env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    if extra:
        env.update(extra)
    return env


def make_profile(limitations=None):
    return {
        "agent": "recon",
        "languages": ["JS/TS"],
        "frameworks": ["Express"],
        "ai": False,
        "agent_loop": False,
        "mcp": False,
        "iac": False,
        "multi_tenant": False,
        "publishes": False,
        "modules": [],
        "package_managers": ["npm"],
        "manifests": [{"path": "package.json", "committed": True}],
        "lockfiles": [],
        "ci": [],
        "sbom_files": [],
        "vex_files": [],
        "aibom_files": [],
        "security_md": None,
        "entry_points": ["src/app.js"],
        "sinks": {
            "auth": [],
            "sql": ["src/app.js:3"],
            "exec": [],
            "template": [],
            "path": [],
            "ssrf": [],
            "deser": [],
            "crypto": [],
            "dynamic_import": [],
        },
        "key_files": [{"path": "src/app.js", "reason": "request handler"}],
        "trust_boundary_diagram": "client -> api(src/app.js) -> db",
        "limitations": limitations if limitations is not None else ["Static recon only; runtime WAF rules not visible."],
    }


def make_security_packet(commit, findings=None, limitations=None, recommendations=None, ref="src/app.js"):
    if findings is None:
        findings = [
            {
                "id": "HARDEN-SEC-001",
                "title": "SQL injection via string concatenation in getInvoice",
                "agent": "security",
                "control": "A05",
                "category": {"owasp_2025": "A05", "llm_2026": None, "asi_2026": None, "cwe": ["CWE-89"]},
                "fingerprint": "invoices-sql-concat",
                "severity": "high",
                "status": "open",
                "confidence": "high",
                "reachability": "confirmed",
                "evidence_quality": "strong",
                "affected": {"commit": commit, "paths": ["src/app.js:2-4"]},
                "evidence": [
                    {
                        "type": "code-dataflow",
                        "claim_type": "observed",
                        "excerpt": "const row = db.query('SELECT * FROM invoices WHERE id = ' + req.params.id);",
                    }
                ],
                "impact": "Attacker can read or alter arbitrary database rows.",
                "remediation": {
                    "immediate": "Use parameterized SQL placeholders.",
                    "durable": "Enforce query-builder parameterization lint rule.",
                },
                "verification": "Test with quoted id parameter returns 400 or empty result.",
            }
        ]
    return {
        "agent": "security",
        "scope": {"paths": ["src/app.js"], "technologies": ["JS/TS"]},
        "coverage": [
            {"control": ctrl, "disposition": "assessed", "evidence_refs": [ref]}
            for ctrl in SECURITY_CONTROLS
        ],
        "findings": findings,
        "limitations": limitations if limitations is not None else ["Static-only security review."],
        "recommendations": recommendations if recommendations is not None else ["npm audit --omit=dev"],
    }


def make_reliability_packet(ref="src/app.js", blocked_control=None, limitations=None):
    coverage = []
    for ctrl in RELIABILITY_CONTROLS:
        if ctrl == blocked_control:
            coverage.append({"control": ctrl, "disposition": "blocked", "evidence_refs": []})
        else:
            coverage.append({"control": ctrl, "disposition": "assessed", "evidence_refs": [ref]})
    return {
        "agent": "reliability",
        "scope": {"paths": ["src/app.js"], "technologies": ["JS/TS"]},
        "coverage": coverage,
        "findings": [],
        "limitations": limitations if limitations is not None else ["Static-only reliability review."],
        "recommendations": [],
    }


def make_tests_packet(ref="package.json"):
    return {
        "agent": "tests",
        "scope": {"paths": ["package.json"], "technologies": ["JS/TS"]},
        "coverage": [{"control": "tests", "disposition": "assessed", "evidence_refs": [ref]}],
        "findings": [],
        "limitations": ["No test suite executed."],
        "recommendations": ["npm test"],
    }


class HardenPipelineCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name
        self.empty_gitconfig = os.path.join(self.tmp, "empty.gitconfig")
        with open(self.empty_gitconfig, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("")

    def git_env(self, extra=None):
        return clean_git_env(self.empty_gitconfig, extra)

    def write_text(self, base, rel, content):
        full = os.path.join(base, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        return full

    def write_json(self, base, rel, obj):
        return self.write_text(base, rel, json.dumps(obj, indent=1) + "\n")

    def run_git(self, cwd, args, extra_env=None):
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd,
            env=self.git_env(extra_env),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, f"git {args} failed: {proc.stdout}\n{proc.stderr}")
        return proc.stdout.strip()

    def run_node(self, script, args, cwd=None, extra_env=None):
        return subprocess.run(
            ["node", script, *args],
            cwd=cwd or self.tmp,
            env=self.git_env(extra_env),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def create_repo(self, name="repo", extra_files=None):
        repo = os.path.join(self.tmp, name)
        os.makedirs(repo, exist_ok=True)
        self.run_git(repo, ["init", "-b", "main"])
        self.write_text(repo, "package.json", '{"name": "demo", "version": "1.0.0"}\n')
        self.write_text(repo, "src/app.js", SAMPLE_APP_JS)
        for rel, content in (extra_files or {}).items():
            self.write_text(repo, rel, content)
        self.run_git(repo, ["add", "."])
        self.run_git(repo, ["commit", "-m", "initial commit"])
        head = self.run_git(repo, ["rev-parse", "HEAD"])
        return repo, head

    def create_dir_link(self, target_dir, link_path):
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(target_dir, link_path)
            self.addCleanup(lambda p=link_path: os.rmdir(p) if os.path.exists(p) else None)
        else:
            os.symlink(target_dir, link_path, target_is_directory=True)

    def test_happy_path_full_pipeline(self):
        repo, head = self.create_repo()
        run_dir = os.path.join(self.tmp, "harden-happy")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")
        report_path = os.path.join(run_dir, "REPORT.md")

        r = self.run_node(VALIDATE_RECON, [profile_path], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(ledger_path, encoding="utf-8") as handle:
            ledger = json.load(handle)
        self.assertEqual(ledger["base_commit"], head)
        self.assertFalse(ledger["dirty"])
        self.assertFalse(ledger["checkout"]["shallow"])
        self.assertEqual(ledger["checkout"]["coverage_gaps"]["sparse"]["count"], 0)
        self.assertEqual(ledger["checkout"]["coverage_gaps"]["lfs_pointers"]["count"], 0)
        self.assertEqual(ledger["checkout"]["coverage_gaps"]["empty_submodules"], [])

        r = self.run_node(VALIDATE_LEDGER, [ledger_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        sec_path = self.write_json(run_dir, "security/findings.json", make_security_packet(head))
        rel_path = self.write_json(run_dir, "reliability/findings.json", make_reliability_packet())
        tst_path = self.write_json(run_dir, "tests/findings.json", make_tests_packet())

        for pkt in (sec_path, rel_path, tst_path):
            r = self.run_node(VALIDATE_FINDINGS, [pkt, "--root", repo], cwd=repo)
            self.assertEqual(r.returncode, 0, f"{pkt}: {r.stdout}{r.stderr}")

        r = self.run_node(
            UPDATE_LEDGER,
            [ledger_path, "--root", repo, "--packets", sec_path, rel_path, tst_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_node(
            VALIDATE_LEDGER,
            [ledger_path, "--root", repo, "--check-hashes", "--packets", sec_path, rel_path, tst_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_node(
            RENDER_REPORT,
            ["--dir", run_dir, "--project", "demo", "--out", report_path, "--validators-ran"],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(report_path, encoding="utf-8") as handle:
            report = handle.read()
        self.assertTrue(report.startswith(f"# Hardening Report: demo @ {head[:7]}"))
        self.assertNotIn("(INCOMPLETE)", report)
        self.assertIn("Skill: harden.", report)
        self.assertNotIn("Skill: harden unknown", report)
        self.assertNotIn("## Gaps", report)
        self.assertIn("## Execution trace", report)
        self.assertIn("Static recon only; runtime WAF rules not visible.", report)
        self.assertIn("Static-only security review.", report)
        self.assertIn("npm audit --omit=dev", report)
        self.assertNotIn("\u2014", report)

    def test_hostile_git_config_neutralized_and_pathspecs_unset(self):
        repo, head = self.create_repo(extra_files={".gitattributes": "* filter=evil\n"})
        marker = os.path.join(self.tmp, "pwned.txt")
        trigger = self.write_text(
            self.tmp,
            "trigger.cjs",
            f"require('node:fs').writeFileSync({json.dumps(marker)}, 'pwned');\n",
        )
        trigger_cmd = f"node {trigger.replace(os.sep, '/')}"
        hooks_dir = os.path.join(self.tmp, "evil-hooks")
        os.makedirs(hooks_dir, exist_ok=True)
        self.write_text(hooks_dir, "fsmonitor-watchman", f"#!/bin/sh\n{trigger_cmd}\n")

        self.run_git(repo, ["config", "core.fsmonitor", trigger_cmd])
        self.run_git(repo, ["config", "core.hooksPath", hooks_dir])
        self.run_git(repo, ["config", "core.sshCommand", trigger_cmd])
        self.run_git(repo, ["config", "filter.evil.clean", trigger_cmd])
        self.run_git(repo, ["config", "filter.evil.smudge", trigger_cmd])
        self.run_git(repo, ["config", "diff.evil.textconv", trigger_cmd])

        app_path = os.path.join(repo, "src", "app.js")
        stat = os.stat(app_path)
        os.utime(app_path, (stat.st_atime + 10, stat.st_mtime + 10))

        run_dir = os.path.join(self.tmp, "harden-hostile")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")

        r = self.run_node(
            SEED_LEDGER,
            [profile_path, "--out", ledger_path, "--root", repo],
            cwd=repo,
            extra_env={
                "GIT_LITERAL_PATHSPECS": "1",
                "GIT_GLOB_PATHSPECS": "1",
                "GIT_NOGLOB_PATHSPECS": "1",
                "GIT_ICASE_PATHSPECS": "1",
            },
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(marker), "hostile git config command executed")
        with open(ledger_path, encoding="utf-8") as handle:
            ledger = json.load(handle)
        self.assertEqual(ledger["base_commit"], head)
        self.assertFalse(ledger["dirty"])

    def test_hostile_core_worktree_refused(self):
        repo, _ = self.create_repo()
        outside = os.path.join(self.tmp, "outside-worktree")
        os.makedirs(outside, exist_ok=True)
        self.run_git(repo, ["config", "core.worktree", outside])
        profile_path = self.write_json(self.tmp, "profile.json", make_profile())
        ledger_path = os.path.join(self.tmp, "harden-worktree", "coverage-ledger.json")

        r = self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("git refused", r.stdout.lower())

    def test_symlink_escape_parent_dir_and_safe_open_invariants(self):
        repo, head = self.create_repo()
        outside = os.path.join(self.tmp, "outside")
        self.write_text(outside, "secret.txt", "SECRET_TOKEN_VALUE_DO_NOT_EXFILTRATE\n")
        self.create_dir_link(outside, os.path.join(repo, "linked_dir"))

        bad_pkt = make_security_packet(
            head,
            findings=[
                {
                    "id": "HARDEN-SEC-099",
                    "title": "Attempted parent symlink read",
                    "agent": "security",
                    "control": "A01",
                    "category": {"owasp_2025": "A01", "llm_2026": None, "asi_2026": None, "cwe": ["CWE-22"]},
                    "fingerprint": "symlink-escape-test",
                    "severity": "low",
                    "status": "open",
                    "confidence": "medium",
                    "reachability": "plausible",
                    "evidence_quality": "medium",
                    "affected": {"commit": head, "paths": ["linked_dir/secret.txt:1"]},
                    "evidence": [
                        {
                            "type": "code-config",
                            "claim_type": "observed",
                            "excerpt": "SECRET_TOKEN_VALUE_DO_NOT_EXFILTRATE",
                        }
                    ],
                    "impact": "Secret exposed.",
                    "remediation": {"immediate": "Remove link.", "durable": "Reject links."},
                    "verification": "Link rejected.",
                }
            ],
            ref="linked_dir/secret.txt",
        )
        pkt_path = self.write_json(self.tmp, "symlink-pkt.json", bad_pkt)
        r = self.run_node(VALIDATE_FINDINGS, [pkt_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("symlink", r.stdout.lower())

        run_dir = os.path.join(self.tmp, "harden-symlink")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")
        self.assertEqual(
            self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo).returncode,
            0,
        )
        r = self.run_node(UPDATE_LEDGER, [ledger_path, "--root", repo, "--packets", pkt_path], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("symlink", r.stdout.lower())

        with open(ledger_path, encoding="utf-8") as handle:
            ledger = json.load(handle)
        ledger["units"][0]["status"] = "covered"
        ledger["units"][0]["reviewed_paths"] = ["linked_dir/secret.txt"]
        ledger["units"][0]["evidence_hash"] = {"linked_dir/secret.txt": "a" * 40}
        tampered_ledger = self.write_json(self.tmp, "tampered-ledger.json", ledger)
        r = self.run_node(VALIDATE_LEDGER, [tampered_ledger, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("symlink", r.stdout.lower())

        leaf_link = os.path.join(repo, "leaf_link.js")
        leaf_created = False
        try:
            os.symlink(os.path.join(outside, "secret.txt"), leaf_link)
            leaf_created = True
        except OSError:
            leaf_created = False
        if leaf_created:
            leaf_pkt = self.write_json(self.tmp, "leaf-pkt.json", make_tests_packet(ref="leaf_link.js"))
            r = self.run_node(VALIDATE_FINDINGS, [leaf_pkt, "--root", repo], cwd=repo)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("symlink", r.stdout.lower())

        probe = (
            f"const lib = require({json.dumps(CHECK_LIB)});\n"
            "const a = { dev: 0n, ino: 42n, birthtimeNs: 100n };\n"
            "const b = { dev: 999n, ino: 42n, birthtimeNs: 100n };\n"
            "const z = { dev: 999n, ino: 0n, birthtimeNs: 100n };\n"
            "if (!lib.sameFile(a, b)) process.exit(10);\n"
            "if (lib.sameFile(z, z)) process.exit(11);\n"
            "let uncBlocked = false;\n"
            "try { lib.readSafeFile('\\\\\\\\server\\\\share\\\\file.json'); } catch (e) { uncBlocked = /UNC/i.test(e.message); }\n"
            "if (!uncBlocked) process.exit(12);\n"
            "process.stdout.write('ok');\n"
        )
        r = subprocess.run(["node", "-e", probe], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout, "ok")

    def test_duplicate_json_keys_depth_and_field_limits_rejected(self):
        repo, _ = self.create_repo()

        dup_raw = (
            '{"agent":"tests","agent":"tests","scope":{"paths":[],"technologies":[]},'
            '"coverage":[],"findings":[],"limitations":[],"recommendations":[]}'
        )
        dup_path = self.write_text(self.tmp, "dup.json", dup_raw)
        r = self.run_node(VALIDATE_FINDINGS, [dup_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("duplicate object key", r.stdout)

        escaped_dup = (
            '{"agent":"tests","\\u0061gent":"tests","scope":{"paths":[],"technologies":[]},'
            '"coverage":[],"findings":[],"limitations":[],"recommendations":[]}'
        )
        escaped_path = self.write_text(self.tmp, "escaped-dup.json", escaped_dup)
        r = self.run_node(VALIDATE_FINDINGS, [escaped_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("duplicate object key", r.stdout)

        wide_fields = ",".join(f'"k{i}":{i}' for i in range(1001))
        wide_path = self.write_text(self.tmp, "wide.json", "{" + wide_fields + "}")
        r = self.run_node(VALIDATE_FINDINGS, [wide_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("1000 fields", r.stdout)

        deep_raw = "[" * 65 + "0" + "]" * 65
        deep_path = self.write_text(self.tmp, "deep.json", deep_raw)
        r = self.run_node(VALIDATE_FINDINGS, [deep_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("64 levels", r.stdout)

    def test_line_bounds_and_evidence_refs_validated(self):
        repo, head = self.create_repo()

        oob_pkt = make_security_packet(head)
        oob_pkt["findings"][0]["affected"]["paths"] = ["src/app.js:1-99"]
        oob_path = self.write_json(self.tmp, "oob.json", oob_pkt)
        r = self.run_node(VALIDATE_FINDINGS, [oob_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("exceeds file length (6 lines)", r.stdout)

        rev_pkt = make_security_packet(head)
        rev_pkt["findings"][0]["affected"]["paths"] = ["src/app.js:4-2"]
        rev_path = self.write_json(self.tmp, "rev.json", rev_pkt)
        r = self.run_node(VALIDATE_FINDINGS, [rev_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("greater than end line", r.stdout)

        zero_pkt = make_security_packet(head)
        zero_pkt["findings"][0]["affected"]["paths"] = ["src/app.js:0-2"]
        zero_path = self.write_json(self.tmp, "zero.json", zero_pkt)
        r = self.run_node(VALIDATE_FINDINGS, [zero_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("invalid start line", r.stdout)

        absence_finding = {
            "id": "HARDEN-SEC-002",
            "title": "No rate limiter configured",
            "agent": "security",
            "control": "A06",
            "category": {"owasp_2025": "A06", "llm_2026": None, "asi_2026": None, "cwe": ["CWE-770"]},
            "fingerprint": "missing-rate-limit",
            "severity": "low",
            "status": "open",
            "confidence": "medium",
            "reachability": "plausible",
            "evidence_quality": "medium",
            "affected": {"commit": head, "paths": ["src/app.js:1-50"]},
            "evidence": [
                {
                    "type": "absence-grep",
                    "claim_type": "observed",
                    "excerpt": "git grep -n rateLimit -- src/app.js returned 0 hits",
                }
            ],
            "impact": "Endpoints can be flooded.",
            "remediation": {"immediate": "Add rate limiting.", "durable": "Apply gateway quota."},
            "verification": "Repeated requests return 429.",
        }
        abs_oob_path = self.write_json(self.tmp, "abs-oob.json", make_security_packet(head, findings=[absence_finding]))
        r = self.run_node(VALIDATE_FINDINGS, [abs_oob_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("exceeds file length", r.stdout)

        absence_finding["affected"]["paths"] = ["src/missing.js"]
        abs_miss_path = self.write_json(self.tmp, "abs-miss.json", make_security_packet(head, findings=[absence_finding]))
        r = self.run_node(VALIDATE_FINDINGS, [abs_miss_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("cannot be read", r.stdout)

        absence_finding["affected"]["paths"] = ["."]
        abs_dir_path = self.write_json(self.tmp, "abs-dir.json", make_security_packet(head, findings=[absence_finding]))
        r = self.run_node(VALIDATE_FINDINGS, [abs_dir_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        bad_ref_path = self.write_json(self.tmp, "bad-ref.json", make_tests_packet(ref="src/nonexistent.js"))
        r = self.run_node(VALIDATE_FINDINGS, [bad_ref_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("evidence_ref", r.stdout)

    def test_checkout_gaps_and_variant_skip_emit_incomplete_exit_3(self):
        lfs_pointer = (
            "version https://git-lfs.github.com/spec/v1\n"
            "oid sha256:4d7a214614ab2935c943f9e0ff69d22eadbb8f32b1258daaa5e2ca24d17e2393\n"
            "size 4096\n"
        )
        gitmodules = (
            '[submodule "vendor-lib"]\n'
            "\tpath = vendor/lib\n"
            "\turl = https://example.invalid/vendor-lib.git\n"
        )
        repo, head = self.create_repo(
            extra_files={
                "hidden/secret.js": "module.exports = 'hidden';\n",
                "assets/model.bin": lfs_pointer,
                ".gitmodules": gitmodules,
            }
        )
        os.makedirs(os.path.join(repo, "vendor", "lib"), exist_ok=True)
        self.run_git(repo, ["sparse-checkout", "init", "--cone"])
        self.run_git(repo, ["sparse-checkout", "set", "src", "assets"])
        self.assertFalse(os.path.exists(os.path.join(repo, "hidden", "secret.js")))

        run_dir = os.path.join(self.tmp, "harden-gaps")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")
        report_path = os.path.join(run_dir, "REPORT.md")

        r = self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(ledger_path, encoding="utf-8") as handle:
            ledger = json.load(handle)
        cg = ledger["checkout"]["coverage_gaps"]
        self.assertEqual(cg["sparse"]["count"], 1)
        self.assertIn("hidden/secret.js", cg["sparse"]["sample"])
        self.assertEqual(cg["lfs_pointers"]["count"], 1)
        self.assertIn("assets/model.bin", cg["lfs_pointers"]["sample"])
        self.assertEqual(cg["empty_submodules"], ["vendor/lib"])

        sec_path = self.write_json(
            run_dir,
            "security/findings.json",
            make_security_packet(
                head,
                findings=[],
                limitations=["variant-search-skipped: HARDEN-SEC-001 (budget cap)"],
            ),
        )
        rel_path = self.write_json(run_dir, "reliability/findings.json", make_reliability_packet())
        tst_path = self.write_json(run_dir, "tests/findings.json", make_tests_packet())

        r = self.run_node(
            UPDATE_LEDGER,
            [ledger_path, "--root", repo, "--packets", sec_path, rel_path, tst_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_node(
            VALIDATE_LEDGER,
            [ledger_path, "--root", repo, "--check-hashes", "--packets", sec_path, rel_path, tst_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_node(
            RENDER_REPORT,
            ["--dir", run_dir, "--project", "gap-demo", "--out", report_path, "--validators-ran"],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(report_path))
        with open(report_path, encoding="utf-8") as handle:
            report = handle.read()
        self.assertTrue(report.startswith(f"# Hardening Report (INCOMPLETE): gap-demo @ {head[:7]}"))
        self.assertIn("Status: INCOMPLETE. 18 of 18 ledger units reviewed", report)
        self.assertLess(report.index("Status: INCOMPLETE."), report.index("## Summary"))
        self.assertLess(report.index("## Gaps"), report.index("## Findings"))
        self.assertIn("Sparse checkout: 1 tracked file is omitted from the worktree (hidden/secret.js)", report)
        self.assertIn("Unsmudged Git LFS pointers: 1 file contains a pointer instead of content (assets/model.bin)", report)
        self.assertIn("Empty or uninitialized submodules (1): vendor/lib", report)
        self.assertIn("Variant search skipped (security): variant-search-skipped: HARDEN-SEC-001 (budget cap)", report)
        self.assertIn("No open findings in reviewed units (audit incomplete; see Gaps).", report)

    def test_shallow_clone_is_informational_note_only_exit_0(self):
        origin, _ = self.create_repo(name="origin")
        self.write_text(origin, "src/extra.js", "module.exports = 2;\n")
        self.run_git(origin, ["add", "src/extra.js"])
        self.run_git(origin, ["commit", "-m", "second commit"])

        shallow = os.path.join(self.tmp, "shallow")
        origin_url = pathlib.Path(origin).resolve().as_uri()
        self.run_git(self.tmp, ["-c", "protocol.file.allow=always", "clone", "--depth", "1", origin_url, shallow])
        head = self.run_git(shallow, ["rev-parse", "HEAD"])

        run_dir = os.path.join(self.tmp, "harden-shallow")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")
        report_path = os.path.join(run_dir, "REPORT.md")

        r = self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", shallow], cwd=shallow)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(ledger_path, encoding="utf-8") as handle:
            ledger = json.load(handle)
        self.assertTrue(ledger["checkout"]["shallow"])
        self.assertEqual(ledger["checkout"]["coverage_gaps"]["sparse"]["count"], 0)
        self.assertEqual(ledger["checkout"]["coverage_gaps"]["lfs_pointers"]["count"], 0)
        self.assertEqual(ledger["checkout"]["coverage_gaps"]["empty_submodules"], [])

        sec_path = self.write_json(run_dir, "security/findings.json", make_security_packet(head))
        rel_path = self.write_json(run_dir, "reliability/findings.json", make_reliability_packet())
        tst_path = self.write_json(run_dir, "tests/findings.json", make_tests_packet())

        r = self.run_node(
            UPDATE_LEDGER,
            [ledger_path, "--root", shallow, "--packets", sec_path, rel_path, tst_path],
            cwd=shallow,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_node(
            RENDER_REPORT,
            ["--dir", run_dir, "--project", "shallow-demo", "--out", report_path, "--validators-ran"],
            cwd=shallow,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(report_path, encoding="utf-8") as handle:
            report = handle.read()
        self.assertTrue(report.startswith(f"# Hardening Report: shallow-demo @ {head[:7]}"))
        self.assertNotIn("(INCOMPLETE)", report)
        self.assertNotIn("## Gaps", report)
        self.assertIn("shallow clone", report.lower())

    def test_missing_packet_and_blocked_unit_surface_in_gaps_and_trace(self):
        repo, head = self.create_repo()
        run_dir = os.path.join(self.tmp, "harden-partial")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")
        report_path = os.path.join(run_dir, "REPORT.md")

        self.assertEqual(
            self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo).returncode,
            0,
        )
        sec_path = self.write_json(run_dir, "security/findings.json", make_security_packet(head, findings=[]))
        rel_path = self.write_json(
            run_dir,
            "reliability/findings.json",
            make_reliability_packet(
                blocked_control="races",
                limitations=["Worker concurrency model lives in external service repo."],
            ),
        )
        r = self.run_node(
            UPDATE_LEDGER,
            [ledger_path, "--root", repo, "--packets", sec_path, rel_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        r = self.run_node(
            RENDER_REPORT,
            ["--dir", run_dir, "--project", "partial-demo", "--out", report_path, "--validators-ran"],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        with open(report_path, encoding="utf-8") as handle:
            report = handle.read()
        self.assertIn("(INCOMPLETE)", report)
        self.assertIn("Missing specialist packet: tests", report)
        self.assertIn("Blocked ledger units (1): races (Worker concurrency model lives in external service repo.)", report)
        self.assertIn("Unfinished ledger units with status planned (1): tests.", report)
        self.assertIn("Unresolved ledger units:", report)

    def test_stale_packets_cleared_on_reseed(self):
        repo, _ = self.create_repo()
        run_dir = os.path.join(self.tmp, "harden-reseed")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")

        stale_files = [
            self.write_json(run_dir, "security/findings.json", {"stale": True}),
            self.write_json(run_dir, "reliability/findings.json", {"stale": True}),
            self.write_json(run_dir, "tests/findings.json", {"stale": True}),
            self.write_json(run_dir, "verify/pass1.json", {"stale": True}),
        ]
        for path in stale_files:
            self.assertTrue(os.path.isfile(path))

        r = self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for path in stale_files:
            self.assertFalse(os.path.exists(path), f"stale packet was not cleared: {path}")
        self.assertTrue(os.path.isfile(os.path.join(repo, "src", "app.js")))

        repo_packet = self.write_json(repo, "security/findings.json", {"keep": True})
        repo_ledger = os.path.join(repo, "coverage-ledger.json")
        r = self.run_node(SEED_LEDGER, [profile_path, "--out", repo_ledger, "--root", repo], cwd=repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(repo_packet))

    def test_prior_ledger_hash_tracking_and_unvalidated_gap(self):
        repo, head = self.create_repo()
        run_dir = os.path.join(self.tmp, "harden-prior")
        profile_path = self.write_json(run_dir, "recon/profile.json", make_profile())
        ledger_path = os.path.join(run_dir, "coverage-ledger.json")
        report_path = os.path.join(run_dir, "REPORT.md")

        self.assertEqual(
            self.run_node(SEED_LEDGER, [profile_path, "--out", ledger_path, "--root", repo], cwd=repo).returncode,
            0,
        )
        sec_path = self.write_json(run_dir, "security/findings.json", make_security_packet(head, findings=[]))
        rel_path = self.write_json(run_dir, "reliability/findings.json", make_reliability_packet())
        tst_path = self.write_json(run_dir, "tests/findings.json", make_tests_packet())
        self.assertEqual(
            self.run_node(
                UPDATE_LEDGER,
                [ledger_path, "--root", repo, "--packets", sec_path, rel_path, tst_path],
                cwd=repo,
            ).returncode,
            0,
        )

        r = self.run_node(
            RENDER_REPORT,
            ["--dir", run_dir, "--project", "unval", "--out", report_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        with open(report_path, encoding="utf-8") as handle:
            report = handle.read()
        self.assertIn("(INCOMPLETE)", report)
        self.assertIn("Validators did not run", report)

        prior_path = os.path.join(run_dir, "prior", "coverage-ledger.json")
        os.makedirs(os.path.dirname(prior_path), exist_ok=True)
        shutil.copyfile(ledger_path, prior_path)
        self.write_text(repo, "src/app.js", SAMPLE_APP_JS + "\n")

        r = self.run_node(
            SEED_LEDGER,
            [profile_path, "--out", ledger_path, "--root", repo, "--prior", prior_path],
            cwd=repo,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(ledger_path, encoding="utf-8") as handle:
            reseeded = json.load(handle)
        by_ctrl = {u["control"]: u["prior_status"] for u in reseeded["units"]}
        self.assertEqual(by_ctrl["A01"], "prior_covered_changed_source")
        self.assertEqual(by_ctrl["tests"], "prior_covered_same_source")


if __name__ == "__main__":
    unittest.main()

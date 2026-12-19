#!/usr/bin/env python3
"""Check that the clone agents load is the commit of this checkout, untouched, and linked everywhere.

Verdict is the last stdout line: PASS, SKIP or FAIL. SKILLS_HOME replaces the home directory,
as it does for install.ps1 and install.sh.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("SKILLS_HOME") or Path.home())
CLONE = HOME / ".agents" / "calvin-skills"
OMP_AGENT = HOME / ".omp" / "agent"
AGY_CONFIG = HOME / ".gemini" / "config"
PRIME_AGENT = HOME / ".prime" / "agent"
RULE_TARGETS = [(OMP_AGENT, HOME / ".agents" / "calvin-skills-omp-rules.txt")]
LIST_LIMIT = 6


def tool_dirs():
    # install.sh honours these three variables, install.ps1 does not; a test home honours neither.
    if os.name == "nt" or os.environ.get("SKILLS_HOME"):
        return HOME / ".claude", HOME / ".config" / "muse", HOME / ".codex"
    return (Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude"),
            Path(os.environ.get("MUSE_CONFIG_DIR") or HOME / ".config" / "muse"),
            Path(os.environ.get("CODEX_HOME") or HOME / ".codex"))


def soul_links():
    # OMP reads RULES.md and Muse Code reads AGENTS.md; neither reads SOUL.md.
    return [HOME / ".pi" / "agent" / "SOUL.md", HOME / ".agents" / "SOUL.md", OMP_AGENT / "RULES.md",
            tool_dirs()[1] / "AGENTS.md"]


def skill_roots():
    claude, muse, codex = tool_dirs()
    return [
        HOME / ".agents" / "skills",
        claude / "skills",
        muse / "skills",
        codex / "skills",
    ]


def git(path, *args):
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX")}
    proc = subprocess.run(["git", "-C", str(path)] + list(args), capture_output=True, text=True, env=env)
    return proc.stdout.rstrip("\r\n") if proc.returncode == 0 else None


def real(path):
    return os.path.normcase(os.path.realpath(str(path)))


def short_list(names):
    names = sorted(names)
    shown = ", ".join(names[:LIST_LIMIT])
    return shown + (" and %d more" % (len(names) - LIST_LIMIT) if len(names) > LIST_LIMIT else "")


def status_counts(lines):
    names = {"??": "untracked"}
    counts = {}
    for line in lines:
        code = line[:2]
        if code in names:
            label = names[code]
        elif "U" in code:
            label = "conflicted"
        elif "D" in code:
            label = "deleted"
        elif "R" in code:
            label = "renamed"
        elif "A" in code:
            label = "added"
        else:
            label = "modified"
        counts[label] = counts.get(label, 0) + 1
    return ", ".join("%d %s" % (n, label) for label, n in sorted(counts.items()))


def folder_files(folder):
    files = {}
    for dirpath, dirnames, filenames in os.walk(str(folder)):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            path = Path(dirpath) / name
            # Muse keeps a copy whose content is unchanged, so a checkout that only flipped line endings is not stale.
            files[path.relative_to(folder).as_posix()] = path.read_bytes().replace(b"\r\n", b"\n")
    return files


def removed_from_clone(path, skills_dir):
    full = os.path.normcase(str(path).replace("\\\\?\\", ""))
    return full.startswith(os.path.normcase(str(skills_dir)) + os.sep) and not os.path.exists(full)


def dangling_links(root, skills_dir):
    gone = []
    for entry in root.iterdir():
        try:
            target = os.readlink(entry)
        except OSError:
            continue
        if removed_from_clone(target, skills_dir):
            gone.append(entry.name)
    return gone


def dropped_rules(rule_list, linked_rules, rules_dir):
    try:
        listed = rule_list.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [name for name in listed if name and not (rules_dir / name).exists() and os.path.lexists(linked_rules / name)]


def lf_text(path):
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")


def prime_rules_text(soul, rules_dir):
    parts = [lf_text(soul).strip("\n")]
    rules = sorted(rules_dir.glob("*.md"), key=lambda r: r.name) if rules_dir.is_dir() else []
    for rule in rules:
        lines = lf_text(rule).split("\n")
        if lines[0] == "---" and "---" in lines[1:]:
            lines = lines[lines.index("---", 1) + 1:]
        parts.append("## %s\n\n%s" % (rule.stem, "\n".join(lines).strip("\n")))
    return "\n\n".join(parts) + "\n"


def muse_leftovers(root, skills_dir):
    try:
        lock = json.loads((root / ".muse" / "lock.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [name for name, entry in (lock.get("skills") or {}).items()
            if removed_from_clone(((entry.get("source") or {}).get("path") or ""), skills_dir)]


def agy_agents_text(soul, adapter):
    return lf_text(soul).strip("\n") + "\n\n" + lf_text(adapter).strip("\n") + "\n"


def agy_legacy_rules(linked_rules, rules_dir, rule_list):
    if not linked_rules.is_dir():
        return []
    found = set()
    rules_prefix = os.path.normcase(str(rules_dir.resolve())) + os.sep if rules_dir.is_dir() else ""
    repo_rules = list(rules_dir.glob("*.md")) if rules_dir.is_dir() else []
    try:
        listed = {line.strip() for line in rule_list.read_text(encoding="utf-8").splitlines() if line.strip()}
    except OSError:
        listed = set()
    for entry in linked_rules.iterdir():
        if entry.name in listed:
            found.add(entry.name)
            continue
        try:
            target = os.readlink(entry)
            full = os.path.normcase(str(target).replace("\\\\?\\", ""))
            if rules_prefix and full.startswith(rules_prefix):
                found.add(entry.name)
                continue
        except OSError:
            pass
        if entry.is_file():
            for src in repo_rules:
                try:
                    if os.path.samefile(entry, src):
                        found.add(entry.name)
                        break
                except OSError:
                    pass
    return sorted(found)


def agy_hooks_registered(hooks_path, hook_script):
    try:
        data = json.loads(hooks_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    calvin = data.get("calvin-skills")
    if not isinstance(calvin, dict):
        return False
    pre = calvin.get("PreToolUse") or []
    stop = calvin.get("Stop") or []
    if not pre or not stop:
        return False
    target = os.path.normcase(str(hook_script.resolve())).replace("\\", "/")
    pre_cmds = [h.get("command", "") for g in pre if isinstance(g, dict) for h in (g.get("hooks") or []) if isinstance(h, dict)]
    stop_cmds = [h.get("command", "") for h in stop if isinstance(h, dict)]
    has_pre = any(target in os.path.normcase(c).replace("\\", "/") for c in pre_cmds)
    has_stop = any(target in os.path.normcase(c).replace("\\", "/") for c in stop_cmds)
    return has_pre and has_stop


def registered_dirs(config):
    try:
        entries = json.loads(config.read_text(encoding="utf-8-sig")).get("entries") or []
    except (OSError, ValueError, AttributeError):
        return []
    return [real(entry["path"]) for entry in entries if isinstance(entry, dict) and entry.get("path")]


def fix_command(dirty):
    if os.name == "nt":
        script = str(REPO / "install.ps1")
        return 'powershell -ExecutionPolicy Bypass -File "%s" -Source "%s"%s' % (script, REPO, " -Stash" if dirty else "")
    return 'sh "%s" --source "%s"%s' % (REPO / "install.sh", REPO, " --stash" if dirty else "")


def main():
    if not CLONE.is_dir():
        print("SKIP install: no clone at %s" % CLONE)
        return 0

    findings, dirty = [], False
    clone_head = git(CLONE, "rev-parse", "HEAD")
    if clone_head is None:
        findings.append("%s is not a git repository" % CLONE)
    else:
        source_head = git(REPO, "rev-parse", "HEAD")
        # The post-commit hook syncs main only, so another branch is not expected to match.
        if source_head and git(REPO, "symbolic-ref", "--short", "-q", "HEAD") == "main" and source_head != clone_head:
            ahead = git(REPO, "rev-list", "--count", "%s..%s" % (clone_head, source_head))
            behind = "%s commits behind" % ahead if ahead else "on a different history from"
            findings.append("clone HEAD %s is %s the checkout HEAD %s" % (clone_head[:7], behind, source_head[:7]))
        porcelain = git(CLONE, "status", "--porcelain")
        lines = [l for l in (porcelain or "").splitlines() if l]
        if lines:
            dirty = True
            findings.append("clone working tree has %d uncommitted paths (%s)" % (len(lines), status_counts(lines)))

    skills = {}
    skills_dir = CLONE / "skills"
    if skills_dir.is_dir():
        skills = {d.name: d for d in sorted(skills_dir.iterdir()) if (d / "SKILL.md").is_file()}
    for root in skill_roots():
        if not root.is_dir():
            continue
        if (root / ".muse").is_dir():
            # Muse copies skills into its folder, so links are the wrong test; compare content.
            missing = [n for n in skills if not (root / n).is_dir()]
            stale = [n for n, d in skills.items() if n not in missing and folder_files(root / n) != folder_files(d)]
            if missing:
                findings.append("%s is managed by Muse and lacks %d skills: %s" % (root, len(missing), short_list(missing)))
            if stale:
                findings.append("%s has %d stale Muse copies (content differs from the clone): %s" % (root, len(stale), short_list(stale)))
            gone = muse_leftovers(root, skills_dir)
            if gone:
                findings.append("%s is managed by Muse and holds %d skills the clone no longer has: %s" % (root, len(gone), short_list(gone)))
            continue
        missing = [n for n in skills if not os.path.lexists(root / n)]
        stray = [n for n, d in skills.items() if n not in missing and real(root / n) != real(d)]
        if missing:
            findings.append("%s lacks %d skills: %s" % (root, len(missing), short_list(missing)))
        if stray:
            findings.append("%s has %d entries that do not resolve into the clone: %s" % (root, len(stray), short_list(stray)))
        gone = dangling_links(root, skills_dir)
        if gone:
            findings.append("%s links %d skills the clone no longer has: %s" % (root, len(gone), short_list(gone)))

    for root in (OMP_AGENT / "skills", HOME / ".pi" / "agent" / "skills"):
        twice = [e.name for e in root.iterdir() if real(e).startswith(real(skills_dir) + os.sep)] if root.is_dir() else []
        if twice:
            findings.append("%s links %d skills its harness already loads from elsewhere, which lists them twice: %s"
                            % (root, len(twice), short_list(twice)))

    if AGY_CONFIG.is_dir():
        if real(skills_dir) not in registered_dirs(AGY_CONFIG / "skills.json"):
            findings.append("%s does not register %s, so Antigravity loads no skill from the clone"
                            % (AGY_CONFIG / "skills.json", skills_dir))
        agy_adapter = CLONE / "antigravity" / "AGENTS.md"
        agy_agents = AGY_CONFIG / "AGENTS.md"
        if (CLONE / "SOUL.md").is_file() and agy_adapter.is_file():
            if not agy_agents.is_file():
                findings.append("%s is missing" % agy_agents)
            elif agy_agents.read_bytes() != agy_agents_text(CLONE / "SOUL.md", agy_adapter).encode("utf-8"):
                findings.append("%s differs from the clone's SOUL.md and antigravity/AGENTS.md" % agy_agents)
        agy_hook = CLONE / "scripts" / "antigravity_hooks.py"
        if agy_hook.is_file():
            if not agy_hooks_registered(AGY_CONFIG / "hooks.json", agy_hook):
                findings.append("%s does not register calvin-skills PreToolUse and Stop hooks pointing at %s"
                                % (AGY_CONFIG / "hooks.json", agy_hook))
            legacy = agy_legacy_rules(AGY_CONFIG / "rules", CLONE / "rules", HOME / ".agents" / "calvin-skills-agy-rules.txt")
            if legacy:
                findings.append("%s still links %d always-on calvin-skills rules now enforced by hooks.json: %s"
                                % (AGY_CONFIG / "rules", len(legacy), short_list(legacy)))

    soul = CLONE / "SOUL.md"
    if soul.is_file():
        wanted = soul.read_bytes()
        for installed in soul_links():
            if not installed.parent.is_dir():
                continue
            if not installed.is_file():
                findings.append("%s is missing" % installed)
            elif installed.read_bytes() != wanted:
                findings.append("%s differs from the clone's SOUL.md" % installed)

    rules_dir = CLONE / "rules"
    rules = sorted(rules_dir.glob("*.md")) if rules_dir.is_dir() else []
    for harness_dir, rule_list in RULE_TARGETS:
        if not harness_dir.is_dir():
            continue
        linked_rules = harness_dir / "rules"
        missing = [r.name for r in rules if not (linked_rules / r.name).is_file()]
        stale = [r.name for r in rules if r.name not in missing and (linked_rules / r.name).read_bytes() != r.read_bytes()]
        if missing:
            findings.append("%s lacks %d rules: %s" % (linked_rules, len(missing), short_list(missing)))
        if stale:
            findings.append("%s has %d rules that differ from the clone: %s" % (linked_rules, len(stale), short_list(stale)))
        gone = (set(dangling_links(linked_rules, rules_dir) + dropped_rules(rule_list, linked_rules, rules_dir))
                if linked_rules.is_dir() else [])
        if gone:
            findings.append("%s links %d rules the clone no longer has: %s" % (linked_rules, len(gone), short_list(gone)))

    prime_rules = PRIME_AGENT / "AGENTS.md"
    if PRIME_AGENT.is_dir() and soul.is_file():
        if not prime_rules.is_file():
            findings.append("%s is missing" % prime_rules)
        elif prime_rules.read_bytes() != prime_rules_text(soul, rules_dir).encode("utf-8"):
            findings.append("%s differs from the clone's SOUL.md and rules" % prime_rules)

    if findings:
        for finding in findings:
            print(finding)
        print("FAIL install: %d problems. Fix: %s" % (len(findings), fix_command(dirty)))
        return 1
    print("PASS install: clone at %s is clean and %d skills are linked into it" % (clone_head[:7], len(skills)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

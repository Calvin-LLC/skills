import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def run_hook(shell, command, event):
    started = time.perf_counter()
    result = subprocess.run([str(shell), "-c", command], input=json.dumps(event).encode("utf-8"),
                            capture_output=True)
    return result, (time.perf_counter() - started) * 1000


def native_event(case):
    if case["source"] == "text":
        return {"hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": case["snippet"]}
    tool = {"bash": "Bash", "write": "Write", "edit": "Edit"}[case["tool"]]
    if tool == "Bash":
        snippet = case["snippet"]
        if snippet.startswith("{"):
            snippet = json.loads(snippet)["command"]
        args = {"command": snippet}
    else:
        args = {"file_path": case["path"], "content" if tool == "Write" else "new_string": case["snippet"]}
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": args}


def check_case(shell, commands, event, expected):
    result, elapsed = run_hook(shell, commands[event["hook_event_name"]], event)
    if result.returncode != 0:
        raise ValueError("hook failed: " + result.stderr.decode("utf-8", "replace"))
    output = json.loads(result.stdout) if result.stdout.strip() else {}
    actual = output.get("decision") or output.get("hookSpecificOutput", {}).get("permissionDecision")
    if actual != expected:
        raise ValueError("expected %r, got %r for %s" % (expected, actual, event))
    return elapsed


def main():
    if os.name == "nt":
        git = shutil.which("git")
        candidates = [parent / "bin" / "bash.exe" for parent in Path(git).parents] if git else []
        candidates += [Path(p) for p in (shutil.which("bash"), shutil.which("sh"))
                       if p and "system32" not in p.lower()]
        shell = next((c for c in candidates if c.is_file()), None)
    else:
        shell = shutil.which("sh")
    if not shell or not Path(shell).is_file():
        print("FAIL claude_hooks: requires sh on POSIX or Git Bash on Windows")
        return 1
    with tempfile.TemporaryDirectory(prefix="claude-rule-check-") as temporary:
        base = Path(temporary)
        repo, root = base / "source with spaces", base / "Claude config with spaces"
        (repo / "scripts").mkdir(parents=True)
        (repo / "claude").mkdir()
        root.mkdir()
        for name in ("claude_hooks.py", "check_rules.py"):
            shutil.copyfile(REPO / "scripts" / name, repo / "scripts" / name)
        shutil.copytree(REPO / "rules", repo / "rules")
        shutil.copyfile(REPO / "claude" / "CLAUDE.md", repo / "claude" / "CLAUDE.md")
        shutil.copyfile(REPO / "SOUL.md", repo / "SOUL.md")
        existing = {"env": {"ANTHROPIC_MODEL": "preserve-user-provider"}, "enabledPlugins": {"existing": True},
                    "hooks": {"PreToolUse": [{"matcher": "Read", "hooks": [{"type": "command", "command": "user-pre"}]}],
                              "Stop": [{"hooks": [{"type": "command", "command": "user-stop"}]}]}}
        (root / "settings.json").write_text(json.dumps(existing), encoding="utf-8-sig")
        (root / "CLAUDE.md").write_text("Personal instructions.\n", encoding="utf-8")
        install = [sys.executable, str(repo / "scripts" / "claude_hooks.py"), "--install", str(root)]
        for _ in range(2):
            result = subprocess.run(install, capture_output=True)
            if result.returncode:
                raise ValueError(result.stderr.decode("utf-8", "replace"))
        installed = json.loads((root / "settings.json").read_text(encoding="utf-8"))
        if installed["env"] != existing["env"] or installed["enabledPlugins"] != existing["enabledPlugins"]:
            raise ValueError("install changed provider or plugin settings")
        commands = {}
        for event in ("PreToolUse", "Stop"):
            groups = installed["hooks"][event]
            if groups[:-1] != existing["hooks"][event] or len(groups[-1]["hooks"]) != 1:
                raise ValueError("install replaced an existing hook or registered duplicate hooks")
            commands[event] = groups[-1]["hooks"][0]["command"]
        memory = (root / "CLAUDE.md").read_text(encoding="utf-8")
        if not memory.startswith("Personal instructions.\n") or memory.count("@") != 1:
            raise ValueError("install replaced personal instructions or duplicated its import")
        cases = json.loads((REPO / "tests" / "fixtures" / "rules" / "cases.json").read_text(encoding="utf-8"))
        timings = []
        for name, samples in cases.items():
            for case in samples:
                event = native_event(case)
                expected = None
                if case["trigger"]:
                    expected = "block" if event["hook_event_name"] == "Stop" else "ask" if name in ("no-unapproved-push", "single-line-commit") else "deny"
                timings.append(check_case(shell, commands, event, expected))
        extra = [
            ({"hook_event_name": "PreToolUse", "tool_name": "PowerShell", "tool_input": {"command": "git push origin main"}}, "ask"),
            ({"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": "report_final.py", "content": ""}}, "deny"),
            ({"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": "a.py", "old_string": "# remove this", "new_string": "x = 1"}}, None),
            ({"hook_event_name": "PreToolUse", "tool_name": "MultiEdit", "tool_input": {"file_path": "a.ts", "edits": [{"new_string": "const x = 1;"}, {"new_string": "// narrating"}]}}, "deny"),
            ({"hook_event_name": "Stop", "stop_hook_active": True, "last_assistant_message": "Still \u2014 wrong."}, "block"),
            ({"hook_event_name": "Stop", "stop_hook_active": True, "last_assistant_message": "Corrected response."}, None),
        ]
        for event, expected in extra:
            timings.append(check_case(shell, commands, event, expected))
        result, elapsed = run_hook(shell, commands["Stop"], {"hook_event_name": "Stop", "transcript_path": "stale.jsonl"})
        if result.returncode != 2 or not result.stderr:
            raise ValueError("missing current response did not fail closed")
        timings.append(elapsed)
        print("PASS claude_hooks: %d rule cases, %d edge cases; provider, plugins and existing hooks preserved; max %.1f ms"
              % (sum(map(len, cases.values())), len(extra) + 1, max(timings)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("FAIL claude_hooks: " + str(error))
        sys.exit(1)

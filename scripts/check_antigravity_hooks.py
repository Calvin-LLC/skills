import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]


def run_hook(command, event):
    payload = event if isinstance(event, bytes) else json.dumps(event).encode("utf-8")
    started = time.perf_counter()
    if os.name == "nt":
        result = subprocess.run("cmd.exe /d /s /c " + command, input=payload, capture_output=True)
    else:
        result = subprocess.run(["sh", "-c", command], input=payload, capture_output=True)
    return result, (time.perf_counter() - started) * 1000


def check_failure(command, event, expected, error_name):
    result, elapsed = run_hook(command, event)
    output = json.loads(result.stdout) if result.returncode == 0 else None
    if output is None or output.get("decision") != expected:
        raise ValueError("internal error must exit 0 with decision %r, got exit %d, stdout %r for %r"
                         % (expected, result.returncode, result.stdout, event))
    if expected == "deny" and not ("calvin-skills" in output["reason"] and error_name in output["reason"]):
        raise ValueError("deny reason must name the hook and %s: %r" % (error_name, output["reason"]))
    if error_name.encode() not in result.stderr:
        raise ValueError("stderr must name %s: %r" % (error_name, result.stderr))
    return elapsed


def write_transcript(path, rows):
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def native_event(case, scratch, index):
    if case["source"] == "text":
        transcript = scratch / ("stop-%d.jsonl" % index)
        write_transcript(transcript, [
            {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "hi"},
            {"step_index": 1, "type": "PLANNER_RESPONSE", "source": "MODEL", "content": case["snippet"]},
        ])
        conv = "conv-main"
        root = "conv-root" if case.get("agent") == "subagent" else conv
        return {
            "hookEventName": "Stop",
            "conversationId": conv,
            "rootConversationId": root,
            "terminationReason": "NO_TOOL_CALL",
            "fullyIdle": True,
            "continuationActive": False,
            "executionNum": 0,
            "transcriptPath": str(transcript),
        }
    tool = {"bash": "run_command", "write": "write_file", "edit": "edit_file"}[case["tool"]]
    if tool == "run_command":
        snippet = case["snippet"]
        if snippet.startswith("{"):
            snippet = json.loads(snippet)["command"]
        args = {"CommandLine": snippet}
    elif tool == "write_file":
        args = {"Path": case["path"], "Content": case["snippet"]}
    else:
        args = {"Path": case["path"], "Target": "", "Replacement": case["snippet"]}
    return {
        "hookEventName": "PreToolUse",
        "conversationId": "conv-main",
        "rootConversationId": "conv-main",
        "toolCall": {"id": "call_%d" % index, "name": tool, "args": args},
    }


def check_case(commands, event, expected):
    result, elapsed = run_hook(commands[event["hookEventName"]], event)
    if result.returncode != 0:
        raise ValueError("hook failed (exit %d): %s" % (result.returncode, result.stderr.decode("utf-8", "replace")))
    output = json.loads(result.stdout)
    actual = output.get("decision")
    if actual != expected:
        raise ValueError("expected %r, got %r for %s (output=%s)" % (expected, actual, event, output))
    return elapsed


def main():
    with tempfile.TemporaryDirectory(prefix="agy-rule-check-") as temporary:
        base = Path(temporary)
        repo = base / "source with spaces"
        home = base / "home with spaces"
        root = home / ".gemini" / "config"
        scratch = base / "transcripts"
        (repo / "scripts").mkdir(parents=True)
        (repo / "antigravity").mkdir()
        (root / "rules").mkdir(parents=True)
        (home / ".agents").mkdir(parents=True)
        scratch.mkdir()
        for name in ("antigravity_hooks.py", "claude_hooks.py", "check_rules.py"):
            shutil.copyfile(REPO / "scripts" / name, repo / "scripts" / name)
        shutil.copytree(REPO / "rules", repo / "rules")
        shutil.copyfile(REPO / "antigravity" / "AGENTS.md", repo / "antigravity" / "AGENTS.md")
        shutil.copyfile(REPO / "SOUL.md", repo / "SOUL.md")

        existing_hooks = {
            "orca-status": {
                "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "echo {}"}]}],
                "Stop": [{"type": "command", "command": 'echo {"decision":""}'}],
            }
        }
        (root / "hooks.json").write_text(json.dumps(existing_hooks), encoding="utf-8-sig")
        (root / "rules" / "own.md").write_text("---\ntrigger: always_on\n---\nKeep me.\n", encoding="utf-8")
        os.link(repo / "rules" / "no-em-dash.md", root / "rules" / "no-em-dash.md")
        (root / "rules" / "dropped-legacy.md").write_text("old", encoding="utf-8")
        (home / ".agents" / "calvin-skills-agy-rules.txt").write_text("dropped-legacy.md\n", encoding="utf-8")
        os.link(repo / "SOUL.md", root / "AGENTS.md")
        soul_before = (repo / "SOUL.md").read_bytes()

        install = [sys.executable, str(repo / "scripts" / "antigravity_hooks.py"), "--install", str(root)]
        for _ in range(2):
            result = subprocess.run(install, capture_output=True)
            if result.returncode:
                raise ValueError(result.stderr.decode("utf-8", "replace"))

        installed = json.loads((root / "hooks.json").read_text(encoding="utf-8"))
        if installed.get("orca-status") != existing_hooks["orca-status"]:
            raise ValueError("install changed existing orca-status hook")
        calvin = installed.get("calvin-skills") or {}
        if len(calvin.get("PreToolUse") or []) != 1 or len(calvin.get("Stop") or []) != 1:
            raise ValueError("install did not register single PreToolUse and Stop handlers")
        commands = {
            "PreToolUse": calvin["PreToolUse"][0]["hooks"][0]["command"],
            "Stop": calvin["Stop"][0]["command"],
        }
        if (root / "rules" / "no-em-dash.md").exists() or (root / "rules" / "dropped-legacy.md").exists():
            raise ValueError("install left legacy calvin-skills rules behind")
        if not (root / "rules" / "own.md").is_file():
            raise ValueError("install removed a user-owned rule")
        if (repo / "SOUL.md").read_bytes() != soul_before:
            raise ValueError("writing AGENTS.md modified linked SOUL.md in the repo")
        agents_md = (root / "AGENTS.md").read_text(encoding="utf-8")
        if "Antigravity tool and path mapping" not in agents_md or "Keep going until the list is done" not in agents_md:
            raise ValueError("AGENTS.md missing SOUL.md or Antigravity adapter text")

        cases = json.loads((REPO / "tests" / "fixtures" / "rules" / "cases.json").read_text(encoding="utf-8"))
        timings = []
        idx = 0
        for samples in cases.values():
            for case in samples:
                idx += 1
                event = native_event(case, scratch, idx)
                if event["hookEventName"] == "Stop":
                    expected = "continue" if case["trigger"] else ""
                else:
                    expected = "deny" if case["trigger"] else "allow"
                timings.append(check_case(commands, event, expected))

        old_turn_dash = scratch / "old-turn.jsonl"
        write_transcript(old_turn_dash, [
            {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "turn 1"},
            {"step_index": 1, "type": "PLANNER_RESPONSE", "source": "MODEL", "content": "Old \u2014 dash."},
            {"step_index": 2, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "turn 2"},
            {"step_index": 3, "type": "PLANNER_RESPONSE", "source": "MODEL", "content": "Clean reply."},
        ])
        still_bad = scratch / "still-bad.jsonl"
        write_transcript(still_bad, [
            {"step_index": 0, "type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "hi"},
            {"step_index": 1, "type": "PLANNER_RESPONSE", "source": "MODEL", "content": "Still \u2014 wrong."},
        ])
        extra = [
            ({"hookEventName": "PreToolUse", "conversationId": "c1", "rootConversationId": "c1",
              "toolCall": {"name": "edit_file", "args": {"Path": "a.ts", "Edits": [{"Target": "a", "Replacement": "const x = 1;"}, {"Target": "b", "Replacement": "// narrating"}]}}}, "deny"),
            ({"hookEventName": "PreToolUse", "conversationId": "c1", "rootConversationId": "c1",
              "toolCall": {"name": "edit_file", "args": {"Path": "a.py", "Target": "# remove", "Replacement": "x = 1"}}}, "allow"),
            ({"hookEventName": "PreToolUse", "conversationId": "c1", "rootConversationId": "c1",
              "toolCall": {"name": "read_file", "args": {"Path": "a.py"}}}, "allow"),
            ({"hookEventName": "Stop", "conversationId": "c1", "rootConversationId": "c1",
              "terminationReason": "NO_TOOL_CALL", "executionNum": 0, "transcriptPath": str(old_turn_dash)}, ""),
            ({"hookEventName": "Stop", "conversationId": "sub1", "rootConversationId": "c1",
              "terminationReason": "NO_TOOL_CALL", "executionNum": 0, "transcriptPath": str(still_bad)}, ""),
            ({"hookEventName": "Stop", "conversationId": "c1", "rootConversationId": "c1",
              "terminationReason": "USER_CANCELED", "executionNum": 0, "transcriptPath": str(still_bad)}, ""),
            ({"hookEventName": "Stop", "conversationId": "c1", "rootConversationId": "c1",
              "terminationReason": "NO_TOOL_CALL", "fullyIdle": False, "executionNum": 0, "transcriptPath": str(still_bad)}, ""),
            ({"hookEventName": "Stop", "conversationId": "c1", "rootConversationId": "c1",
              "terminationReason": "NO_TOOL_CALL", "executionNum": 3, "transcriptPath": str(still_bad)}, ""),
            ({"hookEventName": "Stop", "conversationId": "c1", "rootConversationId": "c1",
              "terminationReason": "NO_TOOL_CALL", "executionNum": 1, "transcriptPath": str(still_bad)}, "continue"),
        ]
        for event, expected in extra:
            timings.append(check_case(commands, event, expected))

        harmless = {"hookEventName": "PreToolUse", "toolCall": {"name": "run_command", "args": {"CommandLine": "ls"}}}
        stop = {"hookEventName": "Stop", "terminationReason": "NO_TOOL_CALL", "executionNum": 0,
                "transcriptPath": str(still_bad)}
        failures = [
            ("PreToolUse", b'{"hookEventName": "PreToolUse", ', "deny", "JSONDecodeError"),
            ("PreToolUse", b"", "deny", "JSONDecodeError"),
            ("PreToolUse", b"[]", "deny", "ValueError"),
            ("PreToolUse", {"hookEventName": "Unknown"}, "deny", "ValueError"),
            ("PreToolUse", {"hookEventName": "PreToolUse"}, "deny", "ValueError"),
            ("Stop", dict(stop, executionNum="many"), "", "ValueError"),
        ]
        for name, event, expected, error_name in failures:
            timings.append(check_failure(commands[name], event, expected, error_name))

        unreadable = repo / "rules" / "unreadable.md"
        unreadable.mkdir()
        read_error = "PermissionError" if os.name == "nt" else "IsADirectoryError"
        timings.append(check_failure(commands["PreToolUse"], harmless, "deny", read_error))
        timings.append(check_failure(commands["Stop"], stop, "", read_error))
        unreadable.rmdir()

        module = repo / "scripts" / "claude_hooks.py"
        module.rename(module.with_suffix(".gone"))
        timings.append(check_failure(commands["PreToolUse"], harmless, "deny", "ModuleNotFoundError"))
        module.with_suffix(".gone").rename(module)
        timings.append(check_case(commands, harmless, "allow"))

        missing = subprocess.run(install[:-1] + [str(base / "missing")], capture_output=True)
        if missing.returncode == 0 or not missing.stderr:
            raise ValueError("--install into a missing folder must exit non-zero with an error")
        if (repo / "scripts" / "__pycache__").exists():
            raise ValueError("hook execution left __pycache__ inside repo")

        print("PASS antigravity_hooks: %d rule cases, %d edge cases; existing hooks and user rules preserved; max %.1f ms"
              % (sum(map(len, cases.values())), len(timings) - sum(map(len, cases.values())), max(timings)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("FAIL antigravity_hooks: " + str(error))
        sys.exit(1)

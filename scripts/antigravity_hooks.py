import argparse
import json
import os
import shlex
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parents[1]
HOOK_NAME = "calvin-skills"
TOOLS = "run_command|write_file|edit_file"
MAX_STOP_CONTINUATIONS = 3
AGY_MAX_RULE_BYTES = 24000


def lf_text(path):
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")


def agents_text(repo):
    soul = lf_text(repo / "SOUL.md").strip("\n")
    adapter = lf_text(repo / "antigravity" / "AGENTS.md").strip("\n")
    text = soul + "\n\n" + adapter + "\n"
    if len(text.encode("utf-8")) > AGY_MAX_RULE_BYTES:
        raise ValueError("Antigravity AGENTS.md exceeds %d bytes" % AGY_MAX_RULE_BYTES)
    return text


def agent_kind(event):
    root_id = event.get("rootConversationId") or ""
    conv_id = event.get("conversationId") or ""
    return "subagent" if root_id and conv_id and root_id != conv_id else "main"


def last_assistant_text(transcript_path):
    if not transcript_path:
        return ""
    path = Path(transcript_path)
    if not path.is_file():
        return ""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in reversed(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        kind = row.get("type")
        if kind == "USER_INPUT":
            return ""
        if kind == "PLANNER_RESPONSE":
            content = row.get("content")
            if isinstance(content, str) and content.strip():
                return content
            if row.get("tool_calls"):
                return ""
    return ""


def is_stop(event):
    return isinstance(event, dict) and event.get("hookEventName") == "Stop"


def event_text(event):
    if not isinstance(event, dict):
        raise ValueError("Hook input must be a JSON object")
    agent = agent_kind(event)
    if is_stop(event):
        reason = event.get("terminationReason") or ""
        if reason and reason != "NO_TOOL_CALL":
            return None
        if event.get("fullyIdle") is False:
            return None
        if int(event.get("executionNum") or 0) >= MAX_STOP_CONTINUATIONS:
            return None
        text = event.get("lastAssistantMessage")
        if not isinstance(text, str):
            text = last_assistant_text(event.get("transcriptPath"))
        if not text.strip():
            return None
        return "text", "", "", text, agent
    if event.get("hookEventName") != "PreToolUse":
        raise ValueError("Unsupported Antigravity hook event: " + str(event.get("hookEventName")))
    call = event.get("toolCall")
    if not isinstance(call, dict):
        raise ValueError("PreToolUse input must include toolCall")
    name = call.get("name") or ""
    args = call.get("args") or {}
    if not isinstance(args, dict):
        raise ValueError("PreToolUse toolCall.args must be an object")
    if name == "run_command":
        return "tool", "bash", "", str(args.get("CommandLine") or ""), agent
    if name == "write_file":
        path = str(args.get("Path") or "")
        return "tool", "write", path, "\n".join([path, str(args.get("Content") or "")]), agent
    if name == "edit_file":
        path = str(args.get("Path") or "")
        edits = args.get("Edits")
        if isinstance(edits, list) and edits:
            additions = [str(item.get("Replacement") or "") for item in edits if isinstance(item, dict)]
        else:
            additions = [str(args.get("Replacement") or "")]
        return "tool", "edit", path, "\n".join([path] + additions), agent
    return None


def evaluate(event):
    from check_rules import as_list, split_rule
    from claude_hooks import Condition, matches_scope, path_matches

    passed = {"decision": ""} if is_stop(event) else {"decision": "allow"}
    extracted = event_text(event)
    if extracted is None:
        return passed
    source, tool, path, text, agent = extracted
    hits = []
    rules = sorted((REPO / "rules").glob("*.md"))
    if not rules:
        raise ValueError("No shared rules found")
    for rule in rules:
        fields, body = split_rule(rule.read_text(encoding="utf-8"))
        if fields.get("astCondition"):
            raise ValueError("Antigravity hooks do not implement astCondition: " + rule.name)
        conditions = [Condition(pattern) for pattern in as_list(fields.get("condition"))]
        if not conditions or not body:
            raise ValueError("Rule needs conditions and a body: " + rule.name)
        agents = as_list(fields.get("agents"))
        globs = as_list(fields.get("globs"))
        if agents and agent not in agents:
            continue
        if globs and not any(path_matches(path, glob) for glob in globs):
            continue
        if matches_scope(fields.get("scope"), source, tool, path) and any(pattern.search(text) for pattern in conditions):
            hits.append((rule.stem, body))
    if not hits:
        return passed
    reason = "\n\n".join("[%s] %s" % hit for hit in hits)
    return {"decision": "continue" if is_stop(event) else "deny", "reason": reason}


def respond(stream):
    event = None
    try:
        event = json.load(stream)
        return evaluate(event)
    except Exception as error:
        detail = " ".join(("%s: %s" % (type(error).__name__, error)).split())[:300]
        reason = "The %s hook (scripts/antigravity_hooks.py) failed: %s" % (HOOK_NAME, detail)
        print(reason, file=sys.stderr)
        return {"decision": ""} if is_stop(event) else {"decision": "deny", "reason": reason}


def script_path(repo):
    return (repo / "scripts" / "antigravity_hooks.py").resolve()


def hook_command(repo):
    script = script_path(repo)
    if os.name == "nt":
        return 'call "%s" "%s"' % (str(Path(sys.executable)), str(script))
    return shlex.join([Path(sys.executable).as_posix(), script.as_posix()])


def remove_legacy_rule_links(root, repo):
    rules_folder = root / "rules"
    repo_rules = (repo / "rules").resolve()
    repo_rule_files = list(repo_rules.glob("*.md")) if repo_rules.is_dir() else []
    repo_prefix = os.path.normcase(str(repo_rules)) + os.sep
    legacy_list = root.parent.parent / ".agents" / "calvin-skills-agy-rules.txt"
    listed = set()
    if legacy_list.is_file():
        listed = {line.strip() for line in legacy_list.read_text(encoding="utf-8").splitlines() if line.strip()}
    if rules_folder.is_dir():
        for entry in list(rules_folder.iterdir()):
            remove = False
            try:
                target = os.readlink(entry)
                full = os.path.normcase(str(target).replace("\\\\?\\", ""))
                if full.startswith(repo_prefix):
                    remove = True
            except OSError:
                pass
            if not remove and entry.name in listed:
                remove = True
            if not remove and entry.is_file():
                for src in repo_rule_files:
                    try:
                        if os.path.samefile(entry, src):
                            remove = True
                            break
                    except OSError:
                        pass
            if remove:
                entry.unlink(missing_ok=True)
    legacy_list.unlink(missing_ok=True)


def install(root):
    from claude_hooks import write_atomic

    root = root.resolve()
    if not root.is_dir():
        raise ValueError("Antigravity config directory is not installed: " + str(root))
    hooks_path = root / "hooks.json"
    if hooks_path.exists():
        raw = hooks_path.read_text(encoding="utf-8-sig").strip()
        hooks = json.loads(raw) if raw else {}
        if not isinstance(hooks, dict):
            raise ValueError("Antigravity hooks.json does not hold a JSON object: " + str(hooks_path))
    else:
        hooks = {}
    command = hook_command(REPO)
    hooks[HOOK_NAME] = {
        "PreToolUse": [
            {
                "matcher": TOOLS,
                "hooks": [{"type": "command", "command": command}],
            }
        ],
        "Stop": [{"type": "command", "command": command}],
    }
    write_atomic(hooks_path, json.dumps(hooks, ensure_ascii=False, indent=2) + "\n")
    remove_legacy_rule_links(root, REPO)
    write_atomic(root / "AGENTS.md", agents_text(REPO))
    print("Installed shared Antigravity PreToolUse and Stop hooks and AGENTS.md; existing hooks preserved")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", type=Path)
    args = parser.parse_args()
    if args.install is not None:
        install(args.install)
    else:
        print(json.dumps(respond(sys.stdin.buffer)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("Shared Antigravity rules failed: " + str(error), file=sys.stderr)
        sys.exit(2)

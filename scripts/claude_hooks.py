import argparse
import fnmatch
import json
import os
import re
import shlex
import stat
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_rules import as_list, split_rule

REPO = Path(__file__).resolve().parents[1]
TOOLS = "Bash|PowerShell|Write|Edit|MultiEdit"


def path_matches(path, pattern):
    braces = re.search(r"\{([^{}]+)\}", pattern)
    if braces:
        return any(path_matches(path, pattern[:braces.start()] + part + pattern[braces.end():])
                   for part in braces[1].split(","))
    path = path.replace("\\", "/")
    if "/" not in pattern:
        path = path.rsplit("/", 1)[-1]
    return fnmatch.fnmatchcase(path, pattern)


def matches_scope(raw, source, tool, path):
    for value in as_list(raw):
        for scope in re.split(r",\s*(?=text\b|tool:)", value):
            if scope == "text":
                if source == "text":
                    return True
                continue
            match = re.fullmatch(r"tool:([a-z_]+)(?:\(([^)]*)\))?", scope)
            if not match:
                raise ValueError("Unsupported Claude rule scope: " + scope)
            if source == "tool" and tool == match[1] and (match[2] is None or path_matches(path, match[2])):
                return True
    return False


def event_text(event):
    if event["hook_event_name"] == "Stop":
        text = event.get("last_assistant_message")
        if not isinstance(text, str):
            raise ValueError("Stop input must include last_assistant_message; a transcript can lag the current reply")
        return "text", "", "", text, "main"
    if event["hook_event_name"] != "PreToolUse":
        raise ValueError("Unsupported hook event")
    name, args = event["tool_name"], event["tool_input"]
    if name in ("Bash", "PowerShell"):
        return "tool", "bash", "", args["command"], event.get("agent_type", "main")
    if name not in ("Write", "Edit", "MultiEdit"):
        raise ValueError("Unsupported tool: " + name)
    path = args["file_path"]
    if name == "Write":
        additions = [args["content"]]
    elif name == "Edit":
        additions = [args["new_string"]]
    else:
        additions = [edit["new_string"] for edit in args["edits"]]
    return "tool", "write" if name == "Write" else "edit", path, "\n".join([path] + additions), event.get("agent_type", "main")


class Condition:
    def __init__(self, pattern):
        self.behind = None
        try:
            self.pattern = re.compile(pattern)
        except re.error:
            end = lookbehind_end(pattern)
            if end is None:
                raise
            self.behind = re.compile(pattern[4:end])
            self.pattern = re.compile(pattern[end + 1:])

    def search(self, text):
        if self.behind is None:
            return self.pattern.search(text) is not None
        pos = 0
        while (match := self.pattern.search(text, pos)) is not None:
            start = match.start()
            if not any(self.behind.fullmatch(text, i, start) for i in range(start + 1)):
                return True
            pos = start + 1
        return False


def lookbehind_end(pattern):
    if not pattern.startswith("(?<!"):
        return None
    depth = 1
    in_class = False
    i = 4
    while i < len(pattern):
        char = pattern[i]
        if char == "\\":
            i += 2
            continue
        if in_class:
            in_class = char != "]"
        elif char == "[":
            in_class = True
            if pattern[i + 1:i + 2] == "^":
                i += 1
            if pattern[i + 1:i + 2] == "]":
                i += 1
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def evaluate(event):
    source, tool, path, text, agent = event_text(event)
    hits = []
    rules = sorted((REPO / "rules").glob("*.md"))
    if not rules:
        raise ValueError("No shared rules found")
    for rule in rules:
        fields, body = split_rule(rule.read_text(encoding="utf-8"))
        if fields.get("astCondition"):
            raise ValueError("Claude hooks do not implement astCondition: " + rule.name)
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
        return None
    reason = "\n\n".join("[%s] %s" % hit for hit in hits)
    if source == "text":
        return {"decision": "block", "reason": reason}
    decision = "ask" if all(name in ("no-unapproved-push", "single-line-commit") for name, _ in hits) else "deny"
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                   "permissionDecisionReason": reason}}


def script_path(repo):
    return (repo / "scripts" / "claude_hooks.py").resolve().as_posix()


def is_managed(hook, repo):
    return hook.get("type") == "command" and script_path(repo) in hook.get("command", "")


def memory_import(root, repo):
    relative = Path(os.path.relpath(repo / "claude" / "CLAUDE.md", root)).as_posix()
    return "@" + relative.replace(" ", "\\ ")


def write_atomic(path, text):
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".calvin-skills-", delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(text.encode("utf-8"))
    try:
        temporary.chmod(mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def install(root):
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("Claude config directory is not installed: " + str(root))
    settings_path = root / "settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8-sig")) if settings_path.exists() else {}
    hooks = settings.setdefault("hooks", {})
    arguments = [Path(sys.executable).as_posix(), script_path(REPO)]
    command = " ".join('"%s"' % value for value in arguments) if os.name == "nt" else shlex.join(arguments)
    for event in ("PreToolUse", "Stop"):
        groups = []
        for group in hooks.get(event, []):
            handlers = [hook for hook in group["hooks"] if not is_managed(hook, REPO)]
            if handlers:
                groups.append(dict(group, hooks=handlers))
        group = {"hooks": [{"type": "command", "command": command}]}
        if event == "PreToolUse":
            group["matcher"] = TOOLS
        groups.append(group)
        hooks[event] = groups
    write_atomic(settings_path, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    memory = root / "CLAUDE.md"
    text = memory.read_text(encoding="utf-8-sig") if memory.exists() else ""
    line = memory_import(root, REPO)
    if line not in [value.strip() for value in text.splitlines()]:
        write_atomic(memory, text.rstrip() + "\n\n" + line + "\n")
    print("Installed shared Claude PreToolUse and Stop hooks; existing settings and hooks preserved")




def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", type=Path)
    args = parser.parse_args()
    if args.install is not None:
        install(args.install)
    else:
        decision = evaluate(json.load(sys.stdin.buffer))
        if decision is not None:
            print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("Shared Claude rules failed: " + str(error), file=sys.stderr)
        sys.exit(2)

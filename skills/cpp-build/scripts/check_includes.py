import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SOURCE_EXTS = {
    ".h",
    ".hpp",
    ".hh",
    ".hxx",
    ".inl",
    ".ixx",
    ".cppm",
    ".c",
    ".cc",
    ".cpp",
    ".cxx",
}

DEFAULT_SKIP_DIRS = {
    ".git",
    "build",
    "out",
    "cmake-build-debug",
    "cmake-build-release",
    "vcpkg_installed",
    "node_modules",
    ".vs",
    "x64",
    "Debug",
    "Release",
}

INCLUDE_RE = re.compile(r'^\s*#\s*include\s*([<"])([^>"]+)[>"]')

EXAMPLE_CONFIG = {
    "ban_parent_escape": True,
    "layers": {
        "core": ["src/core"],
        "domain": ["src/domain"],
        "app": ["src/app"],
        "platform": ["src/platform"],
    },
    "forbidden": [
        ["core", "app"],
        ["core", "platform"],
        ["domain", "app"],
        ["domain", "platform"],
    ],
    "quarantined_headers": [
        {
            "headers": [
                "windows.h",
                "winsock2.h",
                "winbase.h",
                "ntddk.h",
                "d3d11.h",
            ],
            "allowed_dirs": ["src/platform"],
        }
    ],
    "exclude_dirs": sorted(DEFAULT_SKIP_DIRS),
}


def norm_posix(path_str: str) -> str:
    return path_str.replace("\\", "/").strip("/")


def strip_comments_and_strings(text: str) -> str:
    out: List[str] = []
    i = 0
    n = len(text)
    state = "code"
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line_comment"
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block_comment"
                i += 2
                continue
            if ch == '"':
                if re.match(r'^\s*#\s*include\s*$', "".join(out[-20:]).split("\n")[-1]):
                    end = text.find('"', i + 1)
                    nl = text.find("\n", i + 1)
                    if end != -1 and (nl == -1 or end < nl):
                        out.append(text[i : end + 1])
                        i = end + 1
                        continue
                    out.append(ch)
                    i += 1
                    continue
                state = "string"
                out.append(" ")
                i += 1
                continue
            if ch == "'":
                state = "char"
                out.append(" ")
                i += 1
                continue
            out.append(ch)
            i += 1
        elif state == "line_comment":
            if ch == "\n":
                state = "code"
                out.append("\n")
            i += 1
        elif state == "block_comment":
            if ch == "*" and nxt == "/":
                state = "code"
                i += 2
                continue
            if ch == "\n":
                out.append("\n")
            i += 1
        elif state == "string":
            if ch == "\\" and i + 1 < n:
                if nxt == "\n":
                    out.append("\n")
                i += 2
                continue
            if ch == '"':
                state = "code"
            elif ch == "\n":
                state = "code"
                out.append("\n")
            i += 1
        elif state == "char":
            if ch == "\\" and i + 1 < n:
                if nxt == "\n":
                    out.append("\n")
                i += 2
                continue
            if ch == "'":
                state = "code"
            elif ch == "\n":
                state = "code"
                out.append("\n")
            i += 1
    return "".join(out)


def find_layer_and_prefix(
    rel_path: str, layers: Dict[str, List[str]]
) -> Tuple[Optional[str], Optional[str]]:
    rel_norm = norm_posix(rel_path).lower()
    best_layer: Optional[str] = None
    best_prefix: Optional[str] = None
    best_len = -1
    for layer_name, prefixes in layers.items():
        for prefix in prefixes:
            p = norm_posix(prefix).lower()
            if not p:
                continue
            if rel_norm == p or rel_norm.startswith(p + "/"):
                if len(p) > best_len:
                    best_len = len(p)
                    best_layer = layer_name
                    best_prefix = norm_posix(prefix)
    return best_layer, best_prefix


def is_in_allowed_dirs(rel_path: str, allowed_dirs: List[str]) -> bool:
    rel_norm = norm_posix(rel_path).lower()
    for d in allowed_dirs:
        p = norm_posix(d).lower()
        if not p:
            continue
        if rel_norm == p or rel_norm.startswith(p + "/"):
            return True
    return False


def header_matches(include_path: str, target_header: str) -> bool:
    inc_norm = norm_posix(include_path).lower()
    tgt_norm = norm_posix(target_header).lower()
    return inc_norm == tgt_norm or inc_norm.endswith("/" + tgt_norm)


def is_layer_violation(
    src_layer: Optional[str],
    dst_layer: Optional[str],
    forbidden: List[List[str]],
    allowed: Optional[Dict[str, List[str]]],
) -> bool:
    if not src_layer or not dst_layer or src_layer == dst_layer:
        return False
    for pair in forbidden:
        if len(pair) == 2 and pair[0] == src_layer and pair[1] == dst_layer:
            return True
    if allowed is not None and src_layer in allowed:
        return dst_layer not in allowed[src_layer]
    return False


def iter_source_files(root: Path, exclude_dirs: Set[str]) -> List[Path]:
    files: List[Path] = []
    exclude_lower = {d.lower() for d in exclude_dirs}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d.lower() not in exclude_lower
        )
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.suffix.lower() in SOURCE_EXTS:
                files.append(p)
    return files


def to_rel_if_under_root(path_str: str, root: Path) -> Optional[str]:
    try:
        resolved = Path(path_str).resolve()
        root_resolved = root.resolve()
        return norm_posix(str(resolved.relative_to(root_resolved)))
    except ValueError:
        return None
    except OSError:
        return None


def scan_static(root: Path, config: dict) -> Tuple[int, List[dict]]:
    ban_parent_escape = bool(config.get("ban_parent_escape", True))
    layers: Dict[str, List[str]] = config.get("layers", {})
    forbidden: List[List[str]] = config.get("forbidden", [])
    allowed: Optional[Dict[str, List[str]]] = config.get("allowed")
    quarantined: List[dict] = config.get("quarantined_headers", [])
    exclude_dirs = set(config.get("exclude_dirs", sorted(DEFAULT_SKIP_DIRS)))

    violations: List[dict] = []
    files = iter_source_files(root, exclude_dirs)

    for file_path in files:
        rel_src = norm_posix(str(file_path.relative_to(root)))
        src_layer, src_prefix = find_layer_and_prefix(rel_src, layers)
        subsystem_dir = src_prefix
        if subsystem_dir is None:
            parts = rel_src.split("/")
            subsystem_dir = parts[0] if len(parts) > 1 else ""

        try:
            raw = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        cleaned = strip_comments_and_strings(raw)
        for line_no, line in enumerate(cleaned.splitlines(), start=1):
            m = INCLUDE_RE.match(line)
            if not m:
                continue
            inc_raw = m.group(2).strip()
            inc_norm = norm_posix(inc_raw)

            for rule in quarantined:
                headers = rule.get("headers", [])
                allowed_dirs = rule.get("allowed_dirs", [])
                if is_in_allowed_dirs(rel_src, allowed_dirs):
                    continue
                for h in headers:
                    if header_matches(inc_norm, h):
                        violations.append(
                            {
                                "mode": "static",
                                "rule": "quarantined_header",
                                "file": rel_src,
                                "line": line_no,
                                "include": inc_raw,
                                "detail": f"quarantined header '{h}' included outside allowed_dirs",
                            }
                        )
                        break

            candidate = (file_path.parent / inc_raw).resolve()
            rel_dst = to_rel_if_under_root(str(candidate), root)
            if rel_dst is None:
                alt = (root / inc_raw).resolve()
                rel_dst = to_rel_if_under_root(str(alt), root)

            if ban_parent_escape and ".." in inc_norm.split("/"):
                if subsystem_dir:
                    sub_path = (root / subsystem_dir).resolve()
                    try:
                        candidate.relative_to(sub_path)
                    except ValueError:
                        violations.append(
                            {
                                "mode": "static",
                                "rule": "parent_escape",
                                "file": rel_src,
                                "line": line_no,
                                "include": inc_raw,
                                "detail": f"relative include escapes subsystem '{subsystem_dir}'",
                            }
                        )
                else:
                    violations.append(
                        {
                            "mode": "static",
                            "rule": "parent_escape",
                            "file": rel_src,
                            "line": line_no,
                            "include": inc_raw,
                            "detail": "relative include uses '..' from root",
                        }
                    )

            if rel_dst is not None:
                dst_layer, _ = find_layer_and_prefix(rel_dst, layers)
                if is_layer_violation(src_layer, dst_layer, forbidden, allowed):
                    violations.append(
                        {
                            "mode": "static",
                            "rule": "forbidden_layer",
                            "file": rel_src,
                            "line": line_no,
                            "include": inc_raw,
                            "detail": f"layer '{src_layer}' must not include layer '{dst_layer}' ({rel_dst})",
                        }
                    )

    return len(files), violations


def scan_deps_dir(
    root: Path, deps_dir: Path, config: dict
) -> Tuple[int, List[dict]]:
    layers: Dict[str, List[str]] = config.get("layers", {})
    forbidden: List[List[str]] = config.get("forbidden", [])
    allowed: Optional[Dict[str, List[str]]] = config.get("allowed")
    quarantined: List[dict] = config.get("quarantined_headers", [])

    violations: List[dict] = []
    json_files = sorted(deps_dir.rglob("*.json"))
    seen: Set[Tuple[str, str, str]] = set()
    scanned = 0

    for jf in json_files:
        try:
            payload = json.loads(jf.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        data = payload.get("Data")
        if not isinstance(data, dict):
            continue
        src_str = data.get("Source")
        includes = data.get("Includes")
        if not isinstance(src_str, str) or not isinstance(includes, list):
            continue
        scanned += 1
        rel_src = to_rel_if_under_root(src_str, root) or norm_posix(src_str)
        src_layer, _ = find_layer_and_prefix(rel_src, layers)

        for inc in includes:
            if not isinstance(inc, str):
                continue
            inc_norm = norm_posix(inc)
            for rule in quarantined:
                headers = rule.get("headers", [])
                allowed_dirs = rule.get("allowed_dirs", [])
                if is_in_allowed_dirs(rel_src, allowed_dirs):
                    continue
                for h in headers:
                    if header_matches(inc_norm, h):
                        key = ("quarantined_header", rel_src, h.lower())
                        if key not in seen:
                            seen.add(key)
                            violations.append(
                                {
                                    "mode": "deps",
                                    "rule": "quarantined_header",
                                    "file": rel_src,
                                    "line": 0,
                                    "include": inc,
                                    "detail": f"transitive quarantined header '{h}' included outside allowed_dirs",
                                }
                            )
                        break

            rel_dst = to_rel_if_under_root(inc, root)
            if rel_dst is not None:
                dst_layer, _ = find_layer_and_prefix(rel_dst, layers)
                if is_layer_violation(src_layer, dst_layer, forbidden, allowed):
                    key = ("forbidden_layer", rel_src, rel_dst.lower())
                    if key not in seen:
                        seen.add(key)
                        violations.append(
                            {
                                "mode": "deps",
                                "rule": "forbidden_layer",
                                "file": rel_src,
                                "line": 0,
                                "include": inc,
                                "detail": f"transitive include from layer '{src_layer}' reaches layer '{dst_layer}' ({rel_dst})",
                            }
                        )

    return scanned, violations


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check C/C++ #include and MSVC /sourceDependencies boundaries."
    )
    parser.add_argument("--root", default=".", help="Repository root directory")
    parser.add_argument(
        "--config",
        default=None,
        help="Path to JSON boundary config (default: <root>/cpp-boundaries.json)",
    )
    parser.add_argument(
        "--deps-dir",
        default=None,
        help="Directory containing MSVC /sourceDependencies JSON files",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument(
        "--init-example",
        action="store_true",
        help="Print starter cpp-boundaries.json to stdout",
    )
    args = parser.parse_args()

    if args.init_example:
        print(json.dumps(EXAMPLE_CONFIG, indent=2))
        return 0

    root = Path(args.root).resolve()
    if not root.is_dir():
        msg = f"ERROR cpp-build: root directory not found: {root}"
        print(json.dumps({"status": "ERROR", "message": msg}) if args.json else msg)
        return 2

    config_path = Path(args.config).resolve() if args.config else root / "cpp-boundaries.json"
    if not config_path.is_file():
        msg = f"ERROR cpp-build: config file not found: {config_path}"
        print(json.dumps({"status": "ERROR", "message": msg}) if args.json else msg)
        return 2

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        msg = f"ERROR cpp-build: failed to read config {config_path}: {exc}"
        print(json.dumps({"status": "ERROR", "message": msg}) if args.json else msg)
        return 2

    if not isinstance(config, dict):
        msg = f"ERROR cpp-build: config must be a JSON object: {config_path}"
        print(json.dumps({"status": "ERROR", "message": msg}) if args.json else msg)
        return 2

    static_files, violations = scan_static(root, config)
    deps_files = 0
    if args.deps_dir:
        deps_path = Path(args.deps_dir).resolve()
        if not deps_path.is_dir():
            msg = f"ERROR cpp-build: deps directory not found: {deps_path}"
            print(json.dumps({"status": "ERROR", "message": msg}) if args.json else msg)
            return 2
        deps_files, deps_violations = scan_deps_dir(root, deps_path, config)
        violations.extend(deps_violations)

    if args.json:
        print(
            json.dumps(
                {
                    "status": "FAIL" if violations else "PASS",
                    "static_files": static_files,
                    "deps_files": deps_files,
                    "violations": violations,
                },
                indent=2,
            )
        )
        return 1 if violations else 0

    for v in violations:
        loc = f"{v['file']}:{v['line']}" if v["line"] > 0 else v["file"]
        print(f"{loc} [{v['mode']}:{v['rule']}] {v['detail']} (#include {v['include']})")

    if violations:
        print(
            f"FAIL cpp-build: {len(violations)} violation(s) across "
            f"{static_files} source file(s), {deps_files} deps file(s)"
        )
        return 1

    print(
        f"PASS cpp-build: 0 violations across "
        f"{static_files} source file(s), {deps_files} deps file(s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

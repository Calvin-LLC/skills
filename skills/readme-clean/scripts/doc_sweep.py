#!/usr/bin/env python3
"""Mechanical doc checks after a rewrite: writing tells, long sentences, broken tables, repeated words, dead backtick paths.

usage: doc_sweep.py [--root REPO] FILE.md [FILE.md ...]
exit 1 when anything is flagged. Fenced code is skipped. It cannot judge clarity, so read the prose too.
"""

import argparse
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "references", ".venv", "__pycache__", "backups", "data"}
EXTS = "py|js|mjs|sh|sql|html|css|md|json|conf|yml|yaml|toml|lock|txt"
BANNED = re.compile(
    r"\b(serves as|stands as|boasts|robust|leverage|seamless|delve|streamline|utiliz\w+|facilitat\w+"
    r"|simply|easily|quickly|crucial|pivotal|furthermore|additionally|it is important|in order to"
    r"|comprehensive|powerful|elegant|landscape)\b",
    re.I,
)
MAX_WORDS = 34


def repo_index(root: Path):
    rels = set()
    names = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            rels.add((Path(dirpath) / name).relative_to(root).as_posix())
            names.add(name)
    return rels, names


def path_exists(token: str, rels: set, names: set) -> bool:
    token = token.replace("\\", "/")
    while token.startswith("./"):
        token = token[2:]
    if "/" not in token:
        return token in names
    return token in rels or any(r.endswith("/" + token) for r in rels)


def pipes(line: str) -> int:
    return len(re.findall(r"(?<!\\)\|", re.sub(r"`[^`]*`", "", line)))


def check(path: Path, rels: set, names: set) -> list[str]:
    out = []
    lines = path.read_text(encoding="utf-8").split("\n")
    in_fence = False
    table_cols = None
    for n, line in enumerate(lines, 1):
        if line.startswith("```"):
            in_fence = not in_fence
            table_cols = None
            continue
        if in_fence:
            continue
        plain = re.sub(r"`[^`]*`", "X", line)
        if re.search(r"[\u2014\u2013\u201c\u201d\u2018\u2019]", line):
            out.append(f"{path}:{n}: em/en dash or curly quote")
        if line.startswith("|"):
            cols = pipes(line)
            if table_cols is None:
                table_cols = cols
            elif cols != table_cols:
                out.append(f"{path}:{n}: table row has {cols} pipes, header has {table_cols}")
        else:
            table_cols = None
            if ";" in plain:
                out.append(f"{path}:{n}: semicolon")
            hit = BANNED.search(plain)
            if hit:
                out.append(f"{path}:{n}: banned word '{hit.group(0)}'")
            for sentence in re.split(r"(?<=[.!?])\s+", plain):
                if len(sentence.split()) > MAX_WORDS:
                    out.append(f"{path}:{n}: sentence over {MAX_WORDS} words: {sentence[:60]}")
            for rep in re.finditer(r"\b(\w+) \1\b", plain, re.I):
                if rep.group(1).lower() not in {"that", "had", "x"}:
                    out.append(f"{path}:{n}: repeated word '{rep.group(0)}'")
        for token in re.findall(rf"`([A-Za-z0-9_./-]+\.(?:{EXTS}))`", line):
            if not path_exists(token, rels, names):
                out.append(f"{path}:{n}: path not found: {token}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    rels, names = repo_index(root)
    findings = []
    for f in args.files:
        findings += check(Path(f), rels, names)
    print("\n".join(findings) if findings else f"doc sweep clean: {len(args.files)} files")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
from collections import Counter

from languages import EXTENSIONS, FAMILY, GRAMMARS
from scan import FILE_SCOPE, LAYOUT_RULES, RULES, Scan

try:
    from tree_sitter import Language, Parser
except ImportError:
    Language = Parser = None

INSTALL = ('python -m pip install tree-sitter tree-sitter-c tree-sitter-cpp tree-sitter-go tree-sitter-javascript '
           'tree-sitter-php tree-sitter-python tree-sitter-typescript')
BUILD_LISTED = {'.c', '.cc', '.cpp', '.cxx', '.go'}
CPP_ONLY = {'.cc', '.cpp', '.cxx', '.hh', '.hpp', '.hxx'}
WIDTHS = {'c': 120, 'go': 120, 'js': 80, 'php': 120, 'python': 88}
ASSETS = {'.css', '.scss', '.less', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.ico', '.ttf', '.otf',
          '.woff', '.woff2', '.eot'}
SKIPPED_DIRS = {'.git', '.venv', '__pycache__', 'bower_components', 'build', 'dist', 'external', 'node_modules',
                'third_party', 'vendor', 'venv'}
ENTRY_NAMES = {'DllMain', 'WinMain', 'init', 'main', 'wWinMain', 'wmain'}
ENTRY_STEMS = {'__init__', '__main__', 'conftest', 'index', 'main', 'manage', 'setup'}
MAX_TEXT = 1 << 20
MAX_LINE = 2000
FILE_LINES = 500
GENERATED = re.compile(rb'@generated|DO NOT EDIT|auto-?generated|automatically generated', re.I)
TESTS = re.compile(r'(?:^|/)(?:tests?|__tests__|specs?|testdata|fixtures)/|(?:^|/)test_[^/]*\.py$'
                   r'|(?:_test\.go|[._]test\.[jt]sx?|\.spec\.[jt]sx?|_test\.py|Test\.php)$')
WORD = re.compile(rb'[A-Za-z_$][A-Za-z0-9_$]*')
PATH_TOKEN = re.compile(rb'[A-Za-z0-9_$.\-]+')
CEILINGS = (
    ('cyclomatic', 'ccn', lambda value: value >= 15, '>= 15'),
    ('cognitive', 'cognitive', lambda value: value > 15, '> 15'),
    ('nesting', 'depth', lambda value: value >= 4, '>= 4'),
    ('parameters', 'params', lambda value: value >= 5, '>= 5'),
    ('function lines', 'lines', lambda value: value > 200, '> 200'),
)


def shown(path):
    return path.replace('\\', '/')


def language(path):
    return EXTENSIONS.get(os.path.splitext(path)[1].lower())


def tracked(path):
    try:
        out = subprocess.run(['git', '-C', path, 'ls-files', '-co', '--exclude-standard', '-z'], capture_output=True)
    except OSError:
        return None
    return None if out.returncode else [name for name in out.stdout.decode('utf-8', 'replace').split('\0') if name]


def walk_files(paths):
    for path in paths:
        if os.path.isfile(path):
            yield path
            continue
        names = tracked(path)
        if names is None:
            names = []
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = sorted(name for name in dirnames if name not in SKIPPED_DIRS)
                names += [os.path.relpath(os.path.join(dirpath, name), path) for name in sorted(filenames)]
        for name in sorted(names):
            if not SKIPPED_DIRS.intersection(shown(name).split('/')[:-1]):
                yield os.path.join(path, name)


def churn(paths):
    base = paths[0] if os.path.isdir(paths[0]) else os.path.dirname(os.path.abspath(paths[0]))
    try:
        top = subprocess.run(['git', '-C', base, 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
        if top.returncode:
            return {}, ''
        root = top.stdout.strip()
        log = subprocess.run(['git', '-C', root, 'log', '--since=6 months ago', '--no-merges', '--name-only',
                              '--pretty=format:'], capture_output=True)
    except OSError:
        return {}, ''
    names = log.stdout.decode('utf-8', 'replace').split('\n')
    return Counter(name.strip() for name in names if name.strip()), root


def widths(values):
    table = dict(WIDTHS)
    for value in values:
        name, _, number = value.rpartition('=')
        if not number.isdigit() or (name and name not in table):
            return None
        table.update(dict.fromkeys([name] if name else table, int(number)))
    return table


def read_source(path, capped):
    try:
        if capped and os.path.getsize(path) > MAX_TEXT:
            return b'\0'
        with open(path, 'rb') as handle:
            data = handle.read()
    except OSError:
        return None
    return data.decode('utf-16', 'replace').encode('utf-8') if data[:2] in (b'\xff\xfe', b'\xfe\xff') else data


def generated(name, data):
    if '.min.' in os.path.basename(name) or GENERATED.search(data[:1024]):
        return True
    return any(len(row) > MAX_LINE for row in data.split(b'\n'))


def path_tokens(data):
    found = Counter()
    for token in PATH_TOKEN.findall(data):
        token = token.strip(b'.-')
        found[token] += 1
        if b'.' in token:
            found[token.rsplit(b'.', 1)[0]] += 1
    return found


class Tree:
    def __init__(self, args):
        self.args = args
        self.parsers = {}
        self.missing = Counter()
        self.scans = []
        self.excluded = []
        self.assets = []
        self.words = Counter()
        self.tokens = Counter()
        paths = [path for path in walk_files(args.paths)
                 if not any(fragment in shown(path) for fragment in args.exclude)]
        self.plain_c = not any(os.path.splitext(path)[1].lower() in CPP_ONLY for path in paths)
        for path in paths:
            self.add(path, shown(path))

    def add(self, path, name):
        ext = os.path.splitext(path)[1].lower()
        lang = 'c' if ext == '.h' and self.plain_c else EXTENSIONS.get(ext)
        data = read_source(path, lang is None)
        if data is None:
            return
        if b'\0' not in data[:8192]:
            self.words.update(WORD.findall(data))
            self.tokens.update(path_tokens(data))
        if lang is None:
            if ext in ASSETS:
                self.assets.append(name)
        elif generated(name, data):
            self.excluded.append(name)
        elif self.parser(lang) is None:
            self.missing[GRAMMARS[lang][0].replace('_', '-')] += 1
        else:
            self.scans.append(Scan(name, lang, data, self.parser(lang), self.args.width[FAMILY[lang]]))

    def parser(self, lang):
        if lang not in self.parsers:
            module, entry = GRAMMARS[lang]
            try:
                self.parsers[lang] = Parser(Language(getattr(importlib.import_module(module), entry)()))
            except ImportError:
                self.parsers[lang] = None
        return self.parsers[lang]

    def unreferenced_names(self):
        sites, lowered = Counter(), Counter()
        for scan in self.scans:
            sites.update(scan.sites)
        for word, count in self.words.items():
            lowered[word.lower()] += count
        found = []
        for scan in self.scans:
            if TESTS.search(scan.path):
                continue
            for name, line in scan.definitions:
                key = name.encode('utf-8')
                uses = lowered[key.lower()] if scan.lang == 'php' else self.words[key]
                if name not in ENTRY_NAMES and uses <= sites[name]:
                    found.append((scan.path, line, name, 0))
        return found

    def unreferenced_files(self):
        found = []
        for name in [scan.path for scan in self.scans] + self.assets:
            base = os.path.basename(name)
            stem, ext = os.path.splitext(base)
            if ext.lower() in BUILD_LISTED or stem in ENTRY_STEMS or TESTS.search(name):
                continue
            own = Counter()
            if ext.lower() in EXTENSIONS:
                with open(name, 'rb') as handle:
                    own = path_tokens(handle.read())
            keys = [base.encode('utf-8')] + ([stem.encode('utf-8')] if ext.lower() in EXTENSIONS else [])
            if not any(self.tokens[key] > own[key] for key in keys):
                found.append((name, 1, 'unreferenced file', 0))
        return found


class Report:
    def __init__(self, tree, args):
        self.tree = tree
        self.top = args.top
        self.commits, self.root = churn(args.paths)

    def rank(self, path):
        relative = shown(os.path.relpath(os.path.abspath(path), self.root)) if self.root else path
        return self.commits.get(relative, 0)

    def offenders(self, rows):
        ranked = sorted(rows, key=lambda row: (-self.rank(row[0]), -row[3], row[0], row[1]))
        for path, line, label, value in ranked[:self.top]:
            commits = self.rank(path)
            print('  %s:%d %s%s' % (path, line, label, ', commits %d' % commits if commits else ''))

    def split(self, rows):
        langs = Counter(language(row[0]) for row in rows)
        tests = sum(1 for row in rows if TESTS.search(row[0]))
        parts = ['%s %d' % pair for pair in sorted(langs.items())] + (['%d in tests' % tests] if tests else [])
        return ' (%s)' % ', '.join(parts) if parts else ''

    def header(self):
        tree, scans = self.tree, self.tree.scans
        langs = Counter(scan.lang for scan in scans)
        used = sorted({(scan.family, scan.width) for scan in scans})
        print('files %d (%s), width %s' % (len(scans), ', '.join('%s %d' % pair for pair in sorted(langs.items())),
                                           ', '.join('%s %d' % pair for pair in used)))
        broken = [scan.path for scan in scans if scan.root.has_error]
        print('parse errors %d files%s' % (len(broken), ': ' + ', '.join(broken[:self.top]) if broken else ''))
        print('excluded as generated or minified %d%s' % (
            len(tree.excluded), ': ' + ', '.join(tree.excluded[:self.top]) if tree.excluded else ''))

    def functions(self, units):
        scoped = [unit for unit in units if unit.name == FILE_SCOPE]
        print('functions %d, file-scope code in %d files (%d lines)' % (
            len(units) - len(scoped), len(scoped), sum(unit.lines for unit in scoped)))
        for label, attribute, over, ceiling in CEILINGS:
            rows = [(unit.path, unit.line, '%s %d' % (unit.name, getattr(unit, attribute)), getattr(unit, attribute))
                    for unit in units if over(getattr(unit, attribute))]
            print('%s %s: %d%s%s' % (label, ceiling, len(rows), self.split(rows),
                                     ', highest %d' % max(row[3] for row in rows) if rows else ''))
            self.offenders(rows)
        scans = self.tree.scans
        long_files = [(scan.path, 1, '%d lines' % len(scan.rows), len(scan.rows)) for scan in scans
                      if len(scan.rows) >= FILE_LINES]
        print('file lines >= %d: %d of %d files%s' % (FILE_LINES, len(long_files), len(scans), self.split(long_files)))
        self.offenders(long_files)
        print('longest functions:')
        for unit in sorted(units, key=lambda unit: -unit.lines)[:10]:
            print('  %s:%d %s %d lines, cyclomatic %d' % (unit.path, unit.line, unit.name, unit.lines, unit.ccn))

    def findings(self):
        counts = Counter()
        by_rule = {rule: [] for rule in RULES}
        for scan in self.tree.scans:
            counts.update(scan.counts)
            for line, rule in scan.findings:
                by_rule[rule].append((scan.path, line, rule, 0))
        print('handlers %d, broad %d' % (counts['handlers'], counts['broad']))
        print('layout %d' % sum(len(by_rule[rule]) for rule in LAYOUT_RULES))
        for rule in RULES:
            print('%s %d%s' % (rule, len(by_rule[rule]), self.split(by_rule[rule])))
            self.offenders(by_rule[rule])

    def references(self, names, files):
        print('unreferenced names %d%s' % (len(names), self.split(names)))
        self.offenders(names)
        print('unreferenced files %d' % len(files))
        self.offenders(files)

    def show(self, units, names, files):
        try:
            self.header()
            self.functions(units)
            self.findings()
            self.references(names, files)
            sys.stdout.flush()
        except OSError:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())

    def dump(self, target, units, names, files):
        scans = self.tree.scans
        with open(target, 'w', encoding='utf-8') as handle:
            json.dump({
                'functions': [unit.row() for unit in units],
                'files': [{'path': scan.path, 'language': scan.lang, 'lines': len(scan.rows),
                           'commits': self.rank(scan.path)} for scan in scans],
                'findings': [{'path': scan.path, 'line': line, 'rule': rule}
                             for scan in scans for line, rule in scan.findings],
                'unreferenced_names': [{'path': path, 'line': line, 'name': name} for path, line, name, _ in names],
                'unreferenced_files': [path for path, _, _, _ in files],
                'excluded': self.tree.excluded,
                'parse_errors': [scan.path for scan in scans if scan.root.has_error],
            }, handle, indent=1)


def main():
    ap = argparse.ArgumentParser(description='Measure C, C++, PHP, JavaScript, TypeScript, Python and Go source.')
    ap.add_argument('paths', nargs='+', help='first-party files or directories')
    ap.add_argument('--exclude', action='append', default=[], help='skip paths that contain this text; repeatable')
    ap.add_argument('--width', action='append', default=[], metavar='N or LANG=N',
                    help='line width of the repo standard: one number for every language, or c=N, go=N, js=N, php=N, '
                         'python=N; repeatable (defaults: c 120, go 120, js 80, php 120, python 88)')
    ap.add_argument('--top', type=int, default=5, help='offenders listed per metric (default 5)')
    ap.add_argument('--json', help='also write every function and finding to this file')
    args = ap.parse_args()
    args.width = widths(args.width)
    if args.width is None:
        ap.error('--width takes a number, or one of c=, go=, js=, php=, python= with a number')
    if Parser is None:
        print('ERROR tree-sitter is not installed; run: ' + INSTALL)
        sys.exit(2)
    tree = Tree(args)
    for package, count in sorted(tree.missing.items()):
        print('not measured: %d files need %s; run: python -m pip install %s' % (count, package, package))
    if not tree.scans:
        print('ERROR no C, C++, PHP, JavaScript, TypeScript, Python or Go files under the given paths')
        sys.exit(2)
    report = Report(tree, args)
    units = [unit for scan in tree.scans for unit in scan.units]
    names, files = tree.unreferenced_names(), tree.unreferenced_files()
    if args.json:
        report.dump(args.json, units, names, files)
    report.show(units, names, files)


if __name__ == '__main__':
    main()

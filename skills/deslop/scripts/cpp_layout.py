import argparse
import os
import re
import sys

try:
    from ast_grep_py import SgRoot
except ImportError:
    print('ERROR ast-grep-py is not installed; run: python -m pip install ast-grep-py')
    sys.exit(2)

HEADERS = {'.h', '.hh', '.hpp', '.hxx'}
SOURCES = {'.c', '.cc', '.cpp', '.cxx'}
SKIPPED_DIRS = {'.git', 'build', 'external', 'node_modules', 'third_party', 'vendor'}
TRANSPARENT = {'declaration_list', 'namespace_definition', 'linkage_specification', 'template_declaration',
               'type_definition', 'preproc_if', 'preproc_ifdef', 'preproc_else', 'preproc_elif'}
TYPES = {'c': ('struct_specifier', 'enum_specifier', 'union_specifier'),
         'cpp': ('struct_specifier', 'class_specifier', 'enum_specifier', 'union_specifier')}
RULES = ('type-after-function', 'define-after-function', 'extra-anonymous-namespace',
         'using-namespace-in-header', 'using-in-function')
UNDEF = re.compile(r'^[ \t]*#[ \t]*undef[ \t]+(\w+)', re.M)
USING_NAMESPACE = {'kind': 'using_declaration', 'regex': r'^using\s+namespace\b'}
USING_IN_FUNCTION = {
    'any': [{'kind': 'alias_declaration'}, dict(USING_NAMESPACE, **{'not': {'regex': r'literals\s*;$'}})],
    'inside': {'kind': 'function_definition', 'stopBy': 'end'},
}


def line(node):
    return node.range().start.line + 1


def kinds(root, *names):
    return sorted(root.find_all({'rule': {'any': [{'kind': name} for name in names]}}), key=line)


def file_scope(node):
    parent = node.parent()
    while parent is not None and parent.kind() in TRANSPARENT:
        parent = parent.parent()
    return parent is not None and parent.kind() == 'translation_unit'


def findings(path):
    ext = os.path.splitext(path)[1].lower()
    lang = 'c' if ext == '.c' else 'cpp'
    with open(path, encoding='utf-8', errors='replace') as handle:
        text = handle.read()
    root = SgRoot(text, lang).root()
    found = []
    functions = [line(node) for node in kinds(root, 'function_definition') if file_scope(node)]
    if functions:
        first = functions[0]
        undefs = [(text.count('\n', 0, m.start()) + 1, m.group(1)) for m in UNDEF.finditer(text)]
        for node in kinds(root, *TYPES[lang]):
            if line(node) > first and node.field('body') is not None and file_scope(node):
                found.append((line(node), 'type-after-function'))
        for node in kinds(root, 'preproc_def', 'preproc_function_def'):
            name = node.field('name').text()
            if line(node) > first and not any(at > line(node) and undef == name for at, undef in undefs):
                found.append((line(node), 'define-after-function'))
    if lang == 'cpp':
        anonymous = [node for node in kinds(root, 'namespace_definition') if node.field('name') is None]
        found += [(line(node), 'extra-anonymous-namespace') for node in anonymous[1:]]
        if ext in HEADERS:
            found += [(line(node), 'using-namespace-in-header') for node in root.find_all({'rule': USING_NAMESPACE})]
        found += [(line(node), 'using-in-function') for node in root.find_all({'rule': USING_IN_FUNCTION})]
    return sorted(found)


def sources(paths, excluded):
    for path in paths:
        if os.path.isfile(path):
            yield path
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIPPED_DIRS)
            for name in sorted(filenames):
                if os.path.splitext(name)[1].lower() in HEADERS | SOURCES:
                    yield os.path.join(dirpath, name)


def main():
    ap = argparse.ArgumentParser(description='Count C and C++ declarations that sit outside their file section.')
    ap.add_argument('paths', nargs='+', help='first-party files or directories')
    ap.add_argument('--exclude', action='append', default=[], help='skip paths that contain this text; repeatable')
    args = ap.parse_args()
    totals = dict.fromkeys(RULES, 0)
    files = 0
    for path in sources(args.paths, args.exclude):
        shown = path.replace('\\', '/')
        if any(fragment in shown for fragment in args.exclude):
            continue
        files += 1
        for at, rule in findings(path):
            totals[rule] += 1
            print('%s:%d: %s' % (shown, at, rule))
    if not files:
        print('ERROR no C or C++ files under the given paths')
        sys.exit(2)
    print('files %d' % files)
    for rule in RULES:
        print('%s %d' % (rule, totals[rule]))


if __name__ == '__main__':
    main()

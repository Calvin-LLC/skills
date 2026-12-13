import collections
import os
import re

from languages import (BOOL_OPS, CALLS, ESCAPES, FAMILY, HEADERS, KINDS, LABELLED, SCRIPTED, TRANSPARENT, broad,
                       c_declarator, classify, contains, count_params, declared, field, go_discard, go_error_check,
                       handler_body, idle, inside, is_default, item_name, leaves, logical_runs, members,
                       module_wrapper, operator, text, top_items, unit_name)

FILE_SCOPE = '<file scope>'
TAB = 4
SUPPRESSION = re.compile(
    r'NOLINT|cppcheck-suppress|eslint-disable|@ts-expect-error|biome-ignore|\bnoqa\b'
    r'|type:\s*ignore|pyright:\s*ignore|pylint:\s*disable|mypy:\s*ignore|ruff:\s*(?:ignore|disable|file-ignore)'
    r'|//\s*nolint|lint:(?:file-)?ignore|\bnosec\b|@phpstan-ignore|@psalm-suppress|phpcs:(?:ignore|disable)'
    r'|@SuppressWarnings|@codingStandardsIgnore|clang-format off|prettier-ignore|fmt:\s*(?:off|skip)|@formatter:off'
    r'|jshint\s+(?:ignore|-W|\w+:\s*false)|NOSONAR|nosemgrep|noinspection'
    r'|(?:istanbul|c8) ignore|pragma:\s*no cover|@codeCoverageIgnore')
PRAGMA = re.compile(r'pragma\s+(?:warning\s*\(\s*(?:disable|suppress)|(?:GCC|clang)\s+diagnostic\s+ignored)')
TYPE_SWITCH = re.compile(r'@ts-(?:ignore|nocheck)')
SUPPRESS_CALL = re.compile(r'(?:contextlib\.)?suppress\(')
UNDEF = re.compile(rb'\s*#\s*undef\s+(\w+)')
LAYOUT_RULES = ('import-after-function', 'import-in-function', 'wildcard-import', 'constant-after-function',
                'type-after-function', 'code-between-functions', 'extra-anonymous-namespace')
RULES = LAYOUT_RULES + ('early-wrap', 'wide-line', 'silent-handler', 'discarded-error', 'suppression', 'type-escape',
                        'nested-ternary', 'unbraced-body')
BEHAVIOUR = ('function', 'class')
DEFINITIONS = ('function', 'class', 'type')
Context = collections.namedtuple('Context', 'unit nest depth logical chained scope ternary')
Item = collections.namedtuple('Item', 'category line node movable script')


class Unit:
    __slots__ = ('path', 'name', 'line', 'params', 'ccn', 'cognitive', 'depth', 'rows', 'calls')

    def __init__(self, path, name, line, params):
        self.path = path
        self.name = name
        self.line = line
        self.params = params
        self.ccn = 1
        self.cognitive = 0
        self.depth = 0
        self.rows = set()
        bare = name.rsplit('.', 1)[-1].rsplit('::', 1)[-1]
        self.calls = {bare, 'self.' + bare, 'this.' + bare, '$this->' + bare} if bare.isidentifier() else set()

    @property
    def lines(self):
        return len(self.rows)

    def row(self):
        return {'path': self.path, 'line': self.line, 'name': self.name, 'lines': self.lines, 'ccn': self.ccn,
                'cognitive': self.cognitive, 'depth': self.depth, 'params': self.params}


def display_width(raw):
    return len(raw.decode('utf-8', 'replace').rstrip().expandtabs(TAB))


def early_wrap(node, lines, width, kinds):
    start, end = node.start_point, node.end_point
    parts = [child for child in node.named_children if child.type not in kinds['comment']]
    if start[0] == end[0] or not parts or len(parts) != node.named_child_count:
        return False
    if any(child.start_point[0] != child.end_point[0] for child in parts):
        return False
    listed = b', '.join(child.text for child in parts)
    joined = lines[start[0]][:start[1]] + node.children[0].text + listed + node.children[-1].text
    return display_width(joined + lines[end[0]][end[1]:]) <= width


def unbraced(node, kinds):
    bodies = [(field(node, 'consequence') or field(node, 'body'), None)]
    for clause in node.children:
        if clause.type in kinds['else'] and clause.named_children and clause.named_children[-1].type not in kinds['if']:
            bodies.append((clause.named_children[-1], clause.children[0]))
    found = []
    for body, anchor in bodies:
        anchor = anchor or (body.prev_sibling if body is not None else None)
        if anchor is not None and body.type not in kinds['block'] and body.start_point[0] > anchor.end_point[0]:
            found.append(body.start_point[0] + 1)
    return found


def lines_of(rows, wanted):
    return [line for category, line, node in rows if category in wanted]


def settle(early, runs):
    if early:
        return 'constant'
    return 'code' if runs else None


def runs_at_load(item, first):
    return item.category == 'code' or (item.script and not first)


def calls_any(node, names):
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in CALLS and not names.isdisjoint(leaves(field(current, 'function') or current)):
            return True
        stack.extend(current.children)
    return False


class Scan:
    def __init__(self, path, lang, data, parser, width):
        self.path = path
        self.lang = lang
        self.family = FAMILY[lang]
        self.kinds = KINDS[self.family]
        self.header = os.path.splitext(path)[1].lower() in HEADERS
        self.lines = data.split(b'\n')
        self.width = width
        self.root = parser.parse(data).root_node
        self.file_unit = Unit(path, FILE_SCOPE, 1, 0)
        self.units = []
        self.findings = []
        self.counts = collections.Counter()
        self.rows = set()
        self.definitions = []
        self.sites = collections.Counter()
        self.stack = [(self.root, Context(self.file_unit, 0, 0, False, False, '', False))]
        self.dispatch = self.handlers()
        self.special = getattr(self, 'special_' + self.family)
        while self.stack:
            self.visit(*self.stack.pop())
        self.layout()
        for row in sorted(self.rows):
            if display_width(self.lines[row]) > width:
                self.find(row + 1, 'wide-line')
        if self.family in SCRIPTED and self.file_unit.rows:
            self.units.append(self.file_unit)

    def find(self, at, rule):
        self.findings.append((at if isinstance(at, int) else at.start_point[0] + 1, rule))

    def handlers(self):
        routes = (('function', self.on_function), ('closure', self.on_function), ('scope', self.on_scope),
                  ('if', self.on_if), ('loop', self.on_loop), ('switch', self.on_switch), ('case', self.on_case),
                  ('try', self.on_try), ('catch', self.on_catch), ('ternary', self.on_ternary),
                  ('boolean', self.on_boolean), ('jump', self.on_jump), ('flat', self.on_flat),
                  ('list', self.on_list), ('else', self.on_else))
        table = {kind: handler for category, handler in routes for kind in self.kinds[category]}
        table['parenthesized_expression'] = self.on_parenthesis
        table.update(dict.fromkeys(CALLS, self.on_call))
        table.update(dict.fromkeys(LABELLED, self.on_labelled))
        return table

    def visit(self, node, ctx):
        kind = node.type
        if kind in self.kinds['comment']:
            if self.family == 'js' and TYPE_SWITCH.search(text(node)):
                self.find(node, 'type-escape')
            elif SUPPRESSION.search(text(node)):
                self.find(node, 'suppression')
        elif not node.child_count:
            if not node.is_missing:
                self.leaf(node, ctx.unit)
        elif not self.docstring(node, kind):
            self.enter(node, kind, ctx)

    def docstring(self, node, kind):
        return (self.family == 'python' and kind == 'expression_statement' and node.named_child_count == 1
                and node.named_children[0].type == 'string')

    def enter(self, node, kind, ctx):
        inner = ctx._replace(logical=False, chained=False)
        handler = self.dispatch.get(kind)
        if handler is not None:
            inner = handler(node, ctx, inner)
        if inner is None:
            return
        inner.unit.depth = max(inner.unit.depth, inner.depth)
        self.special(node, kind, inner.unit is not self.file_unit)
        for child in node.children:
            self.stack.append((child, inner))

    def leaf(self, node, unit):
        start, end = node.start_point[0], node.end_point[0]
        for row in range(start, end + 1):
            if start == end or self.lines[row].strip():
                unit.rows.add(row)
                self.rows.add(row)
        if ESCAPES[self.family](node):
            self.find(node, 'type-escape')

    def bare(self, node):
        if self.family in ('c', 'js', 'php'):
            for line in unbraced(node, self.kinds):
                self.find(line, 'unbraced-body')

    def on_function(self, node, ctx, inner):
        name = unit_name(node, self.family, self.kinds)
        if not name:
            return inner._replace(nest=ctx.nest + 1, ternary=False)
        unit = Unit(self.path, ctx.scope + name, node.start_point[0] + 1, count_params(node, self.family))
        self.units.append(unit)
        return inner._replace(unit=unit, nest=0, depth=0, scope='', ternary=False)

    def on_scope(self, node, ctx, inner):
        name = text(field(node, 'name'))
        return inner._replace(scope=name + '.') if name and field(node, 'body') is not None else inner

    def on_if(self, node, ctx, inner):
        kinds, unit = self.kinds, ctx.unit
        unit.ccn += 1
        unit.cognitive += 1 if ctx.chained else 1 + ctx.nest
        unit.depth = max(unit.depth, ctx.depth + 1)
        self.bare(node)
        if self.family == 'go' and go_error_check(node):
            self.counts['handlers'] += 1
            if idle(field(node, 'consequence'), kinds):
                self.find(node, 'silent-handler')
        body = inner._replace(nest=ctx.nest + 1, depth=ctx.depth + 1)
        for index, child in enumerate(node.children):
            label = node.field_name_for_child(index)
            if child.type in kinds['elif']:
                unit.ccn += 1
                unit.cognitive += 1
                self.stack.append((child, body))
            elif child.type in kinds['else'] or label == 'alternative':
                self.alternative(child, ctx, inner, body)
            else:
                self.stack.append((child, inner if label == 'condition' else body))
        return None

    def alternative(self, child, ctx, inner, body):
        kinds = self.kinds
        parts = [child] if child.type in kinds['if'] else child.children
        chained = next((part for part in parts if part.type in kinds['if']), None)
        if chained is not None:
            for part in parts:
                self.stack.append((part, inner._replace(chained=part == chained)))
        elif child.type in kinds['else']:
            self.stack.append((child, inner._replace(depth=ctx.depth + 1)))
        else:
            ctx.unit.cognitive += 1
            self.stack.append((child, body))

    def on_else(self, node, ctx, inner):
        ctx.unit.cognitive += 1
        return inner._replace(nest=ctx.nest + 1)

    def on_loop(self, node, ctx, inner):
        ctx.unit.ccn += 1
        ctx.unit.cognitive += 1 + ctx.nest
        self.bare(node)
        return inner._replace(nest=ctx.nest + 1, depth=ctx.depth + 1)

    def on_switch(self, node, ctx, inner):
        ctx.unit.cognitive += 1 + ctx.nest
        return inner._replace(nest=ctx.nest + 1, depth=ctx.depth + 1)

    def on_case(self, node, ctx, inner):
        ctx.unit.ccn += 0 if is_default(node, self.family) else 1
        return inner

    def on_try(self, node, ctx, inner):
        return inner._replace(depth=ctx.depth + 1)

    def on_catch(self, node, ctx, inner):
        ctx.unit.ccn += 1
        ctx.unit.cognitive += 1 + ctx.nest
        self.counts['handlers'] += 1
        self.counts['broad'] += broad(node, self.family)
        if idle(handler_body(node, self.kinds), self.kinds):
            self.find(node, 'silent-handler')
        return inner._replace(nest=ctx.nest + 1)

    def on_ternary(self, node, ctx, inner):
        ctx.unit.ccn += 1
        ctx.unit.cognitive += 1 + ctx.nest
        if ctx.ternary:
            self.find(node, 'nested-ternary')
        return inner._replace(nest=ctx.nest + 1, ternary=True)

    def on_boolean(self, node, ctx, inner):
        if operator(node) not in BOOL_OPS:
            return inner
        ctx.unit.ccn += 1
        ctx.unit.cognitive += 0 if ctx.logical else logical_runs(node, self.kinds)
        return inner._replace(logical=True)

    def on_parenthesis(self, node, ctx, inner):
        return inner._replace(logical=ctx.logical)

    def on_call(self, node, ctx, inner):
        unit = ctx.unit
        if unit.calls and text(field(node, 'function') or field(node, 'name')) in unit.calls:
            unit.cognitive += 1
            unit.calls = set()
        return inner

    def on_jump(self, node, ctx, inner):
        ctx.unit.cognitive += 1
        return inner

    def on_labelled(self, node, ctx, inner):
        ctx.unit.cognitive += 1 if node.named_child_count else 0
        return inner

    def on_flat(self, node, ctx, inner):
        ctx.unit.ccn += 1
        return inner

    def on_list(self, node, ctx, inner):
        if early_wrap(node, self.lines, self.width, self.kinds):
            self.find(node, 'early-wrap')
        return inner

    def special_c(self, node, kind, local):
        if kind == 'preproc_call' and PRAGMA.search(text(node)):
            self.find(node, 'suppression')
        elif kind == 'cast_expression' and self.lang == 'cpp' and text(field(node, 'type')) != 'void':
            self.find(node, 'type-escape')
        elif kind == 'using_declaration' and contains(node, {'namespace'}):
            if self.header:
                self.find(node, 'wildcard-import')
            if local and not text(node).rstrip(' ;').endswith('literals'):
                self.find(node, 'import-in-function')
        elif kind == 'preproc_include' and local:
            self.find(node, 'import-in-function')

    def special_go(self, node, kind, local):
        if kind == 'import_spec' and contains(node, {'dot'}):
            self.find(node, 'wildcard-import')
        elif kind == 'interface_type' and not node.named_child_count and not inside(node, 'type_constraint', 3):
            self.find(node, 'type-escape')
        elif kind == 'qualified_type' and text(node) == 'unsafe.Pointer':
            self.find(node, 'type-escape')
        elif kind in ('assignment_statement', 'short_var_declaration') and go_discard(node):
            self.find(node, 'discarded-error')

    def special_js(self, node, kind, local):
        if kind != 'call_expression':
            return
        callee = text(field(node, 'function'))
        if local and callee == 'require':
            self.find(node, 'import-in-function')
        elif callee.endswith('.catch'):
            self.promise_handler(node)

    def promise_handler(self, node):
        kinds, listed = self.kinds, field(node, 'arguments')
        arguments = members(listed, kinds) if listed is not None else []
        if not arguments or arguments[0].type not in kinds['closure']:
            return
        self.counts['handlers'] += 1
        body = field(arguments[0], 'body')
        if body is not None and body.type in kinds['block'] and idle(body, kinds):
            self.find(node, 'silent-handler')

    def special_php(self, node, kind, local):
        if kind == 'error_suppression_expression':
            self.find(node, 'discarded-error')
        elif local and kind in ('require_once_expression', 'include_once_expression'):
            self.find(node, 'import-in-function')

    def special_python(self, node, kind, local):
        if kind == 'wildcard_import':
            self.find(node, 'wildcard-import')
        elif local and kind in ('import_statement', 'import_from_statement'):
            self.find(node, 'import-in-function')
        elif kind == 'call' and text(field(node, 'function')) in ('cast', 'typing.cast'):
            self.find(node, 'type-escape')
        elif kind == 'with_item' and SUPPRESS_CALL.match(text(node)):
            self.find(node, 'discarded-error')

    def items(self):
        family = self.family
        found = [(classify(node, family), node) for node in top_items(self.root, family)]
        wrapper = module_wrapper(found, self.kinds) if family == 'js' else None
        if wrapper is not None:
            found = [(classify(node, family), node) for node in wrapper.named_children]
        return [(category, node.start_point[0] + 1, node) for category, node in found if category]

    def resolve(self, rows, first):
        family = self.family
        owned = [declared(node, category, family) for category, line, node in rows]
        later = set().union(*(own for row, own in zip(rows, owned) if first and row[1] >= first))
        for (category, line, node), own in zip(rows, owned):
            fixed = category not in ('binding', 'type')
            movable = fixed or (own != {b'_'} and later.isdisjoint(leaves(node) - own))
            script = category == 'binding' and family in SCRIPTED and contains(node, CALLS)
            if category == 'binding':
                category = settle(movable or line < first, script and calls_any(node, later))
            yield Item(category, line, node, movable, script)

    def cleared(self, item):
        if not item.node.type.startswith('preproc'):
            return False
        name = field(item.node, 'name').text
        return any(match and match.group(1) == name for match in map(UNDEF.match, self.lines[item.line:]))

    def misplaced(self, item, first, free):
        if not first or item.line <= first:
            return None
        if item.category == 'import':
            return 'import-after-function'
        if item.category == 'constant':
            return None if self.cleared(item) else 'constant-after-function'
        if item.category == 'type' and item.movable and 0 < free < item.line:
            return 'type-after-function'
        return None

    def layout(self):
        rows = self.items()
        first = min(lines_of(rows, BEHAVIOUR), default=0)
        free = min(lines_of(rows, ('function',)), default=0)
        defined = lines_of(rows, DEFINITIONS) if self.family in SCRIPTED else []
        span = (defined[0], defined[-1]) if defined else (0, 0)
        scripted, gap = set(), False
        for item in self.resolve(rows, first):
            if runs_at_load(item, first):
                scripted.update(range(item.node.start_point[0], item.node.end_point[0] + 1))
            between = item.category == 'code' and span[0] < item.line < span[1]
            rule = 'code-between-functions' if between and not gap else self.misplaced(item, first, free)
            if rule:
                self.find(item.line, rule)
            gap = between or (gap and item.category == 'constant')
        self.file_unit.rows &= scripted
        self.record(rows)
        if self.family == 'c':
            self.layout_c()

    def record(self, rows):
        for category, line, node in rows:
            named = category == 'function' or (category in ('class', 'type') and self.family != 'c'
                                               and node.type != 'method_declaration')
            name = item_name(node, self.family) if named else None
            decorated = node.parent is not None and node.parent.type == 'decorated_definition'
            if name and not decorated and not name.startswith('__'):
                self.definitions.append((name, line))
                self.sites[name] += 1

    def layout_c(self):
        for node in top_items(self.root, 'c'):
            if node.type == 'declaration' and c_declarator(node) is not None:
                self.sites[text(field(c_declarator(node), 'declarator'))] += 1
        stack, anonymous = list(self.root.children), []
        while stack:
            node = stack.pop()
            if node.type == 'namespace_definition' and field(node, 'name') is None:
                anonymous.append(node.start_point[0] + 1)
            if node.type in TRANSPARENT['c']:
                stack.extend(node.children)
        for line in sorted(anonymous)[1:]:
            self.find(line, 'extra-anonymous-namespace')

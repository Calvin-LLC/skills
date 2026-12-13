import re

GRAMMARS = {
    'c': ('tree_sitter_c', 'language'), 'cpp': ('tree_sitter_cpp', 'language'), 'go': ('tree_sitter_go', 'language'),
    'javascript': ('tree_sitter_javascript', 'language'), 'php': ('tree_sitter_php', 'language_php'),
    'python': ('tree_sitter_python', 'language'), 'typescript': ('tree_sitter_typescript', 'language_typescript'),
    'tsx': ('tree_sitter_typescript', 'language_tsx'),
}
FAMILY = {'c': 'c', 'cpp': 'c', 'go': 'go', 'javascript': 'js', 'typescript': 'js', 'tsx': 'js', 'php': 'php',
          'python': 'python'}
EXTENSIONS = {
    '.c': 'c', '.h': 'cpp', '.hh': 'cpp', '.hpp': 'cpp', '.hxx': 'cpp', '.cc': 'cpp', '.cpp': 'cpp', '.cxx': 'cpp',
    '.go': 'go', '.js': 'javascript', '.jsx': 'javascript', '.mjs': 'javascript', '.cjs': 'javascript',
    '.ts': 'typescript', '.mts': 'typescript', '.cts': 'typescript', '.tsx': 'tsx', '.php': 'php', '.py': 'python',
}
HEADERS = {'.h', '.hh', '.hpp', '.hxx'}
SCRIPTED = {'js', 'php', 'python'}
ANONYMOUS = '<anonymous>'
BOOL_OPS = {'&&', '||', 'and', 'or'}

KINDS = {
    'c': {
        'function': {'function_definition'}, 'closure': {'lambda_expression'},
        'scope': {'class_specifier', 'struct_specifier'},
        'if': {'if_statement'}, 'elif': set(), 'else': {'else_clause'},
        'loop': {'for_statement', 'for_range_loop', 'while_statement', 'do_statement'},
        'switch': {'switch_statement'}, 'case': {'case_statement'},
        'try': {'try_statement', 'seh_try_statement'}, 'catch': {'catch_clause', 'seh_except_clause'},
        'ternary': {'conditional_expression'}, 'boolean': {'binary_expression'}, 'jump': {'goto_statement'},
        'flat': set(), 'comment': {'comment'}, 'list': {'parameter_list', 'argument_list'},
        'block': {'compound_statement'},
    },
    'go': {
        'function': {'function_declaration', 'method_declaration'}, 'closure': {'func_literal'}, 'scope': set(),
        'if': {'if_statement'}, 'elif': set(), 'else': set(), 'loop': {'for_statement'},
        'switch': {'expression_switch_statement', 'type_switch_statement', 'select_statement'},
        'case': {'expression_case', 'type_case', 'communication_case'},
        'try': set(), 'catch': set(), 'ternary': set(), 'boolean': {'binary_expression'}, 'jump': {'goto_statement'},
        'flat': set(), 'comment': {'comment'}, 'list': {'parameter_list', 'argument_list'}, 'block': {'block'},
    },
    'js': {
        'function': {'function_declaration', 'generator_function_declaration', 'method_definition'},
        'closure': {'function_expression', 'arrow_function', 'generator_function', 'function'},
        'scope': {'class_declaration', 'class', 'abstract_class_declaration'},
        'if': {'if_statement'}, 'elif': set(), 'else': {'else_clause'},
        'loop': {'for_statement', 'for_in_statement', 'while_statement', 'do_statement'},
        'switch': {'switch_statement'}, 'case': {'switch_case'},
        'try': {'try_statement'}, 'catch': {'catch_clause'},
        'ternary': {'ternary_expression'}, 'boolean': {'binary_expression'}, 'jump': set(),
        'flat': set(), 'comment': {'comment', 'html_comment'}, 'list': {'formal_parameters', 'arguments'},
        'block': {'statement_block'},
    },
    'php': {
        'function': {'function_definition', 'method_declaration'},
        'closure': {'anonymous_function', 'anonymous_function_creation_expression', 'arrow_function'},
        'scope': {'class_declaration', 'trait_declaration', 'interface_declaration', 'enum_declaration'},
        'if': {'if_statement'}, 'elif': {'else_if_clause'}, 'else': {'else_clause'},
        'loop': {'for_statement', 'foreach_statement', 'while_statement', 'do_statement'},
        'switch': {'switch_statement', 'match_expression'}, 'case': {'case_statement', 'match_conditional_expression'},
        'try': {'try_statement'}, 'catch': {'catch_clause'},
        'ternary': {'conditional_expression'}, 'boolean': {'binary_expression'}, 'jump': {'goto_statement'},
        'flat': set(), 'comment': {'comment'}, 'list': {'formal_parameters', 'arguments'},
        'block': {'compound_statement', 'colon_block'},
    },
    'python': {
        'function': {'function_definition'}, 'closure': {'lambda'}, 'scope': {'class_definition'},
        'if': {'if_statement'}, 'elif': {'elif_clause'}, 'else': {'else_clause'},
        'loop': {'for_statement', 'while_statement'},
        'switch': {'match_statement'}, 'case': {'case_clause'},
        'try': {'try_statement'}, 'catch': {'except_clause', 'except_group_clause'},
        'ternary': {'conditional_expression'}, 'boolean': {'boolean_operator'}, 'jump': set(),
        'flat': {'for_in_clause', 'if_clause'}, 'comment': {'comment'}, 'list': {'parameters', 'argument_list'},
        'block': {'block'},
    },
}
TRANSPARENT = {
    'c': {'declaration_list', 'namespace_definition', 'linkage_specification', 'template_declaration', 'preproc_if',
          'preproc_ifdef', 'preproc_else', 'preproc_elif', 'preproc_elifdef'},
    'go': set(), 'js': {'export_statement', 'ambient_declaration'}, 'php': set(), 'python': {'decorated_definition'},
}
IDLE = {'pass_statement', 'continue_statement', 'empty_statement'}
NOT_PARAMETERS = {'comment', 'keyword_separator', 'positional_separator'}
LABELLED = {'break_statement', 'continue_statement'}
NAMES = {'identifier', 'type_identifier', 'name', 'shorthand_property_identifier'}
CALLS = {'call', 'call_expression', 'new_expression', 'function_call_expression', 'member_call_expression',
         'scoped_call_expression', 'object_creation_expression'}
BROAD = {'Exception', 'BaseException', 'Throwable', '\\Exception', '\\Throwable', '(...)'}
WRAPPERS = {'call_expression', 'parenthesized_expression', 'arguments', 'unary_expression', 'member_expression',
            'await_expression'}
PYTHON_IMPORTS = ('import_statement', 'import_from_statement', 'future_import_statement')
REQUIRE = re.compile(r'^(?:await\s+)?(?:require|import)\s*\(')
EXPORTS = re.compile(r'^(?:module\.)?exports\b')


def text(node):
    return node.text.decode('utf-8', 'replace') if node is not None else ''


def field(node, name):
    return node.child_by_field_name(name) if node is not None else None


def members(node, kinds):
    return [child for child in node.named_children if child.type not in kinds['comment']]


def leaves(node, wanted=NAMES):
    found, stack = set(), [node] if node is not None else []
    while stack:
        current = stack.pop()
        if current.type in wanted and not current.child_count:
            found.add(current.text)
        stack.extend(current.children)
    return found


def contains(node, wanted):
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in wanted:
            return True
        stack.extend(current.children)
    return False


def operator(node):
    token = field(node, 'operator')
    return token.type if token is not None else ''


def logical_runs(node, kinds):
    runs, last, stack = 0, None, [node]
    while stack:
        current = stack.pop()
        if isinstance(current, str):
            runs, last = runs + (current != last), current
            continue
        while current.type == 'parenthesized_expression' and current.named_child_count == 1:
            current = current.named_children[0]
        if current.type in kinds['boolean'] and operator(current) in BOOL_OPS:
            stack += [field(current, 'right'), operator(current), field(current, 'left')]
    return runs


def c_declarator(node):
    current = field(node, 'declarator')
    while current is not None and current.type != 'function_declarator':
        current = field(current, 'declarator')
    return current


def closure_name(node):
    parent = node.parent
    if parent is None:
        return None
    if parent.type == 'variable_declarator' and field(parent, 'value') == node:
        return text(field(parent, 'name'))
    if parent.type == 'assignment_expression' and field(parent, 'right') == node:
        return text(field(parent, 'left'))
    if parent.type == 'pair' and field(parent, 'value') == node:
        return text(field(parent, 'key'))
    if parent.type in ('field_definition', 'public_field_definition'):
        return text(field(parent, 'property') or field(parent, 'name'))
    return None


def callback_name(node):
    slot = node.parent
    if slot is None or slot.type != 'arguments' or slot.parent is None:
        return 'default' if slot is not None and slot.type == 'export_statement' else ANONYMOUS
    callee = field(slot.parent, 'function')
    label = text(callee).strip()
    if '\n' in label or len(label) > 40:
        label = text(field(callee, 'property')) or ANONYMOUS
    first = slot.named_children[0]
    if first.type == 'string' and first.start_point[0] == first.end_point[0]:
        label += '(%s)' % text(first)[:40]
    return label + ' callback'


def unit_name(node, family, kinds):
    if node.type in kinds['closure']:
        if family != 'js':
            return None
        body = field(node, 'body')
        blocked = body is not None and body.type in kinds['block']
        return closure_name(node) or text(field(node, 'name')) or (callback_name(node) if blocked else None)
    if family == 'c':
        return text(field(c_declarator(node), 'declarator')).split('\n')[0] or ANONYMOUS
    name = text(field(node, 'name')) or ANONYMOUS
    if node.type == 'method_declaration' and family == 'go':
        receiver = field(node, 'receiver')
        owner = text(field(receiver.named_children[0], 'type')) if receiver and receiver.named_children else ''
        return owner.lstrip('*').split('[')[0] + '.' + name
    return name


def params_c(node):
    declarator = c_declarator(node) if node.type == 'function_definition' else field(node, 'declarator')
    plist = field(declarator, 'parameters')
    if plist is None:
        return 0
    params = [child for child in plist.named_children if child.type != 'comment']
    if [text(child) for child in params] == ['void']:
        return 0
    return len(params) + sum(1 for child in plist.children if child.type == '...')


def params_go(node):
    plist = field(node, 'parameters')
    total = 0
    for child in plist.named_children if plist is not None else []:
        if child.type != 'comment':
            names = [index for index in range(child.child_count) if child.field_name_for_child(index) == 'name']
            total += max(1, len(names))
    return total


def params_listed(node):
    plist = field(node, 'parameters')
    if plist is None:
        return 1 if field(node, 'parameter') is not None else 0
    params = [child for child in plist.named_children if child.type not in NOT_PARAMETERS]
    receiver = node.type == 'function_definition' and params and text(params[0]) in ('self', 'cls')
    return len(params) - (1 if receiver else 0)


PARAMS = {'c': params_c, 'go': params_go}


def count_params(node, family):
    return PARAMS.get(family, params_listed)(node)


def is_default(node, family):
    if family == 'c':
        return field(node, 'value') is None
    if family == 'python':
        return any(child.type == 'case_pattern' and text(child) == '_' for child in node.named_children)
    return False


def handler_body(node, kinds):
    return field(node, 'body') or next((child for child in node.children if child.type in kinds['block']), None)


def idle(body, kinds):
    if body is None:
        return False
    for statement in members(body, kinds):
        if statement.type == 'statement_list':
            if not idle(statement, kinds):
                return False
        elif statement.type == 'expression_statement':
            if text(statement).strip() != '...':
                return False
        elif statement.type not in IDLE:
            return False
    return True


def broad(node, family):
    if family == 'js' or node.type == 'seh_except_clause':
        return False
    if family == 'python':
        caught = [child for child in node.named_children if child.type not in ('block', 'comment')]
        return not caught or text(caught[0]).split(' as ')[0].strip() in BROAD
    return text(field(node, 'type') or field(node, 'parameters')).strip() in BROAD


def inside(node, kind, limit):
    current = node.parent
    while current is not None and limit:
        if current.type == kind:
            return True
        current, limit = current.parent, limit - 1
    return False


def escape_c(node):
    return node.type == 'identifier' and node.text in (b'reinterpret_cast', b'const_cast')


def escape_go(node):
    return node.type == 'type_identifier' and node.text == b'any' and not inside(node, 'type_constraint', 3)


def escape_js(node):
    return node.type == 'any'


def escape_php(node):
    return node.type == 'primitive_type' and node.text == b'mixed'


def escape_python(node):
    return node.type == 'identifier' and node.text == b'Any' and inside(node, 'type', 6)


ESCAPES = {'c': escape_c, 'go': escape_go, 'js': escape_js, 'php': escape_php, 'python': escape_python}


def go_discard(node):
    left, right = field(node, 'left'), field(node, 'right')
    if left is None or right is None or not left.named_children or not right.named_children:
        return False
    return text(left.named_children[-1]) == '_' and right.named_children[0].type == 'call_expression'


def go_error_check(node):
    condition = field(node, 'condition')
    return (condition is not None and condition.type == 'binary_expression' and operator(condition) == '!='
            and text(field(condition, 'right')) == 'nil' and 'err' in text(field(condition, 'left')).lower())


def top_items(root, family):
    stack = list(reversed(root.children))
    while stack:
        node = stack.pop()
        if node.type in TRANSPARENT[family]:
            stack.extend(reversed(node.children))
        elif family == 'php' and node.type == 'namespace_definition' and field(node, 'body') is not None:
            stack.extend(reversed(field(node, 'body').children))
        elif node.is_named:
            yield node


def module_wrapper(items, kinds):
    code = [node for category, node in items if category not in (None, 'import', 'binding')]
    if len(code) != 1 or code[0].type != 'expression_statement':
        return None
    stack = list(code[0].named_children)
    while stack:
        node = stack.pop()
        if node.type in kinds['closure']:
            body = field(node, 'body')
            return body if body is not None and body.type in kinds['block'] else None
        if node.type in WRAPPERS:
            stack.extend(reversed(node.named_children))
    return None


def classify_c_type(node):
    return 'type' if field(node, 'body') is not None else None


def classify_c_declaration(node):
    return 'binding' if c_declarator(node) is None else None


def classify_go_function(node):
    return 'class' if text(field(node, 'name')).lower().startswith('new') else 'function'


def classify_js_declaration(node):
    kinds = KINDS['js']
    values = [field(child, 'value') for child in node.named_children if child.type == 'variable_declarator']
    if not values or any(value is None for value in values):
        return None
    if all(REQUIRE.match(text(value)) for value in values):
        return 'import'
    if any(value.type in kinds['scope'] for value in values):
        return 'class'
    return 'function' if any(value.type in kinds['closure'] for value in values) else 'binding'


def classify_js_expression(node):
    kinds = KINDS['js']
    inner = node.named_children[0] if node.named_children else None
    if inner is None or inner.type == 'string':
        return None
    if REQUIRE.match(text(inner)):
        return 'import'
    if inner.type != 'assignment_expression':
        return 'code'
    right = field(inner, 'right')
    if right.type in kinds['scope']:
        return 'class'
    if right.type in kinds['closure']:
        return 'function'
    listed = EXPORTS.match(text(field(inner, 'left'))) and right.type in ('identifier', 'object', 'member_expression')
    return None if listed else 'code'


def classify_php_markup(node):
    return 'code' if any(part.type == 'text' and text(part).strip() for part in [node] + node.children) else None


def classify_php_expression(node):
    inner = node.named_children[0] if node.named_children else None
    if inner is None:
        return 'code'
    if inner.type in ('require_once_expression', 'include_once_expression'):
        return 'import'
    if inner.type == 'assignment_expression' and field(inner, 'left').type == 'variable_name':
        return 'code' if contains(inner, CALLS) else None
    defines = inner.type == 'function_call_expression' and text(field(inner, 'function')).lower() == 'define'
    return 'binding' if defines else 'code'


def python_statements(node):
    stack = [node]
    while stack:
        current = stack.pop()
        for child in current.named_children:
            if child.type == 'block':
                yield from (statement for statement in child.named_children if statement.type != 'comment')
            elif child.type in ('elif_clause', 'else_clause', 'except_clause', 'finally_clause'):
                stack.append(child)


def classify_python_block(node):
    statements = list(python_statements(node))
    passive = PYTHON_IMPORTS + ('pass_statement', 'expression_statement')
    imports = any(statement.type in PYTHON_IMPORTS for statement in statements)
    return 'import' if imports and all(statement.type in passive for statement in statements) else 'code'


def classify_python_class(node):
    body = field(node, 'body')
    children = body.named_children if body is not None else []
    methods = any(child.type == 'function_definition' or field(child, 'definition') is not None for child in children)
    return 'class' if methods else 'type'


def classify_python_expression(node):
    inner = node.named_children[0] if node.named_children else None
    if inner is None or inner.type == 'string':
        return None
    if inner.type != 'assignment':
        return 'code'
    if field(inner, 'right') is None:
        return None
    return 'binding' if field(inner, 'left').type == 'identifier' else 'code'


ITEMS = {
    'c': {
        'preproc_include': 'import', 'preproc_def': 'constant', 'preproc_function_def': 'constant',
        'function_definition': 'function', 'type_definition': 'type', 'alias_declaration': 'type',
        'struct_specifier': classify_c_type, 'class_specifier': classify_c_type, 'enum_specifier': classify_c_type,
        'union_specifier': classify_c_type, 'declaration': classify_c_declaration,
    },
    'go': {
        'import_declaration': 'import', 'const_declaration': 'binding', 'var_declaration': 'binding',
        'type_declaration': 'type', 'method_declaration': 'class', 'function_declaration': classify_go_function,
    },
    'js': {
        **dict.fromkeys(KINDS['js']['function'] | KINDS['js']['closure'], 'function'),
        **dict.fromkeys(KINDS['js']['scope'], 'class'),
        **dict.fromkeys(('interface_declaration', 'type_alias_declaration', 'enum_declaration'), 'type'),
        **dict.fromkeys(('comment', 'html_comment', 'hash_bang_line', 'empty_statement', 'export_clause', 'string',
                         'namespace_export', 'identifier'), None),
        'import_statement': 'import', 'import_alias': 'import', 'lexical_declaration': classify_js_declaration,
        'variable_declaration': classify_js_declaration, 'expression_statement': classify_js_expression,
    },
    'php': {
        **dict.fromkeys(('comment', 'php_tag', 'php_end_tag', 'declare_statement', 'namespace_definition',
                         'empty_statement'), None),
        'namespace_use_declaration': 'import', 'function_definition': 'function', 'class_declaration': 'class',
        'trait_declaration': 'class', 'interface_declaration': 'type', 'enum_declaration': 'type',
        'const_declaration': 'binding', 'text_interpolation': classify_php_markup, 'text': classify_php_markup,
        'expression_statement': classify_php_expression,
    },
    'python': {
        **dict.fromkeys(PYTHON_IMPORTS, 'import'), 'function_definition': 'function', 'type_alias_statement': 'type',
        'decorator': None, 'comment': None, 'class_definition': classify_python_class,
        'expression_statement': classify_python_expression, 'if_statement': classify_python_block,
        'try_statement': classify_python_block,
    },
}


def classify(node, family):
    found = ITEMS[family].get(node.type, 'code' if family in SCRIPTED else None)
    return found(node) if callable(found) else found


def name_c_function(node):
    name = text(field(c_declarator(node), 'declarator'))
    return name if name.isidentifier() else None


def name_first_declarator(node):
    named = [text(field(child, 'name')) for child in node.named_children if child.type == 'variable_declarator']
    return named[0] if named else None


def name_assignment(node):
    return text(field(node.named_children[0], 'left')).rsplit('.', 1)[-1] if node.named_children else None


def name_first_spec(node):
    return text(field(node.named_children[0], 'name')) if node.named_children else None


def name_declarator(node):
    return text(field(node, 'declarator'))


NAMERS = {'type_definition': name_declarator, 'lexical_declaration': name_first_declarator,
          'variable_declaration': name_first_declarator, 'expression_statement': name_assignment,
          'type_declaration': name_first_spec}


def item_name(node, family):
    if family == 'c' and node.type == 'function_definition':
        return name_c_function(node)
    namer = NAMERS.get(node.type)
    return (namer(node) if namer else text(field(node, 'name'))) or None


def declared(node, category, family):
    if category != 'binding':
        name = item_name(node, family)
        return {name.encode('utf-8')} if name else set()
    if family == 'python':
        return leaves(field(node.named_children[0], 'left'))
    found, stack = set(), [node]
    while stack:
        current = stack.pop()
        for index, child in enumerate(current.children):
            label = current.field_name_for_child(index)
            if label in ('name', 'declarator') and field(child, 'value') is None:
                found |= leaves(child)
            elif label not in ('value', 'right', 'type', 'body'):
                stack.append(child)
    return found

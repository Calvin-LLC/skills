import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "skills", "deslop", "scripts", "measure.py")
PARSERS = ("tree_sitter", "tree_sitter_c", "tree_sitter_cpp", "tree_sitter_go", "tree_sitter_javascript",
           "tree_sitter_php", "tree_sitter_python", "tree_sitter_typescript")

SCORE = {
    "score.py": """def score(a, b, items):
    if a and b:
        for x in items:
            if x:
                return 1
    elif b:
        return 2
    else:
        return 3
    return 0
""",
    "score.js": """function score(a, b, items) {
  if (a && b) {
    for (const x of items) {
      if (x) {
        return 1;
      }
    }
  } else if (b) {
    return 2;
  } else {
    return 3;
  }
  return 0;
}
""",
    "score.ts": """function score(a: boolean, b: boolean, items: number[]): number {
  if (a && b) {
    for (const x of items) {
      if (x) {
        return 1;
      }
    }
  } else if (b) {
    return 2;
  } else {
    return 3;
  }
  return 0;
}
""",
    "score.php": """<?php
function score($a, $b, array $items) {
    if ($a && $b) {
        foreach ($items as $x) {
            if ($x) {
                return 1;
            }
        }
    } elseif ($b) {
        return 2;
    } else {
        return 3;
    }
    return 0;
}
""",
    "score.go": """package main

func score(a, b bool, items []int) int {
\tif a && b {
\t\tfor _, x := range items {
\t\t\tif x > 0 {
\t\t\t\treturn 1
\t\t\t}
\t\t}
\t} else if b {
\t\treturn 2
\t} else {
\t\treturn 3
\t}
\treturn 0
}
""",
    "score.cpp": """int score(bool a, bool b, const std::vector<int>& items) {
    if (a && b) {
        for (int x : items) {
            if (x) {
                return 1;
            }
        }
    } else if (b) {
        return 2;
    } else {
        return 3;
    }
    return 0;
}
""",
    "score.c": """int score(int a, int b, const int *items) {
    if (a && b) {
        for (int i = 0; i < 3; i++) {
            if (items[i]) {
                return 1;
            }
        }
    } else if (b) {
        return 2;
    } else {
        return 3;
    }
    return 0;
}
""",
}

REGRESSIONS = {
    "guards.js": """function guards(e) {
  if (e.a) return 1;
  if (e.b) return 2;
  if (e.c) return 3;
  for (const k of e.list) {
    if (k) return 4;
  }
  return 0;
}
""",
    "finish.php": """<?php
function admin_finish(string $a, array &$b = [], int ...$rest) {
    return $a;
}
""",
    "page.php": """<?php
require_once 'lib.php';
if ($_POST['go']) {
    foreach ($rows as $row) {
        if ($row && $row['ok']) {
            echo $row['name'];
        }
    }
}
?>
<html>
<body><?= $title ?></body>
</html>
""",
    "tool.py": """import sys


def helper():
    return 1


if len(sys.argv) > 1:
    for arg in sys.argv[1:]:
        print(arg)
""",
    "routes.js": """const app = require('./app');

app.get('/users', (req, res) => {
  if (req.query.all) {
    res.send('all');
  }
});

app.listen(3000);
""",
}

SCATTERED = {
    "scattered.py": """import os
from os.path import *


def first():
    return os.getcwd()


import sys

LIMIT = 5


class Point:
    x: int = 0


print(first())

TABLE = {"first": first}


def second():
    import json
    return json.dumps(LIMIT)
""",
    "scattered.go": """package main

import (
\t. "fmt"
\t"os"
)

type first struct{}

func newFirst() *first { return &first{} }

func (f *first) run() {}

type second struct{}

func helper() {}

const limit = 5

type third struct{}

var _ = os.Args
""",
    "scattered.js": """const fs = require('fs');

function first() {
  return fs.existsSync('.');
}

const path = require('path');

const LIMIT = 5;

first();

const table = { first };

function second() {
  const os = require('os');
  return os.platform() + path.sep + LIMIT;
}

module.exports = { first, second, table };
""",
    "scattered.ts": """export function first(): number {
  return 1;
}

export interface Options {
  size: number;
}

export type Size = number;
""",
    "scattered.php": """<?php
function first() {
    return 1;
}

require_once 'lib.php';

const LIMIT = 5;

echo first();

interface Shape {}

function second() {
    require_once 'more.php';
    return LIMIT;
}
""",
    "scattered.cpp": """#include "scattered.h"

namespace {
constexpr int limit = 3;
int leaf(int x) { return x + limit; }
}

namespace app {

int first(int x) { return leaf(x); }

struct late_type {
    int a;
};

#define LATE_MACRO 4

namespace {
int second_helper() { return LATE_MACRO; }
}

int second(int x) {
    using namespace std;
    using local_alias = unsigned;
    local_alias y = x;
    return second_helper() + y;
}

#define X(name) int name();
X(a)
#undef X

static int counter = 0;

static int (*const table[])(int) = {first, second};

enum class late_enum { one, two };

}
""",
    "scattered.h": """#ifndef SCATTERED_H
#define SCATTERED_H
#include <string>
using namespace std;
namespace app {
struct early { int a; };
inline int inl(int x) { return x; }
class after_inline { public: int m() { return 1; } };
}
#endif
""",
    "scattered.c": """#include <stdint.h>
static int leaf(int x) { return x; }
typedef struct { int a; } late_c;
#define LATE_C 1
int entry(void) {
#include "body.inc"
    late_c v = { LATE_C };
    return leaf(v.a);
}
""",
}

ORDERED = {
    "ordered.py": '''"""Module docstring."""
from __future__ import annotations

import os
import sys

try:
    import json
except ImportError:
    json = None

LIMIT = 5


class Point:
    x: int = 0


class Service:
    def run(self):
        return LIMIT


class ServiceError(Exception):
    pass


def first():
    return os.getcwd()


def second():
    return sys.argv


HANDLERS = {"first": first, "second": second}

if __name__ == "__main__":
    first()
''',
    "ordered.go": """package main

import "os"

const limit = 5

type runner interface{ run() }

type first struct{}

func newFirst() *first { return &first{} }

func (f *first) run() {}

type second struct{}

func (s *second) run() {}

var _ runner = (*second)(nil)

func helper() string { return os.Args[0] }
""",
    "ordered.js": """'use strict';

const fs = require('fs');
const path = require('path');

const LIMIT = 5;

function first() {
  return fs.existsSync(path.sep);
}

function second() {
  return LIMIT;
}

const table = { first, second };

module.exports = { first, second, table };
""",
    "ordered.php": """<?php
declare(strict_types=1);

namespace App;

use App\\Lib\\Helper;

const LIMIT = 5;

interface Shape {}

final class Circle implements Shape
{
    public function area(): float
    {
        return Helper::pi() * LIMIT;
    }
}
""",
    "ordered.cpp": """#include "ordered.h"

#include <cstdint>

namespace {

constexpr std::uint32_t per_tick = 10;

struct span_info {
    std::uint32_t begin;
    std::uint32_t end;
};

std::uint32_t width(span_info s) { return s.end - s.begin; }

}

std::uint32_t app::ticks(std::uint32_t ms) {
    struct local_only { int v; };
    using std::swap;
    using namespace std::chrono_literals;
    using local_alias = unsigned;
    return width({0, ms}) / per_tick;
}

struct forward_only;
""",
    "ordered.h": """#ifndef ORDERED_H
#define ORDERED_H
#include <cstdint>
namespace app {
struct options { int a; };
class reader { public: int get() { return 1; } };
std::uint32_t ticks(std::uint32_t ms);
}
#endif
""",
}

HABITS = {
    "habits.py": """from typing import Any

MESSAGE = "add # noqa to silence"


def wrapped(
    first,
    second,
):
    return first + second


def load(value: Any):
    try:
        return wrapped(
            value,
            2,
        )
    except Exception:
        pass
    return wrapped(1, 2)  # noqa: E501
""",
    "habits.js": """function load(p) {
  try {
    p();
  } catch (e) {}
  // eslint-disable-next-line no-console
  p.then(() => 1).catch(() => {}); /* istanbul ignore next */
  return p ? (p.a ? 1 : 2) : 3;
}
""",
    "habits.ts": """// @ts-ignore
export const pick = (value: any) => value;
// @ts-expect-error legacy shape
export const other: number = pick('x');
""",
    "habits.php": """<?php
function load(mixed $value) {
    try {
        run($value);
    } catch (\\Throwable $e) {
    }
    @unlink($value); // phpcs:ignore
    if ($value)
        run($value);
}
""",
    "habits.go": """package main

import "os"

func load(value interface{}) {
\terr := os.Remove("a")
\tif err != nil {
\t}
\t_ = os.Remove("b") //nolint:errcheck
}
""",
    "habits.cpp": """#pragma warning(disable: 4996)
int load(char* raw) {
    try {
        run();
    } catch (...) {
    }
    return *reinterpret_cast<int*>(raw); // NOLINT
}
""",
}

REFERENCES = {
    "lib.py": """def used():
    return 1


def unused_helper():
    return 2
""",
    "app.py": """from lib import used

used()
""",
    "page.html": """<script src="site.js"></script><button onclick="go()">go</button>
""",
    "site.js": """function go() {
  return 1;
}
""",
    "style.css": """body { margin: 0; }
""",
}


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in PARSERS), "tree-sitter parsers are not installed")
class MeasureCase(unittest.TestCase):
    def run_on(self, files, *args):
        with tempfile.TemporaryDirectory() as tmp:
            for rel, text in files.items():
                full = os.path.join(tmp, *rel.split("/"))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
            p = subprocess.run([sys.executable, SCRIPT, ".", "--json", "out.json", *args], cwd=tmp,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            data = None
            if os.path.exists(os.path.join(tmp, "out.json")):
                with open(os.path.join(tmp, "out.json"), encoding="utf-8") as handle:
                    data = json.load(handle)
        return p.returncode, p.stdout.splitlines(), data

    def functions(self, data):
        return {(os.path.basename(row["path"]), row["name"]): row for row in data["functions"]}

    def findings(self, data, rules=None):
        return sorted("%s:%d %s" % (os.path.basename(row["path"]), row["line"], row["rule"])
                      for row in data["findings"] if rules is None or row["rule"] in rules)

    def test_one_function_scores_the_same_in_every_language(self):
        code, lines, data = self.run_on(SCORE)
        self.assertEqual(code, 0, lines)
        rows = self.functions(data)
        self.assertEqual(len(rows), len(SCORE), rows.keys())
        for name in SCORE:
            row = rows[(name, "score")]
            self.assertEqual((name, row["ccn"], row["cognitive"], row["depth"], row["params"]), (name, 6, 9, 3, 3))
        self.assertEqual(rows[("score.py", "score")]["lines"], 10)
        self.assertEqual(rows[("score.js", "score")]["lines"], 14)

    def test_braceless_guards_parameters_and_file_scope_code_are_counted(self):
        code, lines, data = self.run_on(REGRESSIONS)
        self.assertEqual(code, 0, lines)
        rows = self.functions(data)
        self.assertEqual((rows[("guards.js", "guards")]["depth"], rows[("guards.js", "guards")]["ccn"]), (2, 6))
        self.assertEqual(rows[("finish.php", "admin_finish")]["params"], 3)
        page = rows[("page.php", "<file scope>")]
        self.assertEqual((page["ccn"], page["depth"], page["lines"]), (5, 3, 11))
        tool = rows[("tool.py", "<file scope>")]
        self.assertEqual((tool["ccn"], tool["lines"]), (3, 3))
        self.assertEqual(rows[("routes.js", "app.get('/users') callback")]["ccn"], 2)
        self.assertIn("functions 4, file-scope code in 3 files (17 lines)", lines)

    def test_scattered_declarations_are_reported_at_their_lines(self):
        code, lines, data = self.run_on(dict(SCATTERED, **{"third_party/lib.cpp": SCATTERED["scattered.cpp"]}))
        self.assertEqual(code, 0, lines)
        self.assertEqual(self.findings(data, ("import-after-function", "import-in-function", "wildcard-import",
                                              "constant-after-function", "type-after-function",
                                              "code-between-functions", "extra-anonymous-namespace")), sorted([
            "scattered.py:2 wildcard-import",
            "scattered.py:9 import-after-function",
            "scattered.py:11 constant-after-function",
            "scattered.py:14 type-after-function",
            "scattered.py:18 code-between-functions",
            "scattered.py:24 import-in-function",
            "scattered.go:4 wildcard-import",
            "scattered.go:18 constant-after-function",
            "scattered.go:20 type-after-function",
            "scattered.js:7 import-after-function",
            "scattered.js:9 constant-after-function",
            "scattered.js:11 code-between-functions",
            "scattered.js:16 import-in-function",
            "scattered.ts:5 type-after-function",
            "scattered.ts:9 type-after-function",
            "scattered.php:6 import-after-function",
            "scattered.php:8 constant-after-function",
            "scattered.php:10 code-between-functions",
            "scattered.php:12 type-after-function",
            "scattered.php:15 import-in-function",
            "scattered.cpp:12 type-after-function",
            "scattered.cpp:16 constant-after-function",
            "scattered.cpp:18 extra-anonymous-namespace",
            "scattered.cpp:23 import-in-function",
            "scattered.cpp:33 constant-after-function",
            "scattered.cpp:37 type-after-function",
            "scattered.h:4 wildcard-import",
            "scattered.h:8 type-after-function",
            "scattered.c:3 type-after-function",
            "scattered.c:4 constant-after-function",
            "scattered.c:6 import-in-function",
        ]))
        self.assertIn("layout 31", lines)

    def test_ordered_files_and_language_idioms_count_zero(self):
        code, lines, data = self.run_on(dict(ORDERED, **{"gen/scattered.py": SCATTERED["scattered.py"]}),
                                        "--exclude", "/gen/")
        self.assertEqual(code, 0, lines)
        self.assertEqual(len(data["files"]), len(ORDERED))
        self.assertIn("layout 0", lines)

    def test_wraps_handlers_suppressions_and_escapes_are_counted(self):
        code, lines, data = self.run_on(HABITS)
        self.assertEqual(code, 0, lines)
        self.assertEqual(self.findings(data, ("early-wrap", "nested-ternary", "unbraced-body")), sorted([
            "habits.py:6 early-wrap", "habits.py:15 early-wrap", "habits.js:7 nested-ternary",
            "habits.php:9 unbraced-body"]))
        self.assertEqual(self.findings(data, ("silent-handler", "discarded-error")), sorted([
            "habits.py:19 silent-handler", "habits.js:4 silent-handler", "habits.js:6 silent-handler",
            "habits.php:5 silent-handler", "habits.php:7 discarded-error", "habits.go:7 silent-handler",
            "habits.go:9 discarded-error", "habits.cpp:5 silent-handler"]))
        self.assertEqual(self.findings(data, ("suppression",)), sorted([
            "habits.py:21 suppression", "habits.js:5 suppression", "habits.js:6 suppression", "habits.ts:3 suppression",
            "habits.php:7 suppression", "habits.go:9 suppression", "habits.cpp:1 suppression",
            "habits.cpp:7 suppression"]))
        self.assertEqual(self.findings(data, ("type-escape",)), sorted([
            "habits.py:13 type-escape", "habits.ts:1 type-escape", "habits.ts:2 type-escape", "habits.php:2 type-escape",
            "habits.go:5 type-escape", "habits.cpp:7 type-escape"]))
        self.assertIn("handlers 6, broad 3", lines)

    def test_width_decides_what_counts_as_an_early_wrap(self):
        code, lines, data = self.run_on({"habits.py": HABITS["habits.py"]}, "--width", "24")
        self.assertEqual(code, 0, lines)
        self.assertEqual(self.findings(data, ("early-wrap",)), [])
        self.assertEqual(self.findings(data, ("wide-line",)),
                         ["habits.py:10 wide-line", "habits.py:21 wide-line", "habits.py:3 wide-line"])

    def test_each_language_measures_against_its_own_width(self):
        files = {"wide.js": "const text = '%s';\n" % ("x" * 75), "wide.py": "TEXT = '%s'\n" % ("x" * 85),
                 "wide.php": "<?php\n$text = '%s';\n" % ("x" * 85),
                 "wide.go": "package main\n\nvar text = \"%s\"\n" % ("x" * 100)}
        code, lines, data = self.run_on(files)
        self.assertEqual(code, 0, lines)
        self.assertEqual(self.findings(data, ("wide-line",)), ["wide.js:1 wide-line", "wide.py:1 wide-line"])
        self.assertIn("files 4 (go 1, javascript 1, php 1, python 1), width go 120, js 80, php 120, python 88", lines)
        code, lines, data = self.run_on(files, "--width", "js=100", "--width", "php=80")
        self.assertEqual(self.findings(data, ("wide-line",)), ["wide.php:2 wide-line", "wide.py:1 wide-line"])
        code, lines, data = self.run_on(files, "--width", "ruby=100")
        self.assertEqual(code, 2, lines)

    def test_names_and_files_nothing_mentions_are_listed(self):
        extra = {"node_modules/dep/index.js": "function dead() {}\n", "static/app.min.js": "function packed(){}\n"}
        code, lines, data = self.run_on(dict(REFERENCES, **extra))
        self.assertEqual(code, 0, lines)
        self.assertEqual([(os.path.basename(row["path"]), row["name"]) for row in data["unreferenced_names"]],
                         [("lib.py", "unused_helper")])
        self.assertEqual(sorted(os.path.basename(path) for path in data["unreferenced_files"]), ["app.py", "style.css"])
        self.assertIn("excluded as generated or minified 1: ./static/app.min.js", lines)

    def test_a_header_is_c_until_the_tree_holds_cpp(self):
        files = {"api.h": "static inline int narrow(long v) { return (int)v; }\n",
                 "api.c": "#include \"api.h\"\nint entry(void) { return narrow(1); }\n"}
        code, lines, data = self.run_on(files)
        self.assertEqual(code, 0, lines)
        self.assertEqual((sorted(row["language"] for row in data["files"]), self.findings(data, ("type-escape",))),
                         (["c", "c"], []))
        code, lines, data = self.run_on(dict(files, **{"tool.cpp": "int tool() { return 1; }\n"}))
        self.assertEqual(self.findings(data, ("type-escape",)), ["api.h:1 type-escape"])

    def test_a_reader_that_stops_early_still_gets_the_json(self):
        source = "".join("def wide_%d(a, b, c, d, e):\n    return a\n\n\n" % index for index in range(3000))
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "wide.py"), "w", encoding="utf-8", newline="\n") as handle:
                handle.write(source)
            p = subprocess.Popen([sys.executable, SCRIPT, ".", "--top", "5000", "--json", "out.json"], cwd=tmp,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            first = p.stdout.readline()
            p.stdout.close()
            errors = p.stderr.read()
            p.stderr.close()
            code = p.wait(timeout=60)
            with open(os.path.join(tmp, "out.json"), encoding="utf-8") as handle:
                data = json.load(handle)
        self.assertEqual((first.strip(), code, errors), ("files 1 (python 1), width python 88", 0, ""))
        self.assertEqual(len(data["functions"]), 3000)

    def test_no_source_files_is_not_a_measurement(self):
        code, lines, data = self.run_on({"docs/readme.txt": "nothing to parse\n"})
        self.assertEqual(code, 2, lines)
        message = "ERROR no C, C++, PHP, JavaScript, TypeScript, Python or Go files under the given paths"
        self.assertEqual(lines, [message])


if __name__ == "__main__":
    unittest.main()

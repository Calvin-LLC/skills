import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "skills", "deslop", "scripts", "cpp_layout.py")

SCATTERED_SOURCE = """#include "scattered.h"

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
    using std::swap;
    using namespace std::chrono_literals;
    local_alias y = x;
    return second_helper() + y;
}

#define X(name) int name();
X(a)
#undef X

enum class late_enum { one, two };

}
"""

SCATTERED_HEADER = """#ifndef SCATTERED_H
#define SCATTERED_H
#include <string>
using namespace std;
namespace app {
struct early { int a; };
inline int inl(int x) { return x; }
class after_inline { public: int m() { return 1; } };
}
#endif
"""

SCATTERED_C = """#include <stdint.h>
static int leaf(int x) { return x; }
typedef struct { int a; } late_c;
#define LATE_C 1
int entry(void) { late_c v = { LATE_C }; return leaf(v.a); }
"""

ORDERED_SOURCE = """#include "ordered.h"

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
    enum class color { red };
    using enum color;
    using std::swap;
    return width({0, ms}) / per_tick;
}

struct forward_only;
"""

ORDERED_HEADER = """#ifndef ORDERED_H
#define ORDERED_H
#include <cstdint>
namespace app {
struct options { int a; };
class reader { public: int get() { return 1; } };
std::uint32_t ticks(std::uint32_t ms);
}
#endif
"""


@unittest.skipUnless(importlib.util.find_spec("ast_grep_py"), "ast-grep-py is not installed")
class CppLayoutCase(unittest.TestCase):
    def run_on(self, files, *args):
        with tempfile.TemporaryDirectory() as tmp:
            for rel, text in files.items():
                full = os.path.join(tmp, *rel.split("/"))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
            p = subprocess.run([sys.executable, SCRIPT, ".", *args], cwd=tmp, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, universal_newlines=True)
        return p.returncode, p.stdout.splitlines()

    def test_scattered_declarations_are_reported_at_their_lines(self):
        code, lines = self.run_on({"src/scattered.cpp": SCATTERED_SOURCE, "src/scattered.h": SCATTERED_HEADER,
                                   "src/scattered.c": SCATTERED_C, "third_party/lib.cpp": SCATTERED_SOURCE})
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines, [
            "./src/scattered.c:3: type-after-function",
            "./src/scattered.c:4: define-after-function",
            "./src/scattered.cpp:12: type-after-function",
            "./src/scattered.cpp:16: define-after-function",
            "./src/scattered.cpp:18: extra-anonymous-namespace",
            "./src/scattered.cpp:23: using-in-function",
            "./src/scattered.cpp:24: using-in-function",
            "./src/scattered.cpp:35: type-after-function",
            "./src/scattered.h:4: using-namespace-in-header",
            "./src/scattered.h:8: type-after-function",
            "files 3",
            "type-after-function 4",
            "define-after-function 2",
            "extra-anonymous-namespace 1",
            "using-namespace-in-header 1",
            "using-in-function 2",
        ])

    def test_ordered_files_and_allowed_idioms_count_zero(self):
        code, lines = self.run_on({"src/ordered.cpp": ORDERED_SOURCE, "src/ordered.h": ORDERED_HEADER,
                                   "src/gen/scattered.cpp": SCATTERED_SOURCE}, "--exclude", "/gen/")
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines, ["files 2", "type-after-function 0", "define-after-function 0",
                                 "extra-anonymous-namespace 0", "using-namespace-in-header 0", "using-in-function 0"])

    def test_no_source_files_is_not_a_measurement(self):
        code, lines = self.run_on({"docs/readme.txt": "nothing to parse\n"})
        self.assertEqual(code, 2, lines)
        self.assertEqual(lines, ["ERROR no C or C++ files under the given paths"])


if __name__ == "__main__":
    unittest.main()

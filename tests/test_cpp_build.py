import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "skills"
    / "cpp-build"
    / "scripts"
    / "check_includes.py"
)


def run_checker(root: Path, extra_args=None):
    cmd = [sys.executable, "-B", str(SCRIPT), "--root", str(root)]
    if extra_args:
        cmd.extend(extra_args)
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


BASE_CONFIG = {
    "ban_parent_escape": True,
    "layers": {
        "core": ["src/core"],
        "platform": ["src/platform"],
        "app": ["src/app"],
    },
    "forbidden": [
        ["core", "platform"],
        ["core", "app"],
    ],
    "quarantined_headers": [
        {
            "headers": ["windows.h", "winsock2.h"],
            "allowed_dirs": ["src/platform"],
        }
    ],
}


class TestCppBuildCheckIncludes(unittest.TestCase):
    def test_clean_repo_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_file(root / "cpp-boundaries.json", json.dumps(BASE_CONFIG))
            write_file(root / "src/core/include/math.h", "int add(int a, int b);\n")
            write_file(root / "src/core/math.cpp", '#include "include/math.h"\n')
            write_file(root / "src/platform/win.cpp", "#include <Windows.h>\n")
            write_file(root / "src/app/main.cpp", '#include "../core/include/math.h"\n')

            cfg = dict(BASE_CONFIG)
            cfg["ban_parent_escape"] = False
            write_file(root / "cpp-boundaries.json", json.dumps(cfg))

            res = run_checker(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("PASS cpp-build:", res.stdout)

    def test_forbidden_cross_layer_include_fails_with_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = dict(BASE_CONFIG)
            cfg["ban_parent_escape"] = False
            write_file(root / "cpp-boundaries.json", json.dumps(cfg))
            write_file(root / "src/platform/win.h", "void init();\n")
            write_file(
                root / "src/core/engine.cpp",
                'int x = 0;\n#include "../platform/win.h"\n',
            )

            res = run_checker(root)
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("src/core/engine.cpp:2", res.stdout)
            self.assertIn("forbidden_layer", res.stdout)
            self.assertIn("FAIL cpp-build:", res.stdout)

    def test_parent_escape_fails_and_intra_subsystem_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_file(root / "cpp-boundaries.json", json.dumps(BASE_CONFIG))
            write_file(root / "src/core/include/types.h", "struct A {};\n")
            write_file(root / "src/core/sub/impl.cpp", '#include "../include/types.h"\n')

            res_ok = run_checker(root)
            self.assertEqual(res_ok.returncode, 0, res_ok.stdout + res_ok.stderr)

            write_file(root / "src/other.h", "struct B {};\n")
            write_file(root / "src/core/bad.cpp", '#include "../other.h"\n')
            res_bad = run_checker(root)
            self.assertEqual(res_bad.returncode, 1, res_bad.stdout + res_bad.stderr)
            self.assertIn("src/core/bad.cpp:1", res_bad.stdout)
            self.assertIn("parent_escape", res_bad.stdout)

    def test_quarantined_header_case_insensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_file(root / "cpp-boundaries.json", json.dumps(BASE_CONFIG))
            write_file(root / "src/platform/ok.cpp", "#include <WINDOWS.H>\n")
            write_file(root / "src/core/bad.cpp", "#include <Windows.h>\n")

            res = run_checker(root)
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("src/core/bad.cpp:1", res.stdout)
            self.assertIn("quarantined_header", res.stdout)
            self.assertNotIn("src/platform/ok.cpp", res.stdout)

    def test_commented_out_include_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_file(root / "cpp-boundaries.json", json.dumps(BASE_CONFIG))
            write_file(
                root / "src/core/comments.cpp",
                '// #include <Windows.h>\n/*\n#include "../platform/win.h"\n*/\nint ok = 1;\n',
            )

            res = run_checker(root)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("PASS cpp-build:", res.stdout)

    def test_msvc_source_dependencies_transitive_leaks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deps = root / "deps"
            deps.mkdir()
            write_file(root / "cpp-boundaries.json", json.dumps(BASE_CONFIG))
            write_file(root / "src/core/engine.cpp", "int main_core() { return 0; }\n")
            write_file(root / "src/platform/win.h", "void p();\n")
            write_file(root / "src/platform/ok.cpp", "void ok() {}\n")

            bad_dep = {
                "Data": {
                    "Source": str((root / "src/core/engine.cpp").resolve()),
                    "Includes": [
                        "C:\\Program Files (x86)\\Windows Kits\\10\\Include\\um\\Windows.h",
                        str((root / "src/platform/win.h").resolve()),
                    ],
                }
            }
            ok_dep = {
                "Data": {
                    "Source": str((root / "src/platform/ok.cpp").resolve()),
                    "Includes": [
                        "C:\\Program Files (x86)\\Windows Kits\\10\\Include\\um\\windows.h",
                    ],
                }
            }
            write_file(deps / "engine.json", json.dumps(bad_dep))
            write_file(deps / "ok.json", json.dumps(ok_dep))

            res = run_checker(root, ["--deps-dir", str(deps)])
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("deps:quarantined_header", res.stdout)
            self.assertIn("deps:forbidden_layer", res.stdout)
            self.assertNotIn("src/platform/ok.cpp", res.stdout)


if __name__ == "__main__":
    unittest.main()

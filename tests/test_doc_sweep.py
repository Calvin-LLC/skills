import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DOC_SWEEP = Path(__file__).resolve().parents[1] / "skills" / "technical-writing" / "scripts" / "doc_sweep.py"


class DocSweepTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skills-doc-sweep-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in (
            "claude/CLAUDE.md",
            ".github/workflows/checks.yml",
            "skills/technical-writing/scripts/doc_sweep.py",
        ):
            target = self.tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("ok\n", encoding="utf-8")

    def run_sweep(self, doc_path):
        return subprocess.run(
            [sys.executable, str(DOC_SWEEP), "--root", str(self.tmp), str(doc_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_resolves_nested_and_dotfile_paths_cross_platform(self):
        doc = self.tmp / "README.md"
        doc.write_text(
            "See `claude/CLAUDE.md`, `.github/workflows/checks.yml`, `./claude/CLAUDE.md`, and `scripts/doc_sweep.py`.\n",
            encoding="utf-8",
        )
        proc = self.run_sweep(doc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("doc sweep clean: 1 files", proc.stdout)

    def test_flags_missing_nested_path(self):
        doc = self.tmp / "README.md"
        doc.write_text("Missing `claude/NOPE.md`.\n", encoding="utf-8")
        proc = self.run_sweep(doc)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("path not found: claude/NOPE.md", proc.stdout)


if __name__ == "__main__":
    unittest.main()

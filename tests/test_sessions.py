import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SESSIONS = Path(__file__).resolve().parents[1] / "skills" / "recall" / "scripts" / "sessions.py"


class AntigravitySessionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skills-agy-sessions-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        self.agy = self.home / ".gemini" / "antigravity-cli"
        self.brain = self.agy / "brain"
        self.brain.mkdir(parents=True)
        self.repo_path = (self.tmp / "my repo").resolve()
        self.repo_path.mkdir()
        self.make_db()
        self.make_transcript(
            "root-1",
            [
                {
                    "step_index": 0,
                    "type": "USER_INPUT",
                    "source": "USER_EXPLICIT",
                    "created_at": "2026-12-18T10:00:00Z",
                    "content": "<USER_REQUEST>\n/repo-retro\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nnow\n</ADDITIONAL_METADATA>",
                },
                {
                    "step_index": 1,
                    "type": "PLANNER_RESPONSE",
                    "source": "MODEL",
                    "created_at": "2026-12-18T10:00:01Z",
                    "content": "",
                    "tool_calls": [
                        {"name": "read_file", "args": {"Path": json.dumps(str(self.repo_path / "README.md"))}},
                        {"name": "run_command", "args": {"CommandLine": json.dumps("git status")}},
                    ],
                },
                {
                    "step_index": 2,
                    "type": "GENERIC",
                    "source": "MODEL",
                    "status": "DONE",
                    "created_at": "2026-12-18T10:00:02Z",
                    "content": "hello readme",
                },
                {
                    "step_index": 3,
                    "type": "GENERIC",
                    "source": "MODEL",
                    "status": "DONE",
                    "exit_code": 1,
                    "created_at": "2026-12-18T10:00:03Z",
                    "content": "fatal: not a git repo",
                },
                {
                    "step_index": 4,
                    "type": "PLANNER_RESPONSE",
                    "source": "MODEL",
                    "created_at": "2026-12-18T10:00:04Z",
                    "content": "All done.",
                },
            ],
        )
        self.make_transcript(
            "child-1",
            [
                {
                    "step_index": 0,
                    "type": "PLANNER_RESPONSE",
                    "source": "MODEL",
                    "created_at": "2026-12-18T10:00:05Z",
                    "content": "Subagent finished.",
                }
            ],
        )
        self.make_transcript(
            "history-only",
            [
                {
                    "step_index": 0,
                    "type": "USER_INPUT",
                    "source": "USER_EXPLICIT",
                    "created_at": "2026-12-18T10:01:00Z",
                    "content": "<USER_REQUEST>\nplain question\n</USER_REQUEST>",
                }
            ],
        )
        (self.agy / "history.jsonl").write_text(
            json.dumps({"conversationId": "history-only", "workspace": str(self.repo_path)}) + "\n",
            encoding="utf-8",
        )

    def make_db(self):
        con = sqlite3.connect(self.agy / "conversation_summaries.db")
        con.execute(
            "CREATE TABLE conversation_summaries ("
            "conversation_id TEXT PRIMARY KEY, workspace_uris TEXT NOT NULL, parent_conversation_id TEXT NOT NULL)"
        )
        con.execute("CREATE TABLE conversation_parents (conversation_id TEXT PRIMARY KEY, parent_id TEXT NOT NULL)")
        uri = self.repo_path.as_uri()
        con.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?)",
            ("root-1", json.dumps([uri]), ""),
        )
        con.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?)",
            ("child-1", "[]", "root-1"),
        )
        con.commit()
        con.close()

    def make_transcript(self, sid, rows):
        logs = self.brain / sid / ".system_generated" / "logs"
        logs.mkdir(parents=True)
        (logs / "transcript.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def run_sessions(self, *args):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PYTHONIOENCODING="utf-8")
        proc = subprocess.run([sys.executable, str(SESSIONS), *args], capture_output=True, text=True,
                              encoding="utf-8", env=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]

    def test_sources_list_prompts_calls_and_children(self):
        sources = self.run_sessions("sources")
        self.assertEqual([s["harness"] for s in sources], ["antigravity"])
        self.assertEqual(sources[0]["sessions"], 3)

        listed = self.run_sessions("list", "--cwd", str(self.repo_path), "--days", "30", "--limit", "0")
        self.assertEqual({row["session"] for row in listed}, {"root-1", "history-only"})

        with_children = self.run_sessions("list", "--session", "root-1", "--children")
        by_id = {row["session"]: row for row in with_children}
        self.assertEqual(set(by_id), {"root-1", "child-1"})
        self.assertTrue(by_id["child-1"]["child"])
        self.assertEqual(by_id["child-1"]["parent"], "root-1")
        self.assertEqual(os.path.normcase(os.path.abspath(by_id["child-1"]["cwd"])),
                         os.path.normcase(os.path.abspath(str(self.repo_path))))

        prompts = self.run_sessions("prompts", "--session", "root-1")
        self.assertEqual([p["text"] for p in prompts], ["/repo-retro"])

        calls = self.run_sessions("calls", "--session", "root-1")
        self.assertEqual([(c["kind"], c["tool"], c["id"], c["error"]) for c in calls], [
            ("call", "read_file", "1:0", False),
            ("call", "run_command", "1:1", False),
            ("result", "read_file", "1:0", False),
            ("result", "run_command", "1:1", True),
        ])
        read_args = json.loads(calls[0]["text"])
        self.assertEqual(read_args["Path"], str(self.repo_path / "README.md"))


if __name__ == "__main__":
    unittest.main()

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
        env = dict(
            os.environ,
            HOME=str(self.home),
            USERPROFILE=str(self.home),
            APPDATA=str(self.home / "AppData" / "Roaming"),
            XDG_CONFIG_HOME=str(self.home / ".config"),
            PYTHONIOENCODING="utf-8",
        )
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

    def test_orca_agy_sessions_and_multi_workspace_uris(self):
        orca_bucket = self.home / "AppData" / "Roaming" / "orca" / "agy-sessions" / "sess-bucket-1"
        orca_brain = orca_bucket / "brain"
        orca_brain.mkdir(parents=True)
        scratch_dir = (self.home / "AppData" / "Roaming" / "orca" / "chat-scratch" / "sess-bucket-1").resolve()
        scratch_dir.mkdir(parents=True)
        second_repo = (self.tmp / "second-repo").resolve()
        second_repo.mkdir()

        con = sqlite3.connect(orca_bucket / "conversation_summaries.db")
        con.execute(
            "CREATE TABLE conversation_summaries ("
            "conversation_id TEXT PRIMARY KEY, workspace_uris TEXT NOT NULL, parent_conversation_id TEXT NOT NULL)"
        )
        con.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?)",
            ("orca-root", json.dumps([scratch_dir.as_uri(), self.repo_path.as_uri(), second_repo.as_uri()]), ""),
        )
        con.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?)",
            ("orca-child", "[]", "orca-root"),
        )
        con.commit()
        con.close()

        for sid, text in (("orca-root", "hello from orca"), ("orca-child", "child reply")):
            logs = orca_brain / sid / ".system_generated" / "logs"
            logs.mkdir(parents=True)
            (logs / "transcript.jsonl").write_text(
                json.dumps({
                    "step_index": 0,
                    "type": "USER_INPUT",
                    "source": "USER_EXPLICIT",
                    "created_at": "2026-12-19T12:00:00Z",
                    "content": "<USER_REQUEST>\n%s\n</USER_REQUEST>" % text,
                }) + "\n",
                encoding="utf-8",
            )

        sources = self.run_sessions("sources")
        self.assertEqual(len(sources), 2)
        self.assertEqual(sum(s["sessions"] for s in sources), 5)

        unfiltered = {row["session"]: row for row in self.run_sessions("list", "--days", "30", "--limit", "0")}
        self.assertIn("orca-root", unfiltered)
        self.assertEqual(
            os.path.normcase(os.path.abspath(unfiltered["orca-root"]["cwd"])),
            os.path.normcase(os.path.abspath(str(self.repo_path))),
        )

        by_repo = self.run_sessions("list", "--cwd", str(self.repo_path), "--days", "30", "--limit", "0")
        self.assertIn("orca-root", {row["session"] for row in by_repo})

        by_second = self.run_sessions("list", "--cwd", str(second_repo), "--days", "30", "--limit", "0")
        self.assertEqual([row["session"] for row in by_second], ["orca-root"])
        self.assertEqual(
            os.path.normcase(os.path.abspath(by_second[0]["cwd"])),
            os.path.normcase(os.path.abspath(str(second_repo))),
        )

        by_second_children = self.run_sessions("list", "--cwd", str(second_repo), "--days", "30", "--limit", "0", "--children")
        self.assertEqual({row["session"] for row in by_second_children}, {"orca-root", "orca-child"})


if __name__ == "__main__":
    unittest.main()

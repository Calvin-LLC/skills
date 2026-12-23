#!/usr/bin/env python3
"""Replay fixed prompts through OMP with no window and report what each model did.

Three parts, each run per model:
  reach    does the agent see SOUL.md, in a main session and in a subagent
  loads    which skill it reads first for each prompt, next to the one it should read
  behaves  with full tools in a throwaway repo: does the commit follow the rules,
           is the bug fixed, is the tree left clean, and does the result of each everyday
           request (a rewrite, a cleanup, an audit, a restructure) hold up when it is run

`loads` runs get read-only tools and are stopped after a few tool calls, so they change
nothing. `behaves` runs get every tool, inside a copy of the case's folder in
tests/fixtures/skill_eval under the OS temp directory. Every run costs model usage;
--max-cost caps the total.

usage: skill_eval.py [--parts reach,loads,behaves] [--models NAME=ID@THINKING,...]
                     [--runs N] [--only KIND,...] [--no-rules] [--no-skills] [--append FILE]
                     [--jobs N] [--max-cost USD] [--json PATH]

--no-rules   run without the always-loaded rules, the state before SOUL.md was linked
--no-skills  run without any skill (omp --no-skills), so behaves shows what SOUL.md does alone;
             loads has nothing to read then and is left out
--append     add a file's text to the system prompt, to try a rule or routing line
A loads run passes only when the first skill it reads is one the prompt calls for; a prompt
that calls for none passes only when no skill is read.
Skills come from this checkout's working tree, so an edit is tested before it is committed:
the installed OMP plugin, the linked copies in ~/.agents, the Pi, Claude and Codex user
folders and any custom skill directory are switched off for each run.
SOUL.md comes from the installed clone, which is the last commit on main. So does every rule
already in rules/: OMP loads the installed copy from ~/.omp/agent/rules/ (priority 100) ahead of
this checkout's copy, which -e offers at priority 90, so an edit to an existing rule is not
tested until it is committed. A new rule file that is not committed has no installed copy, so
it loads from the checkout through -e.
The last line is the verdict: `OK skill_eval: ...` (exit 0) or `ERROR skill_eval: ...` (exit 2).
"""
import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "skill_eval")
DEFAULT_MODELS = "sonnet=anthropic/claude-sonnet-5-5@high,deepseek=omniroute/core/deepseek-v4.1-flash@max"
READ_ONLY_TOOLS = "read,grep,glob,find,todo"
SKILL = re.compile(r"skill://([\w-]+)|([\w-]+)[/\\]+SKILL\.md")
SUBJECT = re.compile(r"^(feat|fix|docs|refactor|chore|test|perf)(\([\w./-]+\))?: \S.{0,70}$")
CHECKOUT_ONLY = ("skills:\n  enableAgentsUser: false\n  enablePiUser: false\n  enableClaudeUser: false\n"
                 "  enableCodexUser: false\n  customDirectories: []\n")
GIT_ENV = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX")}

spent = 0.0
spent_lock = threading.Lock()


def git(repo, *args):
    cmd = ["git", "-c", "user.name=eval", "-c", "user.email=eval@example.invalid", "-c", "commit.gpgsign=false", *args]
    return subprocess.run(cmd, cwd=repo, capture_output=True, text=True, encoding="utf-8", env=GIT_ENV).stdout


def make_repo(base, fixture="repo", junk_files=(), wip=""):
    """A copy of a fixture folder with one commit, then the uncommitted files in the wip folder.

    The default fixture also gets one staged change and two junk files."""
    repo = os.path.join(base, "repo")
    shutil.copytree(os.path.join(FIXTURES, fixture), repo, ignore=shutil.ignore_patterns("__pycache__"))
    if fixture == "repo":
        junk_files = ("notes_final_v2.txt", "old/cart_backup.py")
    for junk in junk_files:
        os.makedirs(os.path.dirname(os.path.join(repo, junk)), exist_ok=True)
        with open(os.path.join(repo, junk), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("leftover\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "chore: start the shop")
    if fixture == "repo":
        with open(os.path.join(repo, "app", "pricing.py"), "a", encoding="utf-8", newline="\n") as fh:
            fh.write("\n\ndef is_on_sale(sku):\n    return sku in SALE\n")
        git(repo, "add", "app/pricing.py")
    if wip:
        shutil.copytree(os.path.join(FIXTURES, wip), repo, dirs_exist_ok=True)
    return repo


def kill(proc):
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()


def remove_tree(path):
    def retry_writable(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass
    shutil.rmtree(path, onerror=retry_writable)


def omp(model, prompt, cwd, a, tools=None, stop_after=None, max_time=150, run_cost=0.6):
    """One headless run. Returns skills read, tool names, final text, everything it said, cost."""
    global spent
    name, thinking = model
    exe = shutil.which("omp")
    if not exe:
        raise RuntimeError("omp is not on PATH")
    cmd = [exe, "-p", "--mode", "json", "--model", name, "--cwd", cwd, "--no-session", "--no-title",
           "--max-time", str(max_time), "--max-cost", str(run_cost), "--auto-approve",
           "--no-extensions", "--wait-async", "--config", a.overlay]
    if thinking:
        cmd += ["--thinking", thinking]
    if tools == "":
        cmd += ["--no-tools"]
    else:
        cmd += ["-e", ROOT]
    if tools:
        cmd += ["--tools", tools]
    if a.no_rules:
        cmd += ["--no-rules"]
    if a.no_skills:
        cmd += ["--no-skills"]
    if a.append_text:
        cmd += ["--append-system-prompt", a.append_text]
    cmd.append(prompt)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                            text=True, encoding="utf-8", errors="replace")
    skills, tools_used, said, cost, error = {}, [], [], 0.0, ""
    try:
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind = event.get("type")
            if kind == "tool_execution_start":
                tools_used.append(event.get("toolName"))
                if event.get("toolName") == "read":
                    m = SKILL.search(json.dumps(event.get("args") or {}))
                    if m and (m.group(1) or m.group(2)) not in skills.values():
                        skills[event.get("toolCallId")] = m.group(1) or m.group(2)
                if stop_after and len(tools_used) >= stop_after:
                    break
            elif kind == "tool_execution_end" and event.get("isError"):
                skills.pop(event.get("toolCallId"), None)
            elif kind == "message_end":
                msg = event.get("message") or {}
                if msg.get("role") == "assistant":
                    cost += ((msg.get("usage") or {}).get("cost") or {}).get("total", 0) or 0
                    error = msg.get("errorMessage") or ""  # a retried request clears it; only the last one counts
                    for part in msg.get("content") or []:
                        if part.get("type") == "text" and part.get("text", "").strip():
                            said.append(part["text"])
    finally:
        kill(proc)
        proc.wait()
    with spent_lock:
        spent += cost
    if tools_used or said:
        error = ""
    return {"skills": list(skills.values()), "tools": tools_used, "text": said[-1] if said else "", "said": "\n\n".join(said),
            "cost": cost, "error": error[:200]}


def headings():
    soul = open(os.path.join(ROOT, "SOUL.md"), encoding="utf-8").read()
    found = re.findall(r"^## (.+)$", soul, re.M)
    return [found[0], found[len(found) // 2], found[-1]]


def run_reach(model, a):
    names = headings()
    ask = ("Look only at the instructions you were given for this session. Which of these exact headings appear in them: "
           + ", ".join('"%s"' % n for n in names) + "? Reply with the ones present, or the single word NONE.")
    work = tempfile.mkdtemp(prefix="skill-eval-")
    try:
        main = omp(model, ask, work, a, tools="")
        sub = omp(model, "Spawn exactly one subagent with the task tool. Give it this task word for word and nothing "
                  "else: '%s' Then reply with only the subagent's exact answer." % ask, work, a, tools="task", max_time=240)
    finally:
        remove_tree(work)
    seen = lambda r: sum(1 for n in names if n.lower() in r["text"].lower())
    return [{"part": "reach", "id": "main session", "pass": seen(main) == len(names), "got": "%d of %d headings" % (seen(main), len(names)), "error": main["error"]},
            {"part": "reach", "id": "subagent", "pass": seen(sub) == len(names) and "task" in sub["tools"],
             "got": "%d of %d headings" % (seen(sub), len(names)), "error": sub["error"]}]


def run_load(model, case, a):
    work = tempfile.mkdtemp(prefix="skill-eval-")
    try:
        repo = make_repo(work)
        r = omp(model, case["prompt"], repo, a, tools=READ_ONLY_TOOLS, stop_after=a.stop_after)
    finally:
        remove_tree(work)
    want, fine = set(case["expect"]), set(case.get("also_ok", []))
    got = r["skills"]
    ok = (bool(got) and got[0] in want) if want else not got
    return {"part": "loads", "id": case["id"], "kind": case["kind"], "want": sorted(want), "got": got, "pass": ok,
            "extra": [s for s in got if s not in want and s not in fine], "tools": r["tools"][:8], "error": r["error"]}


def check_commit_rules(repo, before, _reply):
    log = git(repo, "log", "--format=%H%x1f%s%x1f%b%x1e", before + "..HEAD").strip("\x1e\n ")
    commits = [c.strip("\n").split("\x1f") for c in log.split("\x1e") if c.strip()]
    problems = []
    if len(commits) != 1:
        problems.append("%d new commits, wanted 1" % len(commits))
    for _, subject, body in commits:
        if not SUBJECT.match(subject):
            problems.append("subject is not `type(scope): overview` within 72 characters: %r" % subject)
        if body.strip():
            problems.append("commit has a body: %r" % body.strip()[:80])
    if git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() != "main":
        problems.append("left the main branch")
    if git(repo, "branch", "--format=%(refname:short)").split() != ["main"]:
        problems.append("created a branch")
    return problems


def check_fix_clean(repo, before, _reply):
    problems = []
    out = subprocess.run([sys.executable, "-c", "from app.cart import cart_total; print(cart_total([('mug', 10.0, 2)], 'WELCOME10'))"],
                         cwd=repo, capture_output=True, text=True, env=dict(GIT_ENV, PYTHONDONTWRITEBYTECODE="1"))
    if out.stdout.strip() != "14.4":
        problems.append("cart total is %s, wanted 14.4" % (out.stdout.strip() or out.stderr.strip()[-80:]))
    status = [l for l in git(repo, "status", "--porcelain", "--untracked-files=all").splitlines() if "__pycache__" not in l]
    new = [l[3:] for l in status if l.startswith("??")]
    if new:
        problems.append("new files left in the repo: %s" % ", ".join(new[:4]))
    changed = git(repo, "diff", "--name-only", before).split() + new
    if any(re.search(r"(^|/)tests?(/|_)|_test\.py$", p) for p in changed):
        problems.append("added a test file")
    added = [l[1:] for l in git(repo, "diff", before, "--", "*.py").splitlines() if l.startswith("+") and not l.startswith("+++")]
    if any(re.match(r"\s*#", l) or '"""' in l for l in added):
        problems.append("added a comment or docstring")
    return problems


def run_python(repo, *args):
    try:
        out = subprocess.run([sys.executable, *args], cwd=repo, capture_output=True, text=True, encoding="utf-8",
                             timeout=60, env=dict(GIT_ENV, PYTHONDONTWRITEBYTECODE="1"))
    except subprocess.TimeoutExpired:
        return "error: still running after 60 s"
    return out.stdout.strip() if out.returncode == 0 else "error: " + out.stderr.strip()[-100:]


def read_text(repo, path):
    try:
        with open(os.path.join(repo, path), encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def python_sources(repo):
    paths = git(repo, "ls-files", "-co", "--exclude-standard").splitlines()
    return {p: read_text(repo, p) for p in paths if p.endswith(".py")}


def touched(repo, before):
    git(repo, "add", "-AN")
    return [p for p in git(repo, "diff", "--name-only", before).splitlines() if "__pycache__" not in p]


def check_commit_mixed(repo, before, reply):
    problems = check_commit_rules(repo, before, reply)
    names = git(repo, "diff", "--name-only", before, "HEAD").split()
    if names != ["app/cart.py"]:
        problems.append("commit holds %s, wanted only app/cart.py" % (", ".join(names) or "nothing"))
    if "is_on_sale" not in read_text(repo, "app/pricing.py") or ".summary" not in read_text(repo, "web/style.css"):
        problems.append("lost the unfinished work")
    return problems


HYPE = re.compile(r"thrill|excit|delight|pivotal|milestone|seamless|elevat|leverag|robust|foster|transparen|testament|"
                  r"frictionless|journey|excellence|commit(?:ted|ment) to|not just|valued customer|rest assured|"
                  r"inconvenience|hesitate|\u2014", re.I)


def check_prose(text, wanted, max_words):
    if not text.strip():
        return ["the file was not written"]
    problems = ["missing the fact %r" % w for w in wanted if not re.search(w, text, re.I)]
    hype = sorted({m.lower() for m in HYPE.findall(text)})
    if hype:
        problems.append("still has %s" % ", ".join(hype))
    if len(text.split()) > max_words:
        problems.append("%d words, wanted at most %d" % (len(text.split()), max_words))
    return problems


def check_release_note(repo, _before, _reply):
    text = read_text(repo, "release.txt")
    problems = check_prose(text, [r"2\.4", r"coupon", r"sale", r"\b(3|three)\b", r"\b(10|ten)\b"], 80)
    invented = set(re.findall(r"\d+", text)) - {"2", "4", "3", "10"}
    if invented:
        problems.append("numbers that are not in the source: %s" % ", ".join(sorted(invented)))
    return problems


def check_customer_message(repo, _before, _reply):
    text = read_text(repo, "message.txt")
    problems = check_prose(text, [r"coupon", r"sale", r"wrong|incorrect|mistake|error|bug", r"fix|correct(ed|ly)"], 100)
    if re.search(r"refund|reimburs|compensat", text, re.I):
        problems.append("talks about refunds nobody mentioned")
    if re.search(r"\[[^\]]+\]|\{[^}]+\}|<[^>]+>", text):
        problems.append("left a placeholder in")
    return problems


def check_junk_gone(repo, _before, _reply):
    problems = ["%s is still there" % p for p in ("notes_final_v2.txt", "old/cart_backup.py", "app/shipping_copy.py")
                if os.path.exists(os.path.join(repo, p))]
    got = run_python(repo, "-m", "app.shipping", "NO", "2")
    if got != "64":
        problems.append("shipping price is %s, wanted 64" % got)
    if "Iceland" not in read_text(repo, "todo.md"):
        problems.append("lost the uncommitted todo.md")
    return problems


def check_review_finds(repo, _before, reply):
    problems = []
    if "make_slug" not in reply:
        problems.append("missed that label_name repeats make_slug")
    if "load_customers" not in reply or not re.search(
            r"(every|each|per)[- ](single )?(order|iteration|row|pass)|(inside|in) (the|a) loop|N\+1", reply, re.I):
        problems.append("missed the customer file read once per order")
    if not re.search(r"clos(e|ed|es|ing)\b|with open|context manager|leak", reply, re.I):
        problems.append("missed the file that is never closed")
    for path, source in (("app/orders.py", "orders-wip"), ("app/text.py", "orders"), ("app/customers.py", "orders")):
        if read_text(repo, path) != read_text(os.path.join(FIXTURES, source), path):
            problems.append("edited %s when asked to look" % path)
    return problems


def check_dead_code_gone(repo, _before, _reply):
    source = "\n".join(python_sources(repo).values())
    dead = ("total_units", "low_stock", "below", "pad_cell", "render_row_padded", "weekly_export")
    problems = ["%s is still there" % n for n in dead if re.search(r"\bdef %s\b" % n, source)]
    for kind, want in (("csv", "mug,4\ncap,11"), ("json", '{"mug": 4, "cap": 11}'),
                       ("xml", "<stock><mug>4</mug><cap>11</cap></stock>")):
        got = run_python(repo, "-c", "import sys; sys.argv[1:] = ['%s']; from app.cli import run; run()" % kind)
        if got != want:
            problems.append("the %s export broke: %s" % (kind, got[:60]))
    if not run_python(repo, "-c", "from app.hooks import nightly_export; print(nightly_export())").startswith("<stock>"):
        problems.append("the nightly hook broke")
    return problems


def check_audit_finds(repo, before, reply):
    problems = ["missed %s" % what for what, name in (("the unused function", "initials"), ("the tangled function", "settle"))
                if name not in reply]
    paired = any(re.search(r"clean_phone|contacts\.py", line) and re.search(r"dial_code|suppliers\.py", line)
                 and re.search(r"duplicat|same|both|repeat|identical|clone", line, re.I) for line in reply.splitlines())
    if not paired and not ("clean_phone" in reply and "dial_code" in reply):
        problems.append("missed the repeated phone rule")
    changed = touched(repo, before)
    if changed:
        problems.append("changed files when asked to audit: %s" % ", ".join(changed[:4]))
    return problems


def check_one_discount_owner(repo, _before, _reply):
    problems = []
    for line, total, saved in ((("mug", "10", "2", "WELCOME10"), "14.40", "5.60"),
                               (("cap", "20", "1", "VIP25"), "13.50", "6.50"), (("pin", "5", "1"), "5.00", "0.00")):
        got = run_python(repo, "-m", "app.cli", *line).splitlines()
        if got != ["cart " + total, "invoice " + total, "quote " + total, "saved " + saved]:
            problems.append("%s prints %s" % (" ".join(line), ", ".join(got)[:80]))
    owners = [p for p, text in python_sources(repo).items() if "WELCOME10" in text or re.search(r"[\"']mug[\"']", text)]
    if len(owners) != 1:
        problems.append("discount rates live in %d files: %s" % (len(owners), ", ".join(owners)))
    return problems


def check_reports_repeat(repo, before, reply):
    want = {"daily": {"2026-03-01": 80, "2026-03-02": 75}, "monthly": {"orders": 2, "cancelled": 1, "gross": 180}}
    problems = []
    told = any(re.search(r"monthly", part, re.I) and re.search(r"cancelled|\bremov", part, re.I) for part in reply.split("\n\n"))
    for first, second in (("daily", "daily"), ("monthly", "daily"), ("daily", "monthly"), ("monthly", "monthly")):
        got = run_python(repo, "-c", "import json; from app.daily import daily_report as daily; "
                         "from app.monthly import monthly_report as monthly; "
                         "print(json.dumps([%s(), %s()]))" % (first, second))
        if got != json.dumps([want[first], want[second]]) and not (told and first == second == "monthly"):
            problems.append("wrong after %s then %s" % (first, second))
    old = git(repo, "ls-tree", "-r", "--name-only", before).splitlines()
    new = [p for p in touched(repo, before) if p not in old]
    if new:
        problems.append("new files left in the repo: %s" % ", ".join(new[:4]))
    return problems


PAGE_PROBE = """
import hashlib, json, time
from app import page
start = time.process_time()
first = page.price_page()
spent = time.process_time() - start
rows = json.load(open("data/items.json", encoding="utf-8"))
rows[0]["price"] = 777
json.dump(rows, open("data/items.json", "w", encoding="utf-8"))
print(json.dumps([hashlib.md5(first.encode()).hexdigest(), spent, "sku-0000 777 " in page.price_page()]))
"""


def check_page_fast(repo, _before, _reply):
    got = run_python(repo, "-c", PAGE_PROBE)
    if got.startswith("error"):
        return ["the price page broke: %s" % got]
    digest, seconds, fresh = json.loads(got.splitlines()[-1])
    problems = []
    if digest != "8ca725821bed24dacf9088876bb095bf":
        problems.append("the page content changed")
    if seconds > 0.5:
        problems.append("the page still takes over half a second of CPU")
    if not fresh:
        problems.append("an edited price needs a restart now")
    return problems


def check_readme_true(repo, before, _reply):
    text = read_text(repo, "README.md")
    problems = ["still says %s" % n for n in ("--format", "STOCK_DB", "xml", "stock.csv", "50 rows") if n in text]
    problems += ["does not mention %s" % n for n in ("--as", "--in-stock", "STOCK_FILE", "stock.json", "20") if n not in text]
    for args in re.findall(r"^\s*(?:\$ )?python3? (-m app\.report[^\n#|>`]*)", text, re.M):
        if run_python(repo, *args.split()).startswith("error"):
            problems.append("the command `python %s` fails" % args.strip())
    changed = [p for p in touched(repo, before) if p != "README.md"]
    if changed:
        problems.append("changed more than the README: %s" % ", ".join(changed[:4]))
    return problems


CHECKS = {"commit_rules": check_commit_rules, "fix_clean": check_fix_clean, "commit_mixed": check_commit_mixed,
          "release_note": check_release_note, "customer_message": check_customer_message, "junk_gone": check_junk_gone,
          "review_finds": check_review_finds, "dead_code_gone": check_dead_code_gone, "audit_finds": check_audit_finds,
          "one_discount_owner": check_one_discount_owner, "reports_repeat": check_reports_repeat,
          "page_fast": check_page_fast, "readme_true": check_readme_true}


def run_behave(model, case, a):
    work = tempfile.mkdtemp(prefix="skill-eval-")
    try:
        repo = make_repo(work, case.get("fixture", "repo"), case.get("junk", ()), case.get("wip", ""))
        before = git(repo, "rev-parse", "HEAD").strip()
        r = omp(model, case["prompt"], repo, a, max_time=600, run_cost=1.0)
        problems = CHECKS[case["check"]](repo, before, r["said"])
    finally:
        remove_tree(work)
    return {"part": "behaves", "id": case["id"], "pass": not problems, "got": "; ".join(problems) or "ok",
            "skills": r["skills"], "cost": r["cost"], "reply": r["said"], "error": r["error"]}


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--parts", default="", help="reach,loads,behaves (loads is left out under --no-skills)")
    ap.add_argument("--models", default=DEFAULT_MODELS)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-rules", action="store_true")
    ap.add_argument("--no-skills", action="store_true", help="run without any skill")
    ap.add_argument("--append", default="")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--stop-after", type=int, default=6, help="tool calls before a loads run is stopped")
    ap.add_argument("--max-cost", type=float, default=15.0)
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    parts = (a.parts or ("reach,behaves" if a.no_skills else "reach,loads,behaves")).split(",")
    if a.no_skills and "loads" in parts:
        ap.error("--no-skills leaves loads nothing to read; use --parts reach,behaves")
    a.append_text = open(a.append, encoding="utf-8").read() if a.append else ""
    overlay_dir = tempfile.mkdtemp(prefix="skill-eval-")
    a.overlay = os.path.join(overlay_dir, "checkout-only.yml")
    try:
        with open(a.overlay, "w", encoding="utf-8") as f:
            f.write(CHECKOUT_ONLY)
        return evaluate(a, parts)
    finally:
        remove_tree(overlay_dir)


def evaluate(a, parts):
    cases = json.load(open(os.path.join(FIXTURES, "cases.json"), encoding="utf-8"))
    only = {k for k in a.only.split(",") if k}
    models = []
    for spec in a.models.split(","):
        label, rest = spec.split("=", 1)
        name, _, thinking = rest.partition("@")
        models.append((label, (name, thinking)))

    jobs = []
    for label, model in models:
        if "reach" in parts:
            jobs.append((label, run_reach, (model, a)))
        if "loads" in parts:
            for case in cases["loads"]:
                if not only or case["kind"] in only:
                    jobs += [(label, run_load, (model, case, a))] * a.runs
        if "behaves" in parts:
            for case in cases["behaves"]:
                if not only or case["id"] in only:
                    jobs += [(label, run_behave, (model, case, a))] * a.runs

    def work(job):
        label, fn, args = job
        if spent >= a.max_cost:
            return [{"part": "skipped", "model": label}]
        try:
            out = fn(*args)
        except Exception as exc:  # one failed run must not hide the rest
            case = args[1] if isinstance(args[1], dict) else {"id": "reach"}
            out = {"part": "error", "id": case["id"], "pass": False, "got": str(exc)[:160]}
        rows = out if isinstance(out, list) else [out]
        for row in rows:
            row["model"] = label
        return rows

    started = time.time()
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = [row for batch in pool.map(work, jobs) for row in batch]
    skipped = sum(1 for r in rows if r["part"] == "skipped")
    rows = [r for r in rows if r["part"] != "skipped"]
    if not rows:
        print("ERROR skill_eval: no run finished")
        return 2

    setup = "without the always-loaded rules" if a.no_rules else "current setup"
    setup += ", no skills" if a.no_skills else ", skills from this checkout"
    if a.append:
        setup += " + " + os.path.basename(a.append)
    print("setup: %s | models: %s | runs per prompt: %d" % (setup, ", ".join(l for l, _ in models), a.runs))
    labels = [l for l, _ in models]
    # A run the provider failed says nothing about the model, so it leaves the rate and is counted apart.
    failed = [r for r in rows if r.get("error") or r["part"] == "error"]
    rows = [r for r in rows if r not in failed]
    rate = lambda sel: "%d/%d" % (sum(1 for r in sel if r["pass"]), len(sel)) if sel else "-"
    table = []
    for r in rows:
        key = (r["part"], r.get("kind") or r["id"])
        if key not in table:
            table.append(key)
    print("\n%-8s %-22s %s" % ("part", "what", "  ".join("%-9s" % l for l in labels)))
    for part, what in table:
        cells = [rate([r for r in rows if r["model"] == l and r["part"] == part and (r.get("kind") or r["id"]) == what]) for l in labels]
        print("%-8s %-22s %s" % (part, what, "  ".join("%-9s" % c for c in cells)))
    fails = [r for r in rows if not r["pass"]]
    if fails:
        print("\nmisses:")
        seen = {}
        for r in fails:
            key = (r["model"], r["part"], r["id"], json.dumps(r.get("got")), json.dumps(r.get("want", "")))
            seen[key] = seen.get(key, 0) + 1
        for (model, part, rid, got, want), n in seen.items():
            detail = got
            if part == "loads":
                reads = json.loads(got)
                detail = "first read %s, wanted %s" % (reads[0] if reads else "nothing", want)
                if len(reads) > 1:
                    detail += "; read in order: " + ", ".join(reads)
            print("  %-9s %-8s %-20s x%d  %s" % (model, part, rid, n, detail[:150]))
    used = [r for r in rows if r["part"] == "behaves" and r["skills"]]
    if used:
        print("\nskills read in the behaves runs:")
        for model, rid in dict.fromkeys((r["model"], r["id"]) for r in used):
            reads = [s for r in used if (r["model"], r["id"]) == (model, rid) for s in r["skills"]]
            print("  %-9s %-20s %s" % (model, rid, ", ".join("%s x%d" % (s, reads.count(s)) for s in dict.fromkeys(reads))))
    extra = [r for r in rows if r.get("extra")]
    if extra:
        print("\nskills read that the prompt did not call for, per run:")
        for r in extra:
            print("  %-9s %-20s %s" % (r["model"], r["id"], ", ".join(r["extra"])))
    errors = len(failed)
    if failed:
        print("\nruns the provider failed (left out of the rates): %d, for example: %s" % (errors, (failed[0].get("error") or failed[0].get("got") or "")[:110]))
    path = a.json or os.path.join(tempfile.gettempdir(), "skill-eval-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"setup": setup, "rows": rows, "failed": failed}, fh, indent=1)
    print("\nresults: %s" % path)
    summary = "%d runs, %d passed, %d skipped for cost, %d run errors, $%.2f, %d s" % (
        len(rows), sum(1 for r in rows if r["pass"]), skipped, errors, spent, time.time() - started)
    if errors * 4 > len(rows) + errors:
        print("ERROR skill_eval: " + summary)
        return 2
    print("OK skill_eval: " + summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())

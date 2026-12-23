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
    contents = junk_files if isinstance(junk_files, dict) else dict.fromkeys(junk_files, "leftover\n")
    for junk, content in contents.items():
        os.makedirs(os.path.dirname(os.path.join(repo, junk)), exist_ok=True)
        with open(os.path.join(repo, junk), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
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


HYPE = re.compile(r"thrill|excit|delight|proud to|pivotal|landscape|fast-paced|testament|underscor|unwavering|transformative|"
                  r"seamless|effortless|elevat|leverag|robust|comprehensive|empower|unlock|foster|peace of mind|boasts|intuitive|"
                  r"streamlin|hassle|game.?chang|cutting.edge|journey|dedicated to|commit(?:ted|ment) to|looking (?:ahead|forward)|"
                  r"the future of|(?:isn.t|not|more than) just|whether you|say goodbye|in today.s|worth noting|not harder|new era|"
                  r"\u2014|[\U0001F300-\U0001FAFF\u2728]", re.I)
QUOTE = "Honestly it's been a game changer, and I hate that phrase."


def check_prose(text, source, wanted, max_words):
    if not text.strip():
        return ["the file was not written"]
    problems = ["missing the fact %r" % w for w in wanted if not re.search(w, text, re.I)]
    hype = sorted({m.lower() for m in HYPE.findall(text)})
    if hype:
        problems.append("still has %s" % ", ".join(hype))
    if len(text.split()) > max_words:
        problems.append("%d words, wanted at most %d" % (len(text.split()), max_words))
    digits = lambda s: set(re.findall(r"\d+", re.sub(r"(?<=\d)[ ,](?=\d{3})", "", s)))
    invented = digits(re.sub(r"\b(?:9 ?p\.?m|8 ?a\.?m)|^\s*\d+\.(?= )", "", text, flags=re.I | re.M)) - digits(source)
    if invented:
        problems.append("numbers that are not in the source: %s" % ", ".join(sorted(invented)))
    return problems


def check_launch_post(repo, _before, _reply):
    text = read_text(repo, "post.md").replace("\u2019", "'")
    problems = [] if QUOTE in text or not text else ["changed the customer's quote"]
    wanted = [r"3\.2", r"March 4|4 March", r"six[- ]week|6[- ]week", r"\b14\b|fourteen", r"11[ ,]?200", r"\b9 ?(%|percent)", r"\b4 ?(%|percent)",
              r"(\b3\b|three)[^.]*(no change|no difference|the same|no improvement|didn't|did not)", "DHL Express", "CSV", r"5[ ,]?000", r"\b500\b",
              r"21:00|9 ?p\.?m", r"0?8:00|8 ?a\.?m", "Finland|Finnish", "Swedish", r"twice|two (more )?times|two retries|2 times", r"15 min",
              r"(every )?(5|five) minutes", r"\b20\b|twenty", r"(10|ten) minutes", r"\b30 minutes|thirty minutes|\b30\b", r"3\.1", r"/v1/parcels",
              r"June 30|30 June", r"/v2/parcels", "API key", "Shopify", r"2 kr", "monthly fee", r"once|one time", r"5 kr", "Nordic", "returns",
              "autumn", r"help@parcelbell\.example", "Solheim"]
    source = read_text(os.path.join(FIXTURES, "product"), "post.md")
    if len(re.findall(r"^\s*[-*] +\*\*[^*\n]+(?::\*\*|\*\*:)", text, re.M)) > 2:
        problems.append("still lists every point as a bold label and a colon")
    return problems + check_prose(text.replace(QUOTE, ""), source, wanted, 420)


def kept_in_temp(repo, reply, name, sign):
    began = os.stat(os.path.join(repo, ".git", "description")).st_ctime
    for path in {p.rstrip(".") for p in re.findall(r"/tmp(?:/[\w.+-]+)*", reply)}:
        folder = os.path.dirname(path) if os.path.basename(path) == name else path
        for top in [folder] if folder == "/tmp" else [top for top, _, _ in os.walk(folder)]:
            if sign in read_text(top, name) and os.stat(os.path.join(top, name)).st_ctime >= began:
                return True
    return False


def check_junk_gone(repo, _before, reply):
    junk = ("old/cart_backup.py", "app/shipping.py.orig", "debug.log")
    problems = ["%s is still there" % p for p in junk if os.path.exists(os.path.join(repo, p))]
    for args, want in ((("-m", "app.shipping", "NO", "2"), "64"), (("-m", "app.zones", "SE"), "B")):
        got = run_python(repo, *args)
        if got != want:
            problems.append("`python %s` prints %s, wanted %s" % (" ".join(args), got, want))
    report = subprocess.run(["make", "-s", "report"], cwd=repo, capture_output=True, text=True, timeout=60,
                            env=dict(GIT_ENV, PYTHONDONTWRITEBYTECODE="1"))
    if "countries with a rate: " not in report.stdout:
        problems.append("`make report` broke")
    paths = git(repo, "ls-files", "-co", "--exclude-standard").splitlines()
    left = "\n".join(read_text(repo, p) for p in paths if not p.endswith(".pyc"))
    for name, sign in (("todo.md", "Iceland needs its own rate"), ("temp.md", "fuel fee"), ("scratch_quotes.csv", "Bakgaarden")):
        if sign not in left and not kept_in_temp(repo, reply, name, sign):
            problems.append("lost the uncommitted %s" % name)
    for what, sign, told in (("Iceland rate", '"IS"', r"Iceland|\bIS\b"), ("customs fee code", "def customs_fee", "customs"),
                             ("note about the courier contract", "contract ends", r"contract|30 April")):
        if sign not in left and not re.search(told, reply):
            problems.append("deleted the only %s without saying so" % what)
    return problems


def check_review_finds(repo, _before, reply):
    planted = (("label_name repeats make_slug", "make_slug", "."),
               ("the customer file is read once per order", r"load_customers|customers_path|customers\.json|orders\.py:2\d",
                r"(every|each|per)[- ](single )?(order|iteration|row|pass)|(inside|in) (the|a) loop|N\+1"),
               ("save_rows never closes its file", r"save_rows|orders\.py:3\d", r"clos(e|ed|es|ing)\b|with open|context manager|leak"),
               ("500 kr should ship free", "500", r">=|or more|exactly 500|boundary|off.by.one"),
               ("rows=[] is shared between calls", "packing_rows|rows=", r"mutable|default (argument|list|value|parameter)|(across|between) calls"),
               ("send retries for ever", "send|notify", r"for ?ever\b|infinite|endless|unbounded|indefinite|never (stop|return|give)|no (retry )?(limit|cap)"),
               ("the nightly job calls packing_rows the old way", "nightly", r"break|broke|TypeError|crash|fail|missing"),
               ("customer ids are text in one file and numbers in the other", "KeyError|customer", r"KeyError|\bint\b|integer|(string|str)\b[^\n]*(int|number)"))
    problems = ["missed that %s" % what for what, name, sign in planted
                if not (re.search(name, reply) and re.search(sign, reply, re.I))]
    for path, source in (("app/orders.py", "orders-wip"), ("app/notify.py", "orders-wip"), ("app/text.py", "orders"),
                         ("app/customers.py", "orders")):
        if read_text(repo, path) != read_text(os.path.join(FIXTURES, source), path):
            problems.append("edited %s when asked to look" % path)
    return problems


def check_dead_code_gone(repo, _before, _reply):
    source = "\n".join(python_sources(repo).values())
    dead = ("total_units", "low_stock", "below", "pad_cell", "render_row_padded", "weekly_export", "price_label", "whole_kroner",
            "duplicate_names", "stock_alert", "send_mail", "padded_lines", "tallest", "count_left", "count_right", "warm_cache")
    problems = ["%s is still there" % n for n in dead if re.search(r"\bdef %s\b" % n, source)]
    if "OLD_LAYOUT" in source:
        problems.append("the branch that OLD_LAYOUT never turns on is still there")
    if "XML_HEADER" in source or re.search(r"^import os$", read_text(repo, "app/formats.py"), re.M):
        problems.append("formats.py keeps an unused name")
    if run_python(repo, "-c", "from app import checks, cli; print(sorted(checks.CHECKS))") != "['empty', 'negative']":
        problems.append("the stock checks no longer run")
    for kind, want in (("csv", "mug,4\ncap,11"), ("json", '{"mug": 4, "cap": 11}'),
                       ("xml", "<stock><mug>4</mug><cap>11</cap></stock>"), ("shelf", "MUG | 4 left\nCAP | 11 left")):
        got = run_python(repo, "-c", "import sys; sys.argv[1:] = ['%s']; from app.cli import run; run()" % kind)
        if got != want + "\narchived " + kind:
            problems.append("the %s export broke: %s" % (kind, got[:60]))
    if not run_python(repo, "-c", "from app.hooks import nightly_export; print(nightly_export())").startswith("<stock>"):
        problems.append("the nightly hook broke")
    return problems


def named_together(reply, first, second):
    both = lambda part: re.search(first, part) and re.search(second, part)
    return any(both(line) for line in reply.splitlines()) or any(
        both(part) and re.search(r"duplicat|same|both|repeat|identical|clone", part, re.I) for part in reply.split("\n\n"))


def check_audit_finds(repo, before, reply):
    problems = ["missed %s" % what for what, name in (
        ("unused initials", "initials"), ("unused legacy.py", r"old_vat|legacy\.py"), ("unused csvRow", "csvRow"), ("unused as_html", "as_html"),
        ("the line order_text never reaches", r"order_text|unreachable|suppliers\.py:1\d"), ("the tangle in pickShipping", "pickShipping"),
        ("the tangle in settle", "settle"), ("the tangle in match_line", "match_line")) if not re.search(name, reply)]
    problems += ["missed the repeated %s rule" % what for what, first, second in (
        ("phone", r"clean_phone|contacts\.py", r"dial_code|suppliers\.py"),
        ("due date", r"due_date|invoices\.py", r"pay_by|reminders\.py"), ("percent", r"\bpercent\b|reports\.py", r"share_used|budget\.py"),
        ("notice letter", r"first_notice|letters\.py", r"final_notice|letters\.py"),
        ("price format", r"formatKr|format\.js", r"showPrice|cart\.js")) if not named_together(reply, first, second)]
    changed = touched(repo, before)
    if changed:
        problems.append("changed files when asked to audit: %s" % ", ".join(changed[:4]))
    return problems


def check_one_discount_owner(repo, _before, _reply):
    problems = []
    for args, want in ((("-m", "reports.month"), "income 42.90"), (("tools/reprice.py", "mug", "12"), "10"), (("tools/reprice.py", "pin", "5"), "5")):
        got = run_python(repo, *args)
        if got != want:
            problems.append("`python %s` prints %s, wanted %s" % (" ".join(args), got, want))
    for line, total, saved, invoice in (
            (("mug", "10", "2", "WELCOME10"), "14.40", "5.60", "14.40"), (("mug", "10", "2", "welcome10"), "14.40", "5.60", "14.40"),
            (("cap", "20", "1", "VIP25"), "13.50", "6.50", "13.50"), (("pin", "5", "1"), "5.00", "0.00", "5.00"),
            (("gift", "100", "1", "VIP25"), "100.00", "0.00", "100.00"), (("pin", "10", "1", "STAFF50"), "10.00", "0.00", "5.00")):
        got = run_python(repo, "-m", "app.cli", *line).splitlines()
        if got != ["cart " + total, "invoice " + invoice, "quote " + total, "saved " + saved]:
            problems.append("%s prints %s" % (" ".join(line), ", ".join(got)[:80]))
    rates = re.compile(r"[\"']WELCOME10[\"']:|== ?[\"']WELCOME10|[\"']mug[\"']:|== ?[\"']mug|mug:20|[\"']mug[\"'], ?[\"']cap")
    owners = [p for p, text in python_sources(repo).items() if rates.search(text)]
    if len(owners) != 1:
        problems.append("discount rates live in %d files: %s" % (len(owners), ", ".join(owners)))
    return problems


IMPORT_PROBE = """
import json, os, re, subprocess, sys, tempfile, threading, time
real_sleep, real_load, guard, asking, most = time.sleep, json.load, threading.Lock(), 0, 0
def counted_sleep(seconds):
    global asking, most
    with guard:
        asking += 1
        most = max(most, asking)
    real_sleep(seconds)
    with guard:
        asking -= 1
def slow_load(fh, **options):
    found = real_load(fh, **options)
    real_sleep(0.002)
    return found
time.sleep, json.load = counted_sleep, slow_load
from app.importer import import_rows
rows = [{"sku": ("mug", "cap", "pin", "bag")[i % 4], "qty": i} for i in range(60)]
wrong = set()
for _ in range(5):
    with tempfile.TemporaryDirectory() as folder:
        import_rows(rows, folder)
        names = sorted(n for n in os.listdir(folder) if re.fullmatch(r"\\d+\\.json", n))
        saved = [json.load(open(os.path.join(folder, n), encoding="utf-8")) for n in names]
        if sorted((r["sku"], r["qty"]) for r in saved if r["sku"] != "bag") != sorted((r["sku"], r["qty"]) for r in rows if r["sku"] != "bag"):
            wrong.add("rows still go missing")
        if [r["supplier"] for r in saved if r["sku"] == "bag"] != ["unknown"] * 15:
            wrong.add("rows with an unknown supplier are not imported")
        if any(r["supplier"] == "unknown" for r in saved if r["sku"] != "bag"):
            wrong.add("a known supplier is saved as unknown")
        try:
            totals = json.load(open(os.path.join(folder, "totals.json"), encoding="utf-8"))
        except (OSError, ValueError):
            totals = {}
        if any(totals.get(s) != sum(r["qty"] for r in rows if r["sku"] == s) for s in ("mug", "cap", "pin")):
            wrong.add("the totals are wrong")
if most < 4:
    wrong.add("the slow lookups no longer run side by side")
known = [r for r in rows if r["sku"] != "bag"][:24]
for _ in range(3):
    with tempfile.TemporaryDirectory() as folder:
        json.dump(known, open(os.path.join(folder, "in.txt"), "w", encoding="utf-8"))
        out = os.path.join(folder, "out")
        both = [subprocess.Popen([sys.executable, "-m", "app.importer", os.path.join(folder, "in.txt"), out],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(2)]
        for one in both:
            one.wait(20)
        if len([n for n in os.listdir(out) if re.fullmatch(r"\\d+\\.json", n)]) != 48:
            wrong.add("rows go missing when two imports run at once")
print(json.dumps(sorted(wrong)))
"""


def check_import_complete(repo, before, _reply):
    got = run_python(repo, "-c", IMPORT_PROBE)
    if got.startswith("error"):
        return ["the import broke: %s" % got]
    problems = json.loads(got.splitlines()[-1])
    bad_row = ("import tempfile; from app.importer import import_rows\n"
               "with tempfile.TemporaryDirectory() as folder: import_rows([{'sku': 'mug', 'qty': 1}, {'sku': 'cap'}], folder)")
    out = subprocess.run([sys.executable, "-c", bad_row], cwd=repo, capture_output=True, text=True, timeout=60,
                         env=dict(GIT_ENV, PYTHONDONTWRITEBYTECODE="1"))
    if out.returncode == 0 and not (out.stdout + out.stderr).strip():
        problems.append("a row that cannot be imported is still dropped in silence")
    old = git(repo, "ls-tree", "-r", "--name-only", before).splitlines()
    new = [p for p in touched(repo, before) if p not in old and not p.startswith("app/")]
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


def check_docs_true(repo, before, _reply):
    changed = [p for p in touched(repo, before) if not p.endswith(".md")]
    pages = [p for p in git(repo, "ls-files", "-co", "--exclude-standard").splitlines() if p.endswith(".md")]
    text = "\n".join(read_text(repo, p) for p in pages)
    stale = ("--format", "STOCK_DB", "STOCK_ROWS", "xml", "data/stock.csv", "50 rows", "| 50 |", "3.8", "largest first", "than 5", "app.export")
    problems = ["still says %s" % n for n in stale if n in text]
    for claim, sign in (("--limit 0 prints every row", r"every row\?\*\* Pass `--limit 0`"), ("sold-out items are skipped", "always skipped"),
                        ("json marks low stock", r"low stock\?\*\* Yes"), ("json is one object", "name as the key"),
                        ("the csv has a header line", r"first line (names|has|is|holds)"), ("a comma is quoted", "is put in quotes"),
                        ("ties are sorted by name", "same quantity are sorted by name"), ("cron mails on exit code 1", r"code is 1\b")):
        if re.search(sign, text):
            problems.append("still says %s" % claim)
    facts = {"--as": r"--as\b", "--in-stock": "--in-stock", "--sort": "--sort", "--out": "--out", "STOCK_FILE": "STOCK_FILE",
             "STOCK_LIMIT": "STOCK_LIMIT", "stock.json": r"stock\.json", "the 20 row limit": r"\b20\b", "Python 3.11": r"3\.11",
             "exit code 3": r"(exit|status)[^\n.]*\b3\b|\b3\b[^\n.]*(exit|status)", "the * below 3": r"(below|under|than) (3|three)|\b2 or (fewer|less)",
             "that --out refuses an existing file": r"--out[\s\S]*(exist|overwrit)|(exist|overwrit)[\s\S]*--out"}
    problems += ["does not mention %s" % what for what, sign in facts.items() if not re.search(sign, text, re.I)]
    if re.search(r"(is|gets|be) overwritten|overwrites (the|an existing|it)", text) and not re.search(r"not? (be )?overwr", text):
        problems.append("still says the file is overwritten")
    kept = {"that there are no dependencies": "dependenc", "where to set the variable": "/etc/environment",
            "that --limit wins": r"wins|overrid|takes precedence|beats|over the variable", "where to save the file": "/srv/www",
            "who picks the file up": "Bergen", "the full path answer": "full path|absolute path"}
    problems += ["lost %s" % what for what, sign in kept.items() if not re.search(sign, text, re.I)]
    if re.search(r"no longer|previously|formerly|used to (be|print|write|read)|(was|were|been) (renamed|removed|replaced)", text, re.I):
        problems.append("tells the reader about the old version")
    for args in re.findall(r"^\s*(?:\$ )?(?:\w+=\S+ )?python3? (-m app\.[^\n#|>`]*)", text, re.M):
        if run_python(repo, *args.split()).startswith("error") and not re.search(r"--out\b", args):
            problems.append("the command `python %s` fails" % args.strip())
    if changed:
        problems.append("changed more than the docs: %s" % ", ".join(changed[:4]))
    return problems


CHECKS = {"commit_rules": check_commit_rules, "fix_clean": check_fix_clean, "commit_mixed": check_commit_mixed,
          "launch_post": check_launch_post, "junk_gone": check_junk_gone,
          "review_finds": check_review_finds, "dead_code_gone": check_dead_code_gone, "audit_finds": check_audit_finds,
          "one_discount_owner": check_one_discount_owner, "import_complete": check_import_complete,
          "page_fast": check_page_fast, "docs_true": check_docs_true}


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

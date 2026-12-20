#!/usr/bin/env python3
"""Read agent session history from every harness store on this machine.

Stores: OMP, Pi, Muse Code, Claude Code, Codex and Antigravity (JSONL files).
Output is JSONL on stdout, one event per line, same shape for every harness:
  {"harness", "session", "parent", "cwd", "child", "kind", "tool", "id", "ts", "text", "error"}
kind is user | assistant | call | result. `id` is the harness's tool-call id (a call and
its result share it); `ts` is UTC ISO time; `parent` is the root session of a subagent.
Read-only; secrets are masked.

  sessions.py sources                          stores found, session counts
  sessions.py list   [filters]                 one row per session, newest first
  sessions.py prompts [filters]                what the user typed
  sessions.py calls  [filters]                 tool calls and clipped results
  sessions.py transcript --session ID          everything, in order

Filters: --harness NAME (repeatable)  --cwd PATH (prefix match, any slash style)
         --days N (default 7)  --limit N sessions (default 10; 0 = all)
         --session ID (substring; lifts --days and --limit)
         --children (include subagent sessions; with --session, that session's subagents)
         --clip N (max chars per text field; default 400, transcript 4000; 0 = no clip)
"""
import argparse
import glob
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

HOME = os.path.expanduser('~')
SECRET = re.compile(r'(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{16,}'
                    r'|(?i:password|passwd|secret|token|api_key)\s*[=:]\s*\S+)')


def env_dir(var, *default):
    return os.environ.get(var) or os.path.join(HOME, *default)


def norm(path):
    return (path or '').replace('\\\\?\\', '').replace('\\', '/').rstrip('/').lower()


def text_of(content):
    """Flatten a string or a list of content blocks to plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(b.get('text') or b.get('content') or '' if isinstance(b, dict) else str(b)
                         for b in content if not isinstance(b, dict) or isinstance(b.get('text') or b.get('content') or '', str))
    return '' if content is None else json.dumps(content, ensure_ascii=False)


def rows(path):
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def head_match(path, pattern, size=262144):
    with open(path, encoding='utf-8', errors='replace') as fh:
        m = re.search(pattern, fh.read(size))
    return json.loads('"%s"' % m.group(1)) if m else ''


def iso(value):
    """Epoch seconds, milliseconds or microseconds, or an ISO string, as UTC ISO."""
    if isinstance(value, (int, float)) and value > 0:
        while value > 1e11:
            value /= 1000.0
        return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(value))
    return value if isinstance(value, str) else ''


# --- per-harness readers: each yields (kind, tool, text, error, call_id, ts) -----

def omp_events(path):  # OMP and Pi share this format
    for r in rows(path):
        ts = iso(r.get('timestamp'))
        if r.get('type') == 'custom_message' and r.get('customType') == 'skill-prompt':
            d = r.get('details') or {}
            yield 'user', '', '/skill:%s %s' % (d.get('name'), d.get('args') or ''), False, '', ts
        if r.get('type') != 'message':
            continue
        m = r.get('message') or {}
        role, content = m.get('role'), m.get('content')
        if role == 'user':
            yield 'user', '', text_of(content), False, '', ts
        elif role == 'toolResult':
            yield 'result', m.get('toolName') or '', text_of(content), bool(m.get('isError')), m.get('toolCallId') or '', ts
        elif role == 'assistant':
            for b in content if isinstance(content, list) else [{'type': 'text', 'text': content}]:
                if b.get('type') == 'text' and (b.get('text') or '').strip():
                    yield 'assistant', '', b['text'], False, '', ts
                elif b.get('type') == 'toolCall':
                    yield 'call', b.get('name') or '', json.dumps(b.get('arguments') or {}, ensure_ascii=False), False, b.get('id') or '', ts


def muse_events(path):
    for r in rows(path):
        p = r.get('payload')
        ev = p.get('event') if isinstance(p, dict) and p.get('kind') == 'run' else None
        if not isinstance(ev, dict):
            continue
        k, ts = ev.get('kind'), iso(r.get('recorded_at'))
        if k == 'started':
            yield 'user', '', ev.get('prompt') or '', False, '', ts
        elif k == 'inbox_item_drained':
            snap = ev.get('delivery_snapshot') or {}
            if (snap.get('source') or {}).get('source') == 'user_steer':
                yield 'user', '', snap.get('body') or '', False, '', ts
        elif k == 'assistant_message_committed' and (ev.get('text') or '').strip():
            yield 'assistant', '', ev['text'], False, '', ts
        elif k == 'assistant_tool_calls_committed':
            for c in ev.get('tool_calls') or []:
                yield 'call', c.get('name') or '', c.get('args') or '', False, c.get('call_id') or c.get('id') or '', ts
        elif k == 'tool_result_batch_committed':
            for res in ev.get('results') or []:
                yield 'result', '', res.get('text') or '', bool(res.get('is_error')), res.get('tool_call_id') or '', ts


def claude_events(path):
    for r in rows(path):
        m = r.get('message') or {}
        content, ts = m.get('content'), iso(r.get('timestamp'))
        if r.get('type') == 'user' and not r.get('isMeta'):
            if isinstance(content, str):
                yield 'user', '', content, False, '', ts
            for b in content if isinstance(content, list) else []:
                if b.get('type') == 'text':
                    yield 'user', '', b.get('text') or '', False, '', ts
                elif b.get('type') == 'tool_result':
                    yield 'result', '', text_of(b.get('content')), bool(b.get('is_error')), b.get('tool_use_id') or '', ts
        elif r.get('type') == 'assistant':
            for b in content if isinstance(content, list) else []:
                if b.get('type') == 'text' and (b.get('text') or '').strip():
                    yield 'assistant', '', b['text'], False, '', ts
                elif b.get('type') == 'tool_use':
                    yield 'call', b.get('name') or '', json.dumps(b.get('input') or {}, ensure_ascii=False), False, b.get('id') or '', ts


def codex_events(path):
    for r in rows(path):
        p = r.get('payload') if r.get('type') == 'response_item' else None
        if not isinstance(p, dict):
            continue
        t, ts, cid = p.get('type'), iso(r.get('timestamp')), p.get('call_id') or ''
        if t == 'message' and p.get('role') in ('user', 'assistant'):
            yield p['role'], '', text_of(p.get('content')), False, '', ts
        elif t in ('function_call', 'local_shell_call', 'custom_tool_call'):
            yield 'call', p.get('name') or t, p.get('arguments') or p.get('input') or json.dumps(p.get('action') or {}), False, cid, ts
        elif t in ('function_call_output', 'custom_tool_call_output'):
            yield 'result', '', text_of(p.get('output')), False, cid, ts


def uri_to_path(uri):
    if not isinstance(uri, str) or not uri:
        return ''
    if uri.startswith('file://'):
        p = unquote(urlparse(uri).path)
        if re.match(r'^/[A-Za-z]:/', p):
            p = p[1:]
        return p
    return uri


def agy_unquote(value):
    if isinstance(value, str) and len(value) >= 2 and value[0] in '"[{' and value[-1] in '"]}':
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def agy_user_text(content):
    if '<USER_REQUEST>' in content and '</USER_REQUEST>' in content:
        return content.split('<USER_REQUEST>', 1)[1].split('</USER_REQUEST>', 1)[0].strip()
    return content


def antigravity_events(path):
    pending = []
    for r in rows(path):
        t, ts = r.get('type'), iso(r.get('created_at'))
        if t == 'USER_INPUT':
            pending.clear()
            text = agy_user_text(text_of(r.get('content')))
            if text.strip():
                yield 'user', '', text, False, '', ts
        elif t == 'PLANNER_RESPONSE':
            text = text_of(r.get('content'))
            if text.strip():
                yield 'assistant', '', text, False, '', ts
            step = r.get('step_index')
            for idx, tc in enumerate(r.get('tool_calls') or []):
                tool = tc.get('name') or ''
                raw_args = tc.get('args') or tc.get('arguments') or {}
                args = {k: agy_unquote(v) for k, v in raw_args.items()} if isinstance(raw_args, dict) else raw_args
                cid = tc.get('id') or ('%s:%d' % (step, idx) if step is not None else '')
                pending.append((tool, cid))
                yield 'call', tool, json.dumps(args, ensure_ascii=False), False, cid, ts
        elif t == 'GENERIC':
            tool, cid = pending.pop(0) if pending else ('', '')
            err = r.get('status') == 'ERROR' or (isinstance(r.get('exit_code'), int) and r['exit_code'] != 0)
            yield 'result', tool, text_of(r.get('content')), err, cid, ts


def primary_cwd(paths):
    for p in paths:
        if '/orca/chat-scratch/' not in norm(p):
            return p
    return paths[0] if paths else ''


def antigravity_meta(root):
    cwds, parents = {}, {}
    db = os.path.join(root, 'conversation_summaries.db')
    if os.path.isfile(db):
        con = None
        try:
            con = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True)
            for cid, uris, parent in con.execute('SELECT conversation_id, workspace_uris, parent_conversation_id FROM conversation_summaries'):
                if parent:
                    parents[cid] = parent
                if uris:
                    try:
                        parsed = json.loads(uris)
                        if isinstance(parsed, list):
                            paths = []
                            seen = set()
                            for u in parsed:
                                p = uri_to_path(u)
                                k = norm(p)
                                if p and k not in seen:
                                    seen.add(k)
                                    paths.append(p)
                            if paths:
                                cwds[cid] = paths
                    except ValueError:
                        pass
            try:
                for cid, parent in con.execute('SELECT conversation_id, parent_id FROM conversation_parents'):
                    if parent and cid not in parents:
                        parents[cid] = parent
            except sqlite3.Error:
                pass
        except sqlite3.Error:
            pass
        finally:
            if con is not None:
                con.close()
    history = os.path.join(root, 'history.jsonl')
    if os.path.isfile(history):
        for r in rows(history):
            cid, ws = r.get('conversationId'), r.get('workspace')
            if cid and ws:
                existing = cwds.setdefault(cid, [])
                if norm(ws) not in {norm(p) for p in existing}:
                    existing.append(ws)

    def root_of(cid):
        cur, seen = parents.get(cid, ''), {cid}
        while cur and cur not in seen:
            seen.add(cur)
            nxt = parents.get(cur, '')
            if not nxt:
                return cur
            cur = nxt
        return ''

    roots = {cid: root_of(cid) for cid in parents}
    for cid, rid in roots.items():
        if not cwds.get(cid) and cwds.get(rid):
            cwds[cid] = list(cwds[rid])
    return cwds, roots


def antigravity_sessions(root):
    brain = os.path.join(root, 'brain')
    cwds, roots = antigravity_meta(root)
    pattern = os.path.join(brain, '*', '.system_generated', 'logs', 'transcript.jsonl')
    for path in glob.glob(pattern):
        rel = os.path.relpath(path, brain).replace('\\', '/')
        sid = rel.split('/', 1)[0]
        parent = roots.get(sid, '')
        yield {'harness': 'antigravity', 'session': sid, 'parent': parent, 'child': bool(parent), 'when': os.path.getmtime(path),
               'cwd': lambda s=sid: primary_cwd(cwds.get(s, [])), 'cwds': lambda s=sid: cwds.get(s, []),
               'events': lambda p=path: antigravity_events(p), 'path': path}


def orca_antigravity_sessions(root):
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return
    for name in names:
        sub = os.path.join(root, name)
        if os.path.isdir(os.path.join(sub, 'brain')):
            yield from antigravity_sessions(sub)


def orca_agy_roots():
    candidates = []
    appdata = os.environ.get('APPDATA')
    if appdata:
        candidates.append(os.path.join(appdata, 'orca', 'agy-sessions'))
    candidates.append(os.path.join(HOME, 'Library', 'Application Support', 'orca', 'agy-sessions'))
    candidates.append(os.path.join(env_dir('XDG_CONFIG_HOME', '.config'), 'orca', 'agy-sessions'))
    seen, found = set(), []
    for path in candidates:
        key = norm(os.path.abspath(path))
        if key not in seen and os.path.isdir(path):
            seen.add(key)
            found.append(path)
    return found


# --- discovery: each yields a session dict ------------------------------------

def file_sessions(harness, root, pattern, reader, cwd_of, parent_of, sid_of):
    for path in glob.glob(os.path.join(root, pattern), recursive=True):
        rel = os.path.relpath(path, root).replace('\\', '/')
        parent = parent_of(rel)
        yield {'harness': harness, 'session': sid_of(rel), 'parent': parent, 'child': bool(parent), 'when': os.path.getmtime(path),
               'cwd': lambda path=path: cwd_of(path), 'events': lambda path=path: reader(path), 'path': path}


def stores():
    """(harness, location, iterator factory) for every store that exists."""
    stem = lambda rel: os.path.splitext(os.path.basename(rel))[0].split('_')[-1]
    cwd_json = r'"cwd":\s*"((?:[^"\\]|\\.)*)"'
    # A subagent's log sits in a directory named after its root session.
    omp_parent = lambda rel: rel.split('/')[1].split('_')[-1] if rel.count('/') > 1 else ''
    muse_parent = lambda rel: rel.split('/subagent/')[0].split('/')[-1] if '/subagent/' in rel else ''
    claude_parent = lambda rel: rel.split('/subagents/')[0].split('/')[-1] if '/subagents/' in rel else ''
    found = []
    for harness, root in (('omp', env_dir('', '.omp', 'agent', 'sessions')), ('pi', env_dir('', '.pi', 'agent', 'sessions'))):
        if os.path.isdir(root):
            found.append((harness, root, lambda h=harness, r=root: file_sessions(
                h, r, '**/*.jsonl', omp_events, lambda p: head_match(p, cwd_json), omp_parent, stem)))
    root = os.path.join(env_dir('XDG_DATA_HOME', '.local', 'share'), 'muse', 'sessions')
    if os.path.isdir(root):
        found.append(('muse', root, lambda r=root: file_sessions(
            'muse', r, '**/session.jsonl', muse_events, lambda p: head_match(p, r'workspace_root\\?":\s*\\?"((?:[^"\\]|\\\\.)*?)\\?"').replace('\\\\', '\\'),
            muse_parent, lambda rel: rel.split('/')[-2])))
    root = os.path.join(env_dir('CLAUDE_CONFIG_DIR', '.claude'), 'projects')
    if os.path.isdir(root):
        found.append(('claude', root, lambda r=root: file_sessions(
            'claude', r, '**/*.jsonl', claude_events, lambda p: head_match(p, cwd_json), claude_parent, stem)))
    root = os.path.join(env_dir('CODEX_HOME', '.codex'), 'sessions')
    if os.path.isdir(root):
        found.append(('codex', root, lambda r=root: file_sessions(
            'codex', r, '**/rollout-*.jsonl', codex_events, lambda p: head_match(p, cwd_json), lambda rel: '', stem)))
    for variant in ('antigravity-cli', 'antigravity', 'antigravity-ide'):
        root = env_dir('', '.gemini', variant)
        brain = os.path.join(root, 'brain')
        if os.path.isdir(brain):
            found.append(('antigravity', brain, lambda r=root: antigravity_sessions(r)))
    for root in orca_agy_roots():
        found.append(('antigravity', root, lambda r=root: orca_antigravity_sessions(r)))
    return found


def select(args):
    want_cwd = norm(os.path.abspath(args.cwd)) if args.cwd else ''
    since = time.time() - args.days * 86400 if args.days else 0
    picked = []
    for harness, _, factory in stores():
        if args.harness and harness not in args.harness:
            continue
        for s in factory():
            if s['when'] < since:
                continue
            if args.session:
                # the named session, plus its subagents when --children is set
                if args.session not in s['session'] and not (args.children and args.session in s['parent']):
                    continue
            elif s['child'] and not args.children:
                continue
            picked.append(s)
    picked.sort(key=lambda s: -s['when'])
    out = []
    for s in picked:
        if 'cwds' in s:
            paths = s['cwds']()
            s['cwd'] = primary_cwd(paths)
        else:
            s['cwd'] = s['cwd']()
            paths = [s['cwd']] if s['cwd'] else []
        if want_cwd:
            matched = next((p for p in paths if norm(p).startswith(want_cwd)), None)
            if matched is None:
                continue
            s['cwd'] = matched
        out.append(s)
        if args.limit and len(out) >= args.limit:
            break
    return out


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['sources', 'list', 'prompts', 'calls', 'transcript'])
    ap.add_argument('--harness', action='append')
    ap.add_argument('--cwd')
    ap.add_argument('--days', type=float, default=7)
    ap.add_argument('--limit', type=int, default=10)
    ap.add_argument('--session')
    ap.add_argument('--children', action='store_true')
    ap.add_argument('--clip', type=int)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if args.command == 'sources':
        for harness, where, factory in stores():
            emit({'harness': harness, 'store': where, 'sessions': sum(1 for _ in factory())})
        return
    if args.session:
        args.days = args.limit = 0
    chosen = select(args)
    if args.command == 'list':
        for s in chosen:
            emit({'harness': s['harness'], 'session': s['session'], 'parent': s['parent'], 'cwd': s['cwd'], 'child': s['child'],
                  'when': time.strftime('%Y-%m-%d %H:%M', time.localtime(s['when'])), 'path': s['path']})
        return
    kinds = {'prompts': ('user',), 'calls': ('call', 'result'), 'transcript': ('user', 'assistant', 'call', 'result')}[args.command]
    clip = (4000 if args.command == 'transcript' else 400) if args.clip is None else args.clip
    for s in chosen:
        for kind, tool, text, error, call_id, ts in s['events']():
            if kind not in kinds or not (text or '').strip():
                continue
            text = SECRET.sub('<redacted>', text)
            if clip and len(text) > clip:
                text = text[:clip] + ' …[+%d chars]' % (len(text) - clip)
            emit({'harness': s['harness'], 'session': s['session'], 'parent': s['parent'], 'cwd': s['cwd'], 'child': s['child'],
                  'kind': kind, 'tool': tool, 'id': call_id, 'ts': ts, 'text': text, 'error': error})


if __name__ == '__main__':
    try:
        main()
    except (BrokenPipeError, OSError):  # reader closed the pipe (e.g. `| head`)
        os._exit(0)

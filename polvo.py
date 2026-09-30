#!/usr/bin/env python3

from __future__ import annotations

import argparse
import hashlib
import hmac
import itertools
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import urlopen

APP = 'polvo'
VERSION = '1.0.0'
HERE = os.path.dirname(os.path.realpath(__file__))
WEB_DIR = os.path.join(HERE, 'web')
IS_WIN = os.name == 'nt'
IS_MAC = sys.platform == 'darwin'


def _conf_dir():
    if IS_WIN:
        return os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'Polvo')
    if IS_MAC:
        return os.path.expanduser('~/Library/Application Support/Polvo')
    return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), APP)


CONF_DIR = _conf_dir()
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
NETWORK_CMDS = {'fetch', 'pull', 'push', 'clone', 'ls-remote'}
RECENT_FILE = os.path.join(CONF_DIR, 'recent.json')
DEFAULT_PORT = 7878
TOKEN = secrets.token_urlsafe(32)
LAST_SEEN = [time.time()]

MAX_DIFF = 4 * 1024 * 1024
MAX_BLOB = 25 * 1024 * 1024
MAX_TEXT = 4 * 1024 * 1024
MAX_FILES = 4000

STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/index.html': ('index.html', 'text/html; charset=utf-8'),
    '/style.css': ('style.css', 'text/css; charset=utf-8'),
    '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
    '/icon.svg': ('icon.svg', 'image/svg+xml'),
}

PAGE_CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class GitError(Exception):
    def __init__(self, message, detail='', cmd='', status=400):
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.cmd = cmd
        self.status = status


class Raw:

    def __init__(self, data, ctype, headers=None):
        self.data, self.ctype, self.headers = data, ctype, headers or {}


ACTIVITY = deque(maxlen=300)
_ACT_LOCK = threading.Lock()
_ACT_IDS = itertools.count(1)

FRIENDLY = [
    ('CONFLICT', 'Conflitos encontrados. Resolva os arquivos em conflito e depois continue.'),
    ('would be overwritten by', 'Suas alterações locais seriam sobrescritas. Faça commit ou stash antes.'),
    ('Please commit your changes or stash them', 'Faça commit ou stash das suas alterações antes.'),
    ('not fully merged', 'O branch não está totalmente mesclado.'),
    ('terminal prompts disabled', 'O remoto pediu usuário/senha. Configure um credential helper ou use SSH (veja o README).'),
    ('could not read Username', 'O remoto pediu usuário/senha. Configure um credential helper ou use SSH (veja o README).'),
    ('Authentication failed', 'Falha de autenticação no remoto.'),
    ('Permission denied (publickey', 'Acesso SSH negado: verifique sua chave e o ssh-agent.'),
    ('Host key verification failed', 'Host SSH desconhecido: conecte uma vez pelo terminal para aceitar a chave do servidor.'),
    ('[rejected]', 'Push rejeitado: o remoto tem commits que você não tem. Faça pull antes (ou use force push).'),
    ('Not possible to fast-forward', 'Não dá para fazer fast-forward: os branches divergiram. Use pull com merge ou rebase.'),
    ('non-fast-forward', 'Operação rejeitada: não é fast-forward.'),
    ('Please tell me who you are', 'Configure seu nome e e-mail do Git em Configurações (ícone de engrenagem).'),
    ('no tracking information', 'O branch atual não tem upstream configurado.'),
    ('has no upstream branch', 'O branch atual não tem upstream configurado.'),
    ('nothing to commit', 'Nada para commitar.'),
    ('Could not resolve host', 'Não foi possível resolver o host do remoto (sem internet?).'),
    ('dubious ownership', 'O Git recusou a pasta por "dubious ownership". Rode: git config --global --add safe.directory <pasta>'),
    ('patch does not apply', 'Não foi possível aplicar o trecho (o arquivo mudou?). Atualize e tente de novo.'),
    ('No stash entries found', 'Não há stashes.'),
]


def summarize(msg):
    for needle, text in FRIENDLY:
        if needle in msg:
            return text
    lines = [l.strip() for l in msg.splitlines() if l.strip() and not l.strip().startswith('hint:')]
    for l in lines:
        if l.startswith(('fatal:', 'error:')):
            return l.split(':', 1)[1].strip()[:300]
    return (lines[0] if lines else msg)[:300]


def _env(read_only):
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_EDITOR='true', GIT_SEQUENCE_EDITOR='true',
               GIT_MERGE_AUTOEDIT='no', GIT_PAGER='cat', PAGER='cat', GIT_LITERAL_PATHSPECS='1')
    if read_only:
        env['LC_ALL'] = 'C' if IS_MAC else 'C.UTF-8'
        env.pop('LANGUAGE', None)
    return env


def _add_ssh_env(repo, env):
    if env.get('GIT_SSH_COMMAND') or env.get('GIT_SSH'):
        return
    if run_git(repo, ['config', '--get', 'core.sshCommand'], check=False)[1].strip():
        return
    env['GIT_SSH_COMMAND'] = 'ssh -o BatchMode=yes -o ConnectTimeout=20'


def _tail(s, n=8000):
    return s if len(s) <= n else '…' + s[-n:]


def run_git(repo, args, *, stdin=None, check=True, timeout=90, record=False, raw=False):
    cmd = ['git', '-c', 'core.quotepath=off', '-c', 'color.ui=false', '-c', 'protocol.ext.allow=never', *args]
    shown = 'git ' + ' '.join(shlex.quote(a) for a in args)
    if isinstance(stdin, str):
        stdin = stdin.encode('utf-8')
    env = _env(not record)
    if args and args[0] in NETWORK_CMDS:
        _add_ssh_env(repo, env)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=repo, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout, env=env, creationflags=NO_WINDOW)
        code = p.returncode
        out = p.stdout if raw else p.stdout.decode('utf-8', 'replace')
        err = p.stderr.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        code, out, err = -1, (b'' if raw else ''), (
            f'Tempo esgotado após {timeout}s (o remoto pode estar esperando uma senha).')
    except FileNotFoundError:
        raise GitError('O executável "git" não foi encontrado no PATH.')
    except NotADirectoryError:
        raise GitError(f'Pasta inválida: {repo}')
    if record:
        with _ACT_LOCK:
            ACTIVITY.append({'id': next(_ACT_IDS), 'time': time.time(), 'repo': repo, 'cmd': shown,
                             'code': code, 'ms': int((time.time() - t0) * 1000),
                             'out': _tail(out if isinstance(out, str) else ''), 'err': _tail(err)})
    if check and code != 0:
        msg = err.strip() or (out.strip() if isinstance(out, str) else '') or f'git terminou com código {code}'
        raise GitError(summarize(msg), detail=_tail(msg, 12000), cmd=shown)
    return code, out, err


def git(repo, *args, **kw):
    return run_git(repo, list(args), **kw)[1]


_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def repo_lock(repo):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(repo, threading.Lock())


def mutate(R, *args, timeout=120, stdin=None):
    with repo_lock(R):
        _, out, err = run_git(R, list(args), record=True, timeout=timeout, stdin=stdin)
    return {'ok': True, 'output': '\n'.join(x for x in (out.strip(), err.strip()) if x)}


def note_activity(repo, text):
    with _ACT_LOCK:
        ACTIVITY.append({'id': next(_ACT_IDS), 'time': time.time(), 'repo': repo, 'cmd': text,
                         'code': 0, 'ms': 0, 'out': '', 'err': ''})


_GITDIR = {}


def repo_path(p):
    raw = p.get('repo') if isinstance(p, dict) else p
    if not raw or not isinstance(raw, str):
        raise GitError('Nenhum repositório selecionado.')
    path = os.path.realpath(os.path.expanduser(raw))
    if not os.path.isdir(path):
        raise GitError(f'Pasta não encontrada: {path}')
    code, out, err = run_git(path, ['rev-parse', '--show-toplevel', '--absolute-git-dir'], check=False)
    if code != 0:
        raise GitError(f'Não é um repositório Git (com diretório de trabalho): {path}', detail=err)
    lines = out.splitlines()
    top = os.path.normpath(lines[0])
    _GITDIR[top] = os.path.normpath(lines[1]) if len(lines) > 1 else os.path.join(top, '.git')
    return top


def same_path(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def rev_arg(v, what='referência'):
    if not isinstance(v, str) or not v or v.startswith('-') or re.search(r'[\s\x00-\x1f\x7f]', v):
        raise GitError(f'{what.capitalize()} inválida: {v!r}')
    return v


def path_arg(v):
    if not isinstance(v, str) or not v or '\0' in v:
        raise GitError('Caminho de arquivo inválido.')
    return v


def paths_arg(v):
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list) or not v:
        raise GitError('Nenhum arquivo informado.')
    return [path_arg(x) for x in v]


def branch_name_arg(R, name):
    rev_arg(name, 'nome de branch')
    if run_git(R, ['check-ref-format', '--branch', name], check=False)[0] != 0:
        raise GitError(f'Nome de branch inválido: {name!r}')
    return name


def tag_name_arg(R, name):
    rev_arg(name, 'nome de tag')
    if run_git(R, ['check-ref-format', 'refs/tags/' + name], check=False)[0] != 0:
        raise GitError(f'Nome de tag inválido: {name!r}')
    return name


def remote_arg(v):
    if not isinstance(v, str) or not re.fullmatch(r'[A-Za-z0-9_.][A-Za-z0-9_.\-/]*', v or ''):
        raise GitError(f'Nome de remoto inválido: {v!r}')
    return v


def safe_join(R, rel):
    full = os.path.realpath(os.path.join(R, path_arg(rel)))
    root = os.path.normcase(os.path.realpath(R))
    f = os.path.normcase(full)
    if f != root and not f.startswith(root.rstrip(os.sep) + os.sep):
        raise GitError('Caminho fora do repositório.')
    return full


def _int(v, default, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def _sig(*parts):
    h = hashlib.sha1()
    for x in parts:
        h.update(str(x).encode('utf-8', 'replace'))
        h.update(b'\0')
    return h.hexdigest()


def mask_url(url):
    return re.sub(r'(://[^/@:]+:)[^/@]+@', r'\1****@', url or '')


def head_valid(R):
    return run_git(R, ['rev-parse', '-q', '--verify', 'HEAD^{commit}'], check=False)[0] == 0


def parse_status(out):
    head = {'sha': None, 'branch': None, 'upstream': None, 'ahead': 0, 'behind': 0, 'detached': False}
    staged, unstaged, conflicted = [], [], []
    toks = out.split('\0')
    i = 0
    while i < len(toks):
        t = toks[i]
        i += 1
        if not t:
            continue
        kind = t[0]
        if t.startswith('# '):
            k, _, v = t[2:].partition(' ')
            if k == 'branch.oid':
                head['sha'] = None if v == '(initial)' else v
            elif k == 'branch.head':
                head['detached'] = v == '(detached)'
                head['branch'] = None if v == '(detached)' else v
            elif k == 'branch.upstream':
                head['upstream'] = v
            elif k == 'branch.ab':
                m = re.match(r'\+(\d+) -(\d+)', v)
                if m:
                    head['ahead'], head['behind'] = int(m.group(1)), int(m.group(2))
        elif kind == '1':
            parts = t.split(' ', 8)
            xy, path = parts[1], parts[8]
            if xy[0] != '.':
                staged.append({'path': path, 'status': xy[0]})
            if xy[1] != '.':
                unstaged.append({'path': path, 'status': xy[1]})
        elif kind == '2':
            parts = t.split(' ', 9)
            xy, path = parts[1], parts[9]
            orig = toks[i] if i < len(toks) else ''
            i += 1
            if xy[0] != '.':
                staged.append({'path': path, 'status': xy[0], 'oldPath': orig if xy[0] in 'RC' else None})
            if xy[1] != '.':
                unstaged.append({'path': path, 'status': xy[1], 'oldPath': orig if xy[1] in 'RC' else None})
        elif kind == 'u':
            parts = t.split(' ', 10)
            conflicted.append({'path': parts[10], 'status': 'U', 'xy': parts[1]})
        elif kind == '?':
            unstaged.append({'path': t[2:], 'status': '?', 'untracked': True})
    truncated = False
    for lst in (staged, unstaged, conflicted):
        if len(lst) > MAX_FILES:
            del lst[MAX_FILES:]
            truncated = True
    return head, staged, unstaged, conflicted, truncated


REF_FMT = ('%(refname)%00%(objectname)%00%(*objectname)%00%(upstream)%00'
           '%(upstream:track,nobracket)%00%(HEAD)%00%(creatordate:unix)')


def parse_refs(out, remote_names):
    branches, rbranches, tags = [], {}, []
    rn = sorted(remote_names, key=len, reverse=True)
    for line in out.splitlines():
        f = line.split('\0')
        if len(f) < 7:
            continue
        ref, oid, peeled, up, track, headmark, cdate = f[:7]
        if ref.startswith('refs/heads/'):
            ahead = behind = 0
            for m in re.finditer(r'(ahead|behind) (\d+)', track):
                if m.group(1) == 'ahead':
                    ahead = int(m.group(2))
                else:
                    behind = int(m.group(2))
            upstream = None
            if up.startswith('refs/remotes/'):
                upstream = up[13:]
            elif up.startswith('refs/heads/'):
                upstream = up[11:]
            branches.append({'name': ref[11:], 'sha': oid, 'upstream': upstream, 'ahead': ahead,
                             'behind': behind, 'gone': track == 'gone', 'current': headmark == '*'})
        elif ref.startswith('refs/remotes/'):
            rest = ref[13:]
            remote = next((r for r in rn if rest.startswith(r + '/')), rest.split('/', 1)[0])
            short = rest[len(remote) + 1:]
            if not short or short == 'HEAD':
                continue
            rbranches.setdefault(remote, []).append({'name': short, 'full': rest, 'sha': oid})
        elif ref.startswith('refs/tags/'):
            tags.append({'name': ref[10:], 'sha': peeled or oid, 'annotated': bool(peeled),
                         'date': int(cdate) if cdate.isdigit() else 0})
    return branches, rbranches, tags


def parse_remotes(out):
    res = {}
    for line in out.splitlines():
        name, sep, rest = line.partition('\t')
        if not sep:
            continue
        url, _, kind = rest.rpartition(' ')
        r = res.setdefault(name, {'name': name, 'url': mask_url(url), 'pushUrl': mask_url(url)})
        if kind == '(push)':
            r['pushUrl'] = mask_url(url)
        else:
            r['url'] = mask_url(url)
    return list(res.values())


def parse_stashes(out):
    res = []
    for rec in out.split('\x1e'):
        rec = rec.strip('\n')
        if not rec:
            continue
        f = rec.split('\x1f')
        if len(f) < 4:
            continue
        m = re.match(r'stash@\{(\d+)\}', f[0])
        res.append({'index': int(m.group(1)) if m else len(res), 'ref': f[0], 'sha': f[1],
                    'message': f[2], 'time': int(f[3] or 0)})
    return res


LOG_FMT = '%H%x1f%P%x1f%an%x1f%ae%x1f%at%x1f%s%x1e'


def parse_log(out):
    res = []
    for rec in out.split('\x1e'):
        rec = rec.lstrip('\n')
        if not rec:
            continue
        f = rec.split('\x1f')
        if len(f) < 6:
            continue
        res.append({'sha': f[0], 'parents': f[1].split(), 'author': f[2], 'email': f[3],
                    'time': int(f[4] or 0), 'subject': '\x1f'.join(f[5:])})
    return res


def parse_name_status_z(out):
    toks = out.split('\0')
    res, i = [], 0
    while i < len(toks):
        s = toks[i]
        if not s:
            i += 1
            continue
        code = s[0]
        if code in 'RC' and i + 2 < len(toks):
            res.append({'status': code, 'oldPath': toks[i + 1], 'path': toks[i + 2]})
            i += 3
        elif i + 1 < len(toks):
            res.append({'status': code, 'path': toks[i + 1]})
            i += 2
        else:
            break
    return res


def parse_numstat_z(out):
    toks = out.split('\0')
    res, i = {}, 0
    while i < len(toks):
        t = toks[i]
        i += 1
        if not t:
            continue
        parts = t.split('\t', 2)
        if len(parts) < 3:
            continue
        a, d, path = parts
        if path == '' and i + 1 < len(toks):
            path = toks[i + 1]
            i += 2
        res[path] = (None if a == '-' else int(a), None if d == '-' else int(d))
    return res


def repo_operation(gd):
    j = lambda *x: os.path.join(gd, *x)
    if os.path.isdir(j('rebase-merge')):
        return 'rebase'
    if os.path.isdir(j('rebase-apply')):
        return 'am' if os.path.exists(j('rebase-apply', 'applying')) else 'rebase'
    if os.path.exists(j('MERGE_HEAD')):
        return 'merge'
    if os.path.exists(j('CHERRY_PICK_HEAD')):
        return 'cherry-pick'
    if os.path.exists(j('REVERT_HEAD')):
        return 'revert'
    return None


def _read(path, default=''):
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            return fh.read()
    except OSError:
        return default


def _status_raw(R):
    return git(R, '--no-optional-locks', 'status', '--porcelain=v2', '--branch', '-z', '--untracked-files=all')


def _refs_raw(R):
    return git(R, 'for-each-ref', '--format=' + REF_FMT)


def _sigs(R, st_out, refs_out, head):
    gd = _GITDIR.get(R) or os.path.join(R, '.git')
    wt = hashlib.sha1()
    n = 0
    for t in st_out.split('\0'):
        if len(t) < 3 or t[0] not in '12u?' or t[1] != ' ':
            continue
        path = t[2:] if t[0] == '?' else t.split(' ', {'1': 8, '2': 9, 'u': 10}[t[0]])[-1]
        try:
            s = os.lstat(os.path.join(R, path))
            wt.update(f'{path}\0{s.st_mtime_ns}\0{s.st_size}\0'.encode('utf-8', 'replace'))
        except OSError:
            pass
        n += 1
        if n >= 400:
            break
    try:
        idx = os.stat(os.path.join(gd, 'index')).st_mtime_ns
    except OSError:
        idx = 0
    return (_sig(st_out, repo_operation(gd), wt.hexdigest(), idx),
            _sig(refs_out, head['sha'], head['branch']))


ROUTES = {}


def route(method, name):
    def deco(fn):
        ROUTES[(method, name)] = fn
        return fn
    return deco


@route('GET', 'ping')
def api_ping(p):
    return {'ok': True, 'version': VERSION}


def load_recent():
    try:
        with open(RECENT_FILE, encoding='utf-8') as fh:
            data = json.load(fh)
        return [x for x in data if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def save_recent(lst):
    try:
        os.makedirs(CONF_DIR, exist_ok=True)
        tmp = RECENT_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(lst[:20], fh, ensure_ascii=False, indent=1)
        os.replace(tmp, RECENT_FILE)
    except OSError:
        pass


def add_recent(path):
    lst = [x for x in load_recent() if x != path]
    save_recent([path] + lst)


@route('GET', 'recent')
def api_recent(p):
    out = []
    for path in load_recent():
        out.append({'path': path, 'name': os.path.basename(path) or path,
                    'exists': os.path.isdir(os.path.join(path, '.git')) or os.path.isfile(os.path.join(path, '.git'))})
    return {'recent': out, 'home': os.path.expanduser('~')}


@route('POST', 'recent-remove')
def api_recent_remove(p):
    save_recent([x for x in load_recent() if x != p.get('path')])
    return {'ok': True}


@route('POST', 'open')
def api_open(p):
    R = repo_path({'repo': p.get('path')})
    add_recent(R)
    return {'path': R, 'name': os.path.basename(R) or R}


@route('GET', 'browse')
def api_browse(p):
    path = os.path.realpath(os.path.expanduser(p.get('path') or '~'))
    while not os.path.isdir(path) and path != os.path.dirname(path):
        path = os.path.dirname(path)
    show_hidden = p.get('hidden') in ('1', 'true')
    try:
        entries = sorted(os.scandir(path), key=lambda e: e.name.lower())
    except PermissionError:
        raise GitError('Sem permissão para ler esta pasta.')
    dirs = []
    for e in entries:
        try:
            if not e.is_dir():
                continue
        except OSError:
            continue
        if not show_hidden and (e.name.startswith('.') or _hidden_on_windows(e)):
            continue
        full = os.path.join(path, e.name)
        dirs.append({'name': e.name, 'path': full, 'isRepo': os.path.exists(os.path.join(full, '.git'))})
        if len(dirs) >= 3000:
            break
    parent = os.path.dirname(path)
    return {'path': path, 'name': os.path.basename(path) or path, 'parent': parent if parent != path else None,
            'dirs': dirs, 'isRepo': os.path.exists(os.path.join(path, '.git')), 'home': os.path.expanduser('~'),
            'roots': _roots(), 'sep': os.sep}


def _hidden_on_windows(entry):
    try:
        return IS_WIN and bool(entry.stat().st_file_attributes & 2)
    except (OSError, AttributeError):
        return False


def _roots():
    if IS_WIN:
        import string
        return [f'{d}:\\' for d in string.ascii_uppercase if os.path.exists(f'{d}:\\')]
    roots = ['/']
    if IS_MAC and os.path.isdir('/Volumes'):
        roots += [os.path.join('/Volumes', v) for v in sorted(os.listdir('/Volumes')) if not v.startswith('.')]
    return roots


@route('POST', 'init')
def api_init(p):
    if p.get('parent') and p.get('name'):
        name = p['name'].strip()
        if not name or name in ('.', '..') or re.search(r'[/\\:]', name):
            raise GitError('Nome de pasta inválido.')
        p['path'] = os.path.join(os.path.expanduser(p['parent']), name)
    if not p.get('path'):
        raise GitError('Informe a pasta.')
    path = os.path.realpath(os.path.expanduser(p['path']))
    os.makedirs(path, exist_ok=True)
    args = ['init']
    if p.get('branch'):
        args += ['-b', rev_arg(p['branch'], 'nome de branch')]
    run_git(path, args, record=True)
    add_recent(path)
    return {'path': path, 'name': os.path.basename(path)}


@route('POST', 'clone')
def api_clone(p):
    url = (p.get('url') or '').strip()
    parent = os.path.realpath(os.path.expanduser(p.get('parent') or '~'))
    if not url or url.startswith('-') or re.search(r'[\s]', url):
        raise GitError('URL inválida.')
    name = (p.get('name') or '').strip() or re.sub(r'\.git$', '', re.split(r'[/\\:]', url.rstrip('/\\'))[-1])
    if not name or name in ('.', '..') or re.search(r'[/\\:]', name):
        raise GitError('Nome de pasta inválido.')
    os.makedirs(parent, exist_ok=True)
    dest = os.path.join(parent, name)
    run_git(parent, ['clone', '--', url, dest], record=True, timeout=3600)
    add_recent(dest)
    return {'path': dest, 'name': name}


@route('GET', 'fingerprint')
def api_fingerprint(p):
    R = repo_path(p)
    st_out, refs_out = _status_raw(R), _refs_raw(R)
    head = parse_status(st_out)[0]
    s1, s2 = _sigs(R, st_out, refs_out, head)
    return {'statusSig': s1, 'refsSig': s2}


@route('GET', 'state')
def api_state(p):
    R = repo_path(p)
    gd = _GITDIR.get(R) or os.path.join(R, '.git')
    st_out, refs_out = _status_raw(R), _refs_raw(R)
    head, staged, unstaged, conflicted, truncated = parse_status(st_out)
    remotes = parse_remotes(git(R, 'remote', '-v'))
    names = [r['name'] for r in remotes]
    branches, rbranches, tags = parse_refs(refs_out, names)
    for r in remotes:
        r['branches'] = rbranches.pop(r['name'], [])
    for name, lst in rbranches.items():
        remotes.append({'name': name, 'url': '', 'pushUrl': '', 'branches': lst, 'orphan': True})
    stashes = parse_stashes(run_git(R, ['stash', 'list', '--format=%gd%x1f%H%x1f%gs%x1f%ct%x1e'], check=False)[1])
    op = repo_operation(gd)
    op_info = {}
    if op in ('merge', 'cherry-pick', 'revert'):
        msg = _read(os.path.join(gd, 'MERGE_MSG'))
        op_info['message'] = '\n'.join(l for l in msg.splitlines() if not l.startswith('#')).strip()
    if op == 'rebase':
        base = os.path.join(gd, 'rebase-merge')
        if os.path.isdir(base):
            cur, end = _read(os.path.join(base, 'msgnum')).strip(), _read(os.path.join(base, 'end')).strip()
            op_info['headName'] = _read(os.path.join(base, 'head-name')).strip().replace('refs/heads/', '')
        else:
            base = os.path.join(gd, 'rebase-apply')
            cur, end = _read(os.path.join(base, 'next')).strip(), _read(os.path.join(base, 'last')).strip()
        if cur and end:
            op_info['progress'] = f'{cur}/{end}'
    s1, s2 = _sigs(R, st_out, refs_out, head)
    return {
        'path': R, 'name': os.path.basename(R) or R, 'head': head, 'operation': op, 'opInfo': op_info,
        'status': {'staged': staged, 'unstaged': unstaged, 'conflicted': conflicted, 'truncated': truncated},
        'branches': branches, 'remotes': remotes, 'tags': tags, 'stashes': stashes,
        'statusSig': s1, 'refsSig': s2,
    }


@route('GET', 'log')
def api_log(p):
    R = repo_path(p)
    limit = _int(p.get('limit'), 1000, 1, 200000)
    order = '--topo-order' if p.get('order') == 'topo' else '--date-order'
    args = ['log', order, f'--max-count={limit + 1}', '--format=' + LOG_FMT, '--branches', '--remotes', '--tags']
    if head_valid(R):
        args.append('HEAD')
    code, out, err = run_git(R, args, check=False, timeout=180)
    if code != 0:
        if 'does not have any commits' in err or 'bad default revision' in err or 'unknown revision' in err:
            return {'commits': [], 'truncated': False}
        raise GitError(summarize(err), detail=err)
    commits = parse_log(out)
    return {'commits': commits[:limit], 'truncated': len(commits) > limit}


@route('GET', 'commit')
def api_commit(p):
    R = repo_path(p)
    sha = rev_arg(p.get('sha'))
    out = git(R, 'show', '-s', '--format=%H%x00%P%x00%an%x00%ae%x00%at%x00%cn%x00%ce%x00%ct%x00%B', sha, '--')
    f = out.split('\0', 8)
    if len(f) < 9:
        raise GitError('Commit não encontrado.')
    full, parents = f[0].strip(), f[1].split()
    if parents:
        ns = git(R, 'diff', '--name-status', '-z', '-M', parents[0], full, '--')
        nm = git(R, 'diff', '--numstat', '-z', '-M', parents[0], full, '--')
    else:
        ns = git(R, 'diff-tree', '--no-commit-id', '--root', '-r', '-z', '--name-status', '-M', full, '--')
        nm = git(R, 'diff-tree', '--no-commit-id', '--root', '-r', '-z', '--numstat', '-M', full, '--')
    files = parse_name_status_z(ns)
    stats = parse_numstat_z(nm)
    for x in files:
        a, d = stats.get(x['path'], (0, 0))
        x['add'], x['del'], x['binary'] = a, d, a is None
    truncated = len(files) > MAX_FILES
    return {'sha': full, 'parents': parents, 'author': f[2], 'email': f[3], 'authorTime': int(f[4] or 0),
            'committer': f[5], 'committerEmail': f[6], 'commitTime': int(f[7] or 0),
            'message': f[8].rstrip('\n'), 'files': files[:MAX_FILES], 'truncated': truncated}


DIFF_OPTS = ['--no-color', '--no-ext-diff', '--no-textconv', '--src-prefix=a/', '--dst-prefix=b/']


def _diff_result(out):
    trunc = len(out) > MAX_DIFF
    if trunc:
        out = out[:MAX_DIFF]
        out = out[:out.rfind('\n') + 1]
    return {'diff': out, 'truncated': trunc}


@route('GET', 'diff')
def api_diff(p):
    R = repo_path(p)
    sha = rev_arg(p.get('sha'))
    path = path_arg(p.get('path'))
    old = p.get('oldPath') or None
    ctx = _int(p.get('context'), 3, 0, 100000)
    paths = [x for x in (old, path) if x]
    parents = git(R, 'rev-list', '--parents', '-n1', sha, '--').split()[1:]
    if parents:
        out = git(R, 'diff', *DIFF_OPTS, f'-U{ctx}', '-M', parents[0], sha, '--', *paths)
    else:
        out = git(R, 'show', '--format=', *DIFF_OPTS, f'-U{ctx}', sha, '--', *paths)
    return _diff_result(out)


@route('GET', 'wipdiff')
def api_wipdiff(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    old = p.get('oldPath') or None
    kind = p.get('kind')
    ctx = _int(p.get('context'), 3, 0, 100000)
    opts = DIFF_OPTS + [f'-U{ctx}']
    if kind == 'staged':
        out = git(R, 'diff', '--cached', '-M', *opts, '--', *[x for x in (old, path) if x])
    elif kind == 'untracked':
        code, out, err = run_git(R, ['diff', '--no-index', *opts, '--', '/dev/null', path], check=False)
        if code not in (0, 1):
            raise GitError(summarize(err), detail=err)
    else:
        out = git(R, 'diff', *opts, '--', path)
    return _diff_result(out)


IMG_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
             '.webp': 'image/webp', '.bmp': 'image/bmp', '.ico': 'image/x-icon', '.svg': 'image/svg+xml',
             '.avif': 'image/avif'}


@route('GET', 'blob')
def api_blob(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    rev = p.get('rev') or 'HEAD'
    ctype = IMG_TYPES.get(os.path.splitext(path)[1].lower(), 'application/octet-stream')
    if rev == 'WORKTREE':
        try:
            with open(safe_join(R, path), 'rb') as fh:
                data = fh.read(MAX_BLOB + 1)
        except OSError:
            raise GitError('Arquivo não encontrado.', status=404)
    else:
        spec = (':' if rev == 'INDEX' else rev_arg(rev) + ':') + path
        code, data, _ = run_git(R, ['cat-file', 'blob', spec], check=False, raw=True)
        if code != 0:
            raise GitError('Arquivo não existe nessa versão.', status=404)
    if len(data) > MAX_BLOB:
        raise GitError('Arquivo grande demais para pré-visualizar.')
    return Raw(data, ctype, {'Content-Security-Policy': "sandbox; default-src 'none'; style-src 'unsafe-inline'"})


@route('GET', 'last-message')
def api_last_message(p):
    R = repo_path(p)
    if not head_valid(R):
        return {'message': ''}
    return {'message': git(R, 'log', '-1', '--format=%B').rstrip('\n')}


@route('GET', 'file-history')
def api_file_history(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    out = git(R, 'log', '--follow', '-M', '--max-count=500', '--name-status',
              '--format=%x1e%H%x1f%P%x1f%an%x1f%ae%x1f%at%x1f%s', '--', path, timeout=120)
    res = []
    for rec in out.split('\x1e'):
        if not rec.strip():
            continue
        lines = rec.split('\n')
        f = lines[0].split('\x1f')
        if len(f) < 6:
            continue
        item = {'sha': f[0], 'parents': f[1].split(), 'author': f[2], 'email': f[3],
                'time': int(f[4] or 0), 'subject': f[5], 'path': path, 'oldPath': None, 'status': 'M'}
        for l in lines[1:]:
            parts = l.split('\t')
            if len(parts) >= 2 and parts[0]:
                item['status'] = parts[0][0]
                if parts[0][0] in 'RC' and len(parts) >= 3:
                    item['oldPath'], item['path'] = parts[1], parts[2]
                else:
                    item['path'] = parts[1]
        res.append(item)
    return {'commits': res}


@route('GET', 'conflict-file')
def api_conflict_file(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    full = safe_join(R, path)
    stages = sorted({int(l.split()[2]) for l in git(R, 'ls-files', '-u', '--', path).splitlines()
                     if len(l.split()) >= 3 and l.split()[2].isdigit()})
    res = {'stages': stages, 'missing': False, 'binary': False, 'editable': False, 'content': ''}
    if not os.path.exists(full):
        res['missing'] = True
        return res
    with open(full, 'rb') as fh:
        data = fh.read(MAX_TEXT + 1)
    if len(data) > MAX_TEXT or b'\0' in data:
        res['binary'] = True
        return res
    try:
        res['content'], res['editable'] = data.decode('utf-8'), True
    except UnicodeDecodeError:
        res['content'] = data.decode('latin-1')
    return res


@route('POST', 'write-file')
def api_write_file(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    content = p.get('content')
    if not isinstance(content, str):
        raise GitError('Conteúdo inválido.')
    full = safe_join(R, path)
    with repo_lock(R):
        with open(full, 'w', encoding='utf-8', newline='') as fh:
            fh.write(content)
    note_activity(R, f'(polvo) conflito editado em {path}')
    return {'ok': True}


@route('GET', 'activity')
def api_activity(p):
    repo = p.get('repo')
    with _ACT_LOCK:
        items = [a for a in ACTIVITY if not repo or same_path(a['repo'], repo)]
    return {'items': items[-150:]}


@route('GET', 'identity')
def api_identity(p):
    cwd = repo_path(p) if p.get('repo') else os.path.expanduser('~')
    get = lambda *a: run_git(cwd, ['config', *a], check=False)[1].strip()
    return {'name': get('--get', 'user.name'), 'email': get('--get', 'user.email'),
            'globalName': get('--global', '--get', 'user.name'), 'globalEmail': get('--global', '--get', 'user.email'),
            'localName': get('--local', '--get', 'user.name') if p.get('repo') else '',
            'localEmail': get('--local', '--get', 'user.email') if p.get('repo') else ''}


@route('POST', 'identity')
def api_identity_set(p):
    local = p.get('scope') == 'local' and p.get('repo')
    cwd = repo_path(p) if local else os.path.expanduser('~')
    scope = '--local' if local else '--global'
    for key, val in (('user.name', p.get('name')), ('user.email', p.get('email'))):
        if isinstance(val, str) and val.strip():
            run_git(cwd, ['config', scope, key, val.strip()], record=True)
    return {'ok': True}


@route('POST', 'stage')
def api_stage(p):
    R = repo_path(p)
    return mutate(R, 'add', '-A', '--', *paths_arg(p.get('paths')))


@route('POST', 'unstage')
def api_unstage(p):
    R = repo_path(p)
    paths = paths_arg(p.get('paths'))
    if head_valid(R):
        return mutate(R, 'restore', '--staged', '--', *paths)
    return mutate(R, 'rm', '--cached', '-r', '-q', '--', *paths)


@route('POST', 'stage-all')
def api_stage_all(p):
    return mutate(repo_path(p), 'add', '-A')


@route('POST', 'unstage-all')
def api_unstage_all(p):
    R = repo_path(p)
    if head_valid(R):
        return mutate(R, 'reset', '-q')
    return mutate(R, 'rm', '--cached', '-r', '-q', '.')


@route('POST', 'discard')
def api_discard(p):
    R = repo_path(p)
    tracked = [path_arg(x) for x in p.get('paths') or []]
    untracked = [path_arg(x) for x in p.get('untracked') or []]
    res = {'ok': True}
    if tracked:
        res = mutate(R, 'restore', '--worktree', '--', *tracked)
    if untracked:
        res = mutate(R, 'clean', '-f', '-q', '--', *untracked)
    return res


@route('POST', 'discard-all')
def api_discard_all(p):
    R = repo_path(p)
    if head_valid(R):
        mutate(R, 'reset', '--hard', '-q')
    return mutate(R, 'clean', '-fd', '-q')


@route('POST', 'apply')
def api_apply(p):
    R = repo_path(p)
    patch = p.get('patch')
    if not isinstance(patch, str) or not patch.strip():
        raise GitError('Patch vazio.')
    args = ['apply', '--recount', '--whitespace=nowarn']
    if p.get('cached'):
        args.append('--cached')
    if p.get('reverse'):
        args.append('--reverse')
    return mutate(R, *args, '-', stdin=patch)


@route('POST', 'commit')
def api_commit_create(p):
    R = repo_path(p)
    msg = p.get('message') or ''
    if not msg.strip():
        raise GitError('A mensagem do commit está vazia.')
    args = ['commit', '-F', '-']
    if p.get('amend'):
        args.append('--amend')
    return mutate(R, *args, stdin=msg)


def _has_stash(R):
    return run_git(R, ['rev-parse', '-q', '--verify', 'refs/stash'], check=False)[1].strip()


@route('POST', 'checkout')
def api_checkout(p):
    R = repo_path(p)
    kind = p.get('kind') or 'local'
    ref = rev_arg(p.get('ref'))
    message = ''
    with repo_lock(R):
        stashed = False
        if p.get('autostash'):
            before = _has_stash(R)
            run_git(R, ['stash', 'push', '-u', '-m', f'polvo: autostash (checkout {ref})'], record=True)
            stashed = _has_stash(R) != before
        try:
            if kind == 'remote':
                local = p.get('local') or ref.split('/', 1)[-1]
                rev_arg(local, 'nome de branch')
                exists = run_git(R, ['show-ref', '--verify', '--quiet', 'refs/heads/' + local], check=False)[0] == 0
                if exists:
                    run_git(R, ['checkout', local, '--'], record=True)
                    message = f'O branch local "{local}" já existia; foi feito checkout dele.'
                else:
                    run_git(R, ['checkout', '-b', local, '--track', ref, '--'], record=True)
                    message = f'Branch local "{local}" criado rastreando {ref}.'
            elif kind == 'commit':
                run_git(R, ['checkout', '--detach', ref, '--'], record=True)
                message = f'HEAD destacado em {ref[:12]}.'
            else:
                run_git(R, ['checkout', ref, '--'], record=True)
                message = f'Checkout de {ref}.'
        finally:
            if stashed:
                code, _, err = run_git(R, ['stash', 'pop'], record=True, check=False)
                if code != 0:
                    message += ' Atenção: o stash automático não pôde ser reaplicado sem conflitos.'
    return {'ok': True, 'message': message}


@route('POST', 'branch')
def api_branch(p):
    R = repo_path(p)
    name = branch_name_arg(R, p.get('name'))
    at = rev_arg(p.get('at') or 'HEAD')
    if p.get('checkout'):
        return mutate(R, 'checkout', '-b', name, at, '--')
    return mutate(R, 'branch', name, at)


@route('POST', 'branch-delete')
def api_branch_delete(p):
    R = repo_path(p)
    name = rev_arg(p.get('name'), 'nome de branch')
    return mutate(R, 'branch', '-D' if p.get('force') else '-d', name)


@route('POST', 'branch-rename')
def api_branch_rename(p):
    R = repo_path(p)
    old = rev_arg(p.get('old'), 'nome de branch')
    new = branch_name_arg(R, p.get('new'))
    return mutate(R, 'branch', '-m', old, new)


@route('POST', 'branch-upstream')
def api_branch_upstream(p):
    R = repo_path(p)
    name = rev_arg(p.get('name'), 'nome de branch')
    if p.get('upstream'):
        return mutate(R, 'branch', '--set-upstream-to=' + rev_arg(p['upstream']), name)
    return mutate(R, 'branch', '--unset-upstream', name)


@route('POST', 'remote-branch-delete')
def api_remote_branch_delete(p):
    R = repo_path(p)
    return mutate(R, 'push', remote_arg(p.get('remote')), '--delete', rev_arg(p.get('branch')), timeout=300)


@route('POST', 'merge')
def api_merge(p):
    R = repo_path(p)
    args = ['merge', '--no-edit']
    if p.get('mode') == 'no-ff':
        args.append('--no-ff')
    elif p.get('mode') == 'ff-only':
        args.append('--ff-only')
    elif p.get('mode') == 'squash':
        args = ['merge', '--squash']
    return mutate(R, *args, rev_arg(p.get('ref')))


@route('POST', 'rebase')
def api_rebase(p):
    R = repo_path(p)
    return mutate(R, 'rebase', rev_arg(p.get('onto')), timeout=300)


def _is_merge(R, sha):
    return len(git(R, 'rev-list', '--parents', '-n1', sha, '--').split()) > 2


@route('POST', 'cherry-pick')
def api_cherry_pick(p):
    R = repo_path(p)
    sha = rev_arg(p.get('sha'))
    return mutate(R, 'cherry-pick', *(['-m', '1'] if _is_merge(R, sha) else []), sha)


@route('POST', 'revert')
def api_revert(p):
    R = repo_path(p)
    sha = rev_arg(p.get('sha'))
    return mutate(R, 'revert', '--no-edit', *(['-m', '1'] if _is_merge(R, sha) else []), sha)


@route('POST', 'reset')
def api_reset(p):
    R = repo_path(p)
    mode = p.get('mode')
    if mode not in ('soft', 'mixed', 'hard'):
        raise GitError('Modo de reset inválido.')
    return mutate(R, 'reset', '--' + mode, rev_arg(p.get('sha')), '--')


@route('POST', 'tag')
def api_tag(p):
    R = repo_path(p)
    name = tag_name_arg(R, p.get('name'))
    sha = rev_arg(p.get('sha') or 'HEAD')
    msg = (p.get('message') or '').strip()
    if msg:
        return mutate(R, 'tag', '-a', name, '-m', msg, sha)
    return mutate(R, 'tag', name, sha)


@route('POST', 'tag-delete')
def api_tag_delete(p):
    R = repo_path(p)
    return mutate(R, 'tag', '-d', rev_arg(p.get('name'), 'nome de tag'))


@route('POST', 'tag-push')
def api_tag_push(p):
    R = repo_path(p)
    name = rev_arg(p.get('name'), 'nome de tag')
    remote = remote_arg(p.get('remote') or 'origin')
    if p.get('delete'):
        return mutate(R, 'push', remote, '--delete', 'refs/tags/' + name, timeout=300)
    return mutate(R, 'push', remote, 'refs/tags/' + name, timeout=300)


@route('POST', 'stash')
def api_stash(p):
    R = repo_path(p)
    args = ['stash', 'push']
    if p.get('untracked', True):
        args.append('-u')
    if (p.get('message') or '').strip():
        args += ['-m', p['message'].strip()]
    return mutate(R, *args)


@route('POST', 'stash-op')
def api_stash_op(p):
    R = repo_path(p)
    op = p.get('op')
    if op not in ('apply', 'pop', 'drop'):
        raise GitError('Operação de stash inválida.')
    idx = _int(p.get('index'), 0, 0, 100000)
    return mutate(R, 'stash', op, f'stash@{{{idx}}}')


@route('POST', 'fetch')
def api_fetch(p):
    R = repo_path(p)
    if p.get('remote'):
        return mutate(R, 'fetch', '--prune', remote_arg(p['remote']), timeout=600)
    return mutate(R, 'fetch', '--all', '--prune', timeout=600)


@route('POST', 'pull')
def api_pull(p):
    R = repo_path(p)
    mode = {'ff': ['--no-rebase'], 'ffonly': ['--ff-only'], 'rebase': ['--rebase']}.get(p.get('mode'), ['--no-rebase'])
    return mutate(R, 'pull', '--no-edit', *mode, timeout=600)


def _config(R, key):
    return run_git(R, ['config', '--get', key], check=False)[1].strip()


@route('POST', 'push')
def api_push(p):
    R = repo_path(p)
    branch = git(R, 'symbolic-ref', '--short', '-q', 'HEAD', check=False).strip()
    if not branch:
        raise GitError('HEAD destacado: faça checkout de um branch para dar push.')
    force = ['--force-with-lease'] if p.get('force') else []
    if p.get('remote'):
        remote = remote_arg(p['remote'])
        target = rev_arg(p.get('branch') or branch, 'nome de branch')
        up = ['-u'] if p.get('setUpstream') else []
        return mutate(R, 'push', *up, *force, remote, f'refs/heads/{branch}:refs/heads/{target}', timeout=600)
    remote = _config(R, f'branch.{branch}.remote')
    merge = _config(R, f'branch.{branch}.merge')
    if remote and merge and remote != '.':
        return mutate(R, 'push', *force, remote, f'refs/heads/{branch}:{merge}', timeout=600)
    return mutate(R, 'push', *force, timeout=600)


@route('POST', 'remote-add')
def api_remote_add(p):
    R = repo_path(p)
    url = (p.get('url') or '').strip()
    if not url or url.startswith('-'):
        raise GitError('URL inválida.')
    res = mutate(R, 'remote', 'add', remote_arg(p.get('name')), url)
    if p.get('fetch'):
        try:
            mutate(R, 'fetch', remote_arg(p.get('name')), timeout=600)
        except GitError as e:
            res['warning'] = 'Remoto adicionado, mas o fetch falhou: ' + e.message
    return res


@route('POST', 'remote-remove')
def api_remote_remove(p):
    R = repo_path(p)
    return mutate(R, 'remote', 'remove', remote_arg(p.get('name')))


@route('POST', 'remote-url')
def api_remote_url(p):
    R = repo_path(p)
    url = (p.get('url') or '').strip()
    if not url or url.startswith('-'):
        raise GitError('URL inválida.')
    return mutate(R, 'remote', 'set-url', remote_arg(p.get('name')), url)


@route('POST', 'op')
def api_op(p):
    R = repo_path(p)
    op = repo_operation(_GITDIR.get(R) or os.path.join(R, '.git'))
    action = p.get('action')
    if not op:
        raise GitError('Nenhuma operação em andamento.')
    if action not in ('abort', 'continue', 'skip'):
        raise GitError('Ação inválida.')
    cmd = {'merge': 'merge', 'rebase': 'rebase', 'cherry-pick': 'cherry-pick', 'revert': 'revert', 'am': 'am'}[op]
    if op == 'merge' and action == 'continue':
        return mutate(R, 'commit', '--no-edit')
    if action == 'skip' and op not in ('rebase', 'cherry-pick', 'revert', 'am'):
        raise GitError('Não é possível pular nesta operação.')
    return mutate(R, cmd, '--' + action, timeout=300)


@route('POST', 'resolve')
def api_resolve(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    side = p.get('side')
    with repo_lock(R):
        if side in ('ours', 'theirs'):
            run_git(R, ['checkout', '--' + side, '--', path], record=True)
            run_git(R, ['add', '--', path], record=True)
        elif side == 'delete':
            run_git(R, ['rm', '-q', '--', path], record=True)
        elif side == 'resolved':
            run_git(R, ['add', '--', path], record=True)
        else:
            raise GitError('Opção inválida.')
    return {'ok': True}


def _spawn(cmd, cwd=None, console=False):
    kw = {}
    if IS_WIN:
        kw['creationflags'] = (subprocess.CREATE_NEW_CONSOLE if console else subprocess.DETACHED_PROCESS) \
            | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kw['start_new_session'] = True
    try:
        subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, **kw)
    except OSError as e:
        raise GitError(f'Não foi possível abrir: {e}')


def open_path(target, reveal=False):
    if IS_WIN:
        if reveal:
            subprocess.Popen(f'explorer /select,"{target}"')
        else:
            try:
                os.startfile(target)
            except OSError as e:
                raise GitError(f'Não foi possível abrir: {e}')
    elif IS_MAC:
        _spawn(['open', '-R', target] if reveal else ['open', target])
    else:
        opener = shutil.which('xdg-open') or shutil.which('gio')
        if not opener:
            raise GitError('xdg-open não encontrado.')
        t = os.path.dirname(target) if reveal else target
        _spawn([opener, t] if not opener.endswith('gio') else [opener, 'open', t])


@route('POST', 'reveal')
def api_reveal(p):
    R = repo_path(p)
    if not p.get('path'):
        open_path(R)
    else:
        full = safe_join(R, p['path'])
        open_path(full, reveal=not p.get('open'))
    return {'ok': True}


def _git_bash():
    git_exe = shutil.which('git')
    if not git_exe:
        return None
    base = os.path.dirname(os.path.dirname(git_exe))
    cand = os.path.join(base, 'git-bash.exe')
    return cand if os.path.isfile(cand) else None


@route('POST', 'terminal')
def api_terminal(p):
    R = repo_path(p)
    if IS_WIN:
        wt = shutil.which('wt')
        if wt:
            _spawn([wt, '-d', R])
        elif _git_bash():
            _spawn([_git_bash(), f'--cd={R}'])
        else:
            _spawn([os.environ.get('COMSPEC', 'cmd.exe'), '/K'], cwd=R, console=True)
        return {'ok': True}
    if IS_MAC:
        _spawn(['open', '-a', 'Terminal', R])
        return {'ok': True}
    for term in ('x-terminal-emulator', 'qterminal', 'gnome-terminal', 'konsole', 'xfce4-terminal', 'xterm'):
        exe = shutil.which(term)
        if exe:
            _spawn([exe], cwd=R)
            return {'ok': True}
    raise GitError('Nenhum emulador de terminal encontrado.')


class Handler(BaseHTTPRequestHandler):
    server_version = 'Polvo/' + VERSION
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        if getattr(self.server, 'verbose', False) and sys.stderr:
            sys.stderr.write('[polvo] ' + (fmt % args) + '\n')

    def _send(self, code, body, ctype, extra=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False), 'application/json; charset=utf-8')

    def do_GET(self):
        self._dispatch('GET')

    def do_POST(self):
        self._dispatch('POST')

    def _dispatch(self, method):
        host = (self.headers.get('Host') or '').lower()
        if host not in self.server.allowed_hosts:
            return self._send(403, 'Host não permitido', 'text/plain; charset=utf-8')
        u = urlparse(self.path)
        if u.path.startswith('/api/'):
            return self._api(method, u)
        if method != 'GET':
            return self._send(405, 'Método não permitido', 'text/plain; charset=utf-8')
        if u.path == '/healthz':
            return self._send(200, APP, 'text/plain; charset=utf-8')
        entry = STATIC.get(u.path)
        if not entry:
            return self._send(404, 'Não encontrado', 'text/plain; charset=utf-8')
        fname, ctype = entry
        try:
            with open(os.path.join(WEB_DIR, fname), 'rb') as fh:
                data = fh.read()
        except OSError:
            return self._send(404, 'Não encontrado', 'text/plain; charset=utf-8')
        extra = {}
        if fname == 'index.html':
            data = data.replace(b'__POLVO_TOKEN__', TOKEN.encode())
            extra = {'Content-Security-Policy': PAGE_CSP, 'X-Frame-Options': 'DENY'}
        self._send(200, data, ctype, extra)

    def _api(self, method, u):
        tok = (self.headers.get('X-Polvo-Token') or '').encode('utf-8', 'replace')
        if not hmac.compare_digest(tok, TOKEN.encode()):
            return self._json(403, {'error': 'Sessão expirada: recarregue a página (F5).'})
        LAST_SEEN[0] = time.time()
        name = u.path[5:]
        fn = ROUTES.get((method, name))
        if not fn:
            return self._json(404, {'error': f'Rota desconhecida: {method} {name}'})
        try:
            if method == 'GET':
                params = {k: v[-1] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
            else:
                n = int(self.headers.get('Content-Length') or 0)
                if n > 64 * 1024 * 1024:
                    raise GitError('Requisição grande demais.')
                params = json.loads(self.rfile.read(n).decode('utf-8') or '{}') if n else {}
                if not isinstance(params, dict):
                    raise GitError('JSON inválido.')
            res = fn(params)
            if isinstance(res, Raw):
                return self._send(200, res.data, res.ctype, res.headers)
            self._json(200, res if res is not None else {'ok': True})
        except GitError as e:
            self._json(e.status, {'error': e.message, 'detail': e.detail, 'cmd': e.cmd})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            traceback.print_exc()
            self._json(500, {'error': f'Erro interno: {e}', 'detail': traceback.format_exc()})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = not IS_WIN


def existing_instance(port):
    try:
        with urlopen(f'http://127.0.0.1:{port}/healthz', timeout=0.7) as r:
            return r.read().decode().strip() == APP
    except Exception:
        return False


def find_chromium():
    if IS_WIN:
        bases = [os.environ.get(v) for v in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA')]
        rels = [r'Google\Chrome\Application\chrome.exe', r'Microsoft\Edge\Application\msedge.exe',
                r'BraveSoftware\Brave-Browser\Application\brave.exe', r'Chromium\Application\chrome.exe',
                r'Vivaldi\Application\vivaldi.exe']
        for rel in rels:
            for base in filter(None, bases):
                cand = os.path.join(base, rel)
                if os.path.isfile(cand):
                    return cand
        return shutil.which('chrome') or shutil.which('msedge')
    if IS_MAC:
        apps = ['Google Chrome', 'Microsoft Edge', 'Brave Browser', 'Chromium', 'Vivaldi', 'Arc']
        for root in ('/Applications', os.path.expanduser('~/Applications')):
            for app in apps:
                cand = os.path.join(root, f'{app}.app', 'Contents', 'MacOS', app)
                if os.path.isfile(cand):
                    return cand
        return None
    for exe in ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'brave-browser',
                'microsoft-edge', 'vivaldi'):
        path = shutil.which(exe)
        if path:
            return path
    return None


def open_browser(url, browser=None):
    browser = browser or os.environ.get('POLVO_BROWSER')
    if browser:
        parts = shlex.split(browser, posix=not IS_WIN)
        _spawn([x.strip('"') for x in parts] + [url])
        return
    path = find_chromium()
    if path:
        prof = os.path.join(CONF_DIR, 'browser-profile')
        os.makedirs(prof, exist_ok=True)
        extra = ['--no-sandbox'] if hasattr(os, 'geteuid') and os.geteuid() == 0 else []
        if not IS_WIN and not IS_MAC:
            extra.append('--class=Polvo')
        _spawn([path, f'--app={url}', f'--user-data-dir={prof}', '--no-first-run',
                '--no-default-browser-check', '--window-size=1500,920', *extra])
        return
    webbrowser.open(url)


def main():
    ap = argparse.ArgumentParser(prog='polvo', description='Polvo — cliente Git visual local (estilo GitKraken).')
    ap.add_argument('repo', nargs='?', help='repositório para abrir (padrão: pasta atual, se for um repositório)')
    ap.add_argument('-p', '--port', type=int, default=int(os.environ.get('POLVO_PORT', DEFAULT_PORT)))
    ap.add_argument('--no-browser', action='store_true', help='não abre a janela automaticamente')
    ap.add_argument('--browser', help='comando do navegador (ex.: "firefox --new-window")')
    ap.add_argument('--idle-exit', type=int, default=0, metavar='SEG',
                    help='encerra o servidor após SEG segundos sem a interface aberta')
    ap.add_argument('-v', '--verbose', action='store_true', help='mostra as requisições HTTP')
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')

    repo = None
    cand = os.path.abspath(os.path.expanduser(args.repo)) if args.repo else os.getcwd()
    code, out, _ = run_git(cand if os.path.isdir(cand) else os.getcwd(), ['rev-parse', '--show-toplevel'], check=False)
    if code == 0 and os.path.isdir(cand):
        repo = os.path.normpath(out.strip())
    elif args.repo:
        print(f'Aviso: {cand} não é um repositório Git; abrindo a tela inicial.', file=sys.stderr)
    frag = '#open=' + quote(repo) if repo else ''

    if existing_instance(args.port):
        url = f'http://127.0.0.1:{args.port}/{frag}'
        print(f'Polvo já está rodando em http://127.0.0.1:{args.port}/ — abrindo a janela.')
        if not args.no_browser:
            open_browser(url, args.browser)
        return

    server = None
    for port in range(args.port, args.port + 30):
        try:
            server = Server(('127.0.0.1', port), Handler)
            break
        except OSError:
            continue
    if not server:
        sys.exit('Não encontrei uma porta livre.')
    server.verbose = args.verbose
    server.allowed_hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
    url = f'http://127.0.0.1:{port}/'
    print(f'🐙 Polvo {VERSION} rodando em {url}  (Ctrl+C para sair)', flush=True)
    if not args.no_browser:
        threading.Timer(0.25, open_browser, [url + frag, args.browser]).start()

    if args.idle_exit > 0:
        def watchdog():
            while True:
                time.sleep(15)
                if time.time() - LAST_SEEN[0] > args.idle_exit:
                    print('Interface fechada há algum tempo — encerrando.')
                    server.shutdown()
                    return
        threading.Thread(target=watchdog, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nAté mais! 🐙')
    finally:
        server.server_close()


if __name__ == '__main__':
    main()

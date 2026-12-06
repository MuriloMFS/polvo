#!/usr/bin/env python3

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import html
import itertools
import json
import os
import re
import secrets
import shlex
import shutil
import ssl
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
import urllib.error
import urllib.request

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
# Comandos que criam commits: recebem o nome/e-mail do perfil (se o repositório não tiver o seu).
COMMIT_CMDS = {'commit', 'merge', 'rebase', 'cherry-pick', 'revert', 'stash', 'pull', 'am'}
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
    '/icons.js': ('icons.js', 'text/javascript; charset=utf-8'),
    '/vendor/highlight.min.js': ('vendor/highlight.min.js', 'text/javascript; charset=utf-8'),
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
    ('is already used by worktree', 'Esse branch já está aberto em outra worktree. Abra a worktree dele (barra lateral) ou escolha outro branch.'),
    ('is already checked out at', 'Esse branch já está aberto em outra worktree. Abra a worktree dele (barra lateral) ou escolha outro branch.'),
    ('CONFLICT', 'Conflitos encontrados. Resolva os arquivos em conflito e depois continue.'),
    ('would be overwritten by', 'Suas alterações locais seriam sobrescritas. Faça commit ou stash antes.'),
    ('Please commit your changes or stash them', 'Faça commit ou stash das suas alterações antes.'),
    ('not fully merged', 'O branch não está totalmente mesclado.'),
    ('terminal prompts disabled', 'O remoto pediu login. Conecte sua conta do GitHub/GitLab em Contas (ícone de pessoa na barra).'),
    ('could not read Username', 'O remoto pediu login. Conecte sua conta do GitHub/GitLab em Contas (ícone de pessoa na barra).'),
    ('Authentication failed', 'Falha de autenticação no remoto: o token da conta pode ter expirado ou estar sem permissão.'),
    ('Permission denied (publickey', 'Acesso SSH negado: sua chave SSH não está cadastrada nesse servidor. Dá para trocar o remoto para HTTPS e usar a conta conectada.'),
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


def _env(read_only, literal=True):
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_EDITOR='true', GIT_SEQUENCE_EDITOR='true',
               GIT_MERGE_AUTOEDIT='no', GIT_PAGER='cat', PAGER='cat')
    # Caminhos vindos da interface são sempre literais. Mas comandos que montam
    # pathspecs internamente (ex.: `stash -u` roda `git clean -- :/`) quebram com isso.
    if literal:
        env['GIT_LITERAL_PATHSPECS'] = '1'
    else:
        env.pop('GIT_LITERAL_PATHSPECS', None)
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


def run_git(repo, args, *, stdin=None, check=True, timeout=90, record=False, raw=False, literal=True, env_extra=None,
            cred_account=None):
    cmd = ['git', '-c', 'core.quotepath=off', '-c', 'color.ui=false', '-c', 'protocol.ext.allow=never']
    shown = 'git ' + ' '.join(shlex.quote(a) for a in args)
    if isinstance(stdin, str):
        stdin = stdin.encode('utf-8')
    env = _env(not record, literal)
    if args and args[0] in COMMIT_CMDS:
        env.update(profile_identity_env(repo))
    if env_extra:
        env.update(env_extra)
    if args and args[0] in NETWORK_CMDS:
        _add_ssh_env(repo, env)
        # Contas conectadas: um credential helper só para este comando (o token nunca vai na linha de comando).
        cfg, cenv = cred_config(repo, args[0], cred_account)
        cmd += cfg
        env.update(cenv)
    cmd += args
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


def mutate(R, *args, timeout=120, stdin=None, **kw):
    with repo_lock(R):
        _, out, err = run_git(R, list(args), record=True, timeout=timeout, stdin=stdin, **kw)
    return {'ok': True, 'output': '\n'.join(x for x in (out.strip(), err.strip()) if x)}


# ---------------------------------------------------------------- desfazer / refazer
#
# Cada ação que move refs é registrada como uma lista de "partes" reversíveis:
#   move     — HEAD/branch atual foi de `before` para `after` (commit, reset, merge, rebase…)
#   checkout — HEAD trocou de `from` para `to` ({branch, sha})
#   branch   — branch criado (create=True) ou excluído (create=False) em `sha`
#   rename   — branch renomeado de `old` para `new`
#   tag      — tag criada/excluída (guarda o objeto apontado, inclusive tag anotada)
# Desfazer aplica as partes ao contrário; refazer, na ordem. Antes de cada passo o
# estado atual é conferido: se o repositório mudou por fora, a ação é recusada.

UNDO = {}
_UNDO_LOCK = threading.Lock()
UNDO_MAX = 50


def _ref_target(R, ref):
    code, out, _ = run_git(R, ['rev-parse', '-q', '--verify', ref], check=False)
    return out.strip() if code == 0 and out.strip() else None


def _head_ref(R):
    branch = run_git(R, ['symbolic-ref', '--short', '-q', 'HEAD'], check=False)[1].strip() or None
    return {'branch': branch, 'sha': _ref_target(R, 'HEAD')}


def _dirty(R):
    return bool(git(R, '--no-optional-locks', 'status', '--porcelain', '--untracked-files=no').strip())


def _stacks(R):
    return UNDO.setdefault(R, {'undo': [], 'redo': []})


def record_undo(R, label, parts):
    parts = [x for x in parts if x]
    if not parts:
        return
    with _UNDO_LOCK:
        st = _stacks(R)
        st['undo'].append({'label': label, 'parts': parts})
        del st['undo'][:-UNDO_MAX]
        st['redo'].clear()


def undo_info(R):
    with _UNDO_LOCK:
        st = UNDO.get(R) or {'undo': [], 'redo': []}
        return ({'label': st['undo'][-1]['label']} if st['undo'] else None,
                {'label': st['redo'][-1]['label']} if st['redo'] else None)


class tracked:
    """Registra no histórico de desfazer o movimento do HEAD causado pelo bloco."""

    def __init__(self, R, label, mode='hard'):
        self.R, self.label, self.mode = R, label, mode

    def __enter__(self):
        self.before = _head_ref(self.R)
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            after = _head_ref(self.R)
            b0, b1 = self.before, after
            if b0['sha'] and b1['sha'] and b0['sha'] != b1['sha'] and b0['branch'] == b1['branch']:
                record_undo(self.R, self.label, [{'k': 'move', 'branch': b0['branch'], 'before': b0['sha'],
                                                  'after': b1['sha'], 'mode': self.mode}])
        return False


class StaleUndo(GitError):
    pass


def _apply_part(R, part, forward, verb):
    k = part['k']
    stale = StaleUndo(f'O repositório mudou desde essa ação (talvez por outro programa); não dá para {verb} com segurança. '
                      'Ela foi tirada do histórico de desfazer.')
    if k == 'move':
        src, dst = (part['before'], part['after']) if forward else (part['after'], part['before'])
        cur = _head_ref(R)
        if cur['sha'] != src or cur['branch'] != part['branch']:
            raise stale
        if part['mode'] == 'hard' and _dirty(R):
            raise GitError(f'Há alterações não commitadas. Faça commit ou stash antes de {verb}.')
        run_git(R, ['reset', '--' + part['mode'], dst, '--'], record=True)
    elif k == 'checkout':
        src, dst = (part['from'], part['to']) if forward else (part['to'], part['from'])
        cur = _head_ref(R)
        if cur['sha'] != src['sha'] or cur['branch'] != src['branch']:
            raise stale
        if dst['branch']:
            run_git(R, ['checkout', dst['branch'], '--'], record=True)
        else:
            run_git(R, ['checkout', '--detach', dst['sha'], '--'], record=True)
    elif k == 'branch':
        ref = 'refs/heads/' + part['name']
        if part['create'] == forward:
            if _ref_target(R, ref):
                raise stale
            run_git(R, ['branch', part['name'], part['sha']], record=True)
        else:
            if _ref_target(R, ref) != part['sha']:
                raise stale
            if _head_ref(R)['branch'] == part['name']:
                raise GitError(f'Faça checkout de outro branch antes de {verb} (o branch {part["name"]} está em uso).')
            run_git(R, ['branch', '-D', part['name']], record=True)
    elif k == 'rename':
        old, new = (part['old'], part['new']) if forward else (part['new'], part['old'])
        if not _ref_target(R, 'refs/heads/' + old) or _ref_target(R, 'refs/heads/' + new):
            raise stale
        run_git(R, ['branch', '-m', old, new], record=True)
    elif k == 'tag':
        ref = 'refs/tags/' + part['name']
        if part['create'] == forward:
            if _ref_target(R, ref):
                raise stale
            run_git(R, ['update-ref', ref, part['target'], ''], record=True)
        else:
            if _ref_target(R, ref) != part['target']:
                raise stale
            run_git(R, ['update-ref', '-d', ref, part['target']], record=True)


def _undo_redo(R, redo):
    verb = 'refazer' if redo else 'desfazer'
    with repo_lock(R):
        with _UNDO_LOCK:
            st = _stacks(R)
            src, dst = (st['redo'], st['undo']) if redo else (st['undo'], st['redo'])
            if not src:
                raise GitError('Nada para ' + verb + '.')
            entry = src[-1]
        gd = _GITDIR.get(R) or os.path.join(R, '.git')
        if repo_operation(gd):
            raise GitError(f'Há um {repo_operation(gd)} em andamento. Conclua ou aborte antes de {verb}.')
        parts = entry['parts'] if redo else list(reversed(entry['parts']))
        try:
            for part in parts:
                _apply_part(R, part, redo, verb)
        except StaleUndo:
            # Ação vencida: descarta para não travar o resto da pilha.
            with _UNDO_LOCK:
                if src and src[-1] is entry:
                    src.pop()
            raise
        with _UNDO_LOCK:
            src.pop()
            dst.append(entry)
    return {'ok': True, 'label': entry['label']}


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


def branch_rewritten(R, head):
    """True quando o branch divergiu do upstream porque VOCÊ reescreveu commits que já tinham sido enviados
    (amend, rebase, squash): o commit que está no remoto já foi o topo deste branch (está no reflog dele).
    Aí o certo é force push, não pull (o pull juntaria as duas versões dos mesmos commits e daria conflito)."""
    if not (head.get('branch') and head.get('upstream') and head.get('ahead') and head.get('behind')):
        return False
    up = run_git(R, ['rev-parse', '-q', '--verify', f'refs/remotes/{head["upstream"]}^{{commit}}'], check=False)[1].strip()
    if not up:
        return False
    log = run_git(R, ['reflog', 'show', '--format=%H', '-n', '300', f'refs/heads/{head["branch"]}', '--'], check=False)[1].split()
    return up in log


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


LOG_FMT = '%H%x1f%P%x1f%an%x1f%ae%x1f%at%x1f%s%x1f%b%x1e'
PREVIEW_MAX = 160


def parse_log(out):
    res = []
    for rec in out.split('\x1e'):
        rec = rec.lstrip('\n')
        if not rec:
            continue
        f = rec.split('\x1f')
        if len(f) < 6:
            continue
        body = ' | '.join(l.strip() for l in (f[6] if len(f) > 6 else '').splitlines() if l.strip())
        res.append({'sha': f[0], 'parents': f[1].split(), 'author': f[2], 'email': f[3],
                    'time': int(f[4] or 0), 'subject': f[5],
                    'preview': body[:PREVIEW_MAX] + ('…' if len(body) > PREVIEW_MAX else '')})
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
    return {'ok': True, 'version': VERSION, 'profile': load_profiles()['active']}


def _load_recent_file(path):
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
        return [x for x in data if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def _save_recent_file(path, lst):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(lst[:20], fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except OSError:
        pass


def recent_file():
    """Os repositórios recentes são de cada perfil."""
    return os.path.join(PROFILES_DIR, active_profile()['id'], 'recent.json')


def load_recent():
    return _load_recent_file(recent_file())


def save_recent(lst):
    _save_recent_file(recent_file(), lst)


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
    acc = p.get('account') if isinstance(p.get('account'), str) else None
    run_git(parent, ['clone', '--', url, dest], record=True, timeout=3600, cred_account=acc or '')
    chosen = find_account(acc) if acc else None
    if not chosen:
        cands = accounts_for_host(parse_remote_url(url)[1])
        chosen = cands[0] if len(cands) == 1 else None
    if chosen:
        # Lembra a conta usada e já aplica a identidade de commit dela neste repositório.
        run_git(dest, ['config', '--local', 'polvo.account', chosen['id']], check=False)
        apply_identity(dest, chosen)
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
    head['rewritten'] = branch_rewritten(R, head)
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
    undo, redo = undo_info(R)
    identity, account = repo_account_info(R, remotes, head)
    return {
        'path': R, 'name': os.path.basename(R) or R, 'head': head, 'operation': op, 'opInfo': op_info,
        'status': {'staged': staged, 'unstaged': unstaged, 'conflicted': conflicted, 'truncated': truncated},
        'branches': branches, 'remotes': remotes, 'tags': tags, 'stashes': stashes,
        'statusSig': s1, 'refsSig': s2, 'undo': undo, 'redo': redo,
        'identity': identity, 'account': account, 'worktrees': list_worktrees(R),
        'profile': public_profile(active_profile()), 'profileHint': profile_hint(R, remotes),
    }


def _ref_list(v):
    if not v:
        return set()
    try:
        lst = json.loads(v) if isinstance(v, str) else v
    except ValueError:
        raise GitError('Lista de refs inválida.')
    if not isinstance(lst, list):
        raise GitError('Lista de refs inválida.')
    return {x for x in lst if isinstance(x, str) and x.startswith('refs/') and not x.startswith('refs/-')}


@route('GET', 'log')
def api_log(p):
    R = repo_path(p)
    limit = _int(p.get('limit'), 1000, 1, 200000)
    order = '--topo-order' if p.get('order') == 'topo' else '--date-order'
    hide, solo = _ref_list(p.get('hide')), _ref_list(p.get('solo'))
    args = ['log', order, f'--max-count={limit + 1}', '--format=' + LOG_FMT]
    stdin = None
    if hide or solo:
        # Ocultar/solo: lista explícita de refs (via stdin, para não estourar a linha de comando).
        refs = [r for r in git(R, 'for-each-ref', '--format=%(refname)', 'refs/heads', 'refs/remotes', 'refs/tags').split()
                if not r.endswith('/HEAD')]
        refs = [r for r in refs if r in solo] if solo else [r for r in refs if r not in hide]
        if not solo and head_valid(R):
            refs.append('HEAD')
        if not refs:
            return {'commits': [], 'truncated': False}
        args.append('--stdin')
        stdin = '\n'.join(refs) + '\n'
    else:
        args += ['--branches', '--remotes', '--tags']
        if head_valid(R):
            args.append('HEAD')
    code, out, err = run_git(R, args, check=False, timeout=180, stdin=stdin)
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


def ws_opts(p):
    """Ignorar espaços em branco no diff: 'all' (-w) ou 'change' (-b, só a quantidade)."""
    return {'all': ['-w'], 'change': ['-b']}.get(p.get('ws') or '', [])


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
    ws = ws_opts(p)
    if p.get('base'):
        return _diff_result(git(R, 'diff', *DIFF_OPTS, *ws, f'-U{ctx}', '-M', rev_arg(p.get('base')), sha, '--', *paths))
    parents = git(R, 'rev-list', '--parents', '-n1', sha, '--').split()[1:]
    if parents:
        out = git(R, 'diff', *DIFF_OPTS, *ws, f'-U{ctx}', '-M', parents[0], sha, '--', *paths)
    else:
        out = git(R, 'show', '--format=', *DIFF_OPTS, *ws, f'-U{ctx}', sha, '--', *paths)
    return _diff_result(out)


@route('GET', 'wipdiff')
def api_wipdiff(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    old = p.get('oldPath') or None
    kind = p.get('kind')
    ctx = _int(p.get('context'), 3, 0, 100000)
    opts = DIFF_OPTS + ws_opts(p) + [f'-U{ctx}']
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


FILES_MAX = 30000


@route('GET', 'files')
def api_files(p):
    """Arquivos do repositório (rastreados), para a paleta de comandos."""
    R = repo_path(p)
    out = run_git(R, ['ls-files', '-z'], check=False, timeout=60)[1]
    files = [f for f in out.split('\0') if f]
    return {'files': files[:FILES_MAX], 'truncated': len(files) > FILES_MAX}


@route('GET', 'read-file')
def api_read_file(p):
    """Conteúdo atual de um arquivo do repositório (para o editor do Polvo)."""
    R = repo_path(p)
    full = safe_join(R, p.get('path'))
    if not os.path.isfile(full):
        raise GitError('Arquivo não encontrado.', status=404)
    with open(full, 'rb') as fh:
        data = fh.read(MAX_TEXT + 1)
    if len(data) > MAX_TEXT:
        return {'editable': False, 'reason': 'Arquivo grande demais para editar aqui.'}
    if b'\0' in data:
        return {'editable': False, 'reason': 'Arquivo binário.'}
    try:
        return {'editable': True, 'content': data.decode('utf-8')}
    except UnicodeDecodeError:
        return {'editable': False, 'reason': 'O arquivo não está em UTF-8.'}


@route('POST', 'delete-file')
def api_delete_file(p):
    """Apaga um arquivo do disco (vira uma exclusão nas alterações, que dá para commitar ou descartar)."""
    R = repo_path(p)
    full = safe_join(R, p.get('path'))
    if not (os.path.isfile(full) or os.path.islink(full)):
        raise GitError('Arquivo não encontrado.')
    os.remove(full)
    note_activity(R, f'(polvo) arquivo apagado: {p.get("path")}')
    return {'ok': True}


def _file_patch(R, p):
    path = path_arg(p.get('path'))
    kind, sha = p.get('kind'), p.get('sha')
    opts = DIFF_OPTS + ['--binary']
    if sha:
        sha = rev_arg(sha)
        parents = git(R, 'rev-list', '--parents', '-n1', sha, '--').split()[1:]
        old = [path_arg(p['oldPath'])] if p.get('oldPath') else []
        if parents:
            return git(R, 'diff', *opts, '-M', parents[0], sha, '--', *old, path)
        return git(R, 'show', '--format=', *opts, sha, '--', path)
    if kind == 'staged':
        return git(R, 'diff', '--cached', '-M', *opts, '--', path)
    if kind == 'untracked':
        return run_git(R, ['diff', '--no-index', *opts, '--', '/dev/null', path], check=False)[1]
    return git(R, 'diff', *opts, '--', path)


@route('GET', 'file-patch')
def api_file_patch(p):
    """Patch (git diff) das alterações de um arquivo: no WIP (kind) ou num commit (sha)."""
    R = repo_path(p)
    patch = _file_patch(R, p)
    if not patch.strip():
        raise GitError('Esse arquivo não tem alterações para virar patch.')
    return {'patch': patch}


@route('POST', 'save-patch')
def api_save_patch(p):
    """Salva o patch de um arquivo em ~/Downloads (sem sobrescrever) e mostra na pasta."""
    R = repo_path(p)
    patch = _file_patch(R, p)
    if not patch.strip():
        raise GitError('Esse arquivo não tem alterações para virar patch.')
    folder = os.path.expanduser('~/Downloads')
    if not os.path.isdir(folder):
        folder = os.path.expanduser('~')
    base = re.sub(r'[^A-Za-z0-9._-]+', '-', os.path.basename(path_arg(p.get('path')))) or 'alteracoes'
    dest = os.path.join(folder, base + '.patch')
    n = 2
    while os.path.exists(dest):
        dest = os.path.join(folder, f'{base}-{n}.patch')
        n += 1
    with open(dest, 'w', encoding='utf-8', newline='') as fh:
        fh.write(patch)
    if p.get('reveal'):
        try:
            open_path(dest, reveal=True)
        except GitError:
            pass
    return {'ok': True, 'file': dest}


@route('POST', 'restore-file')
def api_restore_file(p):
    """Volta um arquivo (no stage e no disco) para a versão de um commit."""
    R = repo_path(p)
    sha, path = rev_arg(p.get('sha')), path_arg(p.get('path'))
    with tracked(R, f'Restaurar {path} de {sha[:7]}'):
        return mutate(R, 'restore', f'--source={sha}', '--staged', '--worktree', '--', path)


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
    note_activity(R, f'(polvo) arquivo editado: {path}')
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
    if local and p.get('clear'):
        for key in ('user.name', 'user.email'):
            run_git(cwd, ['config', '--local', '--unset', key], check=False, record=True)
        return {'ok': True}
    for key, val in (('user.name', p.get('name')), ('user.email', p.get('email'))):
        if isinstance(val, str) and val.strip():
            run_git(cwd, ['config', scope, key, val.strip()], record=True)
    return {'ok': True}


# ---------------------------------------------------------------- worktrees

def list_worktrees(R):
    """Worktrees do repositório (a principal primeiro), como no `git worktree list --porcelain`."""
    out = run_git(R, ['worktree', 'list', '--porcelain'], check=False)[1]
    here = os.path.normcase(os.path.realpath(R))
    res, cur = [], None
    for line in out.splitlines() + ['']:
        if not line:
            if cur:
                res.append(cur)
            cur = None
            continue
        key, _, val = line.partition(' ')
        if key == 'worktree':
            cur = {'path': val, 'head': '', 'branch': None, 'detached': False, 'locked': False, 'prunable': False, 'bare': False}
            cur['current'] = os.path.normcase(os.path.realpath(val)) == here
        elif cur is not None:
            if key == 'HEAD':
                cur['head'] = val
            elif key == 'branch':
                cur['branch'] = val.replace('refs/heads/', '', 1)
            elif key in ('detached', 'locked', 'prunable', 'bare'):
                cur[key] = True
    for i, w in enumerate(res):
        w['main'] = i == 0
        w['exists'] = os.path.isdir(w['path'])
    return res


def _worktree_path(R, path):
    """Uma worktree deste repositório (pelo caminho), ou erro."""
    want = os.path.normcase(os.path.realpath(os.path.expanduser(path or '')))
    for w in list_worktrees(R):
        if os.path.normcase(os.path.realpath(w['path'])) == want:
            return w
    raise GitError('Worktree não encontrada.')


@route('POST', 'worktree-add')
def api_worktree_add(p):
    """Cria uma worktree: um branch existente (branch) ou um novo (new=True, a partir de start)."""
    R = repo_path(p)
    path = os.path.realpath(os.path.expanduser((p.get('path') or '').strip()))
    if not p.get('path') or not os.path.isabs(path):
        raise GitError('Informe a pasta da worktree.')
    if os.path.exists(path) and (not os.path.isdir(path) or os.listdir(path)):
        raise GitError('Essa pasta já existe e não está vazia.' if os.path.isdir(path) else 'Já existe um arquivo com esse nome.')
    branch = rev_arg(p.get('branch'), 'nome de branch')
    if p.get('new'):
        start = rev_arg(p.get('start') or 'HEAD')
        res = mutate(R, 'worktree', 'add', '-b', branch, path, start, timeout=600)
    else:
        res = mutate(R, 'worktree', 'add', path, branch, timeout=600)
    res['path'] = path
    return res


@route('POST', 'worktree-remove')
def api_worktree_remove(p):
    R = repo_path(p)
    w = _worktree_path(R, p.get('path'))
    if w['main']:
        raise GitError('A worktree principal não pode ser removida.')
    if w['current']:
        raise GitError('Abra outra worktree antes de remover esta.')
    return mutate(R, 'worktree', 'remove', *(['--force'] if p.get('force') else []), w['path'])


@route('POST', 'worktree-prune')
def api_worktree_prune(p):
    R = repo_path(p)
    return mutate(R, 'worktree', 'prune', '-v')


# ---------------------------------------------------------------- editor externo
#
# (id, nome, comandos de terminal, app do macOS, como abrir numa linha)
EDITORS = [
    ('vscode', 'VS Code', ['code'], ['Visual Studio Code'], 'goto'),
    ('cursor', 'Cursor', ['cursor'], ['Cursor'], 'goto'),
    ('antigravity', 'Antigravity', ['antigravity-ide', 'antigravity'], ['Antigravity IDE', 'Antigravity'], 'goto'),
    ('windsurf', 'Windsurf', ['windsurf'], ['Windsurf'], 'goto'),
    ('vscodium', 'VSCodium', ['codium'], ['VSCodium'], 'goto'),
    ('zed', 'Zed', ['zed', 'zeditor'], ['Zed'], 'colon'),
    ('sublime', 'Sublime Text', ['subl'], ['Sublime Text'], 'colon'),
    ('idea', 'IntelliJ IDEA', ['idea', 'idea-ultimate', 'idea-community'], ['IntelliJ IDEA', 'IntelliJ IDEA CE', 'IntelliJ IDEA Ultimate'], 'jetbrains'),
    ('webstorm', 'WebStorm', ['webstorm'], ['WebStorm'], 'jetbrains'),
    ('pycharm', 'PyCharm', ['pycharm', 'charm', 'pycharm-community'], ['PyCharm', 'PyCharm CE'], 'jetbrains'),
    ('studio', 'Android Studio', ['studio', 'android-studio'], ['Android Studio'], 'jetbrains'),
    ('xcode', 'Xcode', ['xed'], ['Xcode'], 'xed'),
]
# CLIs que vêm dentro do app no macOS (funcionam mesmo sem "instalar o comando no PATH")
MAC_CLI = {'vscode': 'Contents/Resources/app/bin/code', 'cursor': 'Contents/Resources/app/bin/cursor',
           'antigravity': 'Contents/Resources/app/bin/antigravity-ide',
           'windsurf': 'Contents/Resources/app/bin/windsurf', 'vscodium': 'Contents/Resources/app/bin/codium'}


def _mac_app(names):
    for root in ('/Applications', os.path.expanduser('~/Applications')):
        for n in names:
            path = os.path.join(root, f'{n}.app')
            if os.path.isdir(path):
                return path
    return None


def _editor_launcher(ed):
    """(comando base, modo de linha) do editor, ou None se não estiver instalado."""
    eid, _, clis, apps, mode = ed
    for c in clis:
        if shutil.which(c):
            return [shutil.which(c)], mode
    if IS_MAC:
        app = _mac_app(apps)
        if app:
            cli = os.path.join(app, MAC_CLI.get(eid, ''))
            if eid in MAC_CLI and os.path.isfile(cli):
                return [cli], mode
            return ['open', '-a', app], 'none'
    return None


def available_editors():
    return [{'id': e[0], 'label': e[1]} for e in EDITORS if _editor_launcher(e)]


def editor_args(base, mode, target, line):
    if not line:
        return base + [target]
    if mode == 'goto':
        return base + ['-g', f'{target}:{line}']
    if mode == 'colon':
        return base + [f'{target}:{line}']
    if mode in ('jetbrains', 'xed'):
        return base + ['--line', str(line), target]
    return base + [target]


@route('GET', 'editors')
def api_editors(p):
    s = load_app_settings()
    return {'editors': available_editors(), 'editor': s['editor'], 'editorCmd': s['editorCmd']}


@route('POST', 'open-editor')
def api_open_editor(p):
    """Abre o repositório, um arquivo dele (path, na linha line) ou uma das suas worktrees no editor escolhido."""
    R = repo_path(p)
    if p.get('worktree'):
        target = _worktree_path(R, p['worktree'])['path']
    elif p.get('path'):
        target = safe_join(R, p['path'])
    else:
        target = R
    line = _int(p.get('line'), 0, 0, 10 ** 7) or None
    s = load_app_settings()
    if s['editor'] == 'custom':
        cmd = s['editorCmd'].strip()
        if not cmd:
            raise GitError('Defina o comando do editor em Preferências → Geral.')
        parts = shlex.split(cmd, posix=not IS_WIN)
        if any('{file}' in x for x in parts):
            args = [x.replace('{file}', target).replace('{line}', str(line or 1)) for x in parts]
        else:
            args = parts + [target]
        _spawn(args, cwd=R)
        return {'ok': True, 'editor': parts[0]}
    eds = [e for e in EDITORS if e[0] == s['editor']] or EDITORS
    for ed in eds:
        lau = _editor_launcher(ed)
        if lau:
            _spawn(editor_args(lau[0], lau[1], target, line), cwd=R)
            return {'ok': True, 'editor': ed[1]}
        if s['editor']:
            raise GitError(f'{ed[1]} não foi encontrado. Escolha outro editor em Preferências → Geral.')
    raise GitError('Nenhum editor encontrado (VS Code, Cursor, Zed, Sublime, IntelliJ…). Escolha um em Preferências → Geral.')


# ---------------------------------------------------------------- preferências do sistema
#
# Valem para todos os perfis (tema, grafo, pull, auto-fetch…). O que é de cada perfil (contas,
# autor dos commits, abas) fica no perfil; o que é de cada repositório, no .git/config dele.

APP_SETTINGS_FILE = os.path.join(CONF_DIR, 'settings.json')
APP_DEFAULTS = {'theme': 'sober', 'order': 'date', 'limit': 1000, 'pullMode': 'ff', 'autoFetch': 0, 'defaultBranch': 'main',
                'editor': '', 'editorCmd': ''}
APP_CHOICES = {'theme': ('sober', 'vivid', 'light', 'system'), 'order': ('date', 'topo'),
               'limit': (300, 1000, 2000, 5000, 20000), 'pullMode': ('ff', 'ffonly', 'rebase')}


def _app_clean(key, val):
    if key in APP_CHOICES:
        if key == 'limit':
            val = _int(val, -1, -1, 10 ** 6)
        return val if val in APP_CHOICES[key] else None
    if key == 'editor':
        return val if val in ('', 'custom') or val in {e[0] for e in EDITORS} else None
    if key == 'editorCmd':
        return val.strip()[:400] if isinstance(val, str) else None
    if key == 'autoFetch':
        v = _int(val, -1, -1, 1000)
        return v if 0 <= v <= 60 else None
    if key == 'defaultBranch':
        v = (val or '').strip() if isinstance(val, str) else ''
        if not v or len(v) > 100 or v.startswith('-'):
            return None
        ok = run_git(os.path.expanduser('~'), ['check-ref-format', '--branch', v], check=False)[0] == 0
        return v if ok else None
    return None


def load_app_settings():
    data = {}
    try:
        with open(APP_SETTINGS_FILE, encoding='utf-8') as fh:
            raw = json.load(fh)
        if isinstance(raw, dict):
            for k, v in raw.items():
                if k in APP_DEFAULTS:
                    try:
                        c = _app_clean(k, v)
                    except GitError:
                        c = None
                    if c is not None:
                        data[k] = c
    except (OSError, ValueError):
        pass
    return {**APP_DEFAULTS, **data}


@route('GET', 'app-settings')
def api_app_settings(p):
    return {'settings': load_app_settings(), 'defaults': APP_DEFAULTS, 'fresh': not os.path.exists(APP_SETTINGS_FILE)}


@route('POST', 'app-settings')
def api_app_settings_save(p):
    cur = load_app_settings()
    for k, v in (p.get('settings') or {}).items():
        if k not in APP_DEFAULTS:
            continue
        c = _app_clean(k, v)
        if c is None:
            raise GitError(f'Valor inválido para {k}.')
        cur[k] = c
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = APP_SETTINGS_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(cur, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, APP_SETTINGS_FILE)
    return {'settings': cur}


# ---------------------------------------------------------------- perfis
#
# Cada perfil (ex.: Trabalho, Pessoal) tem nome e e-mail de commit, as contas que usa e os seus
# repositórios recentes. As contas ficam num cadastro único (o token é guardado uma vez só) e cada
# perfil marca quais usa: só as do perfil ativo vão para o git nos push/pull/fetch/clone.
# Na primeira vez, o perfil "Padrão" é criado com tudo o que já existia.

PROFILES_FILE = os.path.join(CONF_DIR, 'profiles.json')
PROFILES_DIR = os.path.join(CONF_DIR, 'profiles')
PROFILE_COLORS = ['#27c5b8', '#4f8cff', '#a970ff', '#ff7a59', '#f2b134', '#3fb950', '#ff5c8a', '#8b949e']
EMAIL_RE = re.compile(r'^[^@\s<>]+@[^@\s<>]+$')
_PROF_LOCK = threading.RLock()


def _save_profiles(data):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = PROFILES_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, PROFILES_FILE)


def load_profiles():
    with _PROF_LOCK:
        try:
            with open(PROFILES_FILE, encoding='utf-8') as fh:
                data = json.load(fh)
            profs = [x for x in data.get('profiles', []) if isinstance(x, dict) and x.get('id') and x.get('name')]
            if profs:
                for x in profs:
                    x['accounts'] = [a for a in x.get('accounts') or [] if isinstance(a, str)]
                if data.get('active') not in {x['id'] for x in profs}:
                    data['active'] = profs[0]['id']
                return {'active': data['active'], 'profiles': profs}
        except (OSError, ValueError, AttributeError):
            pass
        # Primeira vez: perfil "Padrão" com todas as contas e os recentes que já existiam.
        pid = secrets.token_hex(6)
        prof = {'id': pid, 'name': 'Padrão', 'color': PROFILE_COLORS[0], 'commitName': '', 'commitEmail': '',
                'accounts': [a['id'] for a in load_accounts()], 'created': int(time.time()), 'migrated': True}
        data = {'active': pid, 'profiles': [prof]}
        _save_profiles(data)
        old = _load_recent_file(RECENT_FILE)
        if old:
            _save_recent_file(os.path.join(PROFILES_DIR, pid, 'recent.json'), old)
        return data


def active_profile():
    data = load_profiles()
    return next(x for x in data['profiles'] if x['id'] == data['active'])


def active_accounts():
    ids = set(active_profile()['accounts'])
    return [a for a in load_accounts() if a['id'] in ids]


def public_profile(x):
    return {k: x.get(k) for k in ('id', 'name', 'color', 'commitName', 'commitEmail', 'accounts', 'migrated')}


def profile_add_account(acc_id):
    with _PROF_LOCK:
        data = load_profiles()
        for x in data['profiles']:
            if x['id'] == data['active'] and acc_id not in x['accounts']:
                x['accounts'].append(acc_id)
                _save_profiles(data)


def profiles_drop_account(acc_id):
    with _PROF_LOCK:
        data = load_profiles()
        for x in data['profiles']:
            x['accounts'] = [a for a in x['accounts'] if a != acc_id]
        _save_profiles(data)


def effective_identity(R, cfg=None):
    """Quem assina os commits feitos pelo Polvo neste repositório, e de onde veio."""
    local = {}
    for line in run_git(R, ['config', '--local', '--get-regexp', r'^user\.(name|email)$'], check=False)[1].splitlines():
        k, _, v = line.partition(' ')
        local[k.lower()] = v.strip()
    if local.get('user.email'):
        return {'name': local.get('user.name', ''), 'email': local['user.email'], 'source': 'repo'}
    prof = active_profile()
    if prof.get('commitEmail'):
        return {'name': prof.get('commitName') or '', 'email': prof['commitEmail'], 'source': 'profile'}
    if cfg is None:
        cfg = {}
        for line in run_git(R, ['config', '--get-regexp', r'^user\.(name|email)$'], check=False)[1].splitlines():
            k, _, v = line.partition(' ')
            cfg[k.lower()] = v.strip()
    return {'name': cfg.get('user.name', ''), 'email': cfg.get('user.email', ''), 'source': 'global' if cfg.get('user.email') else ''}


def profile_identity_env(repo):
    """Variáveis para o git usar o nome/e-mail do perfil, a menos que o repositório tenha o seu (user.email local).
    O autor original é preservado pelo git em amend, rebase e cherry-pick; só o committer muda."""
    try:
        prof = active_profile()
    except Exception:
        return {}
    email = prof.get('commitEmail')
    if not email or not repo or not os.path.isdir(repo):
        return {}
    if run_git(repo, ['config', '--local', '--get', 'user.email'], check=False)[1].strip():
        return {}
    name = prof.get('commitName') or email.split('@')[0]
    return {'GIT_AUTHOR_NAME': name, 'GIT_AUTHOR_EMAIL': email, 'GIT_COMMITTER_NAME': name, 'GIT_COMMITTER_EMAIL': email}


def profile_hint(R, remotes):
    """Se o servidor de um remoto só tem conta em outro perfil, sugere trocar para ele.
    Usa a URL original do remoto (antes de url.insteadOf), como o git config guarda."""
    data = load_profiles()
    active = data['active']
    pool = load_accounts()
    raw = {}
    for line in run_git(R, ['config', '--get-regexp', r'^remote\..*\.url$'], check=False)[1].splitlines():
        k, _, v = line.partition(' ')
        raw[k[len('remote.'):-len('.url')]] = v.strip()
    for r in sorted(remotes, key=lambda r: (r['name'] != 'origin', r['name'])):
        host = parse_remote_url(raw.get(r['name']) or r.get('url'))[1]
        if not host or accounts_for_host(host):
            continue
        ids = {a['id'] for a in pool if _host_only(a['host']) == _host_only(host)}
        if not ids:
            continue
        for x in data['profiles']:
            if x['id'] != active and ids & set(x['accounts']):
                return {'id': x['id'], 'name': x['name'], 'color': x.get('color'), 'host': host, 'remote': r['name']}
    return None


@route('GET', 'profiles')
def api_profiles(p):
    data = load_profiles()
    return {'active': data['active'], 'profiles': [public_profile(x) for x in data['profiles']],
            'accounts': [public_account(a) for a in load_accounts()], 'colors': PROFILE_COLORS}


@route('POST', 'profile-save')
def api_profile_save(p):
    """Cria (sem id) ou edita um perfil."""
    name = (p.get('name') or '').strip()
    if not name or len(name) > 40:
        raise GitError('Dê um nome ao perfil (até 40 caracteres).')
    email = (p.get('commitEmail') or '').strip()
    if email and not EMAIL_RE.match(email):
        raise GitError('E-mail de commit inválido.')
    color = p.get('color') if p.get('color') in PROFILE_COLORS else None
    known = {a['id'] for a in load_accounts()}
    accounts = p.get('accounts')
    with _PROF_LOCK:
        data = load_profiles()
        if any(x['name'].lower() == name.lower() and x['id'] != p.get('id') for x in data['profiles']):
            raise GitError(f'Já existe um perfil chamado “{name}”.')
        if p.get('id'):
            prof = next((x for x in data['profiles'] if x['id'] == p['id']), None)
            if not prof:
                raise GitError('Perfil não encontrado.')
        else:
            if len(data['profiles']) >= 20:
                raise GitError('Limite de 20 perfis.')
            used = {x.get('color') for x in data['profiles']}
            prof = {'id': secrets.token_hex(6), 'created': int(time.time()), 'accounts': [],
                    'color': next((c for c in PROFILE_COLORS if c not in used), PROFILE_COLORS[0])}
            data['profiles'].append(prof)
        prof['name'] = name
        prof['commitName'] = (p.get('commitName') or '').strip()[:120]
        prof['commitEmail'] = email
        if color:
            prof['color'] = color
        if isinstance(accounts, list):
            prof['accounts'] = [a for a in dict.fromkeys(accounts) if isinstance(a, str) and a in known]
        _save_profiles(data)
    _PR_CACHE.clear()
    return {'profile': public_profile(prof)}


@route('POST', 'profile-switch')
def api_profile_switch(p):
    with _PROF_LOCK:
        data = load_profiles()
        if not any(x['id'] == p.get('id') for x in data['profiles']):
            raise GitError('Perfil não encontrado.')
        data['active'] = p['id']
        _save_profiles(data)
    _PR_CACHE.clear()
    return {'ok': True, 'profile': public_profile(active_profile())}


@route('POST', 'profile-delete')
def api_profile_delete(p):
    """Exclui um perfil (não o ativo). Com removeAccounts, também remove as contas que só ele usava (e os tokens)."""
    with _PROF_LOCK:
        data = load_profiles()
        prof = next((x for x in data['profiles'] if x['id'] == p.get('id')), None)
        if not prof:
            raise GitError('Perfil não encontrado.')
        if prof['id'] == data['active']:
            raise GitError('Troque para outro perfil antes de excluir este.')
        data['profiles'] = [x for x in data['profiles'] if x['id'] != prof['id']]
        _save_profiles(data)
        still = {a for x in data['profiles'] for a in x['accounts']}
        orphan = [a for a in prof['accounts'] if a not in still]
    removed = []
    if p.get('removeAccounts') and orphan:
        with _ACC_LOCK:
            save_accounts([a for a in load_accounts() if a['id'] not in orphan])
        for a in orphan:
            token_delete(a)
            removed.append(a)
    shutil.rmtree(os.path.join(PROFILES_DIR, prof['id']), ignore_errors=True)
    return {'ok': True, 'removedAccounts': removed, 'orphanAccounts': [a for a in orphan if a not in removed]}


# ---------------------------------------------------------------- contas (GitHub / GitLab)
#
# Cada conta é um token pessoal (PAT) de um servidor GitHub ou GitLab. Os dados da conta
# (usuário, servidor, identidade de commit) ficam em accounts.json; o token fica no Keychain
# do macOS (fora do macOS, num arquivo com permissão 600). Nos comandos de rede, o git recebe
# um credential helper por servidor que lê o token do Keychain na hora — o token não passa
# pela linha de comando, pelo log de atividade nem pela interface.

ACCOUNTS_FILE = os.path.join(CONF_DIR, 'accounts.json')
TOKENS_FILE = os.path.join(CONF_DIR, 'tokens.json')
KEYCHAIN_SERVICE = 'Polvo'
SECURITY = '/usr/bin/security'
_ACC_LOCK = threading.RLock()
TOKEN_RE = re.compile(r'^[A-Za-z0-9_\-.~+/=]{8,512}$')
HOST_RE = re.compile(r'^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*(:\d{1,5})?$')
SAFE_USER_RE = re.compile(r'[^A-Za-z0-9._-]')
PROVIDER_NAMES = {'github': 'GitHub', 'gitlab': 'GitLab'}
_REPO_CACHE = {}
# Só para os testes automatizados: API falsa (http://127.0.0.1:porta) e tokens em arquivo em vez do Keychain.
TEST_API = os.environ.get('POLVO_TEST_API_URL', '')
USE_KEYCHAIN = IS_MAC and os.environ.get('POLVO_TOKEN_STORE') != 'file'
# Linux: chaveiro do sistema pelo Secret Service (secret-tool, do pacote libsecret).
SECRET_TOOL = shutil.which('secret-tool') if not IS_MAC and not IS_WIN else None
_SECRET = {'ok': None}


def use_secret_service():
    """True se o chaveiro do Linux está disponível (testado uma vez). Na primeira vez, migra os tokens do arquivo."""
    if not SECRET_TOOL or os.environ.get('POLVO_TOKEN_STORE') == 'file':
        return False
    if _SECRET['ok'] is None:
        try:
            p = subprocess.run([SECRET_TOOL, 'lookup', 'service', KEYCHAIN_SERVICE, 'account', '__polvo_probe__'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=10)
            _SECRET['ok'] = p.returncode in (0, 1) and not p.stderr.strip()
        except (OSError, subprocess.TimeoutExpired):
            _SECRET['ok'] = False
        if _SECRET['ok']:
            _migrate_file_tokens()
    return _SECRET['ok']


def _secret_store(acc_id, token, label):
    # O token vai pela entrada padrão: não aparece na lista de processos.
    p = subprocess.run([SECRET_TOOL, 'store', f'--label={label}', 'service', KEYCHAIN_SERVICE, 'account', acc_id],
                       input=token.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    return p.returncode == 0


def _secret_lookup(acc_id):
    try:
        p = subprocess.run([SECRET_TOOL, 'lookup', 'service', KEYCHAIN_SERVICE, 'account', acc_id],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.decode().strip() or None if p.returncode == 0 else None


def _migrate_file_tokens():
    """Tokens gravados em arquivo (antes de haver chaveiro) vão para o chaveiro, e o arquivo é limpo."""
    with _ACC_LOCK:
        d = _tok_file_load()
        if not d:
            return
        left = {k: v for k, v in d.items() if not (_secret_store(k, v, f'Polvo: {k}') and _secret_lookup(k) == v)}
        if left != d:
            _tok_file_save(left)


def token_store_name():
    return 'Keychain' if USE_KEYCHAIN else 'chaveiro do sistema' if use_secret_service() else 'arquivo local'


def load_accounts():
    try:
        with open(ACCOUNTS_FILE, encoding='utf-8') as fh:
            data = json.load(fh)
        return [a for a in data if isinstance(a, dict) and a.get('id') and a.get('host')] if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_accounts(lst):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = ACCOUNTS_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(lst, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, ACCOUNTS_FILE)


def find_account(acc_id):
    return next((a for a in load_accounts() if a['id'] == acc_id), None)


def public_account(a):
    keys = ('id', 'provider', 'host', 'username', 'name', 'avatar', 'webUrl', 'commitName', 'commitEmail', 'emails', 'added')
    return {k: a.get(k) for k in keys}


# --- cofre de tokens

def _tok_file_load():
    try:
        with open(TOKENS_FILE, encoding='utf-8') as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _tok_file_save(d):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = TOKENS_FILE + '.tmp'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(d, fh)
    os.replace(tmp, TOKENS_FILE)


def token_set(acc_id, token, label):
    if not TOKEN_RE.match(token or ''):
        raise GitError('O token tem caracteres inesperados. Copie de novo, sem espaços.')
    if USE_KEYCHAIN:
        label = re.sub(r'[^A-Za-z0-9@._: -]', '', label)[:120]
        # Pelo modo interativo (stdin), o token não aparece na lista de processos.
        cmd = f'add-generic-password -U -s "{KEYCHAIN_SERVICE}" -a "{acc_id}" -l "{label}" -w "{token}"\n'
        subprocess.run([SECURITY, '-i'], input=cmd.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        if token_get(acc_id) != token:
            raise GitError('Não consegui gravar o token no Keychain do macOS.')
        return
    if use_secret_service():
        label = re.sub(r'[^A-Za-z0-9@._: -]', '', label)[:120]
        if _secret_store(acc_id, token, label) and _secret_lookup(acc_id) == token:
            return
        raise GitError('Não consegui gravar o token no chaveiro do sistema (Secret Service).')
    with _ACC_LOCK:
        d = _tok_file_load()
        d[acc_id] = token
        _tok_file_save(d)


def token_get(acc_id):
    if USE_KEYCHAIN:
        try:
            p = subprocess.run([SECURITY, 'find-generic-password', '-s', KEYCHAIN_SERVICE, '-a', acc_id, '-w'],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return p.stdout.decode().strip() or None if p.returncode == 0 else None
    if use_secret_service():
        return _secret_lookup(acc_id) or _tok_file_load().get(acc_id)
    return _tok_file_load().get(acc_id)


def token_delete(acc_id):
    if USE_KEYCHAIN:
        subprocess.run([SECURITY, 'delete-generic-password', '-s', KEYCHAIN_SERVICE, '-a', acc_id],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        return
    if use_secret_service():
        subprocess.run([SECRET_TOOL, 'clear', 'service', KEYCHAIN_SERVICE, 'account', acc_id],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    with _ACC_LOCK:
        d = _tok_file_load()
        if d.pop(acc_id, None) is not None:
            _tok_file_save(d)


# --- git: credential helper por servidor

def _host_only(host):
    return host.split(':', 1)[0]


def cred_config(repo, cmd, account=None):
    """-c ... para o git usar o token da conta certa em cada servidor. `account`: '' = sem vínculo
    (clone), um id = conta escolhida, None = usa a conta vinculada ao repositório (polvo.account)."""
    accs = active_accounts()
    if not accs:
        return [], {}
    bound = account
    if bound is None and cmd != 'clone':
        bound = run_git(repo, ['config', '--get', 'polvo.account'], check=False)[1].strip()
    by_host = {}
    for a in accs:
        by_host.setdefault(a['host'], []).append(a)
    cfg, env = [], {}
    for i, (host, lst) in enumerate(sorted(by_host.items())):
        a = next((x for x in lst if x['id'] == bound), lst[0])
        user = SAFE_USER_RE.sub('', a.get('username') or '') or 'oauth2'
        if USE_KEYCHAIN:
            get_tok = f'{SECURITY} find-generic-password -s {KEYCHAIN_SERVICE} -a {a["id"]} -w 2>/dev/null'
        elif use_secret_service() and _secret_lookup(a['id']):
            get_tok = f'{shlex.quote(SECRET_TOOL)} lookup service {KEYCHAIN_SERVICE} account {a["id"]} 2>/dev/null'
        else:
            tok = token_get(a['id'])
            if not tok:
                continue
            env[f'POLVO_CRED_{i}'] = tok
            get_tok = f'printf %s "$POLVO_CRED_{i}"'
        helper = ('!f(){ test "$1" = get || exit 0; t=$(' + get_tok + ') || exit 0; '
                  f'printf "username=%s\\npassword=%s\\n" "{user}" "$t"; }}; f')
        base = f'https://{host}'
        cfg += ['-c', f'credential.{base}.helper=', '-c', f'credential.{base}.helper={helper}']
    return cfg, env


def parse_remote_url(url):
    """(esquema, host, caminho) de uma URL de remoto: https://h/p, ssh://git@h/p ou git@h:p."""
    url = (url or '').strip()
    m = re.match(r'^(https?)://(?:[^@/]+@)?([^/]+)/(.+?)/?$', url)
    if m:
        return m.group(1), m.group(2).lower(), m.group(3)
    m = re.match(r'^ssh://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)/?$', url)
    if m:
        return 'ssh', m.group(1).lower(), m.group(2)
    m = re.match(r'^(?:[^@/]+@)?([^/:]+):(?!/)(.+?)/?$', url)
    if m and not re.match(r'^[A-Za-z]$', m.group(1)):
        return 'ssh', m.group(1).lower(), m.group(2)
    return None, None, None


def _known_provider(host):
    h = _host_only(host)
    return 'github' if h == 'github.com' else 'gitlab' if h == 'gitlab.com' else None


def accounts_for_host(host, accs=None):
    h = _host_only(host or '')
    return [a for a in (accs if accs is not None else active_accounts()) if _host_only(a['host']) == h]


def repo_account_info(R, remotes, head):
    """Enriquece os remotos com a conta correspondente e devolve (identidade, conta do repositório)."""
    cfg = {}
    for line in run_git(R, ['config', '--get-regexp', r'^(user\.(name|email)|polvo\.account)$'], check=False)[1].splitlines():
        k, _, v = line.partition(' ')
        cfg[k.lower()] = v.strip()
    accs = active_accounts()
    bound = cfg.get('polvo.account', '')
    for r in remotes:
        scheme, host, path = parse_remote_url(r.get('url'))
        r['host'] = host
        if not host:
            continue
        cands = accounts_for_host(host, accs)
        acc = next((a for a in cands if a['id'] == bound), cands[0] if cands else None)
        web_host = acc['host'] if acc else host
        clean = re.sub(r'\.git$', '', path)
        r['ssh'] = scheme == 'ssh'
        r['provider'] = acc['provider'] if acc else _known_provider(host)
        r['webUrl'] = f'https://{web_host}/{clean}' if r['provider'] else None
        r['httpsUrl'] = f'https://{web_host}/{path}' if scheme == 'ssh' else None
        r['account'] = {'id': acc['id'], 'username': acc['username'], 'provider': acc['provider'], 'host': acc['host']} if acc else None
        r['accounts'] = len(cands)
    names = [r['name'] for r in remotes]
    main = None
    up_remote = (head.get('upstream') or '').split('/', 1)[0] if head.get('upstream') else ''
    # Prioridade: remoto da conta vinculada ao repositório, upstream do branch, origin, qualquer um com conta.
    main = next((r for r in remotes if bound and (r.get('account') or {}).get('id') == bound), None)
    for name in (up_remote, 'origin'):
        main = main or next((r for r in remotes if r['name'] == name and r.get('account')), None)
    main = main or next((r for r in remotes if r.get('account')), None)
    account = None
    if main:
        a = find_account(main['account']['id'])
        if a:
            account = {**public_account(a), 'remote': main['name'], 'bound': bound == a['id']}
    return effective_identity(R, cfg), account


def apply_identity(R, acc):
    for key, val in (('user.name', acc.get('commitName')), ('user.email', acc.get('commitEmail'))):
        if val:
            run_git(R, ['config', '--local', key, val], record=True)


# --- API HTTP dos provedores

class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Segue redirecionamentos só dentro do mesmo servidor (o token não vaza para outro host)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).netloc.lower() != urlparse(req.full_url).netloc.lower() or not newurl.startswith('https://'):
            raise urllib.error.HTTPError(req.full_url, code, 'redirecionamento para outro servidor', headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameHostRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def api_base(provider, host):
    if TEST_API:
        return f'{TEST_API.rstrip("/")}/{provider}/{host}'
    if provider == 'github':
        return 'https://api.github.com' if host == 'github.com' else f'https://{host}/api/v3'
    return f'https://{host}/api/v4'


def provider_request(provider, host, token, path, method='GET', body=None):
    url = api_base(provider, host) + path
    headers = {'Accept': 'application/json', 'User-Agent': f'Polvo/{VERSION}'}
    if provider == 'github':
        headers.update({'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
    else:
        headers['PRIVATE-TOKEN'] = token
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    name = PROVIDER_NAMES.get(provider, provider)
    try:
        with _OPENER.open(req, timeout=25) as resp:
            raw = resp.read(8 * 1024 * 1024)
            return (json.loads(raw.decode('utf-8')) if raw else None), resp.headers
    except urllib.error.HTTPError as e:
        try:
            info = json.loads(e.read(65536).decode('utf-8', 'replace'))
            msg = info.get('message') or info.get('error_description') or info.get('error') or ''
            detail = '; '.join(map(str, msg)) if isinstance(msg, list) else str(msg)
            extra = [x.get('message') or x.get('code') if isinstance(x, dict) else x for x in (info.get('errors') or [])]
            if extra:
                detail += ' — ' + '; '.join(str(x) for x in extra if x)
        except Exception:
            detail = ''
        if e.code == 401:
            raise GitError(f'{name} recusou o token (inválido, expirado ou revogado).', detail=detail)
        if e.code == 403 and 'insufficient_scope' in detail:
            raise GitError(f'O token do {name} não tem o escopo necessário para esta ação.', detail=detail)
        if e.code == 403:
            sso = 'SAML' in detail or 'SSO' in detail
            raise GitError(f'{name} negou acesso: ' + ('autorize o token para a organização (SSO).' if sso
                                                          else 'o token não tem a permissão necessária.'), detail=detail)
        if e.code == 404:
            raise GitError(f'Não encontrei a API do {name} em {host}. Confira o endereço e o tipo de servidor.', detail=detail)
        if e.code in (409, 422) and detail:
            raise GitError(f'{name} recusou: {detail}', detail=detail)
        raise GitError(f'{name} respondeu com erro HTTP {e.code}.', detail=detail)
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, ssl.SSLCertVerificationError) or 'CERTIFICATE_VERIFY_FAILED' in str(reason):
            raise GitError(f'O certificado HTTPS de {host} não é confiável para o Python.', detail=str(reason))
        raise GitError(f'Não foi possível conectar a {host}.', detail=str(reason))
    except (TimeoutError, OSError) as e:
        raise GitError(f'Não foi possível conectar a {host}.', detail=str(e))
    except ValueError:
        raise GitError(f'{host} respondeu algo que não é a API do {name}.')


def _fetch_avatar(url):
    if not url or not url.startswith('https://'):
        return ''
    try:
        req = urllib.request.Request(url, headers={'User-Agent': f'Polvo/{VERSION}'})
        with urlopen(req, timeout=10) as resp:
            ctype = (resp.headers.get('Content-Type') or '').split(';')[0].strip()
            data = resp.read(300 * 1024 + 1)
        if not ctype.startswith('image/') or len(data) > 300 * 1024 or ctype == 'image/svg+xml':
            return ''
        return f'data:{ctype};base64,' + base64.b64encode(data).decode()
    except Exception:
        return ''


def _profile(provider, host, token):
    """Valida o token e devolve os dados do usuário dono dele."""
    u, _ = provider_request(provider, host, token, '/user')
    if not isinstance(u, dict) or not (u.get('login') or u.get('username')):
        raise GitError('Resposta inesperada ao buscar o usuário do token.')
    emails = []
    if provider == 'github':
        username = u['login']
        emails.append(u.get('email') or '')
        try:
            lst, _ = provider_request(provider, host, token, '/user/emails')
            for e in sorted(lst or [], key=lambda e: not e.get('primary')):
                if e.get('verified'):
                    emails.append(e.get('email') or '')
        except GitError:
            pass
        noreply = 'users.noreply.github.com' if host == 'github.com' else f'users.noreply.{_host_only(host)}'
        emails.append(f'{u.get("id")}+{username}@{noreply}')
        web = u.get('html_url') or f'https://{host}/{username}'
        avatar = (u.get('avatar_url') or '') + ('&s=96' if '?' in (u.get('avatar_url') or '') else '?s=96')
    else:
        username = u['username']
        emails += [u.get('commit_email') or '', u.get('email') or '', u.get('public_email') or '']
        emails.append(f'{u.get("id")}-{username}@users.noreply.{_host_only(host)}')
        web = u.get('web_url') or f'https://{host}/{username}'
        avatar = u.get('avatar_url') or ''
    seen, uniq = set(), []
    for e in emails:
        e = e.strip()
        if e and '@' in e and e.lower() not in seen:
            seen.add(e.lower())
            uniq.append(e)
    return {'username': username, 'name': u.get('name') or username, 'emails': uniq, 'webUrl': web, 'avatarUrl': avatar}


def _norm_host(raw, provider):
    h = (raw or '').strip().lower()
    h = re.sub(r'^https?://', '', h).split('/', 1)[0].rstrip('.')
    if not h:
        h = 'github.com' if provider == 'github' else 'gitlab.com'
    if h == 'www.github.com':
        h = 'github.com'
    if not HOST_RE.match(h):
        raise GitError('Endereço do servidor inválido. Use só o domínio, ex.: gitlab.suaempresa.com')
    return h


@route('GET', 'accounts')
def api_accounts(p):
    """Contas do perfil ativo; as dos outros perfis vêm em `others` (com os nomes dos perfis que as usam)."""
    ids = set(active_profile()['accounts'])
    data = load_profiles()
    accs = load_accounts()
    others = []
    for a in accs:
        if a['id'] not in ids:
            names = [x['name'] for x in data['profiles'] if a['id'] in x['accounts']]
            others.append({**public_account(a), 'profiles': names})
    return {'accounts': [public_account(a) for a in accs if a['id'] in ids], 'others': others,
            'profile': public_profile(active_profile()), 'store': token_store_name()}


@route('POST', 'account-add')
def api_account_add(p):
    provider = p.get('provider')
    if provider not in PROVIDER_NAMES:
        raise GitError('Tipo de conta inválido.')
    host = _norm_host(p.get('host'), provider)
    token = (p.get('token') or '').strip()
    if not token:
        raise GitError('Cole o token de acesso.')
    if not TOKEN_RE.match(token):
        raise GitError('O token tem caracteres inesperados. Copie de novo, sem espaços.')
    prof = _profile(provider, host, token)
    with _ACC_LOCK:
        accs = load_accounts()
        acc = next((a for a in accs if a['provider'] == provider and a['host'] == host and a['username'] == prof['username']), None)
        if acc is None:
            acc = {'id': secrets.token_hex(8), 'provider': provider, 'host': host, 'added': time.time(),
                   'commitName': prof['name'], 'commitEmail': prof['emails'][0] if prof['emails'] else ''}
            accs.append(acc)
            created = True
        else:
            created = False
        acc.update(username=prof['username'], name=prof['name'], emails=prof['emails'], webUrl=prof['webUrl'])
        if not acc.get('commitEmail') and prof['emails']:
            acc['commitEmail'] = prof['emails'][0]
    avatar = _fetch_avatar(prof['avatarUrl'])
    token_set(acc['id'], token, f'Polvo: {prof["username"]}@{host}')
    with _ACC_LOCK:
        accs = [a for a in load_accounts() if a['id'] != acc['id']]
        if avatar:
            acc['avatar'] = avatar
        save_accounts(accs + [acc])
    _REPO_CACHE.pop(acc['id'], None)
    profile_add_account(acc['id'])
    return {'account': public_account(acc), 'created': created}


@route('POST', 'account-update')
def api_account_update(p):
    with _ACC_LOCK:
        accs = load_accounts()
        acc = next((a for a in accs if a['id'] == p.get('id')), None)
        if not acc:
            raise GitError('Conta não encontrada.')
        for key in ('commitName', 'commitEmail'):
            if isinstance(p.get(key), str):
                val = p[key].strip()
                if key == 'commitEmail' and val and not re.match(r'^[^@\s<>]+@[^@\s<>]+$', val):
                    raise GitError('E-mail inválido.')
                if re.search(r'[<>\n]', val):
                    raise GitError('Valor inválido.')
                acc[key] = val
        save_accounts(accs)
    return {'account': public_account(acc)}


@route('POST', 'account-remove')
def api_account_remove(p):
    with _ACC_LOCK:
        accs = load_accounts()
        if not any(a['id'] == p.get('id') for a in accs):
            raise GitError('Conta não encontrada.')
        save_accounts([a for a in accs if a['id'] != p['id']])
    profiles_drop_account(p['id'])
    token_delete(p['id'])
    _REPO_CACHE.pop(p['id'], None)
    return {'ok': True}


def _account_token(acc_id):
    acc = find_account(acc_id)
    if not acc:
        raise GitError('Conta não encontrada.')
    tok = token_get(acc_id)
    if not tok:
        raise GitError(f'O token da conta {acc["username"]}@{acc["host"]} sumiu do Keychain. Remova e conecte a conta de novo.')
    return acc, tok


@route('POST', 'account-test')
def api_account_test(p):
    acc, tok = _account_token(p.get('id'))
    prof = _profile(acc['provider'], acc['host'], tok)
    return {'ok': True, 'username': prof['username']}


def _repo_item(provider, r):
    if provider == 'github':
        return {'name': r.get('name'), 'fullName': r.get('full_name'), 'description': r.get('description') or '',
                'private': bool(r.get('private')), 'httpsUrl': r.get('clone_url'), 'sshUrl': r.get('ssh_url'),
                'webUrl': r.get('html_url'), 'updated': r.get('pushed_at') or r.get('updated_at') or ''}
    return {'name': r.get('path') or r.get('name'), 'fullName': r.get('path_with_namespace'), 'description': r.get('description') or '',
            'private': r.get('visibility') != 'public', 'httpsUrl': r.get('http_url_to_repo'), 'sshUrl': r.get('ssh_url_to_repo'),
            'webUrl': r.get('web_url'), 'updated': r.get('last_activity_at') or ''}


@route('GET', 'account-repos')
def api_account_repos(p):
    acc, tok = _account_token(p.get('id'))
    cached = _REPO_CACHE.get(acc['id'])
    if cached and time.time() - cached[0] < 120 and p.get('refresh') not in ('1', 'true'):
        return {'repos': cached[1]}
    if acc['provider'] == 'github':
        path = '/user/repos?per_page=100&sort=pushed&affiliation=owner,collaborator,organization_member&page={}'
    else:
        path = '/projects?membership=true&simple=true&per_page=100&order_by=last_activity_at&archived=false&page={}'
    repos = []
    for page in range(1, 11):
        lst, _ = provider_request(acc['provider'], acc['host'], tok, path.format(page))
        if not isinstance(lst, list):
            break
        repos += [_repo_item(acc['provider'], r) for r in lst if isinstance(r, dict)]
        if len(lst) < 100:
            break
    repos = [r for r in repos if r['httpsUrl']]
    _REPO_CACHE[acc['id']] = (time.time(), repos)
    return {'repos': repos}


@route('POST', 'account-bind')
def api_account_bind(p):
    R = repo_path(p)
    acc_id = p.get('id') or ''
    if acc_id:
        acc = find_account(acc_id)
        if not acc:
            raise GitError('Conta não encontrada.')
        run_git(R, ['config', '--local', 'polvo.account', acc_id], record=True)
        if p.get('identity'):
            apply_identity(R, acc)
    else:
        run_git(R, ['config', '--local', '--unset', 'polvo.account'], check=False, record=True)
    return {'ok': True}


@route('POST', 'account-identity')
def api_account_identity(p):
    R = repo_path(p)
    acc = find_account(p.get('id'))
    if not acc:
        raise GitError('Conta não encontrada.')
    if not acc.get('commitEmail'):
        raise GitError('Esta conta ainda não tem e-mail de commit. Defina em Contas.')
    apply_identity(R, acc)
    return {'ok': True, 'name': acc.get('commitName'), 'email': acc.get('commitEmail')}


@route('POST', 'remote-to-https')
def api_remote_to_https(p):
    R = repo_path(p)
    name = remote_arg(p.get('name') or 'origin')
    url = _config(R, f'remote.{name}.url')
    scheme, host, path = parse_remote_url(url)
    if scheme != 'ssh':
        raise GitError('Este remoto já não usa SSH.')
    cands = accounts_for_host(host)
    web_host = cands[0]['host'] if cands else host
    new = f'https://{web_host}/{path}'
    res = mutate(R, 'remote', 'set-url', name, new)
    push_url = _config(R, f'remote.{name}.pushurl')
    if push_url and parse_remote_url(push_url)[0] == 'ssh':
        mutate(R, 'remote', 'set-url', '--push', name, new)
    res['url'] = new
    return res


@route('POST', 'open-url')
def api_open_url(p):
    url = p.get('url') or ''
    if not re.match(r'^https://[^\s"\'<>]+$', url):
        raise GitError('Link inválido.')
    webbrowser.open(url)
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
    staged = [path_arg(x) for x in p.get('staged') or []]
    res = {'ok': True}
    if tracked:
        res = mutate(R, 'restore', '--worktree', '--', *tracked)
    if untracked:
        res = mutate(R, 'clean', '-f', '-q', '--', *untracked)
    if staged:
        # Preparados: o que existe no HEAD volta para a versão do HEAD (stage e disco); o que é novo sai do stage e do disco.
        has_head = head_valid(R)
        in_head = [x for x in staged if has_head and run_git(R, ['cat-file', '-e', f'HEAD:{x}'], check=False)[0] == 0]
        new = [x for x in staged if x not in in_head]
        if in_head:
            res = mutate(R, 'restore', '--source=HEAD', '--staged', '--worktree', '--', *in_head)
        if new:
            res = mutate(R, 'rm', '-f', '-q', '--cached', '--ignore-unmatch', '--', *new)
            for x in new:
                full = safe_join(R, x)
                if os.path.isfile(full) or os.path.islink(full):
                    os.remove(full)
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
    subject = msg.strip().splitlines()[0][:60]
    with tracked(R, ('Emendar commit' if p.get('amend') else 'Commit') + f' “{subject}”', mode='soft'):
        return mutate(R, *args, stdin=msg)


def _has_stash(R):
    return run_git(R, ['rev-parse', '-q', '--verify', 'refs/stash'], check=False)[1].strip()


@route('POST', 'checkout')
def api_checkout(p):
    R = repo_path(p)
    kind = p.get('kind') or 'local'
    ref = rev_arg(p.get('ref'))
    message = ''
    before = _head_ref(R)
    created = None
    with repo_lock(R):
        stashed = False
        if p.get('autostash'):
            before = _has_stash(R)
            run_git(R, ['stash', 'push', '-u', '-m', f'polvo: autostash (checkout {ref})'], record=True, literal=False)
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
                    created = local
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
    after = _head_ref(R)
    if after != before and after['sha']:
        parts = []
        if created:
            parts.append({'k': 'branch', 'create': True, 'name': created, 'sha': after['sha']})
        if before['sha']:
            parts.append({'k': 'checkout', 'from': before, 'to': after})
        record_undo(R, f'Checkout de {after["branch"] or after["sha"][:7]}', parts)
    return {'ok': True, 'message': message}


@route('POST', 'branch')
def api_branch(p):
    R = repo_path(p)
    name = branch_name_arg(R, p.get('name'))
    at = rev_arg(p.get('at') or 'HEAD')
    before = _head_ref(R)
    if p.get('checkout'):
        res = mutate(R, 'checkout', '-b', name, at, '--')
    else:
        res = mutate(R, 'branch', name, at)
    sha = _ref_target(R, 'refs/heads/' + name)
    parts = [{'k': 'branch', 'create': True, 'name': name, 'sha': sha}]
    if p.get('checkout') and before['sha']:
        parts.append({'k': 'checkout', 'from': before, 'to': _head_ref(R)})
    record_undo(R, f'Criar branch {name}', parts)
    return res


@route('POST', 'branch-delete')
def api_branch_delete(p):
    R = repo_path(p)
    name = rev_arg(p.get('name'), 'nome de branch')
    sha = _ref_target(R, 'refs/heads/' + name)
    res = mutate(R, 'branch', '-D' if p.get('force') else '-d', name)
    if sha:
        record_undo(R, f'Excluir branch {name}', [{'k': 'branch', 'create': False, 'name': name, 'sha': sha}])
    return res


@route('POST', 'branch-rename')
def api_branch_rename(p):
    R = repo_path(p)
    old = rev_arg(p.get('old'), 'nome de branch')
    new = branch_name_arg(R, p.get('new'))
    res = mutate(R, 'branch', '-m', old, new)
    record_undo(R, f'Renomear {old} → {new}', [{'k': 'rename', 'old': old, 'new': new}])
    return res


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
    ref = rev_arg(p.get('ref'))
    with tracked(R, f'Merge de {ref}'):
        return mutate(R, *args, ref)


@route('POST', 'rebase')
def api_rebase(p):
    R = repo_path(p)
    onto = rev_arg(p.get('onto'))
    with tracked(R, f'Rebase sobre {onto}'):
        return mutate(R, 'rebase', onto, timeout=300)


def _is_merge(R, sha):
    return len(git(R, 'rev-list', '--parents', '-n1', sha, '--').split()) > 2


MULTI_MAX = 200


def _sha_list(p):
    """Lista de commits de `shas` (lista ou texto separado por vírgulas), na ordem recebida, sem repetidos."""
    raw = p.get('shas')
    if isinstance(raw, str):
        raw = [x for x in raw.split(',') if x.strip()]
    if not isinstance(raw, list) or not raw:
        raise GitError('Nenhum commit selecionado.')
    if len(raw) > MULTI_MAX:
        raise GitError(f'Selecione no máximo {MULTI_MAX} commits.')
    out = []
    for x in raw:
        s = rev_arg(str(x).strip())
        if s not in out:
            out.append(s)
    return out


@route('POST', 'cherry-pick')
def api_cherry_pick(p):
    R = repo_path(p)
    if p.get('shas'):
        shas = _sha_list(p)  # do mais antigo para o mais novo
        if len(shas) > 1:
            if any(_is_merge(R, s) for s in shas):
                raise GitError('Há commits de merge na seleção: faça o cherry-pick deles um por vez.')
            with tracked(R, f'Cherry-pick de {len(shas)} commits'):
                return mutate(R, 'cherry-pick', *shas, timeout=600)
        p = {**p, 'sha': shas[0]}
    sha = rev_arg(p.get('sha'))
    with tracked(R, f'Cherry-pick de {sha[:7]}'):
        return mutate(R, 'cherry-pick', *(['-m', '1'] if _is_merge(R, sha) else []), sha)


@route('POST', 'revert')
def api_revert(p):
    R = repo_path(p)
    if p.get('shas'):
        shas = _sha_list(p)  # do mais novo para o mais antigo
        if len(shas) > 1:
            if any(_is_merge(R, s) for s in shas):
                raise GitError('Há commits de merge na seleção: reverta-os um por vez.')
            with tracked(R, f'Revert de {len(shas)} commits'):
                return mutate(R, 'revert', '--no-edit', *shas, timeout=600)
        p = {**p, 'sha': shas[0]}
    sha = rev_arg(p.get('sha'))
    with tracked(R, f'Revert de {sha[:7]}'):
        return mutate(R, 'revert', '--no-edit', *(['-m', '1'] if _is_merge(R, sha) else []), sha)


def _squash_info(R, shas):
    """Confere se os commits podem virar um só: seguidos na linha principal do HEAD e sem merges."""
    info = {'ok': False, 'reason': '', 'base': '', 'published': False, 'messages': [], 'order': []}
    if len(shas) < 2:
        info['reason'] = 'Selecione pelo menos 2 commits.'
        return info
    line = git(R, 'rev-list', '--first-parent', f'--max-count={PLAN_MAX}', 'HEAD', '--').split()
    pos = {s: i for i, s in enumerate(line)}
    full = [git(R, 'rev-parse', '--verify', '--quiet', s + '^{commit}').strip() for s in shas]
    if any(s not in pos for s in full):
        info['reason'] = 'Só dá para juntar commits do branch atual (que estão no histórico do HEAD).'
        return info
    idx = sorted(pos[s] for s in full)
    if idx[-1] - idx[0] != len(idx) - 1:
        info['reason'] = 'Os commits precisam ser seguidos, sem outros commits no meio.'
        return info
    order = [line[i] for i in reversed(idx)]  # do mais antigo para o mais novo
    above = line[:idx[0]]  # commits depois da seleção, que serão reaplicados
    if any(_is_merge(R, s) for s in order + above):
        info['reason'] = 'Há commits de merge na seleção ou depois dela: o squash precisa de histórico linear.'
        return info
    oldest = order[0]
    parents = git(R, 'rev-list', '--parents', '-n1', oldest, '--').split()[1:]
    info['base'] = parents[0] if parents else 'ROOT'
    info['published'] = bool(run_git(R, ['for-each-ref', '--contains', oldest, '--count=1', '--format=%(refname)', 'refs/remotes'],
                                     check=False)[1].strip())
    info['messages'] = [git(R, 'log', '-1', '--format=%B', s, '--').rstrip('\n') for s in order]
    info['order'] = order
    info['after'] = len(above)
    info['ok'] = True
    return info


@route('GET', 'multi-info')
def api_multi_info(p):
    """O que dá para fazer com vários commits selecionados no grafo."""
    R = repo_path(p)
    shas = _sha_list(p)
    commits = []
    for s in shas:
        in_head = run_git(R, ['merge-base', '--is-ancestor', s, 'HEAD'], check=False)[0] == 0
        commits.append({'sha': s, 'inHead': in_head, 'merge': _is_merge(R, s)})
    return {'commits': commits, 'squash': _squash_info(R, shas)}


@route('POST', 'squash')
def api_squash(p):
    """Junta commits seguidos do branch atual num só, com a mensagem escolhida (via rebase interativo)."""
    R = repo_path(p)
    info = _squash_info(R, _sha_list(p))
    if not info['ok']:
        raise GitError(info['reason'])
    message = p.get('message')
    if not isinstance(message, str) or not message.strip():
        message = '\n\n'.join(m for m in info['messages'] if m.strip())
    order = info['order']
    edits = {order[0]: {'action': 'pick'}}
    for s in order[1:-1]:
        edits[s] = {'action': 'fixup'}
    edits[order[-1]] = {'action': 'squash', 'message': message}
    return api_rebase_interactive({**p, 'base': info['base'], 'edits': edits, 'label': f'Squash de {len(order)} commits'})


@route('GET', 'compare')
def api_compare(p):
    """Arquivos alterados entre dois commits (base → sha)."""
    R = repo_path(p)
    base, sha = rev_arg(p.get('base')), rev_arg(p.get('sha'))
    files = parse_name_status_z(git(R, 'diff', '--name-status', '-z', '-M', base, sha, '--'))
    stats = parse_numstat_z(git(R, 'diff', '--numstat', '-z', '-M', base, sha, '--'))
    for x in files:
        a, d = stats.get(x['path'], (0, 0))
        x['add'], x['del'], x['binary'] = a, d, a is None
    ahead = git(R, 'rev-list', '--count', f'{base}..{sha}', '--').strip()
    behind = git(R, 'rev-list', '--count', f'{sha}..{base}', '--').strip()
    return {'base': git(R, 'rev-parse', base).strip(), 'sha': git(R, 'rev-parse', sha).strip(),
            'files': files[:MAX_FILES], 'truncated': len(files) > MAX_FILES, 'ahead': int(ahead or 0), 'behind': int(behind or 0)}


@route('POST', 'reset')
def api_reset(p):
    R = repo_path(p)
    mode = p.get('mode')
    if mode not in ('soft', 'mixed', 'hard'):
        raise GitError('Modo de reset inválido.')
    sha = rev_arg(p.get('sha'))
    with tracked(R, f'Reset {mode} para {sha[:7]}', mode=mode):
        return mutate(R, 'reset', '--' + mode, sha, '--')


@route('POST', 'tag')
def api_tag(p):
    R = repo_path(p)
    name = tag_name_arg(R, p.get('name'))
    sha = rev_arg(p.get('sha') or 'HEAD')
    msg = (p.get('message') or '').strip()
    res = mutate(R, 'tag', '-a', name, '-m', msg, sha) if msg else mutate(R, 'tag', name, sha)
    record_undo(R, f'Criar tag {name}', [{'k': 'tag', 'create': True, 'name': name,
                                           'target': _ref_target(R, 'refs/tags/' + name)}])
    return res


@route('POST', 'tag-delete')
def api_tag_delete(p):
    R = repo_path(p)
    name = rev_arg(p.get('name'), 'nome de tag')
    target = _ref_target(R, 'refs/tags/' + name)
    res = mutate(R, 'tag', '-d', name)
    if target:
        record_undo(R, f'Excluir tag {name}', [{'k': 'tag', 'create': False, 'name': name, 'target': target}])
    return res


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
    return mutate(R, *args, literal=False)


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
    with tracked(R, 'Pull'):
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
        return _with_pr_link(mutate(R, 'push', *up, *force, remote, f'refs/heads/{branch}:refs/heads/{target}', timeout=600))
    remote = _config(R, f'branch.{branch}.remote')
    merge = _config(R, f'branch.{branch}.merge')
    if remote and merge and remote != '.':
        return _with_pr_link(mutate(R, 'push', *force, remote, f'refs/heads/{branch}:{merge}', timeout=600))
    return _with_pr_link(mutate(R, 'push', *force, timeout=600))


PR_LINK_RE = re.compile(r'(https://\S+?/(?:-/merge_requests/new\?\S+|pull/new/\S+|merge_requests/\d+|pull/\d+))')


def _with_pr_link(res):
    m = PR_LINK_RE.search(res.get('output') or '')
    if m:
        res['prUrl'] = m.group(1)
    return res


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
    if action == 'skip' and op not in ('rebase', 'cherry-pick', 'revert', 'am'):
        raise GitError('Não é possível pular nesta operação.')
    gd = _GITDIR.get(R) or os.path.join(R, '.git')
    if op == 'rebase':
        # durante o rebase o HEAD fica destacado: o "antes" é o ORIG_HEAD e o branch vem de head-name
        head_name = (_read(os.path.join(gd, 'rebase-merge', 'head-name')) or
                     _read(os.path.join(gd, 'rebase-apply', 'head-name'))).strip()
        before = {'branch': head_name[11:] if head_name.startswith('refs/heads/') else None,
                  'sha': _ref_target(R, 'ORIG_HEAD')}
    else:
        before = _head_ref(R)
    res = mutate(R, 'commit', '--no-edit') if op == 'merge' and action == 'continue' else \
        mutate(R, cmd, '--' + action, timeout=300)
    if action != 'abort' and not repo_operation(gd):
        after = _head_ref(R)
        if before['sha'] and after['sha'] and before['sha'] != after['sha'] and before['branch'] == after['branch']:
            record_undo(R, OP_LABELS.get(op, op), [{'k': 'move', 'branch': before['branch'], 'before': before['sha'],
                                                   'after': after['sha'], 'mode': 'hard'}])
    return res


OP_LABELS = {'merge': 'Merge', 'rebase': 'Rebase', 'cherry-pick': 'Cherry-pick', 'revert': 'Revert', 'am': 'git am'}


@route('POST', 'undo')
def api_undo(p):
    return _undo_redo(repo_path(p), redo=False)


@route('POST', 'redo')
def api_redo(p):
    return _undo_redo(repo_path(p), redo=True)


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


# ---------------------------------------------------------------- rebase interativo

REBASE_ACTIONS = ('pick', 'reword', 'squash', 'fixup', 'drop')
PLAN_MAX = 300


def _plan(R, base):
    if base == 'ROOT':
        rng = ['HEAD']
    else:
        base = rev_arg(base)
        if run_git(R, ['merge-base', '--is-ancestor', base, 'HEAD'], check=False)[0] != 0:
            raise GitError('Esse commit não faz parte do histórico do HEAD atual.')
        rng = [f'{base}..HEAD']
    out = git(R, 'log', '--reverse', f'--max-count={PLAN_MAX + 1}', '--format=%H%x1f%P%x1f%an%x1f%ae%x1f%at%x1f%B%x1e',
              *rng, '--')
    commits = []
    for rec in out.split('\x1e'):
        rec = rec.lstrip('\n')
        if not rec:
            continue
        f = rec.split('\x1f', 5)
        if len(f) < 6:
            continue
        commits.append({'sha': f[0], 'parents': f[1].split(), 'author': f[2], 'email': f[3],
                        'time': int(f[4] or 0), 'message': f[5].rstrip('\n')})
    if len(commits) > PLAN_MAX:
        raise GitError(f'Mais de {PLAN_MAX} commits no intervalo: escolha um commit base mais recente.')
    return commits


@route('GET', 'rebase-plan')
def api_rebase_plan(p):
    R = repo_path(p)
    commits = _plan(R, p.get('base') or '')
    return {'commits': commits, 'hasMerges': any(len(c['parents']) > 1 for c in commits),
            'branch': _head_ref(R)['branch']}


def _sh_quote(path):
    return "'" + path.replace('\\', '/').replace("'", "'\\''") + "'"


@route('POST', 'rebase-interactive')
def api_rebase_interactive(p):
    """Rebase interativo sem editor: o Polvo escreve o "todo" e as mensagens.

    `todo` (opcional) é a nova ordem [{sha, action, message?}]; sem ela, usa a ordem atual
    aplicando `edits` {sha: {action, message?}}. reword e mensagens de squash viram
    `exec git commit --amend -F <arquivo>` logo após o commit correspondente.
    """
    R = repo_path(p)
    base = p.get('base') or ''
    plan = _plan(R, base)
    if not plan:
        raise GitError('Não há commits para reorganizar depois desse ponto.')
    if any(len(c['parents']) > 1 for c in plan):
        raise GitError('O intervalo tem commits de merge. O rebase interativo do Polvo só funciona com histórico linear.')
    known = {c['sha']: c for c in plan}
    if p.get('todo') is not None:
        todo = p['todo']
        if not isinstance(todo, list) or sorted(x.get('sha') for x in todo if isinstance(x, dict)) != sorted(known):
            raise GitError('A lista de commits não confere com o histórico atual. Atualize e tente de novo.')
    else:
        edits = p.get('edits') or {}
        if not isinstance(edits, dict) or not set(edits) <= set(known):
            raise GitError('Commit desconhecido na edição.')
        todo = [{'sha': c['sha'], **(edits.get(c['sha']) or {'action': 'pick'})} for c in plan]
    first = next((x for x in todo if x.get('action') != 'drop'), None)
    if first is None:
        raise GitError('Todos os commits seriam descartados. Use reset se for isso mesmo que você quer.')
    if first.get('action') in ('squash', 'fixup'):
        raise GitError('O primeiro commit mantido não pode ser squash/fixup: não há commit anterior para juntar.')

    gd = _GITDIR.get(R) or os.path.join(R, '.git')
    work = os.path.join(gd, 'polvo-rebase')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    lines = []
    for i, x in enumerate(todo):
        action = x.get('action') or 'pick'
        if action not in REBASE_ACTIONS:
            raise GitError(f'Ação inválida: {action!r}')
        sha = rev_arg(x['sha'])
        lines.append(f'{"pick" if action == "reword" else action} {sha}')
        msg = x.get('message')
        if action in ('reword', 'squash') and isinstance(msg, str) and msg.strip():
            mf = os.path.join(work, f'msg-{i}.txt')
            with open(mf, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(msg.strip() + '\n')
            lines.append(f'exec git commit --amend --no-verify --allow-empty -F {_sh_quote(mf)}')
    todo_file = os.path.join(work, 'todo')
    with open(todo_file, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')
    args = ['rebase', '-i', '--autostash', '--no-autosquash', '--root' if base == 'ROOT' else rev_arg(base)]
    with tracked(R, p.get('label') or 'Rebase interativo'):
        res = mutate(R, *args, timeout=600, env_extra={'GIT_SEQUENCE_EDITOR': 'cp ' + _sh_quote(todo_file)})
    if not repo_operation(gd):
        shutil.rmtree(work, ignore_errors=True)
    return res


# ---------------------------------------------------------------- pull requests / merge requests

_PR_CACHE = {}
PR_CACHE_TTL = 60
PR_MAX = 50
CI_MAX = 20


def _pr_target(R, remote=None):
    """Remoto, conta e projeto usados para a API de PR/MR deste repositório (ou None + motivo)."""
    urls = {}
    for line in run_git(R, ['config', '--get-regexp', r'^remote\..*\.url$'], check=False)[1].splitlines():
        k, _, v = line.partition(' ')
        urls[k[len('remote.'):-len('.url')]] = v.strip()
    if not urls:
        return None, 'Este repositório não tem remotos.'
    remotes = [{'name': n, 'url': u} for n, u in urls.items()]
    up = run_git(R, ['rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'], check=False)[1].strip()
    _, account = repo_account_info(R, remotes, {'upstream': up if '/' in up else None})
    rem = next((r for r in remotes if r['name'] == remote), None) if remote else None
    if rem is None and account:
        rem = next((r for r in remotes if r['name'] == account['remote']), None)
    if rem is None:
        rem = next((r for r in remotes if r.get('provider')), remotes[0])
    if not rem.get('provider'):
        return None, f'O remoto {rem["name"]} não é do GitHub nem do GitLab (ou o servidor não tem conta conectada).'
    if not rem.get('account'):
        return {'remote': rem['name'], 'host': rem.get('host'), 'provider': rem['provider']}, \
            f'Conecte uma conta de {rem.get("host")} para ver e criar {"pull" if rem["provider"] == "github" else "merge"} requests.'
    _, _, path = parse_remote_url(rem['url'])
    path = re.sub(r'\.git$', '', path or '').strip('/')
    acc, tok = _account_token(rem['account']['id'])
    return {'remote': rem['name'], 'host': acc['host'], 'provider': acc['provider'], 'path': path,
            'webUrl': rem.get('webUrl'), 'account': acc, 'token': tok}, ''


def _pr_api(t, suffix, method='GET', body=None):
    if t['provider'] == 'github':
        base = '/repos/' + '/'.join(urllib.parse.quote(x, safe='') for x in t['path'].split('/')[:2])
    else:
        base = '/projects/' + urllib.parse.quote(t['path'], safe='')
    return provider_request(t['provider'], t['host'], t['token'], base + suffix, method=method, body=body)[0]


def _pr_norm(t, x):
    if t['provider'] == 'github':
        head, base = x.get('head') or {}, x.get('base') or {}
        hrepo, brepo = head.get('repo') or {}, base.get('repo') or {}
        return {'number': x.get('number'), 'title': x.get('title') or '', 'url': x.get('html_url') or '',
                'author': (x.get('user') or {}).get('login') or '', 'source': head.get('ref') or '', 'target': base.get('ref') or '',
                'sha': head.get('sha') or '', 'draft': bool(x.get('draft')), 'updated': x.get('updated_at') or '',
                'fork': bool(hrepo.get('full_name')) and hrepo.get('full_name') != brepo.get('full_name') or not hrepo,
                'state': x.get('state') or '', 'ci': None}
    return {'number': x.get('iid'), 'title': x.get('title') or '', 'url': x.get('web_url') or '',
            'author': (x.get('author') or {}).get('username') or '', 'source': x.get('source_branch') or '',
            'target': x.get('target_branch') or '', 'sha': x.get('sha') or '',
            'draft': bool(x.get('draft') or x.get('work_in_progress')), 'updated': x.get('updated_at') or '',
            'fork': x.get('source_project_id') not in (None, x.get('target_project_id')), 'state': x.get('state') or '',
            'ci': _gl_ci((x.get('head_pipeline') or x.get('pipeline') or {}).get('status'))}


def _gl_ci(status):
    if not status:
        return None
    if status == 'success':
        return 'success'
    if status == 'failed':
        return 'failed'
    if status in ('canceled', 'skipped'):
        return 'canceled'
    return 'running'


def _pr_ci(t, pr):
    """Status do CI do PR: success, failed, running, canceled ou None (sem CI)."""
    try:
        if t['provider'] == 'gitlab':
            full = _pr_api(t, f'/merge_requests/{int(pr["number"])}')
            return _gl_ci(((full or {}).get('head_pipeline') or {}).get('status'))
        if not pr.get('sha'):
            return None
        states = []
        st = _pr_api(t, f'/commits/{pr["sha"]}/status') or {}
        if st.get('total_count'):
            states.append({'success': 'success', 'pending': 'running'}.get(st.get('state'), 'failed'))
        runs = (_pr_api(t, f'/commits/{pr["sha"]}/check-runs?per_page=100') or {}).get('check_runs') or []
        for r in runs:
            if r.get('status') != 'completed':
                states.append('running')
            elif r.get('conclusion') in ('success', 'neutral', 'skipped'):
                states.append('success')
            elif r.get('conclusion') == 'cancelled':
                states.append('canceled')
            else:
                states.append('failed')
        for s in ('failed', 'running', 'canceled', 'success'):
            if s in states:
                return s
        return None
    except GitError:
        return None


@route('GET', 'pr-list')
def api_pr_list(p):
    """PRs/MRs abertos do repositório (do remoto ligado a uma conta), com status do CI."""
    R = repo_path(p)
    t, why = _pr_target(R, p.get('remote'))
    if not t or 'token' not in t:
        return {'available': False, 'reason': why, 'remote': (t or {}).get('remote'), 'host': (t or {}).get('host'),
                'provider': (t or {}).get('provider')}
    key = (R, t['remote'], t['account']['id'], t['path'])
    hit = _PR_CACHE.get(key)
    if hit and time.time() - hit[0] < PR_CACHE_TTL and p.get('refresh') not in ('1', 'true'):
        return hit[1]
    if t['provider'] == 'github':
        lst = _pr_api(t, f'/pulls?state=open&per_page={PR_MAX}&sort=updated&direction=desc')
        info = _pr_api(t, '') or {}
    else:
        lst = _pr_api(t, f'/merge_requests?state=opened&per_page={PR_MAX}&order_by=updated_at')
        info = _pr_api(t, '') or {}
    prs = [_pr_norm(t, x) for x in (lst or []) if isinstance(x, dict)]
    need = [x for x in prs[:CI_MAX] if x['ci'] is None]
    if need:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as ex:
            for x, ci in zip(need, ex.map(lambda x: _pr_ci(t, x), need)):
                x['ci'] = ci
    res = {'available': True, 'provider': t['provider'], 'host': t['host'], 'remote': t['remote'], 'project': t['path'],
           'webUrl': t.get('webUrl'), 'defaultBranch': info.get('default_branch') or '', 'account': t['account']['username'],
           'prs': prs}
    _PR_CACHE[key] = (time.time(), res)
    return res


def _pr_cache_clear(R):
    for k in [k for k in _PR_CACHE if k[0] == R]:
        _PR_CACHE.pop(k, None)


@route('POST', 'pr-create')
def api_pr_create(p):
    R = repo_path(p)
    t, why = _pr_target(R, p.get('remote'))
    if not t or 'token' not in t:
        raise GitError(why)
    source = rev_arg(p.get('source'), 'nome de branch')
    target = rev_arg(p.get('target'), 'nome de branch')
    title = (p.get('title') or '').strip()
    body = p.get('body') or ''
    if not title:
        raise GitError('Escreva um título.')
    if source == target:
        raise GitError('O branch de origem e o de destino são o mesmo.')
    if not _ref_target(R, f'refs/remotes/{t["remote"]}/{source}'):
        raise GitError(f'O branch {source} ainda não está em {t["remote"]}. Faça push dele primeiro.')
    kind = 'pull request' if t['provider'] == 'github' else 'merge request'
    try:
        if t['provider'] == 'github':
            x = _pr_api(t, '/pulls', 'POST', {'title': title, 'head': source, 'base': target, 'body': body,
                                              'draft': bool(p.get('draft'))})
        else:
            x = _pr_api(t, '/merge_requests', 'POST', {
                'source_branch': source, 'target_branch': target, 'description': body,
                'title': ('Draft: ' + title) if p.get('draft') and not re.match(r'(?i)^(draft|wip)\b', title) else title,
                'remove_source_branch': bool(p.get('removeSource')), 'squash': bool(p.get('squash'))})
    except GitError as e:
        d = (e.detail or '').lower()
        if 'already exist' in d:
            raise GitError(f'Já existe um {kind} aberto para o branch {source}.', detail=e.detail)
        if t['provider'] == 'gitlab' and ('scope' in d or 'permissão' in str(e) or 'escopo' in str(e)):
            raise GitError('Para criar merge requests, o token do GitLab precisa do escopo "api" (read_api não basta). '
                           'Crie um token novo com api + write_repository e atualize a conta em Contas.', detail=e.detail)
        if t['provider'] == 'github' and 'no commits between' in d:
            raise GitError(f'Não há commits de diferença entre {source} e {target}.', detail=e.detail)
        raise
    _pr_cache_clear(R)
    return {'ok': True, 'pr': _pr_norm(t, x or {})}


@route('POST', 'pr-checkout')
def api_pr_checkout(p):
    """Checkout do branch de um PR/MR. Se vier de um fork, baixa o head do PR num branch local pr/N."""
    R = repo_path(p)
    t, why = _pr_target(R, p.get('remote'))
    if not t or 'token' not in t:
        raise GitError(why)
    n = _int(p.get('number'), 0, 1, 10 ** 9)
    if not n:
        raise GitError('Número do PR inválido.')
    pr = _pr_norm(t, _pr_api(t, f'/pulls/{n}' if t['provider'] == 'github' else f'/merge_requests/{n}') or {})
    if not pr['number']:
        raise GitError('PR não encontrado.')
    remote = t['remote']
    if not pr['fork']:
        source = rev_arg(pr['source'], 'nome de branch')
        mutate(R, 'fetch', remote, f'+refs/heads/{source}:refs/remotes/{remote}/{source}', timeout=600)
        res = api_checkout({**p, 'kind': 'remote', 'ref': f'{remote}/{source}', 'local': source})
    else:
        local = f'pr/{n}'
        ref = f'refs/pull/{n}/head' if t['provider'] == 'github' else f'refs/merge-requests/{n}/head'
        mutate(R, 'fetch', remote, ref, timeout=600)
        sha = git(R, 'rev-parse', 'FETCH_HEAD').strip()
        cur = _head_ref(R)['branch']
        if cur == local:
            res = mutate(R, 'merge', '--ff-only', sha)
        else:
            if _ref_target(R, 'refs/heads/' + local):
                run_git(R, ['branch', '-f', local, sha], record=True)
            else:
                api_branch({**p, 'name': local, 'at': sha, 'checkout': False})
            res = api_checkout({**p, 'kind': 'local', 'ref': local})
    res['pr'] = pr
    return res


# ---------------------------------------------------------------- blame

@route('GET', 'blame')
def api_blame(p):
    R = repo_path(p)
    path = path_arg(p.get('path'))
    rev = p.get('rev') or ''
    args = ['blame', '--porcelain'] + ([rev_arg(rev)] if rev else []) + ['--', path]
    out = git(R, *args, timeout=180)
    if len(out) > MAX_TEXT * 3:
        raise GitError('Arquivo grande demais para o blame.')
    commits, lines, cur = {}, [], None
    it = iter(out.split('\n'))
    for line in it:
        if not line:
            continue
        if line.startswith('\t'):
            if '\0' in line:
                raise GitError('Arquivo binário: não dá para mostrar o blame.')
            lines.append([cur, line[1:]])
            continue
        head = line.split(' ')
        if len(head[0]) >= 40 and re.fullmatch(r'[0-9a-f]+', head[0]) and len(head) >= 3:
            cur = head[0]
            commits.setdefault(cur, {'author': '', 'email': '', 'time': 0, 'summary': ''})
            continue
        key, _, val = line.partition(' ')
        c = commits.get(cur)
        if c is None:
            continue
        if key == 'author':
            c['author'] = val
        elif key == 'author-mail':
            c['email'] = val.strip('<>')
        elif key == 'author-time':
            c['time'] = int(val or 0)
        elif key == 'summary':
            c['summary'] = val
    return {'commits': commits, 'lines': lines}


# ---------------------------------------------------------------- .gitignore

@route('POST', 'ignore')
def api_ignore(p):
    R = repo_path(p)
    pattern = p.get('pattern')
    if not isinstance(pattern, str) or not pattern.strip() or re.search(r'[\r\n\0]', pattern):
        raise GitError('Padrão inválido.')
    pattern = pattern.strip()
    full = os.path.join(R, '.gitignore')
    with repo_lock(R):
        current = _read(full)
        if pattern in (l.strip() for l in current.splitlines()):
            return {'ok': True, 'already': True}
        with open(full, 'a', encoding='utf-8', newline='') as fh:
            if current and not current.endswith('\n'):
                fh.write('\n')
            fh.write(pattern + '\n')
    note_activity(R, f'(polvo) adicionado ao .gitignore: {pattern}')
    return {'ok': True}


# ---------------------------------------------------------------- janela / encerrar (barra de menus)

APP_STATE = {'url': None, 'browser': None, 'server': None, 'native': False}
# Pedidos de "abrir janela" para o app nativo do macOS (Polvo.app), que consulta esta fila.
APP_EVENTS = deque(maxlen=50)
MAC_APP = os.path.expanduser('~/Applications/Polvo.app')
PENDING_FILE = os.path.join(CONF_DIR, 'pending-open')


@route('POST', 'window')
def api_window(p):
    repo = p.get('repo') if isinstance(p.get('repo'), str) and p.get('repo') else None
    if APP_STATE['native']:
        APP_EVENTS.append({'open': repo})
        return {'ok': True}
    frag = '#open=' + quote(repo) if repo else ''
    open_browser(APP_STATE['url'] + frag, APP_STATE['browser'])
    return {'ok': True}


@route('GET', 'app-events')
def api_app_events(p):
    out = []
    try:  # pedido do comando `polvo` feito com o app já aberto
        with open(PENDING_FILE, encoding='utf-8') as fh:
            pending = fh.read().strip()
        os.remove(PENDING_FILE)
        APP_EVENTS.append({'open': pending or None})
    except OSError:
        pass
    while APP_EVENTS:
        out.append(APP_EVENTS.popleft())
    return {'events': out}


LINUX_APP = os.path.join(HERE, 'linux-app.py')


def native_app_installed():
    if IS_MAC:
        return os.path.isfile(os.path.join(MAC_APP, 'Contents', 'MacOS', 'applet'))
    if IS_WIN or not os.path.isfile(LINUX_APP) or not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        return False
    try:  # GTK + WebKitGTK disponíveis?
        return subprocess.run([sys.executable, LINUX_APP, '--check'], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=15).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def ask_running_window(port, repo):
    """Pede a um Polvo já aberto que mostre a janela (no app nativo ou no navegador)."""
    try:
        with urlopen(f'http://127.0.0.1:{port}/', timeout=2) as r:
            tok = re.search(r'polvo-token" content="([^"]+)', r.read().decode()).group(1)
        req = urllib.request.Request(f'http://127.0.0.1:{port}/api/window', data=json.dumps({'repo': repo}).encode(),
                                     method='POST', headers={'Content-Type': 'application/json', 'X-Polvo-Token': tok})
        with urlopen(req, timeout=4) as r:
            return json.loads(r.read().decode()).get('ok', False)
    except Exception:
        return False


@route('POST', 'quit')
def api_quit(p):
    srv = APP_STATE['server']
    if srv:
        threading.Timer(0.3, srv.shutdown).start()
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
            data = (data.replace(b'__POLVO_TOKEN__', TOKEN.encode()).replace(b'__POLVO_PROFILE__', load_profiles()['active'].encode())
                    .replace(b'__POLVO_SETTINGS__', html.escape(json.dumps(load_app_settings()), quote=True).encode()))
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
    for exe in ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'brave-browser', 'brave',
                'microsoft-edge', 'microsoft-edge-stable', 'vivaldi'):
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


TRAY_SCRIPT = os.path.join(HERE, 'tray-mac.js')


def start_tray(url):
    """Ícone na barra de menus do macOS, feito em JavaScript for Automation (vem com o sistema).

    O token vai por variável de ambiente (não aparece no `ps`). Enquanto o ícone existe ele
    consulta o servidor, então o --idle-exit não encerra o Polvo: use "Encerrar Polvo" no menu.
    """
    if not IS_MAC or not os.path.isfile(TRAY_SCRIPT) or not shutil.which('osascript'):
        return None
    env = dict(os.environ, POLVO_URL=url, POLVO_TOKEN=TOKEN, POLVO_ICON=os.path.join(WEB_DIR, 'icon.png'))
    try:
        return subprocess.Popen(['osascript', '-l', 'JavaScript', TRAY_SCRIPT], env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


def main():
    ap = argparse.ArgumentParser(prog='polvo', description='Polvo — cliente Git visual local (estilo GitKraken).')
    ap.add_argument('repo', nargs='?', help='repositório para abrir (padrão: pasta atual, se for um repositório)')
    ap.add_argument('-p', '--port', type=int, default=int(os.environ.get('POLVO_PORT', DEFAULT_PORT)))
    ap.add_argument('--no-browser', action='store_true', help='não abre a janela automaticamente')
    ap.add_argument('--browser', help='comando do navegador (ex.: "firefox --new-window")')
    ap.add_argument('--idle-exit', type=int, default=0, metavar='SEG',
                    help='encerra o servidor após SEG segundos sem a interface aberta')
    ap.add_argument('--no-tray', action='store_true', help='não mostra o ícone na barra de menus (macOS)')
    ap.add_argument('--app-host', action='store_true', help=argparse.SUPPRESS)  # usado pelo Polvo.app (macOS)
    ap.add_argument('--ready-file', help=argparse.SUPPRESS)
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

    if args.app_host:
        return run_app_host(args)

    if existing_instance(args.port):
        url = f'http://127.0.0.1:{args.port}/{frag}'
        print(f'Polvo já está rodando em http://127.0.0.1:{args.port}/ — abrindo a janela.')
        if not args.no_browser and (args.browser or not ask_running_window(args.port, repo)):
            open_browser(url, args.browser)
        return

    if native_app_installed() and not args.no_browser and not args.browser and not os.environ.get('POLVO_BROWSER'):
        # Com o app nativo (Polvo.app no macOS, linux-app.py no Linux), o comando `polvo` abre a janela própria.
        try:
            os.makedirs(CONF_DIR, exist_ok=True)
            with open(PENDING_FILE, 'w', encoding='utf-8') as fh:
                fh.write(repo or '')
            if IS_MAC:
                subprocess.run(['open', MAC_APP], check=True, timeout=30)
                print('Abrindo o Polvo.app…')
            else:
                os.remove(PENDING_FILE)
                _spawn([sys.executable, LINUX_APP] + ([repo] if repo else []))
                print('Abrindo o Polvo…')
            return
        except (OSError, subprocess.SubprocessError):
            pass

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
    APP_STATE.update(url=url, browser=args.browser, server=server)
    print(f'🐙 Polvo {VERSION} rodando em {url}  (Ctrl+C para sair)', flush=True)
    if not args.no_browser:
        threading.Timer(0.25, open_browser, [url + frag, args.browser]).start()
    tray = None if args.no_tray or args.no_browser else start_tray(url)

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
        if tray and tray.poll() is None:
            tray.terminate()


def run_app_host(args):
    """Servidor do Polvo.app: sem navegador e sem ícone próprio (o app cuida da janela e do menu).

    O app passa o token (POLVO_APP_TOKEN) e lê a URL no --ready-file. Quando o app fecha, a
    entrada padrão chega ao fim e o servidor encerra junto, sem ficar órfão.
    """
    global TOKEN
    tok = os.environ.get('POLVO_APP_TOKEN', '')
    if re.match(r'^[A-Za-z0-9_-]{32,128}$', tok):
        TOKEN = tok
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
    APP_STATE.update(url=url, server=server, native=True)
    try:
        with open(PENDING_FILE, encoding='utf-8') as fh:
            pending = fh.read().strip()
        os.remove(PENDING_FILE)
        if pending:
            APP_EVENTS.append({'open': pending})
    except OSError:
        pass
    if args.ready_file:
        tmp = args.ready_file + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(url)
        os.replace(tmp, args.ready_file)
    print(f'🐙 Polvo {VERSION} (app) rodando em {url}', flush=True)

    def watch_parent():
        try:
            while sys.stdin.buffer.read(1024):
                pass
        except (OSError, ValueError):
            pass
        server.shutdown()
    threading.Thread(target=watch_parent, daemon=True).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == '__main__':
    main()

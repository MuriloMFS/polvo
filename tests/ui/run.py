#!/usr/bin/env python3
"""Testes de interface do Polvo: abre a interface num Chrome sem janela e clica de verdade.

    python3 tests/ui/run.py                  # todas as suítes
    python3 tests/ui/run.py grafo prs        # só algumas
    python3 tests/ui/run.py --prints /tmp/x  # guarda prints de cada tela em /tmp/x

Precisa de: Node.js 22 ou mais novo, Google Chrome ou Chromium (ou a variável CHROME com o caminho)
e git. Tudo roda em pastas temporárias, com um servidor do Polvo isolado por suíte e uma API falsa
do GitHub: nada toca nos seus repositórios, nas suas configurações nem no seu Keychain/chaveiro.
"""
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
POLVO = os.path.join(ROOT, 'polvo.py')

# suíte -> (cenário do repositório, precisa da API falsa do GitHub)
SUITES = {
    'grafo': ('loja', False),
    'alteracoes': ('loja-hook', False),
    'conflitos': ('conflito', False),
    'ferramentas': ('loja', False),
    'prs': ('site', True),
    'perfis': ('site', True),
    'preferencias': ('site', False),
}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def find_chrome():
    if os.environ.get('CHROME'):
        return os.environ['CHROME']
    for p in ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium',
              os.path.expanduser('~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')):
        if os.path.isfile(p):
            return p
    for exe in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'):
        if shutil.which(exe):
            return shutil.which(exe)
    return None


# ------------------------------------------------------------------ cenários (repositórios de teste)

class Git:
    def __init__(self, env):
        self.env = env

    def __call__(self, cwd, *args, check=True):
        return subprocess.run(['git', *args], cwd=cwd, env=self.env, check=check, capture_output=True, text=True).stdout


def wr(path, text, mode='w'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, encoding='utf-8') as fh:
        fh.write(text)


def fixture_loja(w, git, hook=False):
    """main com 3 commits (2 já no origin), feature/login local e feature/remota só no remoto."""
    git(w, 'init', '-q', '--bare', 'origin.git')
    r = os.path.join(w, 'projeto')
    git(w, 'init', '-q', '-b', 'main', r)
    git(r, 'remote', 'add', 'origin', os.path.join(w, 'origin.git'))
    wr(f'{r}/a.txt', 'a\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Primeiro commit')
    wr(f'{r}/a.txt', 'b\n', 'a'); git(r, 'commit', '-qam', 'Segundo commit')
    git(r, 'checkout', '-q', '-b', 'feature/login')
    wr(f'{r}/login.txt', 'l\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Tela de login')
    git(r, 'checkout', '-q', '-b', 'feature/remota')
    wr(f'{r}/r.txt', 'r\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Só no remoto')
    git(r, 'push', '-q', 'origin', 'feature/remota', 'main')
    git(r, 'checkout', '-q', 'main'); git(r, 'branch', '-q', '-D', 'feature/remota')
    git(r, 'branch', '-q', '-u', 'origin/main', 'main')
    wr(f'{r}/a.txt', 'c\n', 'a'); git(r, 'commit', '-qam', 'Terceiro commit')
    git(r, 'fetch', '-q', 'origin')
    if hook:
        wr(f'{r}/.git/hooks/pre-push', '#!/bin/sh\nsleep 2\n')
        os.chmod(f'{r}/.git/hooks/pre-push', 0o755)
    return r, {}


def fixture_site(w, git):
    """Repositório "do GitHub" (octo/site): main, feat (PR #5), um PR de fork (#7) e o branch local nova."""
    site = os.path.join(w, 'site.git')
    git(w, 'init', '-q', '--bare', '-b', 'main', site)
    r = os.path.join(w, 'site')
    git(w, 'clone', '-q', site, r)
    wr(f'{r}/a.txt', 'a\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Primeiro commit'); git(r, 'push', '-q', 'origin', 'main')
    git(r, 'checkout', '-q', '-b', 'feat'); wr(f'{r}/login.txt', 'l\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Tela de login')
    git(r, 'push', '-q', 'origin', 'feat')
    git(r, 'checkout', '-q', '-b', 'fork-work', 'main'); wr(f'{r}/fork.txt', 'f\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Do fork')
    git(r, 'push', '-q', 'origin', 'fork-work:refs/pull/7/head')
    fork = git(r, 'rev-parse', 'HEAD').strip()
    git(r, 'checkout', '-q', 'main'); git(r, 'branch', '-q', '-D', 'feat', 'fork-work')
    git(r, 'checkout', '-q', '-b', 'nova'); wr(f'{r}/nova.txt', 'n\n'); git(r, 'add', '.'); git(r, 'commit', '-qm', 'Adiciona página nova')
    git(r, 'checkout', '-q', 'main'); git(r, 'fetch', '-q', 'origin')
    # O remoto "parece" o GitHub (casa com a conta), mas o git usa a pasta local.
    git(r, 'remote', 'set-url', 'origin', 'https://github.com/octo/site.git')
    git(r, 'config', f'url.{site}.insteadOf', 'https://github.com/octo/site.git')
    return r, {'feat': git(r, 'rev-parse', 'origin/feat').strip(), 'fork': fork}


TS_BASE = """// Serviço de alertas de SSL
import { api } from './api';

export function threshold(): number {
  return 30;
}

export function unit(): string {
  return 'dias';
}

export function enabled(): boolean {
  return true;
}

export const LABEL = 'Certificados';

/* comentário
   de várias linhas */
export async function load(id: string) {
  return api.get(`/ssl/${id}`);
}
"""


def fixture_conflito(w, git):
    """Merge em andamento com 2 conflitos num arquivo TypeScript."""
    r = os.path.join(w, 'app')
    git(w, 'init', '-q', '-b', 'main', r)
    wr(f'{r}/alerts.ts', TS_BASE); wr(f'{r}/api.ts', 'export const api = {};\n')
    git(r, 'add', '.'); git(r, 'commit', '-qm', 'Base')
    git(r, 'checkout', '-q', '-b', 'feat/ssl')
    wr(f'{r}/alerts.ts', TS_BASE.replace('return 30;', 'return 15; // mais cedo').replace("'Certificados'", "'Certificados SSL'"))
    git(r, 'commit', '-qam', 'Ajusta alertas')
    git(r, 'checkout', '-q', 'main')
    wr(f'{r}/alerts.ts', TS_BASE.replace('return 30;', 'return 45;').replace("'Certificados'", "'Certs'"))
    git(r, 'commit', '-qam', 'Muda o limite')
    git(r, 'merge', 'feat/ssl', '-m', 'Merge', check=False)
    return r, {}


FIXTURES = {
    'loja': fixture_loja,
    'loja-hook': lambda w, git: fixture_loja(w, git, hook=True),
    'site': fixture_site,
    'conflito': fixture_conflito,
}


# ------------------------------------------------------------------ API falsa do GitHub (octo/site)

def fake_github(shas, created_file):
    token = 'ghp_TESTE_12345678'

    def pr(n, ref, sha, fork=False, draft=False, title=None):
        return {'number': n, 'title': title or f'PR {n}', 'html_url': f'https://github.com/octo/site/pull/{n}',
                'user': {'login': 'ana'}, 'draft': draft, 'state': 'open', 'updated_at': '2026-11-01T10:00:00Z',
                'head': {'ref': ref, 'sha': sha, 'repo': {'full_name': 'fork/site' if fork else 'octo/site'}},
                'base': {'ref': 'main', 'repo': {'full_name': 'octo/site'}}}
    prs = {5: pr(5, 'feat', shas['feat'], title='Tela de login'), 7: pr(7, 'trabalho', shas['fork'], fork=True, draft=True, title='Melhora o cadastro')}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def path_(self):
            return '/' + self.path.split('/', 3)[3].split('?')[0]

        def do_GET(self):
            if self.headers.get('Authorization') != f'Bearer {token}':
                return self.reply(401, {'message': 'Bad credentials'})
            p = self.path_()
            if p == '/user':
                return self.reply(200, {'login': 'octo', 'name': 'Octo', 'email': 'octo@exemplo.test', 'avatar_url': '', 'html_url': 'https://github.com/octo'})
            if p == '/user/emails':
                return self.reply(200, [{'email': 'octo@exemplo.test', 'primary': True, 'verified': True}])
            if p == '/repos/octo/site':
                return self.reply(200, {'full_name': 'octo/site', 'default_branch': 'main'})
            if p == '/repos/octo/site/pulls':
                return self.reply(200, sorted(prs.values(), key=lambda x: -x['number']))
            m = re.match(r'^/repos/octo/site/pulls/(\d+)$', p)
            if m and int(m.group(1)) in prs:
                return self.reply(200, prs[int(m.group(1))])
            m = re.match(r'^/repos/octo/site/commits/(\w+)/(status|check-runs)$', p)
            if m:
                sha, what = m.groups()
                if what == 'status':
                    return self.reply(200, {'state': 'success', 'total_count': 1 if sha == shas['feat'] else 0})
                return self.reply(200, {'check_runs': [{'status': 'in_progress'}] if sha == shas['fork'] else []})
            self.reply(404, {'message': 'Not Found'})

        def do_POST(self):
            if self.headers.get('Authorization') != f'Bearer {token}':
                return self.reply(401, {'message': 'Bad credentials'})
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
            if self.path_() == '/repos/octo/site/pulls':
                n = max(prs) + 2
                prs[n] = pr(n, body['head'], 'x' * 40, draft=body.get('draft'), title=body['title'])
                with open(created_file, 'w') as fh:
                    json.dump(body, fh)
                return self.reply(201, prs[n])
            self.reply(404, {'message': 'Not Found'})

    srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ------------------------------------------------------------------ execução

def wait_http(url, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=1):
                return True
        except Exception:  # noqa: BLE001 — ainda subindo
            time.sleep(0.2)
    return False


def run_suite(name, base, cdp_port, prints):
    fixture, needs_api = SUITES[name]
    w = os.path.join(base, name)
    os.makedirs(os.path.join(w, 'home'))
    env = dict(os.environ, HOME=os.path.join(w, 'home'), XDG_CONFIG_HOME=os.path.join(w, 'home', '.config'), GIT_CONFIG_NOSYSTEM='1',
               GIT_AUTHOR_NAME='Ana Lima', GIT_AUTHOR_EMAIL='ana@ex.com', GIT_COMMITTER_NAME='Ana Lima', GIT_COMMITTER_EMAIL='ana@ex.com',
               POLVO_TOKEN_STORE='file')
    env.pop('GIT_LITERAL_PATHSPECS', None)
    repo, shas = FIXTURES[fixture](w, Git(env))
    api = None
    created = os.path.join(w, 'created.json')
    if needs_api:
        api = fake_github(shas, created)
        env['POLVO_TEST_API_URL'] = f'http://127.0.0.1:{api.server_address[1]}'
    port = free_port()
    srv = subprocess.Popen([sys.executable, POLVO, '--port', str(port), '--no-browser'], env=env,
                           stdout=open(os.path.join(w, 'servidor.log'), 'w'), stderr=subprocess.STDOUT)
    try:
        if not wait_http(f'http://127.0.0.1:{port}/healthz'):
            print(f'\n== {name}\n  FALHOU servidor do Polvo não subiu (veja {w}/servidor.log)')
            return False
        out = os.path.join(prints, name) if prints else ''
        if out:
            os.makedirs(out, exist_ok=True)
        tenv = dict(os.environ, POLVO_URL=f'http://127.0.0.1:{port}/', CDP_PORT=str(cdp_port), POLVO_REPO=repo,
                    POLVO_OUT=out, POLVO_CREATED=created, POLVO_SHAS=json.dumps(shas))
        try:
            r = subprocess.run(['node', os.path.join(HERE, f'{name}.test.mjs')], env=tenv, timeout=300)
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            print(f'\n== {name}\n  FALHOU tempo esgotado (300 s)')
            return False
    finally:
        srv.terminate()
        try:
            srv.wait(5)
        except subprocess.TimeoutExpired:
            srv.kill()
        if api:
            api.shutdown()


def main():
    ap = argparse.ArgumentParser(description='Testes de interface do Polvo (Chrome sem janela).')
    ap.add_argument('suites', nargs='*', help=f'suítes ({", ".join(SUITES)}); sem nada roda todas')
    ap.add_argument('--prints', help='pasta para guardar prints das telas')
    ap.add_argument('--manter', action='store_true', help='não apaga a pasta temporária no fim')
    args = ap.parse_args()
    names = args.suites or list(SUITES)
    bad = [n for n in names if n not in SUITES]
    if bad:
        sys.exit(f'Suíte desconhecida: {", ".join(bad)}. Opções: {", ".join(SUITES)}')
    chrome = find_chrome()
    if not chrome:
        sys.exit('Não encontrei o Google Chrome ou Chromium. Instale um deles ou aponte a variável CHROME para o executável.')
    node = shutil.which('node')
    if not node:
        sys.exit('Precisa do Node.js 22 ou mais novo.')
    major = int(re.match(r'v(\d+)', subprocess.run([node, '--version'], capture_output=True, text=True).stdout).group(1))
    if major < 22:
        sys.exit(f'Precisa do Node.js 22 ou mais novo (tem o {major}).')

    base = tempfile.mkdtemp(prefix='polvo-ui-')
    cdp = free_port()
    flags = ['--headless=new', f'--remote-debugging-port={cdp}', f'--user-data-dir={os.path.join(base, "chrome")}', '--no-first-run',
             '--no-default-browser-check', '--disable-gpu', '--enable-features=NetworkServiceInProcess']
    if hasattr(os, 'geteuid') and os.geteuid() == 0:
        flags.append('--no-sandbox')
    # O Chrome usa o HOME de verdade (sem ele, os processos auxiliares não sobem em algumas versões).
    chrome_p = subprocess.Popen([chrome, *flags, 'about:blank'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok_all = True
    try:
        if not wait_http(f'http://127.0.0.1:{cdp}/json/version'):
            sys.exit('O Chrome sem janela não iniciou.')
        for name in names:
            ok_all = run_suite(name, base, cdp, args.prints) and ok_all
    finally:
        chrome_p.terminate()
        try:
            chrome_p.wait(5)
        except subprocess.TimeoutExpired:
            chrome_p.kill()
        if args.manter:
            print(f'\nPasta temporária mantida: {base}')
        else:
            shutil.rmtree(base, ignore_errors=True)
    print('\n' + ('Todas as suítes passaram.' if ok_all else 'Alguma suíte falhou (veja acima).'))
    sys.exit(0 if ok_all else 1)


if __name__ == '__main__':
    main()

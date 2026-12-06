#!/usr/bin/env python3
"""Teste de fumaça da API do Polvo.

Cria repositórios descartáveis numa pasta temporária (um remoto "bare" e dois clones),
sobe o polvo.py numa porta livre e exercita as operações pela API HTTP, como a interface faz.

    python3 tests/smoke_api.py          # roda tudo e mostra o resumo
    python3 tests/smoke_api.py -v       # mostra também o que passou

Só usa a biblioteca padrão. Não toca nos seus repositórios nem na sua configuração do git
(HOME aponta para a pasta temporária).
"""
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.error
import urllib.parse
import urllib.request

POLVO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'polvo.py')
VERBOSE = '-v' in sys.argv


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


W = tempfile.mkdtemp(prefix='polvo-smoke-')
HOME = os.path.join(W, 'home')
os.makedirs(HOME)
ENV = dict(os.environ, HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, '.config'), GIT_CONFIG_NOSYSTEM='1',
           GIT_AUTHOR_NAME='Teste', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='Teste', GIT_COMMITTER_EMAIL='t@t')
ENV.pop('GIT_LITERAL_PATHSPECS', None)

# API falsa de GitHub/GitLab: /<provedor>/<servidor>/<caminho da API>. Os tokens vão para um arquivo
# na pasta temporária (POLVO_TOKEN_STORE=file), nunca para o seu Keychain.
FAKE_USERS = {
    ('gitlab', 'git.empresa.test', 'glpat-EMPRESA_1234'): {'id': 7, 'username': 'mferreira', 'name': 'Murilo Empresa',
                                                           'email': 'm@empresa.test', 'commit_email': 'm@empresa.test'},
    ('gitlab', 'gitlab.com', 'glpat-PESSOAL_5678'): {'id': 8, 'username': 'pessoal', 'name': 'Murilo', 'email': 'p@pessoal.test'},
    ('github', 'github.com', 'ghp_GITHUB_99999999'): {'id': 1, 'login': 'octo', 'name': None, 'email': None},
}


PR_SHAS = {}  # número do PR -> sha do head (preenchido quando o repositório de teste é criado)
FAKE_PRS = {}
CREATED = []
FAKE_MR = {'iid': 3, 'title': 'Ajusta rotas', 'web_url': 'https://gitlab.com/me/trip/-/merge_requests/3',
           'author': {'username': 'pessoal'}, 'source_branch': 'rotas', 'target_branch': 'develop', 'sha': 'abc',
           'draft': False, 'source_project_id': 1, 'target_project_id': 1, 'state': 'opened', 'updated_at': '2026-11-01T10:00:00Z'}


def fake_pr(n, ref, sha, fork=False, draft=False):
    return {'number': n, 'title': f'PR {n}', 'html_url': f'https://github.com/octo/site/pull/{n}', 'user': {'login': 'ana'},
            'draft': draft, 'state': 'open', 'updated_at': '2026-11-01T10:00:00Z',
            'head': {'ref': ref, 'sha': sha, 'repo': {'full_name': 'fork/site' if fork else 'octo/site'}},
            'base': {'ref': 'main', 'repo': {'full_name': 'octo/site'}}}


class FakeApi(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        _, prov, host, rest = self.path.split('/', 3)
        tok = self.headers.get('PRIVATE-TOKEN') or (self.headers.get('Authorization') or '').replace('Bearer ', '')
        user = FAKE_USERS.get((prov, host, tok))
        if not user:
            return self.send_json(401, {'message': '401 Unauthorized'})
        path = '/' + rest.split('?')[0]
        if path == '/user':
            return self.send_json(200, {**user, 'web_url': f'https://{host}/x', 'html_url': f'https://{host}/x', 'avatar_url': ''})
        if path == '/user/emails':
            return self.send_json(200, [{'email': 'octo@exemplo.test', 'primary': True, 'verified': True}])
        if path == '/projects':
            return self.send_json(200, [{'path': 'core', 'path_with_namespace': 'grp/core', 'visibility': 'private',
                                         'http_url_to_repo': f'https://{host}/grp/core.git', 'ssh_url_to_repo': f'git@{host}:grp/core.git',
                                         'web_url': f'https://{host}/grp/core', 'description': 'API'}])
        if path == '/user/repos':
            return self.send_json(200, [{'name': 'site', 'full_name': 'octo/site', 'private': False,
                                         'clone_url': f'https://{host}/octo/site.git', 'html_url': f'https://{host}/octo/site'}])
        # --- pull requests (GitHub, octo/site) e merge requests (GitLab, me/trip)
        if path == '/repos/octo/site':
            return self.send_json(200, {'full_name': 'octo/site', 'default_branch': 'main'})
        if path == '/repos/octo/site/pulls':
            return self.send_json(200, list(FAKE_PRS.values()))
        m = re.match(r'^/repos/octo/site/pulls/(\d+)$', path)
        if m and int(m.group(1)) in FAKE_PRS:
            return self.send_json(200, FAKE_PRS[int(m.group(1))])
        m = re.match(r'^/repos/octo/site/commits/(\w+)/(status|check-runs)$', path)
        if m:
            sha, what = m.groups()
            if what == 'status':
                return self.send_json(200, {'state': 'success', 'total_count': 1} if sha == PR_SHAS.get(5) else {'state': 'pending', 'total_count': 0})
            return self.send_json(200, {'check_runs': [{'status': 'in_progress'}] if sha == PR_SHAS.get(7) else []})
        if path == '/projects/me%2Ftrip':
            return self.send_json(200, {'path_with_namespace': 'me/trip', 'default_branch': 'develop'})
        if path == '/projects/me%2Ftrip/merge_requests':
            return self.send_json(200, [FAKE_MR])
        if path == '/projects/me%2Ftrip/merge_requests/3':
            return self.send_json(200, {**FAKE_MR, 'head_pipeline': {'status': 'failed'}})
        self.send_json(404, {'message': 'not found'})

    def do_POST(self):
        _, prov, host, rest = self.path.split('/', 3)
        tok = self.headers.get('PRIVATE-TOKEN') or (self.headers.get('Authorization') or '').replace('Bearer ', '')
        if not FAKE_USERS.get((prov, host, tok)):
            return self.send_json(401, {'message': '401 Unauthorized'})
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        path = '/' + rest.split('?')[0]
        if path == '/repos/octo/site/pulls':
            if body.get('head') == 'existe':
                return self.send_json(422, {'message': 'Validation Failed',
                                            'errors': [{'message': 'A pull request already exists for octo:existe.'}]})
            CREATED.append(body)
            return self.send_json(201, {'number': 9, 'title': body['title'], 'html_url': 'https://github.com/octo/site/pull/9',
                                        'user': {'login': 'octo'}, 'draft': body.get('draft'), 'state': 'open',
                                        'head': {'ref': body['head'], 'sha': 'x', 'repo': {'full_name': 'octo/site'}},
                                        'base': {'ref': body['base'], 'repo': {'full_name': 'octo/site'}}})
        if path == '/projects/grp%2Fcore/merge_requests':
            return self.send_json(403, {'error': 'insufficient_scope', 'scope': 'api'})
        if path == '/projects/me%2Ftrip/merge_requests':
            CREATED.append(body)
            return self.send_json(201, {**FAKE_MR, 'iid': 4, 'title': body['title'], 'source_branch': body['source_branch']})
        self.send_json(404, {'message': 'not found'})

    def send_json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


api_srv = ThreadingHTTPServer(('127.0.0.1', 0), FakeApi)
threading.Thread(target=api_srv.serve_forever, daemon=True).start()
ENV.update(POLVO_TEST_API_URL=f'http://127.0.0.1:{api_srv.server_address[1]}', POLVO_TOKEN_STORE='file')


def sh(cwd, *a):
    return subprocess.run(['git', *a], cwd=cwd, env=ENV, capture_output=True, text=True, check=True).stdout


def wr(path, s):
    with open(path, 'w') as f:
        f.write(s)


def head(repo, ref='HEAD'):
    return sh(repo, 'rev-parse', ref).strip()


def subjects(repo, n=10):
    return sh(repo, 'log', f'-{n}', '--format=%s').split('\n')[:-1]


bare = os.path.join(W, 'remote.git')
sh(W, 'init', '-q', '--bare', '-b', 'main', bare)
A = os.path.join(W, 'a')
sh(W, 'clone', '-q', bare, A)
wr(f'{A}/f.txt', 'l1\nl2\nl3\nl4\nl5\n')
sh(A, 'add', '.')
sh(A, 'commit', '-qm', 'init')
sh(A, 'push', '-q', '-u', 'origin', 'main')
B = os.path.join(W, 'b')
sh(W, 'clone', '-q', bare, B)

PORT = free_port()
BASE = f'http://127.0.0.1:{PORT}'
srv = subprocess.Popen([sys.executable, POLVO, '--no-browser', '-p', str(PORT), A], env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
html = ''
for _ in range(60):
    try:
        html = urllib.request.urlopen(BASE + '/').read().decode()
        break
    except Exception:
        time.sleep(0.2)
TOKEN = re.search(r'polvo-token" content="([^"]+)', html).group(1)


def call(_method, _name, repo=A, **p):
    p['repo'] = repo
    if _method == 'GET':
        req = urllib.request.Request(f'{BASE}/api/{_name}?' + urllib.parse.urlencode(p))
    else:
        req = urllib.request.Request(f'{BASE}/api/{_name}', data=json.dumps(p).encode(), method='POST',
                                     headers={'Content-Type': 'application/json'})
    req.add_header('X-Polvo-Token', TOKEN)
    try:
        body = urllib.request.urlopen(req, timeout=60).read()
        try:
            return True, json.loads(body)
        except ValueError:
            return True, body
    except urllib.error.HTTPError as e:
        return False, json.loads(e.read() or b'{}')


G = lambda *a, **k: call('GET', *a, **k)
P = lambda *a, **k: call('POST', *a, **k)
state = lambda repo=A: G('state', repo=repo)[1]
results = []


def check(label, res, cond=lambda r: True, expect_ok=True):
    ok, body = res
    try:
        passed = ok == expect_ok and bool(cond(body))
    except Exception as e:  # condição quebrou: conta como falha e mostra o motivo
        passed, body = False, f'{type(e).__name__}: {e} — {body}'
    results.append((passed, label, '' if passed else str(body)[:300]))
    return body


try:
    # ------------------------------------------------------------ leitura, staging e commit
    check('state', G('state'), lambda r: r['head']['branch'] == 'main' and r['undo'] is None)
    check('log', G('log'), lambda r: len(r['commits']) == 1)
    wr(f'{A}/f.txt', 'l1\nX2\nl3\nl4\nX5\n')
    wr(f'{A}/novo.txt', 'n\n')
    check('wipdiff', G('wipdiff', path='f.txt'), lambda r: '+X2' in r['diff'])
    patch = 'diff --git a/f.txt b/f.txt\n--- a/f.txt\n+++ b/f.txt\n@@ -1,3 +1,3 @@\n l1\n-l2\n+X2\n l3\n'
    check('staging por linha (apply --cached)', P('apply', patch=patch, cached=True))
    check('stage parcial ficou certo', G('wipdiff', path='f.txt', kind='staged'),
          lambda r: '+X2' in r['diff'] and 'X5' not in r['diff'])
    check('stage-all', P('stage-all'))
    check('commit', P('commit', message='c2\n\ncorpo'))
    c2 = head(A)
    check('commit aparece no desfazer', (True, state()), lambda r: r['undo']['label'].startswith('Commit'))
    check('blame do arquivo', G('blame', path='f.txt'),
          lambda r: len(r['lines']) == 5 and r['lines'][1][1] == 'X2' and r['lines'][1][0] == c2)
    check('blame numa revisão', G('blame', path='f.txt', rev=head(A, 'HEAD~1')), lambda r: r['lines'][1][1] == 'l2')

    # ------------------------------------------------------------ desfazer / refazer
    check('desfazer commit', P('undo'), lambda r: head(A) != c2 and 'X2' in G('wipdiff', path='f.txt', kind='staged')[1]['diff'])
    check('refazer commit', P('redo'), lambda r: head(A) == c2)
    check('nada para refazer', P('redo'), expect_ok=False)
    check('criar branch', P('branch', name='feat'))
    check('desfazer criar branch', P('undo'), lambda r: not sh(A, 'branch', '--list', 'feat').strip())
    check('refazer criar branch', P('redo'), lambda r: sh(A, 'branch', '--list', 'feat').strip())
    check('checkout', P('checkout', ref='feat'))
    check('desfazer checkout', P('undo'), lambda r: state()['head']['branch'] == 'main')
    check('excluir branch', P('branch-delete', name='feat', force=True))
    check('desfazer exclusão de branch', P('undo'), lambda r: head(A, 'feat') == c2)
    check('renomear branch', P('branch-rename', old='feat', new='feature'))
    check('desfazer renomear', P('undo'), lambda r: sh(A, 'branch', '--list', 'feat').strip())
    P('redo')
    check('tag anotada', P('tag', name='v1', message='versão 1'))
    tag_obj = head(A, 'refs/tags/v1')
    check('excluir tag', P('tag-delete', name='v1'))
    check('desfazer exclusão de tag (anotada volta igual)', P('undo'), lambda r: head(A, 'refs/tags/v1') == tag_obj)
    check('reset hard', P('reset', sha=head(A, 'HEAD~1'), mode='hard'))
    check('desfazer reset hard', P('undo'), lambda r: head(A) == c2)
    wr(f'{A}/f.txt', 'sujo\n')
    P('reset', sha=head(A, 'HEAD~1'), mode='soft')
    check('desfazer recusa quando o repo mudou por fora', (sh(A, 'reset', '-q', '--hard', c2), P('undo'))[1],
          lambda r: 'mudou' in r['error'], expect_ok=False)
    check('ação vencida sai da pilha e libera as anteriores', (True, state()),
          lambda r: r['undo'] and not r['undo']['label'].startswith('Reset soft'))

    # ------------------------------------------------------------ merge com conflito, continuar e desfazer
    sh(A, 'checkout', '-q', 'feature')
    wr(f'{A}/f.txt', 'l1\nX2\nl3\nFEAT\nX5\n')
    sh(A, 'commit', '-qam', 'feat change')
    sh(A, 'checkout', '-q', 'main')
    wr(f'{A}/f.txt', 'l1\nX2\nl3\nMAIN\nX5\n')
    sh(A, 'commit', '-qam', 'main change')
    before_merge = head(A)
    check('merge com conflito dá erro', P('merge', ref='feature'), expect_ok=False)
    check('conflito detectado', (True, state()), lambda r: r['operation'] == 'merge' and r['status']['conflicted'])
    check('resolver bloco', P('write-file', path='f.txt', content='l1\nX2\nl3\nMAIN\nFEAT\nX5\n'))
    check('marcar resolvido', P('resolve', path='f.txt', side='resolved'))
    check('continuar merge', P('op', action='continue'), lambda r: not state()['operation'])
    check('desfazer merge concluído', P('undo'), lambda r: head(A) == before_merge)

    # ------------------------------------------------------------ merge com opções
    sh(A, 'checkout', '-q', '-b', 'side')
    wr(f'{A}/s.txt', 's\n')
    sh(A, 'add', '.')
    sh(A, 'commit', '-qm', 'side 1')
    sh(A, 'checkout', '-q', 'main')
    check('merge --no-ff cria commit de merge', P('merge', ref='side', mode='no-ff'),
          lambda r: len(sh(A, 'rev-list', '--parents', '-n1', 'HEAD').split()) == 3)
    P('undo')
    check('merge --squash deixa alterações preparadas', P('merge', ref='side', mode='squash'),
          lambda r: 's.txt' in [f['path'] for f in state()['status']['staged']])
    sh(A, 'reset', '-q', '--hard')

    # ------------------------------------------------------------ rebase interativo
    for i in (1, 2, 3, 4):
        wr(f'{A}/r{i}.txt', f'{i}\n')
        sh(A, 'add', '.')
        sh(A, 'commit', '-qm', f'r{i}')
    base = head(A, 'HEAD~4')
    plan = check('plano do rebase', G('rebase-plan', base=base),
                 lambda r: [c['message'] for c in r['commits']] == ['r1', 'r2', 'r3', 'r4'] and not r['hasMerges'])
    shas = [c['sha'] for c in plan['commits']]
    check('reword', P('rebase-interactive', base=base, edits={shas[1]: {'action': 'reword', 'message': 'r2 novo\n\ncorpo'}}),
          lambda r: subjects(A, 4) == ['r4', 'r3', 'r2 novo', 'r1'])
    check('desfazer rebase interativo', P('undo'), lambda r: subjects(A, 4) == ['r4', 'r3', 'r2', 'r1'])
    check('squash com mensagem', P('rebase-interactive', base=base, edits={shas[2]: {'action': 'squash', 'message': 'r2+r3'}}),
          lambda r: subjects(A, 3) == ['r4', 'r2+r3', 'r1'])
    P('undo')
    check('fixup', P('rebase-interactive', base=base, edits={shas[3]: {'action': 'fixup'}}),
          lambda r: subjects(A, 3) == ['r3', 'r2', 'r1'] and os.path.exists(f'{A}/r4.txt'))
    P('undo')
    check('drop', P('rebase-interactive', base=base, edits={shas[0]: {'action': 'drop'}}),
          lambda r: subjects(A, 3) == ['r4', 'r3', 'r2'] and not os.path.exists(f'{A}/r1.txt'))
    P('undo')
    order = [{'sha': shas[3], 'action': 'pick'}, {'sha': shas[0], 'action': 'pick'},
             {'sha': shas[2], 'action': 'pick'}, {'sha': shas[1], 'action': 'pick'}]
    check('reordenar', P('rebase-interactive', base=base, todo=order), lambda r: subjects(A, 4) == ['r2', 'r3', 'r1', 'r4'])
    P('undo')
    wr(f'{A}/r1.txt', 'sujo\n')
    check('rebase interativo com alterações locais (autostash)',
          P('rebase-interactive', base=base, edits={shas[0]: {'action': 'reword', 'message': 'r1!'}}),
          lambda r: subjects(A, 4)[-1] == 'r1!' and open(f'{A}/r1.txt').read() == 'sujo\n')
    sh(A, 'checkout', '-q', '--', '.')
    check('rejeita squash no primeiro commit', P('rebase-interactive', base=base, todo=[
        {'sha': s, 'action': 'squash' if i == 0 else 'pick'} for i, s in enumerate(
            [c['sha'] for c in G('rebase-plan', base=base)[1]['commits']])]), expect_ok=False)
    check('rejeita lista que não bate', P('rebase-interactive', base=base, todo=[{'sha': shas[0], 'action': 'pick'}]),
          expect_ok=False)
    check('plano desde a raiz', G('rebase-plan', base='ROOT'), lambda r: r['commits'][0]['message'] == 'init')

    # ------------------------------------------------------------ vários commits selecionados
    for i in (1, 2, 3, 4):
        wr(f'{A}/m{i}.txt', f'{i}\n')
        sh(A, 'add', '.')
        sh(A, 'commit', '-qm', f'm{i}')
    m = {i: head(A, f'HEAD~{4 - i}') for i in (1, 2, 3, 4)}
    check('multi-info: seguidos podem virar squash', G('multi-info', shas=f'{m[2]},{m[3]}'),
          lambda r: r['squash']['ok'] and r['squash']['after'] == 1 and not r['squash']['published']
          and r['squash']['messages'] == ['m2', 'm3'] and all(c['inHead'] for c in r['commits']))
    check('multi-info: com buraco no meio não pode', G('multi-info', shas=f'{m[1]},{m[3]}'),
          lambda r: not r['squash']['ok'] and 'seguidos' in r['squash']['reason'])
    check('squash de 2 commits no meio do histórico', P('squash', shas=[m[2], m[3]], message='m2+m3\n\ncorpo'),
          lambda r: subjects(A, 3) == ['m4', 'm2+m3', 'm1'] and all(os.path.exists(f'{A}/m{i}.txt') for i in (1, 2, 3, 4)))
    check('squash aparece no desfazer', (True, state()), lambda r: r['undo']['label'] == 'Squash de 2 commits')
    check('desfazer squash', P('undo'), lambda r: subjects(A, 4) == ['m4', 'm3', 'm2', 'm1'])
    check('squash de 3 commits até o HEAD (ordem da seleção não importa)', P('squash', shas=[m[4], m[2], m[3]], message='m2-4'),
          lambda r: subjects(A, 2) == ['m2-4', 'm1'])
    P('undo')
    check('squash sem mensagem junta as mensagens', P('squash', shas=[m[3], m[4]]),
          lambda r: sh(A, 'log', '-1', '--format=%B').strip() == 'm3\n\nm4')
    P('undo')
    sh(A, 'push', '-q', 'origin', 'HEAD:refs/heads/publicado')
    check('multi-info avisa quando os commits já estão no remoto', G('multi-info', shas=f'{m[2]},{m[3]}'),
          lambda r: r['squash']['ok'] and r['squash']['published'])
    sh(A, 'push', '-q', 'origin', ':publicado')
    check('compare entre dois commits', G('compare', base=m[1], sha=m[3]),
          lambda r: sorted(f['path'] for f in r['files']) == ['m2.txt', 'm3.txt'] and r['ahead'] == 2 and r['behind'] == 0)
    check('diff de um arquivo entre dois commits', G('diff', base=m[1], sha=m[3], path='m3.txt'), lambda r: '+3' in r['diff'])
    cur = state()['head']['branch']
    sh(A, 'checkout', '-q', '-b', 'cp', m[1])
    for x in ('x1', 'x2'):
        wr(f'{A}/{x}.txt', x)
        sh(A, 'add', '.')
        sh(A, 'commit', '-qm', x)
    x1, x2 = head(A, 'HEAD~1'), head(A)
    sh(A, 'checkout', '-q', cur)
    check('multi-info: commits de outro branch não estão no HEAD', G('multi-info', shas=f'{x1},{x2}'),
          lambda r: not any(c['inHead'] for c in r['commits']) and not r['squash']['ok'])
    check('cherry-pick de vários commits', P('cherry-pick', shas=[x1, x2]), lambda r: subjects(A, 3) == ['x2', 'x1', 'm4'])
    check('desfazer cherry-pick de vários', P('undo'), lambda r: head(A) == m[4])
    check('revert de vários commits', P('revert', shas=[m[4], m[3]]),
          lambda r: subjects(A, 2) == ['Revert "m3"', 'Revert "m4"'] and not os.path.exists(f'{A}/m3.txt'))
    check('desfazer revert de vários', P('undo'), lambda r: head(A) == m[4])
    check('rejeita lista vazia', P('cherry-pick', shas=[]), expect_ok=False)
    sh(A, 'branch', '-q', '-D', 'cp')

    # ------------------------------------------------------------ stash (inclusive arquivos novos)
    wr(f'{A}/f.txt', 'stash\n')
    wr(f'{A}/u.txt', 'u')
    check('stash guarda e remove arquivo novo', P('stash', message='wip'), lambda r: not os.path.exists(f'{A}/u.txt'))
    check('stash pop', P('stash-op', op='pop', index=0), lambda r: os.path.exists(f'{A}/u.txt'))

    # ------------------------------------------------------------ .gitignore
    check('ignorar arquivo', P('ignore', pattern='/u.txt'),
          lambda r: not any(f['path'] == 'u.txt' for f in state()['status']['unstaged']))
    check('ignorar de novo não duplica', P('ignore', pattern='/u.txt'),
          lambda r: r.get('already') and open(f'{A}/.gitignore').read().count('/u.txt') == 1)
    check('rejeita padrão com quebra de linha', P('ignore', pattern='a\nb'), expect_ok=False)
    P('discard-all')

    # ------------------------------------------------------------ ocultar / solo no grafo
    all_n = len(G('log')[1]['commits'])
    check('ocultar branch some com commits exclusivos', G('log', hide=json.dumps(['refs/heads/side'])),
          lambda r: 'side 1' not in [c['subject'] for c in r['commits']] and len(r['commits']) < all_n)
    check('solo mostra só o branch escolhido', G('log', solo=json.dumps(['refs/heads/side'])),
          lambda r: r['commits'][0]['subject'] == 'side 1' and 'r4' not in [c['subject'] for c in r['commits']])

    # ------------------------------------------------------------ remotos
    check('push', P('push'))
    check('fetch (B)', P('fetch', repo=B))
    check('pull ff-only (B)', P('pull', repo=B, mode='ffonly'), lambda r: os.path.exists(f'{B}/r4.txt'))
    check('desfazer pull (B)', P('undo', repo=B), lambda r: not os.path.exists(f'{B}/r4.txt'))
    check('checkout remoto cria local (B)', P('checkout', repo=B, ref='origin/main', kind='remote', local='m2'))
    check('desfazer checkout remoto apaga o branch criado (B)', P('undo', repo=B),
          lambda r: not sh(B, 'branch', '--list', 'm2').strip())
    check('force push (with-lease)', P('push', force=True))
    check('init', P('init', repo=None, parent=W, name='novo', branch='main'), lambda r: os.path.isdir(f'{W}/novo/.git'))
    check('clone', P('clone', repo=None, url=bare, parent=W, name='c'), lambda r: os.path.isdir(f'{W}/c/.git'))

    # ------------------------------------------------------------ contas (GitHub / GitLab)
    conf = os.path.join(HOME, '.config', 'polvo') if sys.platform != 'darwin' else os.path.join(HOME, 'Library', 'Application Support', 'Polvo')
    check('sem contas no começo', G('accounts', repo=None), lambda r: r['accounts'] == [] and r['store'] == 'arquivo local')
    check('token errado é recusado', P('account-add', repo=None, provider='gitlab', host='git.empresa.test', token='glpat-ERRADO_000'),
          lambda r: 'recusou o token' in r['error'], expect_ok=False)
    check('servidor inválido é recusado', P('account-add', repo=None, provider='gitlab', host='a b', token='glpat-EMPRESA_1234'), expect_ok=False)
    emp = check('conecta GitLab da empresa (URL vira só o domínio)',
                P('account-add', repo=None, provider='gitlab', host='https://Git.Empresa.test/', token='glpat-EMPRESA_1234'),
                lambda r: r['created'] and r['account']['host'] == 'git.empresa.test' and r['account']['username'] == 'mferreira'
                and r['account']['commitEmail'] == 'm@empresa.test')['account']
    check('conectar de novo atualiza em vez de duplicar',
          P('account-add', repo=None, provider='gitlab', host='git.empresa.test', token='glpat-EMPRESA_1234'), lambda r: not r['created'])
    pes = check('conecta GitLab pessoal', P('account-add', repo=None, provider='gitlab', host='', token='glpat-PESSOAL_5678'),
                lambda r: r['account']['host'] == 'gitlab.com')['account']
    gh = check('conecta GitHub (e-mail verificado + noreply)', P('account-add', repo=None, provider='github', host='github.com', token='ghp_GITHUB_99999999'),
               lambda r: r['account']['commitEmail'] == 'octo@exemplo.test' and any('users.noreply.github.com' in e for e in r['account']['emails']))['account']
    check('lista 3 contas sem expor tokens', G('accounts', repo=None),
          lambda r: len(r['accounts']) == 3 and 'glpat' not in json.dumps(r) and 'ghp_' not in json.dumps(r))
    check('tokens fora do accounts.json, em arquivo 600', (True, None),
          lambda _: 'glpat' not in open(os.path.join(conf, 'accounts.json')).read()
          and oct(os.stat(os.path.join(conf, 'tokens.json')).st_mode & 0o777) == '0o600')
    check('edita a identidade da conta', P('account-update', repo=None, id=pes['id'], commitName='Murilo F', commitEmail='p2@pessoal.test'),
          lambda r: r['account']['commitEmail'] == 'p2@pessoal.test')
    check('e-mail inválido é recusado', P('account-update', repo=None, id=pes['id'], commitEmail='sem-arroba'), expect_ok=False)
    check('testar conta', P('account-test', repo=None, id=emp['id']), lambda r: r['username'] == 'mferreira')
    check('lista repositórios do GitLab', G('account-repos', repo=None, id=emp['id']),
          lambda r: r['repos'][0]['fullName'] == 'grp/core' and r['repos'][0]['private'] and r['repos'][0]['httpsUrl'].endswith('core.git'))
    check('lista repositórios do GitHub', G('account-repos', repo=None, id=gh['id']), lambda r: r['repos'][0]['fullName'] == 'octo/site')

    sh(A, 'remote', 'add', 'emp', 'https://git.empresa.test/grp/core.git')
    sh(A, 'remote', 'add', 'pes', 'git@gitlab.com:me/trip.git')
    st = state()
    rem = {r['name']: r for r in st['remotes']}
    check('remoto HTTPS ligado à conta da empresa', (True, rem),
          lambda r: r['emp']['account']['username'] == 'mferreira' and r['emp']['webUrl'] == 'https://git.empresa.test/grp/core')
    check('remoto SSH reconhecido, com URL HTTPS sugerida', (True, rem),
          lambda r: r['pes']['ssh'] and r['pes']['httpsUrl'] == 'https://gitlab.com/me/trip.git' and r['pes']['account']['username'] == 'pessoal')
    check('estado traz a conta e a identidade do repositório', (True, st),
          lambda r: r['account']['username'] in ('mferreira', 'pessoal') and r['identity']['email'] == '')
    check('troca SSH por HTTPS', P('remote-to-https', name='pes'),
          lambda r: sh(A, 'remote', 'get-url', 'pes').strip() == 'https://gitlab.com/me/trip.git')
    check('trocar de novo é recusado', P('remote-to-https', name='pes'), expect_ok=False)
    check('aplica a identidade da conta só no repositório', P('account-identity', id=emp['id']),
          lambda r: sh(A, 'config', '--local', 'user.email').strip() == 'm@empresa.test')
    check('vincula a conta ao repositório', P('account-bind', id=pes['id'], identity=True),
          lambda r: sh(A, 'config', 'polvo.account').strip() == pes['id'] and sh(A, 'config', '--local', 'user.email').strip() == 'p2@pessoal.test')
    check('estado mostra a conta vinculada', G('state'), lambda r: r['account']['id'] == pes['id'] and r['account']['bound'])
    check('clone com conta vincula e aplica a identidade', P('clone', repo=None, url=bare, parent=W, name='c2', account=gh['id']),
          lambda r: sh(f'{W}/c2', 'config', 'polvo.account').strip() == gh['id']
          and sh(f'{W}/c2', 'config', '--local', 'user.email').strip() == 'octo@exemplo.test')
    check('fetch com contas conectadas continua funcionando', P('fetch', remote='origin'))
    check('log de atividade não mostra token', G('activity', repo=os.path.realpath(A)),
          lambda r: r['items'] and not any('glpat' in json.dumps(i) or 'ghp_' in json.dumps(i) or 'credential' in i['cmd'] for i in r['items']))
    check('open-url só aceita https', P('open-url', repo=None, url='javascript:alert(1)'), expect_ok=False)

    # ------------------------------------------------------------ pull requests / merge requests
    site = os.path.join(W, 'site.git')
    sh(W, 'init', '-q', '--bare', '-b', 'main', site)
    D = os.path.join(W, 'd')
    sh(W, 'clone', '-q', site, D)
    wr(f'{D}/s.txt', 's\n')
    sh(D, 'add', '.')
    sh(D, 'commit', '-qm', 'site')
    sh(D, 'push', '-q', 'origin', 'main')
    for br in ('feat', 'existe'):
        sh(D, 'checkout', '-q', '-b', br, 'main')
        wr(f'{D}/{br}.txt', br)
        sh(D, 'add', '.')
        sh(D, 'commit', '-qm', br)
        sh(D, 'push', '-q', 'origin', br)
    sh(D, 'checkout', '-q', '-b', 'fork-work', 'main')
    wr(f'{D}/fork.txt', 'fork')
    sh(D, 'add', '.')
    sh(D, 'commit', '-qm', 'do fork')
    fork_sha = head(D)
    sh(D, 'push', '-q', 'origin', 'fork-work:refs/pull/7/head')  # PR de fork: só existe como refs/pull/N/head
    sh(D, 'checkout', '-q', 'main')
    sh(D, 'branch', '-q', '-D', 'feat', 'existe', 'fork-work')
    sh(D, 'checkout', '-q', '-b', 'so-local')
    sh(D, 'checkout', '-q', 'main')
    sh(D, 'fetch', '-q', 'origin')
    # O remoto "parece" o GitHub (para casar com a conta), mas o git usa a pasta local.
    sh(D, 'remote', 'set-url', 'origin', 'https://github.com/octo/site.git')
    sh(D, 'config', f'url.{site}.insteadOf', 'https://github.com/octo/site.git')
    PR_SHAS[5] = head(D, 'origin/feat')
    PR_SHAS[7] = fork_sha
    FAKE_PRS[5] = fake_pr(5, 'feat', PR_SHAS[5])
    FAKE_PRS[7] = fake_pr(7, 'trabalho', fork_sha, fork=True, draft=True)
    prs = check('lista PRs do GitHub com CI e branch padrão', G('pr-list', repo=D),
                lambda r: r['available'] and r['provider'] == 'github' and r['defaultBranch'] == 'main' and r['project'] == 'octo/site'
                and [(x['number'], x['source'], x['ci'], x['fork'], x['draft']) for x in r['prs']]
                == [(5, 'feat', 'success', False, False), (7, 'trabalho', 'running', True, True)])
    check('lista de PRs não expõe o token', (True, prs), lambda r: 'ghp_' not in json.dumps(r))
    check('cria pull request', P('pr-create', repo=D, source='feat', target='main', title='Nova tela', body='corpo', draft=True),
          lambda r: r['pr']['number'] == 9 and CREATED[-1] == {'title': 'Nova tela', 'head': 'feat', 'base': 'main', 'body': 'corpo', 'draft': True})
    check('PR de branch que não está no remoto pede push antes', P('pr-create', repo=D, source='so-local', target='main', title='x'),
          lambda r: 'push' in r['error'], expect_ok=False)
    check('PR repetido dá mensagem clara', P('pr-create', repo=D, source='existe', target='main', title='x'),
          lambda r: 'Já existe' in r['error'], expect_ok=False)
    check('PR sem título é recusado', P('pr-create', repo=D, source='feat', target='main', title=' '), expect_ok=False)
    check('checkout do PR do mesmo repositório usa o branch dele', P('pr-checkout', repo=D, number=5),
          lambda r: state(D)['head']['branch'] == 'feat' and head(D) == PR_SHAS[5])
    check('checkout de PR de fork cria pr/N', P('pr-checkout', repo=D, number=7),
          lambda r: state(D)['head']['branch'] == 'pr/7' and head(D) == fork_sha)
    check('checkout do PR pode ser desfeito', P('undo', repo=D), lambda r: state(D)['head']['branch'] == 'feat')
    check('lista MRs do GitLab (CI vem do MR)', G('pr-list', remote='pes'),
          lambda r: r['available'] and r['provider'] == 'gitlab' and r['defaultBranch'] == 'develop'
          and r['prs'][0]['number'] == 3 and r['prs'][0]['ci'] == 'failed')
    sh(A, 'update-ref', 'refs/remotes/pes/rotas2', 'HEAD')
    check('cria merge request no GitLab (rascunho vira "Draft:")',
          P('pr-create', remote='pes', source='rotas2', target='develop', title='Rotas', draft=True, removeSource=True, squash=True),
          lambda r: r['pr']['number'] == 4 and CREATED[-1]['title'] == 'Draft: Rotas' and CREATED[-1]['remove_source_branch'] and CREATED[-1]['squash'])
    sh(A, 'update-ref', 'refs/remotes/emp/feat', 'HEAD')
    check('token do GitLab sem escopo api explica como resolver', P('pr-create', remote='emp', source='feat', target='main', title='x'),
          lambda r: 'escopo "api"' in r['error'], expect_ok=False)
    check('repositório sem conta: PRs indisponíveis, com motivo', G('pr-list', repo=B),
          lambda r: not r['available'] and r['reason'])
    check('remove conta e o token', P('account-remove', repo=None, id=emp['id']),
          lambda r: emp['id'] not in open(os.path.join(conf, 'tokens.json')).read() and len(G('accounts', repo=None)[1]['accounts']) == 2)

    # ------------------------------------------------------------ perfis
    prof0 = check('perfil "Padrão" criado com as contas existentes', G('profiles', repo=None),
                  lambda r: len(r['profiles']) == 1 and r['profiles'][0]['name'] == 'Padrão' and r['profiles'][0]['migrated']
                  and set(r['profiles'][0]['accounts']) == {pes['id'], gh['id']})
    padrao = prof0['profiles'][0]['id']
    check('conta removida sai do perfil', (True, prof0), lambda r: emp['id'] not in r['profiles'][0]['accounts'])
    trab = check('cria o perfil Trabalho', P('profile-save', repo=None, name='Trabalho', commitName='Murilo Trab',
                                             commitEmail='m@trab.test', accounts=[gh['id'], 'id-que-nao-existe']),
                 lambda r: r['profile']['accounts'] == [gh['id']] and r['profile']['color'] != prof0['profiles'][0]['color'])['profile']
    check('nome repetido é recusado', P('profile-save', repo=None, name='trabalho'), expect_ok=False)
    check('e-mail inválido é recusado', P('profile-save', repo=None, name='X', commitEmail='sem-arroba'), expect_ok=False)
    check('página traz o perfil ativo', (True, urllib.request.urlopen(BASE + '/').read().decode()),
          lambda r: f'name="polvo-profile" content="{padrao}"' in r)
    E = os.path.join(W, 'e')
    sh(W, 'init', '-q', '-b', 'main', E)
    sh(E, 'remote', 'add', 'pes', 'https://gitlab.com/me/trip.git')
    check('troca para Trabalho', P('profile-switch', repo=None, id=trab['id']), lambda r: G('ping', repo=None)[1]['profile'] == trab['id'])
    check('Contas mostra só as do perfil (as outras à parte)', G('accounts', repo=None),
          lambda r: [a['id'] for a in r['accounts']] == [gh['id']] and [(a['id'], a['profiles']) for a in r['others']] == [(pes['id'], ['Padrão'])])
    check('remoto de servidor sem conta no perfil: sem conta e com dica do outro perfil', G('state', repo=E),
          lambda r: r['remotes'][0]['account'] is None and r['profileHint'] and r['profileHint']['id'] == padrao
          and r['profileHint']['remote'] == 'pes' and r['profile']['id'] == trab['id'])
    check('PRs do GitLab indisponíveis no perfil sem a conta', G('pr-list', repo=E), lambda r: not r['available'])
    check('identidade do repositório vem do perfil', G('state', repo=E),
          lambda r: r['identity'] == {'name': 'Murilo Trab', 'email': 'm@trab.test', 'source': 'profile'})
    wr(f'{E}/x.txt', 'x\n')
    P('stage-all', repo=E)
    check('commit sai com o nome/e-mail do perfil', P('commit', repo=E, message='primeiro'),
          lambda r: sh(E, 'log', '-1', '--format=%an <%ae> / %cn <%ce>').strip() == 'Murilo Trab <m@trab.test> / Murilo Trab <m@trab.test>')
    check('…sem mexer no git config do repositório', (True, sh(E, 'config', '--local', '--list')), lambda r: 'user.' not in r)
    sh(E, 'config', 'user.name', 'Local')
    sh(E, 'config', 'user.email', 'local@repo.test')
    wr(f'{E}/y.txt', 'y\n')
    P('stage-all', repo=E)
    check('user.email do próprio repositório tem prioridade sobre o perfil', P('commit', repo=E, message='segundo'),
          lambda r: 'm@trab.test' not in sh(E, 'log', '-1', '--format=%ae %ce') and state(E)['identity']['source'] == 'repo')
    # (o teste roda com GIT_AUTHOR_EMAIL=t@t no ambiente, que o git põe acima do user.email local)
    author_before = sh(E, 'log', '-1', '--format=%an <%ae>').strip()
    sh(E, 'config', '--unset', 'user.email')
    sh(E, 'config', '--unset', 'user.name')
    check('amend mantém o autor original e o perfil vira o committer', P('commit', repo=E, message='segundo!', amend=True),
          lambda r: sh(E, 'log', '-1', '--format=%an <%ae> / %ce').strip() == f'{author_before} / m@trab.test')
    P('open', repo=None, path=E)
    check('recentes do Trabalho têm o repositório aberto nele', G('recent', repo=None),
          lambda r: [x['path'] for x in r['recent']] == [os.path.realpath(E)])
    P('profile-switch', repo=None, id=padrao)
    check('recentes do Padrão não mudam', G('recent', repo=None), lambda r: os.path.realpath(E) not in [x['path'] for x in r['recent']])
    check('no Padrão a conta do GitLab volta a valer', G('state', repo=E),
          lambda r: r['remotes'][0]['account']['id'] == pes['id'] and r['profileHint'] is None)
    check('não exclui o perfil ativo', P('profile-delete', repo=None, id=padrao), expect_ok=False)
    P('profile-save', repo=None, id=padrao, name='Padrão', accounts=[pes['id']])
    check('exclui perfil e as contas que só ele usava', P('profile-delete', repo=None, id=trab['id'], removeAccounts=True),
          lambda r: r['removedAccounts'] == [gh['id']] and [a['id'] for a in G('accounts', repo=None)[1]['accounts']] == [pes['id']]
          and gh['id'] not in open(os.path.join(conf, 'tokens.json')).read()
          and not os.path.exists(os.path.join(conf, 'profiles', trab['id'])))
    # migração de uma instalação antiga (sem profiles.json): tudo vai para o "Padrão"
    os.remove(os.path.join(conf, 'profiles.json'))
    with open(os.path.join(conf, 'recent.json'), 'w') as fh:
        json.dump([B], fh)
    check('migração: recria o Padrão com as contas e os recentes de antes', G('recent', repo=None),
          lambda r: [x['path'] for x in r['recent']] == [B] and G('profiles', repo=None)[1]['profiles'][0]['accounts'] == [pes['id']])

    check('lista os arquivos do repositório (paleta de comandos)', G('files', repo=E),
          lambda r: 'x.txt' in r['files'] and not r['truncated'])

    # ------------------------------------------------------------ preferências do sistema
    check('preferências do sistema começam no padrão (tema sóbrio)', G('app-settings', repo=None),
          lambda r: r['fresh'] and r['settings']['theme'] == 'sober' and r['settings']['autoFetch'] == 0)
    check('salva preferências do sistema', P('app-settings', repo=None, settings={'theme': 'vivid', 'autoFetch': 5, 'limit': 2000, 'defaultBranch': 'trunk'}),
          lambda r: r['settings']['theme'] == 'vivid' and r['settings']['autoFetch'] == 5 and r['settings']['limit'] == 2000)
    check('valores inválidos são recusados', P('app-settings', repo=None, settings={'theme': 'neon'}), expect_ok=False)
    check('auto-fetch acima de 60 é recusado', P('app-settings', repo=None, settings={'autoFetch': 90}), expect_ok=False)
    check('branch padrão inválido é recusado', P('app-settings', repo=None, settings={'defaultBranch': 'a..b'}), expect_ok=False)
    check('preferências valem para todos os perfis', (P('profile-save', repo=None, name='Outro'), G('app-settings', repo=None))[1],
          lambda r: r['settings']['theme'] == 'vivid' and not r['fresh'])
    check('página já traz as preferências (sem piscar o tema)', (True, urllib.request.urlopen(BASE + '/').read().decode()),
          lambda r: 'name="polvo-settings" content="{&quot;theme&quot;: &quot;vivid&quot;' in r)
    # ------------------------------------------------------------ amend de commit já enviado (histórico reescrito)
    rb = os.path.join(W, 'rw-remoto.git')
    sh(W, 'init', '-q', '--bare', '-b', 'main', rb)
    RW = os.path.join(W, 'rw')
    sh(W, 'clone', '-q', rb, RW)
    wr(f'{RW}/f.txt', 'um\n')
    sh(RW, 'add', '.')
    sh(RW, 'commit', '-qm', 'base')
    sh(RW, 'push', '-q', '-u', 'origin', 'main')
    wr(f'{RW}/f.txt', 'dois\n')
    P('stage-all', repo=RW)
    P('commit', repo=RW, message='feature')
    check('commit enviado (push)', P('push', repo=RW), lambda r: state(RW)['head']['ahead'] == 0)
    wr(f'{RW}/g.txt', 'esqueci\n')
    P('stage-all', repo=RW)
    check('amend do commit já enviado', P('commit', repo=RW, message='feature', amend=True),
          lambda r: (state(RW)['head']['ahead'], state(RW)['head']['behind']) == (1, 1))
    check('estado detecta histórico reescrito (pedir force push, não pull)', (True, state(RW)), lambda r: r['head']['rewritten'] is True)
    check('push normal é recusado', P('push', repo=RW), lambda r: 'rejected' in r.get('detail', '') or 'non-fast-forward' in r.get('detail', ''), expect_ok=False)
    check('force push com lease envia a versão nova', P('push', repo=RW, force=True),
          lambda r: (state(RW)['head']['ahead'], state(RW)['head']['behind'], state(RW)['head']['rewritten']) == (0, 0, False)
          and sh(RW, 'ls-tree', '--name-only', 'origin/main').split() == ['f.txt', 'g.txt'])
    # colega enviou commits: divergência normal, sem reescrita (aí o certo é pull)
    COL = os.path.join(W, 'rw-colega')
    sh(W, 'clone', '-q', rb, COL)
    wr(f'{COL}/h.txt', 'do colega\n')
    sh(COL, 'add', '.')
    sh(COL, 'commit', '-qm', 'colega')
    sh(COL, 'push', '-q', 'origin', 'main')
    wr(f'{RW}/i.txt', 'meu\n')
    P('stage-all', repo=RW)
    P('commit', repo=RW, message='meu commit')
    P('fetch', repo=RW)
    check('commits de outra pessoa no remoto não contam como reescrita', (True, state(RW)),
          lambda r: (r['head']['ahead'], r['head']['behind'], r['head']['rewritten']) == (1, 1, False))

    # ------------------------------------------------------------ diff ignorando espaços
    wr(f'{E}/x.txt', '  x\n')
    check('diff normal mostra mudança só de espaços', G('wipdiff', repo=E, path='x.txt'), lambda r: '+  x' in r['diff'])
    check('ignorar espaços (-w) esconde essa mudança', G('wipdiff', repo=E, path='x.txt', ws='all'), lambda r: '+  x' not in r['diff'])
    sh(E, 'checkout', '-q', '--', 'x.txt')

    # ------------------------------------------------------------ worktrees
    wt1 = os.path.join(W, 'wt-um')
    check('lista a worktree principal no estado', G('state', repo=E),
          lambda r: len(r['worktrees']) == 1 and r['worktrees'][0]['main'] and r['worktrees'][0]['current'])
    check('cria worktree com branch novo', P('worktree-add', repo=E, path=wt1, branch='wt-feature', new=True),
          lambda r: os.path.isdir(wt1) and sh(wt1, 'branch', '--show-current').strip() == 'wt-feature')
    check('estado mostra as duas worktrees', G('state', repo=E),
          lambda r: [(w['branch'], w['main'], w['current']) for w in r['worktrees']] == [('main', True, True), ('wt-feature', False, False)])
    check('checkout de branch aberto em outra worktree dá mensagem clara', P('checkout', repo=E, ref='wt-feature'),
          lambda r: 'outra worktree' in r['error'], expect_ok=False)
    check('pasta existente com arquivos é recusada', P('worktree-add', repo=E, path=W, branch='x', new=True), expect_ok=False)
    wr(os.path.join(W, 'um-arquivo'), 'x')
    check('caminho que é um arquivo dá mensagem clara', P('worktree-add', repo=E, path=os.path.join(W, 'um-arquivo'), branch='x', new=True),
          lambda r: 'arquivo' in r['error'], expect_ok=False)
    check('a worktree principal não pode ser removida', P('worktree-remove', repo=E, path=E), expect_ok=False)
    check('a worktree aberta vê a outra como "current"', G('state', repo=wt1),
          lambda r: [w['current'] for w in r['worktrees']] == [False, True])
    check('remove a worktree', P('worktree-remove', repo=E, path=wt1),
          lambda r: not os.path.exists(wt1) and len(G('state', repo=E)[1]['worktrees']) == 1)
    check('limpa worktrees que sumiram (prune)', P('worktree-prune', repo=E))
    sh(E, 'branch', '-q', '-D', 'wt-feature')

    # ------------------------------------------------------------ menu do arquivo (descartar no stage, editar, excluir, patch)
    wr(f'{E}/x.txt', 'x mudado\n')
    P('stage-all', repo=E)
    wr(f'{E}/x.txt', 'x mudado de novo\n')       # preparado + não preparado no mesmo arquivo
    check('descartar arquivo preparado volta ao último commit (stage e disco)', P('discard', repo=E, staged=['x.txt']),
          lambda r: open(f'{E}/x.txt').read() == sh(E, 'show', 'HEAD:x.txt') and not sh(E, 'status', '--porcelain', '--', 'x.txt').strip())
    wr(f'{E}/novo-preparado.txt', 'n\n')
    sh(E, 'add', 'novo-preparado.txt')
    check('descartar arquivo novo preparado tira do stage e apaga', P('discard', repo=E, staged=['novo-preparado.txt']),
          lambda r: not os.path.exists(f'{E}/novo-preparado.txt') and not sh(E, 'status', '--porcelain').strip())
    check('lê o arquivo para o editor do Polvo', G('read-file', repo=E, path='x.txt'), lambda r: r['editable'] and r['content'] == open(f'{E}/x.txt').read())
    check('editor: arquivo fora do repositório é recusado', G('read-file', repo=E, path='../fora.txt'), expect_ok=False)
    check('salva o arquivo editado', P('write-file', repo=E, path='x.txt', content='editado no Polvo\n'),
          lambda r: open(f'{E}/x.txt').read() == 'editado no Polvo\n')
    check('patch das alterações do arquivo', G('file-patch', repo=E, path='x.txt', kind='unstaged'),
          lambda r: r['patch'].startswith('diff --git a/x.txt b/x.txt') and '+editado no Polvo' in r['patch'])
    check('salva o patch (sem sobrescrever)', P('save-patch', repo=E, path='x.txt', kind='unstaged'),
          lambda r: r['file'].endswith('x.txt.patch') and '+editado no Polvo' in open(r['file']).read()
          and P('save-patch', repo=E, path='x.txt', kind='unstaged')[1]['file'].endswith('x.txt-2.patch'))
    check('patch de um arquivo num commit', G('file-patch', repo=E, path='y.txt', sha=head(E)), lambda r: '+y' in r['patch'] or 'y.txt' in r['patch'])
    sh(E, 'checkout', '-q', '--', 'x.txt')
    check('arquivo sem alterações não vira patch', G('file-patch', repo=E, path='x.txt', kind='unstaged'), expect_ok=False)
    check('excluir arquivo do disco vira uma exclusão nas alterações', P('delete-file', repo=E, path='y.txt'),
          lambda r: not os.path.exists(f'{E}/y.txt') and sh(E, 'status', '--porcelain', '--', 'y.txt').startswith(' D'))
    sh(E, 'checkout', '-q', '--', 'y.txt')
    first_e = sh(E, 'rev-list', '--max-parents=0', 'HEAD').strip()
    check('restaura um arquivo para a versão de um commit', P('restore-file', repo=E, sha=first_e, path='x.txt'),
          lambda r: open(f'{E}/x.txt').read() == sh(E, 'show', f'{first_e}:x.txt'))
    sh(E, 'reset', '-q', '--hard')

    # ------------------------------------------------------------ abrir no editor (comando próprio)
    fake_ed = os.path.join(W, 'editor.sh')
    ed_out = os.path.join(W, 'editor.out')
    wr(fake_ed, f'#!/bin/sh\nprintf "%s|" "$@" > "{ed_out}"\n')
    os.chmod(fake_ed, 0o755)
    check('lista os editores (com o escolhido)', G('editors', repo=None), lambda r: isinstance(r['editors'], list) and r['editor'] == '')
    check('editor desconhecido é recusado', P('app-settings', repo=None, settings={'editor': 'notepad'}), expect_ok=False)
    P('app-settings', repo=None, settings={'editor': 'custom', 'editorCmd': f'{fake_ed} --line {{line}} {{file}}'})

    def editor_args_written():
        for _ in range(50):
            if os.path.exists(ed_out):
                return open(ed_out).read()
            time.sleep(0.1)
        return ''
    check('abre um arquivo no editor, na linha pedida', P('open-editor', repo=E, path='x.txt', line=7),
          lambda r: editor_args_written() == f'--line|7|{os.path.realpath(os.path.join(E, "x.txt"))}|')
    os.remove(ed_out)
    check('abre o repositório inteiro', P('open-editor', repo=E),
          lambda r: editor_args_written().endswith(f'{os.path.realpath(E)}|'))
    check('não abre arquivo fora do repositório', P('open-editor', repo=E, path='../fora.txt'), expect_ok=False)
    P('app-settings', repo=None, settings={'editor': '', 'editorCmd': ''})

    sh(E, 'config', 'user.email', 'so@aqui.test')
    check('identidade só do repositório pode ser apagada (volta a do perfil)', P('identity', repo=E, scope='local', clear=True),
          lambda r: not sh(E, 'config', '--local', '--list').count('user.email'))
finally:
    api_srv.shutdown()
    srv.terminate()
    srv.wait(5)
    shutil.rmtree(W, ignore_errors=True)

failed = [r for r in results if not r[0]]
for passed, label, info in results:
    if not passed or VERBOSE:
        print(('ok     ' if passed else 'FALHOU ') + label + ('' if passed else '  -> ' + info))
print(f'\n{len(results) - len(failed)}/{len(results)} verificações passaram')
sys.exit(1 if failed else 0)

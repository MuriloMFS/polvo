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
    check('remove conta e o token', P('account-remove', repo=None, id=emp['id']),
          lambda r: emp['id'] not in open(os.path.join(conf, 'tokens.json')).read() and len(G('accounts', repo=None)[1]['accounts']) == 2)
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

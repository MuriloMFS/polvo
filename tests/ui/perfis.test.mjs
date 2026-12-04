// Perfis: migração dos dados antigos, criar perfil, trocar, aviso de repositório de outro perfil.
import { openPage, suite, sleep, REPO } from './lib.mjs';

const t = suite('perfis');
const p = await openPage();
const { ev, click } = p;
const modalBtn = re => `$$('.modal .btn').find(b => ${re}.test(b.textContent))`;
const menuItem = re => `$$('#menu-layer .menu-item').find(b => ${re}.test(b.textContent))`;
const waitReload = async () => { await sleep(1800); await p.settle(); };

// instalação "antiga": dados salvos sem perfil (abas com o repositório e lista em árvore)
await p.go();
await ev(`(() => { localStorage.clear(); localStorage.setItem('polvo.tabs', JSON.stringify([{ path: ${JSON.stringify(REPO)}, name: 'site' }]));
  localStorage.setItem('polvo.active', JSON.stringify(${JSON.stringify(REPO)})); localStorage.setItem('polvo.settings', JSON.stringify({ fileView: 'tree' })); })()`);
await ev(`post('account-add', { provider: 'github', host: 'github.com', token: 'ghp_TESTE_12345678' })`);
await p.send('Page.reload'); await waitReload();
p.errors.length = 0;
const padrao = await ev('PROFILE');
t.check('migração: abas antigas reabertas no perfil Padrão', (await ev('S.repo')) === REPO && (await ev('S.tabs.length')) === 1);
t.check('migração: preferências de interface mantidas', (await ev('settings.fileView')) === 'tree');
t.check('seletor mostra o perfil Padrão', (await ev(`$('#profile-btn').hidden === false && $('#profile-btn .pf-name').textContent`)) === 'Padrão');
t.check('conta conectada entrou no Padrão', (await ev('S.profile.accounts.length')) === 1);
t.check('PRs disponíveis no Padrão', (await ev('S.prs?.available')) === true);

await click(`$('#profile-btn')`);
t.check('menu do perfil lista perfis e ações', /Padrão[\s\S]*Novo perfil/.test(await ev(`$('#menu-layer').innerText`)));
await click(menuItem('/Novo perfil/'));
await ev(`(() => { const i = $$('.modal input[type=text]'); i[0].value = 'Pessoal'; i[1].value = 'Murilo'; i[2].value = 'murilo@pessoal.test'; })()`);
t.check('formulário lista as contas para escolher', (await ev(`$$('.modal .pf-acc').length`)) === 1);
await click(modalBtn('/Criar perfil/'), { wait: 500 });
t.check('pergunta se quer trocar para o novo perfil', /Trocar para Pessoal/.test(await ev(`$('.modal')?.innerText || ''`)));
await click(modalBtn('/Trocar para Pessoal/')); await waitReload();
t.check('trocou: seletor mostra Pessoal', (await ev(`$('#profile-btn .pf-name').textContent`)) === 'Pessoal' && (await ev('PROFILE')) !== padrao);
t.check('perfil novo começa sem abas', (await ev(`!S.repo && !$('#welcome').hidden`)) === true);
t.check('preferências de interface são do perfil', (await ev('settings.fileView')) !== 'tree');

await ev(`openRepo(${JSON.stringify(REPO)})`); await waitReload();
t.check('aviso: repositório usa conta de outro perfil', /perfil Padrão/.test(await ev(`$('#profile-hint').hidden ? '' : $('#profile-hint').innerText`)));
t.check('sem a conta, PRs indisponíveis neste perfil', (await ev('S.prs?.available')) === false);
await p.shot('aviso-de-perfil');
await ev('void accountsDialog()'); await sleep(600);
t.check('Contas mostra a conta do outro perfil com "Usar neste perfil"', /Contas de outros perfis[\s\S]*Usar neste perfil/i.test(await ev(`$('.modal').innerText`)));
await ev('modals[modals.length - 1].close(null)'); await sleep(200);
await click(`$$('#profile-hint .btn').find(b => /Trocar para Padrão/.test(b.textContent))`); await waitReload();
t.check('troca pelo aviso volta ao Padrão com as abas dele', (await ev('PROFILE')) === padrao && (await ev('S.repo')) === REPO && (await ev('settings.fileView')) === 'tree');
t.check('no Padrão não há aviso', (await ev(`$('#profile-hint').hidden`)) === true);

t.finish(p);

// Pull requests (API falsa do GitHub): lista com CI, checkout pelo PR (inclusive de fork) e criar PR.
import { existsSync, readFileSync } from 'node:fs';
import { openPage, suite, sleep, REPO } from './lib.mjs';

const t = suite('prs');
const p = await openPage();
const { ev, click } = p;
const prItem = n => `$$('#side-list .pr-item').find(x => x.dataset.num === '${n}')`;
const modalBtn = re => `$$('.modal .btn').find(b => ${re}.test(b.textContent))`;

await p.go();
await ev('localStorage.clear()');
t.check('conta do GitHub (falsa) conectada', (await ev(`post('account-add', { provider: 'github', host: 'github.com', token: 'ghp_TESTE_12345678' }).then(r => r.account.username)`)) === 'octo');
await p.open();

t.check('seção "Pull requests" na barra lateral', /Pull requests/i.test(await ev(`$('[data-toggle="prs"]')?.innerText || ''`)));
t.check('lista os 2 PRs abertos', (await ev(`$$('#side-list .pr-item').length`)) === 2);
t.check('#5 com CI passando', (await ev(`!!${prItem(5)}?.querySelector('.ci-success')`)) === true);
t.check('#7 de fork: rascunho e CI rodando', (await ev(`!!${prItem(7)}?.querySelector('.ci-running') && /rascunho/.test(${prItem(7)}.innerText)`)) === true);
t.check('etiqueta origin/feat no grafo mostra o ícone de PR', (await ev(`!!$$('#rows .pill').find(x => x.dataset.rname === 'origin/feat')?.querySelector('.pill-pr svg path')`)) === true);
await p.shot('pull-requests');
await click(prItem(5));
t.check('clique no PR seleciona o último commit dele', (await ev(`S.selected === S.prs.prs.find(x => x.number === 5).sha`)) === true);
await click(prItem(5), { count: 2, wait: 1500 }); await p.settle();
t.check('duplo clique no PR faz checkout do branch', (await ev('S.state.head.branch')) === 'feat');
t.check('branch local feat ganha a marca #5', /#5/.test(await ev(`$$('#side-list .side-item').find(x => x.dataset.kind === 'local' && x.dataset.name === 'feat')?.innerText || ''`)));
await click(prItem(7), { button: 'right', wait: 200 });
t.check('menu do PR de fork oferece checkout em pr/7', /Checkout \(cria pr\/7\)/.test(await ev(`$('#menu-layer').innerText`)));
await click(`$$('#menu-layer .menu-item').find(b => /Checkout/.test(b.textContent))`, { wait: 1500 }); await p.settle();
t.check('checkout do PR de fork cria pr/7', (await ev('S.state.head.branch')) === 'pr/7');

// criar PR de um branch que ainda não está no remoto
await ev(`doCheckout('local', 'nova')`); await sleep(1200); await p.settle();
await click(`$('[data-act="new-pr"]')`, { wait: 400 });
t.check('pede para fazer push antes', /ainda não está em/.test(await ev(`$('.modal')?.innerText || ''`)));
await click(modalBtn('/Fazer push e continuar/'), { wait: 2500 }); await p.settle();
t.check('push feito e o formulário aparece', /Criar pull request/.test(await ev(`$('.modal')?.innerText || ''`)) && (await ev(`S.state.branches.find(b => b.name === 'nova').upstream`)) === 'origin/nova');
t.check('destino padrão é o branch principal', (await ev(`$('.modal select').value`)) === 'main');
t.check('título vem do último commit', (await ev(`$('.modal input[type=text]').value`)) === 'Adiciona página nova');
await ev(`$('.modal textarea').value = 'Página nova do site'`);
await click(modalBtn('/^Criar pull request$/'), { wait: 1500 }); await p.settle();
const created = existsSync(process.env.POLVO_CREATED) ? JSON.parse(readFileSync(process.env.POLVO_CREATED, 'utf8')) : {};
t.check('PR criado com os dados do formulário', created.head === 'nova' && created.base === 'main' && created.title === 'Adiciona página nova' && created.body === 'Página nova do site', JSON.stringify(created));
t.check('aviso "Pull request #9 criado"', /Pull request #9 criado/.test(await ev('document.body.innerText')));
await sleep(500); await p.settle();
t.check('lista atualizada com o novo PR', (await ev(`$$('#side-list .pr-item').length`)) === 3);
t.check('criar de novo para o mesmo branch avisa que já existe', (await ev(`(async () => { createPrDialog('nova'); await new Promise(r => setTimeout(r, 300)); return /Já existe o pull request #9/.test(document.body.innerText); })()`)) === true);

t.finish(p);
void REPO;

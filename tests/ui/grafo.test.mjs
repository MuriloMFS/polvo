// Grafo: seleção de vários commits (squash, cherry-pick, diferença), duplo clique para checkout,
// largura das colunas e colunas escondidas.
import { openPage, suite, sleep } from './lib.mjs';

const t = suite('grafo');
const p = await openPage();
const { ev, click, key } = p;
const row = subj => `$$('#rows .row').find(r => r.querySelector('.c-msg')?.firstChild?.textContent === ${JSON.stringify(subj)})?.querySelector('.c-msg')`;
const chain = () => ev(`(() => { const out = []; let s = S.state.head.sha; while (s && out.length < 4) { const c = S.commits[S.index.get(s)]; if (!c) break; out.push(c.subject); s = c.parents[0]; } return JSON.stringify(out); })()`);
const head = () => ev('S.state.head.branch');
const CMD = 4, SHIFT = 8;

await p.open();
await ev('localStorage.clear()');

// ---- vários commits
await click(row('Terceiro commit'));
await click(row('Segundo commit'), { mods: CMD, wait: 600 });
t.check('⌘+clique: 2 commits na seleção', (await ev('S.multi.size')) === 2);
t.check('as duas linhas aparecem selecionadas', (await ev(`$$('#rows .row.sel').length`)) === 2);
t.check('painel mostra "2 commits selecionados"', /2 commits selecionados/.test(await ev(`$('#detail').innerText`)));
t.check('mostra os arquivos da diferença entre os dois', (await ev(`$$('#detail .multi-compare .frow').map(r => r.dataset.path).join()`)) === 'a.txt');
t.check('squash disponível', (await ev(`!$$('#detail .multi-acts .btn').find(b => /squash/.test(b.textContent)).disabled`)) === true);
t.check('cherry-pick desabilitado (já estão no main)', (await ev(`$$('#detail .multi-acts .btn').find(b => /Cherry-pick/.test(b.textContent)).disabled`)) === true);
await p.shot('varios-commits');
await click(`$('#detail .multi-compare .frow')`, { wait: 700 });
t.check('arquivo da diferença abre o diff entre os dois commits', /→/.test(await ev(`$('#diff-head .dh-where').textContent`)) && !!(await ev('S.diff.base')));
await key('Escape', 'Escape');
t.check('Esc fecha o diff e mantém a seleção', (await ev('S.multi.size')) === 2 && (await ev(`$('#diff-view').hidden`)) === true);
await click(row('Segundo commit'), { mods: CMD, wait: 400 });
t.check('⌘+clique de novo tira da seleção', (await ev('S.multi.size')) === 0);
await click(row('Terceiro commit'));
await click(row('Primeiro commit'), { mods: SHIFT, wait: 600 });
t.check('Shift+clique seleciona o intervalo inteiro (5)', (await ev('S.multi.size')) === 5);
t.check('commits que não são seguidos: squash indisponível com motivo', /Squash indisponível/.test(await ev(`$('#detail').innerText`)));
await key('Escape', 'Escape');
t.check('Esc limpa a seleção', (await ev('S.multi.size')) === 0);
await click(row('Terceiro commit'));
await click(row('Segundo commit'), { mods: CMD, wait: 500 });
await click(row('Segundo commit'), { button: 'right', wait: 200 });
t.check('botão direito na seleção mostra o menu de vários commits', /2 commits selecionados/i.test(await ev(`$('#menu-layer').innerText`)));
await key('Escape', 'Escape');
await click(`$$('#detail .multi-acts .btn').find(b => /squash/.test(b.textContent))`, { wait: 400 });
t.check('squash avisa que os commits já estão no remoto (force push)', /force push/.test(await ev(`$('.modal').innerText`)));
t.check('squash junta as mensagens', (await ev(`$('.modal textarea').value`)) === 'Segundo commit\n\nTerceiro commit');
await ev(`$('.modal textarea').value = 'Segundo e terceiro'`);
await click(`$$('.modal .btn').find(b => /Juntar 2/.test(b.textContent))`, { wait: 1500 }); await p.settle();
t.check('squash feito', (await chain()).startsWith('["Segundo e terceiro","Primeiro commit"'), await chain());
await ev('doUndo(false)'); await sleep(1200); await p.settle();
t.check('⌘Z desfaz o squash', (await chain()).startsWith('["Terceiro commit","Segundo commit"'), await chain());
await click(row('Tela de login'));
await click(row('Só no remoto'), { mods: CMD, wait: 600 });
t.check('cherry-pick habilitado para commits de outro branch', /Cherry-pick para main/.test(await ev(`$$('#detail .multi-acts .btn').find(b => /Cherry-pick/.test(b.textContent)).textContent`)));
await click(`$$('#detail .multi-acts .btn').find(b => /Cherry-pick/.test(b.textContent))`);
await click(`$$('.modal .btn').find(b => b.textContent === 'Cherry-pick')`, { wait: 1500 }); await p.settle();
t.check('cherry-pick dos dois, do mais antigo para o mais novo', (await chain()).startsWith('["Só no remoto","Tela de login","Terceiro commit"'), await chain());
await ev('doUndo(false)'); await sleep(1200); await p.settle();

// ---- duplo clique: checkout
await click(`$$('#rows .pill').find(x => x.dataset.rname === 'feature/login')`, { count: 2, wait: 600 }); await p.settle();
t.check('duplo clique na etiqueta do grafo faz checkout', (await head()) === 'feature/login');
await click(`$$('#side-list .side-item').find(x => x.dataset.kind === 'local' && x.dataset.name === 'main')`, { count: 2, wait: 600 }); await p.settle();
t.check('duplo clique na barra lateral faz checkout', (await head()) === 'main');
await click(row('Tela de login'), { count: 2, wait: 600 }); await p.settle();
t.check('duplo clique na linha do commit faz checkout do branch dela', (await head()) === 'feature/login');
await click(`$$('#side-list .side-item').find(x => x.dataset.kind === 'remote' && x.dataset.name === 'origin/feature/remota')`, { count: 2, wait: 800 }); await p.settle();
t.check('duplo clique no remoto cria o branch local rastreando', (await head()) === 'feature/remota' && (await ev(`S.state.branches.find(b => b.name === 'feature/remota')?.upstream`)) === 'origin/feature/remota');
await click(`$$('#side-list .side-item').find(x => x.dataset.kind === 'remote' && x.dataset.name === 'origin/main')`, { count: 2, wait: 800 }); await p.settle();
t.check('duplo clique no remoto de um branch que já existe: checkout do local', (await head()) === 'main');

// ---- largura das colunas
const w = sel => ev(`Math.round($('${sel}').getBoundingClientRect().width)`);
const drag = async (sel, dx) => {
  const pt = await p.point(sel);
  await p.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pt.x, y: pt.y, button: 'left', buttons: 1, clickCount: 1 });
  for (let i = 1; i <= 5; i++) { await p.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pt.x + dx * i / 5, y: pt.y, button: 'left', buttons: 1 }); await sleep(30); }
  await p.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pt.x + dx, y: pt.y, button: 'left', buttons: 0, clickCount: 1 }); await sleep(150);
};
const g0 = await w('.h-graph');
await drag(`$('.h-graph .col-resize')`, 60);
const g1 = await w('.h-graph');
t.check('arrastar a divisória do Grafo aumenta a coluna', g1 >= g0 + 55, `${g0} -> ${g1}`);
t.check('as linhas acompanham o cabeçalho', (await w('#rows .row .c-graph')) === g1);
await drag(`$('.h-author .col-resize')`, -900);
t.check('a mensagem nunca fica menor que 120px', (await w('.h-msg')) >= 118);
await p.go('#open=' + encodeURIComponent(process.env.POLVO_REPO));
t.check('larguras ficam salvas', (await w('.h-graph')) === g1);
await click(`$('.h-graph .col-resize')`, { count: 2, wait: 200 });
t.check('duplo clique na divisória volta ao padrão', (await w('.h-graph')) === (await ev('autoGraphWidth()')));

// ---- colunas escondidas
const menu = async label => { await click(`$('#cols-btn')`, { wait: 200 }); await click(`$$('#menu-layer .menu-item').find(b => b.textContent.trim() === ${JSON.stringify(label)} || ${JSON.stringify(label)} === 'todas' && /Mostrar todas/.test(b.textContent))`); };
await menu('Autor'); await menu('SHA');
t.check('esconder Autor e SHA', (await ev(`getComputedStyle($('.h-author')).display === 'none' && getComputedStyle($('#rows .c-sha')).display === 'none' && getComputedStyle($('.h-date')).display !== 'none'`)) === true);
await menu('Branch / Tag');
t.check('esconder Branch/Tag encosta o grafo na esquerda', (await ev(`Math.round($('#graph-canvas').getBoundingClientRect().left - $('#graph-scroll').getBoundingClientRect().left)`)) === 0);
await menu('todas');
t.check('"Mostrar todas" volta tudo', (await ev(`getComputedStyle($('.h-author')).display !== 'none' && getComputedStyle($('.h-refs')).display !== 'none'`)) === true);

t.finish(p);

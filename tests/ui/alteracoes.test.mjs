// Alterações não commitadas (WIP): termos do GitKraken, faixa "N alterações não commitadas",
// troca automática para o WIP, ícones e o botão de push (spinner que some no fim).
import { openPage, suite, sleep } from './lib.mjs';

const t = suite('alteracoes');
const p = await openPage();
const { ev, click } = p;
const clickRow = i => click(`$$('#rows .row')[${i}].querySelector('.c-msg')`, { wait: 600 });

await p.open();
await ev('localStorage.clear()');

// ícones (Lucide)
t.check('ícones carregados', (await ev('Object.keys(window.POLVO_ICONS || {}).length')) >= 50);
t.check('nenhum ícone em branco na tela', (await ev(`$$('svg.ic').filter(s => !s.innerHTML.trim()).length`)) === 0);

// faixa e troca automática
await clickRow(2);
t.check('sem alterações: sem faixa', (await ev(`!!$('#detail .wip-banner')`)) === false);
await clickRow(0);
await ev(`(async () => { await rpost('write-file', { path: 'a.txt', content: 'mudou\\n' }); await refresh(); })()`); await sleep(600); await p.settle();
t.check('alterações novas com o HEAD aberto: o painel vai para o WIP', (await ev('S.selected')) === 'WIP');
const wip = await ev(`$('#detail').innerText`);
t.check('título "N file change on <branch>"', /1 file change on\s*main/.test(wip), wip.slice(0, 80));
t.check('seções Unstaged Files / Staged Files', /Unstaged Files[\s\S]*Staged Files/.test(wip));
t.check('botões Stage All Changes / Unstage All Changes', /Stage All Changes/.test(wip) && /Unstage All Changes/.test(wip));
t.check('sem nada no stage: "Stage Changes to Commit" desabilitado', (await ev(`$('#cb-commit').textContent + '|' + $('#cb-commit').disabled`)) === 'Stage Changes to Commit|true');
t.check('Commit summary e Description', (await ev(`$('#cb-summary').placeholder + '|' + $('#cb-body').placeholder`)) === 'Commit summary|Description');
await clickRow(3);
t.check('outro commit aberto mostra a faixa de alterações não commitadas', /1 alteração não commitada/.test(await ev(`$('#detail .wip-banner')?.innerText || ''`)));
await ev(`(async () => { await rpost('write-file', { path: 'b.txt', content: 'b\\n' }); await refresh(); })()`); await sleep(600); await p.settle();
t.check('a faixa atualiza a contagem sozinha', /2 alterações não commitadas/.test(await ev(`$('#detail .wip-banner')?.innerText || ''`)));
t.check('…sem tirar você do commit que estava vendo', (await ev('S.selected')) !== 'WIP');
await p.shot('faixa-wip');
await ev(`$('#detail .wip-banner').click()`); await sleep(500);
t.check('clicar na faixa mostra as alterações', (await ev('S.selected')) === 'WIP' && /a\.txt[\s\S]*b\.txt/.test(await ev(`$('#detail').innerText`)));
await click(`$$('#detail .btn').find(b => b.textContent === 'Stage All Changes')`, { wait: 800 }); await p.settle();
t.check('depois do stage: "Commit Changes to 2 Files"', (await ev(`$('#cb-commit').textContent`)) === 'Commit Changes to 2 Files');

// push: o hook pre-push demora 2 s
await ev(`(async () => { await rpost('commit', { message: 'para push' }); await refresh(); })()`); await p.settle();
const t0 = Date.now();
await ev(`$('#tb-push').click()`); await sleep(500);
t.check('durante o push o botão mostra o spinner', (await ev(`!!$('#tb-push .tb-spin') && $('#tb-push').classList.contains('working') && getComputedStyle($('#tb-push .ic')).display === 'none'`)) === true);
await p.settle(); await sleep(300);
t.check('depois do push o spinner some e o ícone volta', (await ev(`!$('#tb-push .tb-spin') && !$('#tb-push').classList.contains('working') && getComputedStyle($('#tb-push .ic')).display !== 'none'`)) === true);
t.check('o push esperou o hook (≥ 2 s)', Date.now() - t0 >= 2000);
t.check('push concluído', /Push concluído/.test(await ev('document.body.innerText')));

// ---- amend de um commit já enviado (o caso que dava conflito): o certo é force push, não pull
await ev(`$$('#toasts .toast').forEach(x => x.remove())`);
await ev(`(async () => { await rpost('write-file', { path: 'esqueci.txt', content: 'x\\n' }); await rpost('stage-all'); await refresh(); selectCommit('WIP'); })()`); await sleep(700);
await click(`$('#cb-amend')`, { wait: 600 });
t.check('marcar amend num commit já enviado avisa que vai precisar de force push', /force push \(não pull\)/.test(await ev(`$('#cb-hint').textContent`)));
await click(`$('#cb-commit')`, { wait: 400 });
t.check('antes do amend, confirma que o commit já foi enviado', /já foi enviado/.test(await ev(`$('.modal')?.innerText || ''`)));
await click(`$$('.modal .btn').find(b => /Amend mesmo assim/.test(b.textContent))`, { wait: 1200 }); await p.settle();
t.check('depois do amend: branch reescrito (↑1 ↓1)', (await ev(`[S.state.head.ahead, S.state.head.behind, S.state.head.rewritten].join()`)) === '1,1,true');
t.check('aviso oferece force push', /Force push/.test(await ev(`$('#toasts').innerText`)));
await ev(`$$('#toasts .toast').forEach(x => x.remove())`);
await ev(`$('#tb-push').click()`); await sleep(3000); await p.settle();
t.check('push recusado oferece force push (e não "Fazer pull agora")', /reescreveu commits[\s\S]*Force push/.test(await ev(`$('#toasts').innerText`)) && !/Fazer pull agora/.test(await ev(`$('#toasts').innerText`)));
await ev(`$$('#toasts .toast').forEach(x => x.remove())`);
p.errors.splice(0, p.errors.length, ...p.errors.filter(e => !/rejected|non-fast-forward|failed to push|Push rejeitado/.test(e)));  // recusa esperada acima
await click(`$('#tb-pull')`, { wait: 400 });
t.check('Pull avisa que o branch foi reescrito antes de juntar', /Seu branch foi reescrito/.test(await ev(`$('.modal')?.innerText || ''`)));
await click(`$$('.modal .btn').find(b => /^Force push/.test(b.textContent))`, { wait: 400 });
await click(`$$('.modal .btn').find(b => b.textContent === 'Force push')`, { wait: 3500 }); await p.settle();
t.check('force push envia a versão nova sem conflito', (await ev(`[S.state.head.ahead, S.state.head.behind, S.state.head.rewritten, S.state.operation || ''].join()`)) === '0,0,false,');

t.finish(p);

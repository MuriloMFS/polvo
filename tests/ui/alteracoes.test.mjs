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

t.finish(p);

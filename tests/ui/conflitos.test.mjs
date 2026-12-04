// Editor de conflitos de 3 painéis, paleta de comandos e destaque de sintaxe no diff.
import { readFileSync } from 'node:fs';
import { openPage, suite, sleep, REPO } from './lib.mjs';

const t = suite('conflitos');
const p = await openPage();
const { ev, click, key } = p;
const CMD = 4, SHIFT = 8;

await p.open();
await ev('localStorage.clear()');

// ---- paleta de comandos
await key('p', 'KeyP', CMD); await sleep(400);
t.check('⌘P abre a paleta', (await ev(`!!$('.pal-back')`)) === true);
await p.type('alerts');
t.check('busca aproximada acha o arquivo', /alerts\.ts/.test(await ev(`$('.pal-item.on')?.innerText || ''`)));
await ev(`(() => { const i = $('.pal-input'); i.value = 'fssl'; i.dispatchEvent(new Event('input')); })()`); await sleep(200);
t.check('acha o branch pelas iniciais (fssl → feat/ssl)', /feat\/ssl/.test(await ev(`$('.pal-item.on')?.innerText || ''`)));
await key('Escape', 'Escape');
t.check('Esc fecha a paleta', (await ev(`!$('.pal-back')`)) === true);
await key('p', 'KeyP', CMD | SHIFT); await sleep(300);
t.check('⌘⇧P abre em modo ações', (await ev(`$('.pal-input').value`)) === '>');
await p.type('tema vib');
t.check('ação "Tema: Escuro vibrante" encontrada', /Tema: Escuro vibrante/.test(await ev(`$('.pal-item.on')?.innerText || ''`)));
await key('Enter', 'Enter'); await sleep(300);
t.check('Enter executa a ação', (await ev('document.documentElement.dataset.theme')) === 'vivid');
t.check('a ação fica no histórico da paleta', (await ev(`store.get('palRecent', [])[0]`)) === 'theme-vivid');
await ev(`settings.theme = 'sober'; saveSettings(); applyTheme()`);

// ---- editor de conflitos
await ev(`selectCommit('WIP')`); await sleep(500);
await click(`$('#detail .frow[data-kind="conflicted"]')`, { wait: 900 });
t.check('arquivo em conflito abre o editor de 3 painéis', (await ev(`$$('#diff-body .mg-pane').length === 2 && !!$('#diff-body .mg-ta')`)) === true);
t.check('mostra 2 conflitos', /2 conflitos/.test(await ev(`$('#diff-body .mg-bar').innerText`)));
t.check('destaque de sintaxe nos painéis', (await ev(`!!$('#diff-body .mg-pane .hljs-keyword') && !!$('#diff-body .mg-pane .hljs-string')`)) === true);
t.check('comentário de várias linhas colorido', (await ev(`$$('#diff-body .mg-pane[data-side="ours"] .hljs-comment').map(x => x.textContent).join('|')`)).includes('de várias linhas'));
t.check('resultado começa com os 6 marcadores', /6 marcadores restantes/.test(await ev(`$('.mg-left').innerText`)));
await click(`$('#diff-body .mg-pane[data-side="ours"] input[data-k="0"]')`);
await click(`$('#diff-body .mg-pane[data-side="theirs"] input[data-k="1"]')`);
const out = await ev(`$('#diff-body .mg-ta').value`);
t.check('A no conflito 1 e B no conflito 2 vão para o resultado', out.includes('return 45;') && out.includes("'Certificados SSL'") && !out.includes('<<<<<<<'));
t.check('contador: 2 de 2 e sem marcadores', /2 de 2/.test(await ev(`$('.mg-bar').innerText`)) && /sem marcadores/.test(await ev(`$('.mg-left').innerText`)));
await click(`$('#diff-body .mg-pane[data-side="theirs"] input[data-k="0"]')`);
t.check('os dois lados entram na ordem dos cliques', /return 45;\n\s*return 15;/.test(await ev(`$('#diff-body .mg-ta').value`)));
await click(`$('#diff-body .mg-pane[data-side="theirs"] input[data-k="0"]')`);
await p.shot('editor-de-conflitos');
await ev(`(() => { const ta = $('#diff-body .mg-ta'); ta.focus(); ta.selectionStart = ta.selectionEnd = 0; })()`);
await p.type('// revisado\n'); await sleep(900);
t.check('edição à mão no resultado é mantida e avisada', (await ev(`$('#diff-body .mg-ta').value.startsWith('// revisado')`)) === true && /editado à mão/.test(await ev(`$('.mg-bar').innerText`)));
t.check('com edição à mão, as caixas ficam travadas', (await ev(`$$('#diff-body .mg-pane input').every(i => i.disabled)`)) === true);
await click(`$$('#diff-body .btn').find(b => /Salvar e marcar/.test(b.textContent))`, { wait: 1500 }); await p.settle();
const f = readFileSync(REPO + '/alerts.ts', 'utf8');
t.check('arquivo salvo com o resultado', f.startsWith('// revisado\n') && f.includes('return 45;') && f.includes("'Certificados SSL'") && !f.includes('<<<<<<<'));
t.check('marcado como resolvido', (await ev('S.state.status.conflicted.length')) === 0);

// ---- destaque de sintaxe no diff
await ev(`(async () => { await rpost('write-file', { path: 'api.ts', content: 'export const api = { get: (u: string) => fetch(u) };\\n' }); await refresh(); selectCommit('WIP'); })()`); await sleep(800);
await click(`$$('#detail .frow').find(r => r.dataset.path === 'api.ts' && r.dataset.kind === 'unstaged')`, { wait: 900 });
t.check('diff de .ts com destaque de sintaxe', (await ev(`!!$('#diff-body .dl.add .hljs-keyword')`)) === true);
t.check('a parte alterada continua marcada por cima das cores', (await ev(`!!$('#diff-body .dl .wd')`)) === true);
await ev('settings.syntax = false; saveSettings(); loadDiff(true)'); await sleep(700);
t.check('a opção desliga o destaque', (await ev(`!$('#diff-body .hljs-keyword')`)) === true);
await ev('settings.syntax = true; saveSettings()');

t.finish(p);

// Opções do diff (ignorar espaços, palavras), worktrees e "Abrir no editor".
import { chmodSync, existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { openPage, suite, sleep, REPO } from './lib.mjs';

const t = suite('ferramentas');
const p = await openPage();
const { ev, click } = p;
const W = dirname(REPO);

await p.open();
await ev('localStorage.clear()');

// ---- diff: palavras e espaços
writeFileSync(join(REPO, 'a.txt'), 'a\nb  mudou aqui\nc\n');   // linha "b" ganha palavras novas
writeFileSync(join(REPO, 'login.txt'), '');                    // (arquivo do outro branch: ignorado)
rmSync(join(REPO, 'login.txt'));
await ev(`(async () => { await refresh(); selectCommit('WIP'); })()`); await sleep(700);
await click(`$$('#detail .frow').find(r => r.dataset.path === 'a.txt' && r.dataset.kind === 'unstaged')`, { wait: 900 });
t.check('botões "Ignorar espaços" e "Palavras" no diff', (await ev(`$$('#diff-head .btn.toggle').map(b => b.textContent).join('|')`)) === 'Ignorar espaços|Palavras');
t.check('"Palavras" vem ligado e marca só as palavras novas', (await ev(`$$('#diff-body .dl.add .wd').map(x => x.textContent).join('|')`)) === '  mudou aqui');
await click(`$$('#diff-head .btn.toggle').find(b => b.textContent === 'Palavras')`, { wait: 700 });
t.check('desligar "Palavras" volta ao destaque simples', (await ev(`settings.wordDiff`)) === false);
await click(`$$('#diff-head .btn.toggle').find(b => b.textContent === 'Palavras')`, { wait: 700 });
writeFileSync(join(REPO, 'a.txt'), 'a\n  b\nc\n');            // só indentação
await ev(`loadDiff(true)`); await sleep(700);
t.check('mudança só de espaços aparece normalmente', /\+\s*b/.test(await ev(`$('#diff-body').innerText`)));
await click(`$$('#diff-head .btn.toggle').find(b => b.textContent === 'Ignorar espaços')`, { wait: 800 });
t.check('"Ignorar espaços" esconde a mudança e explica', !/\+\s*b/.test(await ev(`$('#diff-body').innerText`)) && /Só há mudanças de espaços/.test(await ev(`$('#diff-body').innerText`)));
await click(`$$('#diff-head .btn.toggle').find(b => b.textContent === 'Ignorar espaços')`, { wait: 600 });

// ---- abrir no editor (um "editor" de mentira que anota o que recebeu)
const fake = join(W, 'editor.sh'), log = join(W, 'editor.out');
writeFileSync(fake, `#!/bin/sh\nprintf "%s|" "$@" > "${log}"\n`); chmodSync(fake, 0o755);
await ev(`(async () => { settings.editor = 'custom'; settings.editorCmd = ${JSON.stringify(fake + ' --line {line} {file}')}; await saveSettings(); })()`);
await click(`$$('#diff-head .icon-btn').find(b => /Abrir no editor/.test(b.title))`, { wait: 800 });
let got = ''; for (let i = 0; i < 30 && !got; i++) { if (existsSync(log)) got = readFileSync(log, 'utf8'); else await sleep(100); }
t.check('botão do diff abre o arquivo no editor, na primeira linha alterada', /^--line\|2\|.*a\.txt\|$/.test(got), got);
rmSync(log, { force: true });
await ev(`closeDiff()`);
await click(`$('#tb-repo')`); await click(`$$('#menu-layer .menu-item').find(b => /Abrir no editor/.test(b.textContent))`, { wait: 800 });
got = ''; for (let i = 0; i < 30 && !got; i++) { if (existsSync(log)) got = readFileSync(log, 'utf8'); else await sleep(100); }
t.check('menu do repositório abre a pasta inteira no editor', got.endsWith('projeto|'), got);
await ev(`(async () => { settings.editor = ''; settings.editorCmd = ''; await saveSettings(); })()`);
await ev(`(async () => { await rpost('discard-all').catch(() => {}); await refresh(); })()`); await p.settle();

// ---- worktrees
t.check('seção Worktrees com a principal', /Worktrees[\s\S]*projeto[\s\S]*principal/i.test(await ev(`$('#side-list').innerText`)));
await click(`$('[data-act="add-worktree"]')`, { wait: 400 });
t.check('janela de nova worktree', /Nova worktree/.test(await ev(`$('.modal')?.innerText || ''`)));
const wtPath = join(W, 'projeto-feature-login');
await ev(`(() => { const s = $('.modal select'); s.value = '__new__'; s.dispatchEvent(new Event('change')); })()`);
t.check('pasta sugerida acompanha o branch escolhido', (await ev(`$$('.modal input[type=text]')[1].value`)).endsWith('/projeto-nova'));
await ev(`(() => { const s = $('.modal select'); s.value = 'feature/login'; s.dispatchEvent(new Event('change')); })()`);
t.check('…e muda ao trocar de branch', (await ev(`$$('.modal input[type=text]')[1].value`)).endsWith('/projeto-feature-login'));
await ev(`(() => { $$('.modal input[type=text]')[1].value = ${JSON.stringify(wtPath)}; $('.modal input[type=checkbox]').checked = false; })()`);
await click(`$$('.modal .btn').find(b => /Criar worktree/.test(b.textContent))`, { wait: 1500 }); await p.settle();
t.check('worktree criada no disco com o branch', existsSync(join(wtPath, 'login.txt')));
t.check('barra lateral mostra a nova worktree com o branch', /projeto-feature-login\s*feature\/login/.test(await ev(`$('#side-list').innerText`)));
await p.shot('worktrees');
await click(`$$('#side-list .wt-item').find(x => x.dataset.path.endsWith('projeto-feature-login'))`, { count: 2, wait: 1500 }); await p.settle();
t.check('duplo clique abre a worktree numa aba', (await ev('S.repo')).endsWith('projeto-feature-login') && (await ev('S.tabs.length')) === 2);
await ev(`activateTab(S.tabs[0].path)`); await sleep(800); await p.settle();
writeFileSync(join(wtPath, 'login.txt'), 'alteração não commitada\n');
const dropWorktree = async force => {
  await click(`$$('#side-list .wt-item').find(x => x.dataset.path.endsWith('projeto-feature-login'))`, { button: 'right', wait: 200 });
  await click(`$$('#menu-layer .menu-item').find(b => /Remover worktree/.test(b.textContent))`, { wait: 400 });
  if (force) await ev(`$('.modal input[type=checkbox]').checked = true`);
  await click(`$$('.modal .btn').find(b => b.textContent === 'Remover')`, { wait: 1500 }); await p.settle();
};
await dropWorktree(false);
t.check('com alterações, remover sem "forçar" falha e não fecha a aba', existsSync(wtPath) && (await ev('S.tabs.length')) === 2);
p.errors.splice(0, p.errors.length, ...p.errors.filter(e => !/use --force to delete/.test(e)));  // erro esperado acima
await dropWorktree(true);
t.check('remover apaga a pasta e fecha a aba dela', !existsSync(wtPath) && (await ev('S.tabs.length')) === 1);
t.check('branch continua no repositório', (await ev(`S.state.branches.some(b => b.name === 'feature/login')`)) === true);

// ---- menu do arquivo (como o do GitKraken)
const clearToasts = () => ev(`$$('#toasts .toast').forEach(x => x.remove())`);  // os avisos ficam por cima do menu
await clearToasts();
const original = readFileSync(join(REPO, 'a.txt'), 'utf8');
writeFileSync(join(REPO, 'a.txt'), original + 'preparado\n');
await ev(`(async () => { await rpost('stage-all'); await refresh(); selectCommit('WIP'); })()`); await sleep(700);
const stagedRow = `$$('#detail .frow').find(r => r.dataset.path === 'a.txt' && r.dataset.kind === 'staged')`;
await click(stagedRow, { button: 'right', wait: 250 });
const menuText = await ev(`$('#menu-layer').innerText`);
t.check('arquivo preparado (staged) tem "Descartar alterações" no menu', /Descartar alterações \(voltar ao último commit\)/.test(menuText), menuText);
t.check('menu tem histórico, editor externo, Finder, copiar, patch, editar e excluir',
  ['Histórico do arquivo', 'Abrir no editor externo', 'Abrir no programa padrão', 'Copiar caminho completo', 'Copiar patch', 'Salvar patch', 'Editar arquivo', 'Excluir arquivo'].every(x => menuText.includes(x)), menuText);
await p.shot('menu-arquivo');
await click(`$$('#menu-layer .menu-item').find(b => /Descartar alterações/.test(b.textContent))`, { wait: 400 });
await click(`$$('.modal .btn').find(b => b.textContent === 'Descartar')`, { wait: 1200 }); await p.settle();
t.check('descartar no stage volta o arquivo ao último commit', readFileSync(join(REPO, 'a.txt'), 'utf8') === original && (await ev('S.state.status.staged.length')) === 0);

// editar dentro do Polvo
await clearToasts();
writeFileSync(join(REPO, 'a.txt'), original + 'mudança\n');
await ev(`(async () => { await refresh(); selectCommit('WIP'); })()`); await sleep(700);
await click(`$$('#detail .frow').find(r => r.dataset.path === 'a.txt')`, { button: 'right', wait: 250 });
await click(`$$('#menu-layer .menu-item').find(b => b.textContent.trim() === 'Editar arquivo')`, { wait: 600 });
t.check('"Editar arquivo" abre o editor com o conteúdo', (await ev(`$('.modal .mg-ta')?.value`)) === original + 'mudança\n');
await ev(`(() => { const ta = $('.modal .mg-ta'); ta.focus(); ta.selectionStart = ta.selectionEnd = ta.value.length; })()`);
await p.type('editado no Polvo\n');
await p.key('s', 'KeyS', 4); await sleep(900);
t.check(`${'⌘'}S salva o arquivo`, readFileSync(join(REPO, 'a.txt'), 'utf8') === original + 'mudança\neditado no Polvo\n');
await ev(`modals[modals.length - 1].close(null)`); await sleep(300);

// excluir arquivo
await clearToasts();
await click(`$$('#detail .frow').find(r => r.dataset.path === 'a.txt')`, { button: 'right', wait: 250 });
await click(`$$('#menu-layer .menu-item').find(b => /Excluir arquivo/.test(b.textContent))`, { wait: 400 });
await click(`$$('.modal .btn').find(b => b.textContent === 'Excluir')`, { wait: 1200 }); await p.settle();
t.check('"Excluir arquivo" apaga do disco e aparece como exclusão', !existsSync(join(REPO, 'a.txt')) && (await ev(`S.state.status.unstaged.find(f => f.path === 'a.txt')?.status`)) === 'D');

t.finish(p);

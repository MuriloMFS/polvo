// Preferências: tema sóbrio padrão, tela de Preferências (sistema, perfil, repositório) e atalhos.
import { openPage, suite, sleep } from './lib.mjs';

const t = suite('preferencias');
const p = await openPage();
const { ev, click, key } = p;
const navItem = re => `$$('#prefs .pf-nav-item').find(b => ${re}.test(b.textContent))`;
const app = () => ev(`get('app-settings').then(r => r.settings)`);
const setRow = (label, value) => ev(`(() => { const r = $$('#prefs .pf-row-f').find(x => /${label}/.test(x.innerText)); const c = r.querySelector('select, input'); c.value = ${JSON.stringify(value)}; c.dispatchEvent(new Event('change')); })()`);

await p.go(); await ev('localStorage.clear()');
await p.open();
t.check('tema padrão é o Escuro sóbrio', (await ev('document.documentElement.dataset.theme')) === 'sober');
t.check('grafo com as cores sóbrias', (await ev('laneColor(0)')) === '#3a93b4');

await click(`$('#tab-prefs')`, { wait: 400 });
t.check('engrenagem abre as Preferências', (await ev(`!$('#prefs').hidden && $('#workspace').hidden`)) === true);
t.check('navegação: perfil atual, Geral, Aparência, Perfis, Contas e o repositório',
  /Perfil atual[\s\S]*Geral[\s\S]*Aparência[\s\S]*Perfis[\s\S]*Contas[\s\S]*Repo: site/.test(await ev(`$('#prefs .pf-nav').innerText`)));
await setRow('Commits no grafo', '5000'); await sleep(500);
t.check('Geral salva no sistema', (await app()).limit === 5000);
await setRow('Auto-fetch', '3'); await sleep(500);
t.check('auto-fetch salvo e ligado', (await app()).autoFetch === 3 && (await ev('!!autoFetchTimer')) === true);
await click(navItem('/Aparência/'));
t.check('Aparência mostra os 4 temas', (await ev(`$$('#prefs .th-card').length`)) === 4);
await p.shot('aparencia');
await click(`$$('#prefs .th-card').find(c => /Escuro vibrante/.test(c.innerText))`, { wait: 400 });
t.check('escolher um tema aplica na hora e salva', (await ev('document.documentElement.dataset.theme')) === 'vivid' && (await app()).theme === 'vivid');
await p.send('Page.reload'); await sleep(2000); await p.settle();
t.check('o tema continua depois de recarregar', (await ev('document.documentElement.dataset.theme')) === 'vivid');
await key(',', 'Comma', 4); await sleep(300);
t.check('⌘, abre as Preferências', (await ev(`!$('#prefs').hidden`)) === true);
await click(navItem('/Aparência/'));
await click(`$$('#prefs .th-card').find(c => /Escuro sóbrio/.test(c.innerText))`, { wait: 300 });
await click(navItem('/Perfis/'));
t.check('Perfis lista o perfil atual', /Padrão[\s\S]*atual/.test(await ev(`$('#prefs .pf-body').innerText`)));
await click(navItem('/Repo: site/'), { wait: 500 });
await ev(`(() => { const i = $$('#prefs .pf-body input[type=text]'); i[0].value = 'Só Aqui'; i[1].value = 'so@aqui.test'; })()`);
await click(`$$('#prefs .btn').find(b => b.textContent === 'Salvar')`, { wait: 800 }); await p.settle();
t.check('repositório: nome/e-mail só dele', (await ev(`S.state.identity.email + '|' + S.state.identity.source`)) === 'so@aqui.test|repo');
await click(`$$('#prefs .btn').find(b => b.textContent === 'Usar o do perfil')`, { wait: 800 }); await p.settle();
t.check('repositório: "Usar o do perfil" apaga a identidade local', (await ev('S.state.identity.source')) !== 'repo');
await key('Escape', 'Escape');
t.check('Esc sai das Preferências', (await ev(`$('#prefs').hidden && !$('#workspace').hidden`)) === true);

t.finish(p);

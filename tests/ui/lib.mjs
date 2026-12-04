// Ferramentas comuns dos testes de interface: fala com o Chrome sem janela pelo protocolo de
// depuração (CDP) e simula cliques e teclado de verdade. Usado pelos arquivos tests/ui/*.test.mjs.
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';

const env = process.env;
export const URL_BASE = env.POLVO_URL;          // http://127.0.0.1:PORTA/
export const REPO = env.POLVO_REPO;             // repositório preparado pelo run.py para esta suíte
export const OUT = env.POLVO_OUT;               // pasta para os prints
export const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function openPage() {
  const page = await (await fetch(`http://127.0.0.1:${env.CDP_PORT}/json/new?about:blank`, { method: 'PUT' })).json();
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0;
  const pend = {}, errors = [];
  ws.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.id && pend[d.id]) { pend[d.id](d.result || d); delete pend[d.id]; }
    if (d.method === 'Runtime.exceptionThrown') errors.push('[exceção] ' + (d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text));
    if (d.method === 'Runtime.consoleAPICalled' && d.params.type === 'error') errors.push('[console.error] ' + d.params.args.map(a => a.value ?? a.description).join(' '));
  };
  await new Promise((ok, fail) => { ws.onopen = ok; ws.onerror = fail; });
  const send = (method, params = {}) => new Promise(r => { const i = ++id; pend[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
  await send('Runtime.enable'); await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1500, height: 900, deviceScaleFactor: 1, mobile: false });

  const p = {
    send, errors,
    // Avalia uma expressão na página. Nunca passe algo que espera um diálogo fechar (ele trava a aba).
    async ev(expr) {
      const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) return 'EXC: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result?.value;
    },
    async go(hash = '') {
      await send('Page.navigate', { url: 'about:blank' }); await sleep(200);
      await send('Page.navigate', { url: URL_BASE + hash }); await sleep(2000);
      await p.settle();
    },
    async open(repo = REPO) { await p.go('#open=' + encodeURIComponent(repo)); },
    // Espera o Polvo terminar o que estiver fazendo (ações, atualização, PRs).
    settle() {
      return p.ev(`(async () => { for (let i = 0; i < 80; i++) { await new Promise(r => setTimeout(r, 100));
        if (typeof busyN === 'undefined' || (!busyN && !refreshing && !S.prsLoading)) return true; } return false; })()`);
    },
    async point(sel) {
      return p.ev(`(() => { const e = ${sel}; if (!e) return null; e.scrollIntoView({ block: 'nearest' });
        const r = e.getBoundingClientRect(); return { x: r.x + Math.min(r.width / 2, 40), y: r.y + r.height / 2 }; })()`);
    },
    // Clique de verdade (mouse). mods: 4 = ⌘/Ctrl, 8 = Shift. count 2 = duplo clique.
    async click(sel, { count = 1, button = 'left', mods = 0, wait = 300 } = {}) {
      const pt = await p.point(sel);
      if (!pt || typeof pt === 'string') return false;
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pt.x, y: pt.y, modifiers: mods });
      for (let c = 1; c <= count; c++) {
        await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pt.x, y: pt.y, button, buttons: button === 'left' ? 1 : 2, clickCount: c, modifiers: mods });
        await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pt.x, y: pt.y, button, buttons: 0, clickCount: c, modifiers: mods });
        if (count > 1) await sleep(60);
      }
      await sleep(wait);
      return true;
    },
    async key(key, code, mods = 0) {
      const vk = { Escape: 27, Enter: 13, ArrowDown: 40, ArrowUp: 38, Tab: 9 }[key] || key.toUpperCase().charCodeAt(0);
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code, modifiers: mods, windowsVirtualKeyCode: vk });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, modifiers: mods });
      await sleep(250);
    },
    async type(text) { await send('Input.insertText', { text }); await sleep(250); },
    async shot(name) {
      if (!OUT) return;
      const r = await send('Page.captureScreenshot', { format: 'png' });
      writeFileSync(join(OUT, name + '.png'), Buffer.from(r.data, 'base64'));
    },
    close() { try { ws.close(); } catch { /* já fechado */ } },
  };
  return p;
}

// Placar da suíte. check(rótulo, condição, detalhe): a condição precisa ser exatamente true.
export function suite(name) {
  const results = [];
  return {
    check(label, cond, info = '') { results.push([cond === true, label, cond === true ? '' : (info || (typeof cond === 'string' ? cond : JSON.stringify(cond)))]); },
    finish(page) {
      if (page) this.check('nenhum erro de JavaScript na página', page.errors.length === 0, page.errors.join('\n'));
      const ok = results.filter(r => r[0]).length;
      console.log(`\n== ${name}`);
      for (const [pass, label, info] of results) console.log((pass ? '  ok     ' : '  FALHOU ') + label + (pass || !info ? '' : `\n           -> ${String(info).slice(0, 400)}`));
      console.log(`  ${ok}/${results.length} verificações passaram`);
      page?.close();
      process.exit(ok === results.length ? 0 : 1);
    },
  };
}

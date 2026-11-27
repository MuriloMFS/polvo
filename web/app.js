'use strict';

const TOKEN = document.querySelector('meta[name="polvo-token"]').content;
const ROW_H = 30, LANE_W = 18, NODE_R = 9, GPAD = 10, MAX_GRAPH_W = 420;
const LANE_COLORS = ['#15a0bf', '#1f6ff2', '#8e3fd6', '#c517b6', '#e0306f', '#d93b2b', '#f26b2e', '#e8b92e', '#7bc638', '#2ec99a'];
const laneColor = i => LANE_COLORS[((i % LANE_COLORS.length) + LANE_COLORS.length) % LANE_COLORS.length];

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const b = s => `<b>${esc(s)}</b>`;
const short = s => (/^[0-9a-f]{40,64}$/.test(s) ? s.slice(0, 7) : s);
const IS_MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
const MOD = IS_MAC ? '⌘' : 'Ctrl';
const baseName = p => String(p).replace(/[\\/]+$/, '').split(/[\\/]/).pop() || p;
const tildePath = p => String(p).replace(/^(\/home\/[^/]+|\/Users\/[^/]+|[A-Za-z]:\\Users\\[^\\]+)/, '~');

const store = {
  get(k, d) { try { const v = localStorage.getItem('polvo.' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('polvo.' + k, JSON.stringify(v)); } catch {} },
};
const settings = Object.assign({ order: 'date', limit: 1000, pullMode: 'ff', diffView: 'unified', diffCtx: 3, theme: 'dark', fileView: 'path', fileSort: 'path' }, store.get('settings', {}));
const saveSettings = () => store.set('settings', settings);

const ICONS = {
  pull: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
  push: '<path d="M12 21V9"/><path d="m7 14 5-5 5 5"/><path d="M5 3h14"/>',
  fetch: '<path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 21v-5h5"/><path d="M3 12a9 9 0 0 1 15.5-6.2L21 8"/><path d="M21 3v5h-5"/>',
  branch: '<line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>',
  merge: '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M6 21V9a9 9 0 0 0 9 9"/>',
  rebase: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="18" r="3"/><path d="M6 9v6"/><path d="M18 15V9a3 3 0 0 0-3-3h-4"/><path d="m13 3-2.5 3 2.5 3"/>',
  stash: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>',
  pop: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h2"/><path d="M20 8v11a2 2 0 0 1-2 2h-2"/><path d="m9 15 3-3 3 3"/><path d="M12 12v9"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
  terminal: '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  'folder-plus': '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M12 10v6M9 13h6"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  tree: '<rect x="3" y="3" width="7" height="5" rx="1"/><rect x="13" y="10" width="8" height="4" rx="1"/><rect x="13" y="17" width="8" height="4" rx="1"/><path d="M6.5 8v11H13M6.5 12H13"/>',
  sort: '<path d="M7 4v16"/><path d="m4 17 3 3 3-3"/><path d="M14 5h6l-6 6h6"/><path d="M14 20l3-7 3 7M15 18h4"/>',
  pencil: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
  'arrow-right': '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
  'caret-down': '<path d="m6 9 6 6 6-6"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  minus: '<path d="M5 12h14"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.7-9h1.8a4.5 4.5 0 1 1 0 9Z"/>',
  laptop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M2 20h20"/>',
  tag: '<path d="M12 2H2v10l9.3 9.3a1 1 0 0 0 1.4 0l8.6-8.6a1 1 0 0 0 0-1.4Z"/><circle cx="7" cy="7" r="1.5"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  'chevron-down': '<path d="m6 9 6 6 6-6"/>',
  'chevron-up': '<path d="m18 15-6-6-6 6"/>',
  'chevron-right': '<path d="m9 18 6-6-6-6"/>',
  'arrow-up': '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  alert: '<path d="M12 9v4"/><path d="M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  'git-commit': '<circle cx="12" cy="12" r="3"/><line x1="3" y1="12" x2="9" y2="12"/><line x1="15" y1="12" x2="21" y2="12"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
  reset: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
  cherry: '<circle cx="7" cy="17" r="4"/><circle cx="17" cy="15" r="4"/><path d="M7 13c0-5 3-9 9-10"/><path d="M17 11c-.5-3-1-5.5-1-8"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  repo: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V2H6.5A2.5 2.5 0 0 0 4 4.5z"/><path d="M6.5 17A2.5 2.5 0 0 0 4 19.5 2.5 2.5 0 0 0 6.5 22H20v-5"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15 15 0 0 1 0 20 15 15 0 0 1 0-20"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
  external: '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  redo: '<path d="m15 14 5-5-5-5"/><path d="M20 9H9a5 5 0 0 0 0 10h3"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  'eye-off': '<path d="M9.9 4.2A10 10 0 0 1 12 4c6.5 0 10 8 10 8a17 17 0 0 1-2.2 3.2"/><path d="M6.6 6.6A17 17 0 0 0 2 12s3.5 8 10 8a9.7 9.7 0 0 0 5.4-1.6"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/><path d="m2 2 20 20"/>',
  solo: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/>',
  blame: '<path d="M4 6h10M4 12h10M4 18h10"/><circle cx="19" cy="6" r="1.5"/><circle cx="19" cy="12" r="1.5"/><circle cx="19" cy="18" r="1.5"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>',
  grip: '<circle cx="9" cy="6" r="1"/><circle cx="15" cy="6" r="1"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="9" cy="18" r="1"/><circle cx="15" cy="18" r="1"/>',
  squash: '<path d="m7 4 5 5 5-5"/><path d="m7 20 5-5 5 5"/><path d="M4 12h16"/>',
};
function icon(name, size = 16, cls = '') {
  return `<svg class="ic ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs) for (const k in attrs) {
    const v = attrs[k];
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'html') el.innerHTML = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'value') el.value = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) el.append(c instanceof Node ? c : String(c));
  return el;
}

const rtf = new Intl.RelativeTimeFormat('pt-BR', { numeric: 'auto' });
function relTime(ts) {
  const d = ts - Date.now() / 1000, a = Math.abs(d);
  if (a < 45) return 'agora';
  if (a < 3600) return rtf.format(Math.round(d / 60), 'minute');
  if (a < 86400) return rtf.format(Math.round(d / 3600), 'hour');
  if (a < 86400 * 30) return rtf.format(Math.round(d / 86400), 'day');
  if (a < 86400 * 365) return rtf.format(Math.round(d / (86400 * 30.4)), 'month');
  return rtf.format(Math.round(d / (86400 * 365)), 'year');
}
const dtf = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const fmtDate = ts => dtf.format(new Date(ts * 1000)).replace(',', '');

function initials(name) {
  const p = String(name || '?').replace(/[<>()[\]"']/g, '').trim().split(/\s+/).filter(Boolean);
  if (!p.length) return '?';
  return ((p[0][0] || '') + (p.length > 1 ? p[p.length - 1][0] : (p[0][1] || ''))).toUpperCase();
}
function hashColor(s) { let x = 0; for (const ch of String(s || '')) x = (x * 31 + ch.charCodeAt(0)) | 0; return LANE_COLORS[Math.abs(x) % LANE_COLORS.length]; }
const avatar = (name, email, cls = '') => h('span', { class: 'avatar ' + cls, style: { background: hashColor(email || name) }, title: name }, initials(name));
const natural = (a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });

async function copy(text, label = 'Copiado para a área de transferência') {
  try { await navigator.clipboard.writeText(text); } catch {
    const ta = h('textarea', { style: { position: 'fixed', opacity: 0 } }); ta.value = text;
    document.body.append(ta); ta.select(); document.execCommand('copy'); ta.remove();
  }
  toast(label, 'ok', '', 1600);
}

class ApiError extends Error { constructor(message, detail, cmd) { super(message); this.detail = detail || ''; this.cmd = cmd || ''; } }
async function api(method, name, params = {}) {
  let url = '/api/' + name;
  const opts = { method, headers: { 'X-Polvo-Token': TOKEN } };
  if (method === 'GET') {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) if (v != null && v !== '') q.set(k, v);
    const s = q.toString(); if (s) url += '?' + s;
  } else { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(params); }
  let r;
  try { r = await fetch(url, opts); } catch { throw new ApiError('Sem conexão com o servidor do Polvo. Ele ainda está rodando?'); }
  let j = null; try { j = await r.json(); } catch {}
  if (!r.ok || !j || j.error) throw new ApiError(j?.error || `Erro HTTP ${r.status}`, j?.detail, j?.cmd);
  return j;
}
const get = (n, p) => api('GET', n, p);
const post = (n, p) => api('POST', n, p);
const rget = (n, p = {}) => get(n, { repo: S.repo, ...p });
const rpost = (n, p = {}) => post(n, { repo: S.repo, ...p });

const S = {
  tabs: store.get('tabs', []), repo: null, state: null, log: null,
  commits: [], rows: [], index: new Map(), refs: new Map(), maxCols: 1, hasWip: false, wipCount: 0,
  selected: null, detailCache: new Map(), diff: null, limit: settings.limit,
  search: { q: '', hits: [], set: null, cur: -1 },
  collapsed: store.get('collapsed', {}), sideFilter: '', drafts: {}, amend: false, opPrefilled: null,
  vFirst: -1, vLast: -1, refsW: store.get('refsW', 190), colW: store.get('colW', {}), drag: null,
};

function toast(msg, type = 'info', detail = '', ms, actions = []) {
  const el = h('div', { class: `toast ${type}` },
    h('div', { class: 'toast-icon', html: icon(type === 'ok' ? 'check' : type === 'info' ? 'info' : 'alert', 16) }),
    h('div', { class: 'toast-body' }, h('div', { class: 'toast-msg' }, msg),
      detail && detail.trim() && detail.trim() !== String(msg).trim() ? h('pre', { class: 'toast-detail' }, detail.trim()) : null,
      actions.length ? h('div', { class: 'toast-actions' }, actions.map(a => h('button', { class: 'btn xs ' + (a.cls || ''), onclick: () => { el.remove(); a.fn(); } }, a.label))) : null),
    h('button', { class: 'toast-x', html: icon('x', 14), onclick: () => el.remove() }));
  $('#toasts').append(el);
  while ($('#toasts').children.length > 5) $('#toasts').firstChild.remove();
  const dur = ms ?? (type === 'err' ? 14000 : type === 'warn' ? 7000 : 3500);
  let timer = setTimeout(() => el.remove(), dur);
  el.addEventListener('mouseenter', () => clearTimeout(timer));
  el.addEventListener('mouseleave', () => { timer = setTimeout(() => el.remove(), 2500); });
}
function toastError(e) {
  console.error(e);
  const d = e.detail || '', actions = [];
  if (/Please tell me who you are|empty ident name/i.test(d)) actions.push({ label: 'Configurar nome e e-mail', cls: 'primary', fn: settingsDialog });
  if (/\[rejected\]|fetch first|non-fast-forward/i.test(d) && /push/i.test(e.cmd)) actions.push({ label: 'Fazer pull agora', cls: 'primary', fn: () => doPull() });
  if (/no tracking information|has no upstream/i.test(d)) actions.push({ label: 'Publicar branch (push)', cls: 'primary', fn: () => doPush() });
  if (/could not read Username|terminal prompts disabled|Authentication failed|HTTP Basic: Access denied|Invalid username or password/i.test(d)) {
    const host = authHost(d);
    actions.push({ label: host ? `Conectar conta de ${host}` : 'Conectar conta', cls: 'primary', fn: () => addAccountDialog({ host }) });
  }
  if (/Permission denied \(publickey/i.test(d) && S.state) {
    const r = S.state.remotes.find(x => x.ssh && x.account) || null, any = S.state.remotes.find(x => x.ssh);
    if (r) actions.push({ label: `Usar HTTPS com @${r.account.username}`, cls: 'primary', fn: () => remoteToHttps(r.name) });
    else if (any?.host) actions.push({ label: `Conectar conta de ${any.host}`, cls: 'primary', fn: () => addAccountDialog({ host: any.host }) });
  }
  toast(e.message || String(e), 'err', d, undefined, actions);
}

function menuButton(it, active) {
  const btn = h('button', { class: 'menu-item' + (it.danger ? ' danger' : '') + (active ? ' kbd' : ''), disabled: !!it.disabled },
    it.icon ? h('span', { html: icon(it.icon, 14) }) : h('span', { class: 'ic-space' }),
    h('span', { class: 'menu-label' }, it.label), it.hint ? h('span', { class: 'menu-hint' }, it.hint) : null);
  btn.addEventListener('click', () => { closeMenu(); it.action?.(); });
  return btn;
}
function placeMenu(m, x, y) {
  $('#menu-layer').append(m);
  const r = m.getBoundingClientRect();
  m.style.left = Math.max(6, Math.min(x, innerWidth - r.width - 8)) + 'px';
  m.style.top = Math.max(6, Math.min(y, innerHeight - r.height - 8)) + 'px';
}
function showMenu(x, y, items) {
  closeMenu();
  const m = h('div', { class: 'menu', role: 'menu' });
  let lastSep = true;
  for (const it of items) {
    if (!it) continue;
    if (it === '-') { if (!lastSep) m.append(h('div', { class: 'menu-sep' })); lastSep = true; continue; }
    lastSep = false;
    if (it.header) { m.append(h('div', { class: 'menu-header', title: it.header }, it.header)); continue; }
    m.append(menuButton(it));
  }
  if (m.lastChild?.classList.contains('menu-sep')) m.lastChild.remove();
  placeMenu(m, x, y);
}
function closeMenu() { $('#menu-layer').innerHTML = ''; }
document.addEventListener('mousedown', e => { if (!e.target.closest('.menu')) closeMenu(); });
window.addEventListener('blur', closeMenu);

const modals = [];
function openModal({ title, content, buttons = [], width }) {
  let resolve; const done = new Promise(r => (resolve = r));
  const box = h('div', { class: 'modal', role: 'dialog', style: width ? { width: width + 'px' } : null });
  const back = h('div', { class: 'modal-back' }, box);
  const close = v => { if (!back.isConnected) return; back.remove(); modals.splice(modals.indexOf(handle), 1); resolve(v); };
  const foot = h('div', { class: 'modal-foot' });
  for (const bt of buttons) foot.append(h('button', { class: 'btn ' + (bt.cls || ''), type: 'button', onclick: () => (bt.onClick ? bt.onClick(close) : close(bt.value)) }, bt.label));
  box.append(h('div', { class: 'modal-head' }, h('div', { class: 'modal-title' }, title), h('button', { class: 'icon-btn', html: icon('x'), onclick: () => close(null) })),
    h('div', { class: 'modal-body' }, content));
  if (buttons.length) box.append(foot);
  back.addEventListener('mousedown', e => { if (e.target === back) close(null); });
  $('#modal-layer').append(back);
  const handle = { close, done, box, foot };
  modals.push(handle);
  return handle;
}

function fieldWithBrowse(input) {
  return h('div', { class: 'field-row' }, input, h('button', { class: 'btn', type: 'button', html: icon('folder', 14), title: 'Escolher pasta',
    onclick: async () => { const p = await browseDialog({ title: 'Escolher pasta', okText: 'Selecionar', start: input.value, pickRepo: false }); if (p) input.value = p; } }));
}

function promptDialog({ title, message, fields = [], okText = 'OK', danger = false, width }) {
  const form = h('form', { class: 'form', onsubmit: e => { e.preventDefault(); submit(); } });
  if (message) form.append(h('p', { class: 'form-msg', html: message }));
  const inputs = {};
  for (const f of fields) {
    let input;
    if (f.type === 'checkbox') {
      input = h('input', { type: 'checkbox' }); input.checked = !!f.value;
      form.append(h('label', { class: 'check' }, input, f.label));
    } else {
      if (f.type === 'select') {
        input = h('select', null, (f.options || []).map(o => h('option', { value: o.value ?? o }, o.label ?? o)));
        input.value = f.value ?? '';
      } else if (f.type === 'textarea') {
        input = h('textarea', { rows: f.rows || 4, placeholder: f.placeholder || '' }); input.value = f.value ?? '';
      } else {
        input = h('input', { type: 'text', placeholder: f.placeholder || '', spellcheck: 'false', autocomplete: 'off' }); input.value = f.value ?? '';
      }
      form.append(h('label', { class: 'field' }, h('span', { class: 'field-label' }, f.label), f.browse ? fieldWithBrowse(input) : input,
        f.hint ? h('small', { class: 'field-hint' }, f.hint) : null));
    }
    inputs[f.name] = input;
  }
  const err = h('div', { class: 'form-err' });
  form.append(err);
  form.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.tagName === 'INPUT') { e.preventDefault(); submit(); } });
  const m = openModal({ title, content: form, width, buttons: [{ label: 'Cancelar', value: null, cls: 'ghost' }, { label: okText, cls: danger ? 'danger' : 'primary', onClick: () => submit() }] });
  function submit() {
    const vals = {};
    for (const f of fields) {
      const i = inputs[f.name];
      vals[f.name] = f.type === 'checkbox' ? i.checked : f.type === 'textarea' ? i.value : i.value.trim();
    }
    for (const f of fields) {
      if (f.required && !vals[f.name]) { err.textContent = `Preencha o campo “${f.label}”.`; inputs[f.name].focus(); return; }
      const msg = f.validate?.(vals[f.name], vals);
      if (msg) { err.textContent = msg; inputs[f.name].focus(); return; }
    }
    m.close(vals);
  }
  setTimeout(() => { const first = form.querySelector('input:not([type=checkbox]), textarea, select'); first?.focus(); first?.select?.(); }, 30);
  return m.done;
}

function confirmDialog({ title, message, okText = 'Confirmar', danger = false }) {
  const m = openModal({ title, content: h('div', { class: 'confirm-msg', html: message }),
    buttons: [{ label: 'Cancelar', value: false, cls: 'ghost' }, { label: okText, value: true, cls: danger ? 'danger' : 'primary' }] });
  setTimeout(() => m.foot.lastChild?.focus(), 30);
  return m.done.then(v => !!v);
}

let busyN = 0;
function setBusy(label) {
  if (label) { busyN++; $('#sb-busy-label').textContent = label; $('#sb-busy').hidden = false; }
  else { busyN = Math.max(0, busyN - 1); if (!busyN) $('#sb-busy').hidden = true; }
}

async function act(label, fn, { success, onError, btn } = {}) {
  setBusy(label); btn?.classList.add('working');
  let ok = false, res;
  try {
    res = await fn(); ok = true;
    const msg = typeof success === 'function' ? success(res) : success;
    if (msg) toast(msg, 'ok');
    if (res?.warning) toast(res.warning, 'warn');
  } catch (e) {
    if (!(onError && await onError(e))) toastError(e);
  } finally { setBusy(null); btn?.classList.remove('working'); }
  await refresh({ forceDiff: true });
  refreshActivity();
  return ok ? (res || true) : null;
}

function saveTabs() { store.set('tabs', S.tabs); store.set('active', S.repo); }
function renderTabs() {
  const el = $('#tabs'); el.innerHTML = '';
  for (const t of S.tabs) {
    const tab = h('div', { class: 'tab' + (t.path === S.repo ? ' active' : ''), title: t.path, onclick: () => activateTab(t.path) },
      h('span', { html: icon('repo', 14) }), h('span', { class: 'tab-name' }, t.name),
      h('button', { class: 'tab-x', title: 'Fechar aba', html: icon('x', 12), onclick: e => { e.stopPropagation(); closeTab(t.path); } }));
    tab.addEventListener('auxclick', e => { if (e.button === 1) closeTab(t.path); });
    el.append(tab);
  }
  if (!S.repo) el.append(h('div', { class: 'tab active' }, h('span', { html: icon('home', 14) }), h('span', { class: 'tab-name' }, 'Início')));
}

function resetRepoState() {
  Object.assign(S, { state: null, log: null, commits: [], rows: [], index: new Map(), refs: new Map(), hasWip: false, wipCount: 0,
    selected: null, detailCache: new Map(), search: { q: '', hits: [], set: null, cur: -1 }, amend: false, opPrefilled: null, vFirst: -1 });
  if (S.diff) closeDiff(true);
  $('#search').value = ''; $('#search-count').textContent = '';
  $('#detail').innerHTML = ''; $('#side-list').innerHTML = ''; $('#rows').innerHTML = '';
}

function showWorkspace(on) {
  $('#workspace').hidden = !on; $('#toolbar').hidden = !on; $('#welcome').hidden = on;
  if (!on) { $('#opbanner').hidden = true; $('#sb-path').textContent = ''; document.title = 'Polvo'; }
}

async function openRepo(path) {
  try {
    const r = await post('open', { path });
    if (!S.tabs.some(t => t.path === r.path)) S.tabs.push({ path: r.path, name: r.name });
    await activateTab(r.path, true);
  } catch (e) { toastError(e); }
}

async function activateTab(path, force) {
  if (S.repo === path && S.state && !force) return;
  S.repo = path; resetRepoState(); saveTabs(); renderTabs(); showWorkspace(true);
  $('#sb-path').textContent = path;
  try { await loadRepo(); }
  catch (e) {
    toastError(e);
    if (!S.state) { S.tabs = S.tabs.filter(t => t.path !== path); showWelcome(); }
  }
}

function closeTab(path) {
  const i = S.tabs.findIndex(t => t.path === path); if (i < 0) return;
  S.tabs.splice(i, 1);
  if (S.repo === path) { const next = S.tabs[i] || S.tabs[i - 1]; if (next) activateTab(next.path); else showWelcome(); }
  saveTabs(); renderTabs();
}

function showWelcome() { S.repo = null; resetRepoState(); saveTabs(); renderTabs(); showWorkspace(false); renderWelcome(); }

async function renderWelcome() {
  const w = $('#welcome');
  const actions = [
    ['folder', 'Abrir repositório', 'Uma pasta que já tem Git', openRepoDialog],
    ['download', 'Clonar', 'De GitHub, GitLab, etc.', cloneDialog],
    ['folder-plus', 'Iniciar novo', 'Criar um repositório vazio', initDialog],
    ['user', 'Contas', 'GitHub e GitLab', accountsDialog],
  ];
  const list = h('div', { class: 'recent-list' }, h('div', { class: 'recent-item muted' }, 'Carregando…'));
  w.innerHTML = '';
  w.append(h('div', { class: 'welcome-card' },
    h('div', { class: 'welcome-hero' }, h('img', { src: '/icon.svg', alt: '' }),
      h('div', null, h('h1', null, 'Polvo'), h('p', null, 'Cliente Git visual, local e sem conta — inspirado no GitKraken.'))),
    h('div', { class: 'welcome-actions' }, actions.map(([ic, t, s, fn]) => h('button', { class: 'big-btn', onclick: fn, html: `${icon(ic, 22)}<b>${t}</b><small>${s}</small>` }))),
    h('h3', null, 'Recentes'), list,
    h('div', { class: 'welcome-tips', html:
      `Dicas: <kbd>${MOD}</kbd>+<kbd>O</kbd> abre um repositório · <kbd>${MOD}</kbd>+<kbd>F</kbd> busca commits · ` +
      '<kbd>↑</kbd>/<kbd>↓</kbd> navegam no grafo · clique com o botão direito em commits, branches e arquivos para ver ações · ' +
      'arraste um branch sobre outro para fazer merge ou rebase.' })));
  try {
    const r = await get('recent');
    list.innerHTML = '';
    if (!r.recent.length) list.append(h('div', { class: 'recent-item muted' }, 'Nenhum repositório aberto ainda.'));
    for (const it of r.recent) {
      list.append(h('div', { class: 'recent-item' + (it.exists ? '' : ' missing'), title: it.path, onclick: () => openRepo(it.path) },
        h('span', { html: icon('repo', 18) }),
        h('div', { class: 'ri-text' }, h('div', { class: 'ri-name' }, it.name), h('div', { class: 'ri-path' }, it.path + (it.exists ? '' : ' (não encontrado)'))),
        h('button', { class: 'icon-btn sm', title: 'Remover da lista', html: icon('x', 13), onclick: async e => { e.stopPropagation(); await post('recent-remove', { path: it.path }); renderWelcome(); } })));
    }
  } catch (e) { list.innerHTML = ''; list.append(h('div', { class: 'recent-item muted' }, e.message)); }
}

function browseDialog({ title = 'Abrir repositório', okText = 'Abrir', start, pickRepo = true } = {}) {
  const pathInput = h('input', { type: 'text', spellcheck: 'false', autocomplete: 'off' });
  const list = h('div', { class: 'browse-list' });
  const hidden = h('input', { type: 'checkbox' });
  const info = h('span', { class: 'muted' });
  const roots = h('select', { title: 'Unidade / volume', hidden: true, onchange: e => go(e.target.value) });
  let cur = null, selected = null, selectedIsRepo = false;
  const m = openModal({ title, width: 620, content: h('div', null,
    h('div', { class: 'browse-bar' },
      h('button', { class: 'btn', type: 'button', title: 'Pasta pessoal', html: icon('home', 14), onclick: () => go('~') }),
      h('button', { class: 'btn', type: 'button', title: 'Subir um nível', html: icon('arrow-up', 14), onclick: () => cur?.parent && go(cur.parent) }),
      roots, pathInput),
    list,
    h('div', { class: 'browse-foot' }, h('label', { class: 'check' }, hidden, 'Mostrar pastas ocultas'), h('span', { class: 'spacer' }), info)),
  buttons: [{ label: 'Cancelar', value: null, cls: 'ghost' }, { label: okText, cls: 'primary', onClick: close => {
    if (pickRepo && selected && !selectedIsRepo) return go(selected);
    if (pickRepo && !selected && !cur?.isRepo) return;
    close(selected || cur?.path || null);
  } }] });
  const okBtn = m.foot.lastChild;
  hidden.addEventListener('change', () => go(cur?.path));
  pathInput.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); go(pathInput.value); } });
  async function go(p) {
    try {
      const r = await get('browse', { path: p || '~', hidden: hidden.checked ? 1 : 0 });
      cur = r; selected = null; selectedIsRepo = false; pathInput.value = r.path; store.set('lastBrowse', r.path);
      if (r.roots?.length > 1) {
        roots.hidden = false; roots.innerHTML = '';
        for (const x of r.roots) roots.append(h('option', { value: x }, x));
        roots.value = r.roots.filter(x => r.path.toLowerCase().startsWith(x.toLowerCase())).sort((a, c) => c.length - a.length)[0] || r.roots[0];
      }
      list.innerHTML = '';
      for (const d of r.dirs) {
        const it = h('div', { class: 'browse-item' + (d.isRepo ? ' repo' : ''), title: d.path },
          h('span', { html: icon(d.isRepo ? 'repo' : 'folder', 15) }), h('span', null, d.name), d.isRepo ? h('span', { class: 'tag-mini' }, 'git') : null);
        it.addEventListener('click', () => { $$('.browse-item.sel', list).forEach(x => x.classList.remove('sel')); it.classList.add('sel'); selected = d.path; selectedIsRepo = d.isRepo; label(); });
        it.addEventListener('dblclick', () => { if (pickRepo && d.isRepo) m.close(d.path); else go(d.path); });
        list.append(it);
      }
      if (!r.dirs.length) list.append(h('div', { class: 'browse-item muted' }, 'Nenhuma subpasta aqui.'));
      label();
    } catch (e) { toastError(e); }
  }
  function label() {
    const target = selected ? baseName(selected) : cur?.name;
    okBtn.disabled = false;
    if (pickRepo && selected && !selectedIsRepo) okBtn.textContent = `Entrar na pasta “${target}”`;
    else if (pickRepo && !selected && !cur?.isRepo) { okBtn.textContent = 'Escolha um repositório'; okBtn.disabled = true; }
    else okBtn.textContent = `${okText}${target ? ` “${target}”` : ''}`;
    info.textContent = !pickRepo ? '' : cur?.isRepo && !selected ? 'Esta pasta é um repositório Git'
      : 'Só pastas com o selo git podem ser abertas. Dê dois cliques numa pasta para entrar nela.';
  }
  go(start || store.get('lastBrowse', '~'));
  return m.done;
}

async function openRepoDialog() { const p = await browseDialog(); if (p) openRepo(p); }

async function cloneDialog() {
  const home = (await get('recent').catch(() => ({}))).home || '~';
  const accs = await loadAccounts();
  let pick = {};
  if (accs.length) {
    const r = await repoPicker(accs);
    if (r === null) return;
    if (r) pick = r;
  }
  const v = await promptDialog({ title: 'Clonar repositório', width: 540, okText: 'Clonar', fields: [
    { name: 'url', label: 'URL do repositório', value: pick.url || '', placeholder: 'https://github.com/usuario/projeto.git  ou  git@github.com:usuario/projeto.git', required: true },
    { name: 'parent', label: 'Salvar dentro da pasta', value: store.get('cloneParent', home), browse: true, required: true },
    { name: 'name', label: 'Nome da pasta (opcional)', value: pick.name || '', placeholder: 'derivado da URL' }] });
  if (!v) return;
  store.set('cloneParent', v.parent);
  if (pick.account && v.url === pick.url) v.account = pick.account;
  const m = openModal({ title: 'Clonando…', content: h('div', { style: { display: 'flex', gap: '14px', alignItems: 'center' } },
    h('span', { class: 'spinner lg' }), h('div', null, h('div', { style: { wordBreak: 'break-all' } }, v.url), h('div', { class: 'muted sm' }, 'Pode demorar em repositórios grandes.'))) });
  try { const r = await post('clone', v); m.close(); toast(`Clonado em ${r.path}`, 'ok'); await openRepo(r.path); }
  catch (e) { m.close(); toastError(e); }
}

// ---------------------------------------------------------------- contas (GitHub / GitLab)

const PROVIDER_LABEL = { github: 'GitHub', gitlab: 'GitLab' };
const ACC_KINDS = [
  { value: 'github', provider: 'github', host: 'github.com', label: 'GitHub (github.com)' },
  { value: 'gitlab', provider: 'gitlab', host: 'gitlab.com', label: 'GitLab (gitlab.com)' },
  { value: 'gitlab-self', provider: 'gitlab', host: '', label: 'GitLab da empresa / próprio servidor' },
  { value: 'github-ent', provider: 'github', host: '', label: 'GitHub Enterprise Server' },
];
S.accounts = [];
const accLabel = a => (a.host === 'github.com' || a.host === 'gitlab.com' ? PROVIDER_LABEL[a.provider] : `${PROVIDER_LABEL[a.provider]} · ${a.host}`);
async function loadAccounts() {
  try { S.accounts = (await get('accounts')).accounts; } catch (e) { toastError(e); }
  return S.accounts;
}
const openUrl = url => post('open-url', { url }).catch(toastError);
function avatarEl(a) {
  return a.avatar ? h('img', { class: 'acc-av', src: a.avatar, alt: '' })
    : h('span', { class: 'acc-av acc-initial' }, (a.name || a.username || '?').trim()[0].toUpperCase());
}
function tokenUrl(provider, host) {
  if (provider === 'github') return `https://${host}/settings/tokens/new?scopes=repo,read:user,user:email&description=Polvo`;
  return `https://${host}/-/user_settings/personal_access_tokens?name=Polvo&scopes=read_api,write_repository`;
}
function authHost(detail) {
  const m = /(?:for|para) '?https?:\/\/(?:[^@/'\s]+@)?([^/'\s]+)/i.exec(detail || '');
  if (m) return m[1].toLowerCase();
  return S.state?.remotes.find(r => r.name === 'origin')?.host || S.state?.remotes[0]?.host || '';
}

async function accountsDialog() {
  const list = h('div', { class: 'acc-list' });
  const m = openModal({ title: 'Contas conectadas', width: 640, content: h('div', null,
    h('p', { class: 'acc-intro' }, 'Conecte o GitHub e o GitLab (inclusive o da empresa) com um token de acesso pessoal. ' +
      'O Polvo usa a conta certa em cada push, pull, fetch e clone, de acordo com o servidor do remoto, e guarda o token no Keychain do macOS.'),
    list),
    buttons: [{ label: 'Fechar', value: null, cls: 'ghost' }, { label: 'Adicionar conta', cls: 'primary', onClick: async () => { if (await addAccountDialog()) load(); } }] });
  async function load() {
    list.innerHTML = '';
    const accs = await loadAccounts();
    if (!accs.length) list.append(h('div', { class: 'acc-empty' }, 'Nenhuma conta conectada ainda. Clique em “Adicionar conta”.'));
    for (const a of accs) {
      list.append(h('div', { class: 'acc-row' }, avatarEl(a),
        h('div', { class: 'acc-info' },
          h('div', { class: 'acc-name' }, a.name || a.username, h('span', { class: 'acc-prov' }, accLabel(a))),
          h('div', { class: 'acc-sub', title: `${a.commitName} <${a.commitEmail}>` }, `@${a.username} · commits como ${a.commitName || '—'} <${a.commitEmail || 'sem e-mail'}>`)),
        h('button', { class: 'btn sm ghost', onclick: async () => { if (await editAccountIdentity(a)) load(); } }, 'Identidade'),
        h('button', { class: 'btn sm ghost', onclick: () => act('Testando a conta…', () => post('account-test', { id: a.id }), { success: x => `Conta funcionando: @${x.username}.` }) }, 'Testar'),
        h('button', { class: 'btn sm danger-ghost', onclick: async () => { if (await removeAccount(a)) load(); } }, 'Remover')));
    }
  }
  await load();
  await m.done;
  if (S.repo) refresh();
}

function addAccountDialog(preset = {}) {
  let kind = 'github';
  if (preset.host) kind = preset.host === 'github.com' ? 'github' : preset.host === 'gitlab.com' ? 'gitlab' : 'gitlab-self';
  const sel = h('select', null, ACC_KINDS.map(k => h('option', { value: k.value }, k.label))); sel.value = kind;
  const host = h('input', { type: 'text', placeholder: 'ex.: gitlab.suaempresa.com', spellcheck: 'false', autocomplete: 'off' });
  if (preset.host && kind.endsWith('-self')) host.value = preset.host;
  const token = h('input', { type: 'password', placeholder: 'cole o token aqui', spellcheck: 'false', autocomplete: 'off' });
  const hostField = h('label', { class: 'field' }, h('span', { class: 'field-label' }, 'Endereço do servidor'), host);
  const steps = h('ol', { class: 'acc-steps' });
  const err = h('div', { class: 'form-err' });
  const form = h('form', { class: 'form acc-form', onsubmit: e => { e.preventDefault(); submit(); } },
    h('label', { class: 'field' }, h('span', { class: 'field-label' }, 'Tipo de conta'), sel), hostField,
    h('label', { class: 'field' }, h('span', { class: 'field-label' }, 'Token de acesso pessoal'), token, steps), err);
  const cur = () => ACC_KINDS.find(k => k.value === sel.value);
  const curHost = () => cur().host || host.value.trim().toLowerCase().replace(/^https?:\/\//, '').split('/')[0];
  function paint() {
    const k = cur();
    hostField.hidden = !!k.host;
    const hst = curHost(), scopes = k.provider === 'github' ? '<code>repo</code>, <code>read:user</code> e <code>user:email</code>' : '<code>read_api</code> e <code>write_repository</code>';
    steps.innerHTML = '';
    const link = h('button', { type: 'button', class: 'acc-link', disabled: !hst, onclick: () => hst && openUrl(tokenUrl(k.provider, hst)) },
      hst ? `Abrir a página de tokens em ${hst}` : 'a página de tokens do servidor');
    steps.append(h('li', null, link, ' (já vem com as permissões marcadas).'),
      h('li', { html: `Confira as permissões: ${scopes}. Escolha uma validade.` }),
      h('li', null, k.provider === 'github' ? 'Clique em “Generate token” e copie o token (começa com ghp_ ou github_pat_).' : 'Clique em “Create token” e copie o token (começa com glpat-).'),
      h('li', null, 'Cole aqui e clique em Conectar.'));
  }
  sel.onchange = paint; host.oninput = paint; paint();
  const m = openModal({ title: 'Adicionar conta', width: 540, content: form, buttons: [
    { label: 'Cancelar', value: null, cls: 'ghost' }, { label: 'Conectar', cls: 'primary', onClick: () => submit() }] });
  async function submit() {
    const k = cur(), hst = curHost();
    err.textContent = '';
    if (!hst) { err.textContent = 'Informe o endereço do servidor.'; host.focus(); return; }
    if (!token.value.trim()) { err.textContent = 'Cole o token de acesso.'; token.focus(); return; }
    const btn = m.foot.lastChild; btn.disabled = true; btn.textContent = 'Conectando…';
    try {
      const r = await post('account-add', { provider: k.provider, host: hst, token: token.value.trim() });
      token.value = '';
      m.close(r.account);
      await loadAccounts();
      toast(r.created ? `Conta conectada: @${r.account.username} (${accLabel(r.account)}).` : `Token da conta @${r.account.username} atualizado.`, 'ok');
      if (r.created && r.account.emails?.length > 1) await editAccountIdentity(r.account, true);
      if (S.repo) {
        await refresh();
        const ssh = S.state.remotes.find(x => x.ssh && x.account?.id === r.account.id);
        if (ssh) toast(`O remoto ${ssh.name} usa SSH, e o token só vale para HTTPS.`, 'warn', '', 15000,
          [{ label: 'Trocar para HTTPS', cls: 'primary', fn: () => remoteToHttps(ssh.name) }]);
      }
    } catch (e) {
      btn.disabled = false; btn.textContent = 'Conectar';
      err.textContent = e.message + (e.detail ? ` (${e.detail})` : '');
    }
  }
  setTimeout(() => (hostField.hidden ? token : host).focus(), 30);
  return m.done;
}

async function editAccountIdentity(a, first = false) {
  const emails = a.emails || [];
  const opts = [...emails.map(e => ({ value: e, label: e + (/noreply/.test(e) ? '  (privado, não expõe seu e-mail)' : '') })), { value: '', label: 'Outro…' }];
  const inList = emails.includes(a.commitEmail);
  const v = await promptDialog({ title: first ? `Identidade de commit — @${a.username}` : `Identidade de commit — ${accLabel(a)}`, width: 540, okText: 'Salvar',
    message: 'Nome e e-mail que vão nos commits dos repositórios desta conta. O Polvo aplica no repositório (só nele, não no ~/.gitconfig) quando você clona ou quando avisa antes de commitar.',
    fields: [
      { name: 'name', label: 'Nome', value: a.commitName || a.name, required: true },
      { name: 'email', label: 'E-mail', type: 'select', value: inList ? a.commitEmail : '', options: opts },
      { name: 'other', label: 'Outro e-mail (se escolheu “Outro…”)', value: inList ? '' : a.commitEmail || '' }],
  });
  if (!v) return false;
  const email = v.email || v.other;
  if (!email) { toast('Escolha ou digite um e-mail.', 'warn'); return false; }
  try { await post('account-update', { id: a.id, commitName: v.name, commitEmail: email }); await loadAccounts(); toast('Identidade da conta salva.', 'ok'); return true; }
  catch (e) { toastError(e); return false; }
}

async function removeAccount(a) {
  if (!await confirmDialog({ title: 'Remover conta?', danger: true, okText: 'Remover',
    message: `Remover ${b('@' + a.username)} (${esc(accLabel(a))}) do Polvo? O token sai do Keychain.<br><br><span class="muted">O token continua válido no servidor; se não for mais usá-lo, revogue na página de tokens do ${esc(PROVIDER_LABEL[a.provider])}.</span>` })) return false;
  try { await post('account-remove', { id: a.id }); await loadAccounts(); toast('Conta removida.', 'ok'); if (S.repo) refresh(); return true; }
  catch (e) { toastError(e); return false; }
}

function remoteToHttps(name) {
  return act('Trocando o remoto para HTTPS…', () => rpost('remote-to-https', { name }), { success: r => `Remoto ${name} agora usa ${r.url}` });
}

function prLink(remote, branch) {
  if (!remote?.webUrl || !branch) return null;
  return remote.provider === 'github' ? `${remote.webUrl}/pull/new/${branch.split('/').map(encodeURIComponent).join('/')}`
    : `${remote.webUrl}/-/merge_requests/new?merge_request%5Bsource_branch%5D=${encodeURIComponent(branch)}`;
}
function prMenuItems(br) {
  if (!br.upstream) return [];
  const [rname, ...rest] = br.upstream.split('/');
  const remote = S.state.remotes.find(r => r.name === rname), url = prLink(remote, rest.join('/'));
  if (!url) return [];
  return [{ label: remote.provider === 'gitlab' ? 'Criar merge request no navegador' : 'Criar pull request no navegador', icon: 'external', action: () => openUrl(url) }];
}

function renderAccountChip() {
  const st = S.state, chip = $('#tb-account'), acc = st.account;
  const main = st.remotes.find(r => r.name === 'origin' && r.host) || st.remotes.find(r => r.host);
  chip.hidden = !main;
  if (!main) return;
  const mismatch = acc?.commitEmail && (st.identity?.email || '').toLowerCase() !== acc.commitEmail.toLowerCase();
  const sshOnly = main.ssh && main.account;
  chip.classList.toggle('warn', !acc || mismatch || !!sshOnly);
  $('#tb-account-kind').textContent = acc ? accLabel(acc) : 'conta';
  $('#tb-account-name').textContent = acc ? '@' + acc.username : 'conectar…';
  chip.title = !acc ? `Nenhuma conta conectada para ${main.host}`
    : `${accLabel(acc)} — @${acc.username}` + (mismatch ? `\nAtenção: os commits estão saindo como ${st.identity.email || '(sem e-mail)'}` : '') +
      (sshOnly ? `\nO remoto ${main.name} usa SSH: o token só vale para HTTPS` : '');
}

async function accountMenu(e) {
  const r0 = e.currentTarget.getBoundingClientRect();
  const st = S.state, acc = st.account;
  const main = st.remotes.find(r => r.name === (acc?.remote || 'origin') && r.host) || st.remotes.find(r => r.host);
  if (!main) return;
  const accs = await loadAccounts();
  const same = accs.filter(a => a.host.split(':')[0] === main.host);
  const items = [{ header: acc ? `${accLabel(acc)} — @${acc.username}` : `Sem conta para ${main.host}` }];
  if (!acc) items.push({ label: `Conectar conta de ${main.host}…`, icon: 'user', action: () => addAccountDialog({ host: main.host }) });
  if (acc?.commitEmail) {
    const ok = (st.identity?.email || '').toLowerCase() === acc.commitEmail.toLowerCase();
    items.push({ label: ok ? `Commits como ${acc.commitEmail}` : `Commitar como ${acc.commitEmail} neste repositório`, icon: ok ? 'check' : 'edit', disabled: ok,
      action: () => act('Aplicando identidade…', () => rpost('account-identity', { id: acc.id }), { success: x => `Commits deste repositório agora saem como ${x.email}.` }) });
  }
  if (same.length > 1) {
    items.push('-', { header: 'Usar outra conta neste repositório' });
    for (const a of same) items.push({ label: `@${a.username}`, icon: a.id === acc?.id ? 'check' : null, disabled: a.id === acc?.id,
      action: () => act('Trocando de conta…', () => rpost('account-bind', { id: a.id, identity: true }), { success: `Este repositório agora usa @${a.username}.` }) });
  }
  if (main.ssh && main.httpsUrl) items.push('-', { label: `Trocar ${main.name} para HTTPS${main.account ? ' (o token só vale em HTTPS)' : ''}`, icon: 'lock', action: () => remoteToHttps(main.name) });
  if (main.webUrl) items.push('-', { label: 'Abrir repositório no navegador', icon: 'external', action: () => openUrl(main.webUrl) });
  items.push('-', { label: 'Gerenciar contas…', icon: 'user', action: accountsDialog });
  showMenu(r0.left, r0.bottom + 4, items);
}

async function identityCheck() {
  const st = S.state, acc = st.account;
  if (!acc?.commitEmail) return true;
  const curEmail = st.identity?.email || '';
  if (curEmail.toLowerCase() === acc.commitEmail.toLowerCase()) return true;
  const key = `idok:${S.repo}:${curEmail}:${acc.commitEmail}`;
  if (store.get(key)) return true;
  const m = openModal({ title: 'Conferir autor do commit', width: 520, content: h('div', { class: 'confirm-msg', html:
    `Este repositório usa a conta ${b('@' + acc.username)} (${esc(accLabel(acc))}), mas o commit vai sair como ` +
    `${b(curEmail || '(sem e-mail)')}.<br><br>Usar ${b(acc.commitEmail)} neste repositório? (Só aqui; o ~/.gitconfig não muda.)` }),
    buttons: [{ label: 'Cancelar', value: null, cls: 'ghost' }, { label: 'Manter como está', value: 'keep' }, { label: `Usar ${acc.commitEmail}`, value: 'use', cls: 'primary' }] });
  setTimeout(() => m.foot.lastChild?.focus(), 30);
  const v = await m.done;
  if (v === 'keep') { store.set(key, true); return true; }
  if (v !== 'use') return false;
  try { await rpost('account-identity', { id: acc.id }); st.identity = { name: acc.commitName, email: acc.commitEmail }; renderAccountChip(); return true; }
  catch (e) { toastError(e); return false; }
}

function repoPicker(accs) {
  const sel = h('select', null, accs.map(a => h('option', { value: a.id }, `${accLabel(a)} — @${a.username}`)));
  sel.value = store.get('cloneAccount', accs[0].id);
  if (!accs.some(a => a.id === sel.value)) sel.value = accs[0].id;
  const q = h('input', { type: 'text', placeholder: 'Buscar repositório…', spellcheck: 'false', autocomplete: 'off' });
  const list = h('div', { class: 'rp-list' });
  let repos = [], token = 0;
  const m = openModal({ title: 'Clonar das minhas contas', width: 640, content: h('div', null, h('div', { class: 'rp-top' }, sel, q), list),
    buttons: [{ label: 'Cancelar', value: null, cls: 'ghost' }, { label: 'Colar uma URL…', value: false }] });
  function paint() {
    const t = q.value.trim().toLowerCase();
    const shown = repos.filter(r => !t || r.fullName.toLowerCase().includes(t) || r.description.toLowerCase().includes(t)).slice(0, 300);
    list.innerHTML = '';
    if (!shown.length) { list.append(h('div', { class: 'rp-msg' }, repos.length ? 'Nada encontrado.' : 'Nenhum repositório nesta conta.')); return; }
    for (const r of shown) list.append(h('button', { class: 'rp-item', type: 'button', title: r.httpsUrl,
      onclick: () => { store.set('cloneAccount', sel.value); m.close({ url: r.httpsUrl, name: r.name, account: sel.value }); } },
      h('b', null, r.fullName), r.private ? h('span', { class: 'rp-lock' }, 'privado') : null,
      r.description ? h('span', { class: 'rp-desc' }, r.description) : null));
  }
  async function load(refreshList) {
    const my = ++token;
    list.innerHTML = ''; list.append(h('div', { class: 'rp-msg' }, h('span', { class: 'spinner' }), ' Buscando repositórios…'));
    try { const r = await get('account-repos', { id: sel.value, refresh: refreshList ? '1' : '' }); if (my !== token) return; repos = r.repos; paint(); }
    catch (e) { if (my !== token) return; list.innerHTML = ''; list.append(h('div', { class: 'd-error' }, e.message)); }
  }
  sel.onchange = () => load(); q.oninput = paint;
  q.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); list.querySelector('.rp-item')?.click(); } });
  load(); setTimeout(() => q.focus(), 30);
  return m.done;
}

async function initDialog() {
  const home = (await get('recent').catch(() => ({}))).home || '~';
  const v = await promptDialog({ title: 'Iniciar novo repositório', width: 520, okText: 'Criar repositório', fields: [
    { name: 'parent', label: 'Criar dentro da pasta', value: store.get('cloneParent', home), browse: true, required: true },
    { name: 'name', label: 'Nome da pasta', placeholder: 'meu-projeto', required: true, validate: x => (/[/\\:]/.test(x) ? 'Use só o nome, sem barras nem dois-pontos.' : '') },
    { name: 'branch', label: 'Branch inicial', value: 'main' }] });
  if (!v) return;
  try { const r = await post('init', { parent: v.parent, name: v.name, branch: v.branch }); toast('Repositório criado.', 'ok'); await openRepo(r.path); }
  catch (e) { toastError(e); }
}

async function loadRepo() {
  const repo = S.repo;
  setBusy('Carregando repositório…');
  try {
    const [state, log] = await Promise.all([rget('state'), rget('log', logParams())]);
    if (repo !== S.repo) return;
    applyData(state, log);
    S.selected = S.hasWip ? 'WIP' : (state.head.sha || S.commits[0]?.sha || null);
    renderAll();
    if (S.selected) { showDetail(S.selected); scrollToSha(S.selected, true); }
    else $('#detail').innerHTML = '<div class="d-loading">Nenhum commit ainda.</div>';
  } finally { setBusy(null); }
}

function applyData(state, log) {
  S.state = state;
  if (log) S.log = log;
  if (!state.operation) S.opPrefilled = null;
  buildRefs(); buildGraph();
}

let refreshing = null, refreshQueued = null;
async function refresh(opts = {}) {
  if (!S.repo || !S.state) return;
  if (refreshing) {
    refreshQueued = { log: !!(refreshQueued?.log || opts.log), forceDiff: !!(refreshQueued?.forceDiff || opts.forceDiff) };
    return refreshing;
  }
  refreshing = (async () => {
    const repo = S.repo;
    try {
      const state = await rget('state');
      if (repo !== S.repo || !S.state) return;
      const statusChanged = state.statusSig !== S.state.statusSig;
      const needLog = opts.log || state.refsSig !== S.state.refsSig;
      const log = needLog ? await rget('log', logParams()) : null;
      if (repo !== S.repo) return;
      const prevSel = S.selected, prevOp = S.state.operation, prevConf = S.state.status.conflicted.length;
      applyData(state, log);
      if ((state.operation && !prevOp) || (state.status.conflicted.length && !prevConf)) { S.selected = 'WIP'; $('#graph-scroll').scrollTop = 0; }
      else if (S.selected === 'WIP' && !S.hasWip) S.selected = state.head.sha;
      else if (!S.selected) S.selected = S.hasWip ? 'WIP' : state.head.sha;
      renderAll();
      if (S.selected === 'WIP') renderWip();
      else if (S.selected !== prevSel || S.selected === 'WIP') showDetail(S.selected);
      if (S.diff && (opts.forceDiff || statusChanged)) await syncDiffWithState();
    } catch (e) { toastError(e); }
    finally {
      refreshing = null;
      if (refreshQueued) { const q = refreshQueued; refreshQueued = null; refresh(q); }
    }
  })();
  return refreshing;
}

function renderAll() {
  renderToolbar(); renderOpBanner(); renderSidebar(); renderGraph();
}

function renderToolbar() {
  const st = S.state, hd = st.head;
  $('#tb-repo-name').textContent = st.name;
  $('#tb-branch-name').textContent = hd.branch || (hd.sha ? `HEAD destacado (${hd.sha.slice(0, 7)})` : '—');
  $('#badge-pull').textContent = hd.behind || '';
  $('#badge-push').textContent = hd.ahead || '';
  $('#tb-pull').title = hd.upstream ? `Pull de ${hd.upstream}${hd.behind ? ` (${hd.behind} commit(s) novos)` : ''}` : 'Pull (o branch não tem upstream)';
  $('#tb-push').title = hd.upstream ? `Push para ${hd.upstream}${hd.ahead ? ` (${hd.ahead} commit(s) a enviar)` : ''}` : 'Push (publicar o branch)';
  $('#tb-pop').disabled = !st.stashes.length;
  $('#tb-undo').disabled = !st.undo; $('#tb-redo').disabled = !st.redo;
  $('#tb-undo').title = st.undo ? `Desfazer: ${st.undo.label} (${MOD}+Z)` : 'Nada para desfazer';
  $('#tb-redo').title = st.redo ? `Refazer: ${st.redo.label} (${MOD}+Shift+Z)` : 'Nada para refazer';
  $('#tb-stash').disabled = !S.wipCount;
  renderAccountChip();
  $('#sb-path').textContent = st.path + (hd.upstream ? `   ·   ${hd.branch} → ${hd.upstream}` : '');
  document.title = `${st.name}${hd.branch ? ' (' + hd.branch + ')' : ''} — Polvo`;
}

const OP_NAMES = { merge: 'merge', rebase: 'rebase', 'cherry-pick': 'cherry-pick', revert: 'revert', am: 'git am' };
function renderOpBanner() {
  const st = S.state, op = st.operation, el = $('#opbanner');
  if (!op) { el.hidden = true; return; }
  const n = st.status.conflicted.length;
  el.hidden = false;
  el.innerHTML = `${icon('alert', 16)}<div><b>${esc(OP_NAMES[op] || op)} em andamento</b>${st.opInfo.progress ? ` (${esc(st.opInfo.progress)})` : ''} — ${
    n ? `${n} arquivo${n > 1 ? 's' : ''} em conflito. Resolva, marque como resolvido e continue.` : 'nenhum conflito pendente, você já pode continuar.'}</div>
    <span class="spacer"></span>
    ${op === 'rebase' || op === 'cherry-pick' || op === 'revert' ? '<button class="btn sm ghost" data-op="skip">Pular commit</button>' : ''}
    <button class="btn sm primary" data-op="continue" ${n ? 'disabled' : ''}>Continuar</button>
    <button class="btn sm danger" data-op="abort">Abortar</button>`;
}
async function opAction(action) {
  const op = S.state.operation, name = OP_NAMES[op] || op;
  if (action === 'abort' && !await confirmDialog({ title: `Abortar ${name}?`, danger: true, okText: 'Abortar',
    message: `O repositório volta ao estado de antes do ${esc(name)}. Resoluções de conflito feitas até aqui serão perdidas.` })) return;
  const labels = { abort: `Abortando ${name}…`, continue: `Continuando ${name}…`, skip: 'Pulando commit…' };
  const done = { abort: `${name} abortado.`, continue: `${name} concluído.`, skip: 'Commit pulado.' };
  await act(labels[action], () => rpost('op', { action }), { success: done[action] });
}

function nameHtml(n) { const i = n.lastIndexOf('/'); return i < 0 ? esc(n) : `<span class="pre">${esc(n.slice(0, i + 1))}</span>${esc(n.slice(i + 1))}`; }
function splitRemote(full) {
  const r = [...(S.state?.remotes || [])].sort((a, c) => c.name.length - a.name.length).find(x => full.startsWith(x.name + '/'));
  return r ? { remote: r.name, branch: full.slice(r.name.length + 1) } : { remote: full.split('/')[0], branch: full.split('/').slice(1).join('/') };
}

function renderSidebar() {
  const st = S.state; if (!st) return;
  const q = S.sideFilter.trim().toLowerCase();
  const match = s => !q || s.toLowerCase().includes(q);
  const collapsed = k => !!S.collapsed[k] && !q;
  const head = (key, ic, title, count, extra = '') => `<div class="side-head${collapsed(key) ? ' collapsed' : ''}" data-toggle="${esc(key)}">${icon('chevron-down', 12, 'chev')}${icon(ic, 14)}<span>${title}</span><span class="count">${count}</span>${extra}</div>`;
  let html = '';

  const locals = st.branches.filter(x => match(x.name)).sort((a, c) => natural(a.name, c.name));
  html += head('local', 'laptop', 'Local', st.branches.length);
  if (!collapsed('local')) {
    html += locals.map(br => {
      const ab = (br.ahead ? `<span class="up" title="${br.ahead} commit(s) para enviar">↑${br.ahead}</span>` : '') + (br.behind ? `<span class="down" title="${br.behind} commit(s) para receber">↓${br.behind}</span>` : '');
      const full = 'refs/heads/' + br.name;
      return `<div class="side-item${br.current ? ' current' : ''}${hiddenCls(full)}" draggable="true" data-kind="local" data-name="${esc(br.name)}" title="${esc(br.name)}${br.upstream ? '  →  ' + esc(br.upstream) : '  (sem upstream)'}">${icon(br.current ? 'check' : 'branch', 13)}<span class="name">${nameHtml(br.name)}</span>${br.gone ? '<span class="gone">upstream sumiu</span>' : ''}<span class="ab">${ab}</span>${eyeHtml(full, br.current)}</div>`;
    }).join('') || `<div class="side-empty">${q ? 'Nada encontrado' : 'Nenhum branch ainda'}</div>`;
  }

  html += head('remote', 'cloud', 'Remotos', st.remotes.length, `<button class="icon-btn xs" data-act="add-remote" title="Adicionar remoto">${icon('plus', 13)}</button>`);
  if (!collapsed('remote')) {
    if (!st.remotes.length) html += '<div class="side-empty">Nenhum remoto — clique em + para adicionar</div>';
    for (const r of st.remotes) {
      const key = 'r:' + r.name;
      const bs = r.branches.filter(x => match(r.name + '/' + x.name)).sort((a, c) => natural(a.name, c.name));
      if (q && !bs.length) continue;
      html += `<div class="side-sub${collapsed(key) ? ' collapsed' : ''}" data-toggle="${esc(key)}" data-remote="${esc(r.name)}" title="${esc(r.url || 'remoto removido')}">${icon('chevron-down', 12, 'chev')}${icon('globe', 13)}<span class="name">${esc(r.name)}</span></div>`;
      if (!collapsed(key)) html += bs.map(x => { const full = 'refs/remotes/' + r.name + '/' + x.name; return `<div class="side-item nested${hiddenCls(full)}" draggable="true" data-kind="remote" data-name="${esc(r.name + '/' + x.name)}" title="${esc(r.name + '/' + x.name)}">${icon('branch', 13)}<span class="name">${nameHtml(x.name)}</span>${eyeHtml(full)}</div>`; }).join('')
        || (r.branches.length ? '' : '<div class="side-empty" style="padding-left:42px">sem branches (faça fetch)</div>');
    }
  }

  const tags = st.tags.filter(t => match(t.name)).sort((a, c) => natural(c.name, a.name));
  if (!('tags' in S.collapsed) && st.tags.length > 40) S.collapsed.tags = true;
  html += head('tags', 'tag', 'Tags', st.tags.length);
  if (!collapsed('tags')) html += tags.map(t => `<div class="side-item${hiddenCls('refs/tags/' + t.name)}" data-kind="tag" data-name="${esc(t.name)}" title="${esc(t.name)}${t.annotated ? ' (anotada)' : ''}">${icon('tag', 13)}<span class="name">${esc(t.name)}</span>${eyeHtml('refs/tags/' + t.name)}</div>`).join('') || `<div class="side-empty">${q ? 'Nada encontrado' : 'Nenhuma tag'}</div>`;

  const stashes = st.stashes.filter(s => match(s.message));
  html += head('stash', 'stash', 'Stashes', st.stashes.length);
  if (!collapsed('stash')) html += stashes.map(s => `<div class="side-item" data-kind="stash" data-index="${s.index}" title="${esc(s.ref)} — ${esc(s.message)}">${icon('stash', 13)}<span class="name">${esc(s.message.replace(/^(WIP on|On) [^:]+:\s*/, ''))}</span><span class="ab">${esc(relTime(s.time))}</span></div>`).join('') || `<div class="side-empty">${q ? 'Nada encontrado' : 'Nenhum stash'}</div>`;

  $('#side-list').innerHTML = html;
}

function sideTarget(it) {
  const st = S.state, k = it.dataset.kind, n = it.dataset.name;
  if (k === 'local') { const x = st.branches.find(y => y.name === n); return x && { type: 'local', name: n, sha: x.sha }; }
  if (k === 'remote') { const { remote, branch } = splitRemote(n); const x = st.remotes.find(r => r.name === remote)?.branches.find(y => y.name === branch); return x && { type: 'remote', name: n, sha: x.sha }; }
  if (k === 'tag') { const x = st.tags.find(y => y.name === n); return x && { type: 'tag', name: n, sha: x.sha }; }
  if (k === 'stash') { const x = st.stashes.find(y => String(y.index) === it.dataset.index); return x && { type: 'stash', name: x.ref, sha: x.sha, stash: x }; }
  return null;
}

function initSidebar() {
  const list = $('#side-list');
  list.addEventListener('click', e => {
    const eye = e.target.closest('[data-eye]');
    if (eye) { e.stopPropagation(); toggleHidden(eye.dataset.eye); return; }
    const a = e.target.closest('[data-act]');
    if (a) { e.stopPropagation(); if (a.dataset.act === 'add-remote') addRemoteDialog(); return; }
    const tg = e.target.closest('[data-toggle]');
    if (tg) { const k = tg.dataset.toggle; S.collapsed[k] = !S.collapsed[k]; store.set('collapsed', S.collapsed); renderSidebar(); return; }
    const it = e.target.closest('.side-item'); if (!it) return;
    const t = sideTarget(it); if (t) selectCommit(t.sha);
  });
  list.addEventListener('dblclick', e => {
    const it = e.target.closest('.side-item'); if (!it) return;
    const t = sideTarget(it); if (!t) return;
    if (t.type === 'local' && t.name !== S.state.head.branch) doCheckout('local', t.name);
    else if (t.type === 'remote') doCheckout('remote', t.name, { local: splitRemote(t.name).branch });
    else if (t.type === 'stash') stashOp('apply', t.stash);
  });
  list.addEventListener('contextmenu', e => {
    const sub = e.target.closest('.side-sub');
    if (sub) { e.preventDefault(); return remoteMenu(e.clientX, e.clientY, sub.dataset.remote); }
    const it = e.target.closest('.side-item'); if (!it) return;
    e.preventDefault();
    const t = sideTarget(it); if (!t) return;
    if (t.type === 'stash') stashMenu(e.clientX, e.clientY, t.stash);
    else refMenu(e.clientX, e.clientY, t.type, t.name);
  });
  list.addEventListener('dragstart', e => {
    const it = e.target.closest('.side-item[draggable=true]'); if (!it) return;
    S.drag = { type: it.dataset.kind, name: it.dataset.name };
    e.dataTransfer.setData('text/plain', it.dataset.name); e.dataTransfer.effectAllowed = 'move';
  });
  list.addEventListener('dragover', e => {
    const it = e.target.closest('.side-item'); if (!S.drag || !it || !['local', 'remote'].includes(it.dataset.kind)) return;
    e.preventDefault(); $$('.side-item.drop', list).forEach(x => x !== it && x.classList.remove('drop')); it.classList.add('drop');
  });
  list.addEventListener('dragleave', e => e.target.closest?.('.side-item')?.classList.remove('drop'));
  list.addEventListener('drop', e => {
    const it = e.target.closest('.side-item'); $$('.side-item.drop', list).forEach(x => x.classList.remove('drop'));
    if (!S.drag || !it) return; e.preventDefault();
    const t = sideTarget(it); const src = S.drag; S.drag = null;
    if (t) dropMenu(src, t, e.clientX, e.clientY);
  });
  document.addEventListener('dragend', () => { S.drag = null; $$('.drop, .droptarget').forEach(x => x.classList.remove('drop', 'droptarget')); });
  $('#side-filter').addEventListener('input', e => { S.sideFilter = e.target.value; renderSidebar(); });
}

function buildRefs() {
  const st = S.state, m = new Map();
  const f = graphFilter(), hid = f.solo.length ? null : new Set(f.hide);
  const add = (sha, r) => {
    if (hid?.has(refFull(r.type, r.name))) return;
    let l = m.get(sha); if (!l) m.set(sha, (l = [])); l.push(r);
  };
  for (const x of st.branches) add(x.sha, { type: 'local', name: x.name, current: x.current, upstream: x.upstream });
  for (const r of st.remotes) for (const x of r.branches) add(x.sha, { type: 'remote', name: `${r.name}/${x.name}` });
  if (st.head.detached && st.head.sha) add(st.head.sha, { type: 'head', name: 'HEAD' });
  for (const t of st.tags) add(t.sha, { type: 'tag', name: t.name });
  const rank = r => (r.current ? 0 : { head: 1, local: 2, remote: 3, tag: 4 }[r.type]);
  for (const list of m.values()) {
    for (const l of list.filter(r => r.type === 'local')) {
      const i = list.findIndex(r => r.type === 'remote' && r.name === l.upstream);
      if (i >= 0) { l.remoteToo = list[i].name; list.splice(i, 1); }
    }
    list.sort((a, c) => rank(a) - rank(c) || natural(a.name, c.name));
  }
  S.refs = m;
}

function buildGraph() {
  const st = S.state, s = st.status;
  S.wipCount = new Set([...s.staged, ...s.unstaged, ...s.conflicted].map(f => f.path)).size;
  S.hasWip = S.wipCount > 0 || !!st.operation;
  const commits = S.log ? S.log.commits.slice() : [];
  if (S.hasWip) commits.unshift({ sha: 'WIP', parents: st.head.sha ? [st.head.sha] : [], wip: true, subject: '', author: '', email: '', time: Date.now() / 1000 });
  S.commits = commits;
  S.index = new Map(commits.map((c, i) => [c.sha, i]));
  const g = layout(commits);
  S.rows = g.rows; S.maxCols = g.maxCols;
  if (S.search.q) runSearch(S.search.q, true);
}

function layout(commits) {
  const lanes = [], laneCol = [], laneDash = [];
  let nextColor = 0, maxCols = 1;
  const rows = new Array(commits.length);
  const firstFree = () => { let j = lanes.indexOf(null); if (j < 0) { j = lanes.length; lanes.push(null); } return j; };
  for (let i = 0; i < commits.length; i++) {
    const c = commits[i];
    let col = -1;
    for (let j = 0; j < lanes.length; j++) if (lanes[j] === c.sha) { if (col < 0) col = j; else lanes[j] = null; }
    if (col < 0) { col = firstFree(); laneCol[col] = nextColor++; }
    const color = laneCol[col];
    const fromNode = new Set(), joins = [];
    if (c.parents.length) {
      lanes[col] = c.parents[0]; laneDash[col] = !!c.wip; fromNode.add(col);
      for (let k = 1; k < c.parents.length; k++) {
        const p = c.parents[k], ex = lanes.indexOf(p);
        if (ex >= 0) { if (ex !== col) joins.push(ex); }
        else { const nc = firstFree(); lanes[nc] = p; laneCol[nc] = nextColor++; laneDash[nc] = false; fromNode.add(nc); }
      }
    } else lanes[col] = null;
    while (lanes.length && lanes[lanes.length - 1] === null) lanes.pop();
    maxCols = Math.max(maxCols, lanes.length, col + 1);
    const next = commits[i + 1];
    const nextCol = next ? lanes.indexOf(next.sha) : -1;
    const segs = [];
    for (let j = 0; j < lanes.length; j++) {
      if (lanes[j] == null) continue;
      const toNode = !!next && lanes[j] === next.sha;
      const fn = fromNode.has(j);
      segs.push({ from: fn ? col : j, to: toNode ? nextCol : j, top: fn && j !== col, color: laneCol[j], dash: !!laneDash[j] });
    }
    for (const ex of joins) {
      const toNode = !!next && lanes[ex] === next.sha;
      segs.push({ from: col, to: toNode ? nextCol : ex, top: true, color: laneCol[ex], dash: false });
    }
    rows[i] = { col, color, segs, merge: c.parents.length > 1 };
  }
  return { rows, maxCols };
}

const autoGraphWidth = () => Math.min(GPAD * 2 + S.maxCols * LANE_W, MAX_GRAPH_W);
const graphWidth = () => S.colW.graph || autoGraphWidth();
// Larguras das colunas do grafo (arrastáveis no cabeçalho; duplo clique na divisória volta ao padrão).
const COL_LIMITS = { refs: [60, 600], graph: [24, 900], author: [50, 400], date: [60, 300], sha: [40, 200] };
function applyColWidths() {
  const v = $('#graph-view'); if (!v) return;
  v.style.setProperty('--refs-w', S.refsW + 'px');
  v.style.setProperty('--graph-w', graphWidth() + 'px');
  for (const k of ['author', 'date', 'sha']) { if (S.colW[k]) v.style.setProperty(`--${k}-w`, S.colW[k] + 'px'); else v.style.removeProperty(`--${k}-w`); }
}

function renderGraph() {
  const view = $('#graph-view');
  applyColWidths();
  const n = S.commits.length;
  $('#graph-inner').style.height = (n * ROW_H + (S.log?.truncated ? 50 : 0)) + 'px';
  const more = $('#graph-more');
  more.hidden = !S.log?.truncated;
  if (S.log?.truncated) {
    more.style.top = n * ROW_H + 'px';
    more.innerHTML = `<span>Mostrando os ${S.log.commits.length} commits mais recentes.</span><button class="btn sm" id="load-more">Carregar mais ${settings.limit}</button>`;
    $('#load-more').onclick = () => { S.limit += settings.limit; refresh({ log: true }); };
  }
  const empty = $('#graph-empty');
  empty.hidden = n > 0;
  if (!n) empty.innerHTML = '<img src="/icon.svg" alt=""><div>Nenhum commit ainda.</div><div class="sm">Crie ou altere arquivos na pasta do repositório: eles vão aparecer aqui como <b>WIP</b>, prontos para o primeiro commit.</div>';
  renderGraphFilter();
  S.vFirst = -1; renderRows();
}
function rerenderRows() { S.vFirst = -1; renderRows(); }
// Só troca a classe de seleção, sem recriar as linhas: recriar no 1º clique impedia o duplo clique.
function markSelected() { $$('#rows .row').forEach(r => r.classList.toggle('sel', S.commits[+r.dataset.i]?.sha === S.selected)); }

function renderGraphFilter() {
  const el = $('#graph-filter'), f = graphFilter();
  const label = full => full.replace(/^refs\/(heads|remotes|tags)\//, '');
  if (f.solo.length) {
    el.hidden = false;
    el.innerHTML = `${icon('solo', 14)}<span>Modo solo: mostrando só <b>${f.solo.map(x => esc(label(x))).join('</b>, <b>')}</b></span><button class="btn xs" data-gf="clear">Sair do solo</button>`;
  } else if (f.hide.length) {
    el.hidden = false;
    el.innerHTML = `${icon('eye-off', 14)}<span>${f.hide.length} ref${f.hide.length > 1 ? 's' : ''} oculta${f.hide.length > 1 ? 's' : ''} no grafo</span><button class="btn xs" data-gf="clear">Mostrar tudo</button>`;
  } else el.hidden = true;
}

function renderRows() {
  const sc = $('#graph-scroll');
  if (!S.state || $('#graph-view').hidden) return;
  const top = sc.scrollTop, hgt = sc.clientHeight || 800;
  const first = Math.max(0, Math.floor(top / ROW_H) - 6);
  const last = Math.min(S.commits.length, Math.ceil((top + hgt) / ROW_H) + 6);
  if (first === S.vFirst && last === S.vLast) return;
  S.vFirst = first; S.vLast = last;
  let html = '';
  for (let i = first; i < last; i++) html += rowHtml(i);
  $('#rows').innerHTML = html;
  drawGraph(first, last);
}

function wipMsgHtml() {
  const s = S.state.status, by = new Map();
  for (const f of [...s.unstaged, ...s.staged]) if (!by.has(f.path)) by.set(f.path, f.status);
  let m = 0, a = 0, d = 0;
  for (const st of by.values()) { if (st === 'A' || st === '?') a++; else if (st === 'D') d++; else m++; }
  const op = S.state.operation;
  return `<span>// WIP${op ? ` — ${esc(OP_NAMES[op] || op)} em andamento` : ''}</span>` +
    (m ? `<span class="wip-stat m" title="modificados">${icon('edit', 12)}${m}</span>` : '') +
    (a ? `<span class="wip-stat a" title="novos">${icon('plus', 12)}${a}</span>` : '') +
    (d ? `<span class="wip-stat d" title="excluídos">${icon('minus', 12)}${d}</span>` : '') +
    (s.conflicted.length ? `<span class="wip-stat c" title="em conflito">${icon('alert', 12)}${s.conflicted.length}</span>` : '');
}

function pillHtml(r, color) {
  let ic;
  if (r.type === 'local') ic = (r.current ? icon('check', 12) : '') + icon('laptop', 12) + (r.remoteToo ? icon('cloud', 12) : '');
  else if (r.type === 'remote') ic = icon('cloud', 12);
  else if (r.type === 'tag') ic = icon('tag', 12);
  else ic = icon('git-commit', 12);
  const title = r.type === 'local' ? `Branch local ${r.name}${r.current ? ' (atual)' : ''}${r.remoteToo ? ` — sincronizado com ${r.remoteToo}` : ''}`
    : r.type === 'remote' ? `Branch remoto ${r.name}` : r.type === 'tag' ? `Tag ${r.name}` : 'HEAD destacado';
  const drag = r.type === 'local' || r.type === 'remote';
  return `<span class="pill ${r.type}${r.current ? ' current' : ''}" draggable="${drag}" data-rtype="${r.type}" data-rname="${esc(r.name)}" style="--pc:${color}" title="${esc(title)}${drag ? ' · arraste para merge/rebase' : ''}">${ic}<span class="pn">${esc(r.name)}</span></span>`;
}

function rowHtml(i) {
  const c = S.commits[i], r = S.rows[i], color = laneColor(r.color);
  const cls = ['row'];
  if (c.sha === S.selected) cls.push('sel');
  if (c.wip) cls.push('wip');
  if (c.sha === S.state.head.sha) cls.push('head');
  if (S.search.set && !c.wip) cls.push(S.search.set.has(i) ? 'found' : 'dim');
  let refs = '';
  const list = !c.wip && S.refs.get(c.sha);
  if (list) {
    refs = pillHtml(list[0], color);
    if (list.length > 1) refs += `<span class="more" data-more="${c.sha}" title="${esc(list.slice(1).map(x => x.name).join('\n'))}">+${list.length - 1}</span>`;
    refs += '<span class="ref-line"></span>';
  }
  const msg = c.wip ? wipMsgHtml() : esc(c.subject);
  return `<div class="${cls.join(' ')}" data-i="${i}" style="top:${i * ROW_H}px;--lc:${color}">` +
    `<div class="c-refs">${refs}</div><div class="c-graph"></div><div class="c-msg" title="${c.wip ? '' : esc(c.subject)}">${msg}</div>` +
    `<div class="c-author" title="${esc(c.email)}">${esc(c.author)}</div>` +
    `<div class="c-date" title="${c.wip ? '' : esc(relTime(c.time))}">${c.wip ? '' : fmtDate(c.time)}</div>` +
    `<div class="c-sha">${c.wip ? '' : c.sha.slice(0, 7)}</div></div>`;
}

let bgColor = '#1c1f25', headRing = '#ffffff';
function drawGraph(first, last) {
  const cv = $('#graph-canvas'), w = graphWidth(), hgt = Math.max(1, (last - first) * ROW_H), dpr = window.devicePixelRatio || 1;
  cv.style.top = first * ROW_H + 'px'; cv.style.width = w + 'px'; cv.style.height = hgt + 'px';
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(hgt * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(hgt * dpr); }
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, hgt);
  const X = c => GPAD + c * LANE_W + LANE_W / 2, off = first * ROW_H;
  ctx.lineWidth = 2; ctx.lineCap = 'round'; ctx.lineJoin = 'round';

  for (let i = first; i < last; i++) {
    const c = S.commits[i];
    if (c.wip || !S.refs.has(c.sha)) continue;
    const y = i * ROW_H + ROW_H / 2 - off;
    ctx.globalAlpha = 0.5; ctx.strokeStyle = laneColor(S.rows[i].color); ctx.setLineDash([]);
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(X(S.rows[i].col), y); ctx.stroke();
  }
  ctx.globalAlpha = 1;

  for (let i = Math.max(0, first - 1); i < last; i++) {
    const r = S.rows[i], y1 = i * ROW_H + ROW_H / 2 - off, y2 = y1 + ROW_H;
    for (const s of r.segs) {
      const x1 = X(s.from), x2 = X(s.to);
      ctx.strokeStyle = laneColor(s.color); ctx.setLineDash(s.dash ? [4, 4] : []);
      ctx.beginPath(); ctx.moveTo(x1, y1);
      if (x1 === x2) ctx.lineTo(x2, y2);
      else {
        const dir = Math.sign(x2 - x1), rr = Math.min(9, Math.abs(x2 - x1), ROW_H / 2);
        if (s.top) { ctx.lineTo(x2 - dir * rr, y1); ctx.quadraticCurveTo(x2, y1, x2, y1 + rr); ctx.lineTo(x2, y2); }
        else { ctx.lineTo(x1, y2 - rr); ctx.quadraticCurveTo(x1, y2, x1 + dir * rr, y2); ctx.lineTo(x2, y2); }
      }
      ctx.stroke();
    }
  }
  ctx.setLineDash([]);

  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.font = '700 8.5px Inter, "Segoe UI", "Noto Sans", sans-serif';
  const headSha = S.state.head.sha;
  for (let i = first; i < last; i++) {
    const c = S.commits[i], r = S.rows[i], x = X(r.col), y = i * ROW_H + ROW_H / 2 - off, col = laneColor(r.color);
    if (c.wip) {
      ctx.fillStyle = bgColor; ctx.beginPath(); ctx.arc(x, y, NODE_R - 1, 0, 7); ctx.fill();
      ctx.setLineDash([3, 2.5]); ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.stroke(); ctx.setLineDash([]);
      continue;
    }
    if (c.sha === headSha) {
      ctx.strokeStyle = headRing; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, (r.merge ? 5 : NODE_R) + 3, 0, 7); ctx.stroke();
    }
    if (r.merge) { ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 5, 0, 7); ctx.fill(); continue; }
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, NODE_R, 0, 7); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.fillText(initials(c.author), x, y + 0.5);
  }
}

function scrollToSha(sha, center) { const i = S.index.get(sha); if (i != null) scrollToRow(i, center); }
function scrollToRow(i, center) {
  const sc = $('#graph-scroll'), y = i * ROW_H;
  if (center || y < sc.scrollTop || y + ROW_H > sc.scrollTop + sc.clientHeight)
    sc.scrollTop = Math.max(0, y - (center ? sc.clientHeight / 3 : sc.clientHeight / 2) + ROW_H / 2);
  renderRows();
}

function selectCommit(sha, scroll = true) {
  if (!sha) return;
  S.selected = sha;
  if (scroll) scrollToSha(sha); else renderRows();
  markSelected();
  showDetail(sha);
}

function initGraph() {
  const sc = $('#graph-scroll'), rows = $('#rows');
  let raf = 0;
  sc.addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; renderRows(); }); });
  new ResizeObserver(() => rerenderRows()).observe(sc);
  const rowAt = e => { const r = e.target.closest('.row'); return r ? S.commits[+r.dataset.i] : null; };
  rows.addEventListener('click', e => {
    const more = e.target.closest('.more');
    if (more) {
      const list = S.refs.get(more.dataset.more) || [];
      const x = e.clientX, y = e.clientY;
      return showMenu(x, y, [{ header: 'Referências neste commit' }, ...list.map(r => ({ label: r.name, icon: { local: 'laptop', remote: 'cloud', tag: 'tag', head: 'git-commit' }[r.type], action: () => setTimeout(() => refMenu(x, y, r.type, r.name), 0) }))]);
    }
    const c = rowAt(e); if (c) { selectCommit(c.sha, false); sc.focus({ preventScroll: true }); }
  });
  rows.addEventListener('dblclick', e => {
    const p = e.target.closest('.pill');
    if (p) {
      if (p.dataset.rtype === 'local' && p.dataset.rname !== S.state.head.branch) doCheckout('local', p.dataset.rname);
      else if (p.dataset.rtype === 'remote') doCheckout('remote', p.dataset.rname, { local: splitRemote(p.dataset.rname).branch });
      return;
    }
    const c = rowAt(e);
    if (c && !c.wip) { const loc = (S.refs.get(c.sha) || []).find(r => r.type === 'local' && !r.current); if (loc) doCheckout('local', loc.name); }
  });
  rows.addEventListener('contextmenu', e => {
    const c = rowAt(e); if (!c) return;
    e.preventDefault();
    if (S.selected !== c.sha) selectCommit(c.sha, false);
    const p = e.target.closest('.pill');
    if (p) refMenu(e.clientX, e.clientY, p.dataset.rtype, p.dataset.rname);
    else if (c.wip) wipMenu(e.clientX, e.clientY);
    else commitMenu(e.clientX, e.clientY, c);
  });
  rows.addEventListener('dragstart', e => {
    const p = e.target.closest('.pill[draggable=true]'); if (!p) return;
    S.drag = { type: p.dataset.rtype, name: p.dataset.rname };
    e.dataTransfer.setData('text/plain', p.dataset.rname); e.dataTransfer.effectAllowed = 'move';
  });
  rows.addEventListener('dragover', e => {
    const r = e.target.closest('.row'); if (!S.drag || !r || r.classList.contains('wip')) return;
    e.preventDefault(); $$('.row.droptarget', rows).forEach(x => x !== r && x.classList.remove('droptarget')); r.classList.add('droptarget');
  });
  rows.addEventListener('drop', e => {
    const r = e.target.closest('.row'); $$('.row.droptarget', rows).forEach(x => x.classList.remove('droptarget'));
    if (!S.drag || !r) return; e.preventDefault();
    const c = S.commits[+r.dataset.i], src = S.drag; S.drag = null;
    if (!c || c.wip) return;
    const pill = e.target.closest('.pill');
    const refs = S.refs.get(c.sha) || [];
    const ref = pill ? refs.find(x => x.name === pill.dataset.rname) : refs.find(x => x.type === 'local') || refs.find(x => x.type === 'remote');
    dropMenu(src, ref ? { type: ref.type, name: ref.name, sha: c.sha } : { type: 'commit', name: c.sha, sha: c.sha }, e.clientX, e.clientY);
  });
  const colOf = h => h.dataset.col || 'refs';
  const curW = k => k === 'refs' ? S.refsW : k === 'graph' ? graphWidth() : (S.colW[k] || $('.h-' + k).getBoundingClientRect().width);
  const setW = (k, w) => {
    const [lo, hi] = COL_LIMITS[k]; w = Math.round(Math.max(lo, Math.min(hi, w)));
    if (k === 'refs') S.refsW = w; else S.colW[k] = w;
  };
  $$('#graph-header .col-resize').forEach(h => {
    h.title = 'Arraste para ajustar a largura · duplo clique volta ao padrão';
    h.addEventListener('mousedown', e => {
      if (e.button !== 0) return;
      e.preventDefault(); e.stopPropagation();
      const k = colOf(h), x0 = e.clientX, w0 = curW(k), sign = h.classList.contains('left') ? -1 : 1;
      document.body.classList.add('resizing'); h.classList.add('active');
      let raf = 0;
      const mv = ev => {
        const before = curW(k);
        setW(k, w0 + sign * (ev.clientX - x0)); applyColWidths();
        // A mensagem do commit nunca fica com menos de 120px.
        if (curW(k) > before && $('.h-msg').getBoundingClientRect().width < 120) { setW(k, before); applyColWidths(); }
        if (!raf) raf = requestAnimationFrame(() => { raf = 0; rerenderRows(); });
      };
      const up = () => {
        document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up);
        document.body.classList.remove('resizing'); h.classList.remove('active');
        store.set('refsW', S.refsW); store.set('colW', S.colW);
      };
      document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
    });
    h.addEventListener('dblclick', e => {
      e.stopPropagation();
      const k = colOf(h);
      if (k === 'refs') S.refsW = 190; else delete S.colW[k];
      store.set('refsW', S.refsW); store.set('colW', S.colW);
      applyColWidths(); rerenderRows();
    });
  });
}

function runSearch(q, keep) {
  q = q.trim().toLowerCase();
  S.search.q = q;
  if (!q) { S.search = { q: '', hits: [], set: null, cur: -1 }; updateSearchCount(); rerenderRows(); return; }
  const hits = [];
  S.commits.forEach((c, i) => {
    if (c.wip) return;
    if (c.subject.toLowerCase().includes(q) || c.author.toLowerCase().includes(q) || c.email.toLowerCase().includes(q) ||
        c.sha.startsWith(q) || (S.refs.get(c.sha) || []).some(r => r.name.toLowerCase().includes(q))) hits.push(i);
  });
  const prev = keep ? S.search.hits[S.search.cur] : null;
  S.search.hits = hits; S.search.set = new Set(hits);
  S.search.cur = keep && prev != null && hits.includes(prev) ? hits.indexOf(prev) : (hits.length ? 0 : -1);
  updateSearchCount();
  if (!keep) { rerenderRows(); if (hits.length) jumpHit(0); }
}
function jumpHit(k) {
  const n = S.search.hits.length; if (!n) return;
  S.search.cur = ((k % n) + n) % n;
  selectCommit(S.commits[S.search.hits[S.search.cur]].sha);
  updateSearchCount();
}
function updateSearchCount() {
  const s = S.search;
  $('#search-count').textContent = s.q ? (s.hits.length ? `${s.cur + 1}/${s.hits.length}` : '0') : '';
}

const stashBySha = sha => S.state?.stashes.find(s => s.sha === sha);
function showDetail(sha) {
  if (!sha) return;
  if (sha === 'WIP') return renderWip(true);
  loadCommitDetail(sha);
}

async function loadCommitDetail(sha) {
  S.detailMode = 'commit';
  const el = $('#detail');
  let d = S.detailCache.get(sha);
  if (!d) {
    el.innerHTML = '<div class="d-loading">Carregando…</div>';
    try { d = await rget('commit', { sha }); }
    catch (e) { if (S.selected === sha) { el.innerHTML = ''; el.append(h('div', { class: 'd-error' }, e.message)); } return; }
    S.detailCache.set(sha, d);
    if (S.detailCache.size > 400) S.detailCache.delete(S.detailCache.keys().next().value);
  }
  if (S.selected !== sha) return;
  renderCommitDetail(d, stashBySha(sha));
}

function statusBadge(s) {
  const map = { M: ['pencil', 'modificado'], A: ['plus', 'adicionado'], D: ['minus', 'excluído'], R: ['arrow-right', 'renomeado'], C: ['copy', 'copiado'],
    T: ['pencil', 'tipo alterado'], U: ['alert', 'em conflito'], '?': ['plus', 'novo (não rastreado)'] };
  const [ic, t] = map[s] || ['file', s];
  return `<span class="fst st-${s === '?' ? 'A' : esc(s)}" title="${t}">${icon(ic, 14)}</span>`;
}
function pathHtml(p, old, nameOnly) {
  const i = p.lastIndexOf('/');
  const dir = nameOnly || i < 0 ? '' : p.slice(0, i);
  return `<span class="fpath">${dir ? `<span class="fdir">${esc(dir)}</span><span class="fsep">/</span>` : ''}<span class="fname">${esc(p.slice(i + 1))}</span>${
    old && old !== p ? `<span class="fold">&nbsp;← ${esc(old)}</span>` : ''}</span>`;
}

// ---- lista de arquivos: por caminho ou em árvore, com ordenação (vale para o WIP e para os commits)
S.treeClosed = new Set(store.get('treeClosed', []));
const fileBase = p => p.slice(p.lastIndexOf('/') + 1);
const STATUS_ORDER = { U: 0, M: 1, T: 1, R: 2, C: 2, A: 3, '?': 3, D: 4 };
function sortFiles(files) {
  const by = settings.fileSort, cmp = (a, b) => a.localeCompare(b, 'pt-BR', { numeric: true, sensitivity: 'base' });
  return [...files].sort((a, b) => by === 'name' ? cmp(fileBase(a.path), fileBase(b.path)) || cmp(a.path, b.path)
    : by === 'status' ? (STATUS_ORDER[a.status] ?? 9) - (STATUS_ORDER[b.status] ?? 9) || cmp(a.path, b.path) : cmp(a.path, b.path));
}
function fileListHtml(files, rowFn, scope, dirActs = '') {
  if (settings.fileView !== 'tree') return sortFiles(files).map(f => rowFn(f, 0, false)).join('');
  const root = { dirs: new Map(), files: [] };
  for (const f of files) {
    let n = root;
    for (const d of f.path.split('/').slice(0, -1)) { if (!n.dirs.has(d)) n.dirs.set(d, { dirs: new Map(), files: [] }); n = n.dirs.get(d); }
    n.files.push(f);
  }
  const count = n => n.files.length + [...n.dirs.values()].reduce((a, c) => a + count(c), 0);
  const walk = (node, prefix, depth) => {
    let out = '';
    for (let [name, child] of [...node.dirs].sort(([a], [b]) => a.localeCompare(b, 'pt-BR', { numeric: true }))) {
      let full = prefix + name;
      while (!child.files.length && child.dirs.size === 1) { const [n2, c2] = [...child.dirs][0]; name += '/' + n2; full += '/' + n2; child = c2; }
      const key = `${scope}:${full}`, closed = S.treeClosed.has(key);
      out += `<div class="frow fdirrow${closed ? ' closed' : ''}" data-tdir="${esc(full)}" data-tkey="${esc(key)}" style="--depth:${depth}" title="${esc(full)}">` +
        `<span class="tcaret">${icon('caret-down', 13)}</span><span class="tfolder">${icon('folder', 14)}</span>` +
        `<span class="fpath"><span class="fname">${esc(name)}</span></span><span class="tcount">${count(child)}</span>${dirActs ? `<span class="facts">${dirActs}</span>` : ''}</div>`;
      if (!closed) out += walk(child, full + '/', depth + 1);
    }
    return out + sortFiles(node.files).map(f => rowFn(f, depth, true)).join('');
  };
  return walk(root, '', 0);
}
function fileTools() {
  const seg = (v, ic, label) => h('button', { class: 'seg-btn' + (settings.fileView === v ? ' on' : ''), title: label === 'Árvore' ? 'Agrupar por pastas' : 'Lista com o caminho completo',
    html: `${icon(ic, 14)}<span>${label}</span>`, onclick: () => setFileView({ fileView: v }) });
  const sortLabel = { path: 'Ordenar por caminho', name: 'Ordenar por nome do arquivo', status: 'Ordenar por tipo de alteração' };
  return h('div', { class: 'file-tools' },
    h('button', { class: 'icon-btn sm', title: `${sortLabel[settings.fileSort]} (clique para mudar)`, html: icon('sort', 16), onclick: e => {
      const r = e.currentTarget.getBoundingClientRect();
      showMenu(r.left, r.bottom + 4, [{ header: 'Ordenar arquivos' }, ...Object.entries(sortLabel).map(([v, l]) =>
        ({ label: l.replace('Ordenar por ', 'Por '), icon: settings.fileSort === v ? 'check' : null, action: () => setFileView({ fileSort: v }) }))]);
    } }),
    h('div', { class: 'seg' }, seg('path', 'list', 'Caminho'), seg('tree', 'tree', 'Árvore')));
}
function setFileView(patch) {
  Object.assign(settings, patch); saveSettings();
  if (!S.state) return;
  if (S.selected === 'WIP') renderWip(true); else if (S.selected) showDetail(S.selected);
}
function toggleTreeDir(key) {
  if (S.treeClosed.has(key)) S.treeClosed.delete(key); else S.treeClosed.add(key);
  store.set('treeClosed', [...S.treeClosed].slice(-500));
  if (S.selected === 'WIP') renderWip(); else if (S.selected) showDetail(S.selected);
}

function renderCommitDetail(d, stash) {
  const el = $('#detail'); el.innerHTML = ''; el.scrollTop = 0;
  const lines = d.message.split('\n');
  const summary = lines[0] || '(sem mensagem)';
  const body = lines.slice(1).join('\n').replace(/^\s*\n/, '').trimEnd();
  const i = S.index.get(d.sha);
  const color = i != null ? laneColor(S.rows[i].color) : '#6f7684';
  const refs = S.refs.get(d.sha) || [];
  const top = h('div', { class: 'd-top' },
    h('div', { class: 'd-shaline' },
      h('span', { class: 'muted' }, stash ? 'stash:' : 'commit:'),
      h('code', { class: 'd-sha', title: 'Copiar SHA completo', onclick: () => copy(d.sha, 'SHA copiado') }, d.sha.slice(0, 7)),
      h('button', { class: 'icon-btn sm', title: 'Copiar SHA', html: icon('copy', 13), onclick: () => copy(d.sha, 'SHA copiado') }),
      d.parents.length ? h('span', { class: 'd-parents' }, d.parents.length > 1 ? 'pais:' : 'pai:',
        d.parents.map(p => h('a', { class: 'sha-link', title: p, onclick: () => selectCommit(p) }, p.slice(0, 7)))) : h('span', { class: 'd-parents' }, 'commit raiz')),
    refs.length ? h('div', { class: 'd-refs', html: refs.map(r => pillHtml(r, color)).join('') }) : null,
    stash ? h('div', { class: 'd-actions' },
      h('button', { class: 'btn sm primary', onclick: () => stashOp('apply', stash) }, 'Aplicar'),
      h('button', { class: 'btn sm', onclick: () => stashOp('pop', stash) }, 'Aplicar e remover (pop)'),
      h('button', { class: 'btn sm danger-ghost', onclick: () => stashOp('drop', stash) }, 'Excluir')) : null);
  const msg = h('div', { class: 'd-msg' }, h('div', { class: 'd-summary' }, summary), body ? h('div', { class: 'd-body' }, body) : null);
  const who = h('div', { class: 'd-who' }, avatar(d.author, d.email),
    h('div', null,
      h('div', { class: 'd-name' }, d.author, ' ', h('span', { class: 'muted sm' }, `<${d.email}>`)),
      h('div', { class: 'muted sm', title: fmtDate(d.authorTime) }, `${stash ? 'guardado' : 'autor'} ${relTime(d.authorTime)} · ${fmtDate(d.authorTime)}`),
      (d.committer !== d.author || Math.abs(d.commitTime - d.authorTime) > 120)
        ? h('div', { class: 'muted sm' }, `commit por ${d.committer} ${relTime(d.commitTime)}`) : null));
  const adds = d.files.reduce((a, f) => a + (f.add || 0), 0), dels = d.files.reduce((a, f) => a + (f.del || 0), 0);
  const fh = h('div', { class: 'files-head' }, `${d.files.length} arquivo${d.files.length === 1 ? '' : 's'}`,
    h('span', { class: 'n-add' }, `+${adds}`), h('span', { class: 'n-del' }, `−${dels}`),
    d.parents.length > 1 ? h('span', { class: 'muted', style: { textTransform: 'none', letterSpacing: 0, fontWeight: 400 } }, '(comparado ao 1º pai)') : null);
  const fl = h('div', { class: 'flist' });
  fl.innerHTML = fileListHtml(d.files, (f, depth, nameOnly) => {
    const active = S.diff?.mode === 'commit' && S.diff.sha === d.sha && S.diff.path === f.path ? ' active' : '';
    const nums = f.binary ? '<span class="muted">bin</span>' : `<span class="a">+${f.add}</span><span class="d">−${f.del}</span>`;
    return `<div class="frow${active}" data-sha="${d.sha}" data-path="${esc(f.path)}"${f.oldPath ? ` data-old="${esc(f.oldPath)}"` : ''} data-status="${esc(f.status)}" style="--depth:${depth}" title="${esc(f.path)}">${statusBadge(f.status)}${pathHtml(f.path, f.oldPath, nameOnly)}<span class="fnum">${nums}</span></div>`;
  }, 'commit') + (d.truncated ? '<div class="empty muted" style="padding:6px 16px">(lista truncada)</div>' : '');
  if (!d.files.length) fl.innerHTML = '<div class="d-loading">Nenhum arquivo alterado.</div>';
  el.append(top, msg, who, fh, d.files.length ? fileTools() : null, fl);
}

function draft() {
  if (!S.drafts[S.repo]) S.drafts[S.repo] = store.get('draft:' + S.repo, { summary: '', body: '' });
  return S.drafts[S.repo];
}
function saveDraft() { store.set('draft:' + S.repo, draft()); }

const secClosed = store.get('secClosed', {});
function buildWip() {
  const el = $('#detail'); el.innerHTML = ''; el.scrollTop = 0;
  const d = draft();
  const sec = (id, title, btn, cls = '') => h('section', { class: 'stage-sec ' + cls + (secClosed[id] ? ' closed' : ''), id },
    h('header', null,
      h('button', { class: 'sec-toggle', type: 'button', title: 'Recolher/expandir', onclick: () => {
        secClosed[id] = !secClosed[id]; store.set('secClosed', secClosed); $('#' + id).classList.toggle('closed', !!secClosed[id]);
      } }, h('span', { class: 'tcaret', html: icon('caret-down', 14) }), h('span', { class: 'sec-title' }, title), h('span', { class: 'count' })),
      btn ? h('button', { class: 'btn xs ' + (btn.cls || ''), onclick: btn.fn }, btn.label) : null),
    h('div', { class: 'flist' }));
  const summary = h('input', { type: 'text', id: 'cb-summary', placeholder: 'Resumo do commit', maxlength: 500, spellcheck: 'true', value: d.summary });
  const bodyTa = h('textarea', { id: 'cb-body', placeholder: 'Descrição (opcional)', rows: 3, spellcheck: 'true' });
  bodyTa.value = d.body;
  const bodyH = store.get('cbBodyH', 0); if (bodyH) bodyTa.style.height = bodyH + 'px';
  const amend = h('input', { type: 'checkbox', id: 'cb-amend' }); amend.checked = S.amend;
  const grip = h('div', { class: 'wip-grip', title: 'Arraste para dar mais espaço aos arquivos ou à mensagem' }, h('span'));
  el.append(h('div', { class: 'wip-panel' },
    h('div', { class: 'wip-head' },
      h('button', { class: 'btn icon danger-outline', title: 'Descartar TODAS as alterações…', html: icon('trash', 16), onclick: discardAll }),
      h('div', { class: 'wip-title', id: 'wip-title' }),
      h('button', { class: 'icon-btn', title: 'Guardar tudo num stash…', html: icon('stash', 16), onclick: () => stashDialog() })),
    fileTools(),
    h('div', { class: 'wip-sections' },
      sec('sec-conflicts', 'Conflitos', null, 'conflict'),
      sec('sec-unstaged', 'Não preparados', { label: 'Preparar tudo', cls: 'stage-all', fn: () => act('Preparando tudo…', () => rpost('stage-all')) }),
      sec('sec-staged', 'Preparados', { label: 'Remover tudo', fn: () => act('Removendo do stage…', () => rpost('unstage-all')) })),
    h('div', { class: 'commit-box' },
      grip,
      h('label', { class: 'check cb-amend', title: 'Substitui o último commit (git commit --amend)' }, amend, 'Emendar o último commit'),
      h('div', { class: 'cb-msg' },
        h('div', { class: 'cb-summary-wrap' }, summary, h('span', { id: 'cb-count' })),
        bodyTa),
      h('button', { class: 'btn primary block cb-btn', id: 'cb-commit', onclick: doCommit }, 'Commit'),
      h('div', { id: 'cb-hint', class: 'muted sm' }))));
  grip.addEventListener('mousedown', e => {
    e.preventDefault();
    const y0 = e.clientY, h0 = bodyTa.getBoundingClientRect().height;
    const mv = ev => { bodyTa.style.height = Math.max(44, Math.min(innerHeight * 0.6, h0 + (y0 - ev.clientY))) + 'px'; };
    const up = () => { document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up); document.body.classList.remove('resizing-v'); store.set('cbBodyH', Math.round(bodyTa.getBoundingClientRect().height)); };
    document.body.classList.add('resizing-v');
    document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
  });
  const onInput = () => { const dd = draft(); dd.summary = summary.value; dd.body = bodyTa.value; saveDraft(); updateCommitButton(); };
  summary.addEventListener('input', onInput); bodyTa.addEventListener('input', onInput);
  const ctrlEnter = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); doCommit(); } };
  summary.addEventListener('keydown', e => { ctrlEnter(e); if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey) { e.preventDefault(); bodyTa.focus(); } });
  bodyTa.addEventListener('keydown', ctrlEnter);
  amend.addEventListener('change', async () => {
    S.amend = amend.checked;
    if (amend.checked && !summary.value.trim() && !bodyTa.value.trim()) {
      try {
        const r = await rget('last-message');
        const [s1, ...rest] = r.message.split('\n');
        summary.value = s1 || ''; bodyTa.value = rest.join('\n').replace(/^\s*\n/, '');
        onInput();
      } catch (e) { toastError(e); }
    }
    updateCommitButton();
  });
}

function wipRowHtml(f, kind, depth = 0, nameOnly = false) {
  const active = S.diff?.mode === 'wip' && S.diff.kind === kind && S.diff.path === f.path ? ' active' : '';
  let acts = '';
  if (kind === 'unstaged' || kind === 'untracked')
    acts = `<button class="icon-btn discard" data-fact="discard" title="${kind === 'untracked' ? 'Excluir arquivo' : 'Descartar alterações'}">${icon('trash', 13)}</button><button class="icon-btn stage" data-fact="stage" title="Preparar (stage)">${icon('plus', 15)}</button>`;
  else if (kind === 'staged') acts = `<button class="icon-btn discard" data-fact="unstage" title="Remover do stage">${icon('minus', 15)}</button>`;
  else if (kind === 'conflicted') acts = `<button class="icon-btn stage" data-fact="resolved" title="Marcar como resolvido">${icon('check', 14)}</button>`;
  return `<div class="frow${active}" data-kind="${kind}" data-path="${esc(f.path)}"${f.oldPath ? ` data-old="${esc(f.oldPath)}"` : ''} data-status="${esc(f.status)}" style="--depth:${depth}" title="${esc(f.path)}">${statusBadge(f.status)}${pathHtml(f.path, f.oldPath, nameOnly)}<span class="facts">${acts}</span></div>`;
}
const DIR_ACTS = {
  unstaged: `<button class="icon-btn stage" data-dact="stage" title="Preparar a pasta inteira">${icon('plus', 15)}</button>`,
  staged: `<button class="icon-btn discard" data-dact="unstage" title="Remover a pasta do stage">${icon('minus', 15)}</button>`,
};

function renderWip(full) {
  const el = $('#detail');
  S.detailMode = 'wip';
  if (full || !el.querySelector(':scope > .wip-panel')) buildWip();
  const st = S.state, s = st.status;
  const fill = (id, files, kind, emptyMsg) => {
    const sec = $('#' + id);
    sec.querySelector('.count').textContent = `(${files.length})`;
    sec.querySelector('.flist').dataset.kind = kind;
    sec.querySelector('.flist').innerHTML = files.length
      ? fileListHtml(files, (f, depth, nameOnly) => wipRowHtml(f, f.untracked ? 'untracked' : kind, depth, nameOnly), kind, DIR_ACTS[kind] || '')
      : `<div class="empty">${emptyMsg}</div>`;
    const btn = sec.querySelector('header .btn'); if (btn) btn.disabled = !files.length;
  };
  fill('sec-conflicts', s.conflicted, 'conflicted', '');
  $('#sec-conflicts').hidden = !s.conflicted.length;
  fill('sec-unstaged', s.unstaged, 'unstaged', 'Nenhuma alteração pendente');
  fill('sec-staged', s.staged, 'staged', 'Nada preparado — clique no + dos arquivos');
  const where = st.head.branch || (st.head.sha ? 'HEAD destacado' : 'repositório vazio');
  const title = $('#wip-title');
  title.innerHTML = `<span class="wt-n">${S.wipCount} ${S.wipCount === 1 ? 'alteração' : 'alterações'} em</span><span class="wt-branch" title="${esc(where)}">${esc(where)}</span>` +
    (s.truncated ? '<span class="muted sm">(lista truncada)</span>' : '');
  if (st.operation && st.opInfo.message && S.opPrefilled !== st.operation) {
    const sm = $('#cb-summary'), bd = $('#cb-body');
    if (!sm.value.trim()) {
      const [first, ...rest] = st.opInfo.message.split('\n');
      sm.value = first; bd.value = rest.join('\n').replace(/^\s*\n/, '');
    }
    S.opPrefilled = st.operation;
  }
  updateCommitButton();
}

function updateCommitButton() {
  const btn = $('#cb-commit'); if (!btn || !S.state) return;
  const st = S.state, s = st.status, op = st.operation;
  const sm = $('#cb-summary'), summary = sm.value.trim(), amend = $('#cb-amend').checked;
  const left = 72 - sm.value.length, cnt = $('#cb-count');
  cnt.textContent = left; cnt.classList.toggle('over', left < 0);
  cnt.title = left < 0 ? 'Resumos com mais de 72 caracteres ficam cortados em várias ferramentas' : 'Caracteres restantes (recomendado até 72)';
  const n = s.staged.length;
  let label, enabled, hint = '', mode = 'commit';
  if (s.conflicted.length) { label = 'Resolva os conflitos primeiro'; enabled = false; hint = `${s.conflicted.length} arquivo(s) em conflito.`; }
  else if (op && op !== 'merge') { label = `Continuar ${OP_NAMES[op] || op}`; enabled = true; mode = 'continue'; hint = 'Prepare os arquivos resolvidos e continue.'; }
  else if (op === 'merge') { label = 'Concluir merge (commit)'; enabled = !!summary; }
  else if (amend) { label = 'Emendar o último commit'; enabled = !!summary; }
  else if (!n) { label = 'Prepare arquivos para commitar'; enabled = false; hint = s.unstaged.length ? 'Use “Preparar tudo” ou o + de cada arquivo (ou prepare trechos no diff).' : ''; }
  else { label = `Commit de ${n} arquivo${n > 1 ? 's' : ''}`; enabled = !!summary; hint = summary ? `${MOD}+Enter para commitar` : 'Escreva um resumo para o commit.'; }
  btn.textContent = label; btn.disabled = !enabled; btn.dataset.mode = mode;
  $('#cb-hint').textContent = hint;
}

async function doCommit() {
  const btn = $('#cb-commit'); if (!btn || btn.disabled) return;
  if (btn.dataset.mode === 'continue') return opAction('continue');
  const summary = $('#cb-summary').value.trim(), body = $('#cb-body').value.trimEnd();
  const amend = $('#cb-amend').checked;
  if (amend && !await confirmDialog({ title: 'Emendar o último commit?', message: 'O último commit será substituído (novo SHA). Se ele já foi enviado ao remoto, você vai precisar de force push.', okText: 'Emendar' })) return;
  if (!await identityCheck()) return;
  const message = body.trim() ? `${summary}\n\n${body}` : summary;
  const ok = await act(amend ? 'Emendando commit…' : 'Criando commit…', () => rpost('commit', { message, amend }), { success: amend ? 'Commit emendado.' : 'Commit criado.' });
  if (ok) {
    const d = draft(); d.summary = ''; d.body = ''; saveDraft(); S.amend = false; S.opPrefilled = null;
    if ($('#cb-summary')) { $('#cb-summary').value = ''; $('#cb-body').value = ''; $('#cb-amend').checked = false; updateCommitButton(); }
  }
}

const stageFiles = paths => act('Preparando…', () => rpost('stage', { paths }));
const unstageFiles = paths => act('Removendo do stage…', () => rpost('unstage', { paths }));

async function fileAction(a, kind, path) {
  if (a === 'stage') return stageFiles([path]);
  if (a === 'unstage') return unstageFiles([path]);
  if (a === 'resolved') return resolveConflict(path, 'resolved');
  if (a === 'discard') {
    const untracked = kind === 'untracked';
    const ok = await confirmDialog({ title: untracked ? 'Excluir arquivo?' : 'Descartar alterações?', danger: true, okText: untracked ? 'Excluir' : 'Descartar',
      message: untracked ? `O arquivo novo ${b(path)} será <b>apagado do disco</b>. Não dá para desfazer.` : `As alterações não preparadas em ${b(path)} serão perdidas. Não dá para desfazer.` });
    if (!ok) return;
    return act('Descartando…', () => rpost('discard', untracked ? { untracked: [path] } : { paths: [path] }));
  }
}

async function discardAll() {
  if (!await confirmDialog({ title: 'Descartar TODAS as alterações?', danger: true, okText: 'Descartar tudo',
    message: 'Isso apaga <b>permanentemente</b> todas as alterações não commitadas — <b>inclusive arquivos novos não rastreados</b>.<br><br>Se quiser guardar para depois, use <b>Stash</b>.' })) return;
  await act('Descartando tudo…', () => rpost('discard-all'), { success: 'Alterações descartadas.' });
}

function initDetail() {
  const el = $('#detail');
  el.addEventListener('click', e => {
    const row = e.target.closest('.frow'); if (!row) return;
    if (row.dataset.tdir != null) {
      const dact = e.target.closest('[data-dact]');
      if (!dact) return toggleTreeDir(row.dataset.tkey);
      e.stopPropagation();
      const kind = row.closest('.flist')?.dataset.kind, prefix = row.dataset.tdir + '/';
      const paths = (S.state.status[kind] || []).map(f => f.path).filter(p => p.startsWith(prefix));
      return dact.dataset.dact === 'stage' ? stageFiles(paths) : unstageFiles(paths);
    }
    const fact = e.target.closest('[data-fact]');
    if (row.dataset.kind) {
      if (fact) { e.stopPropagation(); return fileAction(fact.dataset.fact, row.dataset.kind, row.dataset.path); }
      return openDiff({ mode: 'wip', kind: row.dataset.kind, path: row.dataset.path, oldPath: row.dataset.old, status: row.dataset.status });
    }
    if (row.dataset.sha) openDiff({ mode: 'commit', sha: row.dataset.sha, path: row.dataset.path, oldPath: row.dataset.old, status: row.dataset.status });
  });
  el.addEventListener('dblclick', e => {
    const row = e.target.closest('.frow'); if (!row || !row.dataset.kind || e.target.closest('[data-fact], [data-dact]')) return;
    const k = row.dataset.kind;
    if (k === 'unstaged' || k === 'untracked') stageFiles([row.dataset.path]);
    else if (k === 'staged') unstageFiles([row.dataset.path]);
  });
  el.addEventListener('contextmenu', e => {
    const row = e.target.closest('.frow'); if (!row || row.dataset.tdir != null) return;
    e.preventDefault();
    fileMenu(e.clientX, e.clientY, row.dataset);
  });
}

function fileMenu(x, y, ds) {
  const { kind, path, sha } = ds;
  const items = [{ header: path }, { label: 'Ver diff', icon: 'file', action: () => openDiff(kind ? { mode: 'wip', kind, path, oldPath: ds.old, status: ds.status } : { mode: 'commit', sha, path, oldPath: ds.old, status: ds.status }) }];
  if (kind === 'unstaged' || kind === 'untracked') items.push({ label: 'Preparar (stage)', icon: 'plus', action: () => stageFiles([path]) }, { label: kind === 'untracked' ? 'Excluir arquivo…' : 'Descartar alterações…', icon: 'trash', danger: true, action: () => fileAction('discard', kind, path) });
  if (kind === 'staged') items.push({ label: 'Remover do stage', icon: 'minus', action: () => unstageFiles([path]) });
  if (kind === 'conflicted') items.push({ label: 'Usar versão HEAD (ours)', action: () => resolveConflict(path, 'ours') }, { label: 'Usar versão incoming (theirs)', action: () => resolveConflict(path, 'theirs') }, { label: 'Marcar como resolvido', icon: 'check', action: () => resolveConflict(path, 'resolved') });
  if (kind === 'untracked') items.push('-', ...ignoreItems(path));
  items.push('-');
  if (kind !== 'untracked') items.push({ label: 'Histórico do arquivo', icon: 'history', action: () => fileHistory(path) });
  if (kind !== 'untracked' && kind !== 'conflicted' && ds.status !== 'D')
    items.push({ label: 'Blame — quem alterou cada linha', icon: 'blame', action: () => openBlame(path, kind ? '' : sha) });
  items.push({ label: 'Abrir arquivo', icon: 'external', action: () => rpost('reveal', { path, open: true }).catch(toastError) },
    { label: 'Mostrar na pasta', icon: 'folder', action: () => rpost('reveal', { path }).catch(toastError) },
    { label: 'Copiar caminho', icon: 'copy', action: () => copy(path) });
  showMenu(x, y, items);
}

const KIND_LABEL = { unstaged: 'não preparado', staged: 'preparado', untracked: 'arquivo novo', conflicted: 'em conflito' };
const IMG_RE = /\.(png|jpe?g|gif|webp|bmp|ico|avif)$/i;

async function openDiff(spec) {
  revokeUrls();
  S.diff = { ...spec, sel: new Set(), anchor: null, urls: [] };
  $('#graph-view').hidden = true; $('#diff-view').hidden = false;
  markActiveFiles();
  await loadDiff(false);
}
function closeDiff(silent) {
  revokeUrls();
  S.diff = null;
  $('#diff-view').hidden = true; $('#graph-view').hidden = false;
  if (!silent) { markActiveFiles(); rerenderRows(); if (S.selected) scrollToSha(S.selected); }
}
function revokeUrls() { for (const u of S.diff?.urls || []) URL.revokeObjectURL(u); }
function markActiveFiles() {
  for (const r of $$('#detail .frow')) {
    const d = S.diff;
    const on = !!d && r.dataset.path === d.path && (d.mode === 'wip' ? r.dataset.kind === d.kind : r.dataset.sha === d.sha);
    r.classList.toggle('active', on);
  }
}

async function syncDiffWithState() {
  const d = S.diff; if (!d || d.mode !== 'wip') return;
  const s = S.state.status;
  const find = k => k === 'staged' ? s.staged.find(f => f.path === d.path)
    : k === 'conflicted' ? s.conflicted.find(f => f.path === d.path)
    : s.unstaged.find(f => f.path === d.path && !!f.untracked === (k === 'untracked'));
  let f = find(d.kind);
  if (!f) for (const k of ['unstaged', 'staged', 'untracked', 'conflicted']) { f = find(k); if (f) { d.kind = k; break; } }
  if (!f) { closeDiff(); return; }
  d.status = f.status; d.oldPath = f.oldPath;
  markActiveFiles();
  await loadDiff(true);
}

async function loadDiff(keepScroll) {
  const d = S.diff; if (!d) return;
  const token = (d.token = {});
  const body = $('#diff-body'), scroll = keepScroll ? body.scrollTop : 0;
  renderDiffHeader();
  if (!keepScroll) body.innerHTML = '<div class="diff-note">Carregando diff…</div>';
  try {
    const ctx = settings.diffCtx;
    let res;
    if (d.kind === 'conflicted') res = await rget('conflict-file', { path: d.path });
    else if (d.mode === 'commit') res = await rget('diff', { sha: d.sha, path: d.path, oldPath: d.oldPath, context: ctx });
    else res = await rget('wipdiff', { kind: d.kind, path: d.path, oldPath: d.oldPath, context: ctx });
    if (S.diff !== d || d.token !== token) return;
    d.res = res;
    if (d.kind === 'conflicted') renderConflict();
    else { d.files = parseDiff(res.diff || ''); d.sel = new Set(); renderDiffBody(); }
    body.scrollTop = scroll;
  } catch (e) {
    if (S.diff !== d) return;
    body.innerHTML = ''; body.append(h('div', { class: 'd-error' }, e.message, e.detail ? h('pre', { class: 'toast-detail' }, e.detail) : null));
  }
}

function renderDiffHeader() {
  const d = S.diff, hd = $('#diff-head'); hd.innerHTML = '';
  const i = d.path.lastIndexOf('/');
  const where = d.mode === 'commit' ? `commit ${d.sha.slice(0, 7)}` : KIND_LABEL[d.kind];
  const btn = (label, ic, fn, cls = '') => h('button', { class: 'btn sm ' + cls, onclick: fn, html: (ic ? icon(ic, 13) : '') + esc(label) });
  const ib = (ic, title, fn) => h('button', { class: 'icon-btn', title, html: icon(ic, 16), onclick: fn });
  const tools = h('div', { class: 'dh-tools' });
  if (d.kind !== 'conflicted') {
    const seg = h('div', { class: 'seg' },
      h('button', { class: settings.diffView === 'unified' ? 'on' : '', title: 'Diff unificado (permite selecionar linhas)', onclick: () => { settings.diffView = 'unified'; saveSettings(); renderDiffHeader(); renderDiffBody(); } }, 'Unificado'),
      h('button', { class: settings.diffView === 'split' ? 'on' : '', title: 'Lado a lado', onclick: () => { settings.diffView = 'split'; saveSettings(); renderDiffHeader(); renderDiffBody(); } }, 'Lado a lado'));
    const setCtx = n => { settings.diffCtx = n; saveSettings(); loadDiff(true); };
    const ctx = h('span', { class: 'ctx-ctl', title: 'Linhas de contexto ao redor das alterações' },
      h('button', { class: 'icon-btn xs', html: icon('minus', 12), onclick: () => setCtx(Math.max(0, settings.diffCtx - (settings.diffCtx > 10 ? 10 : 1))) }),
      h('span', null, `${settings.diffCtx >= 99999 ? 'arquivo todo' : settings.diffCtx + ' linhas'}`),
      h('button', { class: 'icon-btn xs', html: icon('plus', 12), onclick: () => setCtx(settings.diffCtx >= 10 ? settings.diffCtx + 10 : settings.diffCtx + 1) }),
      h('button', { class: 'btn xs ghost', title: 'Mostrar o arquivo inteiro', onclick: () => setCtx(settings.diffCtx >= 99999 ? 3 : 99999) }, settings.diffCtx >= 99999 ? 'contexto' : 'tudo'));
    tools.append(seg, ctx);
  }
  if (d.mode === 'wip') {
    if (d.kind === 'unstaged' || d.kind === 'untracked')
      tools.append(btn('Preparar arquivo', 'plus', () => stageFiles([d.path]), 'primary'), btn(d.kind === 'untracked' ? 'Excluir' : 'Descartar', 'trash', () => fileAction('discard', d.kind, d.path), 'danger-ghost'));
    else if (d.kind === 'staged') tools.append(btn('Remover do stage', 'minus', () => unstageFiles([d.path])));
    else if (d.kind === 'conflicted')
      tools.append(btn('Usar HEAD (ours)', null, () => resolveConflict(d.path, 'ours')), btn('Usar incoming (theirs)', null, () => resolveConflict(d.path, 'theirs')),
        btn('Marcar resolvido', 'check', () => resolveConflict(d.path, 'resolved'), 'primary'));
  }
  if (!(d.mode === 'wip' && d.kind === 'untracked')) tools.append(ib('history', 'Histórico do arquivo', () => fileHistory(d.path)));
  if (!(d.mode === 'wip' && (d.kind === 'untracked' || d.kind === 'conflicted')) && d.status !== 'D')
    tools.append(ib('blame', 'Blame — quem alterou cada linha', () => openBlame(d.path, d.mode === 'commit' ? d.sha : '')));
  tools.append(ib('external', 'Abrir arquivo no programa padrão', () => rpost('reveal', { path: d.path, open: true }).catch(toastError)), ib('x', 'Fechar (Esc)', () => closeDiff()));
  hd.append(h('div', { class: 'dh-file' }, h('span', { html: statusBadge(d.status || 'M') }),
    h('span', { class: 'dh-path', title: d.path, html: `<span class="fdir">${esc(d.path.slice(0, i + 1))}</span><b>${esc(d.path.slice(i + 1))}</b>${d.oldPath && d.oldPath !== d.path ? ` <span class="muted">← ${esc(d.oldPath)}</span>` : ''}` }),
    h('span', { class: 'dh-where' }, where)), tools);
}

function parseDiff(text) {
  const files = [];
  let f = null, hk = null;
  const lines = text.split('\n');
  if (lines.length && lines[lines.length - 1] === '') lines.pop();
  for (const raw of lines) {
    if (raw.startsWith('diff ')) { f = { header: [raw], hunks: [], binary: false }; files.push(f); hk = null; continue; }
    if (!f) continue;
    if (raw.startsWith('@@')) {
      const m = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$/.exec(raw);
      if (m) {
        hk = { oldStart: +m[1], oldCount: m[2] == null ? 1 : +m[2], newStart: +m[3], newCount: m[4] == null ? 1 : +m[4], ctx: m[5].trim(), lines: [] };
        hk._o = hk.oldStart; hk._n = hk.newStart; f.hunks.push(hk);
        continue;
      }
    }
    if (hk) {
      const t = raw[0];
      if (t === '+') hk.lines.push({ t, s: raw.slice(1), raw, n: hk._n++ });
      else if (t === '-') hk.lines.push({ t, s: raw.slice(1), raw, o: hk._o++ });
      else if (t === ' ' || raw === '') hk.lines.push({ t: ' ', s: raw.slice(1), raw: raw || ' ', o: hk._o++, n: hk._n++ });
      else if (t === '\\') hk.lines.push({ t: '\\', s: raw.slice(2), raw });
      else { hk = null; f.header.push(raw); }
      continue;
    }
    f.header.push(raw);
    if (/^Binary files|^GIT binary patch/.test(raw)) f.binary = true;
  }
  for (const x of files) {
    x.isNew = x.header.some(l => l.startsWith('new file mode'));
    x.isDeleted = x.header.some(l => l.startsWith('deleted file mode'));
    x.modeChange = x.header.filter(l => /^(old|new) mode/.test(l)).join(' → ').replace(/(old|new) mode /g, '');
  }
  return files;
}

function wordHl(hk) {
  if (hk._hl) return hk._hl;
  const hl = new Array(hk.lines.length), L = hk.lines;
  let i = 0;
  while (i < L.length) {
    if (L[i].t !== '-') { i++; continue; }
    const ds = [], as = [];
    while (i < L.length && (L[i].t === '-' || L[i].t === '\\')) { if (L[i].t === '-') ds.push(i); i++; }
    while (i < L.length && (L[i].t === '+' || L[i].t === '\\')) { if (L[i].t === '+') as.push(i); i++; }
    for (let k = 0; k < Math.min(ds.length, as.length); k++) {
      const a = L[ds[k]].s, c = L[as[k]].s;
      if (a.length > 2000 || c.length > 2000) continue;
      let p = 0; const mx = Math.min(a.length, c.length);
      while (p < mx && a[p] === c[p]) p++;
      let s = 0;
      while (s < mx - p && a[a.length - 1 - s] === c[c.length - 1 - s]) s++;
      if (p + s < 2) continue;
      hl[ds[k]] = [p, a.length - s]; hl[as[k]] = [p, c.length - s];
    }
  }
  return (hk._hl = hl);
}
function codeHtml(s, r) {
  if (!r || r[1] <= r[0]) return esc(s);
  return esc(s.slice(0, r[0])) + '<span class="wd">' + esc(s.slice(r[0], r[1])) + '</span>' + esc(s.slice(r[1]));
}

function renderDiffBody() {
  const d = S.diff, body = $('#diff-body');
  if (!d.files) return;
  const canAct = d.mode === 'wip' && (d.kind === 'unstaged' || d.kind === 'staged');
  const split = settings.diffView === 'split';
  let html = '';
  if (!d.files.length) html = `<div class="diff-note">${d.res?.diff ? '' : 'Sem diferenças de conteúdo (talvez só mudou a permissão do arquivo ou é uma pasta/submódulo).'}</div>`;
  d.files.forEach((f, fi) => {
    const meta = [];
    if (f.isNew) meta.push('arquivo novo');
    if (f.isDeleted) meta.push('arquivo excluído');
    if (f.modeChange) meta.push('permissão: ' + f.modeChange);
    const sim = f.header.find(l => l.startsWith('similarity index'));
    if (sim) meta.push('renomeado (' + sim.replace('similarity index ', '') + ' igual)');
    if (meta.length) html += `<div class="diff-meta">${meta.map(esc).join('<span class="muted">·</span>')}</div>`;
    if (f.binary) {
      html += IMG_RE.test(d.path)
        ? `<div class="img-cmp" id="img-cmp"><figure class="old"><figcaption>Antes</figcaption><img alt=""></figure><figure class="new"><figcaption>Depois</figcaption><img alt=""></figure></div>`
        : '<div class="diff-note">Arquivo binário — não dá para mostrar as diferenças.</div>';
      return;
    }
    const special = f.isNew || f.isDeleted;
    const pickable = canAct && !special && !split;
    if (fi === 0 && canAct && f.hunks.length) {
      html += `<div class="diff-hint">${special ? 'Arquivo novo/excluído: use os botões do topo para o arquivo inteiro.'
        : split ? 'Dica: na visão <b>Unificado</b> você pode clicar nas linhas para preparar só algumas.'
        : 'Dica: clique nas linhas <b>+</b>/<b>−</b> (Shift+clique seleciona um intervalo) para preparar só parte de um hunk.'}</div>`;
    }
    f.hunks.forEach((hk, hi) => {
      let acts = '';
      if (canAct && !special) acts = d.kind === 'unstaged'
        ? '<button class="btn xs" data-hact="stage">Preparar hunk</button><button class="btn xs danger-ghost" data-hact="discard">Descartar hunk</button>'
        : '<button class="btn xs" data-hact="unstage">Remover hunk</button>';
      html += `<div class="hunk" data-f="${fi}" data-h="${hi}"><div class="hunk-head"><span class="hunk-range">@@ -${hk.oldStart},${hk.oldCount} +${hk.newStart},${hk.newCount} @@</span><span class="hunk-ctx">${esc(hk.ctx)}</span><span class="hunk-actions">${acts}</span></div>`;
      html += split ? splitRows(hk) : unifiedRows(hk, pickable, `${fi}:${hi}:`);
      html += '</div>';
    });
    if (!f.hunks.length && !meta.length) html += '<div class="diff-note">Sem alterações de conteúdo.</div>';
  });
  if (d.res?.truncated) html += '<div class="diff-note">⚠ Diff muito grande — exibindo só o começo.</div>';
  body.innerHTML = html;
  if ($('#img-cmp')) loadImages(d);
}

function unifiedRows(hk, pickable, pre) {
  const hl = wordHl(hk), sel = S.diff.sel;
  let out = '';
  hk.lines.forEach((L, li) => {
    if (L.t === '\\') { out += `<div class="dl meta"><span class="ln"></span><span class="ln"></span><span class="sg"></span><span class="code">${esc(L.s)}</span></div>`; return; }
    const cls = L.t === '+' ? 'add' : L.t === '-' ? 'del' : 'ctx';
    const pick = pickable && L.t !== ' ';
    out += `<div class="dl ${cls}${pick ? ' pick' : ''}${pick && sel.has(pre + li) ? ' sel' : ''}" data-l="${li}"${pick ? ' title="Clique para selecionar esta linha"' : ''}><span class="ln">${L.o ?? ''}</span><span class="ln">${L.n ?? ''}</span><span class="sg">${L.t === ' ' ? '' : L.t === '-' ? '−' : '+'}</span><span class="code">${codeHtml(L.s, hl[li])}</span></div>`;
  });
  return out;
}

function splitRows(hk) {
  const hl = wordHl(hk), L = hk.lines;
  const cell = (li, side) => {
    if (li == null) return '<span class="ln empty"></span><span class="code empty"></span>';
    const l = L[li], cls = l.t === '-' ? 'del' : l.t === '+' ? 'add' : 'ctx';
    return `<span class="ln">${side === 'l' ? l.o : l.n}</span><span class="code ${cls}">${codeHtml(l.s, hl[li])}</span>`;
  };
  let out = '', i = 0;
  while (i < L.length) {
    if (L[i].t === ' ') { out += `<div class="sl">${cell(i, 'l')}${cell(i, 'r')}</div>`; i++; continue; }
    if (L[i].t === '\\') { i++; continue; }
    const ds = [], as = [];
    while (i < L.length && (L[i].t === '-' || L[i].t === '\\')) { if (L[i].t === '-') ds.push(i); i++; }
    while (i < L.length && (L[i].t === '+' || L[i].t === '\\')) { if (L[i].t === '+') as.push(i); i++; }
    for (let k = 0; k < Math.max(ds.length, as.length); k++) out += `<div class="sl">${cell(ds[k], 'l')}${cell(as[k], 'r')}</div>`;
  }
  return out;
}

function imageRevs(d) {
  const st = d.status;
  if (d.mode === 'commit') {
    const parent = S.detailCache.get(d.sha)?.parents?.[0];
    return { old: st === 'A' || !parent ? null : { rev: parent, path: d.oldPath || d.path }, new: st === 'D' ? null : { rev: d.sha, path: d.path } };
  }
  if (d.kind === 'untracked') return { old: null, new: { rev: 'WORKTREE', path: d.path } };
  if (d.kind === 'staged') return { old: st === 'A' ? null : { rev: 'HEAD', path: d.oldPath || d.path }, new: st === 'D' ? null : { rev: 'INDEX', path: d.path } };
  return { old: { rev: 'INDEX', path: d.path }, new: st === 'D' ? null : { rev: 'WORKTREE', path: d.path } };
}
async function loadImages(d) {
  const revs = imageRevs(d);
  for (const side of ['old', 'new']) {
    const fig = $(`#img-cmp .${side}`); if (!fig) continue;
    const spec = revs[side];
    if (!spec) { fig.querySelector('img').remove(); fig.append(h('div', { class: 'muted' }, side === 'old' ? '(não existia)' : '(excluída)')); continue; }
    try {
      const r = await fetch('/api/blob?' + new URLSearchParams({ repo: S.repo, rev: spec.rev, path: spec.path }), { headers: { 'X-Polvo-Token': TOKEN } });
      if (!r.ok) throw new Error();
      const url = URL.createObjectURL(await r.blob());
      if (S.diff !== d) { URL.revokeObjectURL(url); return; }
      d.urls.push(url); fig.querySelector('img').src = url;
    } catch { fig.querySelector('img')?.remove(); fig.append(h('div', { class: 'muted' }, '(indisponível)')); }
  }
}

function buildPatch(f, hk, sel, reverse) {
  const out = [];
  let oldC = 0, newC = 0, changes = 0, prevKept = true;
  hk.lines.forEach((L, i) => {
    if (L.t === '\\') { if (prevKept) out.push(L.raw); return; }
    const picked = !sel || sel.has(i);
    if (L.t === ' ') { out.push(L.raw); oldC++; newC++; prevKept = true; }
    else if (L.t === '+') {
      if (picked) { out.push(L.raw); newC++; changes++; prevKept = true; }
      else if (reverse) { out.push(' ' + L.s); oldC++; newC++; prevKept = true; }
      else prevKept = false;
    } else {
      if (picked) { out.push(L.raw); oldC++; changes++; prevKept = true; }
      else if (!reverse) { out.push(' ' + L.s); oldC++; newC++; prevKept = true; }
      else prevKept = false;
    }
  });
  if (!changes) return null;
  let oldStart, newStart;
  if (!reverse) { oldStart = hk.oldStart; newStart = oldC === 0 ? oldStart + 1 : newC === 0 ? oldStart - 1 : oldStart; }
  else { newStart = hk.newStart; oldStart = newC === 0 ? newStart + 1 : oldC === 0 ? newStart - 1 : newStart; }
  return [...f.header, `@@ -${oldStart},${oldC} +${newStart},${newC} @@`, ...out].join('\n') + '\n';
}

const HUNK_LABELS = { stage: ['Preparar hunk', 'Preparar'], unstage: ['Remover hunk', 'Remover'], discard: ['Descartar hunk', 'Descartar'] };
function updateHunkButtons(hkEl) {
  const pre = `${hkEl.dataset.f}:${hkEl.dataset.h}:`;
  const n = [...S.diff.sel].filter(k => k.startsWith(pre)).length;
  for (const bt of hkEl.querySelectorAll('[data-hact]')) {
    const [whole, part] = HUNK_LABELS[bt.dataset.hact];
    bt.textContent = n ? `${part} ${n} linha${n > 1 ? 's' : ''}` : whole;
  }
}
function toggleLine(ln, shift) {
  const d = S.diff, hkEl = ln.closest('.hunk'), pre = `${hkEl.dataset.f}:${hkEl.dataset.h}:`, li = +ln.dataset.l, key = pre + li;
  if (shift && d.anchor && d.anchor.startsWith(pre)) {
    const a = +d.anchor.slice(pre.length), lo = Math.min(a, li), hi = Math.max(a, li);
    for (const el of hkEl.querySelectorAll('.dl.pick')) { const l = +el.dataset.l; if (l >= lo && l <= hi) { d.sel.add(pre + l); el.classList.add('sel'); } }
  } else {
    if (d.sel.has(key)) { d.sel.delete(key); ln.classList.remove('sel'); } else { d.sel.add(key); ln.classList.add('sel'); }
    d.anchor = key;
  }
  updateHunkButtons(hkEl);
}

async function hunkAction(fi, hi, a) {
  const d = S.diff, f = d.files[fi], hk = f.hunks[hi], pre = `${fi}:${hi}:`;
  const sel = new Set([...d.sel].filter(k => k.startsWith(pre)).map(k => +k.slice(pre.length)));
  const lines = sel.size ? sel : null;
  const reverse = a !== 'stage';
  const patch = buildPatch(f, hk, lines, reverse);
  if (!patch) return toast('Nenhuma linha alterada selecionada.', 'warn');
  if (a === 'discard' && !await confirmDialog({ title: 'Descartar alterações?', danger: true, okText: 'Descartar',
    message: `${lines ? 'As linhas selecionadas' : 'As alterações deste hunk'} em ${b(d.path)} serão perdidas. Não dá para desfazer.` })) return;
  const label = { stage: 'Preparando trecho…', unstage: 'Removendo trecho do stage…', discard: 'Descartando trecho…' }[a];
  await act(label, () => rpost('apply', { patch, cached: a !== 'discard', reverse }));
}

function initDiff() {
  $('#diff-body').addEventListener('click', e => {
    const bl = e.target.closest('[data-bsha]');
    if (bl) { const sha = bl.dataset.bsha; if (S.index.has(sha)) { closeDiff(); selectCommit(sha); } else toast('Esse commit não está carregado no grafo (talvez esteja oculto ou além do limite).', 'info'); return; }
    const hb = e.target.closest('[data-hact]');
    if (hb) { const hk = hb.closest('.hunk'); return hunkAction(+hk.dataset.f, +hk.dataset.h, hb.dataset.hact); }
    const cb = e.target.closest('[data-cact]');
    if (cb) return conflictAction(cb.dataset.cact, cb.dataset.idx != null ? +cb.dataset.idx : null);
    const ln = e.target.closest('.dl.pick');
    if (ln && document.getSelection().isCollapsed) toggleLine(ln, e.shiftKey);
  });
  $('#diff-body').addEventListener('mousedown', e => { if (e.shiftKey && e.target.closest('.dl.pick')) e.preventDefault(); });
}

function parseConflicts(text) {
  const segs = [];
  let cur = { type: 'text', lines: [] }, block = null, part = null, n = 0;
  for (const line of text.split('\n')) {
    const t = line.replace(/\r$/, '');
    if (!block && t.startsWith('<<<<<<<')) {
      segs.push(cur);
      block = { type: 'conflict', idx: n, oursLabel: t.slice(7).trim(), theirsLabel: '', ours: [], base: [], theirs: [], raw: [line] };
      part = 'ours'; continue;
    }
    if (block) {
      block.raw.push(line);
      if (t.startsWith('|||||||') && part === 'ours') { part = 'base'; continue; }
      if (t === '=======' && (part === 'ours' || part === 'base')) { part = 'theirs'; continue; }
      if (t.startsWith('>>>>>>>') && part === 'theirs') { block.theirsLabel = t.slice(7).trim(); segs.push(block); n++; block = null; cur = { type: 'text', lines: [] }; continue; }
      block[part].push(line); continue;
    }
    cur.lines.push(line);
  }
  segs.push(block ? { type: 'text', lines: block.raw } : cur);
  return { segs, count: n };
}

function renderConflict() {
  const d = S.diff, r = d.res, body = $('#diff-body');
  const whole = (r.stages.includes(2) ? '<button class="btn sm" data-cact="ours">Manter versão HEAD (ours)</button>' : '') +
    (r.stages.includes(3) ? '<button class="btn sm" data-cact="theirs">Manter versão incoming (theirs)</button>' : '') +
    '<button class="btn sm danger-ghost" data-cact="delete">Remover o arquivo</button>';
  if (r.missing || r.binary || !r.editable) {
    const why = r.missing ? 'O arquivo foi excluído de um dos lados.' : r.binary ? 'Arquivo binário (ou grande demais) em conflito.' : 'O arquivo não está em UTF-8, então não dá para editar aqui.';
    body.innerHTML = `<div class="cf-summary">${icon('alert', 16)}<div>${why} Escolha qual versão manter:</div></div><div style="display:flex;gap:8px;flex-wrap:wrap;font-family:var(--font)">${whole}</div>`;
    return;
  }
  const parsed = (d.conflict = parseConflicts(r.content));
  let html = parsed.count
    ? `<div class="cf-summary">${icon('alert', 16)}<div><b>${parsed.count} conflito${parsed.count > 1 ? 's' : ''}</b> neste arquivo. Escolha uma versão em cada bloco (ou edite o arquivo no seu editor) e depois marque como resolvido.</div></div>`
    : `<div class="cf-summary done">${icon('check', 16)}<div>Nenhum marcador de conflito restante.</div><span class="spacer"></span><button class="btn sm primary" data-cact="resolved">Marcar como resolvido</button></div>`;
  let ln = 1;
  const line = (l, cls = '', num = '') => `<div class="cf-line ${cls}"><span class="ln">${num}</span><span class="code">${esc(l.replace(/\r$/, '')) || ' '}</span></div>`;
  parsed.segs.forEach((seg, si) => {
    if (seg.type === 'text') {
      let ls = seg.lines;
      if (si === parsed.segs.length - 1 && ls[ls.length - 1] === '') ls = ls.slice(0, -1);
      if (ls.length) html += '<div class="cf-text">' + ls.map(l => line(l, '', ln++)).join('') + '</div>';
    } else {
      html += `<div class="cf-block"><div class="cf-bar"><b>Conflito ${seg.idx + 1}</b>
        <button class="btn xs" data-cact="ours" data-idx="${seg.idx}">Aceitar HEAD</button>
        <button class="btn xs" data-cact="theirs" data-idx="${seg.idx}">Aceitar incoming</button>
        <button class="btn xs" data-cact="both" data-idx="${seg.idx}">Aceitar ambos</button></div>`;
      html += `<div class="cf-side-label">HEAD / ours ${esc(seg.oursLabel)}</div>` + seg.ours.map(l => line(l, 'cf-ours')).join('');
      if (seg.base.length) html += '<div class="cf-side-label">base comum</div>' + seg.base.map(l => line(l, 'cf-base')).join('');
      html += `<div class="cf-side-label">incoming / theirs ${esc(seg.theirsLabel)}</div>` + seg.theirs.map(l => line(l, 'cf-theirs')).join('');
      html += '</div>';
      ln += seg.raw.length;
    }
  });
  body.innerHTML = html;
}

async function conflictAction(a, idx) {
  const d = S.diff;
  if (idx == null) return resolveConflict(d.path, a);
  const out = [];
  for (const s of d.conflict.segs) {
    if (s.type === 'text') out.push(...s.lines);
    else if (s.idx === idx) { if (a === 'ours' || a === 'both') out.push(...s.ours); if (a === 'theirs' || a === 'both') out.push(...s.theirs); }
    else out.push(...s.raw);
  }
  try { await rpost('write-file', { path: d.path, content: out.join('\n') }); } catch (e) { return toastError(e); }
  await loadDiff(true);
}

async function resolveConflict(path, side) {
  if (side === 'resolved' && S.diff?.path === path && S.diff.conflict?.count &&
      !await confirmDialog({ title: 'Ainda há marcadores de conflito', okText: 'Marcar mesmo assim',
        message: 'O arquivo ainda tem marcadores <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt;</code> / <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt;</code>. Marcar como resolvido mesmo assim?' })) return;
  if (side === 'delete' && !await confirmDialog({ title: 'Remover o arquivo?', danger: true, okText: 'Remover', message: `${b(path)} será removido como resolução do conflito.` })) return;
  const msg = { ours: 'Mantida a versão HEAD', theirs: 'Mantida a versão incoming', delete: 'Arquivo removido', resolved: 'Marcado como resolvido' }[side];
  await act('Resolvendo conflito…', () => rpost('resolve', { path, side }), { success: `${msg}: ${path}` });
}

async function doCheckout(kind, ref, extra = {}) {
  return act(`Checkout de ${short(ref)}…`, () => rpost('checkout', { kind, ref, ...extra }), {
    success: r => r.message,
    onError: async e => {
      if (extra.autostash || !/would be overwritten|commit your changes or stash/i.test(e.detail || '')) return false;
      const ok = await confirmDialog({ title: 'Alterações locais atrapalham o checkout', okText: 'Stash + checkout',
        message: `Suas alterações não commitadas seriam sobrescritas pelo checkout de ${b(short(ref))}.<br><br>Posso guardá-las num <b>stash</b>, fazer o checkout e reaplicá-las em seguida.` });
      if (ok) await doCheckout(kind, ref, { ...extra, autostash: true });
      return true;
    },
  });
}

async function doMerge(ref, mode) {
  const ok = await act(`Merge de ${ref}…`, () => rpost('merge', { ref, mode }), {
    success: r => (/Already up.to.date/i.test(r.output) ? 'Nada para mesclar: já está atualizado.'
      : mode === 'squash' ? `Alterações de ${ref} preparadas. Revise e faça o commit.`
      : /Fast-forward/i.test(r.output) ? `Fast-forward para ${ref}.` : `Merge de ${ref} concluído.`),
  });
  if (ok && mode === 'squash') {
    const d = draft();
    if (!d.summary.trim()) { d.summary = `Squash de ${ref}`; saveDraft(); }
    if (S.hasWip) selectCommit('WIP');
  }
  return ok;
}

const MERGE_MODES = [
  { value: '', label: 'Padrão — fast-forward se der, senão cria commit de merge' },
  { value: 'no-ff', label: 'Sempre criar commit de merge (--no-ff)' },
  { value: 'ff-only', label: 'Somente fast-forward (falha se os branches divergiram)' },
  { value: 'squash', label: 'Squash — junta tudo em alterações preparadas, sem commit' },
];
async function mergeDialog(ref) {
  const cur = S.state.head.branch || 'HEAD';
  const v = await promptDialog({ title: 'Merge com opções', width: 520, okText: 'Fazer merge',
    message: `Mesclar ${b(short(ref))} em ${b(cur)}.`,
    fields: [{ name: 'mode', label: 'Tipo de merge', type: 'select', value: store.get('mergeMode', ''), options: MERGE_MODES }] });
  if (!v) return;
  store.set('mergeMode', v.mode);
  return doMerge(ref, v.mode || undefined);
}

async function doRebase(onto) {
  const cur = S.state.head.branch || 'HEAD';
  if (!await confirmDialog({ title: 'Rebase', okText: 'Fazer rebase',
    message: `Reaplicar os commits de ${b(cur)} em cima de ${b(short(onto))}?<br><br><span class="muted">O rebase reescreve os commits de ${esc(cur)} (novos SHAs). Se ${esc(cur)} já foi enviado, será preciso force push.</span>` })) return;
  await act(`Rebase sobre ${short(onto)}…`, () => rpost('rebase', { onto }), { success: `Rebase de ${cur} concluído.` });
}

async function createBranchDialog(at, { checkout = true } = {}) {
  const v = await promptDialog({ title: 'Criar branch', message: `A partir de ${b(short(at))}`, okText: 'Criar branch', fields: [
    { name: 'name', label: 'Nome do branch', placeholder: 'feature/minha-alteracao', required: true, validate: x => (/^-|\.\.|[~^:?*[\\\s]/.test(x.replace(/\s+/g, '-')) ? 'Nome inválido.' : '') },
    { name: 'checkout', label: 'Fazer checkout do novo branch', type: 'checkbox', value: checkout }] });
  if (!v) return;
  const name = v.name.replace(/\s+/g, '-');
  await act('Criando branch…', () => rpost('branch', { name, at, checkout: v.checkout }), { success: `Branch ${name} criado.` });
}

async function createTagDialog(sha) {
  const remotes = S.state.remotes.filter(r => !r.orphan).map(r => r.name);
  const v = await promptDialog({ title: 'Criar tag', message: `No commit ${b(short(sha))}`, okText: 'Criar tag', fields: [
    { name: 'name', label: 'Nome da tag', placeholder: 'v1.0.0', required: true },
    { name: 'message', label: 'Mensagem (opcional — cria uma tag anotada)', type: 'textarea', rows: 2 },
    remotes.length ? { name: 'push', label: `Enviar para ${remotes.includes('origin') ? 'origin' : remotes[0]}`, type: 'checkbox', value: false } : null].filter(Boolean) });
  if (!v) return;
  const ok = await act('Criando tag…', () => rpost('tag', { name: v.name, sha, message: v.message }), { success: `Tag ${v.name} criada.` });
  if (ok && v.push) pushTag(v.name, remotes.includes('origin') ? 'origin' : remotes[0]);
}
const pushTag = (name, remote) => act(`Enviando tag ${name}…`, () => rpost('tag-push', { name, remote }), { success: `Tag ${name} enviada para ${remote}.` });
async function deleteTag(name) {
  if (!await confirmDialog({ title: 'Excluir tag?', danger: true, okText: 'Excluir', message: `Excluir a tag local ${b(name)}? (Ela continua no remoto, se tiver sido enviada.)` })) return;
  await act('Excluindo tag…', () => rpost('tag-delete', { name }), { success: `Tag ${name} excluída.` });
}
async function deleteTagRemote(name, remote) {
  if (!await confirmDialog({ title: 'Excluir tag do remoto?', danger: true, okText: 'Excluir do remoto', message: `Excluir a tag ${b(name)} de ${b(remote)}? Isso afeta todo mundo que usa o remoto.` })) return;
  await act('Excluindo tag remota…', () => rpost('tag-push', { name, remote, delete: true }), { success: `Tag ${name} excluída de ${remote}.` });
}

async function renameBranchDialog(old) {
  const v = await promptDialog({ title: 'Renomear branch', okText: 'Renomear', fields: [{ name: 'name', label: 'Novo nome', value: old, required: true }] });
  if (!v || v.name === old) return;
  const name = v.name.replace(/\s+/g, '-');
  await act('Renomeando…', () => rpost('branch-rename', { old, new: name }), { success: `Branch renomeado para ${name}.` });
}

async function deleteBranch(name, force = false) {
  if (!force && !await confirmDialog({ title: 'Excluir branch?', danger: true, okText: 'Excluir', message: `Excluir o branch local ${b(name)}?` })) return;
  await act('Excluindo branch…', () => rpost('branch-delete', { name, force }), {
    success: `Branch ${name} excluído.`,
    onError: async e => {
      if (force || !/not fully merged/i.test(e.detail)) return false;
      if (await confirmDialog({ title: 'Branch não mesclado', danger: true, okText: 'Excluir mesmo assim',
        message: `${b(name)} tem commits que não estão em nenhum outro branch. Se excluir, eles podem se perder.` })) await deleteBranch(name, true);
      return true;
    },
  });
}

async function deleteRemoteBranch(remote, branch) {
  if (!await confirmDialog({ title: 'Excluir branch do remoto?', danger: true, okText: 'Excluir do remoto',
    message: `Excluir ${b(branch)} do remoto ${b(remote)}? Isso afeta todo mundo que usa o remoto.` })) return;
  await act('Excluindo branch remoto…', () => rpost('remote-branch-delete', { remote, branch }), { success: `${remote}/${branch} excluído.` });
}

async function upstreamDialog(br) {
  const opts = [{ value: '', label: '(nenhum)' }];
  for (const r of S.state.remotes) for (const x of r.branches) opts.push({ value: `${r.name}/${x.name}`, label: `${r.name}/${x.name}` });
  const guess = br.upstream || opts.find(o => o.value.endsWith('/' + br.name))?.value || '';
  const v = await promptDialog({ title: `Upstream de ${br.name}`, okText: 'Salvar', fields: [{ name: 'up', label: 'Branch remoto rastreado', type: 'select', options: opts, value: guess }] });
  if (!v) return;
  await act('Definindo upstream…', () => rpost('branch-upstream', { name: br.name, upstream: v.up }), { success: v.up ? `${br.name} agora rastreia ${v.up}.` : 'Upstream removido.' });
}

async function resetTo(sha, mode) {
  const cur = S.state.head.branch || 'HEAD';
  const desc = {
    soft: 'Os commits desfeitos voltam como alterações <b>preparadas</b>. Nada é perdido.',
    mixed: 'Os commits desfeitos voltam como alterações <b>não preparadas</b>. Nada é perdido.',
    hard: '<b>Tudo</b> depois deste commit é descartado, inclusive alterações não commitadas. <b>Não dá para desfazer</b> pela interface.',
  }[mode];
  if (!await confirmDialog({ title: `Reset ${mode} de ${cur}`, danger: mode === 'hard', okText: `Reset ${mode}`, message: `Mover ${b(cur)} para ${b(short(sha))}.<br><br>${desc}` })) return;
  await act(`Reset ${mode}…`, () => rpost('reset', { sha, mode }), { success: `${cur} agora aponta para ${short(sha)}.` });
}

async function stashDialog() {
  if (!S.wipCount) return toast('Não há alterações para guardar.', 'info');
  const v = await promptDialog({ title: 'Stash — guardar alterações', okText: 'Guardar', fields: [
    { name: 'message', label: 'Mensagem (opcional)', placeholder: 'ex.: experimento do login' },
    { name: 'untracked', label: 'Incluir arquivos novos (não rastreados)', type: 'checkbox', value: true }] });
  if (!v) return;
  await act('Guardando stash…', () => rpost('stash', v), { success: 'Alterações guardadas no stash.' });
}
async function stashOp(op, s) {
  if (op === 'drop' && !await confirmDialog({ title: 'Excluir stash?', danger: true, okText: 'Excluir', message: `Excluir ${b(s.ref)} — “${esc(s.message)}”? Não dá para desfazer.` })) return;
  const labels = { apply: ['Aplicando stash…', 'Stash aplicado.'], pop: ['Aplicando e removendo stash…', 'Stash aplicado e removido.'], drop: ['Excluindo stash…', 'Stash excluído.'] }[op];
  const ok = await act(labels[0], () => rpost('stash-op', { op, index: s.index }), { success: labels[1] });
  if (ok && op !== 'apply' && S.selected === s.sha) selectCommit(S.hasWip ? 'WIP' : S.state.head.sha);
}

async function doFetch(remote) {
  await act(remote ? `Fetch de ${remote}…` : 'Fetch de todos os remotos…', () => rpost('fetch', remote ? { remote } : {}), { btn: $('#tb-fetch'), success: 'Fetch concluído.' });
}

async function doPull(mode = settings.pullMode) {
  const hd = S.state.head;
  if (!hd.branch) return toast('HEAD destacado: faça checkout de um branch para dar pull.', 'warn');
  if (!hd.upstream) return toast(`O branch ${hd.branch} não tem upstream. Use Push para publicá-lo ou defina o upstream (botão direito no branch).`, 'warn');
  await act('Pull…', () => rpost('pull', { mode }), { btn: $('#tb-pull'), success: r => (/Already up.to.date/i.test(r.output) ? 'Já está atualizado.' : 'Pull concluído.') });
}

async function doPush({ force = false, choose = false } = {}) {
  const st = S.state, hd = st.head;
  if (!hd.branch) return toast('HEAD destacado: faça checkout de um branch para dar push.', 'warn');
  const remotes = st.remotes.filter(r => !r.orphan).map(r => r.name);
  if (!remotes.length) {
    if (await confirmDialog({ title: 'Nenhum remoto', okText: 'Adicionar remoto', message: 'Este repositório ainda não tem remotos (ex.: GitHub). Adicionar um agora?' })) addRemoteDialog();
    return;
  }
  if (force && !await confirmDialog({ title: 'Force push?', danger: true, okText: 'Force push',
    message: `Sobrescrever o branch remoto com o seu ${b(hd.branch)} local.<br><br><span class="muted">Usa <code>--force-with-lease</code>: falha se alguém tiver enviado commits que você ainda não baixou.</span>` })) return;
  let params = { force };
  if (!hd.upstream || choose) {
    const v = await promptDialog({ title: hd.upstream ? 'Push para…' : 'Publicar branch', okText: 'Push',
      message: hd.upstream ? '' : `O branch ${b(hd.branch)} ainda não existe no remoto.`, fields: [
        { name: 'remote', label: 'Remoto', type: 'select', options: remotes, value: remotes.includes('origin') ? 'origin' : remotes[0] },
        { name: 'branch', label: 'Nome do branch no remoto', value: hd.branch, required: true },
        { name: 'setUpstream', label: 'Rastrear este branch remoto (upstream)', type: 'checkbox', value: true }] });
    if (!v) return;
    params = { ...params, remote: v.remote, branch: v.branch, setUpstream: v.setUpstream };
  }
  const branch = params.branch || hd.branch, remote = params.remote || (hd.upstream || '').split('/')[0] || 'origin';
  await act(force ? 'Force push…' : 'Push…', () => rpost('push', params), { btn: $('#tb-push'), success: r => {
    if (/Everything up-to-date/i.test(r.output)) return 'Nada para enviar: já está atualizado.';
    const url = r.prUrl || (!hd.upstream ? prLink(S.state.remotes.find(x => x.name === remote), branch) : null);
    if (!url) return 'Push concluído.';
    const kind = /merge_requests/.test(url) || S.state.remotes.find(x => x.name === remote)?.provider === 'gitlab' ? 'merge request' : 'pull request';
    const isNew = /\/new\b|merge_requests\/new/.test(url);
    toast('Push concluído.', 'ok', '', 12000, [{ label: isNew ? `Abrir ${kind}` : `Ver ${kind}`, cls: 'primary', fn: () => openUrl(url) }]);
    return null;
  } });
}

async function addRemoteDialog() {
  const has = S.state.remotes.some(r => r.name === 'origin');
  const v = await promptDialog({ title: 'Adicionar remoto', okText: 'Adicionar', width: 520, fields: [
    { name: 'name', label: 'Nome', value: has ? '' : 'origin', required: true, validate: x => (/^[A-Za-z0-9_.][A-Za-z0-9_.\-/]*$/.test(x) ? '' : 'Use letras, números, ponto, hífen ou _.') },
    { name: 'url', label: 'URL', placeholder: 'https://github.com/usuario/projeto.git  ou  git@github.com:usuario/projeto.git', required: true },
    { name: 'fetch', label: 'Fazer fetch em seguida', type: 'checkbox', value: true }] });
  if (!v) return;
  await act('Adicionando remoto…', () => rpost('remote-add', v), { success: `Remoto ${v.name} adicionado.` });
}
async function editRemoteDialog(name) {
  const r = S.state.remotes.find(x => x.name === name);
  const v = await promptDialog({ title: `Editar remoto ${name}`, okText: 'Salvar', width: 520, fields: [{ name: 'url', label: 'URL', value: r?.url?.includes('****') ? '' : r?.url, required: true }] });
  if (!v) return;
  await act('Salvando…', () => rpost('remote-url', { name, url: v.url }), { success: 'URL do remoto atualizada.' });
}
async function removeRemote(name) {
  if (!await confirmDialog({ title: 'Remover remoto?', danger: true, okText: 'Remover', message: `Remover o remoto ${b(name)} deste repositório? (Nada é apagado no servidor.)` })) return;
  await act('Removendo remoto…', () => rpost('remote-remove', { name }), { success: `Remoto ${name} removido.` });
}

async function fileHistory(path) {
  const list = h('div', { class: 'hist-list' }, h('div', { class: 'd-loading' }, 'Carregando…'));
  const m = openModal({ title: `Histórico — ${path}`, content: list, width: 680 });
  try {
    const r = await rget('file-history', { path });
    list.innerHTML = '';
    if (!r.commits.length) list.append(h('div', { class: 'd-loading' }, 'Nenhum commit encontrado para este arquivo.'));
    for (const c of r.commits) {
      list.append(h('div', { class: 'hist-item', title: c.sha, onclick: () => { m.close(); selectCommit(c.sha); openDiff({ mode: 'commit', sha: c.sha, path: c.path, oldPath: c.oldPath, status: c.status }); } },
        avatar(c.author, c.email, 'sm'),
        h('div', { class: 'hi-text' }, h('div', { class: 'hi-sub' }, c.subject), h('div', { class: 'hi-meta' }, `${c.author} · ${relTime(c.time)} · ${c.sha.slice(0, 7)}${c.path !== path ? ' · como ' + c.path : ''}`)),
        h('span', { html: statusBadge(c.status) })));
    }
  } catch (e) { list.innerHTML = ''; list.append(h('div', { class: 'd-error' }, e.message)); }
}

// ---------------------------------------------------------------- tema

function applyTheme() {
  const t = settings.theme === 'system' ? (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark') : settings.theme;
  document.documentElement.dataset.theme = t === 'light' ? 'light' : 'dark';
  const css = getComputedStyle(document.documentElement);
  bgColor = css.getPropertyValue('--bg-1').trim() || bgColor;
  headRing = css.getPropertyValue('--tx-strong').trim() || headRing;
  if (S.state) rerenderRows();
}

// ---------------------------------------------------------------- desfazer / refazer

async function doUndo(redo) {
  const info = redo ? S.state?.redo : S.state?.undo;
  if (!info) return toast(redo ? 'Nada para refazer.' : 'Nada para desfazer.', 'info', '', 2000);
  await act(`${redo ? 'Refazendo' : 'Desfazendo'}: ${info.label}…`, () => rpost(redo ? 'redo' : 'undo'),
    { success: r => `${redo ? 'Refeito' : 'Desfeito'}: ${r.label}`, btn: $(redo ? '#tb-redo' : '#tb-undo') });
}

// ---------------------------------------------------------------- ocultar / solo no grafo

const refFull = (type, name) => (type === 'local' ? 'refs/heads/' : type === 'remote' ? 'refs/remotes/' : type === 'tag' ? 'refs/tags/' : '') + name;
function graphFilter() {
  const f = S.repo ? store.get('graph:' + S.repo, null) : null;
  return { hide: Array.isArray(f?.hide) ? f.hide : [], solo: Array.isArray(f?.solo) ? f.solo : [] };
}
function setGraphFilter(f) { store.set('graph:' + S.repo, f); buildRefs(); renderSidebar(); refresh({ log: true }); }
function logParams() {
  const f = graphFilter();
  return { limit: S.limit, order: settings.order, hide: f.hide.length ? JSON.stringify(f.hide) : '', solo: f.solo.length ? JSON.stringify(f.solo) : '' };
}
function isRefHidden(full) { const f = graphFilter(); return f.solo.length ? !f.solo.includes(full) : f.hide.includes(full); }
const hiddenCls = full => (isRefHidden(full) ? ' hidden-ref' : '');
function eyeHtml(full, locked) {
  if (locked) return '';
  const hid = isRefHidden(full);
  return `<button class="icon-btn xs side-eye${hid ? ' on' : ''}" data-eye="${esc(full)}" title="${hid ? 'Mostrar no grafo' : 'Ocultar no grafo'}">${icon(hid ? 'eye-off' : 'eye', 13)}</button>`;
}
function toggleHidden(full) {
  const f = graphFilter(), flip = (list, x) => (list.includes(x) ? list.filter(y => y !== x) : [...list, x]);
  if (f.solo.length) f.solo = flip(f.solo, full); else f.hide = flip(f.hide, full);
  setGraphFilter(f);
}
function toggleSolo(full) {
  const f = graphFilter();
  f.solo = f.solo.includes(full) ? f.solo.filter(y => y !== full) : [...f.solo, full];
  setGraphFilter(f);
}
function visibilityItems(type, name, current) {
  const full = refFull(type, name), f = graphFilter(), hid = isRefHidden(full), inSolo = f.solo.includes(full);
  return [
    current ? null : { label: hid ? 'Mostrar no grafo' : 'Ocultar no grafo', icon: hid ? 'eye' : 'eye-off', action: () => toggleHidden(full) },
    { label: inSolo ? 'Sair do solo' : f.solo.length ? 'Adicionar ao solo' : 'Solo — mostrar só este', icon: 'solo', action: () => toggleSolo(full) },
    f.hide.length || f.solo.length ? { label: 'Mostrar todos os branches', icon: 'eye', action: () => setGraphFilter({ hide: [], solo: [] }) } : null,
  ];
}

// ---------------------------------------------------------------- reescrever histórico (rebase interativo)

function headAncestors() {
  if (S._anc && S._anc.log === S.log && S._anc.head === S.state.head.sha) return S._anc.set;
  const set = new Set(), stack = S.state.head.sha ? [S.state.head.sha] : [];
  while (stack.length) {
    const sha = stack.pop();
    if (set.has(sha)) continue;
    set.add(sha);
    const i = S.index.get(sha);
    if (i != null) stack.push(...S.commits[i].parents);
  }
  S._anc = { log: S.log, head: S.state.head.sha, set };
  return set;
}
const commitAt = sha => { const i = S.index.get(sha); return i == null ? null : S.commits[i]; };
const baseOf = c => c.parents[0] || 'ROOT';
const REWRITE_NOTE = 'Os commits reescritos ganham novos SHAs. Se já foram enviados ao remoto, será preciso force push. Dá para voltar atrás com <b>Desfazer</b>.';

function rewriteItems(c) {
  if (!S.state.head.sha || !headAncestors().has(c.sha)) return [];
  const merge = c.parents.length > 1, parent = c.parents[0] && commitAt(c.parents[0]);
  const canSquash = !merge && parent && parent.parents.length <= 1;
  const busy = !!S.state.operation;
  return ['-', { header: 'Reescrever histórico' },
    { label: 'Editar mensagem…', icon: 'edit', disabled: merge || busy, action: () => rewordCommit(c) },
    { label: 'Squash no commit anterior…', icon: 'squash', disabled: !canSquash || busy, action: () => squashIntoParent(c, false) },
    { label: 'Fixup no anterior (descarta esta mensagem)', icon: 'squash', disabled: !canSquash || busy, action: () => squashIntoParent(c, true) },
    { label: 'Excluir este commit (drop)…', icon: 'trash', danger: true, disabled: merge || busy, action: () => dropCommit(c) },
    { label: 'Rebase interativo a partir daqui…', icon: 'list', disabled: merge || busy, action: () => interactiveRebase(baseOf(c)) }];
}

async function commitMessage(sha) {
  let d = S.detailCache.get(sha);
  if (!d) { d = await rget('commit', { sha }); S.detailCache.set(sha, d); }
  return d.message;
}
const runRewrite = (label, params, success) => act(label, () => rpost('rebase-interactive', params), { success });

async function rewordCommit(c) {
  let msg; try { msg = await commitMessage(c.sha); } catch (e) { return toastError(e); }
  const v = await promptDialog({ title: `Editar mensagem de ${c.sha.slice(0, 7)}`, width: 580, okText: 'Salvar mensagem', message: REWRITE_NOTE,
    fields: [{ name: 'message', label: 'Mensagem do commit', type: 'textarea', rows: 7, value: msg, required: true }] });
  if (!v || v.message.trim() === msg.trim()) return;
  await runRewrite('Editando mensagem…', { base: baseOf(c), edits: { [c.sha]: { action: 'reword', message: v.message } } }, 'Mensagem atualizada.');
}

async function squashIntoParent(c, fixup) {
  const parent = commitAt(c.parents[0]);
  if (fixup) {
    if (!await confirmDialog({ title: 'Fixup no commit anterior?', okText: 'Fazer fixup',
      message: `As alterações de ${b(c.sha.slice(0, 7))} entram em ${b(parent.sha.slice(0, 7))} — “${esc(parent.subject)}”, mantendo só a mensagem dele.<br><br>${REWRITE_NOTE}` })) return;
    return runRewrite('Fixup…', { base: baseOf(parent), edits: { [c.sha]: { action: 'fixup' } } }, 'Commits juntados.');
  }
  let m1, m2; try { [m1, m2] = await Promise.all([commitMessage(parent.sha), commitMessage(c.sha)]); } catch (e) { return toastError(e); }
  const v = await promptDialog({ title: 'Squash no commit anterior', width: 580, okText: 'Juntar commits',
    message: `Junta ${b(c.sha.slice(0, 7))} com ${b(parent.sha.slice(0, 7))} num commit só. ${REWRITE_NOTE}`,
    fields: [{ name: 'message', label: 'Mensagem do commit resultante', type: 'textarea', rows: 8, value: `${m1.trim()}\n\n${m2.trim()}`, required: true }] });
  if (!v) return;
  await runRewrite('Squash…', { base: baseOf(parent), edits: { [c.sha]: { action: 'squash', message: v.message } } }, 'Commits juntados.');
}

async function dropCommit(c) {
  if (!await confirmDialog({ title: 'Excluir commit do histórico?', danger: true, okText: 'Excluir commit',
    message: `Remove ${b(c.sha.slice(0, 7))} — “${esc(c.subject)}” do histórico de ${b(S.state.head.branch || 'HEAD')}. As alterações dele somem dos commits seguintes (pode dar conflito).<br><br>${REWRITE_NOTE}` })) return;
  await runRewrite('Excluindo commit…', { base: baseOf(c), edits: { [c.sha]: { action: 'drop' } } }, 'Commit removido do histórico.');
}

const REBASE_ACTIONS = [
  { value: 'pick', label: 'Manter' },
  { value: 'reword', label: 'Editar mensagem' },
  { value: 'squash', label: 'Juntar ao anterior (squash)' },
  { value: 'fixup', label: 'Juntar e descartar msg (fixup)' },
  { value: 'drop', label: 'Excluir (drop)' },
];

async function interactiveRebase(base) {
  let plan;
  try { plan = await rget('rebase-plan', { base }); } catch (e) { return toastError(e); }
  if (!plan.commits.length) return toast('Não há commits depois desse ponto.', 'info');
  if (plan.hasMerges) return toast('O intervalo tem commits de merge: o rebase interativo do Polvo só funciona com histórico linear.', 'warn');
  // Mais novo em cima (como no grafo). "Anterior" = a linha de baixo.
  const items = plan.commits.slice().reverse().map(c => ({ ...c, action: 'pick', edited: null, subject: c.message.split('\n')[0] }));
  const list = h('div', { class: 'rb-list' });
  const err = h('div', { class: 'form-err' });
  let dragIdx = null;

  function validate() {
    const oldestKept = [...items].reverse().find(x => x.action !== 'drop');
    if (!oldestKept) return 'Todos os commits seriam excluídos.';
    if (oldestKept.action === 'squash' || oldestKept.action === 'fixup') return `“${oldestKept.subject}” é o commit mais antigo mantido: não há commit anterior para juntar.`;
    return '';
  }
  function render() {
    list.innerHTML = '';
    items.forEach((it, i) => {
      const sel = h('select', { class: 'rb-action', onchange: e => { it.action = e.target.value; if (it.action === 'reword' && it.edited == null) it.edited = it.message; render(); } },
        REBASE_ACTIONS.map(a => h('option', { value: a.value }, a.label)));
      sel.value = it.action;
      const row = h('div', { class: `rb-row rb-${it.action}`, draggable: 'true', dataset: { i } },
        h('span', { class: 'rb-grip', title: 'Arraste para reordenar', html: icon('grip', 14) }),
        sel,
        h('div', { class: 'rb-text' }, h('div', { class: 'rb-sub' }, it.subject || '(sem mensagem)'),
          h('div', { class: 'rb-meta' }, `${it.sha.slice(0, 7)} · ${it.author} · ${relTime(it.time)}`)),
        h('span', { class: 'rb-move' },
          h('button', { class: 'icon-btn xs', title: 'Subir (fica mais novo)', disabled: i === 0, html: icon('chevron-up', 13), onclick: () => move(i, i - 1) }),
          h('button', { class: 'icon-btn xs', title: 'Descer (fica mais antigo)', disabled: i === items.length - 1, html: icon('chevron-down', 13), onclick: () => move(i, i + 1) })));
      list.append(row);
      if (it.action === 'reword' || it.action === 'squash') {
        const ta = h('textarea', { class: 'rb-msg', rows: it.action === 'reword' ? 3 : 2,
          placeholder: it.action === 'squash' ? 'Mensagem do commit resultante (vazio = junta as duas mensagens)' : 'Nova mensagem' });
        ta.value = it.edited ?? '';
        ta.addEventListener('input', () => { it.edited = ta.value; });
        list.append(h('div', { class: 'rb-msg-wrap' }, ta));
      }
      row.addEventListener('dragstart', e => { dragIdx = i; row.classList.add('dragging'); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(i)); });
      row.addEventListener('dragend', () => { dragIdx = null; render(); });
      row.addEventListener('dragover', e => { if (dragIdx == null) return; e.preventDefault(); row.classList.add('rb-over'); });
      row.addEventListener('dragleave', () => row.classList.remove('rb-over'));
      row.addEventListener('drop', e => { e.preventDefault(); if (dragIdx != null && dragIdx !== i) move(dragIdx, i); });
    });
    err.textContent = validate();
    if (okBtn) okBtn.disabled = !!err.textContent;
  }
  function move(from, to) {
    if (to < 0 || to >= items.length) return;
    const [x] = items.splice(from, 1); items.splice(to, 0, x); render();
  }

  const content = h('div', { class: 'rb' },
    h('p', { class: 'form-msg', html: `Reorganizar os ${items.length} commit${items.length > 1 ? 's' : ''} de ${b(plan.branch || 'HEAD')} depois de ${b(base === 'ROOT' ? 'início do repositório' : short(base))}. O mais novo fica em cima; arraste para mudar a ordem. ${REWRITE_NOTE}` }),
    list, err);
  const m = openModal({ title: 'Rebase interativo', width: 760, content, buttons: [{ label: 'Cancelar', value: null, cls: 'ghost' },
    { label: 'Iniciar rebase', cls: 'primary', onClick: close => { if (!validate()) close(true); } }] });
  const okBtn = m.foot.lastChild;
  render();
  if (!await m.done) return;
  const todo = items.slice().reverse().map(it => ({ sha: it.sha, action: it.action,
    message: (it.action === 'reword' || it.action === 'squash') && it.edited?.trim() ? it.edited : undefined }));
  await runRewrite('Rebase interativo…', { base, todo }, 'Rebase interativo concluído.');
}

// ---------------------------------------------------------------- blame

async function openBlame(path, rev) {
  revokeUrls();
  const d = (S.diff = { mode: 'blame', path, sha: rev || '', urls: [] });
  $('#graph-view').hidden = true; $('#diff-view').hidden = false;
  markActiveFiles();
  const hd = $('#diff-head'), body = $('#diff-body'), i = path.lastIndexOf('/');
  hd.innerHTML = '';
  hd.append(h('div', { class: 'dh-file' }, h('span', { html: icon('blame', 15) }),
    h('span', { class: 'dh-path', title: path, html: `<span class="fdir">${esc(path.slice(0, i + 1))}</span><b>${esc(path.slice(i + 1))}</b>` }),
    h('span', { class: 'dh-where' }, rev ? `blame em ${rev.slice(0, 7)}` : 'blame do arquivo atual')),
    h('div', { class: 'dh-tools' },
      h('button', { class: 'icon-btn', title: 'Histórico do arquivo', html: icon('history', 16), onclick: () => fileHistory(path) }),
      h('button', { class: 'icon-btn', title: 'Fechar (Esc)', html: icon('x', 16), onclick: () => closeDiff() })));
  body.innerHTML = '<div class="diff-note">Calculando blame…</div>';
  let r;
  try { r = await rget('blame', { path, rev }); }
  catch (e) { if (S.diff === d) { body.innerHTML = ''; body.append(h('div', { class: 'd-error' }, e.message)); } return; }
  if (S.diff !== d) return;
  const ZERO = /^0+$/;
  let html = '', prev = null;
  r.lines.forEach(([sha, text], n) => {
    const c = r.commits[sha] || {}, first = sha !== prev, wip = ZERO.test(sha);
    prev = sha;
    const info = !first ? '' : wip ? '<span class="bl-who muted">não commitado</span>'
      : `<span class="bl-sha">${sha.slice(0, 7)}</span><span class="bl-who">${esc(c.author)}</span><span class="bl-when">${esc(relTime(c.time))}</span>`;
    html += `<div class="bl${first ? ' first' : ''}" style="--bc:${hashColor(wip ? '' : c.email || c.author)}">` +
      `<span class="bl-info"${first && !wip ? ` data-bsha="${sha}" title="${esc(c.summary)}\n${esc(c.author)} · ${esc(fmtDate(c.time))}"` : ''}>${info}</span>` +
      `<span class="ln">${n + 1}</span><span class="code">${esc(text) || ' '}</span></div>`;
  });
  body.innerHTML = html || '<div class="diff-note">Arquivo vazio.</div>';
}

// ---------------------------------------------------------------- .gitignore

const ignoreEscape = p => p.replace(/[\\*?[\]!#]/g, '\\$&').replace(/ $/, '\\ ');
function ignoreItems(path) {
  const name = baseName(path), ext = /\.[^./]+$/.exec(name)?.[0], dir = path.includes('/') ? path.slice(0, path.lastIndexOf('/') + 1) : null;
  return [
    { header: 'Ignorar (.gitignore)' },
    { label: `Ignorar ${name}`, icon: 'eye-off', action: () => ignorePattern('/' + ignoreEscape(path)) },
    ext && ext !== name ? { label: `Ignorar todos os *${ext}`, icon: 'eye-off', action: () => ignorePattern('*' + ignoreEscape(ext)) } : null,
    dir ? { label: `Ignorar a pasta ${dir}`, icon: 'eye-off', action: () => ignorePattern('/' + ignoreEscape(dir)) } : null,
  ];
}
const ignorePattern = pattern => act('Atualizando .gitignore…', () => rpost('ignore', { pattern }),
  { success: r => (r.already ? `“${pattern}” já estava no .gitignore.` : `Adicionado ao .gitignore: ${pattern}`) });

function commitMenu(x, y, c) {
  const cur = S.state.head.branch, isHead = c.sha === S.state.head.sha, s7 = c.sha.slice(0, 7);
  const locals = (S.refs.get(c.sha) || []).filter(r => r.type === 'local' && !r.current);
  showMenu(x, y, [
    { header: `Commit ${s7}` },
    ...locals.slice(0, 3).map(r => ({ label: `Checkout ${r.name}`, icon: 'check', action: () => doCheckout('local', r.name) })),
    { label: 'Checkout deste commit (HEAD destacado)', icon: 'git-commit', disabled: isHead && !cur, action: () => doCheckout('commit', c.sha) },
    { label: 'Criar branch aqui…', icon: 'branch', action: () => createBranchDialog(c.sha) },
    { label: 'Criar tag aqui…', icon: 'tag', action: () => createTagDialog(c.sha) },
    '-',
    { label: `Cherry-pick para ${cur || 'HEAD'}`, icon: 'cherry', disabled: isHead, action: () => act('Cherry-pick…', () => rpost('cherry-pick', { sha: c.sha }), { success: 'Cherry-pick concluído.' }) },
    { label: 'Reverter este commit (git revert)', icon: 'undo', action: async () => {
      if (await confirmDialog({ title: 'Reverter commit?', okText: 'Reverter', message: `Cria um novo commit que desfaz as alterações de ${b(s7)} — “${esc(c.subject)}”.` }))
        act('Revertendo…', () => rpost('revert', { sha: c.sha }), { success: 'Commit revertido.' });
    } },
    ...rewriteItems(c),
    '-',
    { header: `Reset ${cur || 'HEAD'} para este commit` },
    { label: 'Soft — mantém as alterações preparadas', icon: 'reset', disabled: isHead, action: () => resetTo(c.sha, 'soft') },
    { label: 'Mixed — mantém as alterações no diretório', icon: 'reset', disabled: isHead, action: () => resetTo(c.sha, 'mixed') },
    { label: 'Hard — descarta tudo', icon: 'reset', danger: true, action: () => resetTo(c.sha, 'hard') },
    '-',
    { label: 'Copiar SHA', icon: 'copy', action: () => copy(c.sha, 'SHA copiado') },
    { label: 'Copiar mensagem', icon: 'copy', action: () => copy(c.subject, 'Mensagem copiada') },
  ]);
}

function wipMenu(x, y) {
  showMenu(x, y, [
    { header: 'Alterações não commitadas' },
    { label: 'Preparar tudo', icon: 'plus', action: () => act('Preparando tudo…', () => rpost('stage-all')) },
    { label: 'Remover tudo do stage', icon: 'minus', disabled: !S.state.status.staged.length, action: () => act('Removendo do stage…', () => rpost('unstage-all')) },
    { label: 'Stash…', icon: 'stash', action: stashDialog },
    '-',
    { label: 'Descartar todas as alterações…', icon: 'trash', danger: true, action: discardAll },
  ]);
}

function refMenu(x, y, type, name) {
  const st = S.state, cur = st.head.branch, remotes = st.remotes.filter(r => !r.orphan).map(r => r.name);
  const items = [];
  if (type === 'local') {
    const br = st.branches.find(v => v.name === name); if (!br) return;
    items.push({ header: `Branch local ${name}` });
    if (!br.current) {
      items.push({ label: `Checkout ${name}`, icon: 'check', action: () => doCheckout('local', name) });
      if (cur) items.push({ label: `Merge ${name} em ${cur}`, icon: 'merge', action: () => doMerge(name) },
        { label: 'Merge com opções…', icon: 'merge', action: () => mergeDialog(name) },
        { label: `Rebase ${cur} sobre ${name}`, icon: 'rebase', action: () => doRebase(name) });
    } else {
      items.push({ label: 'Pull', icon: 'pull', disabled: !br.upstream, action: () => doPull() }, { label: br.upstream ? 'Push' : 'Push (publicar branch)…', icon: 'push', action: () => doPush() });
    }
    items.push('-', { label: `Criar branch a partir de ${name}…`, icon: 'branch', action: () => createBranchDialog(name) },
      { label: 'Criar tag aqui…', icon: 'tag', action: () => createTagDialog(br.sha) },
      { label: br.upstream ? `Upstream: ${br.upstream}…` : 'Definir upstream…', icon: 'cloud', action: () => upstreamDialog(br) },
      ...prMenuItems(br),
      '-', { label: 'Renomear…', icon: 'edit', action: () => renameBranchDialog(name) },
      { label: `Excluir ${name}…`, icon: 'trash', danger: true, disabled: br.current, action: () => deleteBranch(name) },
      '-', ...visibilityItems('local', name, br.current),
      '-', { label: 'Copiar nome', icon: 'copy', action: () => copy(name) });
  } else if (type === 'remote') {
    const { remote, branch } = splitRemote(name);
    const local = st.branches.find(v => v.name === branch);
    items.push({ header: `Branch remoto ${name}` },
      { label: local ? `Checkout ${branch} (local já existe)` : `Checkout (cria ${branch} local)`, icon: 'check', action: () => doCheckout('remote', name, { local: branch }) });
    if (cur) items.push({ label: `Merge ${name} em ${cur}`, icon: 'merge', action: () => doMerge(name) },
      { label: 'Merge com opções…', icon: 'merge', action: () => mergeDialog(name) },
      { label: `Rebase ${cur} sobre ${name}`, icon: 'rebase', action: () => doRebase(name) });
    items.push({ label: 'Criar branch local a partir daqui…', icon: 'branch', action: () => createBranchDialog(name) },
      '-', { label: `Fetch de ${remote}`, icon: 'fetch', action: () => doFetch(remote) },
      { label: `Excluir ${branch} de ${remote}…`, icon: 'trash', danger: true, action: () => deleteRemoteBranch(remote, branch) },
      '-', ...visibilityItems('remote', name),
      '-', { label: 'Copiar nome', icon: 'copy', action: () => copy(name) });
  } else if (type === 'tag') {
    const t = st.tags.find(v => v.name === name); if (!t) return;
    items.push({ header: `Tag ${name}` },
      { label: 'Checkout desta tag (HEAD destacado)', icon: 'check', action: () => doCheckout('commit', name) },
      { label: 'Criar branch aqui…', icon: 'branch', action: () => createBranchDialog(name) },
      '-', ...remotes.map(r => ({ label: `Enviar tag para ${r}`, icon: 'push', action: () => pushTag(name, r) })),
      '-', { label: 'Excluir tag local…', icon: 'trash', danger: true, action: () => deleteTag(name) },
      ...remotes.map(r => ({ label: `Excluir tag de ${r}…`, icon: 'trash', danger: true, action: () => deleteTagRemote(name, r) })),
      '-', ...visibilityItems('tag', name),
      '-', { label: 'Copiar nome', icon: 'copy', action: () => copy(name) });
  } else if (type === 'head') {
    items.push({ header: 'HEAD destacado' }, { label: 'Criar branch aqui…', icon: 'branch', action: () => createBranchDialog('HEAD') });
  }
  showMenu(x, y, items);
}

function remoteMenu(x, y, name) {
  const r = S.state.remotes.find(v => v.name === name);
  showMenu(x, y, [{ header: `Remoto ${name}` },
    { label: `Fetch de ${name}`, icon: 'fetch', disabled: r?.orphan, action: () => doFetch(name) },
    { label: 'Editar URL…', icon: 'edit', disabled: r?.orphan, action: () => editRemoteDialog(name) },
    { label: 'Copiar URL', icon: 'copy', disabled: !r?.url, action: () => copy(r.url) },
    r?.webUrl ? { label: 'Abrir no navegador', icon: 'external', action: () => openUrl(r.webUrl) } : null,
    r?.ssh && r.httpsUrl ? { label: r.account ? `Trocar para HTTPS (usar @${r.account.username})` : 'Trocar para HTTPS', icon: 'lock', action: () => remoteToHttps(name) } : null,
    r?.host && !r.account ? { label: `Conectar conta de ${r.host}…`, icon: 'user', action: () => addAccountDialog({ host: r.host }) } : null,
    '-', { label: 'Remover remoto…', icon: 'trash', danger: true, disabled: r?.orphan, action: () => removeRemote(name) }]);
}

function stashMenu(x, y, s) {
  showMenu(x, y, [{ header: `${s.ref} — ${s.message}` },
    { label: 'Aplicar', icon: 'pop', action: () => stashOp('apply', s) },
    { label: 'Aplicar e remover (pop)', icon: 'pop', action: () => stashOp('pop', s) },
    { label: 'Ver conteúdo', icon: 'file', action: () => selectCommit(s.sha) },
    '-', { label: 'Excluir stash…', icon: 'trash', danger: true, action: () => stashOp('drop', s) }]);
}

function dropMenu(src, tgt, x, y) {
  if (!src || (src.type === tgt.type && src.name === tgt.name)) return;
  if (!['local', 'remote'].includes(src.type)) return;
  const cur = S.state.head.branch;
  const tLabel = tgt.type === 'commit' ? tgt.sha.slice(0, 7) : tgt.name;
  const tRef = tgt.type === 'commit' ? tgt.sha : tgt.name;
  const items = [{ header: `${src.name}  →  ${tLabel}` }];
  if (cur && tgt.type === 'local' && tgt.name === cur) {
    items.push({ label: `Merge ${src.name} em ${cur}`, icon: 'merge', action: () => doMerge(src.name) },
      { label: 'Merge com opções…', icon: 'merge', action: () => mergeDialog(src.name) },
      { label: `Rebase ${cur} sobre ${src.name}`, icon: 'rebase', action: () => doRebase(src.name) });
  } else if (cur && src.type === 'local' && src.name === cur) {
    items.push({ label: `Rebase ${cur} sobre ${tLabel}`, icon: 'rebase', action: () => doRebase(tRef) });
    if (tgt.type !== 'commit' && tgt.type !== 'tag') items.push({ label: `Merge ${tLabel} em ${cur}`, icon: 'merge', action: () => doMerge(tRef) });
    items.push({ label: `Reset ${cur} para ${tLabel}…`, icon: 'reset', action: () => resetTo(tgt.sha, 'mixed') });
  } else if (tgt.type === 'local') {
    items.push({ label: `Checkout ${tgt.name} e merge ${src.name}`, icon: 'merge', action: async () => { if (await doCheckout('local', tgt.name)) await doMerge(src.name); } },
      { label: `Checkout ${tgt.name} e rebase sobre ${src.name}`, icon: 'rebase', action: async () => { if (await doCheckout('local', tgt.name)) await doRebase(src.name); } });
  } else {
    toast('Solte sobre o branch atual (ou arraste o branch atual) para fazer merge/rebase.', 'info');
    return;
  }
  showMenu(x, y, items);
}

function branchPicker() {
  if (!S.state) return;
  closeMenu();
  const r = $('#tb-branch').getBoundingClientRect();
  const menu = h('div', { class: 'menu picker' });
  const input = h('input', { type: 'text', placeholder: 'Filtrar branches ou digitar um nome novo…', spellcheck: 'false', autocomplete: 'off' });
  const list = h('div', { class: 'picker-list' });
  let items = [], kbd = 0;
  function render() {
    const raw = input.value.trim(), q = raw.toLowerCase(), st = S.state;
    items = [];
    for (const x of [...st.branches].sort((a, c) => natural(a.name, c.name))) if (x.name.toLowerCase().includes(q))
      items.push({ label: x.name, icon: x.current ? 'check' : 'branch', hint: x.current ? 'atual' : '', action: () => !x.current && doCheckout('local', x.name) });
    for (const rm of st.remotes) for (const x of rm.branches) {
      const full = `${rm.name}/${x.name}`;
      if (full.toLowerCase().includes(q) && !st.branches.some(y => y.name === x.name))
        items.push({ label: full, icon: 'cloud', hint: 'remoto', action: () => doCheckout('remote', full, { local: x.name }) });
    }
    if (raw && !st.branches.some(x => x.name === raw)) {
      const nm = raw.replace(/\s+/g, '-');
      items.push({ label: `Criar branch “${nm}” a partir do HEAD`, icon: 'plus', action: () => act('Criando branch…', () => rpost('branch', { name: nm, at: 'HEAD', checkout: true }), { success: `Branch ${nm} criado.` }) });
    }
    kbd = Math.max(0, Math.min(kbd, items.length - 1));
    list.innerHTML = '';
    if (!items.length) list.append(h('div', { class: 'menu-header' }, 'Nada encontrado'));
    items.slice(0, 300).forEach((it, i) => list.append(menuButton(it, i === kbd)));
  }
  input.addEventListener('input', () => { kbd = 0; render(); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { kbd = Math.min(items.length - 1, kbd + 1); render(); e.preventDefault(); list.children[kbd]?.scrollIntoView({ block: 'nearest' }); }
    else if (e.key === 'ArrowUp') { kbd = Math.max(0, kbd - 1); render(); e.preventDefault(); list.children[kbd]?.scrollIntoView({ block: 'nearest' }); }
    else if (e.key === 'Enter') { e.preventDefault(); const it = items[kbd]; closeMenu(); it?.action(); }
  });
  menu.append(input, list);
  render();
  placeMenu(menu, r.left, r.bottom + 4);
  input.focus();
}

function repoMenu() {
  const r = $('#tb-repo').getBoundingClientRect();
  showMenu(r.left, r.bottom + 4, [
    { header: 'Repositórios abertos' },
    ...S.tabs.map(t => ({ label: t.name, icon: t.path === S.repo ? 'check' : 'repo', hint: tildePath(t.path), action: () => activateTab(t.path) })),
    '-',
    { label: 'Abrir repositório…', icon: 'folder', hint: `${MOD}+O`, action: openRepoDialog },
    { label: 'Clonar repositório…', icon: 'download', action: cloneDialog },
    { label: 'Iniciar novo repositório…', icon: 'folder-plus', action: initDialog },
    '-',
    { label: 'Mostrar pasta no gerenciador de arquivos', icon: 'folder', action: () => rpost('reveal').catch(toastError) },
    { label: 'Abrir terminal aqui', icon: 'terminal', action: () => rpost('terminal').catch(toastError) },
    { label: 'Copiar caminho', icon: 'copy', action: () => copy(S.repo) },
    { label: 'Adicionar remoto…', icon: 'cloud', action: addRemoteDialog },
    '-',
    { label: 'Fechar esta aba', icon: 'x', action: () => closeTab(S.repo) },
  ]);
}

async function refreshActivity() {
  if ($('#activity').hidden) return;
  try {
    const r = await get('activity', S.repo ? { repo: S.repo } : {});
    const list = $('#act-list');
    const open = new Set($$('.act-item.open', list).map(x => x.dataset.id));
    list.innerHTML = '';
    if (!r.items.length) list.append(h('div', { class: 'act-row muted' }, 'Nenhum comando executado ainda nesta sessão.'));
    for (const a of r.items.slice().reverse()) {
      const item = h('div', { class: 'act-item', dataset: { id: a.id } });
      const t = new Date(a.time * 1000).toLocaleTimeString('pt-BR');
      const row = h('div', { class: 'act-row' }, h('span', { class: 't' }, t), h('span', { class: 's ' + (a.code === 0 ? 'ok' : 'fail'), html: a.code === 0 ? '✓' : '✗' }),
        h('span', { class: 'c', title: a.cmd }, a.cmd), h('span', { class: 'ms' }, a.ms ? `${a.ms} ms` : ''));
      item.append(row);
      const out = (a.out || '').trim(), err = (a.err || '').trim();
      if (out || err) {
        const pre = h('pre', { class: 'act-out' }, out, out && err ? '\n' : '', err ? h('span', { class: a.code ? 'err' : '' }, err) : null);
        pre.hidden = !open.has(String(a.id)); if (!pre.hidden) item.classList.add('open');
        row.addEventListener('click', () => { pre.hidden = !pre.hidden; item.classList.toggle('open', !pre.hidden); });
        item.append(pre);
      }
      list.append(item);
    }
  } catch {}
}
function toggleActivity() {
  const el = $('#activity'); el.hidden = !el.hidden;
  $('#tb-activity').classList.toggle('active', !el.hidden);
  if (!el.hidden) refreshActivity();
}

async function settingsDialog() {
  let idt = {};
  try { idt = await get('identity', S.repo ? { repo: S.repo } : {}); } catch (e) { toastError(e); }
  const v = await promptDialog({ title: 'Configurações', width: 500, okText: 'Salvar', fields: [
    { name: 'name', label: 'Seu nome (user.name)', value: idt.name, placeholder: 'Nome Sobrenome' },
    { name: 'email', label: 'Seu e-mail (user.email)', value: idt.email, placeholder: 'voce@exemplo.com' },
    S.repo ? { name: 'scope', label: 'Salvar nome/e-mail', type: 'select', value: idt.localName || idt.localEmail ? 'local' : 'global',
      options: [{ value: 'global', label: 'Para todos os repositórios (~/.gitconfig)' }, { value: 'local', label: 'Só para este repositório' }] } : null,
    { name: 'order', label: 'Ordem do grafo', type: 'select', value: settings.order,
      options: [{ value: 'date', label: 'Por data (padrão)' }, { value: 'topo', label: 'Topológica (agrupa os commits de cada branch)' }] },
    { name: 'limit', label: 'Commits carregados por vez', type: 'select', value: String(settings.limit), options: ['300', '1000', '2000', '5000', '20000'] },
    { name: 'pullMode', label: 'Botão Pull faz', type: 'select', value: settings.pullMode,
      options: [{ value: 'ff', label: 'Fast-forward se possível, senão merge' }, { value: 'ffonly', label: 'Somente fast-forward' }, { value: 'rebase', label: 'Rebase' }] },
    { name: 'theme', label: 'Tema', type: 'select', value: settings.theme,
      options: [{ value: 'dark', label: 'Escuro' }, { value: 'light', label: 'Claro' }, { value: 'system', label: 'Igual ao sistema' }] }].filter(Boolean) });
  if (!v) return;
  if ((v.name && v.name !== idt.name) || (v.email && v.email !== idt.email)) {
    try { await post('identity', { repo: S.repo, name: v.name, email: v.email, scope: v.scope || 'global' }); toast('Identidade salva.', 'ok'); } catch (e) { toastError(e); }
  }
  const reload = settings.order !== v.order || settings.limit !== +v.limit;
  Object.assign(settings, { order: v.order, limit: +v.limit, pullMode: v.pullMode, theme: v.theme });
  saveSettings();
  applyTheme();
  if (reload && S.repo) { S.limit = settings.limit; refresh({ log: true }); }
}

function initSplitters() {
  const sizes = store.get('sizes', {});
  for (const id of ['sidebar', 'detail']) if (sizes[id]) $('#' + id).style.width = sizes[id] + 'px';
  for (const sp of $$('.splitter')) {
    sp.addEventListener('mousedown', e => {
      e.preventDefault();
      const id = sp.dataset.target, el = $('#' + id), x0 = e.clientX, w0 = el.getBoundingClientRect().width;
      sp.classList.add('drag'); document.body.classList.add('resizing');
      const mv = ev => { const dx = ev.clientX - x0; el.style.width = Math.max(180, Math.min(760, id === 'sidebar' ? w0 + dx : w0 - dx)) + 'px'; };
      const up = () => {
        document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up);
        sp.classList.remove('drag'); document.body.classList.remove('resizing');
        sizes[id] = Math.round(el.getBoundingClientRect().width); store.set('sizes', sizes);
      };
      document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
    });
  }
}

function initKeys() {
  document.addEventListener('keydown', e => {
    const inField = e.target.matches?.('input, textarea, select, [contenteditable]');
    const mod = e.ctrlKey || e.metaKey;
    if (e.key === 'Escape') {
      if ($('#menu-layer').children.length) return closeMenu();
      if (modals.length) return modals[modals.length - 1].close(null);
      if (e.target.id === 'search' && e.target.value) { e.target.value = ''; runSearch(''); return; }
      if (inField) return e.target.blur();
      if (S.diff) return closeDiff();
      return;
    }
    if (modals.length) return;
    if (mod && e.key.toLowerCase() === 'o') { e.preventDefault(); openRepoDialog(); return; }
    if (!S.repo || !S.state) return;
    if (mod && e.key.toLowerCase() === 'f') { e.preventDefault(); if (S.diff) closeDiff(); $('#search').focus(); $('#search').select(); return; }
    if (mod && e.key.toLowerCase() === 'b' && !inField) { e.preventDefault(); branchPicker(); return; }
    if (mod && !inField && (e.key.toLowerCase() === 'z' || e.key.toLowerCase() === 'y')) {
      e.preventDefault(); doUndo(e.key.toLowerCase() === 'y' || e.shiftKey); return;
    }
    if (inField || S.diff) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'j' || e.key === 'k' || e.key === 'PageDown' || e.key === 'PageUp') {
      e.preventDefault();
      const step = e.key === 'PageDown' ? 15 : e.key === 'PageUp' ? -15 : (e.key === 'ArrowDown' || e.key === 'j') ? 1 : -1;
      const i = S.index.get(S.selected) ?? -1;
      const j = Math.max(0, Math.min(S.commits.length - 1, i + step));
      if (S.commits[j]) selectCommit(S.commits[j].sha);
    } else if (e.key === 'Home') { e.preventDefault(); if (S.commits[0]) selectCommit(S.commits[0].sha); }
    else if (e.key === 'End') { e.preventDefault(); const c = S.commits[S.commits.length - 1]; if (c) selectCommit(c.sha); }
  });
}

function initPlatform() {
  document.documentElement.dataset.os = IS_MAC ? 'mac' : /Win/.test(navigator.platform) ? 'win' : 'linux';
  if (!IS_MAC) return;
  for (const el of $$('[title*="Ctrl+"], [placeholder*="Ctrl+"]')) {
    for (const a of ['title', 'placeholder']) if (el.getAttribute(a)) el.setAttribute(a, el.getAttribute(a).replace(/Ctrl\+/g, '⌘'));
  }
}

function initIcons() {
  for (const el of $$('[data-icon]')) {
    const svg = icon(el.dataset.icon, el.tagName === 'I' ? 18 : 17);
    if (el.tagName === 'I') el.outerHTML = svg; else el.insertAdjacentHTML('afterbegin', svg);
  }
  $$('#toolbar .tb-caret svg, .tb-select svg').forEach(s => { s.setAttribute('width', 13); s.setAttribute('height', 13); });
  $$('#search-box svg').forEach(s => { s.setAttribute('width', 14); s.setAttribute('height', 14); });
  $$('.side-filter svg').forEach(s => { s.setAttribute('width', 13); s.setAttribute('height', 13); });
}

function initToolbar() {
  $('#tab-add').onclick = () => (S.repo ? showWelcome() : openRepoDialog());
  $('#tb-repo').onclick = repoMenu;
  $('#tb-branch').onclick = branchPicker;
  $('#tb-pull').onclick = () => doPull();
  $('#tb-pull-menu').onclick = e => {
    const r = e.currentTarget.getBoundingClientRect(), m = settings.pullMode;
    const set = mode => { settings.pullMode = mode; saveSettings(); doPull(mode); };
    showMenu(r.left - 150, r.bottom + 4, [
      { label: 'Fetch de todos os remotos', icon: 'fetch', action: () => doFetch() }, '-',
      { header: 'Pull (vira o padrão do botão)' },
      { label: 'Fast-forward se possível', icon: m === 'ff' ? 'check' : null, action: () => set('ff') },
      { label: 'Somente fast-forward', icon: m === 'ffonly' ? 'check' : null, action: () => set('ffonly') },
      { label: 'Rebase', icon: m === 'rebase' ? 'check' : null, action: () => set('rebase') }]);
  };
  $('#tb-push').onclick = () => doPush();
  $('#tb-push-menu').onclick = e => {
    const r = e.currentTarget.getBoundingClientRect();
    showMenu(r.left - 150, r.bottom + 4, [
      { label: 'Push', icon: 'push', action: () => doPush() },
      { label: 'Push para outro remoto/branch…', icon: 'push', action: () => doPush({ choose: true }) },
      '-', { label: 'Force push (com lease)…', icon: 'alert', danger: true, action: () => doPush({ force: true }) }]);
  };
  $('#tb-fetch').onclick = () => doFetch();
  $('#tb-undo').onclick = () => doUndo(false);
  $('#tb-redo').onclick = () => doUndo(true);
  $('#graph-filter').addEventListener('click', e => { if (e.target.closest('[data-gf=clear]')) setGraphFilter({ hide: [], solo: [] }); });
  $('#tb-newbranch').onclick = () => createBranchDialog(S.state?.head.branch || 'HEAD');
  $('#tb-stash').onclick = () => (S.wipCount ? act('Guardando stash…', () => rpost('stash', { untracked: true }), { success: 'Alterações guardadas no stash.' }) : null);
  $('#tb-pop').onclick = () => S.state?.stashes[0] && stashOp('pop', S.state.stashes[0]);
  $('#tb-terminal').onclick = () => rpost('terminal').catch(toastError);
  $('#tb-folder').onclick = () => rpost('reveal').catch(toastError);
  $('#tb-activity').onclick = toggleActivity;
  $('#act-close').onclick = toggleActivity;
  $('#tb-settings').onclick = settingsDialog;
  $('#tb-accounts').onclick = accountsDialog;
  $('#tb-account').onclick = accountMenu;
  $('#opbanner').addEventListener('click', e => { const bt = e.target.closest('[data-op]'); if (bt) opAction(bt.dataset.op); });
  let st = 0;
  $('#search').addEventListener('input', e => { clearTimeout(st); st = setTimeout(() => runSearch(e.target.value), 140); });
  $('#search').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); if (S.search.q !== e.target.value.trim().toLowerCase()) runSearch(e.target.value); else jumpHit(S.search.cur + (e.shiftKey ? -1 : 1)); } });
  $('#search-next').onclick = () => jumpHit(S.search.cur + 1);
  $('#search-prev').onclick = () => jumpHit(S.search.cur - 1);
}

async function init() {
  applyTheme();
  matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => { if (settings.theme === 'system') applyTheme(); });
  initPlatform(); initIcons(); initToolbar(); initSidebar(); initGraph(); initDetail(); initDiff(); initSplitters(); initKeys();
  renderTabs();

  setInterval(async () => {
    if (!S.repo || !S.state || document.hidden || busyN || refreshing || modals.length) return;
    try { const fp = await rget('fingerprint'); if (fp.statusSig !== S.state.statusSig || fp.refsSig !== S.state.refsSig) refresh(); } catch {}
  }, 2500);
  window.addEventListener('focus', () => { if (S.state && !busyN) refresh(); });
  setInterval(() => get('ping').catch(() => {}), 20000);

  const m = /#open=(.+)$/.exec(location.hash);
  if (m) history.replaceState(null, '', '/');
  const active = store.get('active', null);
  loadAccounts();
  if (m) await openRepo(decodeURIComponent(m[1]));
  else if (active && S.tabs.some(t => t.path === active)) await activateTab(active);
  else if (S.tabs.length) await activateTab(S.tabs[0].path);
  else showWelcome();
}

init();

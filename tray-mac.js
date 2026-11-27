// Ícone do Polvo na barra de menus do macOS.
//
// Roda com o osascript que já vem no sistema (JavaScript for Automation + ponte ObjC),
// então não precisa instalar nada. O polvo.py inicia este script e passa a URL e o token
// por variáveis de ambiente (POLVO_URL, POLVO_TOKEN, POLVO_ICON).
//
// Menu: abrir janela · repositórios recentes · encerrar. O script sai sozinho quando o
// servidor para de responder.

ObjC.import('Cocoa');

const env = $.NSProcessInfo.processInfo.environment;
const getenv = k => { const v = env.objectForKey(k); return v && !v.isNil() ? ObjC.unwrap(v) : ''; };
const BASE = getenv('POLVO_URL');
const TOKEN = getenv('POLVO_TOKEN');
const ICON = getenv('POLVO_ICON');
const SELFTEST = getenv('POLVO_TRAY_SELFTEST') === '1';

function api(method, name, body) {
  const req = $.NSMutableURLRequest.requestWithURL($.NSURL.URLWithString(BASE + 'api/' + name));
  req.HTTPMethod = method;
  req.timeoutInterval = 4;
  req.setValueForHTTPHeaderField(TOKEN, 'X-Polvo-Token');
  if (body) {
    req.setValueForHTTPHeaderField('application/json', 'Content-Type');
    req.HTTPBody = $(JSON.stringify(body)).dataUsingEncoding($.NSUTF8StringEncoding);
  }
  const resp = Ref(), err = Ref();
  const data = $.NSURLConnection.sendSynchronousRequestReturningResponseError(req, resp, err);
  if (!data || data.isNil()) return null;
  try { return JSON.parse(ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding))); }
  catch (e) { return {}; }
}

const app = $.NSApplication.sharedApplication;
let failures = 0, lastRecent = null, target = null, item = null;

function menuItem(title, action, repr) {
  const mi = $.NSMenuItem.alloc.initWithTitleActionKeyEquivalent(title, action || null, '');
  if (action) mi.target = target;
  if (repr) mi.representedObject = $(repr);
  return mi;
}

function buildMenu(recent) {
  const menu = $.NSMenu.alloc.init;
  menu.autoenablesItems = false;
  menu.addItem(menuItem('Abrir janela do Polvo', 'openWindow:'));
  menu.addItem($.NSMenuItem.separatorItem);
  const header = menuItem('Repositórios recentes');
  header.enabled = false;
  menu.addItem(header);
  const list = (recent || []).filter(r => r.exists).slice(0, 12);
  if (!list.length) { const none = menuItem('  (nenhum)'); none.enabled = false; menu.addItem(none); }
  for (const r of list) {
    const mi = menuItem(r.name, 'openRecent:', r.path);
    mi.toolTip = r.path;
    menu.addItem(mi);
  }
  menu.addItem($.NSMenuItem.separatorItem);
  menu.addItem(menuItem('Encerrar Polvo', 'quit:'));
  return menu;
}

function tick() {
  const r = api('GET', 'recent');
  if (!r) {
    if (++failures >= 3) app.terminate(null);
    return;
  }
  failures = 0;
  const key = JSON.stringify(r.recent || []);
  if (key !== lastRecent) { lastRecent = key; item.menu = buildMenu(r.recent); }
}

ObjC.registerSubclass({
  name: 'PolvoTrayTarget',
  superclass: 'NSObject',
  methods: {
    'openWindow:': { types: ['void', ['id']], implementation: () => { api('POST', 'window', {}); } },
    'openRecent:': { types: ['void', ['id']], implementation: sender => { api('POST', 'window', { repo: ObjC.unwrap(sender.representedObject) }); } },
    'quit:': { types: ['void', ['id']], implementation: () => { api('POST', 'quit', {}); app.terminate(null); } },
    'tick:': { types: ['void', ['id']], implementation: () => tick() },
  },
});

target = $.PolvoTrayTarget.alloc.init;
app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
item = $.NSStatusBar.systemStatusBar.statusItemWithLength($.NSVariableStatusItemLength);
const img = ICON ? $.NSImage.alloc.initWithContentsOfFile(ICON) : null;
if (img && !img.isNil()) { img.size = $.NSMakeSize(18, 18); item.button.image = img; }
else item.button.title = '🐙';
item.button.toolTip = 'Polvo';
tick();
if (!item.menu || item.menu.isNil()) item.menu = buildMenu([]);

if (SELFTEST) {
  // Usado pelos testes: imprime os itens do menu e sai.
  const m = item.menu, titles = [];
  for (let i = 0; i < m.numberOfItems; i++) { const t = ObjC.unwrap(m.itemAtIndex(i).title); if (t) titles.push(t); }
  $.NSStatusBar.systemStatusBar.removeStatusItem(item);
  titles.join('\n');
} else {
  $.NSTimer.scheduledTimerWithTimeIntervalTargetSelectorUserInfoRepeats(5, target, 'tick:', null, true);
  app.run;
}

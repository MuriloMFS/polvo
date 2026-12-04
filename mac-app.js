// Polvo.app — app nativo do macOS.
//
// O install.sh compila este arquivo com o `osacompile` (JavaScript for Automation, que já vem
// no sistema) num app "stay-open" e troca o ícone. Assim o Polvo tem janela própria (WebKit),
// ícone e nome no Dock e no ⌘Tab, menus do macOS (Editar com copiar/colar, Janela…) e o
// ícone 🐙 na barra de menus — sem Chrome e sem instalar nada.
//
// O app inicia o polvo.py em modo --app-host (servidor sem navegador), passa um token gerado
// aqui e lê a URL no --ready-file. Ao sair, a entrada padrão do servidor fecha e ele encerra junto.
//
// Para testar sem instalar:  osascript -l JavaScript mac-app.js
// (POLVO_APP_SELFTEST=<pasta> grava um relatório e uma captura da janela e sai.)

ObjC.import('Cocoa');
ObjC.import('WebKit');
ObjC.import('stdlib');

const POLVO_DIR_BUILD = '__POLVO_DIR__';
const app = $.NSApplication.sharedApplication;
const fm = $.NSFileManager.defaultManager;
const env = $.NSProcessInfo.processInfo.environment;
const getenv = k => { const v = env.objectForKey(k); return v && !v.isNil() ? ObjC.unwrap(v) : ''; };
const SELFTEST = getenv('POLVO_APP_SELFTEST');

let POLVO_DIR = '', BASE = '', TOKEN = '', CONF = '';
let task = null, stdinPipe = null, win = null, web = null, statusItem = null, target = null;
let lastRecent = null, ticks = 0, selftestDone = false, quitting = false;

function scriptDir() {
  // Rodando pelo osascript (desenvolvimento): a pasta deste arquivo vem do argumento.
  const args = ObjC.unwrap($.NSProcessInfo.processInfo.arguments).map(a => ObjC.unwrap(a));
  let js = args.find(a => /mac-app\.js$/.test(a));
  if (!js) return '';
  if (!js.startsWith('/')) js = ObjC.unwrap(fm.currentDirectoryPath) + '/' + js;
  return ObjC.unwrap($(js).stringByStandardizingPath.stringByDeletingLastPathComponent);
}

function alert(title, text) {
  if (SELFTEST) {  // nos testes, nunca abre janela modal: registra e segue
    $(JSON.stringify({ alert: title, text })).writeToFileAtomicallyEncodingError(SELFTEST + '/alert.json', true, $.NSUTF8StringEncoding, null);
    return;
  }
  app.activateIgnoringOtherApps(true);
  const a = $.NSAlert.alloc.init;
  a.messageText = title;
  a.informativeText = text || '';
  a.runModal;
}

function readFile(path) {
  const s = $.NSString.stringWithContentsOfFileEncodingError(path, $.NSUTF8StringEncoding, null);
  return s && !s.isNil() ? ObjC.unwrap(s) : '';
}

function api(method, name, body) {
  const req = $.NSMutableURLRequest.requestWithURL($.NSURL.URLWithString(BASE + 'api/' + name));
  req.HTTPMethod = method;
  req.timeoutInterval = 4;
  req.setValueForHTTPHeaderField(TOKEN, 'X-Polvo-Token');
  if (body) {
    req.setValueForHTTPHeaderField('application/json', 'Content-Type');
    req.HTTPBody = $(JSON.stringify(body)).dataUsingEncoding($.NSUTF8StringEncoding);
  }
  const data = $.NSURLConnection.sendSynchronousRequestReturningResponseError(req, Ref(), Ref());
  if (!data || data.isNil()) return null;
  try { return JSON.parse(ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding))); }
  catch (e) { return {}; }
}

// ---------------------------------------------------------------- servidor

function startServer() {
  CONF = ObjC.unwrap($.NSHomeDirectory()) + '/Library/Application Support/Polvo';
  fm.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(CONF, true, $(), null);
  const ready = `${CONF}/app-ready-${$.NSProcessInfo.processInfo.processIdentifier}`;
  fm.removeItemAtPathError(ready, null);
  const logPath = CONF + '/polvo-app.log';
  fm.createFileAtPathContentsAttributes(logPath, $.NSData.data, $());
  const log = $.NSFileHandle.fileHandleForWritingAtPath(logPath);

  TOKEN = (ObjC.unwrap($.NSUUID.UUID.UUIDString) + ObjC.unwrap($.NSUUID.UUID.UUIDString)).replace(/-/g, '');
  const e = $.NSMutableDictionary.dictionaryWithDictionary(env);
  e.setObjectForKey($('/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:' + getenv('PATH')), 'PATH');
  e.setObjectForKey($(TOKEN), 'POLVO_APP_TOKEN');
  e.setObjectForKey($('1'), 'PYTHONUNBUFFERED');

  task = $.NSTask.alloc.init;
  task.executableURL = $.NSURL.fileURLWithPath('/usr/bin/env');
  task.arguments = $(['python3', POLVO_DIR + '/polvo.py', '--app-host', '--ready-file', ready]);
  task.environment = e;
  task.currentDirectoryURL = $.NSURL.fileURLWithPath(ObjC.unwrap($.NSHomeDirectory()));
  stdinPipe = $.NSPipe.pipe;
  task.standardInput = stdinPipe;
  task.standardOutput = log;
  task.standardError = log;
  if (!task.launchAndReturnError(null)) {
    alert('Não foi possível iniciar o Polvo', 'O python3 não foi encontrado. Instale o Python 3 (ex.: brew install python).');
    return false;
  }
  const until = Date.now() + 20000;
  while (Date.now() < until) {
    $.NSRunLoop.currentRunLoop.runModeBeforeDate($.NSDefaultRunLoopMode, $.NSDate.dateWithTimeIntervalSinceNow(0.1));
    if (fm.fileExistsAtPath(ready)) { BASE = readFile(ready).trim(); fm.removeItemAtPathError(ready, null); break; }
    if (!task.isRunning) break;
  }
  if (!BASE) {
    const tail = readFile(logPath).split('\n').slice(-12).join('\n');
    alert('O servidor do Polvo não iniciou', `Pasta: ${POLVO_DIR}\n\n${tail || '(sem mensagens)'}\n\nLog completo: ${logPath}`);
    stopServer();
    return false;
  }
  return true;
}

// Encerra o app de vez. Se o macOS não fechar em 1,5s (ex.: janela em tela cheia), sai à força:
// nunca fica um processo sem janela (a "tela preta") para trás.
function quitApp() {
  quitting = true;
  stopServer();
  target.performSelectorWithObjectAfterDelay('forceQuit:', null, 1.5);
  app.terminate(null);
}

function stopServer() {
  if (!task) return;
  try { stdinPipe.fileHandleForWriting.closeFile; } catch (e) {}
  try { if (task.isRunning) task.terminate; } catch (e) {}
  task = null;
}

// ---------------------------------------------------------------- janela

function evalJs(code, done) {
  if (!web) return;
  web.evaluateJavaScriptCompletionHandler(code, (r, err) => {
    if (done) done(r && !r.isNil() ? ObjC.unwrap(r) : null, err && !err.isNil() ? ObjC.unwrap(err.localizedDescription) : null);
  });
}

function makeWindow(url) {
  const style = $.NSWindowStyleMaskTitled | $.NSWindowStyleMaskClosable | $.NSWindowStyleMaskMiniaturizable | $.NSWindowStyleMaskResizable;
  win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer($.NSMakeRect(0, 0, 1500, 920), style, $.NSBackingStoreBuffered, false);
  win.releasedWhenClosed = false;
  win.title = 'Polvo';
  win.minSize = $.NSMakeSize(900, 560);
  win.backgroundColor = $.NSColor.colorWithSRGBRedGreenBlueAlpha(0.086, 0.094, 0.11, 1);
  win.center;
  win.setFrameAutosaveName('PolvoMain');
  win.tabbingMode = $.NSWindowTabbingModeDisallowed;
  const cfg = $.WKWebViewConfiguration.alloc.init;
  cfg.preferences.setValueForKey($.NSNumber.numberWithBool(true), 'developerExtrasEnabled');
  web = $.WKWebView.alloc.initWithFrameConfiguration(win.contentView.bounds, cfg);
  web.autoresizingMask = $.NSViewWidthSizable | $.NSViewHeightSizable;
  web.setValueForKey($.NSNumber.numberWithBool(false), 'drawsBackground');
  win.contentView.addSubview(web);
  win.delegate = target;
  web.loadRequest($.NSURLRequest.requestWithURL($.NSURL.URLWithString(url)));
}

function showWindow() {
  if (!win) return;
  if (win.isMiniaturized) win.deminiaturize(null);
  win.makeKeyAndOrderFront(null);
  app.activateIgnoringOtherApps(true);
}

function openRepo(path) {
  showWindow();
  if (path) evalJs(`typeof openRepo === 'function' ? (openRepo(${JSON.stringify(path)}), 'ok') : 'sem openRepo'`);
}

// ---------------------------------------------------------------- menus

function item(title, action, key, opts = {}) {
  const mi = $.NSMenuItem.alloc.initWithTitleActionKeyEquivalent(title, action || null, key || '');
  if (opts.mods != null) mi.keyEquivalentModifierMask = opts.mods;
  if (opts.mine) mi.target = target;
  if (opts.repr) mi.representedObject = $(opts.repr);
  return mi;
}

function submenu(main, title, items) {
  const top = item(title);
  const m = $.NSMenu.alloc.initWithTitle(title);
  for (const it of items) m.addItem(it || $.NSMenuItem.separatorItem);
  top.submenu = m;
  main.addItem(top);
  return m;
}

function buildMainMenu() {
  const CMD = $.NSEventModifierFlagCommand, SHIFT = $.NSEventModifierFlagShift, OPT = $.NSEventModifierFlagOption;
  const main = $.NSMenu.alloc.init;
  submenu(main, 'Polvo', [
    item('Sobre o Polvo', 'orderFrontStandardAboutPanel:'), null,
    item('Ocultar o Polvo', 'hide:', 'h'), item('Ocultar os outros', 'hideOtherApplications:', 'h', { mods: CMD | OPT }),
    item('Mostrar todos', 'unhideAllApplications:'), null,
    item('Encerrar o Polvo', 'terminate:', 'q')]);
  submenu(main, 'Editar', [
    item('Desfazer', 'undo:', 'z'), item('Refazer', 'redo:', 'z', { mods: CMD | SHIFT }), null,
    item('Recortar', 'cut:', 'x'), item('Copiar', 'copy:', 'c'), item('Colar', 'paste:', 'v'),
    item('Selecionar tudo', 'selectAll:', 'a')]);
  submenu(main, 'Visualizar', [
    item('Recarregar', 'reloadPage:', 'r', { mine: true }), null,
    item('Tamanho real', 'zoomReset:', '0', { mine: true }), item('Aumentar', 'zoomIn:', '=', { mine: true }),
    item('Diminuir', 'zoomOut:', '-', { mine: true }), null,
    item('Ferramentas de desenvolvedor', 'devTools:', 'i', { mine: true, mods: CMD | OPT })]);
  const winMenu = submenu(main, 'Janela', [
    item('Minimizar', 'performMiniaturize:', 'm'), item('Zoom', 'performZoom:'), item('Fechar janela', 'performClose:', 'w'), null,
    item('Janela do Polvo', 'openWindow:', '1', { mine: true })]);
  app.mainMenu = main;
  app.windowsMenu = winMenu;
}

function buildStatusMenu(recent) {
  const menu = $.NSMenu.alloc.init;
  menu.autoenablesItems = false;
  menu.addItem(item('Abrir janela do Polvo', 'openWindow:', '', { mine: true }));
  menu.addItem($.NSMenuItem.separatorItem);
  const header = item('Repositórios recentes');
  header.enabled = false;
  menu.addItem(header);
  const list = (recent || []).filter(r => r.exists).slice(0, 12);
  if (!list.length) { const none = item('  (nenhum)'); none.enabled = false; menu.addItem(none); }
  for (const r of list) {
    const mi = item(r.name, 'openRecent:', '', { mine: true, repr: r.path });
    mi.toolTip = r.path;
    menu.addItem(mi);
  }
  menu.addItem($.NSMenuItem.separatorItem);
  menu.addItem(item('Encerrar o Polvo', 'quit:', '', { mine: true }));
  return menu;
}

// ---------------------------------------------------------------- ciclo

function tick() {
  ticks++;
  if (!task || !task.isRunning) {
    if (quitting) return;
    quitting = true;
    alert('O servidor do Polvo parou', `Veja o log em ${CONF}/polvo-app.log`);
    app.terminate(null);
    return;
  }
  const ev = api('GET', 'app-events');
  for (const e of (ev && ev.events) || []) openRepo(e.open);
  if (ticks % 5 === 1) {
    const r = api('GET', 'recent');
    const key = JSON.stringify((r && r.recent) || []);
    if (r && key !== lastRecent) { lastRecent = key; statusItem.menu = buildStatusMenu(r.recent); }
  }
  const t = web && web.title && !web.title.isNil() ? ObjC.unwrap(web.title) : '';
  if (win && ObjC.unwrap(win.title) !== (t || 'Polvo')) win.title = t || 'Polvo';
  if (SELFTEST && !selftestDone && ticks >= 5) runSelftest();
}

function runSelftest() {
  selftestDone = true;
  evalJs(`JSON.stringify({ title: document.title, openRepo: typeof openRepo, state: !!(window.S && S.state),
    welcome: !!document.querySelector('#welcome:not([hidden])'), toolbar: !document.querySelector('#toolbar').hidden,
    accounts: typeof accountsDialog, os: document.documentElement.dataset.os,
    bg: getComputedStyle(document.body).backgroundColor })`, (res, err) => {
    const out = { page: res, error: err, window: ObjC.unwrap(win.title), visible: win.isVisible,
      bundle: ObjC.unwrap($.NSBundle.mainBundle.bundleIdentifier), dockIcon: app.activationPolicy == $.NSApplicationActivationPolicyRegular,
      statusItem: !!statusItem && !statusItem.button.isNil(), base: BASE.replace(/\d+\/$/, 'PORTA/') };
    $(JSON.stringify(out, null, 1)).writeToFileAtomicallyEncodingError(SELFTEST + '/result.json', true, $.NSUTF8StringEncoding, null);
    web.takeSnapshotWithConfigurationCompletionHandler($.WKSnapshotConfiguration.alloc.init, (img) => {
      if (img && !img.isNil()) {
        const rep = $.NSBitmapImageRep.imageRepWithData(img.TIFFRepresentation);
        rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(SELFTEST + '/janela.png', true);
      }
      // POLVO_APP_SELFTEST_CLOSE=1: encerra pelo botão de fechar, para testar esse caminho.
      if (getenv('POLVO_APP_SELFTEST_CLOSE')) win.performClose(null); else app.terminate(null);
    });
  });
}

ObjC.registerSubclass({
  name: 'PolvoAppTarget',
  superclass: 'NSObject',
  methods: {
    'openWindow:': { types: ['void', ['id']], implementation: () => showWindow() },
    'openRecent:': { types: ['void', ['id']], implementation: s => openRepo(ObjC.unwrap(s.representedObject)) },
    'quit:': { types: ['void', ['id']], implementation: () => quitApp() },
    'tick:': { types: ['void', ['id']], implementation: () => tick() },
    'reloadPage:': { types: ['void', ['id']], implementation: () => web && web.reload },
    'zoomIn:': { types: ['void', ['id']], implementation: () => { web.pageZoom = Math.min(2, web.pageZoom + 0.1); } },
    'zoomOut:': { types: ['void', ['id']], implementation: () => { web.pageZoom = Math.max(0.5, web.pageZoom - 0.1); } },
    'zoomReset:': { types: ['void', ['id']], implementation: () => { web.pageZoom = 1; } },
    'devTools:': { types: ['void', ['id']], implementation: () => {
      try { web.valueForKey('_inspector').performSelector('show'); } catch (e) {}
    } },
    // Fechar a janela encerra o Polvo (como o GitKraken). Só esconder deixava uma tela preta
    // quando a janela estava em tela cheia, e o app ficava rodando sem janela.
    'windowShouldClose:': { types: ['bool', ['id']], implementation: () => { quitApp(); return true; } },
    'forceQuit:': { types: ['void', ['id']], implementation: () => { stopServer(); $.exit(0); } },
    'appActive:': { types: ['void', ['id']], implementation: () => { if (win && !win.isVisible && !SELFTEST) showWindow(); } },
    'willTerminate:': { types: ['void', ['id']], implementation: () => stopServer() },
  },
});

function main() {
  POLVO_DIR = POLVO_DIR_BUILD.startsWith('__') ? scriptDir() : POLVO_DIR_BUILD;
  target = $.PolvoAppTarget.alloc.init;
  app.setActivationPolicy($.NSApplicationActivationPolicyRegular);
  const icon = $.NSImage.alloc.initWithContentsOfFile(POLVO_DIR + '/web/icon.png');
  if (icon && !icon.isNil()) app.applicationIconImage = icon;
  buildMainMenu();
  if (!fm.fileExistsAtPath(POLVO_DIR + '/polvo.py')) {
    alert('Pasta do Polvo não encontrada', `O app procura o polvo.py em:\n${POLVO_DIR}\n\nSe você moveu a pasta, rode o ./install.sh de novo.`);
    app.terminate(null);
    return;
  }
  if (!startServer()) { app.terminate(null); return; }

  const nc = $.NSNotificationCenter.defaultCenter;
  nc.addObserverSelectorNameObject(target, 'willTerminate:', $.NSApplicationWillTerminateNotification, null);
  nc.addObserverSelectorNameObject(target, 'appActive:', $.NSApplicationDidBecomeActiveNotification, null);

  statusItem = $.NSStatusBar.systemStatusBar.statusItemWithLength($.NSVariableStatusItemLength);
  const small = $.NSImage.alloc.initWithContentsOfFile(POLVO_DIR + '/web/icon.png');
  if (small && !small.isNil()) { small.size = $.NSMakeSize(18, 18); statusItem.button.image = small; }
  else statusItem.button.title = '🐙';
  statusItem.button.toolTip = 'Polvo';
  statusItem.menu = buildStatusMenu([]);

  // Repositório pedido antes de a janela existir (ex.: comando `polvo` no Terminal) já abre direto.
  const first = ((api('GET', 'app-events') || {}).events || []).map(e => e.open).filter(Boolean).pop();
  makeWindow(BASE + (first ? '#open=' + encodeURIComponent(first) : ''));
  showWindow();
  tick();
  $.NSTimer.scheduledTimerWithTimeIntervalTargetSelectorUserInfoRepeats(1, target, 'tick:', null, true);
}

// Num app compilado (stay-open) o próprio app mantém o laço de eventos; pelo osascript, rodamos o laço aqui.
function run() {
  main();
  if (ObjC.unwrap($.NSBundle.mainBundle.bundleIdentifier) !== 'local.polvo.gitclient') app.run;
}

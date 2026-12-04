#!/usr/bin/env python3
"""Polvo no Linux com janela própria (GTK + WebKitGTK), equivalente ao Polvo.app do macOS.

- Sobe o servidor do Polvo (polvo.py --app-host) e mostra a interface numa janela nativa,
  com o ícone do Polvo na barra de tarefas (o .desktop usa StartupWMClass=Polvo).
- Fechar a janela encerra o Polvo de vez: o servidor para junto (ele encerra quando a entrada
  padrão fecha, então também para se este processo morrer).
- Se já houver uma janela aberta, só pede a ela que mostre o repositório e sai.

Precisa do PyGObject com WebKitGTK (Debian/Ubuntu: sudo apt install python3-gi gir1.2-webkit2-4.1).
`linux-app.py --check` diz se está tudo instalado (código 0 = ok).
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import uuid

HERE = os.path.dirname(os.path.realpath(__file__))
POLVO = os.path.join(HERE, 'polvo.py')
CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'polvo')
LOCK = os.path.join(CONF, 'linux-app.json')
PENDING = os.path.join(CONF, 'pending-open')
SELFTEST = os.environ.get('POLVO_APP_SELFTEST', '')


def load_gi():
    import gi
    last = None
    for wk in ('4.1', '4.0'):
        try:
            gi.require_version('Gtk', '3.0')
            gi.require_version('Gdk', '3.0')
            gi.require_version('WebKit2', wk)
            from gi.repository import Gdk, GLib, Gtk, WebKit2
            return Gtk, Gdk, GLib, WebKit2
        except (ValueError, ImportError) as e:
            last = e
    raise ImportError(f'WebKitGTK não encontrado ({last})')


def api(url, token, method, name, body=None):
    req = urllib.request.Request(url + 'api/' + name, method=method, headers={'X-Polvo-Token': token, 'Content-Type': 'application/json'},
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=4) as r:
        return json.loads(r.read().decode() or 'null')


def running_instance():
    """URL de uma janela do Polvo já aberta (ou None)."""
    try:
        with open(LOCK, encoding='utf-8') as fh:
            info = json.load(fh)
        os.kill(int(info['pid']), 0)
        with urllib.request.urlopen(info['url'] + 'healthz', timeout=1) as r:
            if r.read().decode().strip() == 'polvo':
                return info['url']
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def ask_existing(url, repo):
    with urllib.request.urlopen(url, timeout=3) as r:
        tok = re.search(r'polvo-token" content="([^"]+)', r.read().decode()).group(1)
    api(url, tok, 'POST', 'window', {'repo': repo})


def start_server():
    os.makedirs(CONF, exist_ok=True)
    ready = os.path.join(CONF, f'app-ready-{os.getpid()}')
    token = uuid.uuid4().hex + uuid.uuid4().hex
    log = open(os.path.join(CONF, 'polvo-app.log'), 'ab')
    env = dict(os.environ, POLVO_APP_TOKEN=token, PYTHONUNBUFFERED='1')
    proc = subprocess.Popen([sys.executable, POLVO, '--app-host', '--ready-file', ready], stdin=subprocess.PIPE,
                            stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    for _ in range(200):
        if proc.poll() is not None:
            break
        if os.path.exists(ready):
            with open(ready, encoding='utf-8') as fh:
                url = fh.read().strip()
            os.remove(ready)
            if url:
                return proc, url, token
        time.sleep(0.1)
    proc.kill()
    sys.exit(f'O servidor do Polvo não iniciou. Veja {os.path.join(CONF, "polvo-app.log")}')


def main():
    if '--check' in sys.argv:
        try:
            load_gi()
        except Exception as e:
            print(e)
            sys.exit(1)
        print('ok')
        return
    repo = next((os.path.realpath(a) for a in sys.argv[1:] if not a.startswith('-')), None)
    url = running_instance()
    if url:
        ask_existing(url, repo)
        return
    Gtk, Gdk, GLib, WebKit2 = load_gi()
    os.makedirs(CONF, exist_ok=True)
    if repo:
        with open(PENDING, 'w', encoding='utf-8') as fh:
            fh.write(repo)
    proc, url, token = start_server()
    with open(LOCK + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump({'pid': os.getpid(), 'url': url}, fh)
    os.replace(LOCK + '.tmp', LOCK)

    GLib.set_prgname('polvo')          # vira o WM_CLASS / app_id: casa com o polvo.desktop (ícone certo na barra)
    GLib.set_application_name('Polvo')
    icon = os.path.join(HERE, 'web', 'icon.png')
    if os.path.isfile(icon):
        Gtk.Window.set_default_icon_from_file(icon)

    win = Gtk.Window(title='Polvo')
    win.set_default_size(1500, 920)
    win.set_position(Gtk.WindowPosition.CENTER)
    web = WebKit2.WebView()
    s = web.get_settings()
    s.set_enable_developer_extras(True)
    s.set_javascript_can_access_clipboard(True)
    win.add(web)

    state = {'quitting': False, 'zoom': 1.0, 'loaded': False}

    def quit_app(*_):
        if state['quitting']:
            return False
        state['quitting'] = True
        try:
            proc.stdin.close()      # o servidor encerra quando a entrada padrão fecha
        except OSError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.terminate()
        try:
            with open(LOCK, encoding='utf-8') as fh:
                if json.load(fh).get('pid') == os.getpid():
                    os.remove(LOCK)
        except (OSError, ValueError):
            pass
        Gtk.main_quit()
        return False

    def external(uri):
        if not uri or uri.startswith(url):
            return
        try:
            subprocess.Popen(['xdg-open', uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:  # sem xdg-utils (ex.: NixOS mínimo): navegador padrão pelo Python
            import webbrowser
            webbrowser.open(uri)

    def on_policy(view, decision, kind):
        # Links para fora do Polvo (e janelas novas) abrem no navegador padrão.
        if kind == WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION:
            external(decision.get_navigation_action().get_request().get_uri())
            decision.ignore()
            return True
        if kind == WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            uri = decision.get_navigation_action().get_request().get_uri()
            if uri and not uri.startswith(url) and not uri.startswith('about:'):
                external(uri)
                decision.ignore()
                return True
        return False

    def on_key(_w, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        shift = ev.state & Gdk.ModifierType.SHIFT_MASK
        k = Gdk.keyval_name(ev.keyval) or ''
        if ctrl and k.lower() == 'q':
            win.close(); return True
        if k == 'F5' or (ctrl and k.lower() == 'r' and not shift):
            web.reload(); return True
        if k == 'F12' or (ctrl and shift and k.lower() == 'i'):
            web.get_inspector().show(); return True
        if ctrl and k in ('plus', 'equal', 'KP_Add'):
            state['zoom'] = min(2.0, state['zoom'] + 0.1); web.set_zoom_level(state['zoom']); return True
        if ctrl and k in ('minus', 'KP_Subtract'):
            state['zoom'] = max(0.5, state['zoom'] - 0.1); web.set_zoom_level(state['zoom']); return True
        if ctrl and k in ('0', 'KP_0'):
            state['zoom'] = 1.0; web.set_zoom_level(1.0); return True
        return False

    def js(code, done=None):
        new_api = hasattr(web, 'evaluate_javascript')  # WebKitGTK 4.1; no 4.0 só existe run_javascript

        def cb(view, res):
            try:
                if new_api:
                    v = view.evaluate_javascript_finish(res)
                    val = v.to_string() if v is not None else None
                else:
                    val = view.run_javascript_finish(res).get_js_value().to_string()
            except Exception as e:  # noqa: BLE001
                if done:
                    done(None, str(e))
                return
            if done:
                done(val, None)
        if new_api:
            web.evaluate_javascript(code, -1, None, None, None, cb)
        else:
            web.run_javascript(code, None, cb)

    def tick():
        if state['quitting']:
            return False
        if proc.poll() is not None:
            d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                                  text='O servidor do Polvo parou')
            d.format_secondary_text(f'Veja o log em {os.path.join(CONF, "polvo-app.log")}')
            if not SELFTEST:
                d.run()
            d.destroy()
            quit_app()
            return False
        try:
            for e in api(url, token, 'GET', 'app-events').get('events') or []:
                win.present()
                if e.get('open'):
                    js(f'openRepo({json.dumps(e["open"])})')
        except Exception:  # noqa: BLE001 — servidor ocupado: tenta no próximo segundo
            pass
        return True

    def selftest():
        code = ("JSON.stringify({ title: document.title, openRepo: typeof openRepo, repo: typeof S !== 'undefined' ? S.repo : null,"
                " tabs: typeof S !== 'undefined' ? S.tabs.map(t => t.name) : [],"
                " theme: document.documentElement.dataset.theme, welcome: !document.querySelector('#welcome').hidden })")

        def done(val, err):
            out = {'page': val, 'error': err, 'window': win.get_title(), 'prgname': GLib.get_prgname(), 'url': re.sub(r'\d+/$', 'PORTA/', url)}
            with open(os.path.join(SELFTEST, 'result.json'), 'w', encoding='utf-8') as fh:
                json.dump(out, fh, indent=1)

            def shot(view, res):
                try:
                    view.get_snapshot_finish(res).write_to_png(os.path.join(SELFTEST, 'janela.png'))
                except Exception as e:  # noqa: BLE001 — o print é só do autoteste (precisa do python3-gi-cairo)
                    print('print da janela indisponível:', e, flush=True)
                if os.environ.get('POLVO_APP_SELFTEST_CLOSE'):
                    win.close()
                else:
                    quit_app()
            web.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE, None, shot)
        js(code, done)
        return False

    def on_load(view, ev):
        if ev == WebKit2.LoadEvent.FINISHED and not state['loaded']:
            state['loaded'] = True
            if SELFTEST:
                GLib.timeout_add(int(os.environ.get('POLVO_APP_SELFTEST_DELAY') or 4000), selftest)

    web.connect('decide-policy', on_policy)
    web.connect('load-changed', on_load)
    web.connect('notify::title', lambda v, _p: win.set_title(v.get_title() or 'Polvo'))
    win.connect('delete-event', quit_app)
    win.connect('key-press-event', on_key)
    web.load_uri(url)
    win.show_all()
    GLib.timeout_add(1000, tick)
    try:
        Gtk.main()
    finally:
        if not state['quitting']:
            try:
                proc.stdin.close()
                proc.terminate()
            except OSError:
                pass


if __name__ == '__main__':
    main()

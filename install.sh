#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OS="$(uname -s)"

mac_bin_dir() {
  for d in /opt/homebrew/bin /usr/local/bin; do
    if [[ -d "$d" && -w "$d" ]]; then echo "$d"; return; fi
  done
  echo "$HOME/.local/bin"
}

install_mac() {
  local APP="$HOME/Applications/Polvo.app" BIN
  BIN="$(mac_bin_dir)"
  if [[ "${1:-}" == "--uninstall" ]]; then
    rm -rf "$APP"
    for d in /opt/homebrew/bin /usr/local/bin "$HOME/.local/bin"; do
      [[ -L "$d/polvo" ]] && rm -f "$d/polvo"
    done
    echo "Polvo desinstalado (a pasta $DIR e ~/Library/Application Support/Polvo foram mantidas)."
    return
  fi

  mkdir -p "$BIN"
  if command -v osacompile >/dev/null && [[ -f "$DIR/mac-app.js" ]]; then
    install_mac_native "$APP"
  else
    install_mac_wrapper "$APP"
  fi
  touch "$APP"
  ln -sf "$DIR/polvo.py" "$BIN/polvo"
  chmod +x "$DIR/polvo.py"

  echo "Pronto!"
  echo "  • Abra \"Polvo\" pelo Launchpad/Spotlight (fica em ~/Applications). Ele aparece no Dock com o ícone do Polvo."
  echo "  • Ou no Terminal, dentro de um repositório:  polvo"
  case ":$PATH:" in *":$BIN:"*) ;; *) echo "  (Aviso: $BIN não está no PATH; adicione ao ~/.zshrc: export PATH=\"$BIN:\$PATH\")";; esac
}

make_icns() {
  local OUT="$1"
  command -v sips >/dev/null && command -v iconutil >/dev/null || return 0
  local TMP; TMP="$(mktemp -d)"; local SET="$TMP/polvo.iconset"; mkdir -p "$SET"
  for s in 16 32 128 256 512; do
    sips -z "$s" "$s" "$DIR/web/icon.png" --out "$SET/icon_${s}x${s}.png" >/dev/null
    sips -z $((s * 2)) $((s * 2)) "$DIR/web/icon.png" --out "$SET/icon_${s}x${s}@2x.png" >/dev/null
  done
  iconutil -c icns "$SET" -o "$OUT"
  rm -rf "$TMP"
}

# App nativo: janela própria (WebKit), ícone no Dock e menus do macOS. Compilado do mac-app.js.
install_mac_native() {
  local APP="$1" TMP PL="$1/Contents/Info.plist"
  TMP="$(mktemp -d)"
  # Grava a pasta do Polvo dentro do script (como string JavaScript, com escape).
  python3 - "$DIR" "$DIR/mac-app.js" "$TMP/Polvo.js" <<'PY'
import json, sys
src = open(sys.argv[2], encoding='utf-8').read()
open(sys.argv[3], 'w', encoding='utf-8').write(src.replace("'__POLVO_DIR__'", json.dumps(sys.argv[1]), 1))
PY
  rm -rf "$APP"
  osacompile -l JavaScript -s -o "$APP" "$TMP/Polvo.js"
  rm -rf "$TMP"
  pbx() { /usr/libexec/PlistBuddy -c "$1" "$PL" >/dev/null 2>&1 || true; }
  pbx "Set :CFBundleName Polvo"
  pbx "Add :CFBundleDisplayName string Polvo"
  pbx "Add :CFBundleIdentifier string local.polvo.gitclient"
  pbx "Add :CFBundleShortVersionString string 1.0"
  pbx "Add :CFBundleVersion string 1.0"
  pbx "Add :NSHighResolutionCapable bool true"
  pbx "Add :NSAppTransportSecurity dict"
  pbx "Add :NSAppTransportSecurity:NSAllowsLocalNetworking bool true"
  pbx "Delete :CFBundleIconName"
  pbx "Set :CFBundleIconFile polvo"
  rm -f "$APP/Contents/Resources/Assets.car" "$APP/Contents/Resources/applet.icns"
  make_icns "$APP/Contents/Resources/polvo.icns"
  codesign --force --deep -s - "$APP" >/dev/null 2>&1 || true
}

# Alternativa sem osacompile: um script que abre a interface no Chrome/Edge em modo app.
install_mac_wrapper() {
  local APP="$1"
  rm -rf "$APP"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Polvo</string>
  <key>CFBundleDisplayName</key><string>Polvo</string>
  <key>CFBundleIdentifier</key><string>local.polvo.gitclient</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>Polvo</string>
  <key>CFBundleIconFile</key><string>polvo</string>
  <key>LSUIElement</key><true/>
</dict>
</plist>
EOF
  cat > "$APP/Contents/MacOS/Polvo" <<EOF
#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:\$PATH"
exec python3 "$DIR/polvo.py" --idle-exit 300 "\$@"
EOF
  chmod +x "$APP/Contents/MacOS/Polvo"
  make_icns "$APP/Contents/Resources/polvo.icns"
}

# Comando de instalação do pacote certo para a distribuição: linux_pkg "<debian/ubuntu>" "<fedora>" "<arch>"
linux_pkg() {
  local id=""
  [[ -r /etc/os-release ]] && id="$(. /etc/os-release; echo " ${ID:-} ${ID_LIKE:-} ")"
  case "$id" in
    *" debian "*|*" ubuntu "*) echo "sudo apt install $1" ;;
    *" fedora "*|*" rhel "*|*" centos "*) echo "sudo dnf install $2" ;;
    *" arch "*|*" manjaro "*) echo "sudo pacman -S $3" ;;
    *) echo "instale: $1 (nomes do Debian/Ubuntu; no Fedora: $2; no Arch: $3)" ;;
  esac
}

install_linux() {
  local BIN="$HOME/.local/bin" APPS="$HOME/.local/share/applications" ICONS="$HOME/.local/share/icons/hicolor"
  if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "$BIN/polvo" "$APPS/polvo.desktop" "$ICONS/scalable/apps/polvo.svg" "$ICONS/256x256/apps/polvo.png"
    update-desktop-database "$APPS" 2>/dev/null || true
    echo "Polvo desinstalado (a pasta $DIR e suas configurações em ~/.config/polvo foram mantidas)."
    return
  fi

  mkdir -p "$BIN" "$APPS" "$ICONS/scalable/apps" "$ICONS/256x256/apps"
  chmod +x "$DIR/polvo.py" "$DIR/linux-app.py"
  ln -sf "$DIR/polvo.py" "$BIN/polvo"
  cp "$DIR/web/icon.svg" "$ICONS/scalable/apps/polvo.svg"
  cp "$DIR/web/icon.png" "$ICONS/256x256/apps/polvo.png"

  # Janela nativa (GTK + WebKitGTK) quando disponível; senão, janela do Chrome/Chromium em modo app.
  local EXEC NATIVE=0
  if python3 "$DIR/linux-app.py" --check >/dev/null 2>&1; then
    NATIVE=1
    EXEC="python3 \"$DIR/linux-app.py\" %f"
  else
    EXEC="\"$DIR/polvo.py\" --idle-exit 300 %f"
  fi

  cat > "$APPS/polvo.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Polvo
GenericName=Cliente Git
Comment=Cliente Git visual local (estilo GitKraken)
Exec=$EXEC
Icon=polvo
Terminal=false
Categories=Development;RevisionControl;
Keywords=git;gitkraken;versionamento;
StartupNotify=true
StartupWMClass=Polvo
EOF
  update-desktop-database "$APPS" 2>/dev/null || true
  gtk-update-icon-cache -f -t "$ICONS" >/dev/null 2>&1 || true

  echo "Pronto!"
  echo "  • Procure \"Polvo\" no menu de aplicativos (ele aparece na barra de tarefas com o ícone do Polvo)."
  echo "  • Ou no terminal, dentro de um repositório:  polvo"
  if [[ -e /etc/NIXOS ]]; then
    echo "  • NixOS: para a janela própria e o chaveiro, prefira o pacote Nix, que já traz GTK, WebKitGTK, git e secret-tool:"
    echo "      nix profile install path:$DIR      (ou adicione o flake do Polvo à sua configuração; veja o README)"
  elif [[ $NATIVE == 1 ]]; then
    echo "  • Janela própria (GTK + WebKitGTK). Fechar a janela encerra o Polvo."
  else
    echo "  • Sem WebKitGTK: o Polvo abre numa janela do Chrome/Chromium. Para a janela própria, instale e rode o install.sh de novo:"
    echo "      $(linux_pkg 'python3-gi gir1.2-webkit2-4.1' 'python3-gobject webkit2gtk4.1' 'python-gobject webkit2gtk-4.1')"
  fi
  if ! command -v secret-tool >/dev/null && [[ ! -e /etc/NIXOS ]]; then
    echo "  • Para guardar os tokens das contas no chaveiro do sistema (GNOME Keyring/KWallet) em vez de num arquivo:"
    echo "      $(linux_pkg libsecret-tools libsecret libsecret)"
  fi
  case ":$PATH:" in *":$BIN:"*) ;; *) echo "  (Aviso: $BIN não está no seu PATH; abra um novo terminal ou adicione-o ao ~/.bashrc / ~/.zshrc.)";; esac
}

if [[ "${1:-}" != "--uninstall" ]]; then
  command -v git >/dev/null || { echo "Erro: o git não está instalado (no macOS: xcode-select --install)." >&2; exit 1; }
  command -v python3 >/dev/null || { echo "Erro: o python3 não está instalado." >&2; exit 1; }
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || { echo "Erro: é preciso Python 3.8 ou mais novo." >&2; exit 1; }
fi

case "$OS" in
  Darwin) install_mac "${1:-}" ;;
  Linux) install_linux "${1:-}" ;;
  MINGW*|MSYS*|CYGWIN*) echo "No Windows, use install-windows.cmd (clique duas vezes)." ; exit 1 ;;
  *) echo "Sistema não reconhecido ($OS); tentando como Linux."; install_linux "${1:-}" ;;
esac

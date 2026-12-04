# Pacote do Polvo para NixOS / Nix (usado pelo flake.nix e pelo default.nix).
# Embute o Python com PyGObject, o GTK + WebKitGTK (janela própria), o git, o secret-tool
# (chaveiro do sistema) e o xdg-utils (abrir links no navegador).
{ lib, stdenvNoCC, python3, git, gtk3, webkitgtk_4_1, gobject-introspection, wrapGAppsHook3
, makeWrapper, libsecret, xdg-utils, glib-networking }:

let
  py = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenvNoCC.mkDerivation {
  pname = "polvo";
  version = "1.0.0";
  src = lib.cleanSourceWith {
    src = ./..;
    filter = path: type:
      let base = baseNameOf path; in
      !(lib.hasSuffix ".log" base) && base != "tests" && base != "docs" && base != "__pycache__";
  };

  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection makeWrapper ];
  buildInputs = [ gtk3 webkitgtk_4_1 glib-networking ];
  dontWrapGApps = true;   # os scripts são embrulhados abaixo, com o Python certo
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/polvo $out/bin $out/share/applications \
             $out/share/icons/hicolor/scalable/apps $out/share/icons/hicolor/256x256/apps
    cp -r polvo.py linux-app.py web $out/share/polvo/
    cp web/icon.svg $out/share/icons/hicolor/scalable/apps/polvo.svg
    cp web/icon.png $out/share/icons/hicolor/256x256/apps/polvo.png
    cat > $out/share/applications/polvo.desktop <<EOF
    [Desktop Entry]
    Type=Application
    Name=Polvo
    GenericName=Cliente Git
    Comment=Cliente Git visual local (estilo GitKraken)
    Exec=$out/bin/polvo-app %f
    Icon=polvo
    Terminal=false
    Categories=Development;RevisionControl;
    Keywords=git;gitkraken;versionamento;
    StartupNotify=true
    StartupWMClass=Polvo
    EOF
    sed -i 's/^    //' $out/share/applications/polvo.desktop
    runHook postInstall
  '';

  postFixup = ''
    for pair in "polvo:polvo.py" "polvo-app:linux-app.py"; do
      makeWrapper ${py}/bin/python3 $out/bin/''${pair%%:*} \
        --add-flags $out/share/polvo/''${pair#*:} \
        "''${gappsWrapperArgs[@]}" \
        --prefix PATH : ${lib.makeBinPath [ git libsecret xdg-utils ]}
    done
  '';

  meta = {
    description = "Cliente Git visual local, no estilo do GitKraken";
    platforms = lib.platforms.linux;
    mainProgram = "polvo";
  };
}

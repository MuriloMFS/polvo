<div align="center">

<img src="web/icon.svg" width="96" alt="Polvo">

<h1>Polvo</h1>

**Cliente Git visual, local e sem conta — inspirado no GitKraken.**

![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)
![Sem dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-27c5b8)
![Linux · Windows · macOS](https://img.shields.io/badge/plataformas-Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-555)

<img src="docs/screenshots/principal.png" alt="Tela principal do Polvo: grafo de commits, branches e área de staging" width="100%">

</div>

---

## Sobre

O Polvo é um cliente Git com interface gráfica, no estilo do GitKraken, que roda **inteiramente na sua máquina**:

- **Sem conta, sem login e sem telemetria.** Nada sai do seu computador além do que o próprio `git` envia aos seus remotos.
- **Sem instalar dependências.** Só precisa de **Python 3.8+** (biblioteca padrão) e do **git**. Não há `npm`, `pip install` nem etapa de build.
- **Leve.** É um servidor Python de um arquivo só, mais uma interface web em HTML/CSS/JS puro, que abre numa janela própria do Chrome/Edge/Chromium ("modo app"), como um programa desktop.

> O nome é uma brincadeira: *kraken* é um polvo gigante. 🐙

## Capturas de tela

| Staging por linha | Resolução de conflitos | Arrastar e soltar |
|:---:|:---:|:---:|
| [<img src="docs/screenshots/staging-por-linha.png" alt="Diff com linhas selecionadas para o stage">](docs/screenshots/staging-por-linha.png) | [<img src="docs/screenshots/conflito.png" alt="Merge com conflito sendo resolvido por bloco">](docs/screenshots/conflito.png) | [<img src="docs/screenshots/arrastar-e-soltar.png" alt="Menu de merge/rebase ao soltar um branch sobre outro">](docs/screenshots/arrastar-e-soltar.png) |
| Clique nas linhas do diff para preparar só parte de um arquivo | Escolha HEAD, incoming ou ambos em cada bloco | Solte um branch sobre outro para fazer merge ou rebase |

## Recursos

| Área | O que dá para fazer |
|---|---|
| **Grafo** | Linhas coloridas por branch, avatares com iniciais, rótulos de branches locais/remotos/tags, linha tracejada para o trabalho em andamento (WIP), rolagem virtual (milhares de commits), ordem por data ou topológica, **ocultar** branches/tags ou deixar só alguns em **modo solo** |
| **Desfazer / Refazer** | Volta atrás em commit, amend, checkout, merge, rebase (inclusive o interativo), cherry-pick, revert, reset, pull e criação/exclusão/renomeação de branches e tags (`Ctrl+Z` / `Ctrl+Shift+Z`) |
| **Branches** | Criar, fazer checkout (inclusive de branch remoto, criando o local já rastreando), renomear, excluir (local e remoto), definir upstream, indicadores ↑↓ de commits à frente/atrás |
| **Arrastar e soltar** | Arraste um branch sobre outro, no grafo ou na barra lateral, para fazer merge ou rebase |
| **Merge** | Padrão, sempre com commit de merge (`--no-ff`), somente fast-forward ou squash |
| **Rebase interativo** | Reordenar (arrastando), editar mensagens (reword), juntar (squash/fixup) e excluir (drop) commits; atalhos no menu do commit para cada um |
| **Staging** | Por arquivo, por **hunk** ou por **linha** (clique nas linhas; Shift+clique seleciona um intervalo); descartar arquivo, hunk ou linhas |
| **Commit** | Resumo e descrição, contador de 72 caracteres, emendar o último commit (amend), rascunho salvo automaticamente |
| **Diff** | Unificado ou lado a lado, **destaque de sintaxe** (TypeScript, Python, Kotlin, Swift, YAML…), **palavra por palavra** (cada palavra alterada destacada), **ignorar espaços em branco**, **abrir no editor** (VS Code, Cursor, Antigravity, Zed, Sublime, IntelliJ, Android Studio, Xcode… direto na linha alterada), contexto ajustável ou arquivo inteiro, prévia de imagens antes/depois |
| **Conflitos** | Editor de 3 painéis como o do GitKraken: **A (HEAD)** e **B (incoming)** lado a lado com uma caixa por conflito, e o **resultado** embaixo, colorido e editável à mão; aviso de merge/rebase/cherry-pick em andamento, Continuar / Pular / Abortar |
| **Remotos** | Fetch, pull (fast-forward, só fast-forward ou rebase), push, publicar branch, force push com `--force-with-lease`, adicionar/editar/remover remotos |
| **Vários commits** | `Ctrl/⌘+clique` e `Shift+clique` no grafo selecionam vários commits: juntar em um (squash), cherry-pick ou revert de todos de uma vez, copiar os SHAs e ver a diferença entre dois commits |
| **Pull requests** | Lista de PRs/MRs abertos (GitHub e GitLab) com status do CI, criar PR/MR, checkout do branch de um PR (inclusive de fork) |
| **Histórico** | Cherry-pick, revert, reset soft/mixed/hard, tags (criar, enviar, excluir), histórico de um arquivo, **blame** (quem alterou cada linha), busca por mensagem, autor, SHA ou branch |
| **Worktrees** | Lista na barra lateral, criar a partir de um branch (existente, remoto ou novo), abrir numa aba com duplo clique, abrir no editor, remover e limpar as que sumiram |
| **Stash** | Guardar (inclusive arquivos novos), aplicar, pop, excluir e ver o conteúdo |
| **Paleta de comandos** | `Ctrl/⌘+P` para ir a qualquer branch, commit, arquivo, tag, PR ou aba (busca aproximada); `Ctrl/⌘+Shift+P` (ou `>`) para rodar qualquer ação |
| **Geral** | Abas com vários repositórios, colunas do grafo que dá para esconder (engrenagem no cabeçalho), clonar, `git init`, abrir terminal ou pasta, adicionar arquivos ao `.gitignore` pelo menu, log com todos os comandos git executados, atualização automática quando algo muda no disco, tema escuro, claro ou igual ao sistema, ícone na barra de menus (macOS) |

## Instalação

Primeiro, baixe o projeto (troque `muril0791` pelo seu usuário do GitHub):

```bash
git clone https://github.com/muril0791/polvo.git
cd polvo
```

### Linux

Precisa de `git` e `python3`, que já vêm na maioria das distribuições (inclusive no Kali).

```bash
./install.sh
```

O instalador cria o comando `polvo` em `~/.local/bin` e o atalho **Polvo** no menu de aplicativos. Não precisa de `sudo`.

Para ter a **janela própria** (como no macOS: ícone do Polvo na barra de tarefas, fechar a janela encerra o Polvo), instale o GTK com WebKitGTK para Python e rode o `./install.sh` de novo. Para guardar os tokens das contas no **chaveiro do sistema** (GNOME Keyring, KWallet), instale também o `secret-tool`:

| Distribuição | Janela própria | Chaveiro |
|---|---|---|
| Debian, Ubuntu, Mint, Kali | `sudo apt install python3-gi gir1.2-webkit2-4.1` | `sudo apt install libsecret-tools` |
| Fedora | `sudo dnf install python3-gobject webkit2gtk4.1` | `sudo dnf install libsecret` |
| Arch, Manjaro | `sudo pacman -S python-gobject webkit2gtk-4.1` | `sudo pacman -S libsecret` |

#### NixOS

No NixOS, use o pacote Nix (flake): ele já traz o Python com PyGObject, GTK + WebKitGTK (janela própria), git, `secret-tool` (chaveiro) e o atalho no menu.

```bash
nix run path:.                       # testar sem instalar (abre a janela)
nix profile install path:.           # instalar para o seu usuário (comandos polvo e polvo-app)
```

Ou na configuração do sistema (flake), apontando para a pasta ou para o repositório do Polvo:

```nix
# flake.nix do sistema
inputs.polvo.url = "github:MuriloMFS/polvo";
# configuration.nix
environment.systemPackages = [ inputs.polvo.packages.${pkgs.system}.default ];
```

Sem flakes: `nix-env -f . -i`. Para o chaveiro, o GNOME Keyring (ou KWallet) precisa estar ativo, o que já acontece no GNOME e no KDE (`services.gnome.gnome-keyring.enable = true;` em outros ambientes).

Sem o WebKitGTK, o Polvo abre numa janela do Chrome/Chromium (ou no navegador padrão). Sem o `secret-tool`, os tokens ficam num arquivo com permissão 600; quando o chaveiro passa a existir, o Polvo move os tokens para ele sozinho.

### Windows 10/11

1. Instale o [Git for Windows](https://git-scm.com/download/win) e o [Python 3](https://www.python.org/downloads/). No instalador do Python, marque *"Add python.exe to PATH"*.
2. Dê dois cliques em **`install-windows.cmd`**.

Ele cria o atalho **Polvo** no Menu Iniciar e o comando `polvo` no terminal, sem precisar de administrador. Para criar também um atalho na Área de Trabalho, rode `install-windows.cmd -Desktop`. O Microsoft Edge já vem no Windows, então a janela em modo app funciona sem instalar mais nada.

### macOS

1. Instale o git e o Python com `xcode-select --install` (ou pelo [Homebrew](https://brew.sh)).
2. No Terminal, dentro da pasta do projeto:

```bash
./install.sh
```

O instalador cria `~/Applications/Polvo.app`, que aparece no Launchpad e no Spotlight, e o comando `polvo`. É um **app nativo**: janela própria (WebKit, o motor do Safari), ícone e nome do Polvo no Dock e no ⌘Tab, menus do macOS (Editar com copiar/colar, Visualizar com zoom, Janela) e um ícone 🐙 na barra de menus com os **repositórios recentes**. Não precisa de Chrome nem de nada instalado além do Python 3: o app é compilado pelo `osacompile` a partir do [`mac-app.js`](mac-app.js) (JavaScript for Automation, que já vem no macOS).

- Fechar a janela só a esconde; clique no ícone do Dock para voltar. Para sair, use **⌘Q** (o servidor encerra junto).
- No Terminal, `polvo` dentro de um repositório abre esse repositório no app.
- O app executa o `polvo.py` desta pasta. Se mover a pasta, rode o `./install.sh` de novo.
- Rodando o `polvo.py` direto (sem o app), a interface abre no Chrome/Edge/Brave em modo app, com o ícone 🐙 na barra de menus (`--no-tray` desliga).

### Sem instalar

Também dá para rodar direto, sem instalador:

```bash
python3 polvo.py caminho/do/repositorio
```

No Windows, use `py polvo.py` ou `polvo.cmd`.

### Desinstalar

- Linux e macOS: `./install.sh --uninstall`
- Windows: `install-windows.cmd -Uninstall`

A pasta do projeto e as configurações não são apagadas.

## Uso

```bash
cd meu-projeto
polvo                  # abre o repositório da pasta atual
polvo ~/outro/projeto  # abre um repositório específico
polvo                  # fora de um repositório: tela inicial (abrir, clonar ou criar)
```

| Opção | Descrição |
|---|---|
| `caminho` | Repositório a abrir (padrão: a pasta atual) |
| `-p`, `--port N` | Porta do servidor local (padrão `7878`; se estiver ocupada, usa a próxima livre) |
| `--no-browser` | Só inicia o servidor, sem abrir a janela |
| `--browser "comando"` | Usa um navegador específico, ex.: `--browser "firefox --new-window"` |
| `--idle-exit SEG` | Encerra sozinho depois de `SEG` segundos com a janela fechada (os atalhos do menu usam 300; no macOS, só vale com `--no-tray`) |
| `--no-tray` | Não mostra o ícone na barra de menus (macOS) |
| `-v`, `--verbose` | Mostra as requisições HTTP no terminal |

Também dá para usar as variáveis de ambiente `POLVO_PORT` e `POLVO_BROWSER`. Se o Polvo já estiver rodando, chamar `polvo` de novo só abre outra janela no mesmo servidor.

### Atalhos de teclado

No macOS, use `⌘` no lugar de `Ctrl`.

| Tecla | Ação |
|---|---|
| `Ctrl+P` | Paleta: ir para branch, commit, arquivo, tag, PR ou aba |
| `Ctrl+Shift+P` | Paleta de ações (pull, push, stash, tema, perfil…) |
| `Ctrl+,` | Preferências |
| `Ctrl+O` | Abrir repositório |
| `Ctrl+F` | Buscar commits (`Enter` / `Shift+Enter` navegam entre os resultados) |
| `Ctrl+B` | Trocar de branch ou criar um novo |
| `Ctrl+Z` / `Ctrl+Shift+Z` (ou `Ctrl+Y`) | Desfazer / refazer a última ação |
| `↑` `↓` `PgUp` `PgDn` `Home` `End` | Navegar no grafo |
| `Ctrl+Enter` | Fazer o commit (na caixa de mensagem) |
| `Esc` | Fechar menu, diálogo ou diff |
| Botão direito | Ações em commits, branches, tags, stashes, remotos e arquivos |
| Duplo clique | Checkout de um branch; num arquivo do WIP, stage/unstage |

## Autenticação em remotos

O Polvo não tem um terminal para digitar senhas. Por isso, em vez de ficar travado esperando, ele **mostra um erro na hora** quando o remoto pede credenciais.

### Contas do GitHub e GitLab (recomendado)

Clique no ícone de pessoa na barra superior (ou em **Contas** na tela inicial) e conecte quantas contas quiser: GitHub, GitLab.com, o GitLab da sua empresa (qualquer endereço) e GitHub Enterprise. Cada conta usa um **token de acesso pessoal**; o próprio diálogo abre a página de criação do token já com as permissões certas (`repo`, `read:user` e `user:email` no GitHub; `api` e `write_repository` no GitLab). No GitLab, um token só com `read_api` funciona para push, pull e para listar merge requests, mas não para criá-los.

- **Conta certa em cada repositório:** em push, pull, fetch e clone, o Polvo escolhe a conta pelo servidor do remoto. Se houver duas contas no mesmo servidor, escolha qual usar no seletor de conta da barra (fica salvo em `polvo.account`, no `.git/config` do repositório).
- **Autor certo nos commits:** cada conta tem nome e e-mail de commit. Ao clonar pela conta, eles são aplicados no repositório; e, antes de commitar, o Polvo avisa se o e-mail do autor não bate com o da conta.
- **Clonar da lista:** o diálogo de clone mostra os repositórios das suas contas, com busca.
- **SSH → HTTPS:** o token só vale para remotos HTTPS. Se o remoto usar SSH e a sua chave não estiver cadastrada no servidor, o Polvo oferece trocar o remoto para HTTPS com um clique.
- **Pull requests / merge requests dentro do Polvo:** a barra lateral lista os PRs/MRs abertos do repositório, com o status do CI (passou, falhou, rodando) e a marca de rascunho. Clique para ver o último commit no grafo; duplo clique faz checkout do branch (PRs vindos de fork viram um branch local `pr/N`). Para criar, use o **+** da seção, o menu do branch ou o botão que aparece depois do push: o Polvo envia o branch se ainda não estiver no remoto e sugere o destino (o branch principal) e o título (o último commit). Branches com PR aberto ganham um ícone no grafo e na barra lateral. Revisar, comentar e fazer o merge continuam no navegador.

O token fica no **Keychain do macOS** ou, no Linux, no **chaveiro do sistema** (Secret Service: GNOME Keyring, KWallet, via `secret-tool`). Sem chaveiro, fica num arquivo com permissão 600 na pasta de configuração. Ele nunca vai para a linha de comando, para o log de atividade ou para a interface: em cada comando de rede, o git recebe um *credential helper* temporário que lê o token do Keychain na hora. Sua configuração global do git não é alterada.

### Perfis (trabalho, pessoal…)

Clique no nome do perfil ao lado do logo do Polvo para trocar, criar ou editar perfis. Cada perfil tem:

- **as suas contas:** só as contas marcadas no perfil são usadas em push, pull, fetch e clone. As contas ficam num cadastro único (o token é guardado uma vez só), então a mesma conta pode estar em mais de um perfil;
- **o seu nome e e-mail de commit:** usados nos commits feitos pelo Polvo quando o repositório não define o seu (`user.email` local). Em amend, rebase e cherry-pick o autor original é mantido; o perfil só aparece como committer. O `~/.gitconfig` não muda;
- **as suas abas, repositórios recentes, preferências e rascunhos.**

Se você abre um repositório cujo servidor só tem conta em outro perfil, o Polvo mostra um aviso com o botão para trocar. Na primeira vez, tudo o que já existia vai para o perfil **Padrão**.

### Preferências

A engrenagem no canto superior direito (ou `Ctrl/⌘+,`) abre as **Preferências**, como no GitKraken. Elas são separadas em três níveis:

- **Sistema** (valem para todos os perfis, em `settings.json`): **Geral** (auto-fetch, pull padrão, ordem do grafo, quantos commits carregar, nome do branch padrão, editor externo) e **Aparência** (tema: *Escuro sóbrio*, o padrão, com cores sólidas e escuras; *Escuro vibrante*, o visual original; *Claro*; ou *Igual ao sistema*).
- **Perfil**: perfis e contas.
- **Repositório**: nome e e-mail só daquele repositório e a conta usada nele.

### Sem contas

- **SSH:** deixe sua chave carregada no agente (`ssh-add ~/.ssh/id_ed25519`) e conecte uma vez pelo terminal para aceitar a chave do servidor (`ssh -T git@github.com`).
- **HTTPS com token (Linux):** rode `git config --global credential.helper store` e faça um `git push` pelo terminal uma vez, usando o token como senha.
- **Windows:** o Git for Windows já traz o *Git Credential Manager*, que abre sozinho a janela de login do GitHub/GitLab no primeiro push por HTTPS.
- **macOS:** o git guarda a senha ou o token no Keychain. Faça o primeiro push pelo Terminal para ele salvar.

Se você já configurou `core.sshCommand` (comum no Windows, para usar o OpenSSH do sistema), o Polvo respeita essa configuração.

## Como funciona

```mermaid
flowchart LR
    UI["Interface web<br/>(janela do Chrome/Edge em modo app)"] -- "HTTP + token<br/>só em 127.0.0.1" --> S["polvo.py<br/>servidor Python"]
    S -- "subprocess, sem shell" --> G["git"]
    G --> R[("seu repositório")]
```

O `polvo.py` é um servidor HTTP que executa o `git` e devolve os resultados em JSON para a interface:

- **Leitura:** usa saídas "porcelain", que são estáveis entre versões do git (`status --porcelain=v2`, `for-each-ref`, `log`).
- **Staging por linha:** a interface monta um patch só com as linhas escolhidas e o servidor aplica com `git apply --cached`.
- **Grafo:** calculado no navegador. Cada commit ocupa uma coluna, desenhada em `<canvas>`, com rolagem virtual para aguentar repositórios grandes.
- **Atualização automática:** a cada poucos segundos a interface compara uma "impressão digital" barata do repositório (status, refs e horário de modificação dos arquivos alterados) e só recarrega o que mudou.
- **Desfazer:** cada ação guarda o "antes" e o "depois" dos refs que mexeu (ex.: o branch foi do commit A para o B). Desfazer confere que o repositório ainda está no "depois" e volta para o "antes"; se algo mudou por fora, a ação é recusada e sai do histórico. O histórico fica na memória do servidor, então some quando o Polvo fecha.
- **Rebase interativo:** o Polvo escreve a lista de tarefas do `git rebase -i` (e as mensagens novas) em arquivos dentro de `.git/` e usa um `GIT_SEQUENCE_EDITOR` que só copia essa lista. Mensagens editadas viram `exec git commit --amend -F …`. Alterações não commitadas são guardadas e devolvidas sozinhas (`--autostash`).

Tudo que o Polvo executa aparece no painel **Atividade** (ícone de pulso na barra superior). Assim dá para ver exatamente quais comandos git rodaram.

## Segurança

- O servidor escuta **apenas em `127.0.0.1`**, ou seja, não fica acessível pela rede.
- Cada execução gera um **token aleatório**, exigido em toda chamada da API. Outros sites abertos no navegador não conseguem lê-lo nem disparar comandos git.
- O cabeçalho `Host` é validado, para bloquear ataques de *DNS rebinding*.
- Os comandos rodam **sem shell**, com os caminhos sempre depois de `--`, e leitura/escrita de arquivos fica restrita à pasta do repositório.
- URLs de remotos com senha embutida aparecem mascaradas (`https://usuario:****@…`).
- Tokens das contas ficam no Keychain do macOS e só saem de lá para o git (via credential helper) e para a API do próprio servidor da conta, sempre por HTTPS e sem seguir redirecionamentos para outros servidores.
- Ações destrutivas (descartar, reset hard, excluir branch, force push…) sempre pedem confirmação.

## Estrutura do projeto

```
polvo/
├── polvo.py              # servidor + API sobre o git (Python 3.8+, só biblioteca padrão)
├── install.sh            # instalador para Linux e macOS
├── install-windows.cmd   # instalador para Windows (dois cliques; chama o install.ps1)
├── install.ps1
├── polvo.cmd             # comando `polvo` no Windows
├── mac-app.js            # Polvo.app nativo do macOS (janela WebKit, Dock, menus), compilado pelo install.sh
├── tray-mac.js           # ícone na barra de menus quando o Polvo roda sem o app (JavaScript for Automation)
├── linux-app.py          # janela nativa no Linux (GTK + WebKitGTK), com ícone na barra de tarefas
├── web/
│   ├── index.html
│   ├── app.js            # grafo, staging, diff, conflitos, menus…
│   ├── style.css         # temas escuro e claro
│   ├── icons.js          # ícones do Lucide (ISC), gerado por tools/build_icons.py
│   ├── vendor/           # highlight.js (BSD-3), baixado por tools/build_vendor.py
│   └── icon.svg · icon.png · polvo.ico
├── tools/
│   ├── build_icons.py    # baixa do Lucide só os ícones usados e gera web/icons.js
│   └── build_vendor.py   # baixa o highlight.js para web/vendor
├── tests/
│   ├── smoke_api.py      # teste de ponta a ponta da API em repositórios descartáveis
│   └── ui/               # testes da interface com cliques de verdade (Chrome sem janela)
└── docs/screenshots/
```

As configurações ficam em `~/.config/polvo/` (Linux), `%APPDATA%\Polvo` (Windows) ou `~/Library/Application Support/Polvo` (macOS): os perfis (`profiles.json`; os recentes de cada um em `profiles/<id>/`), as contas conectadas (`accounts.json`, sem os tokens) e o perfil da janela do navegador. As preferências da interface (larguras dos painéis, abas abertas, rascunhos de commit) ficam no armazenamento local da janela.

## Limitações e próximos passos

O Polvo foi desenvolvido e testado no **Kali Linux**. O suporte a Windows e macOS está implementado, mas ainda foi pouco testado nesses sistemas, então relatos de problemas são muito bem-vindos.

Ainda não existe (ideias para contribuir):

- [x] Botão de desfazer a última ação
- [x] Rebase interativo (reordenar, squash, fixup, reword)
- [x] Blame (quem alterou cada linha)
- [x] Tema claro
- [x] Merge com opções (`--no-ff`, só fast-forward, squash)
- [x] Ocultar branches no grafo e modo solo
- [x] Adicionar ao `.gitignore` pelo menu
- [x] Ícone na barra de menus (macOS)
- [x] Várias contas de GitHub e GitLab (inclusive servidores próprios), clone pela lista e identidade de commit por conta
- [x] Seleção de vários commits (squash, cherry-pick, revert, diferença entre dois)
- [x] Listar e criar pull requests / merge requests, status de CI e checkout do branch do PR
- [x] Perfis (contas, autor dos commits, abas e preferências por perfil)
- [ ] Revisar e comentar pull requests dentro do Polvo; issues
- [ ] Chave SSH e assinatura de commits por perfil
- [ ] Login com um clique (OAuth) em vez de token pessoal
- [ ] Gerenciamento de submódulos
- [ ] Worktrees e Git LFS
- [ ] Desfazer que sobrevive ao fechar o Polvo (hoje o histórico fica só na memória)

## Contribuindo

Não há etapa de build: é só editar e recarregar.

1. Rode `python3 polvo.py --no-browser -v caminho/de/um/repo-de-teste` e abra o endereço mostrado no terminal.
2. Alterou algo em `web/`? Recarregue a página (`F5`).
3. Alterou o `polvo.py`? Reinicie o servidor.
4. Antes de enviar, rode os testes:
   - **API:** `python3 tests/smoke_api.py` (use `-v` para ver cada verificação).
   - **Interface:** `python3 tests/ui/run.py` (ou só algumas suítes: `python3 tests/ui/run.py grafo prs`). Abre a interface num Chrome sem janela e clica de verdade: grafo, alterações, conflitos, pull requests, perfis e preferências. Precisa do Node.js 22+ e do Google Chrome ou Chromium (ou `CHROME=/caminho/do/chrome`). Use `--prints pasta` para guardar prints das telas.

   Os dois criam repositórios descartáveis numa pasta temporária e não tocam nos seus repositórios, nas suas configurações nem no Keychain.

Use um repositório descartável para testar operações destrutivas. Pull requests e issues são bem-vindos.

---

<sub>O Polvo é um projeto independente, sem relação com o GitKraken ou com a Axosoft. "GitKraken" é marca de seus respectivos donos e é citado apenas como referência de estilo.</sub>

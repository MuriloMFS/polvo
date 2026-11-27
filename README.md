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
| **Diff** | Unificado ou lado a lado, destaque da parte alterada de cada linha, contexto ajustável ou arquivo inteiro, prévia de imagens antes/depois |
| **Conflitos** | Aviso de merge/rebase/cherry-pick em andamento, resolução por bloco (HEAD / incoming / ambos) ou do arquivo inteiro, Continuar / Pular / Abortar |
| **Remotos** | Fetch, pull (fast-forward, só fast-forward ou rebase), push, publicar branch, force push com `--force-with-lease`, adicionar/editar/remover remotos |
| **Histórico** | Cherry-pick, revert, reset soft/mixed/hard, tags (criar, enviar, excluir), histórico de um arquivo, **blame** (quem alterou cada linha), busca por mensagem, autor, SHA ou branch |
| **Stash** | Guardar (inclusive arquivos novos), aplicar, pop, excluir e ver o conteúdo |
| **Geral** | Abas com vários repositórios, clonar, `git init`, abrir terminal ou pasta, adicionar arquivos ao `.gitignore` pelo menu, log com todos os comandos git executados, atualização automática quando algo muda no disco, tema escuro, claro ou igual ao sistema, ícone na barra de menus (macOS) |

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

Clique no ícone de pessoa na barra superior (ou em **Contas** na tela inicial) e conecte quantas contas quiser: GitHub, GitLab.com, o GitLab da sua empresa (qualquer endereço) e GitHub Enterprise. Cada conta usa um **token de acesso pessoal**; o próprio diálogo abre a página de criação do token já com as permissões certas (`repo`, `read:user` e `user:email` no GitHub; `read_api` e `write_repository` no GitLab).

- **Conta certa em cada repositório:** em push, pull, fetch e clone, o Polvo escolhe a conta pelo servidor do remoto. Se houver duas contas no mesmo servidor, escolha qual usar no seletor de conta da barra (fica salvo em `polvo.account`, no `.git/config` do repositório).
- **Autor certo nos commits:** cada conta tem nome e e-mail de commit. Ao clonar pela conta, eles são aplicados no repositório; e, antes de commitar, o Polvo avisa se o e-mail do autor não bate com o da conta.
- **Clonar da lista:** o diálogo de clone mostra os repositórios das suas contas, com busca.
- **SSH → HTTPS:** o token só vale para remotos HTTPS. Se o remoto usar SSH e a sua chave não estiver cadastrada no servidor, o Polvo oferece trocar o remoto para HTTPS com um clique.
- **Pull request / merge request:** depois do push de um branch novo, aparece o botão para abrir o PR/MR no navegador; também há o item “Criar pull request/merge request” no menu do branch.

O token fica no **Keychain do macOS** (fora do macOS, num arquivo com permissão 600 na pasta de configuração). Ele nunca vai para a linha de comando, para o log de atividade ou para a interface: em cada comando de rede, o git recebe um *credential helper* temporário que lê o token do Keychain na hora. Sua configuração global do git não é alterada.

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
├── web/
│   ├── index.html
│   ├── app.js            # grafo, staging, diff, conflitos, menus…
│   ├── style.css         # temas escuro e claro
│   └── icon.svg · icon.png · polvo.ico
├── tests/
│   └── smoke_api.py      # teste de ponta a ponta da API em repositórios descartáveis
└── docs/screenshots/
```

As configurações ficam em `~/.config/polvo/` (Linux), `%APPDATA%\Polvo` (Windows) ou `~/Library/Application Support/Polvo` (macOS): a lista de repositórios recentes, as contas conectadas (`accounts.json`, sem os tokens) e o perfil da janela do navegador. As preferências da interface (larguras dos painéis, abas abertas, rascunhos de commit) ficam no armazenamento local da janela.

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
- [ ] Criar e revisar pull requests / merge requests dentro do Polvo (hoje abre no navegador), status de CI e issues
- [ ] Login com um clique (OAuth) em vez de token pessoal
- [ ] Gerenciamento de submódulos
- [ ] Worktrees e Git LFS
- [ ] Desfazer que sobrevive ao fechar o Polvo (hoje o histórico fica só na memória)

## Contribuindo

Não há etapa de build: é só editar e recarregar.

1. Rode `python3 polvo.py --no-browser -v caminho/de/um/repo-de-teste` e abra o endereço mostrado no terminal.
2. Alterou algo em `web/`? Recarregue a página (`F5`).
3. Alterou o `polvo.py`? Reinicie o servidor.
4. Antes de enviar, rode o teste da API: `python3 tests/smoke_api.py` (use `-v` para ver cada verificação). Ele cria repositórios descartáveis numa pasta temporária e não toca nos seus.

Use um repositório descartável para testar operações destrutivas. Pull requests e issues são bem-vindos.

---

<sub>O Polvo é um projeto independente, sem relação com o GitKraken ou com a Axosoft. "GitKraken" é marca de seus respectivos donos e é citado apenas como referência de estilo.</sub>

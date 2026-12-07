# RELATÓRIO F2 — Diagnóstico S2: o botão de desligar não desliga na sessão remota

Somente leitura nas árvores originais. Nada foi editado, publicado ou executado no rig.
Fontes: DESK = `build133/comp-desktop/opt/propria/apps/desktop_sessao.propria` (desktop 9.4.27);
MOTOR = `build134/comp-motor/propria.c` (9.17); servicos 9.4.31 = `build135/comp-servicos/…`
(`energia.sh`, `server/sessao-remota.sh`, `server/servidor.sh`, `etc/local.d/*.start`);
evidência = `build137-terminal/evidencia/` + `build137-terminal/DIAG-servidor.md`.

## Veredito em uma frase

O S2 não é um defeito de clique: **é um defeito de privilégio**. Mesmo com o fluxo do
desktop perfeito, o `energia.sh` da sessão remota roda como o usuário comum `teste`, e
nesse uid (a) a trilha em `dados/.sistema` não grava, (b) o `exec poweroff` final é
recusado (OpenRC exige root e não há doas/sudo/polkit na imagem) e (c) o ramo "sair"
mata processos que não existem no Xvnc e não encerra o laço da sessão. Todas as
falhas são **mudas por construção** (`2>/dev/null`, `>/dev/null 2>&1 &`, `registrar`
que nunca levanta exceção) — por isso a noite de 2026-12-07 não deixou rastro em
nenhum log. A hipótese H1 (die no `fechar()` antes do agendar) existe no código como
vulnerabilidade real, mas **não foi o que aconteceu naquela noite** (prova negativa no
§2). A correção desenhada está em `propostas/F2/` (§5).

## 1. O fluxo inteiro, do clique ao comando final

Cadeia (sessão remota, usuário `teste`, display :10.0, Xvnc):

1. Menu Iniciar → botão "Energia" (`ao_energia_menu`, DESK:2379) → painel Energia
   (DESK:2388-2391) → linha "Desligar"/"Reiniciar".
2. `ao_linha_energia(acao)` (DESK:2352): filtra `clique_tipo()==1` (2356),
   **`fechar_energia()` (2359)** → `ao_desligar()`/`ao_reiniciar()` (2360-2365).
3. `ao_desligar` (DESK:1793) → `pedir_confirmacao` (DESK:1768): `fechar_menu()`
   (1769 — encadeia `fechar_conf`+`fechar_energia`+`fechar_programas`, DESK:293-295),
   cria a janela Confirmar, `conf_aberto=verdadeiro`, `mostrar(janela_conf)` (1790).
4. Clique em [Confirmar] → despacho do motor por `gui_chamar_seguro`
   (MOTOR:2592 → 2740-2758) → **`ao_confirmar()` (DESK:1738)**:
   `fechar_conf()` (**1740**) → `encerrando=verdadeiro`, `touch /tmp/propria-sessao-fim`
   (1746/1758) → **`agendar_energia(...)` (1753/1759)** → `mostrar_encerrando(...)`
   (1754/1760).
5. `mostrar_encerrando` (DESK:523): `fechar_popups()` (524) → cria "Encerrando…" →
   `mostrar(jan_encerrando)` (531) → `gui_mostrar`→`gui_laco` **aninhado** (MOTOR:2851,
   2787): o laço compartilhado continua despachando eventos **e temporizadores**.
6. `tique()` (timer de 1000 ms, DESK:3191), como **primeiro ato** (DESK:188-194):
   consome `energia_pendente`/`energia_pendente_cmd` e chama `acao_energia(nome, cmd)`.
7. `acao_energia` (DESK:1715): `registrar_log("energia", nome)` (1720) e monta
   `cmd_energia` (1732):
   `if [ -x /opt/propria/sistema/energia.sh ]; then /opt/propria/sistema/energia.sh <nome>; else <comando cru>; fi`,
   disparado com `executar_cmd(["/bin/sh","-c", cmd_energia + " >/dev/null 2>&1 &"])` (1733)
   — **como o uid da sessão** e com toda a saída descartada.
8. `energia.sh` (servicos): passos na trilha (linhas 29-106 da fonte) →
   `exec poweroff` / `exec reboot` / `echo mem > /sys/power/state` / ramo `sair`.

Na sessão local todos os elos rodam como **root** (o `90-desktop.start` sobe o
`sessao-loop.sh`/`xinit` como root; o `xinitrc` assume `HOME=/root`). Na remota, o
`sessao-remota.sh` roda "COMO O USUARIO LOGADO (nunca root)" (cabeçalho, linhas 5-7) —
e é aí que os elos 7-8 quebram (§3).

## 2. H1 — die no `fechar_*` antes do `agendar_energia()`

**Mecanismo: CONFIRMADO na fonte.** A ordem vulnerável existe em três pontos, todos
antes do agendar:

| Ponto | Linha | O que há antes do agendar |
|---|---|---|
| `ao_confirmar` | DESK:1740 | `fechar_conf()` é a **primeira** instrução útil; o agendar só vem em 1753/1759 |
| `ao_linha_energia` | DESK:2359 | `fechar_energia()` antes de `ao_desligar()`→confirmação |
| `ao_sair` | DESK:1809 | `fechar_menu()` (que encadeia `fechar_conf`/`fechar_energia`/`fechar_programas`, DESK:293-295) antes do agendar em 1821 |

Se a janela alvo já foi destruída por fora, `fechar()` → `gui_pegar` vê `ativa==0` →
`die("fechar(): janela invalida ou ja fechada")` (MOTOR:1738-1742, via 2427-2431) →
`die` faz `longjmp` (MOTOR:532-537) → o callback é abortado no meio e o
`agendar_energia()` **nunca executa**. É o mesmo mecanismo provado no DIAG §4 para a
linha 2408 (`fechar_programas`), incluindo a parte auto-perpetuante: em todos os
`fechar_*` a flag (`conf_aberto`, `energia_aberto`, `programas_aberto`) só é zerada
**depois** do `fechar()` (DESK:281-282, 2347-2348, 2407-2408), então um handle morto
repete o die a cada chamada.

Duas precisões que a leitura completa impõe:

- **Depois do agendar, o die não mata mais o fluxo.** `mostrar_encerrando` (chamado em
  1754/1760, já depois do agendar de 1753/1759 — ordem corrigida na build128) chama
  `fechar_popups()` (524) → `fechar_menu` → `fechar_programas` (a linha 2408): um die
  ali aborta `ao_confirmar` e custa a janelinha "Encerrando…", mas `energia_pendente`
  já está armado e o `tique` do laço **externo** (`mostrar(barra)`, DESK:3217) o
  consome em ≤1 s. Ou seja: o único ponto fatal para Desligar/Reiniciar é o
  `fechar_conf()` de DESK:1740 (e, para o Sair, o `fechar_menu()` de DESK:1809).
- O `gui_chamar_seguro` (MOTOR:2740-2758) contém o processo, mas **não** salva o
  callback: o longjmp cai no `setjmp` dele e o resto da função Propria é perdido.

**Ocorrência na noite de 2026-12-07: REFUTADA.** Se `ao_confirmar`,
`ao_linha_energia` ou `ao_sair` tivessem morrido num `fechar()`, o motor teria
impresso no stderr da sessão remota a linha
`Aviso: erro no callback '<nome>': linha …: fechar(): janela invalida ou ja fechada`.
O `desktop-remoto.log` (byte-exato, ACHADOS-PASSO1) contém **apenas** 5 avisos, todos
de `ao_todos_luna`/`ao_iniciar_img` na linha 2408 — nenhum de callback do caminho de
energia. E o dono de fato clicou no fluxo completo no desktop **local** às 21:08
(log diário 21:08:09-13: menu → energia → confirmação → `energia|reiniciar`;
`energia-tail.txt` com a sequência completa 21:08:13) — foi esse clique local, como
root, que reiniciou a máquina e derrubou o Xvnc (`X connection to :10.0 broken`).

> H1: mecanismo **CONFIRMADO** (vulnerabilidade latente, mesmo defeito da linha 2408,
> um elo antes); como causa do S2 observado, **REFUTADA** pela ausência do Aviso.
> A correção da ordem entra mesmo assim nas propostas (§5, peça DESK), porque na
> sessão remota a destruição externa de janelas é o caso esperado (DIAG §4:
> painéis como janelas comuns do IceWM no Xvnc).

## 3. H2 — o `energia.sh` como o usuário da sessão

### H2a — a trilha não grava: **CONFIRMADA (desenho) / PROVÁVEL (ocorrência)**

Quem cria `dados/.sistema` numa instalação real: **sempre root, nunca com concessão
de escrita a usuários**.

- `server/servidor.sh` (root, via 40-midia): `SIS=$DADOS/.sistema; mkdir -p "$SIS"`
  (linhas 23-25 da fonte) — sem `chmod`/`chown`.
- `logs.py manutencao --boot` (root, via gancho no `40-midia.start`):
  `os.makedirs(LOGS, exist_ok=True)` (logs.py:557) cria `.sistema/logs` como root.
- Os demais `mkdir -p "$DADOS/.sistema"` (`captura.sh:38`, `impressoras.sh:84`,
  `tarefas.sh:36`, `energia.sh:32`, …) rodam de starters/scripts root ou do próprio
  energia.sh de quem clicar primeiro. **Nenhum** arquivo das árvores build133-135 faz
  `chmod`/`chown` sobre `.sistema` ou sobre `energia.log` (busca exaustiva por
  `mkdir|chmod|chown` × `.sistema` nos starters e em `sistema/`).
- Com o umask padrão, o resultado é diretório `root:root 755` e arquivos `644`: o
  usuário `teste` **não cria nem anexa** em `.sistema`.

E cada falha é engolida no ponto exato: `passo()` grava com `>> "$TRILHA" 2>/dev/null`
(energia.sh:34-37); o spawn do desktop descarta tudo (`>/dev/null 2>&1 &`, DESK:1733);
`registrar_log` do desktop chama `logs.py registrar`, cuja docstring é "Nunca levanta
excecao" (logs.py:183-186) e que ainda disputa a `Trava` em `LOGS/.lock` dentro do
mesmo diretório de root. Consequência dupla, consistente com a evidência:

1. `energia.log` só contém sequências de cliques **locais** (a de 21:08:13 é a última
   e única do rabo extraído) — um clique remoto que chegasse ao energia.sh não
   deixaria **nenhuma** linha, nem a de "pedido recebido".
2. O log diário **não tem nenhuma entrada atribuível à sessão remota** na janela
   21:01:24-21:08 (só `fechar-pela-marca`, que é o consumo cruzado do DIAG §3),
   apesar de o desktop remoto estar vivo e clicando — os `registrar_log` dele falham
   pelo mesmo motivo. (Ressalva honesta: os metadados extraídos não incluem um
   `ls -l` de `.sistema`; a ocorrência apoia-se na fonte + na ausência total de
   rastro, não numa leitura direta dos modos na partição.)

### H2b — o `exec poweroff` final como usuário comum: **CONFIRMADA**

- O init da imagem é OpenRC: o `apkovl` traz `etc/inittab` com
  `::sysinit:/sbin/openrc sysinit`, `::wait:/sbin/openrc default` e
  `::shutdown:/sbin/openrc shutdown` (extraído de `apkovl-881.tar.gz`; a base é o
  Alpine 3.21.9 — `alpine-standard-3.21.9-x86_64.iso` na raiz do repositório).
  Nessa base, `/sbin/poweroff` e `/sbin/reboot` são o **openrc-shutdown**, que exige
  uid 0; mesmo se fosse o applet do BusyBox 1.37 (presente nos pacotes do
  componente), desligar é sinalizar o init — privilégio de root do mesmo jeito. O
  `echo mem > /sys/power/state` do suspender é um arquivo `root 644`: idem.
- Não existe **nenhum** mecanismo de elevação nas árvores: busca por
  `doas.conf`/`sudoers`/`*sudo*`/`*doas*`/`*elogind*`/`*polkit*` em
  build110/120/133/134/135 (fora `pacotes-*`) devolveu **zero** arquivos; o DESK e o
  energia.sh não chamam `loginctl` nem D-Bus de sessão de energia.
- Logo: `exec poweroff` como `teste` falha com EPERM na hora, o `sh -c` morre, e o
  erro vai para o `/dev/null` do spawn (DESK:1733). A sessão local funciona porque
  lá o mesmo script roda como root. O suspender remoto está quebrado pela mesma
  causa (DESK:1801-1805 → `acao_energia` direta, sem confirmação).

Isto basta para o S2 mesmo com H1 corrigida: **confirmado o clique, agendado o
pedido, disparado o tique — o último elo é recusado pelo kernel/OpenRC.**

### H2c — o ramo "sair" na sessão remota: **CONFIRMADA (quebrado por construção)**

`energia.sh` ramo `sair` (e o comando cru equivalente, DESK:1821):
`killall Xorg; killall X; killall icewm; killall pcmanfm`.

- No Xvnc **não há processo `Xorg` nem `X`** — o servidor X da sessão é o `Xvnc`
  (DIAG: `xrdp.ini:238`, único tipo de sessão). Os dois primeiros killall não casam
  com nada.
- `killall icewm`/`pcmanfm` casam (e, como usuário comum, só alcançariam os
  processos do próprio uid de qualquer forma). Morrem WM e gestor de arquivos — e
  **o desktop Propria (propria-c) continua vivo**, sem WM, porque nada o mata.
- O laço do `sessao-remota.sh:68-72` é `while true` **sem condição de saída**: ele só
  relança o desktop se o desktop **morrer**. Como o desktop não morre, o "Sair"
  remoto produz uma sessão zumbi (desktop sem WM nem arquivos, sem tela de login);
  e se o desktop morresse por outro motivo, o laço o traria de volta em 2 s — sair
  é impossível por esse caminho. O comentário do DESK:1828-1830 ("numa sessão
  remota, cai só a sessão gráfica daquele usuário") não corresponde ao código.

## 4. H3 — as marcas `/tmp/propria-sessao-fim` e `/tmp/propria-fechar-popups`

**Como causa do desligar que não desliga: REFUTADA. Como vizinhas com defeito real:
CONFIRMADAS, fora do caminho crítico.**

- `propria-fechar-popups`: o consumo remoto da marca alheia está provado (DIAG §3:
  `rm` falha com EPERM no /tmp sticky, mas o `echo IDADE` roda por causa do `;` em
  DESK:416, e a sessão remota executa `fechar_popups()` por cliques-fora do usuário
  **local**). Ela **toca a ante-sala** do fluxo: `fechar_popups()` (DESK:390-397) →
  `fechar_menu()` → **`fechar_conf()`** (DESK:293) — ou seja, um clique-fora pode sim
  derrubar uma janela de confirmação remota **antes** do [Confirmar] (a cadeia está
  provada no log local: 02:06:42 `fechar-confirmacao | clique-fora`). Mas depois do
  [Confirmar] ela não alcança nada: `fechar_popups` não toca `jan_encerrando` nem
  `energia_pendente`, e a guarda `encerrando` não é consultada pelo
  `vigia_popup_tick` — ele simplesmente não tem o que fechar nesse caminho. Não
  explica um Confirmar clicado sem efeito.
- `propria-sessao-fim`: é nome global em /tmp para todas as sessões, com os defeitos
  simétricos — a sessão que sobe apaga a marca das outras
  (`rm -f /tmp/propria-sessao-fim` na abertura, DESK:3199), o `touch` de uma sessão
  pode falhar com EPERM se a marca já é de outro dono, e a marca de uma sessão
  suprime os alertas de crash da outra (`app-vigia.sh`, último bloco; e o
  `vigia_crash_tick` usa a variável de processo `encerrando`, não a marca). Mas
  **nenhum passo do energia.sh é condicionado a ela**: ela só é gravada
  (energia.sh:41-44), nunca lida pelo caminho de energia. Vizinha, não causa.

## 5. Desenho da correção — opções avaliadas e escolha

### (i) Pedido em marca + vigia root — **ESCOLHIDA para desligar/reiniciar/suspender**

É o padrão da casa (acpid deixa `/tmp/propria-pedir-energia` e o desktop consome no
tique, DESK:1646-1705; o publicar/backup/logs são laços root pendurados em starter).
Desenho:

- `energia.sh` (proposto): como **não-root** e ação de máquina, grava o pedido
  atômico `dados/.sistema/energia-pedidos/<usuario>.pedido` (`acao`/`usuario`/
  `quando`) e sai 0 — sem tentar o poweroff cru que só falharia mudo. Como root, é
  byte a byte o comportamento da build127.
- `energia-vigia.sh` (novo, proposto): laço root de 2 s que **valida** cada pedido
  (dono do arquivo == nome do arquivo == `usuario=` declarado; ação ∈
  {desligar, reiniciar, suspender} — `sair` nunca; frescor ≤ 120 s), **apaga antes
  de executar** (um pedido = uma execução) e roda o **mesmo** `energia.sh` como root:
  uma sequência só, e a trilha volta a gravar também para cliques remotos. O
  diretório nasce 1777 (sticky) nas mãos do vigia — mesmo modo que o DESK já usa
  para `/tmp/apps`.
- **Anfitrião do vigia: o `40-midia.start`** (trecho proposto). É o starter que já
  existe na imagem 9.1 e que lança o `servidor.sh` do xrdp (o próprio
  `98-server.start` documenta que starter novo nunca entra na fila do `local` —
  regra da build97); ele já exige o disco de dados montado, única pré-condição do
  vigia, e já hospeda os laços do publicar/backup/logs com a mesma guarda por
  `/proc`. 
- **Rejeitado: o desktop local (root) como consumidor no seu tique.** No S2 havia
  sessão local aberta, mas o desenho tem de valer para o servidor **headless** (só
  sessão remota, desktop local parado na tela de login ou nem subido): nesse caso
  não há tique de desktop root rodando e o pedido apodreceria. O vigia de serviços
  roda desde o boot, sem sessão nenhuma.

### (ii) doas/sudo — **REJEITADA nesta rodada**

Não há binário nem regra em nenhuma árvore (§3, H2b): adotar exigiria pacote novo
no componente/imagem + arquivo de regras + auditoria de uma superfície de elevação
**permanente** para qualquer processo do usuário — para resolver um problema que o
pedido validado de uso único resolve sem dar privilégio a ninguém. Fica como opção
futura se surgirem outros comandos privilegiados por sessão.

### (iii) "Sair" dentro da própria sessão — **ESCOLHIDA para o sair**

Sair é assunto da sessão, não da máquina: não precisa (nem deve) passar pelo vigia.
Proposto: o ramo `sair` do energia.sh, como não-root, grava a marca **por usuário**
`/tmp/propria-sessao-fim-<uid>`, mata o `Xvnc` do próprio uid (killall como usuário
comum só alcança o próprio uid), icewm/pcmanfm, e por último o laço do
`sessao-remota.sh` da própria sessão; o `sessao-remota.sh` proposto confere a marca
antes de relançar o desktop e, com ela presente, encerra o startwm — o sesman
derruba o Xvnc e o usuário volta à tela de login do xrdp (com
`KillDisconnected=false`/`Policy=Default` do `sesman.ini`, é o encerramento do
startwm, não a desconexão, que fecha a sessão). Como root (local), o ramo `sair`
segue o original.

### Peça complementar no DESK (fecha a H1 latente)

Trechos propostos em `desktop_sessao-trechos.propria.txt`: (A) em `ao_confirmar` e
`ao_sair`, **agendar antes** de qualquer `fechar_*`, com o fechar dentro de
`tentar/erro`; (B) em `fechar_conf`/`fechar_energia`/`fechar_programas`, zerar a
flag **antes** do `fechar()` — o conserto que o DIAG §4 já sugeria para a linha
2408, restrito às três funções do caminho de energia.

## 6. Arquivos propostos (`propostas/F2/`)

| Arquivo | O que é |
|---|---|
| `energia.sh` | energia.sh corrigido completo (pedido quando não-root; sair remoto; root intacto) |
| `energia-vigia.sh` | vigia root novo (validação + execução pela mesma sequência) |
| `40-midia.start-trecho.txt` | gancho que lança o vigia no starter da imagem |
| `sessao-remota.sh` | sessao-remota.sh corrigido completo (laço com saída pela marca por uid) |
| `desktop_sessao-trechos.propria.txt` | trechos (A) e (B) do DESK |

Os três scripts shell passaram em `sh -n`. Nenhuma árvore original foi tocada.

## 7. Classificação final

| Hipótese | Veredito |
|---|---|
| H1 — die em `fechar_*` antes do agendar aborta o callback | Mecanismo **CONFIRMADO** (DESK:1740/2359/1809 × MOTOR:1738-1742, 532-537, 2740-2758); ocorrência em 2026-12-07 **REFUTADA** (nenhum `Aviso` de callback de energia no `desktop-remoto.log`) |
| H2a — trilha em `dados/.sistema` não grava como usuário comum | **CONFIRMADA** no desenho (criação sempre root, nenhum chmod/chown nas árvores; falhas engolidas em energia.sh:35, DESK:1733, logs.py:183-186); ocorrência **PROVÁVEL** (ausência total de rastro remoto; sem `ls -l` da partição na evidência) |
| H2b — `exec poweroff` exige root e não há elevação na imagem | **CONFIRMADA** (inittab do apkovl: OpenRC; base Alpine 3.21.9 = openrc-shutdown; zero doas/sudo/polkit/elogind nas árvores build110-135) |
| H2c — "sair" remoto não encerra a sessão | **CONFIRMADA** (killall Xorg/X não casa com Xvnc; desktop não morre; laço `while true` do sessao-remota.sh:68-72 sem saída) |
| H3 — marcas `/tmp/propria-sessao-fim` e `/tmp/propria-fechar-popups` | **REFUTADAS** como causa do S2 pós-Confirmar; **CONFIRMADAS** como defeitos vizinhos (a de pop-ups pode derrubar a confirmação **antes** do clique, via DESK:416→390→293; a de fim de sessão mistura alertas de crash entre sessões) |

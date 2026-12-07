# RELATORIO F3 — build138-remoto: barra flutuante na sessão remota + colisão da marca de pop-ups

Confirmação na fonte do DIAG da build137 (`build137-terminal/DIAG-servidor.md`, seções 1 e 3)
contra as árvores vigentes, e a correção desenhada. **Só leitura nas árvores originais;
nada foi editado, publicado ou testado no rig.**

Fontes (vigentes na v31):
- `XINITRC` = `build133/comp-desktop/etc/propria/xinitrc` (desktop 9.4.27, `versao.txt` confere)
- `STRUT` = `build133/comp-desktop/etc/propria/barra_strut.py`
- `VIGIA` = `build133/comp-desktop/etc/propria/popup_vigia.py`
- `WINOPT`/`PREFS` = `build133/comp-desktop/etc/icewm/{winoptions,preferences}`
- `DESK` = `build133/comp-desktop/opt/propria/apps/desktop_sessao.propria` (3.218 linhas)
- `REMOTA` = `build135/comp-servicos/opt/propria/sistema/server/sessao-remota.sh` (servicos 9.4.31,
  `versao.txt` confere), chamada por `server/xrdp/startwm.sh:3` (`exec` direto)
- `MOTOR` = `build134/comp-motor/propria.c` (motor 9.17)

> **Correção geral ao DIAG (numeração de linhas):** várias linhas citadas pelo DIAG estão
> deslocadas nas árvores vigentes. As contagens abaixo são as do `grep -n`/`cat -n` atuais e
> prevalecem: `XINITRC` tem 165 linhas (não ~215), `REMOTA` tem 62 (não ~72+) e `VIGIA` tem 272.
> O conteúdo diagnosticado está certo; os endereços, em parte, não.

---

## 1. Os ajudantes: local lança os dois, remoto nenhum — CONFIRMADO, com linhas corrigidas

### 1.1 Quem lança o quê

| | Local (`XINITRC`) | Remota (`REMOTA`) |
|---|---|---|
| `barra_strut.py` | **linha 141**: `python3 /etc/propria/barra_strut.py >/dev/null 2>&1 &` | ausente |
| `popup_vigia.py` | **linha 146**: `python3 /etc/propria/popup_vigia.py >/dev/null 2>&1 &` | ausente |
| resto da sessão | `pcmanfm --desktop` :53, `icewm` :54, laço do desktop :147 em diante | `pcmanfm --desktop` :53, `icewm` :54, `pcmanfm "$HOME"` :56, laço :58-62 |

- **Correção ao DIAG §1:** ele citou `XINITRC:185` e `XINITRC:189` para os dois lançamentos;
  os endereços vigentes são **141 e 146**. E citou `REMOTA:64-72` para o laço remoto; o arquivo
  inteiro tem 62 linhas e o laço é **58-62** (`./propria-c apps/desktop_sessao.propria` em :59).
  A afirmação em si (remota não lança nenhum dos dois) está **provada**: grep dos dois nomes em
  `REMOTA` e em `startwm.sh` retorna vazio.
- Os dois lançamentos locais não recebem **nenhum argumento** — só o caminho do script, com
  stdout/stderr descartados e `&`. A correção remota copia essa forma exatamente.

### 1.2 O `barra_strut.py` funciona em qualquer DISPLAY? SIM — e sem corrida

Lido inteiro (209 linhas). Pontos que decidem:

- **DISPLAY vem do ambiente, nunca fixo:** `main()` faz `X.XOpenDisplay(None)` (`STRUT:151`) —
  `None` em libX11 = o `DISPLAY` herdado do processo. Nada no script menciona `:0`. Na sessão
  remota ele abrirá o `:10` (ou o que o sesman der) porque herda o ambiente da `sessao-remota.sh`,
  exatamente como herda o `:0` no console. O mesmo vale para o `VIGIA` (`VIGIA:222`).
- **Ele ESPERA a barra nascer — não há corrida com o laço do desktop:**
  - se o X ainda não responde, o `while not dpy` tenta de novo a cada 2 s (`STRUT:150-154`);
  - achado o display, o laço principal (1 s, `STRUT:165,205`) varre a árvore **inteira** da raiz
    de forma recursiva (`_procurar`, `STRUT:123-146`, profundidade até 6) procurando a janela por
    **título** `b"Barra Propria"` (`TITULO_BARRA`, `STRUT:46`) **ou** por classe contendo
    `"propria-barra"` (`_eh_barra`, `STRUT:118-121`). A busca recursiva é necessária porque o
    IceWM enquadra a barra (raiz → Frame → Container → cliente), correção da build122 no cabeçalho
    do próprio script;
  - sem barra, ele apenas anota um aviso a cada 30 voltas e continua (`STRUT:196-200`);
  - com barra, lê a geometria **da própria janela** e grava `_NET_WM_STRUT_PARTIAL` e
    `_NET_WM_STRUT` nela (`STRUT:177-194`); guarda `(janela, altura, largura)` e **reaplica se a
    barra renascer** com outro id/geometria (o desktop renasce no laço das duas sessões) —
    `STRUT:175-176`.
  - Conclusão: pode ser lançado **antes** do desktop (como no `XINITRC`, onde ele precede o laço)
    e em qualquer ordem em relação ao IceWM; ele converge sozinho em ≤1 s após a barra existir.
- **Único senão na sessão remota (não bloqueia):** o log dele é fixo, `LOG = "/var/log/barra-strut.log"`
  (`STRUT:45`). Como usuário comum a escrita pode falhar; o script tolera (`_flush_log` enfileira e
  tenta de novo, `STRUT:66-80`) e a aplicação do strut **não depende do log**. O mesmo padrão vale
  para o `VIGIA` (`LOG` em `VIGIA:49`, `log()` engole `OSError`). Efeito colateral aceitável: as
  duas sessões (local e remota) escrevem nos mesmos dois arquivos de log — linhas se intercalam,
  sem corrupção de função. Fora do corte desta frente.

### 1.3 O que o strut NÃO conserta (honestidade do corte)

A posição da barra continua calculada **uma única vez** na subida do `DESK`
(`tela()` em `DESK:3048-3050`; `posicao(barra, 0, alt_tela - 40)` em `DESK:3075`, ocorrência única).
Se a geometria do Xvnc mudar no meio da sessão (reconexão com outra resolução), a barra **não**
se reposiciona — nem com strut. A F3 conserta a **reserva da faixa** (maximizadas param de
deslizar para baixo da barra e de disputar a faixa inferior) e a paridade dos ajudantes; o
reposicionamento por resize é defeito separado, no `DESK`, e fica registrado como resíduo (§5).

---

## 2. IceWM remoto lê a MESMA configuração? SIM — provado pelo caminho; a moldura das fotos não tem outra causa na fonte

### 2.1 O caminho da configuração é idêntico nas duas sessões

- As duas sessões lançam o IceWM **nu, sem nenhum argumento nem variável de configuração**:
  `icewm >/dev/null 2>&1 &` em `XINITRC:54` e em `REMOTA:54` (byte a byte a mesma linha).
  Grep em todas as árvores vigentes: **nenhuma** ocorrência de `ICEWM_PRIVCFG`, `--config-dir`,
  `XDG_CONFIG_HOME` ou similar em `XINITRC`, `REMOTA`, `startwm.sh` ou `sessao-loop.sh`.
- Sem diretório privado indicado, o IceWM resolve a configuração na ordem dele: primeiro
  `$HOME/.icewm/`, depois o diretório de sistema `/etc/icewm/` (é o comportamento documentado do
  IceWM e é o que a imagem assume em todo o resto do código). Nas duas sessões o primeiro degrau
  está **vazio por construção**:
  - **Local:** a sessão roda como root com `HOME=/` (o próprio `XINITRC:22-24` comenta "o ambiente
    da sessao tem HOME=/" e normaliza para `/root` só para a config do PCManFM); a árvore do
    componente desktop **não traz** nenhum `.icewm` de usuário — só `etc/icewm/`. Prova adicional
    de que o arquivo eficaz é o de sistema: o `XINITRC` troca o tema editando **diretamente**
    `/etc/icewm/preferences` com `sed` (`XINITRC:48,51`) — se o IceWM lesse outro arquivo, esse
    `sed` seria inócuo, e ele é o mecanismo de boot da interface Luna/UX desde a build129.
  - **Remota:** `HOME` vira `dados/usuarios/<nome>` (`REMOTA:25-28`, `whoami` em :24) e o script
    cria apenas `$HOME/Desktop` e `$HOME/.config` (`REMOTA:32`) — **nunca** `$HOME/.icewm`.
    Sem `.icewm` no HOME do usuário, a leitura cai no mesmo `/etc/icewm/` do console.
- Logo valem **iguais** no remoto as regras que fazem a barra ser Dock sem decoração no local:
  - `WINOPT:10-13` — `propria-barra.PropriaBarra.layer: Dock`, `dTitleBar: 0`, `dBorder: 0`,
    `allWorkspaces: 1` (a classe é posta pelo motor em `painel()`: `XSetClassHint` com
    res_name `"propria-barra"` / res_class `"PropriaBarra"`, `MOTOR:3843-3844`);
  - `PREFS:4` — `ShowTaskBar=0` (a barra do IceWM fica escondida nas duas sessões; a "barra do
    IceWM" da queixa é a faixa inferior/workarea que ele gerencia, não uma barra visível);
    `PREFS:1` — `TaskBarAtBottom=1`.
  - E o motor, de propósito, **não** marca `_NET_WM_WINDOW_TYPE_DOCK` (`MOTOR:3845-3849`): a
    camada Dock vem **só** do `winoptions`. Isso o DIAG já tinha provado e se confirma.

### 2.2 Então por que a barra remota tinha moldura de janela comum nas fotos?

**A fonte não contém nenhuma segunda causa.** Não há arquivo de configuração divergente, nem
variável, nem argumento, nem HOME com `.icewm` criado por qualquer script vigente. O que a
fonte sustenta, além da falta do strut, é só isto:

1. **A falta do strut explica a sobreposição e o "flutuar", não a moldura.** Sem
   `_NET_WM_STRUT*`, o `_NET_WORKAREA` do IceWM é a tela inteira: a barra (posicionada uma vez,
   §1.3) disputa o rodapé com maximizadas e pode ser arrastada como janela comum (Alt+arrastar
   move até janela sem título no IceWM). É o sintoma central relatado e ele está provado.
2. **A moldura em si, se existiu como decoração do IceWM, implicaria o `winoptions` não aplicado
   àquela janela naquela sessão** — e nenhum caminho de código vigente produz isso de forma
   determinística. A única assimetria de *tempo* entre as sessões é que no console há uma folga
   grande entre o `icewm` subir (`XINITRC:54`) e a barra nascer (gate de login da build119,
   ajudantes, laço), enquanto na remota o desktop sobe ~0 s depois do `icewm` (`REMOTA:54→59`).
   Se houve uma janela da barra gerenciada antes de o IceWM estar pronto para aplicar o
   `winoptions`, foi esse o terreno — **hipótese, não prova**: o log daquela sessão era de RAM e
   se perdeu (o próprio DIAG §1 já classificava o gatilho geométrico como PROVÁVEL).
3. **Critério de fechamento desta dúvida:** com a F3 aplicada, se a moldura reaparecer no remoto,
   o próximo passo é vivo, não de fonte: `xprop` na janela da barra remota conferindo `WM_CLASS`
   e `_NET_WM_STRUT_PARTIAL`, e o rabo de `/var/log/barra-strut.log` ("reserva aplicada: janela
   …, faixa inferior de 40 px"). Não desenhar outra correção antes dessa evidência.

---

## 3. A marca `/tmp/propria-fechar-popups`: mapa completo — CONFIRMADO e AMPLIADO (o DIAG perdeu dois pontos)

Grep completo de `propria-fechar-popups` em **todas** as árvores vigentes (desktop build133,
servicos build135, motor build134, apps build135) — fora cópias históricas dentro da própria
build133 (`correcao-caixa-arredondada/amb-antes|amb-depois`, que são fotos do mesmo arquivo e
não código vigente):

### 3.1 Quem cria

- **Só o `VIGIA`:** constante `MARCA = "/tmp/propria-fechar-popups"` em **`VIGIA:50`**
  (o DIAG citou :52 — corrigido) e escrita em **`VIGIA:265-266`** (`open(MARCA, "w")` →
  `"fechar\n"`; o DIAG citou 263-268 — corrigido). E o `VIGIA` só é lançado pelo `XINITRC:146`
  — ou seja, hoje a marca é sempre da sessão local (root).

### 3.2 Quem consome / remove no `DESK` — **seis** pontos, não quatro

| Linha (`DESK`) | Ponto | Forma |
|---|---|---|
| 384 | comentário da seção build125 | só menção |
| **416** | `vigia_popup_tick()` (tique de 250 ms armado em `DESK:3194`) | snippet `sh -c` com `stat -c %Y …; rm -f …; echo IDADE …` ligado por `;` — o eco roda **mesmo com o rm falhando** (é o mecanismo do consumo cruzado, DIAG §3 provado) |
| **1275** | abertura do painel de status da bandeja | `executar_cmd(["rm", "-f", "/tmp/propria-fechar-popups"])` |
| **2287** | `ao_janelas()` — abertura da lista de janelas | idem — **o DIAG não listou** |
| **2611** | `abrir_datahora()` — abertura do pop-up Data e Hora | idem — **o DIAG não listou** |
| **2660** | `ao_iniciar()` — abertura do menu Iniciar | idem |

- O DIAG §3 listou 416/1275/2660 e propôs corrigir "os três pontos de consumo" — **estava
  incompleto**: sem trocar 2287 e 2611, esses dois `rm` continuariam apontando para o nome
  global (apagando a marca de outro usuário e deixando a própria intacta). A proposta entregue
  troca **os 5 pontos executáveis** (416 + 4 `rm`) e o comentário.
- Nenhum outro criador/consumidor existe: grep em servicos e motor retorna vazio para a marca.

### 3.3 O nome por usuário: desenho e prova de derivabilidade

**Convenção adotada: `/tmp/propria-fechar-popups-<uid>`**, `<uid>` = UID **numérico** do dono
da sessão. Por que UID, e não as alternativas:

- **Motor tem builtin de ambiente, mas não de usuário/uid.** `ambiente(nome)` existe e é
  `getenv()` puro (`MOTOR:3253`, uma linha) e o `DESK` já o usa — inclusive para o usuário:
  `ambiente("USER")` em `DESK:2703`. Mas grep de `getuid`/`getpwuid` em `MOTOR` retorna **vazio**:
  não há builtin de uid. E `ambiente("USER")` **não é confiável no console**: o próprio `DESK`
  trata `nome_usuario == ""` com fallback "Usuário" (`DESK:2703-2706`) — ou seja, o código
  vigente já assume que `USER` pode vir vazio na sessão local (que nasce do `local.d` via
  `90-desktop.start` → `sessao-loop.sh` → `xinit`, sem PAM no caminho).
- **`XDG_RUNTIME_DIR` NÃO existe nas duas sessões.** Na remota ele é criado pela própria
  `REMOTA:30-31` (`export XDG_RUNTIME_DIR=/tmp/runtime-$USUARIO`, `mkdir` + `chmod 700`).
  Na local, grep de `XDG_RUNTIME_DIR` em `build133/comp-desktop/etc/` inteiro, em
  `sessao-loop.sh`, no `XINITRC` e em **todos** os `etc/local.d/*.start` do servicos 9.4.31
  retorna **vazio** — ninguém o define no caminho do console. Usar `$XDG_RUNTIME_DIR` como base
  exigiria mudar também o lançador local e confiar na propagação do ambiente até o `propria-c`;
  o UID dispensa tudo isso.
- **UID é derivável igual pelos três lados, sem ambiente:**
  - Python (`VIGIA`): `os.getuid()` — direto, não falha em Linux;
  - `.propria` (`DESK`): `aparar(executar_cmd(["id", "-u"]))` — `executar_cmd` é builtin do
    motor (`MOTOR:3217`, fork+execvp sem shell) e o padrão "descobrir quem sou por
    `executar_cmd`" já é da casa: `usuario_atual = aparar(executar_cmd(["whoami"]))` em
    `DESK:1852`. Calculado **uma vez** na subida, numa global `marca_popups` (proposta: logo
    após `seja causa_fecho = ""`, no mesmo estilo de global solta entre funções);
  - snippets `sh` do próprio `DESK`: o único snippet (o do tique, :416) **não precisa** derivar
    nada — ele recebe o caminho pronto por concatenação da global, entre aspas simples no shell
    (o caminho só contém `/`, `-` e dígitos: sem espaços, sem injeção).
- **Suficiência do "por usuário" (sem sufixo de sessão/DISPLAY):** a colisão real é root (console,
  uid 0) × usuário remoto (uid ≠ 0) — o UID a resolve por completo, e o dono da marca passa a ser
  o dono do arquivo: o `rm` no `/tmp` sticky volta a funcionar na própria sessão. Duas sessões
  remotas do **mesmo** usuário compartilhariam a marca, mas o sesman vigente reanexa na mesma
  sessão (`Policy=Default`, `sesman.ini:109`; `KillDisconnected=false`, :80) — o mesmo usuário
  não tem duas sessões gráficas vivas em paralelo neste desenho. Sufixo por DISPLAY fica como
  refinamento futuro se esse desenho mudar; não entra agora para manter o corte mínimo.
- **Fallback honesto:** se `id -u` voltar vazio no `DESK` (caso catastrófico; `id` é da mesma
  família de `stat`/`date`/`rm` que o arquivo já usa), a global cai para
  `"/tmp/propria-fechar-popups-" + ambiente("USER")` — desemparelhada do vigia só nesse caso, e
  o comportamento degrada para "sem clique-fora confiável", nunca para consumo cruzado de um
  terceiro (o nome com USER não é o nome global antigo de ninguém).

---

## 4. A remota deve lançar o `popup_vigia.py`? SIM

**Sim — paridade completa, pelos motivos:**

1. **O consumidor já roda no remoto hoje.** O tique `vigia_popup_tick` é armado sem condição
   (`DESK:3194`, `temporizador(250, vigia_popup_tick)`) em **toda** sessão, inclusive a remota.
   Hoje ele consome a marca **alheia** (a do console). Sem vigia próprio, a remota fica com o
   pior dos dois mundos: sofre o clique-fora dos outros e não tem o seu. Com vigia próprio +
   marca por usuário, o tique passa a responder aos cliques da própria sessão — que é o desenho
   original da build125.
2. **Não há colisão de grab entre sessões.** O grab é `XGrabButton` na raiz do **próprio**
   display (`VIGIA:233-238`): o X do console (:0) e o Xvnc (:10+) são servidores distintos; cada
   vigia segura o botão 1 só na sua raiz. O conflito que o código prevê é *dentro* do mesmo
   display (outro cliente com o grab) — nesse caso o vigia anota e **sai em silêncio**
   (`VIGIA:237-242`), e a sessão segue sem clique-fora, como hoje. Falha do vigia nunca derruba
   a sessão (princípio declarado no cabeçalho dele e mantido).
3. **O que muda no comportamento remoto (e só isso):** clicar fora do menu Iniciar, do painel
   da bandeja, da lista de janelas ou do pop-up Data e Hora passa a fechá-los, como no console —
   via `fechar_popups()` (`DESK:390-397`). Os diálogos de **decisão** (confirmar desligar, acesso
   negado, energia) continuam fora do clique-fora, porque `fechar_popups()` não os conhece —
   nas duas sessões. Nenhum outro comportamento muda: o vigia devolve cada clique intacto com
   `XAllowEvents(ReplayPointer)` como primeiro ato (`VIGIA:248-255`).

Idem para o `barra_strut.py` (§1): a remota lança os **dois**, nas mesmas condições do console
(sem argumentos, saída descartada, em fundo, antes do laço do desktop — na proposta, logo após
o `pcmanfm "$HOME"`, `REMOTA` :56, espelhando a ordem do `XINITRC`).

---

## 5. Correções ao DIAG anterior (resumo)

| # | DIAG dizia | Fonte vigente | Estado |
|---|---|---|---|
| 1 | ajudantes em `XINITRC:185,189` | **`XINITRC:141,146`** (arquivo tem 165 linhas) | endereço corrigido; fato confirmado |
| 2 | laço remoto em `REMOTA:64-72` | **laço em `REMOTA:58-62`** (arquivo tem 62 linhas) | endereço corrigido; fato confirmado |
| 3 | marca: `VIGIA:52`, escrita :263-268 | **`VIGIA:50`, escrita :265-266** | endereço corrigido; fato confirmado |
| 4 | consumo em `DESK:416,1275,2660` ("três pontos") | **cinco pontos executáveis: 416, 1275, 2287, 2611, 2660** (+ comentário :384) | **ampliado** — 2287 (`ao_janelas`) e 2611 (`abrir_datahora`) faltavam; sem eles a correção ficaria furada |
| 5 | strut "é só isso que ele faz: `STRUT:177-205`" | aplicação em `STRUT:177-194`, laço até :205 | compatível |
| 6 | correção mínima: "`/tmp/…-$UID` ou sob `$XDG_RUNTIME_DIR`" | `$XDG_RUNTIME_DIR` **não existe** na sessão local (grep vazio em todo o caminho do console); UID numérico é a chave derivável igual pelos dois lados | desenho fechado no **UID** (§3.3) |
| 7 | §1: painéis remotos "se comportam como janelas comuns (docagem só por WINOPT)" | o caminho do `winoptions` é **o mesmo** no remoto (§2.1); não há divergência de configuração na fonte | ressalva registrada em §2.2 — moldura sem causa de fonte; critério vivo definido |

Sem alteração: o mecanismo do consumo cruzado (DIAG §3, efeito real), a refutação do §2 do DIAG
(sobreposição não derruba a sessão) e o §4 (linha 2408) não foram reabertos nesta frente.

**Resíduo fora do corte (registrado, não corrigido aqui):** (a) a barra não se reposiciona se a
geometria do Xvnc mudar em reconexão (§1.3) — frente do `DESK`, não dos lançadores; (b) os logs
dos ajudantes são arquivos únicos `/var/log/*.log` compartilhados pelas sessões (§1.2).

---

## 6. Arquivos propostos (`propostas/F3/`) — diffs conferidos, mínimos

1. **`sessao-remota.sh`** (completo) — único acréscimo funcional: os dois lançamentos
   (`python3 /etc/propria/barra_strut.py … &` e `python3 /etc/propria/popup_vigia.py … &`) após o
   `pcmanfm "$HOME"` e antes do laço, com o comentário da frente. `sh -n` limpo. Nada mais muda:
   HOME, XDG, Firefox, log e laço intactos.
2. **`popup_vigia.py`** (completo) — `import os` + `MARCA = "/tmp/propria-fechar-popups-%d" % os.getuid()`
   (com comentário) e a menção no cabeçalho. `py_compile` limpo. Todo o resto (grab, subida/
   varredura de classes, debounce de 0,3 s) intacto.
3. **`desktop_sessao.propria`** (completo, corte limpo: 1 global nova + 5 pontos + 1 comentário) —
   global `marca_popups` derivada uma vez por `executar_cmd(["id", "-u"])` (com fallback para
   `ambiente("USER")`); o snippet do tique (:416) monta o caminho por concatenação com aspas
   simples no shell; os quatro `rm` diretos (1275/2287/2611/2660) passam a usar a global.
   Diff contra o original conferido linha a linha: só esses pontos.
4. **`barra_strut.py` NÃO muda** — já é agnóstico de DISPLAY e de corrida (§1.2); a correção dele
   é só ser lançado. `xinitrc` também **não muda** — já lança os dois e, com a marca por uid, o
   lado local (root → `…-0`) emparelha sozinho com o `DESK` local (root → `id -u` = 0).

**Verificação sugerida no aceite (não executada aqui):** nas duas sessões ao mesmo tempo —
`xprop _NET_WM_STRUT_PARTIAL` na barra remota presente e workarea reduzida de 40 px; clique fora
no console não fecha pop-up remoto e vice-versa; `ls -l /tmp/propria-fechar-popups-*` mostra um
arquivo por uid, dono = dono da sessão.

# CONTRADITÓRIO INDEPENDENTE — build138-remoto (S0/S1/S2)

**Método:** re-derivação das fontes primárias, sem ler os relatórios das frentes
F1/F2/F3. Fontes usadas: desktop 9.4.27
(`build133/comp-desktop/opt/propria/apps/desktop_sessao.propria`), motor 9.17
(`build134/comp-motor/propria.c`), servicos 9.4.31 (`build135/comp-servicos/`),
tarballs publicados (`github-ota/v13…v31`), evidência da sessão real
(`build137-terminal/evidencia/`), a staging corrigida
(`build138-remoto/comp-desktop/` e `comp-servicos/`), o apkovl extraído da
própria ISO 9.1.3 (`~/workspace/propria-os-9.1.3.iso`) e a coleta do rig-antes
(logs/fotos, não relatórios de frente). Só leitura; nada foi editado.

---

## ALEGAÇÃO A — flag `programas_aberto` presa → die no `fechar()` → apps não abrem no remoto

### O mecanismo, re-derivado (parte que se confirma)

- `fechar_programas()` original: `build133/.../desktop_sessao.propria:2404-2411` —
  se `programas_aberto`, registra, chama `fechar(janela_programas)` na **linha
  2408** e só **depois** (2409) zera a flag. A linha 2408 é exatamente a linha
  citada nos 5 Avisos do `desktop-remoto.log`.
- No motor, `fechar()` sobre janela inativa faz `die()`
  (`build134/comp-motor/propria.c:1738-1743`, `gui_pegar`), e `die()` é
  `longjmp` para o tratador vigente (`propria.c:532-537`). Num callback de
  evento, o tratador é o `gui_chamar_seguro` (`propria.c:2740-2758`): o erro
  vira "Aviso:" no stderr e **o resto do callback não executa** — em particular,
  a linha que zeraria a flag nunca é alcançada. A flag fica presa para sempre
  (só `fechar_programas()` a limpa, e ela morre antes de limpar).
- Como a janela vira inativa "por fora": o motor, ao receber WM_DELETE
  (ClientMessage) ou DestroyNotify, apenas marca `fechar_pedido=1`
  (`propria.c:2715-2722`) e destrói a janela no laço (`propria.c:2460-2467`)
  **sem avisar o código Propria** — nenhuma flag de painel é limpa nesse
  caminho. Qualquer fecho pelo gerenciador de janelas (botão [X] do IceWM no
  Xvnc, morte da janela pelo WM) deixa `programas_aberto=verdadeiro` com handle
  morto. O gatilho é até mais amplo que "a sessão remota": vale para qualquer
  fecho externo de qualquer painel com este padrão (flag zerada depois do
  `fechar()`), padrão que se repete em `fechar_conf` (277-283), `fechar_menu`
  (286-296), `fechar_energia` (2343-2350) etc.
- Os caminhos dos 5 Avisos conferem um a um:
  - `ao_todos_luna` ×4: `ao_todos_luna` (2786-2800) → `ao_programas_menu()`
    (2419), cuja **primeira** linha é `fechar_menu()` (2420) → `fechar_menu`
    chama `fechar_programas()` no fim (295) → die na 2408. O painel Programas
    nunca é criado nesses cliques.
  - `ao_iniciar_img` ×1: `ao_iniciar_img` (2643-2645) → `ao_iniciar()`; o die
    na 2408 só é alcançável pelo ramo `menu_aberto` → `fechar_menu()` (2651-2653).
    No ramo "menu fechado", `ao_iniciar` não chama `fechar_programas`.

### Ataque 1 — a "prova" pela ausência de lançamento está mal fundamentada (e parcialmente se salva por outro canal)

A alegação diz: "nenhuma linha de lançamento no `desktop-remoto.log`". Isso
mistura dois canais distintos:

1. **`registrar_log` NÃO escreve no `desktop-remoto.log`.** `lancar()`
   (244-275) chama `registrar_log(slug, "abrir", "")` (272), que executa
   `python3 /opt/propria/sistema/logs.py registrar desktop <slug> abrir`
   (`registrar_log`, 330-338) → log **diário**
   (`build135/.../sistema/logs.py:45-47`: `dados/.sistema/logs/<dia>.log`).
   A ausência dessa linha no stderr não prova nada, porque ela nunca iria
   para o stderr.
2. **E o canal do diário estava MUDO para a sessão remota — provado pela
   própria evidência.** O desktop remoto subiu às 21:01:24 JST
   (cabeçalho do `desktop-remoto.log`) e ao subir executa
   `registrar_sessao("inicio", "sessao grafica")` (linha 3216 do desktop).
   No diário de 2026-12-07 **não há** nenhuma linha
   `sessao | desktop | inicio` na janela 21:01–21:08 (as sessões locais têm:
   06:17:22, 20:57:15). Motivo estrutural: `logs.py:registrar` (183-248)
   engole qualquer exceção (`except Exception: pass`, "nunca levanta
   exceção"); ele precisa criar a trava `logs/.lock` via `os.mkdir` e abrir o
   arquivo do dia em append — ambos em `dados/.sistema/logs/`, diretório
   criado e mantido por processos root. Como usuário comum (`teste`), a
   escrita falha em silêncio. **Logo, a ausência de linhas `<app> | abrir`
   no diário, na janela da sessão remota, não prova que `lancar()` não foi
   alcançado: esse canal não registrava NADA daquela sessão.** As linhas
   `fechar-pela-marca` de 21:07:03 e 21:08:07-08 no diário são compatíveis
   com a sessão **local** (root) concorrente — inclusive o
   `desktop-remoto.log` mostra a sessão remota recebendo
   `rm: can't remove '/tmp/propria-fechar-popups': Operation not permitted`
   ao tentar consumir a marca alheia.
3. **O canal que salva (em parte) a conclusão:** `lancar()` também faz
   `mostre "lancado: " + nome_app` (273), e `mostre` é `printf` no stdout
   (`propria.c:4621`). Na sessão remota, stdout **e** stderr do desktop vão
   para o mesmo arquivo: `sessao-remota.sh` (build135,
   `sistema/server/sessao-remota.sh`) roda
   `./propria-c apps/desktop_sessao.propria >> "$LOG" 2>&1`, com
   `LOG=$HOME/desktop-remoto.log`. Portanto a ausência de `lancado:` no
   `desktop-remoto.log` **é** evidência pertinente — mas fraca, não prova:
   `printf` para arquivo é bufferizado por bloco e o motor só faz
   `fflush(stderr)` nos avisos (`propria.c:2755-2756`); a sessão terminou
   com a morte do X no reboot das 21:08:13 (`X connection to :10.0 broken`),
   caminho em que stdout bufferizado pode se perder, enquanto os Avisos
   (stderr, não bufferizado) sobrevivem. Ausência de `lancado:` sustenta
   "nenhum lançamento completou e foi descarregado", não "nunca alcançou".
4. **Limite do alcance da alegação:** "todo clique morria antes da ação e ele
   nunca alcançou um `lancar()`" é verdade só para cliques de **abertura de
   painel** que começam por um `fechar_*` (`ao_programas_menu`,
   `ao_energia_menu` 2379-2380, `pedir_confirmacao` 1836-1839 na staging/
   1768-1771 no original, alternar do Iniciar). Cliques em **itens** não são
   bloqueados pelo die: `escolher()` chama `lancar()` **antes** de
   `fechar_menu()` (2018-2110, com `fechar_menu()` só no fim, 2111), e os
   itens do painel Programas e do menu vão por
   `ao_area_menu → escolher` (2244-2253) e `ao_item_luna → escolher`
   (2766-2784; o caso `pc:documentos` também lança em 2779 antes de fechar
   em 2780). Se o dono tivesse clicado num item, o app teria sido disparado
   (o die viria depois, num Aviso em nome de `ao_area_menu`/`ao_item_luna`).
   Não há nenhum Aviso com esses nomes no log — o que é **consistente** com
   a narrativa de que as tentativas dele foram abrir o painel (4× Todos os
   programas + 1× Iniciar) e o painel nunca abriu, logo nenhum item chegou
   a ser clicável. Mas é consistência, não prova: a abertura inicial do
   painel e a destruição externa que prendeu a flag também não estão
   registradas em nenhum log (o canal do diário estava mudo, ver item 2);
   são inferidas dos 5 Avisos, cada um dos quais prova apenas
   "flag verdadeira + handle inativo naquele clique".

### Ataque 2 — a reordenação da F2 é desnecessária? Auditoria da staging mesclada

Na staging (`build138-remoto/comp-desktop/.../desktop_sessao.propria`),
`ao_confirmar` (1806-1830) e `ao_sair` (1876-1899) **continuam** chamando o
fecho antes de agendar (`fechar_conf()` em 1808; `fechar_menu()` em 1877) —
a mescla já aposta no padrão F1. A aposta se sustenta para a classe do
defeito:

- Todos os `fechar()` da staging estão no padrão handle-local + flag/handle
  zerados antes + `tentar { fechar(jan) } erro {}` (grep completo: 18
  ocorrências, todas `fechar(jan)` dentro de `tentar`). O `die` do
  `fechar()` é capturado pelo `tentar/erro` do próprio interpretador
  (`propria.c:4663-4683`) dentro da função de fecho; nunca chega ao
  `longjmp` do callback. Em `ao_confirmar`: `fechar_conf()` não aborta mais;
  em `ao_sair`: a cadeia `fechar_menu → fechar_conf/fechar_energia/
  fechar_programas` (294-312) é protegida elo a elo; em
  `ao_linha_energia` (2431-2451): `fechar_energia()` (2419-2429) é protegida
  e os destinos (`ao_desligar/ao_reiniciar → pedir_confirmacao`,
  `ao_suspender`, `ao_sair`) não têm nenhum `fechar()` desprotegido antes
  do agendar.
- Chamadas restantes **antes** do `agendar_energia` nesses callbacks:
  `executar_cmd(["touch", "/tmp/propria-sessao-fim"])` (ao_confirmar 1814/
  1826; ao_sair 1886). No motor, `executar_cmd` só faz `die` com lista
  vazia, com `PROPRIA_PERMITIR_SISTEMA=0` ou com falha de `pipe()`
  (`propria.c:3220-3228`) — nenhum se aplica à sessão normal, e a
  reordenação da F2 (agendar antes do fechar) **também não cobriria** esse
  `touch`, que continuaria antes do agendar. `agendar_energia` em si
  (567-570) são duas atribuições: não há `die` possível ali.
- `mostrar_encerrando` (572-581) é chamado **depois** do agendar e pode, em
  tese, morrer (`janela()` no limite de 32 janelas, `propria.c:3559`;
  `gui_pegar` em `painel/posicao/rotulo/mostrar` se a janela recém-criada
  for destruída por fora — `gui_mostrar`, `propria.c:2851-2859`, até
  destrói e retorna se `fechar_pedido`). Não importa: o pendente já está
  gravado e o `longjmp` cai no `gui_chamar_seguro` dentro do laço externo
  que continua vivo — os temporizadores seguem disparando e o `tique`
  consome o pendente. Ou seja, para o `fechar()`, a reordenação é
  redundante na staging mesclada.

**Furo residual encontrado (não é da classe do fechar, mas a mescla não o
fecha):** no `tique()` (177-194), o pendente é **apagado antes** de
`acao_energia(nome_p, cmd_p)` (191-193), e `acao_energia` (1783-1804) chama
`executar_cmd` (1801) **sem** `tentar/erro`. Se esse `executar_cmd` fizer
`die` (falha de `pipe()`, p.ex.), o erro cai no `gui_disparar_timer`
(`propria.c:2759-2781`), que registra o aviso e **desativa o temporizador
do tique para sempre** (`t->ativo = 0`, 2779): o pendente já foi apagado,
não há repetição, e a sessão fica na tela "Encerrando…" com o tique morto.
Probabilidade baixa (exige falha de `pipe`/ambiente), mas é um caminho real
em que um `die` ainda aborta a ação de energia depois do agendar — e nem a
F1 nem a reordenação da F2 o cobrem; o remédio seria `tentar/erro` em volta
de `acao_energia` no tique, ou apagar o pendente só depois do disparo.
Parente menor: `ao_suspender` (1869-1874) não usa o agendar — chama
`acao_energia` direto após `fechar_menu()`; o mesmo `die` hipotético
perderia o suspender (sem prender flag nenhuma).

### Veredito A — **PROVÁVEL**

Mecanismo central **confirmado** no código e nos 5 Avisos (flag presa +
die na 2408 abortando a abertura do painel, 5/5 tentativas registradas).
A conclusão "apps não abrem" vale para o caminho que o dono de fato usou
(abrir o painel Programas), mas a alegação como formulada extrapola
(itens clicáveis lançariam antes do die) e a sua "prova" citada está no
canal errado: o diário estava mudo para a sessão remota (provado pela
linha de início de sessão ausente), e a ausência de `lancado:` no
`desktop-remoto.log` é evidência real porém enfraquecida pelo buffering
de stdout na morte do X.

---

## ALEGAÇÃO B — natureza do S0 do rig: defeito do produto ou estado local do guest?

Fatos do guest (coleta rig-antes, `logs/xrdp-sesman.log` e relatório de
coleta): 3 tentativas RDP como `nas`, sesman responde `errno 13` ao criar
`.vnc`, ao executar `waitforx` e ao executar o `Xvnc`; no guest,
`/opt` é `drwx------ root:nobody` e `/opt/propria` é `drwx------ root:root`
— `nas` (home em `/opt/propria/dados`, `05-usuarios.start`: `adduser -h
/opt/propria/dados`) não atravessa nem o próprio caminho de casa.

### O que os artefatos publicados dizem

1. **A imagem NÃO entrega 700.** Do apkovl dentro da própria ISO 9.1.3
   (`propriaos.apkovl.tar.gz`, extraído da ISO com xorriso):
   `./opt/` = `drwxr-xr-x 0/65534` e `./opt/propria/` = `drwxr-xr-x 0/65534`
   — **0755 root:nogroup** nos dois. O construtor do apkovl
   (`build110/scripts/build_apkovl.py`) herda os metadados do apkovl
   original e usa 0755 como padrão de diretório novo; nada ali produz 700.
2. **Os tarballs OTA carregam modos perigosos, mas eles não se propagam
   pelo mecanismo de aplicação.** Medido em todos os
   `servicos-*.tar.gz` publicados (`github-ota/v13…v31`), as entradas de
   diretório `opt` e `opt/propria` são: `02750`/`02755` (v13–v24),
   **`02700` de v25 a v30** e **`0700` na v31** (servicos 9.4.31). Porém o
   sombreamento (`build135/.../sistema/ota/componentes.py`, conferido
   idêntico no essencial em build111/120/126/135) copia **só arquivos**
   (`os.walk` sobre arquivos; `copiar_arquivo` com `shutil.copy2`), e
   diretórios só são criados via `os.makedirs(..., exist_ok=True)` quando
   faltam — **o modo de diretório gravado no tarball nunca é aplicado a
   `/opt` ou `/opt/propria` vivos**. Esses modos valem apenas dentro do
   depósito `dados/.sistema/componentes/<nome>/`, fora do caminho de
   travessia. São um risco latente real (qualquer caminho futuro/alterno
   que extraia o componente sobre a raiz — ou uma extração manual — pousa
   700/02700), mas não são, pelo mecanismo documentado, a entrega do 700.
3. **O instalador também não explica:** `copiar_sistema`
   (`build135/.../sistema/instalador/instalar.py:1098-1159`) faz
   `cp -a /opt` da raiz **viva** do live — que nasce 0755 do apkovl (item 1).
4. **A lacuna de reparo, essa sim, é do produto — confirmada.**
   `servidor.sh` (build135, `sistema/server/servidor.sh:75-80`) faz
   `chmod 755` só nos filhos (`apps`, `icones`, `sistema`,
   `sistema/server`) e 644/755 em arquivos — **nunca em `/opt` nem em
   `/opt/propria`**. A guarda do `40-midia.start:22-23` idem: `find … -type f
   … chmod o+r` — só arquivos, nunca os dois diretórios. Seja qual for a
   origem do 700, **nenhum código de boot do produto o corrige**: a classe
   de defeito que a build120 corrigiu para bibliotecas e arquivos ficou
   sem o elo dos dois diretórios de travessia.
5. **No hardware do dono, os diretórios eram atravessáveis.** A sessão do
   `teste` **abriu**: cabeçalho do `desktop-remoto.log` (21:01:24 JST),
   5 Avisos de callbacks do desktop rodando, e os metadados da partição
   (`metadados-particao.txt`): `.vnc/sesman_passwd-teste@propriaos:10`
   criado às 21:01. Para o sesman/Xvnc como `teste` chegar ao
   `sessao-remota.sh`, `/opt` e `/opt/propria` precisavam de travessia
   para ele naquele momento (execução para "outros" ou via grupo — a
   ressalva do grupo não salva o 700, que não concede nada a ninguém além
   do dono root). Logo, **700 root-only não é o estado universal entregue
   pelo produto**: ou os modos lá diferem, ou foram alterados em algum
   momento da vida daquela instalação.
6. **A origem do 700 no guest a132 fica indemonstrável com as fontes
   desta VM.** Nenhum código examinado (starters, OTA, instalador,
   servidor.sh, guardas) faz `chmod`/`chown` de 700 nesses dois
   diretórios; e há um sinal de mutação pós-imagem no próprio guest:
   `/opt/propria` aparece `root:root`, enquanto o apkovl o entrega
   `root:nogroup` (e `/opt` manteve `nogroup`). Sem ler a partição raiz
   do guest/dono e o histórico exato de instalação do a132 (fora das
   fontes primárias desta tarefa), não dá para nomear o autor do 700 —
   nem absolvê-lo como "estado local" nem condená-lo como "entrega".

### Veredito B — **REFUTADA como formulada**

A tese "a imagem/OTA entrega assim" cai nas duas pernas verificáveis:
a imagem entrega 0755 (apkovl da ISO 9.1.3) e o aplicador OTA não aplica
modos de diretório à raiz. Sobrevivem, **confirmados**, dois defeitos
menores do produto: (i) os tarballs de servicos gravam `opt`/`opt/propria`
em 02700 (v25–v30) e 0700 (v31) — veneno latente para qualquer extração
sobre a raiz; (ii) `servidor.sh` e a guarda do 40-midia não reparam os
dois diretórios, então um 700 vindo de qualquer origem é permanente e
mata toda sessão de usuário comum. A sessão do `teste` no hardware real
prova que lá não era 700; a origem do 700 do guest é **indemonstrável**
sem a partição raiz dele.

---

## ALEGAÇÃO C — o trecho novo no `40-midia.start` do componente servicos roda no boot (instalado + OTA)?

### Verificação no mecanismo real

1. **Como o componente é aplicado:** no boot, `01-atualizar.start` (da
   imagem) roda `sistema/ota/aplicar.py`, que extrai os pendentes para
   `dados/.sistema/componentes/<nome>/` (cabeçalho de `aplicar.py`); em
   seguida `02-componentes.start` (da imagem) roda
   `sistema/ota/componentes.py`, que copia **todos** os arquivos da árvore
   do componente sobre a raiz (`componentes.py:main` — `os.walk` +
   `copiar_arquivo(origem, os.path.join("/", rel_arq))`), com as únicas
   exceções `versao.txt`/`removidos.txt`. **Não há exclusão de `etc/`**:
   um `etc/local.d/40-midia.start` do componente servicos é copiado para
   `/etc/local.d/40-midia.start`, sombreando o da imagem. Confirmação de
   que 01/02 são da imagem e não do componente: o tarball
   `servicos-9.4.31.tar.gz` (v31) **não contém** `01-atualizar.start` nem
   `02-componentes.start` (extração tentada: "Not found in archive"); a
   lista de `etc/local.d/` dele é 00, 03, 05…99.
2. **O problema dos starters e a exceção do 40:** o serviço `local` do
   OpenRC expande a lista de `*.start` **uma vez, a partir da imagem** —
   starters **novos** nunca entram na fila, mas starters **substituídos
   rodam com o conteúdo novo**, porque o caminho já estava na lista. Isso
   não é conjectura: está documentado no cabeçalho do próprio
   `40-midia.start` vigente (`build135/.../etc/local.d/40-midia.start:
   37-45`) e é o padrão estabelecido desde a build97 (linhas 53-61:
   "posição 40, bem depois do aplicador 01 e do sombreamento 02"). É
   exatamente por esse mecanismo que publicar, backup, logs, servidor
   xrdp, IA, drivers, impressoras e Tarefas já nascem hoje de trechos
   deste mesmo arquivo (linhas 46-155). O `40-midia.start` do tarball da
   v31 é **byte-idêntico** ao da árvore build135 (diff vazio, 9.081 B,
   modo 0750 no tarball).
3. **O trecho novo da staging:** `build138-remoto/comp-servicos/etc/
   local.d/40-midia.start` = o da build135 **mais 15 linhas no fim**
   (diff único), lançando `/opt/propria/sistema/energia-vigia.sh` com
   guarda anti-duplicidade por `/proc` — o mesmo padrão dos laços
   irmãos. O vigia chega pelo mesmo componente e pelo mesmo
   sombreamento (`comp-servicos/opt/propria/sistema/energia-vigia.sh`),
   e o trecho só o lança se o arquivo existir. A posição no fim do
   arquivo é segura: o único `exit` anterior é a guarda de montagem da
   linha 4 (dados montados é pré-condição de todo o resto). No boot em
   que o OTA é aplicado, a ordem 01 (aplica) → 02 (sombreia) → 40
   (executa o conteúdo novo) faz o trecho valer **já nesse boot**, sem
   esperar o seguinte. O anfitrião está correto; um starter novo
   (p.ex. `41-energia.start`) é que nasceria morto, como a alegação
   temia — mas não é o caso.

### Ressalva de empacotamento (condição, não refutação)

Na árvore de staging, o arquivo está com modo **0660**
(`-rw-rw----`), enquanto `.start` precisa ser executável: o tarball da
v31 o traz em **0750**, e o empacotador da v31
(`build135/empacotar-v31.py`, "GUARDA DE MODOS") registra o acidente
real — modos achatados para 0660 fizeram "nenhum serviço/desktop subir
após aplicar" — e **aborta** se algum `.start` não estiver em 0750. Se a
staging for empacotada passando por essa guarda (ou com normalização
equivalente), o trecho roda; se alguém empacotar a árvore crua sem a
guarda, o `40-midia.start` sombreado perde o executável e morre **o
arquivo inteiro**, não só o trecho novo. É pré-condição de empacotamento
a conferir no pacote final, não defeito do anfitrião escolhido.

### Veredito C — **CONFIRMADA**

O sombreamento de `etc/` existe, é genérico (só exclui os metadados do
componente) e o caso do starter substituído está documentado e em
produção desde a build97: o trecho novo no `40-midia.start` do
componente servicos roda no boot de um sistema instalado + OTA, já no
boot da aplicação. Única condição: empacotar com o `.start` em 0750
(guarda que o empacotador da v31 já impõe).

---

## Resumo

| Alegação | Veredito | Núcleo |
|---|---|---|
| A — flag presa/die bloqueou os apps no remoto | **PROVÁVEL** | Mecanismo confirmado (2408, longjmp, flag após o fechar); "prova" pelo log estava no canal errado (diário mudo p/ a sessão remota) e o alcance é só de abertura de painéis, não de itens. Na staging, a reordenação da F2 é redundante p/ o fechar; resta um furo estreito no tique (pendente apagado antes de `acao_energia` sem `tentar`, com desativação permanente do tique se `executar_cmd` morrer). |
| B — S0 é defeito do produto (imagem/OTA entrega 700) | **REFUTADA como formulada** | Imagem entrega 0755 (apkovl da ISO 9.1.3); o sombreamento OTA não aplica modos de diretório. Confirmados: tarballs com 02700/0700 latentes e ausência de reparo em `servidor.sh`/40-midia. Origem do 700 do guest: indemonstrável sem a partição raiz. No hardware do dono não era 700 (a sessão do `teste` abriu). |
| C — trecho no `40-midia.start` do componente roda no boot | **CONFIRMADA** | `componentes.py` copia `etc/` sobre a raiz após o aplicador; starter substituído roda com conteúdo novo (padrão desde a build97, documentado no próprio arquivo). Condição: empacotar o `.start` em 0750 (staging hoje está 0660 na árvore; a guarda do empacotador barra isso). |

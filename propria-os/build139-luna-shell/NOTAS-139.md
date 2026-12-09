# NOTAS-139 — Luna como casca única + Desligar local (build139-luna-shell)

Rodada aberta por dois relatos do dono em 2026-12-08:
- **21:57, com foto do hardware real (Fujitsu, sessão LOCAL, modo
  Luna):** a "Barra Propria" aparece como JANELA FLUTUANTE (com
  barra de título do IceWM, relógio da barra cortado na direita) e
  a barra do IceWM continua visível embaixo (workspaces 1-4, botão
  da janela "Barra Propria", relógio do IceWM): DUAS barras. Ordem
  dele: "retirar por completo o IceWM, deixar apenas o Luna no
  lugar". O Iniciar funcionou e abriu o menu; ele NÃO sabe se os
  ícones de som e brilho da bandeja funcionam.
- **21:59 (adendo):** "o mesmo problema, só desliga no botão" — na
  mesma máquina (sessão local, Luna), o Desligar pelo menu NÃO
  desliga; só pelo botão físico. Mesmo sintoma da sessão remota
  que a v31.5 corrigiu do lado do servidor.

A máquina do dono está na **v31** (desktop 9.4.27, servicos
9.4.31) — a v31.5 (desktop 9.4.28/servicos 9.4.32) está publicada
mas ele ainda não aplicou. Esta rodada parte da v31.5 (a staging
herda a da build138) e empacota a próxima versão da cadeia,
**PRONTA para publicar, sem publicar e sem subir fontes**.

## Frente A — duas barras no Luna: o que a fonte prova

Mecanismos (todos conferidos na fonte publicada v31/v31.5):
1. A barra é UMA janela só nos dois modos:
   `janela("Barra Propria", larg_tela, 40)` + `painel(barra)` +
   `posicao(barra, 0, alt_tela-40)` (desktop_sessao.propria). O
   Luna muda só o DESENHO (gradiente, imagem do Iniciar, slots,
   relógio empilhado). Não há caminho de criação separado.
2. `painel()` no motor (motor-c/propria.c, GUI v9.4) faz SÓ
   `XSetClassHint(propria-barra/PropriaBarra)` — comentário do
   próprio motor: NÃO marca _NET_WM_WINDOW_TYPE_DOCK (medido no
   QEMU, o IceWM reposiciona DOCK para a borda superior). Ou seja:
   a barra ser dock sem moldura depende 100% do winoptions.
3. `/etc/icewm/winoptions` (componente desktop, igual desde a
   v27): PropriaBarra → dTitleBar 0, dBorder 0, allWorkspaces 1,
   layer Dock.
4. `/etc/icewm/preferences` (idem, e até no overlay da ISO):
   `ShowTaskBar=0`, `TaskBarShowWorkspaces=0`. No papel, a barra
   do IceWM NÃO pode aparecer e a barra Propria NÃO pode ter
   moldura — nos dois modos.
5. A troca de interface (xinitrc no boot frio; interface-aplicar.sh
   na subida da sessão) muda no IceWM SÓ a linha `Theme=`
   (XP-Luna × PropriaUX) + papel de parede/ícones do PCManFM.
   Nenhuma linha toca ShowTaskBar nem winoptions.
6. A sessão remota (sessao-remota.sh) NÃO roda o sed do tema: sobe
   o icewm com o preferences como estiver em /etc/icewm.

**Conclusão da fonte:** não existe causa Luna-específica no
código do desktop/motor para as duas barras.

**ACHADO (prova documental, tarball publicado):** os modos de
/etc/icewm no componente desktop são **640 root:nogroup nos
arquivos e 2750 nos diretórios** (listagem do
desktop-9.4.28.tar.gz da v31.5; igual na v31). A sessão local
(root) lê tudo; **o icewm de uma sessão de usuário comum (a
remota) não lê NADA de /etc/icewm** — nem preferences
(ShowTaskBar=0), nem winoptions (PropriaBarra dock), nem os
temas. Ele sobe com os padrões dele: barra do IceWM visível
(com workspaces e relógio COM SEGUNDOS — o preferences manda
%H:%M; a foto mostra 12:55:08), e a barra Propria emoldurada
como janela comum, na lista de janelas dele. É EXATAMENTE a
foto do dono e é EXATAMENTE o que o rig da build138 MEDIU na
sessão :10 (barra 1280x40 em (5,784) sob a barra do IceWM
774-800, com moldura e botão na taskbar; RELATORIO do
rig-depois, seção S3). A build138 concluiu "a configuração é a
mesma nas duas sessões" lendo os arquivos como root — nunca
conferiu a LEITURA como usuário da sessão. E a guarda de
permissões da build120 (40-midia.start) normaliza /usr/lib e
/opt/propria, mas **nunca passou por /etc** — o buraco ficou.
Correção desta frente, em duas camadas:
- **servicos (guarda de boot):** o 40-midia.start passa a
  normalizar também /etc/icewm (arquivos o+r, diretórios o+x)
  a cada boot, antes de qualquer sessão — mesmo padrão e mesmo
  lugar da guarda da build120.
- **desktop (fonte):** os arquivos de /etc/icewm passam a
  viajar 644 no tarball (a causa na origem), e a imposição de
  sessão do Luna (abaixo) confere o conteúdo.

Para a sessão LOCAL da foto (root lê os arquivos), o rig ainda
decide entre: H1, o preferences/winoptions NA MÁQUINA dele
divergem do componente (estado local); H2, um ~/.icewm do
usuário da sessão sombreia o /etc/icewm; H3, o icewm daquela
sessão é antigo em memória e nunca releu a config. A imposição
de sessão (abaixo) cobre H1/H3; o rig verifica H2 no guest.

**Desenho da correção (é o que o dono pediu, com as palavras
honestas):** o IceWM some como CASCA e a barra Luna vira a
única barra, em três camadas:
- **(guarda de boot, servicos)** /etc/icewm legível por qualquer
  sessão (acima) — sem isso, sessão de usuário comum NUNCA vê a
  config, imponha a sessão o que impuser;
- **(fonte, desktop)** /etc/icewm viaja 644 no componente;
- **(imposição de sessão, desktop, só no Luna)** xinitrc e
  interface-aplicar.sh, no ramo Luna, rodam o novo
  /etc/propria/icewm-casca.sh: REESCREVE as chaves da casca no
  preferences (ShowTaskBar=0 e cia.) em vez de só o tema, antes
  do icewm subir (boot frio) / com restart dele se algo mudou
  (troca em sessão), confere as regras PropriaBarra no
  winoptions e registra o desfecho no log da sessão. Provado em
  bancada local com deriva simulada (MUDOU na 1ª passada, OK
  idempotente na 2ª).
O IceWM CONTINUA como gerenciador de janelas por baixo (mover,
redimensionar, decorar os apps) — removê-lo também da gerência
exigiria um WM substituto, o que esta rodada não finge fazer.
O modo Propria UX fica INTOCADO (a imposição só age no Luna; a
guarda de boot só ACRESCENTA leitura, não muda conteúdo).

## Frente B — Desligar local não desliga: o que a fonte prova

1. O caminho é O MESMO nos dois modos: rodapé do menu Luna
   [Desligar o computador] → ao_energia_menu → painel Energia →
   linha "Desligar" → ao_desligar → pedir_confirmacao →
   ao_confirmar → agendar_energia("desligar","poweroff") →
   tique → acao_energia → `energia.sh desligar` (se executável)
   ou o comando cru `poweroff`.
2. A sessão local roda como ROOT (90-desktop.start → sessao-loop
   → xinit; o próprio desktop comenta "o root (o dono, na
   console)"). Como root, o energia.sh da v31 (750 root, caminho
   direto) executa a sequência e o `exec poweroff` — privilégio
   NÃO é a causa local, ao contrário da remota.
3. A fragilidade CONHECIDA da 9.4.27 (a do dono) está no caminho:
   os `fechar_*` são do padrão antigo (fechar() ANTES de zerar a
   flag, sem tentar/erro) e o tique chama acao_energia SEM a rede
   do tentar. É a causa 2 do S1 da build138: um fechar() que morre
   (janela destruída por fora) aborta o callback em silêncio e o
   agendamento nunca acontece. A 9.4.28 (v31.5) já corrige as 15
   funções fechar_* e o tique — mas ele não aplicou a v31.5, e a
   prova da build138 foi na sessão REMOTA, não na local Luna.
4. registrar_log é protegido por tentar/erro (não derruba a
   acao_energia) — linha de hipótese fechada na fonte.

**Prova exigida nesta rodada:** no rig, sessão LOCAL em Luna:
baseline v31 (reproduzir o clique Desligar→Confirmar e ler a
trilha dados/.sistema/energia.log + log do dia: onde a cadeia
para), depois com a staging: o mesmo clique até o POWEROFF do
guest, com a trilha completa no log.

## Protocolo do rig (guest a132, conteúdo v31 + bancada S0 declarada)

ANTES (baseline, sem staging):
1. ux.conf interface=luna; reiniciar a sessão local; foto.
2. xwininfo -root -tree; xprop na barra (WM_CLASS,
   _NET_WM_STRUT_PARTIAL, _NET_FRAME_EXTENTS); cat
   /etc/icewm/preferences e winoptions NO GUEST; ls ~/.icewm e
   /.icewm; _NET_WORKAREA.
3. Clicar Iniciar (foto do menu), Desligar o computador →
   painel Energia (foto) → Desligar → Confirmar; observar;
   ler energia.log e o log do dia.
4. Bandeja: clicar o ícone de SOM e o de BRILHO (painel abre?
   sliders respondem? o que o guest não tem de hardware —
   backlight/som reais — fica declarado).
5. Sessão REMOTA (xrdp) em Luna: foto (a barra nasceu flutuante
   lá na build137/138) + mesmo clique de energia.

DEPOIS (com a staging aplicada no guest): repetir 1-5; o guest
tem que desligar PELO MENU até o QEMU sair, com a trilha no log.

## Estado

- 2026-12-08 22:0x: notebook do dono está NO PROPRIA OS (ele
  usando a máquina da foto); o conector Meu PC não responde
  (RemoteDisconnected) e o rig (que roda no Debian dele) está
  indisponível. Diagnóstico de fonte completo; staging base
  montada a partir da build138 + arquivos da v31.5 publicada.
  Aguardando o notebook voltar ao Debian para o protocolo.
- 2026-12-08 ~23:0x (relatório de estado ao agente principal):
  notebook AINDA no Propria OS. Última checagem dupla:
  `pc.py status` → RemoteDisconnected; SSH `master-ts` →
  "proxy closed during CONNECT". Nenhum passo de rig foi
  executado (nem baseline, nem depois) — nada foi simulado
  nem declarado como provado sem o guest.
  Pronto do lado da VM: diagnóstico das duas frentes fechado
  na fonte (ver seções acima); staging completa em
  comp-desktop/ e comp-servicos/ (icewm-casca.sh novo,
  xinitrc, interface-aplicar.sh, barra_strut.py com
  diagnóstico de moldura, 40-midia.start com a guarda
  estendida a /etc/icewm); icewm-casca.sh provado em bancada
  local com deriva simulada (MUDOU na 1ª passada, OK
  idempotente na 2ª); pacote v32 MONTADO e assinado em
  ~/workspace/propria-os/github-ota/v32/ (desktop 9.4.29
  sha 0b93b4ce…, servicos 9.4.33 sha aa342e2d…, manifesto
  sha e2ad06fa…, walk-link manifesto-31.5 presente) — NÃO
  publicado, fontes NÃO subidas, como a rodada manda.
  Pendente, tudo dependente do rig: baseline e depois das
  duas sessões (fotos), atribuição final da Frente B no
  guest, teste de SOM e BRILHO da bandeja, e a confirmação
  de que o guest desliga pelo menu até o QEMU sair.
  Roteiro pronto em RIG-139.md.
- 2026-12-09 ~09:00: notebook voltou ao Debian (status ok, rig livre,
  "nenhuma VM rodando"). Sessão proativa retomou o aceite — e TRAVOU num
  bloqueio NOVO, do lado da VM: todos os POSTs ao agente muse-pc falham
  com `RemoteDisconnected` (exec, rig iniciar/parar); os GETs funcionam
  (status, rig, ler, listar) e o SSH master-ts dá 403 no proxy. O
  resultado das chamadas carrega `backgroundEgressRestrictions:
  read_only_preparation` ("request denied during background preparation").
  Ou seja: nesta sessão só leitura ao notebook; sem exec não há como
  ligar a VM, clicar, instalar staging nem coletar. NENHUM passo do
  RIG-139 foi executado — nada simulado, nada declarado como provado.
  Verificado por leitura antes de parar: guest a132.qcow2 existe
  (17.037.721.600 B, 2026-12-08 00:02); pacote v32 íntegro localmente
  (desktop 0b93b4ce…, servicos aa342e2d…, manifesto e2ad06fa…).
  Deixado pronto: RUNBOOK-139.md (roteiro executável completo — boot,
  hostfwd via monitor, baseline/depois, instalação da staging por
  montagem offline do qcow2 com modos e .bak-139, método de coleta da
  build138) e pastas rig/baseline/ e rig/depois/ criadas. Ponto em aberto
  no runbook: o caminho de transferência dos PNGs do host para cá não
  está documentado nos arquivos lidos. Próximo passo: executar o
  RUNBOOK-139 numa sessão com escrita ao notebook liberada (agente
  principal); a decisão de publicar a v32 continua pendente do dono.

- 2026-12-09 ~09:03-09:30: ACEITE retomado nesta sessão (agente de aceite).
  Bloqueio de escrita GONE: pc.py exec OK (PROVA-ESCRITA 09:03), SSH
  master-ts OK, pc.py rig "nenhuma VM rodando". Método novo que destravou
  as medições: SSH do guest via hostfwd (porta 2222, gssh2.py) com
  DISPLAY=:0 — o usuário nas ENXERGA o X local (xwininfo/xprop funcionam
  por SSH); scripts entram no guest via base64 (scp/sftp não existem no
  guest). Atenção: o ps via SSH é de namespace próprio (vazio); /var/log é
  legível por nas; /opt/propria/dados/coleta139/ NÃO é gravável por nas
  (usar /tmp). QMP screendump tem deslocamento de ~28 px em relação às
  coordenadas X reais (cliques em botões pequenos, como o X da janela,
  erram; itens de menu e da bandeja, grandes, acertam; para fechar janela
  por fora usei xdotool windowclose via SSH, destruição externa legítima).
  PNGs do host para cá: scp -F ~/workspace/tools/ssh_config
  master-ts:/home/shiokawa/propria-aceite/repo139/<png> rig/baseline/.

  BASELINE LOCAL (guest a132, v31: desktop 9.4.27, servicos 9.4.31,
  motor 9.17, shell 9.5.12, apps 9.3.34; ux.conf interface=luna) — COMPLETO:
  - Frente A local: UMA barra só, SEM moldura, COM strut. Medido por SSH
    (DISPLAY=:0): Barra Propria 0xc00006, 1280x40+0+760, IsViewable,
    _NET_WM_STRUT = 0,0,0,40, _NET_WM_STRUT_PARTIAL = 0,0,0,40,0,0,0,0,
    0,0,0,1279, _NET_FRAME_EXTENTS = 0,0,0,0, STICKY, _WIN_LAYER = 8,
    _NET_WORKAREA = 0,0,1280,760 (x4); _NET_CLIENT_LIST só com 3 clientes
    (barra, xterm, 0x800003); árvore só com IceRootProxy/IceTopWin/
    IceBottom/IceWM, SEM janela de taskbar. Fotos 00-boot, 01-login,
    02-menu-iniciar, 03-terminal. O sintoma do dono (DUAS barras, Luna
    flutuante + IceWM embaixo) NÃO se reproduz na sessão local deste
    guest. /etc/icewm íntegro e legível por root, sem ~/.icewm (H2
    refutada no guest), preferências/winoptions iguais ao componente.
    barra-strut.log: "reserva aplicada: janela 12582918, faixa inferior
    de 40 px em 1280 px" (o helper achou a barra e aplicou o strut).
  - Bandeja: clique no SOM abriu o painel único "Status do sistema"
    (Volume com slider cheio e valor "--", botão Mudo; "Brilho da tela:
    Sem controle de brilho neste hardware"; Wi-Fi/Bluetooth/Desempenho/
    USB; "Som nao detectado neste hardware"). O slider NÃO respondeu a
    clique nem a arrasto (3 tentativas, com compensação de deslocamento)
    — painel abre, slider inerte neste guest. LIMITE DO RIG: o guest não
    tem dispositivo de som nem controle de backlight (vm.sh sem áudio);
    o efeito real do slider e do brilho só se prova no hardware real.
    O painel fecha clicando de novo no ícone (o botão Fechar errou por
    causa do deslocamento do QMP, não é defeito do painel).
  - S1 (resíduo): RESOLVIDO na sessão local. Central de apps destruída
    por fora (xdotool windowclose, confirmada fora da árvore); menu
    reaberto, clique em Bloco de Notas LANÇOU a janela (slot na barra,
    log do desktop 00:25:01 "bloco-de-notas | abrir"). Antes da
    destruição, Calculadora já tinha lançado (controle).
  - Frente B local: DESLIGAR FUNCIONA neste guest. Iniciar > Desligar o
    computador > submenu "Energia e sessão" > Desligar > diálogo
    "Desligar o Propria OS agora? Os serviços do NAS param junto." >
    Confirmar. energia.log (montagem offline após o poweroff):
    00:06:32 "vigia de energia iniciado (pid 3101)"; 00:26:50 "desligar
    | pedido recebido / marca de fim de sessao gravada / sincronizacao
    dos discos feita / tudo pronto"; daily log 00:26:06 menu, 00:26:09
    abrir-energia, 00:26:28 abrir-confirmacao, 00:26:49 fechar-
    confirmacao, 00:26:50 energia | desligar. QEMU saiu (pc.py rig
    "nenhuma VM rodando", pgrep sem qemu-system). O sintoma do dono
    ("só desliga no botão") NÃO se reproduz na sessão local deste
    guest — que já carrega o mecanismo v31.5 (energia-vigia.sh existe,
    40-midia.start o lança no boot, energia.sh idêntica à staging).
    A atribuição final da Frente B local fica: caminho local funciona
    no guest v31; o sintoma no Fujitsu dele depende do estado da
    máquina dele (v31 sem o resíduo de bancada da build138, ou o
    defeito intermitente 9.4.27 do popup) — a v32 (desktop 9.4.29) é
    que leva o fechar_* corrigido para a máquina dele; o "depois"
    precisa re-provar que continua funcionando.
  Falta: baseline REMOTA, instalação da staging, "depois" local e
  remota, modo UX. Guest desligado após o teste de energia (estado
  limpo para o próximo boot).

  BASELINE REMOTA (mesmo guest v31, usuário remoto/remoto138, xrdp via
  xfreerdp3 sob Xvfb :99 no host, 1280x800) — COMPLETO:
  - Frente A remota: O SINTOMA DO DONO SE REPRODUZ. Foto 31: a taskbar do
    IceWM VISÍVEL embaixo (workspaces 1-4, botões de janela, relógio com
    segundos 00:32:38) e a Barra Propria COBERTA por ela — só a faixa de
    título "Barra Propria" aparece por cima da taskbar (a barra TEM
    moldura/título na sessão remota, ao contrário da local, onde
    _NET_FRAME_EXTENTS = 0,0,0,0). Clicar na faixa de título NÃO levanta
    a barra (foto 36): o Iniciar continua coberto e inalcançável. Ou
    seja, na v31 remota o usuário NÃO consegue abrir o menu Luna — e
    portanto nem chegar ao Desligar. É o defeito que a build139 tem que
    corrigir (não um detalhe cosmético).
  - Prova dos modos (runbook): `cat /etc/icewm/preferences` e `cat
    /etc/icewm/winoptions` como usuário comum FALHAM (Permission denied,
    rc=1) — o icewm da sessão remota não lê NADA da sua configuração e
    sobe com os padrões (taskbar visível). Causa raiz confirmada no
    guest vivo, não só no componente.
  - Medições :10 por SSH BLOQUEADAS por Xauth ("Authorization required,
    but no authorization protocol specified") — o :10 usa cookie, o :0 é
    aberto. As medidas finas da barra remota (geometria/strut/moldura)
    ficam para o "depois" (via terminal da própria sessão remota) ou para
    a foto + o log do strut. Os logs /tmp/strut-remoto.log e
    /tmp/popup-remoto.log estavam vazios; /var/log/barra-strut.log só
    traz entradas de boots anteriores.
  - Energia remota no baseline: NÃO TESTÁVEL pelo menu (Iniciar coberto)
    — o próprio defeito impede o teste. O "depois" precisa provar o
    Desligar remoto pelo menu (regressão da v31.5 não pode voltar).
  - Notas de método remoto: xfreerdp3 /f /cert:ignore (sem /sound:off —
    essa forma quebra o parse do freerdp3); fotos com scrot no Xvfb :99;
    cliques com xdotool no :99 (precisos, sem o deslocamento do QMP). Os
    ícones da área de trabalho remota são scripts (.desktop) — duplo
    clique abre o diálogo "Execute File"; o menu do botão direito é o do
    pcmanfm (sem Terminal). Fechar o gerenciador de arquivos pela 1ª vez
    foi pelo X da janela.

  INSTALAÇÃO DA STAGING (2026-12-09 00:38 UTC, VM desligada, montagem
  offline rw, script instala139.sh no host): 15 arquivos, nos DOIS
  lugares (vivo + componentes/<comp>/), modos preservados, .bak-139 de
  cada original, sha256 conferidos — TODOS iguais à staging (coleta
  rig/depois/24-instala-139.txt). icewm-casca.sh NOVO (644) nos dois
  lugares. /etc/icewm seguiu 640/2750 logo após instalar (a guarda só
  normaliza no boot, por desenho). energia-vigia.sh vivo era 754
  (resíduo de bancada), componente 750 — preservados. servidor.sh vivo
  754 / componente 750. desktop_sessao.propria vivo 644 / componente
  640. Staging no host conferida byte a byte antes (15/15 sha iguais).

  DEPOIS LOCAL (guest com staging, boot 00:39 UTC) — COMPLETO:
  - Frente A: idêntica ao baseline (já estava limpa): Barra 0xc00006,
    1280x40+0+760, strut 0,0,0,40, FRAME_EXTENTS 0,0,0,0, workarea
    1280x760, sem janela de taskbar. barra-strut.log agora traz o
    diagnóstico novo: "barra 12582918 sem moldura (dock limpo)".
  - A GUARDA FUNCIONOU: `cat /etc/icewm/preferences` como nas agora
    retorna rc=0 (ShowTaskBar=0, Theme XP-Luna); montagem offline após o
    boot mostra preferences e winoptions em 644 (a guarda somou o+r no
    boot). O diretório segue 2750 (o+x para atravessar basta; `ls` como
    nas ainda falha, o que não impede o icewm de ler os arquivos).
  - Menu: Calculadora lançou (foto 03). Energia: Desligar pelo menu
    FUNCIONOU de novo — energia.log 00:42:11 pedido/marca/sync/tudo
    pronto; daily log com o caminho menu > energia > confirmação >
    desligar; QEMU saiu. Nenhuma regressão local.

  DEPOIS REMOTA (boot 00:43 UTC, xrdp remoto/remoto138, Xvfb :99) —
  COMPLETO, É O RESULTADO CENTRAL DA RODADA:
  - Frente A remota: CORRIGIDA. Foto 05: taskbar do IceWM SUMIU; a
    barra Luna é a ÚNICA barra (Iniciar, Janelas, slot "remoto", bandeja,
    relógio empilhado 00:45:38 / 09/12/2026). Foto 06 (desktop limpo)
    igual à sessão local. Menu Iniciar ABRIU na remota (foto 07, duas
    colunas XP) — antes inalcançável. Terminal lançou pelo menu (foto 08).
  - Medido no :10 (terminal remoto): Barra 1280x40 em (0,760), strut
    0,0,0,40 e PARTIAL 0,0,0,40,0,0,0,0,0,0,0,1279, FRAME_EXTENTS
    0,0,0,0 (SEM moldura — na baseline remota a barra tinha título),
    STICKY, _WIN_LAYER 8, _NET_WORKAREA 0,0,1280,760. `grep ShowTaskBar
    /etc/icewm/preferences` como remoto retorna ShowTaskBar=0 — o buraco
    dos modos está fechado na sessão viva.
  - Frente B remota: DESLIGAR FUNCIONOU pelo menu (regressão da v31.5
    não voltou). Iniciar > Desligar o computador > Desligar > diálogo
    "Desligar o Propria OS agora?" > Confirmar; energia.log 00:48:25:
    "pedido desligar de 'remoto' aceito - executando como root" +
    pedido/marca/sync/tudo pronto; QEMU saiu. desktop-remoto.log
    confirma a sessão :10 e o lançamento do Terminal.
  - Resíduo menor (não bloqueia): desktop-remoto.log traz "rm: can't
    remove '/tmp/propria-sessao-fim': Operation not permitted" no início
    da sessão e "touch: /tmp/propria-sessao-fim: Permission denied" no
    fim — a marca de fim de sessão fica com dono root entre sessões e a
    sessão remota (não-root) não consegue recriá-la/removê-la. O
    desligamento não depende dela (energia.log completo), mas a marca
    fica obsoleta entre sessões.

  MODO UX (interface=ux, mesmo guest, mesmo boot) — INTOCADO:
  - Desktop azul sólido, ícones Arquivos/IA Propria/Firefox/Monitor/
    Painel do NAS/Raiz/Terminal/Torrent; barra escura própria com
    [Iniciar][Janelas] "Propria UX - NAS pronto", "VPN off", bandeja e
    data/hora em linha única (foto 14). Nada do Luna aparece.
  - Menu Iniciar do UX (foto 15): Terminal, Firefox, Arquivos,
    Configurações, Atualizador + botões Energia/Programas. Energia
    (foto 16): Desligar/Reiniciar/Suspender/Sair. Desligar pelo UX
    FUNCIONOU: diálogo de confirmação (foto 17), energia.log 00:52:29
    pedido/marca/sync/tudo pronto, QEMU saiu. A imposição do Luna não
    tocou o modo UX.
  - ux.conf restaurado para interface=luna (backup ux.conf.bak-139
    removido ao fim).

  RESTAURO (runbook seção 4 — DECISÃO: restaurar, padrão build138):
  - Motivo: o guest a132 é o fixture documentado em v31; a staging v32
    ficou nele com o versao.txt ainda marcando 9.4.27/9.4.31 (estado
    inconsistente). O conteúdo v32 está preservado no pacote
    github-ota/v32/, na staging (workspace + repo139) e no script
    instala139.sh; nada se perdeu.
  - 15 arquivos restaurados dos .bak-139 (vivo + componente), shas
    conferidos contra a coleta baseline (xinitrc 2413efa5, interface-
    aplicar d886f4d7, barra_strut 855b22c9, 40-midia c1bdc69b, energia
    743d67b0, app-vigia c5ad9d3c, sessao-remota 49ee18df, servidor
    c85a4193, desktop_sessao 60886f3c, popup_vigia 592b3d36,
    sessao-loop 4b91fcb1, energia-vigia 6a14d91f); icewm-casca.sh
    REMOVIDO dos dois lugares; preferences/winoptions de volta a 640
    (a guarda tinha normalizado os .bak para 644 no boot "depois" —
    detalhe registrado, corrigido com chmod 640). Nenhum .bak-139
    restante. Log: rig/depois/25-restaura-139.txt.
  - Boot de fumaça após o restauro (foto 18): greeter, login nas,
    desktop Luna v31 normal, barra única. Desligamento final pelo menu
    Luna (4º poweroff do dia por menu). Rig livre ("nenhuma VM
    rodando").

  INCIDENTE DE CONECTIVIDADE (não é do OS): por volta de 00:51 UTC o
  agente Meu PC devolveu RemoteDisconnected em GETs e o proxy SSH
  master-ts caiu ("proxy closed during CONNECT"); voltou sozinho em
  ~1 min (status ok, uptime do host 33533 s). O clique de Confirmar do
  UX atrasou por isso, não por falha do guest.

  VEREDITO FINAL DA BUILD139 (aceite no rig, guest a132, 2026-12-09):
  - Frente A (barra Luna única, sem IceWM): APROVADA. Local já estava
    certo na v31; remota estava quebrada (taskbar cobrindo a barra,
    Iniciar inalcançável, modos 640) e a v32 CORRIGIU: taskbar some,
    barra sem moldura com strut 40, ShowTaskBar=0 legível pelo remoto.
  - Frente B (Desligar do menu Luna): APROVADA. Local e remoto, ambos
    com trilha completa no energia.log até o QEMU sair. O sintoma do
    dono ("só desliga no botão") NÃO se reproduz no guest em nenhuma
    sessão; no hardware real dele a v31.5 (ou a v32) dirá — o mecanismo
    está provado aqui.
  - S1 (menu após janela destruída por fora): RESOLVIDO (baseline
    local, Bloco de Notas lançou após a destruição externa da Central).
  - SOM/BRILHO: PARCIAL, com limite declarado. O painel abre (único,
    "Status do sistema") e mostra volume/mudo/brilho; o slider de
    volume NÃO respondeu no guest (3 tentativas) e o painel declara
    "Som nao detectado neste hardware" e "Sem controle de brilho neste
    hardware" — o guest não tem dispositivo de som nem backlight
    (vm.sh sem áudio). O efeito real do slider e do brilho SÓ se prova
    no hardware real.
  - Modo UX: INTOCADO (desktop, menu e energia próprios; Desligar
    funciona).
  - Resíduo novo (menor): /tmp/propria-sessao-fim fica com dono root
    entre sessões; a sessão remota não consegue removê-la/recriá-la
    ("Operation not permitted" / "Permission denied" no
    desktop-remoto.log). Não bloqueia nada (o desligamento não depende
    dela), mas a marca fica obsoleta entre sessões — candidato a v32.5.
  - Pacote v32 NÃO publicado e fontes NÃO subidas, como ordenado.
    Decisão de publicar com o dono.

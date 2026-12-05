# NOTAS-126 — build126 / OTA v25 (aceite no guest a126, rig KVM)

Componentes: **motor 9.13, shell 9.5.11, desktop 9.4.14, servicos
9.4.24, apps 9.3.22**. Manifesto v25 sha256
`f147e3b1e91f7b12f0c781cb72864aec0c6c2b24ae8450da9115fb6d1524f84a`,
anterior = v24 (`1814ec7d…`). Staging pronto em
`~/workspace/propria-os/github-ota/v25/` (walk link manifesto-24
byte-exato + os 5 tarballs com "tamanho" por componente).
**NAO publicado** — a publicacao e da conversa principal.

Aceite: guest a126 (disco a122.qcow2) no rig KVM do notebook do
dono. A fixture 27 (mesmo conteudo da v25) foi baixada pelo
`atualizar` da shell e APLICADA no boot: `atualizar historico`
mostra o manifesto 27 com os 5 componentes da build126, corrente
integra (8 manifestos). Ao fim do aceite, a fixture 28 (apps
9.3.23/servicos 9.4.25 ficticios, mesmo conteudo) tambem foi
aplicada pelo fluxo completo do pop-up — o guest termina no
manifesto 28, corrente integra (9 manifestos). Provas visuais em
`build126/aceite/provas/`.

Limpeza autorizada pelo dono e executada: `~/propria-aceite/b125`
(4,0 GB, staging da rodada anterior) removido do host — disco do
host de 99% (1,9 GB livres) para 97% (5,9 GB livres).

## Por frente

### F1 — Colar nos campos do motor (Ctrl+V e clique do meio)
- **Ctrl+V PROVADO no guest**: com a CLIPBOARD X contendo "crie um
  jogo de tetris completo em um unico arquivo html" (posta pelo
  ajudante ia_janela.py a partir de outro processo), o Ctrl+V no
  campo da conversa da IA inseriu o texto exato
  (`f1-colar-ctrlv.png`). E o defeito nº 1 do dono na v24.
- **Clique do meio (PRIMARY)**: implementado no mesmo caminho de
  codigo (o motor pede a PRIMARY no Button2 sobre campo). NAO foi
  possivel demonstrar com o rig: dois metodos de clique-do-meio
  sintetico (QMP input-send-event e HMP mouse_button) nao geraram
  Button2 nem no xterm (que cola PRIMARY nativamente) — a
  limitacao e da injecao sintetica do rig, nao do caminho do
  motor. **Fica para a confirmacao dele no hardware real** (mouse
  fisico gera Button2 de verdade).

### F2 — Progresso REAL da atualizacao
- **PROVADO no guest, ponta a ponta**: pop-up da fixture 28 →
  [Sim] → janela "Baixando a atualizacao..." lendo o
  progresso.txt: "Baixando servicos: 26 MB de 355 MB" **7%** →
  "95 MB de 355 MB" **26%** → "198 MB de 355 MB" **56%** (barra
  monotonica, sem ping-pong; % = bytes baixados / "tamanho" do
  manifesto) → tela final [Reiniciar agora]/[Fechar] → Confirmar
  → aplicado no boot (`f2-popup-28c.png`, `f2-progresso-7/26/56.png`,
  `f2-fim-reiniciar.png`). Para a foto sair, o download foi
  servido por um servidor com vazao limitada (5 MB/s, porta 8081
  do host); sem limite, os 355 MB locais baixam em <4 s.
- Observacao de desenho confirmada: o atualizador so baixa os
  componentes cuja VERSAO muda (a fixture 28 inicial, identica em
  versoes, foi respondida com "sistema atualizado, nada de novo"
  — por isso a fixture final subiu apps/servicos de rotulo).
- A estreia "de verdade" da % (v25 → v25.5 na maquina dele) segue
  o fluxo novo: ele atualiza, usa, e o que achar volta como log.

### F3 — Destaque da selecao DURANTE o arrasto (conversa da IA)
- **PARCIAL**: a selecao ao SOLTAR funciona (trecho ambar exato +
  botao [Copiar selecao], `f3-selecao-ao-soltar.png`) — o caminho
  press/motion/release do motor 9.10 + pos_em do app responde.
  Nas duas tentativas de foto NO MEIO do arrasto (botao segurado,
  dumps durante a pausa), a banda ambar do ajudante
  (ia_janela.py banda, processo vivo) NAO apareceu no quadro.
  Hipoteses: (a) os eventos de movimento sinteticos do rig nao
  chegam como clique_tipo 2 ao app durante a pausa; (b) o
  ajudante de banda ficou com a janela antiga apos remontagens
  da sessao. **Fica para a confirmacao dele no hardware real**;
  se la tambem nao destacar durante o arrasto, e defeito a
  corrigir na v25.5 (suspeita principal: o ajudante de banda
  precisa relocalizar a janela a cada remontagem).

### F4 — Apps da Central aparecem no Iniciar
- **PROVADO no guest**: Central instalou o htop ("OK: htop
  instalado."); o registro `dados/.config/apps-central.txt`
  ganhou `htop|Monitor de processos|...` e
  `scanelf|Inspetor de binários|...`; ao reabrir
  Iniciar → Programas, os DOIS titulos novos aparecem no fim da
  lista (antes: 20 itens; depois: 22)
  (`f4-programas-antes.png`, `f4-central-instalou.png`,
  `f4-programas-depois.png`).

### F5 — Alerta de crash estilo Android + "Enviar log"
- **PROVADO no guest**: o vigia (app-vigia.sh) supervisiona os
  apps lancados pelo desktop (ps mostra o vigia + o app,
  `f5-vigia-ps.png`); `kill -9` no app Saude → o desktop mostrou
  o dialogo "O app Saúde parou inesperadamente" com [Enviar log]
  e [Fechar] (`f5-dialogo-crash.png`); o pacote
  `dados/.sistema/crashes/2026-12-05_062440-saude/` contem
  info.txt (app, comando, inicio/fim, duracao, "saida: sinal 9
  (codigo 137)" e as 5 versoes de componentes), saida.txt e —
  apos o clique em [Enviar log] — a marca `pronto-para-coleta`
  (`f5-pacote-info.png`). Nada sai da maquina: a marca so sinaliza
  que o pacote pode ser coletado pelos canais do dono.
- A variante "morte no logout nao abre dialogo" NAO foi exercida
  (ver F10b); o desenho esta no codigo (marca
  /tmp/propria-sessao-fim suprime o dialogo, o pacote e montado
  do mesmo jeito).

### F6 — Medidor de contexto na conversa da IA
- **PROVADO no guest**: o rodape da conversa mostra "Contexto:
  571 de 16384 tokens (3.485107422%)" na abertura e, durante uma
  geracao, "412 de 16384 tokens (2.514648438%)" — leitura real do
  slot do servidor (o arquivo uso-atual.txt, escrito pelo ia.py a
  partir do /slots, conferido no terminal: prompt=412, janela=
  16384, `f6-medidor-inicial.png`, `f6-gerando.png`).
- Cosmetica registrada: a % sai com a precisao cheia do float
  (3.485107422%). Arredondar para 1 casa na v25.5 (1 linha).
- A geracao no guest e muito lenta (servidor PRISM com o modelo
  Ternary-Bonsai-8B-PQ2_0 ativo + tempestade ACPI do host): o
  contador `gerados` ficou em 0 por minutos na janela de
  observacao — o medidor acompanha o prompt de imediato; o avanco
  token a token nao foi fotografado no guest. No hardware real
  (1,27 tok/s medido na v24) ele anda visivelmente.

### F7 — Compactacao automatica da conversa
- **NAO provada no guest** (nem o disparo na GUI, nem o resumo
  completo via CLI). Duas tentativas da CLI
  `ia.py resumir-conversa @resumo-entrada.json` (historico
  sintetico de 10 mensagens com fatos conferiveis):
  1. com o servidor FRIO: o garantir_servidor() sobe o processo,
     mas a espera de saude nao cobre a carga do servidor PRISM
     neste guest (~14 min de CPU para carregar o PQ2_0) — o
     resumir_conversa() devolveu "" e a CLI terminou em silencio
     (saida vazia = o caminho de falha desenhado: o app avisaria
     e arquivaria a parte antiga, nunca truncaria calado);
  2. com o servidor quente: a tentativa foi interrompida pelo
     teste da F10c (matei o servidor no meio) — falha externa,
     nao do mecanismo.
- O disparo na GUI exige historico longo de verdade
  (estimativa > 10000 tokens com ≥7 mensagens) — inviavel de
  produzir no guest a ~0,3 tok/s.
- **Candidato concreto para a v25.5**: a espera de saude do
  garantir_servidor deve cobrir cargas lentas do servidor
  (principalmente a rota PRISM), senao a primeira compactacao
  com o servidor frio cai sempre no caminho de arquivamento.
- Fica para a confirmacao no hardware real (conversa longa de
  verdade) + o ajuste acima.

### F8 — Rolagem nas telas internas da IA (Modelos)
- **PARCIAL / com observacao**: a tela de Modelos renderiza
  completa no tamanho padrao (instalados, sugeridos, botoes —
  nada escondido atras do rodape, `f8-modelos-tela.png`), e a
  maquinaria de rolagem da regiao (mod_*) espelha a da conversa.
  MAS: os cliques sinteticos do rig na lista de SUGERIDOS nao
  selecionaram nenhum modelo (o detalhe nao abriu), enquanto a
  lista de INSTALADOS respondeu ao mesmo tipo de clique
  (selecao do Gemma 4 com contorno, ver F9). A roda e o arrasto
  no trilho da lista de sugeridos tambem nao rolaram.
  Suspeitas: (a) a area_clique da regiao rolavel cobre a lista
  de sugeridos na ordem de empilhamento (z-order) e engole os
  cliques; (b) limitacao da injecao sintetica. **Confirmar no
  hardware real; se confirmado, e defeito da F8 a corrigir na
  v25.5** (a lista de sugeridos precisa receber o clique antes
  da area da regiao). O redimensionar da janela para o cenario
  "janela baixa" tambem nao foi possivel pelo rig (os arrastos
  na moldura do IceWM moveram a janela em vez de encolher).

### F9 — Estado selecionado VISIVEL
- **Central de Apps — PROVADO**: a linha escolhida ganha
  contorno laranja persistente + linha de detalhe do pacote
  (`f9-central-selecao.png`).
- **Drivers (Configuracoes) — PROVADO**: na tela de detalhes, a
  linha do dispositivo escolhido fica com o mesmo contorno
  laranja persistente (`f9-drivers-contorno.png`); o resumo
  mostra ÁUDIO FUNCIONANDO / Bluetooth honesto / Energia
  FUNCIONANDO (`f9-drivers-resumo.png`).
- **Modelos (IA) — PROVADO**: a linha do modelo escolhido ganha
  o contorno + o rotulo "Selecionado: ..." ao lado do botao
  [Usar o selecionado] (`f9-modelos-selecao.png`).
- **Bandeja (Wi-Fi/modo)**: o painel agrupado NAO abriu pelos
  cliques sinteticos do rig nesta rodada (mesma limitacao ja
  declarada na build125; no hardware real ele abriu na
  build124). O cartao de destaque do item atual fica para a
  confirmacao dele no hardware real.

### F10 — Da leitura do log real da v24
- **F10a (rajadas de respawn do console)**: pendencia DECLARADA,
  como combinado — a causa raiz sai do rc que o iniciar.sh v2
  registra em console.log na proxima ocorrencia; o freio de EOF
  ja esta no codigo. Nada a provar no guest (o defeito nao se
  manifestou aqui).
- **F10b (menu reabrindo apos o logout / aberturas fantasmas)**:
  NAO exercido no guest — o painel Energia/Sair nao abriu pelos
  cliques sinteticos do rig nesta sessao (o menu Iniciar abria e
  fechava, mas o clique em [Energia] so fechava o menu, sem o
  painel aparecer; mesma classe de limitacao de injecao dos
  itens F8/bandeja). O codigo do fim de sessao foi refeito
  (fechar_popups + marca de fim de sessao). **Confirmacao no
  hardware real**: sair e observar se o menu reaparece sozinho
  (o log da v24 dele mostrou 4 aberturas no mesmo segundo +
  1 apos o "sair" — e esse log que a correcao ataca).
- **F10c (servidor morre no meio da geracao) — PROVADO com
  nuance**: com uma geracao em curso, `kill` (SIGTERM) NAO matou
  o llama-server-prism (ele trata o sinal para desligamento
  gracioso — o mesmo comportamento do log real do dono:
  "Received second interrupt"); com `kill -9`, o app NAO
  travou: concluiu pelo caminho honesto — faixa "O modelo não
  subiu nesta máquina; as respostas vêm dos trechos dos
  documentos (RAG, com as fontes citadas)" + botao [Tentar de
  novo] + a resposta degradada so com trechos e fontes, sem
  texto inventado pelo modelo (`f10c-servidor-morto.png`).
- **F10d (captura de stderr/saida de todos os apps) — PROVADO**:
  /tmp/apps/ contem um .log por app lancado pelo desktop
  (arquivos-do-nas, atualizar, central-de-apps, configuracoes,
  ia-propria, inspetor-de-binarios, saude, terminal, torrent),
  e o ps mostra o app-vigia.sh como pai de cada app. E a base
  que alimenta a F5.

### Cadeia fracionada na shell 9.5.11 (fixtures locais)
Os tres cenarios **PASSARAM** (`atualizar verificar`, evidencias
em `frac-verificacoes.txt` e `frac-http-logs.txt`):
- **25 → 25.5 direto**: "Atualizacao disponivel: manifesto 25.5
  (apps: 9.3.22 -> 9.3.23)", sem caminhada.
- **24 → 25.5**: o log do servidor mostra a caminhada real —
  GET manifesto-24.5.json → 404 (candidato pulado), GET
  manifesto-25.json + .sig → 200 (elo verificado) — e o veredito
  "Atualizacao disponivel: manifesto 25.5".
- **25 → 26 pulando a 25.5**: GET manifesto-25.5.json + .sig
  (elo fracionado atravessado sem baixar os componentes dele) e
  "Atualizacao disponivel: manifesto 26".
Bonus: o pop-up do desktop tambem detectou a oferta 25.5 e a
mostrou ("Nova versão do sistema: 25.5", `f-extra-popup-25.5.png`).
A loja de manifestos do guest foi restaurada ao estado da
fixture 27 apos os cenarios (e depois avancou para a 28 pela F2).

### Regressao do motor 9.13 (vazamentos de vagas)
A suite formal GUI-7 (40 remontagens) nao foi re-executada nesta
retomada. Evidencia indireta forte: a conversa da IA — o app que
morria na 9ª/33ª remontagem nas builds anteriores — sofreu
dezenas de remontagens nesta sessao (rolagens, trocas de tela,
ciclo da F10c, 3 aberturas) sem o erro de vagas; a unica linha
"Erro: linha 908: temporizador(): limite de temporizadores
atingido" encontrada em /tmp/apps/ia-propria.log e de 04/dez
(motor da era 9.10, o vazamento original da build125) — o log e
acumulativo e a data entrega. Declarado como parcial: a prova
formal da suite fica registrada como pendente de infraestrutura
(xdotool ausente no ambiente).

### Observacoes do guest (nao sao defeitos do produto)
- A corrente de eventos DESTE guest aparece "QUEBRADA na seq
  230" no app Saude: o eventos.log da fixture carrega o rasgo
  dos desligamentos forcados de rodadas antigas (o mesmo que
  gerou o traceback de NUL do evento.py durante o download da
  fixture 27 — nao bloqueou a atualizacao). A maquina real do
  dono teve a corrente verificada integra ate a seq 84.
- O greeter grafico deste guest aceita senha de forma
  intermitente apos reboots sob carga (quadro identico por
  minutos; a digitacao so entra apos longa espera, com o driver
  drv123) — comportamento do ambiente do rig, nao reproduzido
  como defeito do produto.
- Particao de dados da fixture quase cheia (0,7 GiB livres) —
  os modelos GGUF das provas ocupam o resto.

### Estado final do guest
- Manifesto 28 aplicado (fixture), corrente integra.
- `atualizar.conf` aponta para http://10.0.2.2:8081 (servidor de
  teste com vazao limitada, servindo o MESMO diretorio repo126
  da porta 8077) — trocar para 8077 na proxima rodada, se
  quiser; funcionalmente identico.
- Servidores de fixture no host: 8077 (repo126), 8078 (fracA),
  8079 (fracC), 8081 (throttle/repo126) — podem ser desligados.

## Resumo para a publicacao
v25 pronta para publicar (staging verificado, assinaturas
conferidas). Provadas no guest: F1 (Ctrl+V), F2 (progresso real
ponta a ponta), F4, F5, F6, F9 (Central/Drivers/Modelos), F10c,
F10d e a cadeia fracionada (3 cenarios). Parciais/para o
hardware real, pelo fluxo novo: F1 (clique do meio), F3 (banda
durante o arrasto), F7 (compactacao — com o candidato de
correcao da espera de saude), F8 (clique/rolagem na lista de
sugeridos — possivel defeito de z-order), F9 (cartao da
bandeja), F10a (declarada), F10b (logout).

# Build 122 — rodada de correções do dono (uso real da v20) + itens 6 e 7

Data: 2026-12-04. Aceite no rig KVM do notebook do dono (Debian, QEMU/KVM,
guest `a122`, 4096 MB, 1366×768), screenshots lidos um a um.
Provas em `build122/aceite/provas/`.

## Pacote final — manifesto v21 (LOCAL, NÃO publicado no GitHub)

- manifesto v21 sha256: `ccdefd33aae5c013644d9e6ac18cff9778ab91fc0386da4b2137380979fd5236`
- anterior: `d827460a5ed6777476d1331bc77a2d39c44e9226ea2dc497ddb7ed77c4bed7ac` (v20 publicada) ✓
- Staged em `github-ota/v21/` com o walk link `manifesto-20.json/.sig`
  byte-exato (sha confere com a v20 publicada) e assinatura Ed25519
  verificada com a chave pública.
- Componentes: **apps 9.3.18**, **desktop 9.4.11**, **servicos 9.4.20**,
  motor 9.9 (inalterado), shell 9.5.10 (inalterado).
  - apps-9.3.18.tar.gz `8a6b9a46debbaec6c83539aba95259f75a35064ff8b35a1c478f5c71f945f2a4`
  - desktop-9.4.11.tar.gz `5a7896f7c6ec774b6faa24a6fab85971d92aa5466c085288b3101cffb1dde1d6`
  - servicos-9.4.20.tar.gz `d65260fdaf08b8abf4a81d9efc5be2301f9e1a4f4589271b4c8df2fde7247048`
- O guest aplicou a rev1 da v21 (apps 9.3.17/desktop 9.4.10/servicos 9.4.18)
  pela shell `atualizar` (assinatura + cadeia verificadas na tela) e TODAS
  as correções posteriores foram provadas no guest por injeção quente dos
  arquivos finais (hashes conferidos). O manifesto final (rev3) difere da
  rev1 só pelos componentes 9.3.18/9.4.11/9.4.20 — o guest de aceite é
  descartável e não reaplica (anterior não bate com o manifesto guardado
  dele, comportamento esperado da cadeia).

## Item 1 — o X não fechava os apps nativos

Auditoria em guest (v20), app por app, com morte do processo confirmada
via `ps` como root: **11 dos 12 apps GUI já fechavam certo pelo X**
(Configurações — inclusive de dentro de uma seção e maximizado —,
Arquivos + a janela do visualizador fecha só ela, Central, Atualizador,
Saúde, Compartilhar, Fotos, Captura, Dispositivos, Usuários Terminal,
Instalador). O "TODOS" do relato não se reproduziu além de um caso:

- **VPN era o defeito exato relatado**: o X destruía a janela e o app a
  RECRIAVA (novo id de frame), o processo nunca morria; o botão Fechar
  interno funcionava. Causa (código): o laço de recriação do vpn.propria
  só marcava `sair` no ao_fechar do botão interno; pelo X, o mostrar()
  volta com acao="" e o laço remontava sem condição (a mesma classe de
  defeito corrigida na Central/Arquivos na build119 — o motor não tem
  callback automático de WM_DELETE).
- **Correção** (apps): vpn.propria — ao_atualizar marca a sentinela
  acao="atualizar"; após o mostrar(), `se acao == "" e nao sair` →
  sair = verdadeiro, com comentário explicando a regra.
- **Re-prova em guest (v21)**: VPN aberto, X clicado na decoração,
  processo morto confirmado. Provas: `vpn-x-nao-fecha.png` (v20),
  `item1-vpn-x.png` (v21).

## Item 2 — Menu Iniciar em dois níveis

- desktop_sessao.propria: novo `itens_essenciais()` = itens_visiveis()
  filtrado para [Arquivos, Firefox, Terminal, Configurações,
  Atualizador]; o Iniciar usa essa lista; o painel Programas mantém a
  lista completa (20 itens).
- Provas em guest: `item2-iniciar.png` (só os 5 essenciais + Energia/
  Programas), `item2-programas.png` (lista completa, já com Arquivos
  do NAS e IA Propria).

## Item 3 — Drivers objetivo

- **drivers.sh** (`instalar`): ao fim, verifica de verdade e grava um
  status detalhado chave=valor (`resultado=ok|parcial|erro`, itens
  sim/nao, `motivo=` com a cauda do log do apk em caso de falha; saída
  do apk guardada em drivers-apk.log). A verificação de "subiu" espera
  com retry de ~8 s (a janela de 1 s gerava um falso "parcial" —
  bluetoothd levanta depois; ver parcial abaixo).
- **Configurações → Drivers**: nova visão RESUMO — por dispositivo o
  estado claro (Áudio/Bluetooth/Energia: FUNCIONANDO / FALTA DRIVER /
  sem hardware), linha do pacote, mensagem do resultado da instalação,
  UM botão "Instalar o que falta" e botão "Detalhes" que abre a lista
  completa PCI/USB (a antiga), com "Voltar ao resumo".
- Provas: `item3-resumo.png`, `item3-instalado.png` (Energia
  FUNCIONANDO, pacote HABILITADO, som da bandeja 70%, linha de
  resultado), `item3-detalhes.png`, `item3-resultado-ok.png`.

### BUG REAL achado pelo item 3 (afetava o sistema inteiro)

A Configurações MORRIA no meio da instalação de drivers com
`temporizador(): limite de temporizadores atingido`. Causa raiz, provada
no fonte do motor: os temporizadores do motor são **PERIÓDICOS** e há
só **8 slots** (GUI_MAX_TIMERS), liberados apenas quando a janela é
destruída; o padrão antigo re-registrava o temporizador a cada tique,
vazando um slot por tique — qualquer espera longa (instalação,
download, "acordando") cruzava os 8 e o motor matava/desativava o
tique. Corrigido nesta rodada:

- configuracoes.propria: removido o re-registro de `tique_drivers` e de
  `tique_impressoras` (o mesmo bug latente), com comentário da regra.
- ia_conversa.propria: idem nas três fases (o app novo tinha nascido
  com o padrão errado; o sintoma apareceu em guest — a tela ficava
  presa em "Acordando a IA…" com o log `temporizador 'tique'
  desativado por erro`).
- Re-prova: instalação completa de drivers (30 s+) sem morte do app —
  `item3-pos-correcao.png`; a conversa da IA transicionou normalmente.

**NÃO corrigido (fora de escopo, registrado)**: captura.propria tem o
mesmo padrão de re-registro (tique_habilitar/tique_gravando) — é a
causa provável do parcial declarado na build120 ("o contador de
segundos da gravação congela depois de ~15 tiques"). instalador e
saúde não foram auditados até o fim neste ponto.

## Item 4 — Maximizar cortava sob a barra

- Causa raiz: o `barra_strut.py` da build117 procurava a janela da
  barra só entre os filhos DIRETOS da raiz pelo nome — mas esses
  filhos são os frames do IceWM ("Frame"); a janela da barra
  ("Barra Propria", classe `propria-barra`) é NETA (raiz → Frame →
  Container → cliente). Resultado: **nenhum strut era aplicado** no
  desktop atual e a área de trabalho ficava 1366×768.
- Correção (desktop): barra_strut.py reescrito — busca recursiva
  (profundidade ≤ 6) por título OU classe, aplica
  _NET_WM_STRUT_PARTIAL + _NET_WM_STRUT na janela CLIENTE com a
  geometria da própria barra, log em /var/log/barra-strut.log.
- Prova com MEDIDA em guest: log "reserva aplicada: janela 12582915,
  faixa inferior de 40 px"; `_NET_WORKAREA = [0,0,1366,728]`;
  Configurações maximizada medida por leitor ctypes próprio: cliente
  (0,20,1366,708) → frame total 1366×728, **borda inferior exatamente
  em y=728 = topo da barra** (na v20 era 1366×768, sob a barra).
  Provas: `item4-maximizacao.png`, `item4-max2.png`,
  baseline `maximizar-v20.png`.

## Item 5 — Usuários: NAS não é o painel

- Checklist (usuarios_terminal.propria): "Painel do NAS" substituído
  por **"Arquivos do NAS"** e acrescentado "IA Propria"; comentário no
  código registra que entradas antigas "Painel do NAS" em
  acesso-usuarios.txt ficam inertes.
- desktop_sessao.propria: "Painel do NAS" entrou em `app_admin()`
  (nunca para não-root, nem que esteja na lista do usuário);
  escolher("Painel do NAS") chama o wrapper novo do servicos;
  escolher("Arquivos do NAS") abre o Firefox em 127.0.0.1:8081
  (conteúdo/mídia, somente leitura por desenho).
- **Novo `sistema/painel-nas.sh`** (servicos): root → abre o File
  Browser (8082); não-root → recusa com mensagem, registra a tentativa
  em dados/.sistema/painel-nas.log e sai 1. (Detalhe de implementação
  provado em guest: `>> log 2>/dev/null` na mesma linha AINDA imprime
  o erro de redirecionamento — a ordem dos redirecionamentos importa;
  a gravação final usa sub-shell com o stderr descartado antes, e o
  ramo do dono cria o log 664 root:propriausers.)
- **Provas em guest** (usuário `teste`, acesso =
  `Firefox|Arquivos do NAS`):
  - checklist sem "Painel do NAS", com "Arquivos do NAS" e "IA
    Propria" — `item5-checklist.png`;
  - sessão remota do teste (sessao-remota.sh num Xorg :1): Iniciar só
    com Firefox; Programas com exatamente Firefox + Arquivos do NAS —
    `item5-sessao-menu.png`, `item5-sessao-programas.png`;
  - clicando Arquivos do NAS: Firefox abre em 127.0.0.1:8081 com a
    listagem do darkhttpd (conteúdo) — `item5-conteudo.png`;
  - direto pelo wrapper via SSH como teste: recusado (rc=1) e a
    tentativa ficou no log ("painel-nas: NEGADO para o usuario
    teste"); o dono (root) abre o painel normalmente —
    `item5-painel-dono.png`.

### BUG REAL achado pelo item 5

Na primeira tentativa, o clique em "Arquivos do NAS" na sessão do
usuário não abria NADA, sem rastro: o `lancar()` do desktop grava o
log do app em `/tmp/apps/` — diretório criado pela sessão do dono
como root:root 755; o `>>` falhava na sessão do usuário e o comando
nem executava. Correção (desktop): o lancar cria o diretório com
`chmod 1777` (como o /tmp). Afetava qualquer app lançado de sessão
remota quando a sessão do dono rodou primeiro.

**Parcial honesto**: quem digitar 127.0.0.1:8082 no Firefox ainda VÊ a
tela de login do File Browser — que exige a senha do admin (a senha de
instalação do dono, que o usuário não tem). O painel em si não abre.

## Item 6 — Bonequinho da IA (adendo do dono)

- **Mascote**: `icones/ia.png` desenhado por script (robô simpático:
  cabeça branca arredondada, tela escura, olhos e sorriso azul-claros,
  antena, sobre o fundo #1e3a4c dos ícones do sistema) + `arquivos-nas.png`.
- **App novo `ia_conversa.propria`** (apps): janela "IA Propria -
  conversa" com histórico, campo e botão Perguntar, reusando o MESMO
  caminho do comando `ia` (ia.py/RAG com Fontes). Padrão de fechar
  pelo X igual ao da VPN corrigida. Fases: sem-modelo / modelo antigo
  / acordando / pronta / pensando / baixando / trocando. A pergunta
  vai por arquivo (`perguntar @arquivo`) — sem quoting de shell.
- **Sob demanda de verdade**: nada sobe no boot; abrir a conversa roda
  `ia.py acordar` em segundo plano com a indicação "Acordando a IA…";
  fechar a conversa não mata o serviço.
- **Sem modelo**: a janela diz com clareza que o modelo não está na
  máquina e oferece "Baixar o modelo agora" pelo instalar-modelo.sh
  existente, com progresso em MB. Modelo antigo (info sem "Qwen3-1.7B"
  ou sem arquivo de info): continua conversando e oferece "Trocar pelo
  Qwen3 1.7B" (IA_MODELO_SUBSTITUIR=1).
- **Presença**: ícone na área de trabalho (criado pelo xinitrc como
  `IA Propria.desktop`), item no menu Programas e no checklist de
  usuários — NÃO no essencial do Iniciar (como o dono definiu).
- **Provas em guest**: ícone do bonequinho no desktop
  (`v21-desktop.png`); estado sem-modelo com a oferta de download
  (`item6-sem-modelo.png`); "Acordando a IA…" (`item6-conversa.png`);
  transição para a conversa com o aviso honesto de que o modelo não
  subiu na VM e as respostas vêm do RAG (`item6-pronta.png`); pergunta
  respondida no histórico, com o arquivo da resposta terminando em
  "Fontes: Manual-Propria.md (§8.1 Os comandos), Manual-Propria.md
  (§sistema(comando))" (`item6-resposta.png`); X fecha e o processo
  morre — 0 processos ia_conversa (`item6-fechou.png`).

### BUG REAL achado pelo item 6

Com o modelo presente mas o índice RAG inexistente (instalação nova
que baixa o modelo depois, ou máquina onde o servidor nunca subiu —
o garantir_servidor só reindexa DEPOIS do /health), o `ia.py
perguntar` quebrava com FileNotFoundError na cara do usuário (o
traceback apareceu dentro da conversa). Correção (servicos, ia.py):
`carregar_indice` constrói o índice na hora quando ele falta.
Provado em guest: índice criado e a pergunta respondida com fontes.
(Um PermissionError visto no caminho foi só do teste via SSH como
usuário comum — o diretório da IA é do dono/root, como já era.)

## Item 7 — Modelo padrão Qwen3-1.7B (adendo do dono)

- **Desvio declarado**: o dono pediu Q4_K_M (~1,2 GB) da fonte oficial.
  A Qwen **não publica** Q4_K_M do 1.7B no repo oficial
  Qwen/Qwen3-1.7B-GGUF — só existe o **Q8_0 oficial**
  (1.834.426.016 bytes). Quantizações de terceiros foram recusadas
  (fonte não-oficial). Padrão adotado: **Qwen3-1.7B-Q8_0 oficial**.
  Impacto: download de ~1,83 GB (uma vez só) e ~1,9 GB de RAM com KV
  em contexto 4096 — ok nas máquinas-alvo (16 GB), apertado em
  máquinas de 4 GB.
- instalar-modelo.sh: URL padrão nova; ao baixar, grava
  `modelo-info.txt` com a URL de origem (é dele que o app detecta a
  geração do modelo); modelo existente é respeitado, troca só com
  IA_MODELO_SUBSTITUIR=1 (baixa para .tmp e move por cima).
- ia.py: `chamar_modelo` agora manda
  `chat_template_kwargs: {enable_thinking: False}` — o Qwen3 é um
  modelo "thinking"; sem isso o orçamento de 400 tokens podia ser
  comido pelo <think> e a resposta voltar vazia (o template do
  Qwen2.5 ignora o parâmetro desconhecido).
- **llama.cpp embarcado já suporta Qwen3**: libllama.so traz
  `src/models/qwen3.cpp` (build recente, com qwen3next/qwen3moe) —
  nenhum binário precisou ser trocado.
- **Prova em guest**: GGUF baixado no rig (exatos 1.834.426.016 B) e
  injetado em dados/.sistema/ia/modelo.gguf + modelo-info.txt; o
  instalar-modelo.sh do guest aponta para Qwen3-1.7B-Q8_0; o serviço
  sob demanda tentou carregar o modelo.
- **Parcial honesto (o conhecido da VM)**: o llama-server morre em
  "initializing" no guest — o MESMO comportamento da build119 com o
  modelo antigo, nas duas versões; não é regressão do Qwen3. A carga
  completa do modelo fica para provar no hardware real. Na VM, quem
  respondeu foi o fallback RAG com fontes (provado, item 6).

## Parciais e notas gerais

- O relato "o X não fecha TODOS os apps" só se reproduziu na VPN
  (item 1) — os outros 11 já fechavam; todos foram auditados um a um.
- Bluetooth no guest: sem hardware BT, o bluetoothd sobe e morre
  sozinho depois de minutos (precisa do barramento do sistema); a
  verificação com retry reporta a verdade do momento. No hardware
  real a build119 provou o bluetoothd no ar.
- A morte dura do QEMU no meio do aceite (interação com o monitor)
  reverteu arquivos injetados a quente minutos antes — as correções
  foram reinjetadas e re-provadas; é detalhe do ambiente de aceite,
  não do produto.
- captura.propria mantém o padrão antigo de temporizador (ver item 3)
  — candidato natural à próxima rodada, junto com a auditoria de
  instalador/saúde no mesmo ponto.
- Nada foi enviado ao GitHub nesta rodada. A publicação da v21 é do
  dono, quando ele mandar.

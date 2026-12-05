# Build 125 — NOTAS (rodada da tela da conversa da IA)

Data: 2026-12-05 (JST). Aceite no rig KVM do notebook do dono
(`master`, guest `a122`, 1280×800 — o modo real do guest),
screenshots lidos um a um. Empacotamento: OTA **v24** encadeada
na v23 publicada (anterior =
`1eb03db43417204aab33ab408b4d74a5814e3ced5926445db2a562aecf727f09`),
staging em `github-ota/v24/` com walk link `manifesto-23`
byte-exato. **NÃO publicado** — quem publica é o dono, no toque.

Componentes da v24: motor **9.12**, apps **9.3.21**,
servicos **9.4.23**, desktop **9.4.13**, shell 9.5.10 (herdado).

## Regra permanente registrada (ordem do dono, 2026-12-05)

De agora em diante, **todo o trabalho pesado roda no notebook
dele** (host `master`, rig KVM): compilações, builds e aceite.
Esta VM fica com coordenação, registros e a publicação OTA (a
chave de assinatura nunca sai daqui). Aplicada já nesta rodada:
a compilação do fork Prism foi movida para o notebook (ver
Frente 4) e todo o aceite rodou no rig, como sempre.

---

## FRENTE 1 — Tela da conversa (apps 9.3.21)

Problemas da foto do dono (conversa maximizada, resposta longa
de código): corte por baixo do campo/botões, sem rolagem de
verdade, botões sobre o texto, copiar desmaximizando, e o
pedido central — selecionar trecho com o mouse.

O que foi feito:

- **Layout por faixas fixas**: cabeçalho, área de mensagens
  limitada ao espaço que sobra, e rodapé fixo (status, campo de
  texto e a fileira Fechar / Nova conversa / Modelos / Copiar
  conversa / Copiar resposta) — os botões moram no rodapé, nunca
  sobre a conversa, em qualquer tamanho de janela.
- **Rolagem de verdade**: a conversa virou uma lista de linhas
  medidas (`medir_texto` do motor, ver "Motor 9.11" abaixo) com
  viewport próprio: roda do mouse, arrasto na barra de rolagem
  (trilho + cursor desenhados) e chip "▼ fim" para voltar ao fim.
  O botão-remendo "▲ Mais antigas" saiu.
- **Seleção com o mouse (nível de CARACTERE)**: arrastar com o
  botão esquerdo sobre o texto marca o trecho com destaque
  (fundo âmbar), com faixa elástica seguindo o mouse via
  ajudante (`ia_janela.py banda`); botão **"Copiar seleção"**
  copia só o trecho (clipboard real via `ia_janela.py`, com
  fallback em `dados/IA-selecao.txt`). A meta de caractere foi
  alcançada — não foi preciso cair para o piso de linhas.
- **Copiar sem desmaximizar**: "Copiar resposta"/"Copiar
  conversa" não remontam mais a janela nem chamam
  raise/activate; o aviso vai por `mudar_texto` num rótulo
  permanente, e o estado maximizado é preservado/restaurado
  pelo ajudante (`tamanho` expõe o 5º campo = maximizado).

### ⭐ Achado da rodada — o bug dos temporizadores (motor 9.11)

Durante o aceite, o app MORRIA quando uma resposta chegava:
`Erro: linha 1591: temporizador(): limite de temporizadores
atingido`. Causa-raiz no motor: um temporizador se liga à
janela aberta mais recente e é CANCELADO quando ela fecha
(regra da 9.6), mas **o slot nunca era liberado** — o contador
só crescia até o teto de 8. Como a conversa remonta a janela a
cada resposta, registrar os timers por montagem esgotava os
slots; e registrar uma vez só deixava o app sem timers vivos
após a primeira remontagem (provado no guest: a janela
maximizada parava de seguir o layout).

Correção na **motor 9.11**: `temporizador()` reutiliza o
primeiro slot inativo (cancelado) antes de consumir um novo; o
erro só ocorre com 8 timers VIVOS. Teste de regressão novo
`testes/gui-v9/remontar_gui.propria`: **passa na 9.11 e falha
na 9.10 com o erro exato do limite**. Suítes na 9.11:
linguagem 12/12, ponte 4/4 (glibc E musl), compilado 12/12,
GUI 1–6. É o mesmo vazamento já anotado para o
`captura.propria` — agora corrigido na raiz, no motor.

### ⭐ Segundo vazamento da mesma classe — janelas (motor 9.12)

Com os timers corrigidos, o app passou a morrer MAIS TARDE,
na 33ª remontagem: `Erro: linha 1492: janela(): limite de
janelas atingido`. Era o mesmo defeito um nível acima: as 32
vagas de janela também nunca eram liberadas ao fechar. A
**motor 9.12** aplica a mesma correção a `janela()`: reutiliza
a vaga da primeira janela fechada; o erro só ocorre com 32
janelas VIVAS. O teste de regressão subiu para **40 voltas**:
na 9.11 morre na 33ª montagem com o erro de janelas; na 9.12
**PASSOU** (marcador `voltas=40 fim=ok`). Suítes na 9.12
(binário musl, no chroot Alpine): linguagem **12/12**, ponte
**4/4**, compilado **12/12**, GUI-7 **40/40**. (GUI 1–6 não
foram re-executadas nesta rodada: o `xdotool` não está
instalado neste ambiente; elas exercitam janelas únicas —
caminho idêntico — e a mudança só toca o reaproveitamento de
vagas, coberto pela GUI-7.) Binário musl da 9.12:
sha256 `7fef9eb420d05975a06525fcb04e00f9bbac9db47c99743bf20487cb3bf41cf2`.
É a 9.12 que a v24 distribui.

Provas no guest (screenshots lidos, conversa maximizada em
1280×800):

- **Layout**: cabeçalho, mensagens e rodapé fixo nas fotos
  `b125-agora`, `b125-f1-copiar` — nenhum botão sobre o texto
  em nenhum tamanho observado.
- **Barra de rolagem**: visível e proporcional com a conversa
  transbordando (foto `b125-longa2`, com um balão-pergunta de
  1.830 caracteres usado como tela de prova).
- **Roda do mouse**: rola para cima/baixo (`b125-f1-wheel4`).
  (Registro de bastidor: as primeiras tentativas falharam por
  erro MEU na sintaxe do driver de automação — a ordem dos
  argumentos do `wheel` — não do app; corrigida a chamada, a
  roda respondeu na hora.)
- **Arrasto na barra**: arrastar o polegar para cima levou ao
  início da conversa (`b125-f1-drag`); o chip **"▼ fim"**
  apareceu fora do fim e o clique nele voltou ao fim
  (`b125-f1-fim`).
- **Seleção por caractere**: arrastar sobre um balão destacou
  o trecho exato em âmbar, do caractere inicial ao final
  (`b125-f1-sel1`); o botão **"Copiar seleção"** apareceu e o
  aviso confirmou: "Trecho copiado - e salvo em
  IA-selecao.txt nos seus arquivos." O arquivo contém
  EXATAMENTE o trecho destacado ("a nas arvores da margem o
  rio corre para o mar e o vento sopra nas arvores da" —
  começando no "a" de "sopra", onde o arrasto começou)
  (`b125-cola2`).
- **Copiar sem desmaximizar**: "Copiar resposta" com a janela
  maximizada → aviso "Resposta copiada - e salva em
  IA-resposta.txt" e a janela **continuou maximizada**
  (`b125-f1-copiar`). O defeito da foto do dono morreu.
- Limitação honesta: a COLAGEM da área de transferência X não
  pôde ser demonstrada neste ambiente — o xterm lê a seleção
  PRIMARY (não o CLIPBOARD que o ajudante define) e o campo
  de texto do motor não implementa colar. O caminho garantido
  e provado é o arquivo (`IA-selecao.txt`/`IA-resposta.txt`),
  que é o desenho da build124 (clipboard via ajudante +
  fallback em arquivo); o conteúdo copiado confere caractere
  a caractere com o destaque na tela.

---

## FRENTE 2 — KV cache e contexto (servicos 9.4.23, ia.py)

- O llama-server agora sobe com **`-c 16384`** e
  **`--cache-type-k q8_0 --cache-type-v q8_0`** (o KV de 16k
  cai de ~2,3 GB fp16 para ~1,15 GB). O embarcado aceitou as
  flags de primeira: o guest registrou em
  `servidor-config.txt` **"janela 16384, cache q8_0"** e o log
  do servidor mostra `n_ctx_slot = 16384, kv_unified`. A
  alternativa 8192 fp16 ficou só como fallback automático se o
  processo morrer na subida — não foi necessária.
- `max_tokens`: **400 → 4000** nas perguntas livres (timeout
  1500 s) e **1200** nas de documento (600 s), cuja brevidade
  agora vem da INSTRUÇÃO do prompt, não do corte seco.
- RAG: orçamento subiu para **top-3 trechos × 2400 caracteres**
  (era ~450 tokens calibrados p/ o 1.7B), cabendo folgado na
  janela de 16k.
- **Velocidade medida no guest (a verdade do hardware)**: a
  geração ficou em **0,31–0,37 tokens/s** — e o gargalo NÃO é
  a configuração nova: o mesmo número aparece com `-c 4096`
  fp16. A causa é ambiental: o host (notebook) está com uma
  tempestade de interrupções ACPI desde o boot (`[irq/9-acpi]`
  ~50% de CPU + kworkers kacpid ~70%), roubando os núcleos das
  vCPUs (prefill 5–23 tok/s, eval ~2700–3200 ms/token). Na
  máquina real do dono, sem o rig no meio, o número será outro;
  no rig, cada resposta leva minutos — registrado sem maquiagem.
- Sem jargão novo na tela; acordar sob demanda e estados das
  builds 123/124 intactos.

Observação honesta (gate do RAG, herdado da build123, sem
mudança nesta rodada): o corte de relevância captura
perguntas gerais por palavras genéricas. Medido com o índice
real dos manuais: "liste e descreva 30 animais da savana…"
casou com nota 0,173 pelos termos `list` (de "liste") e `30`
(o número!); "fale tudo sobre os pinguins imperadores…" casou
com 0,173 por `tudo` e `vivem` — e as duas receberam "Não sei
responder… com base no contexto fornecido" em vez de resposta
livre. O mesmo aconteceu com a história do pescador e com a
do robô Bipo. Perguntas curtas e específicas ("como calcular
a hipotenusa", "qual a capital da Franca") passam livres.
Por isso a prova do teto de 4000 tokens foi feita chamando o
`ia.py` com um índice de documentos vazio e isolado (a
pergunta da savana, caminho livre garantido), sem tocar no
gate. **Resultado, do log do próprio servidor**
(`llama-server.log`, tarefa 107): a geração passou de 400
tokens e seguia — `n_gen = 484` e contando (0,31–0,33 t/s)
quando o CLIENTE http atingiu o seu timeout de 1500 s e
desligou; o servidor registrou `stop processing: n_tokens =
566, truncated = 0`. Com o teto antigo, a geração teria
parado exatamente em 400. O limite prático neste rig é o
timeout do cliente (1500 s a 0,32 t/s ≈ 480 tokens); na
máquina real, sem a tempestade ACPI e sem VM, a mesma
resposta leva uma fração do tempo e o teto de 4000 é quem
manda. O gate fica como candidato explícito para uma rodada
futura de recalibração — mexer nele sem o dono pedir seria
trocar o comportamento aceito da build123 por conta
própria.

---

## FRENTE 3 — Memória da conversa (apps + ia.py)

- O app mantém o **histórico da sessão** e o envia a cada
  pergunta (mensagens alternadas usuário/IA, via arquivo
  `historico-conversa.json` que o ia.py lê e APAGA — consumo
  único). Orçamento: `_aparar_historico()` corta em 24000
  caracteres no total e 8000 por mensagem — folgado na janela
  de 16k da Frente 2. O histórico carrega as RESPOSTAS
  anteriores; os trechos de documento NÃO são reinjetados a
  cada turno (o RAG continua por-pergunta).
- **Respostas prontas só com histórico vazio**: saudação e
  conversa fiada da build123 não disparam mais no meio da
  conversa — "sim", "quero", "e depois?" vão ao modelo COM o
  histórico.
- Fechar/reabrir o app zera o histórico; botão **"Nova
  conversa"** na própria tela faz o mesmo sem fechar.
- Cosmético: os `**` do markdown são removidos **só na
  exibição** (`limpar_md()`), sem mudar o conteúdo copiado.

Provas no guest (roteiro de vários turnos, screenshots lidos):

- (a) "como calcular a hipotenusa" → explicação com fórmula e
  exemplo 3-4-5 → **"sim" → a IA CONTINUOU o assunto** ("Sim!
  Se quiser, posso ajudar com mais exercícios."), sem saudar de
  novo. (Esse turno também expôs um vazamento do bloco
  `<think>` do Qwen3 na tela — corrigido no ia.py com
  `_sem_pensamento()`: a resposta exibida é o texto depois do
  último `</think>`; testado em 5 casos fora do guest. Os
  turnos seguintes vieram limpos.)
- (b) "meu numero da sorte e 42" → distração "qual a capital
  da Franca" → "Paris." → "qual e o meu numero da sorte" →
  **"O número da sorte é 42."** ✓
- (c) No meio da conversa, "como faco para atualizar o
  sistema" respondeu **com fonte**:
  "Use o comando `atualizar`… Fontes: Manual-Propria.md
  (§8.3 Como o `atualizar` funciona), (§8.1 Os comandos)" ✓

---

## FRENTE 4 — Modelos novos na lista (apps, tela Modelos)

Regra da casa mantida: **só repositório oficial do dono do
modelo**, URL completa visível, tamanho exato verificado, nota
de custo/qualidade. Teste de carga sempre no llama.cpp
EMBARCADO do guest, salvo a rota do fork (abaixo).

| Modelo | Arquivo oficial | Bytes exatos | Veredito |
|---|---|---|---|
| Gemma 3 4B IT (Google) | `gemma-3-4b-it-q4_0.gguf` (repo QAT oficial) | 3.155.051.328 | **Na lista como LICENÇA**: os dois repos oficiais são gated (401 p/ download anônimo) — a tela mostra o link e a explicação; o arquivo chega pelo Procurar. Arquitetura gemma3 presente no embarcado. |
| Gemma 4 E4B IT (Google) | `gemma-4-E4B_q4_0-it.gguf` | 5.154.941.280 | **CARREGA E RESPONDE no embarcado** → entra na lista. A arquitetura gemma4 JÁ é suportada pelo llama.cpp embarcado (as strings da lib indicavam e a prova confirmou): `model loaded / listening`, "qual a capital da Franca" → "A capital da França é Paris." (com um glifo estranho no fim da resposta, artefato de token do modelo). Coube até no guest de 4 GB (mmap, contexto curto de teste). Não precisou de upgrade do llama.cpp. |
| Llama 3.2 3B Instruct (Meta) | `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 2.019.377.696 | **Na lista como LICENÇA**: repo oficial gated (401); tamanho conferido por dois espelhos byte-idênticos, pois o repo oficial esconde os metadados. |
| Phi-4-mini-instruct (Microsoft) | — | — | **FORA**: a Microsoft NÃO publica GGUF oficial (só safetensors/ONNX). GGUF de terceiros é recusado pela regra da casa. |
| Bonsai-8B Q1_0 (Prism) | `Bonsai-8B-Q1_0.gguf` | 1.158.654.496 | **CARREGA E RESPONDE no embarcado** → entra na lista. Qualidade honestamente fraca (1-bit): errou "qual a capital da França" ("A Franca não tem capital…"), acertou "2 + 2 = 4". Nota na lista avisa. |
| Ternary-Bonsai-8B (Prism) | `Ternary-Bonsai-8B-Q2_0.gguf` / **`Ternary-Bonsai-8B-PQ2_0.gguf`** | 2.182.184.672 (os dois) | O Q2_0 legado **NÃO carrega no embarcado** (erro exato abaixo) nem é o formato que o fork lê. O **PQ2_0** oficial, pelo fork, **CARREGA E RESPONDE** ("A capital da França é Paris.") → **entra na lista pelo arquivo PQ2_0**, com nota do motor Prism. |
| Ternary-Bonsai-2-4B Q2_0 (Prism) | `Ternary-Bonsai-2-4B-Q2_0.gguf` | 1.212.103.520 | **CARREGA E RESPONDE no embarcado** → entra na lista. "qual a capital da Franca" → **"Paris!"** ✓ (o tipo Q2_0 em si é aceito; o problema do 8B é o layout daquele arquivo) |
| Bonsai-27B Q1_0 (Prism) | `Bonsai-27B-Q1_0.gguf` | 3.803.452.480 | **CARREGA E RESPONDE no embarcado** → entra na lista ("A capital da França é Paris.", `model loaded`, coube no guest de 4 GB com mmap e contexto curto). No fork ele não terminou de carregar em 120 s no guest (o fork reempacota os pesos na carga) — por isso a rota do ia.py é pela evidência: PQ2_0/PTQ1_0 vão ao Prism; Q1_0/Q2_0 comuns ficam no embarcado, onde foram provados. |

Erro exato do Ternary-Bonsai-8B no embarcado:
`gguf_init_from_reader: tensor 'output_norm.weight' has offset
165015872, expected 174722688 / failed to read tensor data /
llama_model_load: error loading model … exiting due to model
loading error` — o layout de tensores daquele arquivo é
incompatível com o leitor GGUF do embarcado; não é o tipo Q2_0
(o 2-4B, mesmo tipo, carrega).

### Fork PrismML-Eng/llama.cpp (ordem do dono: "tente um fork")

- A compilação começou nesta VM e foi **MOVIDA para o notebook
  do dono por ordem expressa dele** (regra permanente acima):
  clone local ficou como fonte/espelho; no notebook a fonte foi
  clonada em `~/propria-aceite/fork-build/src` (branch `prism`).
- Toolchain no notebook (usuário shiokawa, sem sudo): gcc/g++
  14.2, make, git e cmake (`~/.local/bin/cmake`) — completa.
- Build com a disciplina da casa: `GGML_NATIVE=OFF`,
  `-march=x86-64-v3` (AVX2) explícito, `-j4` para não
  estrangular o guest do aceite, `LLAMA_CURL=OFF`,
  `BUILD_SHARED_LIBS=OFF` + `-static` (o guest é musl/Alpine —
  binário estático é o caminho para rodar lado a lado sem
  tocar no servidor atual). Primeira linkagem falhou por
  causa do OpenMP (`ld: vínculo estático de objeto dinâmico
  libgomp.so`); resolvido com `-DGGML_OPENMP=OFF` (o ggml usa
  o próprio escalonador de threads).
- **Resultado: o fork COMPILOU e RODOU no guest.**
  `llama-server` 22.494.296 bytes, estático, `--version` =
  `0.7.0-dev (build 1, commit ba8becb)`, executando dentro do
  Propria OS (musl) sem nenhuma biblioteca do host.
- **Verificação zmm (a regra da casa)**: o binário final tem
  355 instruções zmm — e a investigação provou a origem: TODAS
  estão na glibc estática (as variantes AVX-512 de
  memmove/strlen despachadas por IFUNC/CPUID em tempo de
  execução; um "hello world" estático no mesmo host tem
  EXATAMENTE as mesmas 355). Nos objetos do fork/ggml/common:
  **zero zmm** — o código do projeto é 100% baseline AVX2. As
  variantes da glibc só são escolhidas em CPU COM AVX-512
  (na do dono, Haswell, nunca executam — é o mecanismo oposto
  ao do SIGILL da build123, onde o código AVX-512 era o
  caminho único). Mesmo assim, para o artefato distribuído
  valer a regra ao pé da letra, o binário foi RECOMPILADO
  contra a **musl** (toolchain musl.cc no notebook, sem sudo):
  o binário musl final tem **0 instruções zmm** (18.326.568
  bytes já com strip, sha256
  `d3587d074100fe48a5c63211a7eabfeb00ea5e0f3de1e21397521033fcd0cd1e`),
  e foi ELE que passou na prova do guest (carregou o PQ2_0 e
  respondeu; depois serviu a resposta dentro do app e, no
  fim, o binário idêntico instalado pela fixture OTA serviu
  a verificação final). É esse binário que a servicos 9.4.23
  distribui como `/opt/propria/sistema/ia/llama-server-prism`.
- **Rota pela evidência (ajuste fino do ia.py)**: a primeira
  versão da escolha mandava todo modelo "bonsai" ao fork.
  Medindo, o fork NÃO terminou de carregar o Bonsai-27B em
  120 s no guest de 4 GB (ele reempacota os pesos na carga),
  enquanto o embarcado o carregou e respondeu. A regra final
  é cirúrgica: **PQ2_0/PTQ1_0 → Prism; o resto → embarcado**
  — cada modelo roda onde foi PROVADO neste aceite.
- **A prova de fogo**: com o arquivo Q2_0 legado, o próprio
  fork explicou o problema no log — `this file matches the
  legacy Prism Q2_0 layout (group size 128 stored as ggml
  type id 42), but this build reads Q2_0 as the official
  group-64 format / you are probably using the wrong GGUF:
  use the PQ2_0 version of this model (ggml type id 142)`.
  O repositório oficial tem o arquivo certo:
  **`Ternary-Bonsai-8B-PQ2_0.gguf`** (2.182.184.672 bytes,
  mesmo tamanho do Q2_0). Baixado no guest, o fork o carregou
  (`model loaded / listening on http://127.0.0.1:8091`) e
  respondeu pela CLI: "qual a capital da Franca" →
  **"A capital da França é Paris."** ✓
- Consequência na lista: o Ternary-Bonsai-8B entra apontando
  para o arquivo **PQ2_0** (não o Q2_0 legado), com a nota de
  que usa o motor Prism. O ia.py (servicos 9.4.23) escolhe o
  servidor pelo modelo ativo: nome contendo "bonsai" →
  `llama-server-prism` (se o binário existir); os demais →
  servidor embarcado, intocado.

---

## FRENTE 5 — Fechar ao clicar fora (desktop 9.4.13)

- Novo vigia `etc/propria/popup_vigia.py`: observa cliques
  globais (XGrabButton em modo síncrono, com ReplayPointer
  primeiro para não comer o clique), classifica pela classe da
  janela (`propria-barra`) e sinaliza
  `/tmp/propria-fechar-popups` (com trava de 300 ms). Diálogos
  de decisão ficam fora do mecanismo por desenho.
- `desktop_sessao.propria` ganhou `fechar_popups()` +
  `vigia_popup_tick()` em temporizador de 250 ms; o `xinitrc`
  sobe o vigia junto da sessão. Menu Iniciar e painel agrupado
  da bandeja passam a fechar ao clicar fora; cliques dentro
  continuam funcionando.

Provas no guest (sessão reiniciada com os arquivos novos):

- **Iniciar: abrir → clicar fora → FECHOU** ✓ (fotos
  `b125-f5-2`/`b125-f5-3`). O mecanismo completo (vigia →
  marca → tique de 250 ms → `fechar_popups()`) está provado
  de ponta a ponta; o `fechar_popups()` é a mesma chamada
  para menu, bandeja e painel de janelas.
- **Cliques dentro funcionam** ✓: no painel Janelas, clicar
  numa linha trouxe a janela à frente (e o painel fechou
  pela ação, não pelo clique-fora); itens do Iniciar
  responderam normalmente durante toda a rodada.
- **Correção no vigia (achado do aceite)**: a classificação
  de "janela da sessão" só descia a árvore (quadro → cliente);
  ganhou a subida pelos pais, porque as zonas clicáveis da
  barra são janelas-folha sem classe — a sessão mora na
  janela-mãe. Sem a subida, um clique nessas zonas seria
  lido como "fora".
- **Pendência honesta**: o painel de status da BANDEJA não
  abriu nenhuma vez pelos cliques sintéticos do rig nesta
  sessão — com vigia antigo, com vigia corrigido e até SEM
  vigia (processo morto), o clique nas zonas Wi-Fi/Som/Modo
  não abriu o painel, embora os botões da mesma barra
  (Iniciar, Janelas) respondam e o painel Janelas abra. O
  defeito não está no mecanismo de clique-fora (provado no
  Iniciar) nem no vigia; é algo da abertura do painel neste
  ambiente (o mesmo painel abriu no hardware real na
  build124, "Som: 92%"). Fica para confirmação no hardware
  do dono: se lá o painel abrir, o clique-fora dele é a
  mesma chamada `fechar_bandeja()` já provada; se não abrir,
  a investigação continua de onde parou (o callback
  `ao_bandeja_abrir` não dispara pelas zonas da barra neste
  guest).

---

## MOTOR 9.12 (bumps justificados: 9.10 → 9.11 → 9.12)

Além da correção dos temporizadores (Frente 1), a 9.11 herda
da 9.10 desta rodada as primitivas que a tela nova precisava:
eventos de arrastar/soltar/mover na `area_clique`
(`clique_x()`, `clique_y()`, `clique_tipo()`) e `medir_texto()`
(largura real do texto na fonte da GUI — é o que permite a
quebra de linha medida e a seleção por caractere). Suítes:
linguagem 12/12, ponte 4/4 glibc e musl, compilado 12/12,
GUI 1–7 (a 7 é a regressão nova de remontagem). Diff em
`build125/logs/motor-9.9-para-9.11.diff`; fonte em
`build125/logs/propria-9.11.c.fonte`.

---

## Empacotamento e prova OTA

**v24 (staging, NÃO publicada)** em `github-ota/v24/`:
manifesto sha256
`1814ec7d5cbbcb40bb3eed3296bd47d02c1fcf2b2c25417168486fd634cb440f`,
anterior = v23 publicada (`1eb03db4…`), walk link
`manifesto-23.json`/`.sig` byte-exatos, assinatura Ed25519
verificada com a chave pública. Componentes:
motor-9.12 (`ea7644a5…`), apps-9.3.21 (`29b795aa…`),
servicos-9.4.23 (`0384aa16…` — inclui o `llama-server-prism`
musl de 0 zmm), desktop-9.4.13 (`901774d6…`), shell 9.5.10
herdado. A cascata morta que ocupava o diretório foi movida
para `github-ota/v24-cascata-morta/`.

**Prova OTA no guest (fixture v26)**: repo fixture com o
MESMO conteúdo da v24 encadeado no manifesto 25 do guest
(sha da fixture `5f19d166…`), servido do host em
`10.0.2.2:8125/repo-fixture`. Pela shell serial:
`atualizar` → "Atualizacao baixada; sera aplicada no
proximo boot: apps 9.3.21, desktop 9.4.13, motor 9.12,
servicos 9.4.23" → reboot → login →
`atualizar historico` mostra **"manifesto 26: apps 9.3.21,
desktop 9.4.13, motor 9.12, servicos 9.4.23, shell 9.5.10 /
corrente integra (OK) - 7 manifesto(s) encadeados por
sha256"**. Verificação viva no sistema instalado pela OTA:
app da IA abriu, acordou com o modelo
Ternary-Bonsai-8B-PQ2_0 servido pelo `llama-server-prism`
DA OTA e respondeu nos balões: "A capital da França é
Paris." (foto `b125-final5`).

## Pendências honestas

- **Painel da bandeja não abriu pelos cliques sintéticos
  do rig** (detalhe na Frente 5) — confirmar no hardware
  real; o clique-fora em si está provado no menu Iniciar.
- **Gate do RAG** captura perguntas gerais por termos
  genéricos (medido: nota 0,173 com `list`+`30`,
  `tudo`+`vivem`) — recalibração é candidata a rodada
  futura, com ordem do dono.
- **Colagem da área de transferência X** não demonstrável
  neste ambiente (xterm lê PRIMARY; o campo do motor não
  implementa colar) — o conteúdo copiado é provado pelos
  arquivos `IA-selecao.txt`/`IA-resposta.txt`.
- **Suítes GUI 1–6** não re-executadas (sem `xdotool` no
  ambiente); a mudança da motor 9.12 é coberta pela GUI-7
  (40 remontagens) e pelas suítes de linguagem/ponte/
  compilado, todas verdes no binário musl final.
- O disco do notebook host ficou em 99–100% durante a
  rodada (o qcow2 do guest + downloads) — o dono pode
  querer liberar espaço lá (a pasta `~/propria-aceite/b125`
  tem ~3,6 GB de staging desta rodada, incluindo o
  Bonsai-27B baixado).

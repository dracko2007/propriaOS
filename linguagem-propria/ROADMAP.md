# Propria — caminho até uma linguagem madura

Objetivo do Tadao: evoluir a Propria até poder escrever programas reais
nela, com maturidade comparável (no uso) a Python/Rust/C/C++.

## A verdade sobre a escala

Python, Rust e C têm décadas de trabalho de centenas de pessoas
(bibliotecas, ferramentas, comunidade). Nenhuma linguagem nova iguala
isso rápido — nem precisa. "Madura" para nós significa, nesta ordem:

1. **Confiável**: não quebra sem explicação; erros claros; testes que
   provam que o que funcionava continua funcionando.
2. **Completa para programas reais**: erros tratados, arquivos, texto,
   rede/HTTP, dados estruturados — o suficiente para os programas do
   Tadao (loja, gerenciador do NAS, torrent 24/7).
3. **Independente e rápida**: rodar sem depender do Python, com
   velocidade respeitável.
4. **Ecossistema**: biblioteca padrão, módulos, documentação,
   ferramentas (REPL, testes, empacotamento).

## Fases

### Fase 1 — Linguagem completa (v1.7 → v1.9)
- v1.7: `tentar/erro` (tratamento de erros), mensagens de erro limpas
  (sem traceback do Python), modo interativo (REPL).
- v1.8 (pronto, 2026-11-28): módulos — `importar "arquivo.propria"`
  para dividir programas grandes em arquivos e reusar funções; o mesmo
  módulo importado duas vezes carrega uma só vez.
- v1.9 (pronto, 2026-11-28): mais texto e listas na biblioteca padrão:
  `dividir`, `substituir`, `maiusculas`, `minusculas`, `aparar`,
  `comeca_com`, `termina_com`, `ordenar`, `inverter`, `soma`, `maior`,
  `menor`, `texto`, `numero`. **Fase 1 concluída.**

### Fase 2 — Robustez (v2.0) ✅ concluída (2026-11-28)
- Especificação escrita da linguagem: `ESPECIFICACAO.md`.
- Suíte de testes automática: `./testar` roda 11 casos numa cópia limpa
  e compara as saídas (11/11).
- Erros com número da linha: `Erro: linha 3: division by zero`, também
  dentro de `mensagem_erro`.

### Fase 3 — Arquitetura de produção (v3.0) ✅ concluída (2026-11-28)
- Os programas agora são **compilados para bytecode** e executados por
  uma VM própria (o mesmo desenho do CPython). O motor de árvore segue
  como referência (`PROPRIA_MOTOR=arvore`); a suíte passa 11/11 nos dois.
- Medido: nesta primeira versão a VM empata com a árvore (os dois rodam
  sobre o Python). O salto de velocidade vem com o motor nativo — ver
  "Próxima fronteira".

### Fase 4 — Produção (v4.0) ✅ concluída (2026-11-28)
- Biblioteca de sistema: `sistema()` (comandos do sistema operacional),
  `agora()`, `argumentos()`, `ambiente()`, `buscar()` (HTTP GET sem
  ponte — a Propria fala com APIs direto).

### Fase 5 — Uso real (v5.0) ✅ concluída (2026-11-28)
- Programa real em Propria: `apps/gerenciador.propria` gera e salva um
  relatório do sistema (disco, memória, uptime, catálogo) — pronto para
  rodar no NAS.
- Distribuição: `./criar_pacote.sh` gera `dist/propria`, um único
  arquivo executável (28K) com a linguagem inteira; `--versao` responde
  `Propria 5.0`.

### Endurecimento (v5.1) ✅ concluído (2026-11-28, após revisão de segurança)
- Estado isolado por execução (`ContextoExecucao`); escopo com
  declarar (`seja`) ≠ reatribuir (sobe a cadeia); limite de passos
  contra loop infinito; `salvar`/`carregar` confinados à pasta base;
  `PROPRIA_PERMITIR_SISTEMA=0` desativa comandos; `executar_cmd` sem
  shell; `requisicao()` HTTP completo; `chaves/valores/apagar/tem_chave/
  remover`; erros traduzidos com trilha de chamadas. Suíte 11/11 nos
  dois motores. (Achado bônus: a atribuição simples `x = ...` estava
  quebrada desde sempre pelo lookahead de índice do parser — corrigido.)

### Independência e velocidade (v6.0) ✅ concluído (2026-11-28)
- Motor nativo em C (`motor-c/propria.c`, ~1.100 linhas, binário de
  61 KB): lexer, parser e interpretador próprios, **zero Python**.
  Compilar: `motor-c/compilar.sh`. Usar: `PROPRIA_MOTOR=c ./propria
  programa.propria` ou direto `motor-c/propria-c programa.propria`.
- Mesma linguagem e mesmas regras da v5.1 (escopo, tentar/erro,
  importar, JSON, arquivos confinados, limite de passos, travas de
  sistema). Suíte: **11/11 nos três motores** (VM Python, árvore, C).
- Benchmark (loop de 300 mil): Python 2,74s → C 0,05s (**~55×**).
- Limites do motor C na época (v6.0): sem rede (resolvido na v7.0),
  inteiros de 64 bits (resolvido na v7.1), memória sem coletor
  (resolvido na v7.1 com contagem de referências). Resta:
  `maiusculas/minusculas` só mexem em A–Z sem acento.

### Rede no motor C (v7.0) ✅ concluído (2026-11-28)
- `buscar()` e `requisicao()` agora existem no motor C: cliente HTTP
  próprio com soquetes + OpenSSL (TLS com verificação de
  certificado, SNI, redirecionamentos, corpo em pedaços/chunked).
  Compilar passa a usar `-lssl -lcrypto`.
- Verificado contra servidores locais: HTTP GET 200, POST 501 como
  dicionário, HTTPS com certificado verificado, chunked decodificado
  corretamente. (Aqui no sandbox as conexões externas diretas são
  bloqueadas, então o teste contra a internet foi com servidor local;
  na máquina do usuário funciona normal.) Suíte 11/11 nos três
  motores. Versão do projeto: 7.0.

### Memória e inteiros grandes (v7.1) ✅ concluído (2026-11-28)
- **Contagem de referências** no motor C: textos, listas, dicionários
  e inteiros grandes são liberados quando ninguém mais os usa
  (variável reatribuída, função que termina, elemento removido).
  Teste de estresse (loop de 200 mil voltas criando lista/texto/
  dicionário): pico de memória caiu de **352 MB → 11 MB** e fica
  estável em 600 mil voltas — o motor agora aguenta processo 24/7
  (o gerenciador do NAS) sem vazar. Validado também com ASan/UBSan
  (sem erro de memória na suíte, no estresse e nos inteiros grandes).
  Temporários de `fmt()` internos e ciclos de referência continuam
  fora do alcance (ciclo lista↔dicionário não é coletado — igual a
  muitas linguagens sem GC completo).
- **Inteiros grandes (bigint)** no motor C: literal, `+`, `-`, `*`,
  `/` e `%` exatos além de 64 bits, comparação, `soma`, `numero()` e
  JSON. Conferido contra o motor Python: 50! e 2^200 idênticos.
  Divergência documentada: na divisão exata de inteiros enormes o
  motor C é **exato** (12345678901234567890 / 10 = ...789), enquanto
  o motor Python aproxima via float (...768) — limitação do Python,
  não do C.
- **Adendo à v7.1 (2026-11-28):** `requisicao()` passou a devolver
  também `"cabecalhos"` (chaves em minúsculas, nos dois motores) —
  com isso o app `apps/cliente_torrent.propria` fala direto com a
  Web API do qBittorrent (login com cookie SID, lista, pausa por
  meta de ratio), sem a ponte Python. Testado contra um qBittorrent
  simulado nos dois motores. Correção de bug encontrada no caminho:
  o texto vazio `""` vinha com lixo de memória no motor C
  (`tamanho("")` dava 2) — corrigido no construtor de textos.

### Próxima fronteira (v7.2+, quando o Tadao quiser)
- Bytecode também no motor nativo, e biblioteca padrão crescendo
  conforme os programas reais pedem.

### Fase GUI — Interface gráfica em Propria (v9, planejado 2026-11-28)
- Pedido do Tadao: criar a própria interface gráfica escrevendo
  código Propria.
- Desenho: o motor C ganha primitivas gráficas via Xlib — `janela()`,
  `rotulo()`, `botao()`, campo de texto e eventos de mouse/teclado.
  A interface em si (telas, menus, lógica) é escrita 100% em
  `.propria`: a linguagem comanda, o motor desenha — o mesmo desenho
  do Python com Tk.
- Passo 1 ✅ (v9.0): janela + rótulo + botão + clique (já monta
  painéis e um lançador do NAS em Propria).
- Passo 2 ✅ (v9.1): campo de texto, listas, janelas múltiplas.
- Passo 3 ✅ (v9.2): o protótipo da barra de tarefas/desktop em
  Propria — janela de trabalho com barra inferior, relógio
  (temporizador + `mudar_texto`) e menu lançador dos apps do
  NAS. É a primeira peça do ambiente desktop próprio: leve como
  o IceWM, desenhado na própria linguagem e adaptado ao Propria
  OS (decisão do Tadao, 2026-11-28). Faltava uma peça no motor:
  a `posicao()`, que entrou como a única primitiva nova do passo.
- Passo 4 (próximo): virar a sessão do OS — o `xinitrc` do
  Propria OS sobe o desktop em Propria no lugar da sessão atual,
  e decide-se a pergunta do gerenciador de janelas de verdade
  (o protótipo não gerencia as janelas dos apps lançados):
  IceWM por baixo da barra Propria, ou gerência própria crescendo
  no motor.
- Lugar na fila: começa logo após a correção do desktop do
  Propria OS 8.8 (8.8.1, IceWM); o OTA vem na sequência.

### Motor v9.0 — GUI passo 1 ✅ concluído (2026-11-28)
- Primitivas gráficas no motor C via Xlib puro (sem toolkit):
  `janela(titulo, largura, altura)` → id inteiro (handle);
  `rotulo(janela, texto, x, y)`; `botao(janela, texto, x, y,
  funcao)`; `mostrar(janela)` roda o laço de eventos até fechar
  (inclui o X do gerenciador de janelas); `fechar(janela)`.
  Desenho com a fonte core `fixed`; textos UTF-8 convertidos para
  Latin-1 ao desenhar (acentos do português corretos). Tema:
  fundo `#1e3a4c`, texto claro, botões `#2f5d75`.
- **Retorno de chamada pelo nome**: as funções não são valores de
  primeira classe neste motor (tabela global por nome), então o
  `botao()` recebe o nome da função — identificador puro
  (`botao(..., ao_clicar)`, convertido pelo avaliador) ou texto
  (`botao(..., "ao_clicar")`). Nome inexistente falha no registro.
- Exemplo: `apps/painel_gui.propria` (painel "Meu NAS": rótulos +
  botões Ligar torrent/Fechar; um retorno grava arquivo via
  `salvar()`, o outro fecha a janela). Manual: `GUI.md`.
- **Teste de ponta a ponta sem tela**: `testes/gui-v9/testar-gui.sh`
  sobe Xvfb, clica nos botões com xdotool e confere marcador, saída
  e encerramento — PASSOU no binário normal e no ASan/UBSan
  (captura em `testes/gui-v9/tela.png`). Suíte `./testar`:
  **11/11** no motor C, no Python e sob ASan/UBSan
  (`detect_leaks=0`; os vazamentos de saída são os de sempre —
  AST/tokens/tabela de funções, idênticos na v8.1: 4978 bytes).
- Divergência assumida: GUI só no motor C — ele vira **9.0** e os
  motores Python/`motor.propria` ficam na 8.1. Compilação ganha
  `-lX11`. Para o Propria OS (Alpine), a imagem precisará da
  libX11 no fechamento de pacotes (nota no `GUI.md`).
- **Passo 2 (próximo)**: campo de texto, listas, janelas múltiplas
  com laço de eventos compartilhado.

### Motor v9.1 — GUI passo 2 ✅ concluído (2026-11-29)
- Novas primitivas no motor C (Xlib puro, mesmo desenho da v9.0):
  `campo(janela, x, y, largura)` — texto de uma linha, altura 28,
  clique dá foco (borda acende, cursor no fim), digitação Latin-1
  anexa no fim (convertida para UTF-8), Backspace apaga, Enter
  dispara o retorno de `ao_enviar(campo, funcao)`;
  `lista(janela, itens, x, y, largura, altura, funcao)` — clique
  seleciona (destaque) e chama a função **com um argumento**, o
  texto do item; `adicionar_item(lista, texto)` acrescenta ao fim;
  `valor(elemento)` — conteúdo do campo ou item selecionado;
  `mudar_texto(elemento, texto)` — troca rótulo/campo em tempo de
  execução, redesenhando; `temporizador(milissegundos, funcao)` —
  retorno periódico dentro do laço (até 8, mínimo 10 ms; o laço
  espera com `select()` no descritor do X, sem girar a CPU).
- **Retornos de chamada com argumentos**: o despacho foi
  generalizado — a `lista` passa o item como texto e as demais
  seguem sem argumentos; a conversão identificador→nome do
  avaliador agora cobre `botao`, `lista`, `ao_enviar` e
  `temporizador`. Os ids de elemento viraram **globais** (na v9.0
  eram o índice dentro da janela).
- **Janelas múltiplas de verdade**: `mostrar()` exibe todas as
  janelas criadas e roda um laço compartilhado; fechar uma não
  encerra as outras — o laço termina quando a última fecha. Janela
  criada dentro de um retorno de chamada aparece na hora.
  Conferido com programa de duas janelas sob Xvfb/xdotool.
- Exemplo: `apps/formulario_gui.propria` (campo + Adicionar →
  lista, seleção imprime o item, contador de segundos por
  temporizador). Manual: `GUI.md`.
- **Testes**: `testes/gui-v9/testar-gui2.sh` digita "manga" no
  campo com xdotool, clica Adicionar, clica no item e confere o
  marcador da seleção com o texto digitado, o marcador do
  temporizador (≥ 2 s) e o encerramento pelo Fechar — **PASSOU**
  no binário normal e no ASan/UBSan; o teste da v9.0
  (`testar-gui.sh`) segue passando nos dois. Captura lida e
  conferida em `testes/gui-v9/tela2.png`. Suíte `./testar`:
  **11/11** no motor C e no Python.
- Limites do passo: campo sem cursor móvel/seleção; lista sem
  rolagem (itens além da altura não aparecem) e sem remoção pela
  API; temporizadores só disparam com um `mostrar` rodando.
- **Passo 3 (próximo)**: protótipo da barra de tarefas/desktop em
  Propria sobre estas primitivas (ver "Desktop Propria e apps").

### Motor v9.2 — GUI passo 3 ✅ concluído (2026-11-29)
- **Uma primitiva nova no motor C**: `posicao(janela, x, y)` —
  `XMoveWindow` puro, sem alocação. Era a peça que faltava: a
  `janela()` cria sempre em (0, 0), e a barra do desktop precisa
  nascer no rodapé. Vale antes do `mostrar` (configura onde a
  janela aparece) e com a janela aberta (move na hora). Motor C
  vira **9.2**; backup em `motor-c/propria-9.1.c.bak`.
- **O protótipo**: `apps/desktop_gui.propria`, 100% em Propria —
  janela de trabalho 1280×800 com ícones (Arquivos, Terminal) e
  Encerrar; barra própria de 1280×40 em (0, 760) com **Iniciar**,
  estado "NAS pronto" e **relógio com data e hora**
  (`DD/MM/AAAA  HH:MM:SS`, de `agora()` + `dividir`, a cada 1 s);
  menu Iniciar em (0, 636) com a `lista` de apps (Terminal,
  Firefox, Arquivos, Torrent→8080, Painel do NAS→8082, Monitor):
  escolher lança e fecha o menu; clicar Iniciar de novo também
  fecha (recriado a cada abertura).
- **Lançamento destacado**: o `executar_cmd` espera o filho; o
  lançador sobe o app com `["/bin/sh", "-c", "<cmd> >/dev/null
  2>&1 &"]` para não travar a barra. E o **modo de teste**:
  `PROPRIA_DESKTOP_TESTE` no ambiente troca os lançamentos por
  marcadores (`salvar`), para o teste automático não abrir app
  nenhum.
- **Testes**: `testes/gui-v9/testar-gui3.sh` (Xvfb 1280×800 +
  xdotool) confere a geometria da barra (0, 760; 1280×40) e do
  menu (0, 636), o relógio avançando entre duas leituras do
  marcador, o clique em "Terminal" gerando o marcador e fechando
  o menu, e o encerramento limpo — **PASSOU** no binário normal
  e no ASan/UBSan; capturas lidas e conferidas em
  `testes/gui-v9/tela3.png` e `tela3-menu.png`. Suíte
  `./testar`: **11/11** no motor C e no Python; testes dos
  passos 1–2 seguem passando nos dois binários.
- Limites do passo: protótipo de shell, **não** gerenciador de
  janelas (apps lançados são clientes X sem moldura nem
  alternância); geometria fixa de 1280×800; menu fechado por
  fora (X de um gerenciador) desatualiza o estado interno.
- **Passo 4 (próximo)**: o desktop em Propria vira a sessão do
  Propria OS (integração com o `xinitrc`) + a decisão do
  gerenciador de janelas (IceWM por baixo ou gerência própria).

### Motor v9.3 (passo 4: primitiva de imagem, 2026-11-29)
- `imagem(janela, caminho, x, y, largura, altura[, funcao])` no
  motor C: decodifica **PNG e JPEG** (libpng + libjpeg-turbo),
  escala para a caixa (vizinho mais próximo) e desenha via XImage/
  XPutImage, com redesenho no Expose. O 7º argumento opcional é um
  retorno de chamada de clique que recebe o caminho — é o clique
  das miniaturas do Fotos. Erros (arquivo que falta, formato
  inválido, caminho fora da base) são erros da Propria capturáveis
  por `tentar/erro`. Buffers de pixels são malloc/free de verdade
  (o do XImage é liberado por XDestroyImage no fechar); decodifica
  uma vez, na criação.
- **Testes**: `testes/gui-v9/testar-gui4.sh` **PASSOU** no binário
  normal e no ASan/UBSan; a captura `tela4.png` foi lida (PNG de 4
  quadrantes e JPEG de 2 metades nas cores/posições certas). Suíte
  `./testar` 11/11; gui/gui2/gui3 seguem verdes nos dois binários.
- Apps novos escritos em Propria sobre a primitiva: `fotos`,
  `arquivos`, `vpn` e `compartilhar` (entram no Propria OS via OTA,
  Etapa 3 do programa — ver build92 do propria-os).

### Motor v9.4 (Propria UX, 2026-11-29)
- **Texto Xft**: rótulos, botões, campos e listas desenham com
  XftDrawStringUtf8 (DejaVu Sans via fontconfig, antialiased);
  glifos fora da fonte principal (CJK) caem para a Noto Sans CJK
  por trecho. UTF-8 de verdade — some o hack Latin-1 do desenho
  (ele segue só como fallback se a fonte Xft não abrir).
- **`tela()`** devolve `{largura, altura}` reais da tela (root
  window) — a sessão Propria UX calcula toda a geometria daqui.
- **`tema(fundo, botao, texto)`** troca a paleta (hex) em runtime,
  para os elementos seguintes e redesenhos.
- **`painel(janela)`** marca a janela como barra: classe
  propria-barra/PropriaBarra + `_NET_WM_WINDOW_TYPE_DOCK` — só a
  barra é dock no IceWM; os apps (PropriaGUI) saíram da camada
  dock e a barra não sai mais do rodapé com um app aberto.
- **`sha256(texto)`** no núcleo (C via OpenSSL; espelho no Python
  via hashlib; o motor auto-hospedado delega ao hospedeiro).
  Caso dourado novo `exemplos/sha256.propria` com os vetores do
  FIPS 180-4 — suíte `./testar` agora **12/12** em todos os
  motores. Exemplo novo: `apps/cadeia.propria` (livro-razão da
  loja como corrente de elos com sha256).
- **Testes**: `testes/gui-v9/testar-gui5.sh` **PASSOU** (normal e
  ASan/UBSan) nas resoluções 1280×800 e 1920×1080 — capturas
  `tela5-*.png` lidas (japonês renderizado, tema aplicado, barra
  no rodapé real); gui/gui2/gui3/gui4 seguem verdes nos dois
  binários.

### Propria compilada (v10.0) ✅ concluída (2026-11-30, Etapa 10 do programa)
- A fronteira "compilador de código de máquina" tem agora esta rota
  pronta: `compilador.py` transpila Propria → C reaproveitando o
  parser/AST de `propria.py` (a gramática é uma só) e `./compilar
  programa.propria` entrega um binário nativo via `gcc -O2`. A
  biblioteca de runtime (`compilado/runtime.c`) espelha o modelo de
  valores do motor C: valores etiquetados, contagem de referências
  e inteiros de 64 bits com promoção automática para bigint de
  precisão arbitrária (50! e 2^200 exatos, conferidos).
- **Cobertura v1 = a suíte oficial inteira**: arnês novo
  `testar-compilado.py` — **12/12 com saída byte a byte idêntica**
  no host (glibc) e **12/12 no Alpine/musl** (chroot do Propria OS),
  e 12/12 sob ASan/UBSan. Escopos (`seja` × atribuição), funções e
  recursão, `tentar/erro` com as mesmas mensagens e linhas,
  `importar` resolvido na compilação, JSON, arquivos confinados e
  `sha256()` (OpenSSL) entram; o núcleo de builtins da suíte está
  todo no runtime (lista na ESPECIFICACAO, seção 9).
- **Fora da v1, declarado**: GUI, rede (`buscar`/`requisicao`) e
  sistema (`sistema`/`executar_cmd`) ficam só no interpretador —
  usar um desses builtins ao compilar é erro de compilação claro,
  nomeando o builtin. Também ficam para depois: importar dinâmico,
  limite de passos e a trilha de chamadas nos erros da compilada.
- **Benchmarks** (`compilado/BENCHMARKS.md`, mediana de 5, saídas
  idênticas nos 4 executores): loop 300k — Python 2,707 s, C
  interpretado 0,078 s, **compilada 0,062 s**, Rust 0,001 s;
  textos/listas 20k — 0,402 / 1,486 / **0,020** / 0,005 s;
  numérica (fib(28) + 50!) — 14,625 / 0,489 / **0,276** / 0,003 s.
  Rust de verdade: rustc 1.75.0 da distribuição, `rustc -O`. A
  compilada é o executor Propria mais rápido dos três programas; o
  Rust segue na frente (otimizador maduro, tipos estáticos) — a
  vitória da Propria é simplicidade com desempenho de compilada.
- Os interpretadores não mudaram: suíte segue **12/12 nas 6
  configurações** (VM Python, árvore, C, auto-hospedado nos dois
  motores e C sob ASan/UBSan).

### Desktop Propria e apps (motor v9 → v15, especificado 2026-11-28)
- Barra de tarefas estilo Windows XP: botão iniciar no canto
  esquerdo; no canto direito, relógio com data e indicadores de
  dispositivos conectados.
- Menu iniciar com tudo que o Tadao pediu: Torrent, Painel do NAS,
  Fotos e Vídeos, Arquivos, Compartilhar, Monitor, Terminal,
  Configurações e os programas do sistema.
- Apps próprios escritos em Propria, no espírito do QNAP:
  - Fotos e Vídeos: ver e organizar a mídia do disco de dados.
  - Compartilhar: app próprio de compartilhamento via internet —
    ver e compartilhar fotos, vídeos e arquivos de fora de casa
    (a base segura de acesso já existe no OS: Tailscale).
  - Torrent e painel do NAS integrados ao menu.
- Ritmo: uma versão de cada vez (v9, v10, ... até onde precisar,
  horizonte v15), cada uma implementada, testada e documentada
  antes da próxima — a regra de trabalho de sempre.

## Regra de trabalho

Cada versão: implementar → testar (inclusive regressão de tudo que já
existia) → documentar no guia → só então entregar. Sem pular etapas.

## v8.1 (correcoes de auditoria, 2026-11-28)
- executar_cmd no motor C agora e fork+execvp de verdade (sem /bin/sh), igual ao Python; kill switch PROPRIA_PERMITIR_SISTEMA valendo nos dois caminhos.
- Vazamentos corrigidos no motor C: temporarios de fmt() liberados em leia/sistema/salvar/carregar/dividir/substituir/maiusculas/aparar/comeca_com/termina_com/numero/de_json/ambiente/buscar/requisicao; frames de funcao e ambientes de modulo liberados ao sair (exceto quando capturados como defenv de funcao registrada). Stress de 200 mil chamadas + builtins: RSS 318 MB -> 11,4 MB, saida identica; suite 11/11 tambem sob ASan/UBSan.
## Propria OS 8.4 (2026-11-28)
- Firewall sobe no runlevel boot (servico propria-firewall, antes de networking); local.d virou rede de seguranca. Regras: udp 68 (DHCP) liberado; servicos do NAS (21, 40000-40100, 8080, 8081, 8200) so de IPs RFC1918; 6881 segue aberto (pares).
- Senha do FTP persiste: hash salvo em dados/.config/usuarios.shadow (gravado no desligamento pelo 05-usuarios.stop, lido no boot); propria123 so no primeiro boot.
- Servicos de dados (torrent/ftp/midia) abortam se o disco PROPRIA_DADOS nao estiver montado (nada de baixar para a RAM).
- Console sem shell root: iniciar.sh reinicia o shell Propria em laco; comandos rodam dentro de tentar/erro; gerenciador compativel com BusyBox (uptime, ps).

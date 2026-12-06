# NOTAS-134 — build134 / v30 — rodada do motor (9.17) + apps (9.3.33)

Origem: queixas do dono em hardware real na v29.5 (2026-12-06 20:43–20:46,
vídeo + fotos) e os P1 de motor da auditoria do mesmo dia. Escopo em
`ESCOPO-134.md`. Organização: 1 coordenador, executor+revisor por frente;
aceite no guest `a132.qcow2` do rig KVM (o mesmo do zero das builds
132/133, na v29.5 final), sob carga de CPU, como a sessão real do dono.

Componentes da v30: **motor 9.17** e **apps 9.3.33** novos; shell 9.5.12,
desktop 9.4.27 e servicos 9.4.30 byte-exatos da v29.5 (a barra não muda:
o tique dela é `mudar_texto`, e a correção do piscar é toda do motor).
Manifesto v30: anterior = v29.5 `b6365541…`; walk link
`manifesto-29.5.json` byte-exato no staging.

---

## M1 — o piscar: causa provada no código e no guest (ANTES, motor 9.16)

**No código** (`build133/comp-motor/propria.c`, motor 9.16):

1. Não existe buffer de desenho em lugar nenhum: o único `XCreatePixmap`
   do arquivo é a máscara XShape das imagens. Tudo é desenhado direto na
   janela visível.
2. `mudar_texto` num rótulo primeiro APAGA o texto antigo com
   `XFillRectangle` na cor de fundo direto na janela do pai e depois chama
   `gui_desenhar_rotulos(j)`, que redesenha TODAS as decorações e rótulos
   da janela (gradiente linha a linha) direto na janela. O relógio da
   barra usa `mudar_texto` a cada segundo (desktop_gui.propria:38;
   desktop_sessao.propria:199-208) — a cada tique, o texto some e volta.
3. Enter/Leave de `area_clique` chama `gui_desenhar_rotulos(dono)` MESMO
   quando a área não tem `cor_hover` (nada visual muda): atravessar a
   bandeja com o mouse é uma enxurrada de redesenhos totais da barra.
4. `gui_desenhar_botao/campo/lista` também desenham direto na janela do
   widget (preenche o fundo, depois o texto): sob carga, o estado
   intermediário fica visível — é o piscar da lista do Gerenciador a cada
   atualização e dos botões ao passar o mouse.

**No guest** (a132 na v29.5/9.16, sessão Luna, carga de CPU real:
2× `sha256sum /dev/zero` nas 2 vCPUs, o equivalente prático da geração
da IA na sessão do dono): captura de 48 quadros por screendump QMP
contínuo sobre a barra parada. O quadro 30 pegou o redesenho NO MEIO:
a linha da hora aparece só com os topos dos dígitos (traços) e a linha
da data é um retângulo sólido apagado; o quadro 29, imediatamente
anterior, mostra o relógio inteiro (12:19:48 / 06/12/2026). Análise
automática (px claros na caixa do relógio): quadro 30 = 28 px (21% da
mediana de 131). Provas: `aceite/provas/m1-antes-quadro29-relogio-inteiro.png`,
`m1-antes-quadro30-relogio-apagado.png` e os recortes ampliados
`m1-antes-recorte29.png` / `m1-antes-recorte30-apagado.png`.

Scripts do harness (no rig): `scripts/captura134.py` (ticks/hover) e
`scripts/analise134.py`/`analise134b.py`.

## M1 — depois (motor 9.17)

Correção no motor (executor, `frentes/M-motor-relato.md`):
`gui_desenhar_rotulos/botao/campo/lista` renderizam num Pixmap e mostram
com UM `XCopyArea`; `mudar_texto` perdeu o `XFillRectangle` direto;
`area_clique` sem `cor_hover` não repinta mais em Enter/Leave;
`mudar_progresso` pela mesma via bufferizada. Desktop intacto (9.4.27).

**No guest** (v30 aplicada, MESMA carga de 2× `sha256sum /dev/zero`):
- ticks: 2 capturas de 48 quadros — **0 quadros com o relógio apagado**
  (mediana de px claros 115 e 124, nenhum quadro abaixo do limiar) e
  **0 transientes A→X→A** na faixa da barra;
- hover: 48 quadros varrendo a bandeja — **0 transientes**, 0 apagados.
Provas: `aceite/provas/m1-depois-quadro30-relogio-inteiro.png` e
`m1-depois-recorte30.png` (o quadro 30, que no 9.16 saiu apagado, sai
inteiro no 9.17). A captura hover do ANTES não foi rodada (o guest já
estava atualizado); o gatilho de hover é o mesmo caminho de código
provado pelo quadro de ticks + pela leitura do fonte.

## M2 — cursor de mão / M3 — balão de legenda

**M3 PROVADO com foto**: programa de prova `aceite/teste-dica.propria`
(janela com `dica()` em botao, botao_cor, area_clique e lista) rodando
no guest com o motor 9.17: mouse parado ~1 s sobre o "Botao colorido" →
o balão amarelo-claro **"Dica do botao colorido"** aparece ao lado do
ponteiro, com a borda de hover do botão ativa:
`aceite/provas/m3-balao-dica-botao-colorido.png`. A builtin é nova e é
a ÚNICA mudança de superfície: a varredura de despachos do fonte mostra
81 builtins → 82, só `dica` adicionada, nenhuma assinatura tocada.

**M2 provado por código + caminho**: cursores `XC_hand2`/`XC_xterm`
criados uma vez no `gui_abrir` e aplicados com `XDefineCursor` na
criação (botão/lista/imagem clicável/área → mão; campo → texto) —
conferido no diff do fonte entregue. O GLIFO em si não é fotografável
neste rig: o screendump QMP (virtio-vga) não compõe o plano de cursor
(nenhum cursor aparece em nenhuma captura da sessão, nem a seta), e o
guest não tem `libXfixes` para ler a imagem do cursor via XFixes
(tentado; a lib não existe na imagem). O caminho de hover que alimenta
o cursor está fotografado (borda de hover + balão na mesma janela). A
confirmação visual do glifo fica para os olhos do dono no hardware
real, no fluxo normal dele.

Limitação registrada (do executor): `dica()` em rótulo (tipo 1) é
guardada mas não dispara — rótulo não tem janela própria.

## M4 — contenção (P1 da auditoria)

No motor 9.17: `gui_chamar_seguro` (mesma rede setjmp do temporizador)
cobre clique de botão/imagem/área, seleção da lista, soltar/arrastar
da área e o Enter do campo — erro em callback vira
`Aviso: erro no callback '...'` no stderr e o app SEGUE; trava de 128
na pilha do `tentar/erro` nos dois pontos que empilham (estouro vira
erro tratável no `tentar`, e aviso sem disparo no temporizador);
`juntar()` com checagem de tipo (erro tratável, nada de SIGSEGV).

Provas do executor (notebook dele, chroot Alpine 3.21.3 musl,
compilação sem warnings; relato em `frentes/M-motor-relato.md`):
suítes **12/12** (linguagem) + **4/4** (ponte) + **12/12** (compilado
musl); sondas em `comp-motor/sondas/` com controle no 9.16:
- S1 clique com erro no callback: 9.17 → aviso + "sobreviveu", exit 0;
  9.16 → exit 1;
- S2 `tentar` aninhado ×200: 9.17 → erro capturado ("tentar/erro
  aninhado demais (limite de 128)") + sobrevive, exit 0; 9.16 →
  SIGSEGV (139);
- S3 `juntar("nao-lista","-")` em `tentar`: 9.17 → capturado, exit 0;
  9.16 → SIGSEGV (139);
- S4 parse de todos os .propria das árvores: 28/28 OK.
Binário final: 179.936 B, sha256
`6bb6c2cef8b8a4027b45233719c781df164e14c803399778dfbe99d98840c175`
(conferido pelo coordenador nesta VM e é o binário dentro do tarball
da v30; o guest atualizado responde `Propria 9.17` em `--versao`:
`aceite/provas/guest-motor-917.png`).

No guest: sonda de despacho própria (`aceite/probe-despacho.propria`)
provou clique de LISTA (rótulo vira "lista clicou: beta" + contorno
laranja da seleção) e de BOTÃO ("botao clicou") com o binário da v30:
`aceite/provas/m4-despacho-lista.png`, `m4-despacho-botao.png`.
A sonda S1 clicada dentro do guest não foi concluída: as primeiras
tentativas erraram as coordenadas por leitura visual da captura (o
screendump sai deslocado ~28 px em relação às coordenadas X reais —
medido depois com a árvore de janelas X); a prova controlada do
executor com o binário idêntico é a evidência da S1.

## A1 — Modelos (apps 9.3.33)

Relato do executor em `frentes/A1-apps-relato.md`; aceite no guest:

- **Tamanhos (A1-b) PROVADO**: a tela Modelos mostra "esperado 1,7 GB,
  em disco 1,7 GB (ativo)" e "esperado 4,6 GB, em disco 4,6 GB";
  modelo fora do catálogo (cópia de prova) mostra só o disco:
  `aceite/provas/a1-modelos-tamanhos.png`.
- **Excluir (A1-a) PROVADO de ponta a ponta**: cópia de prova
  `ZZProva134.gguf` (+`.info`) plantada na prateleira → selecionada →
  [Excluir o selecionado] arma **[Confirmar exclusão?]**
  (`aceite/provas/a1-excluir-armado.png`) → confirmada → some da lista
  (`aceite/provas/a1-excluido-da-lista.png`) e o `ls` da prateleira
  confirma `.gguf` e `.gguf.info` apagados do disco. Excluir é do
  modelo SELECIONADO (a lista do motor não tem botão por linha) e tem
  confirmação em dois toques — decisão registrada no relato da frente.
- **Banner (A1-c) PROVADO no ciclo completo**: com o servidor no ar,
  `kill` no llama-server no meio de um turno → o app cai no fallback e
  mostra o banner **"O modelo não subiu nesta máquina; o que aparece
  vem marcado como trecho das suas notas - não é resposta gerada."**
  sobre os trechos (`aceite/provas/a1-banner-ligado-fallback.png`) →
  [Tentar de novo] recarrega o modelo e o banner some já aí
  (`aceite/provas/a1-retry-limpou-banner.png`) → pergunta nova gera
  resposta REAL ("Olá! Sou um robo marinheiro...", contexto 473
  tokens, medidor de tok/s atualizado) **sem banner nenhum** na tela
  (`aceite/provas/a1-banner-apagado-resposta-real.png`). No
  comportamento antigo, era exatamente aí que o banner ficava pendurado
  sobre a resposta gerada (sessão real do dono, 2026-12-06).

## Aplicação no guest e regressões

- Fixture `repo-b134` no rig (cópia da b133 + arquivos da v30),
  servida em http:8081; hashes conferidos servido × staging.
- Pelo shell serial, o fluxo real: `atualizar verificar` →
  "Atualizacao disponivel: manifesto 30 (apps: 9.3.32 -> 9.3.33;
  motor: 9.16 -> 9.17)" (a cadeia 29.5 → 30 fecha no passo +0,5/+1) →
  `atualizar` → `reiniciar` → boot aplica → `atualizar verificar` =
  "sistema atualizado, nada de novo". `--versao` no guest: 9.17.
- Regressões vistas no guest: login no greeter, desktop Luna (ícones,
  menu Iniciar de duas colunas — `aceite/provas/regressao-menu-luna.png`),
  **Todos os programas abre sem crash** (a correção da build133 viva),
  app da IA inteiro (conversa, Modelos, Biblioteca de botões), xterms,
  desligamento pelo fluxo da GUI (Energia → Desligar → Confirmar; o
  QEMU encerrou sozinho, nunca morto à força).
- Staging final em `github-ota/v30/`: manifesto v30 sha256
  `52dae4f4555d5ae9a8c5b3292b5e57ec6ba80537873f720dbe5640ca33bf1769`
  (assinatura verificada com a chave pública no empacotamento);
  motor-9.17.tar.gz `e09a0ceb…` (169.591 B); apps-9.3.33.tar.gz
  `5611afa9…` (130.931 B); shell/desktop/servicos byte-exatos da v29.5
  (assert de sha256 no empacotador); walk link `manifesto-29.5.json`
  byte-exato (`b6365541…`). **Publicação NÃO feita** — é o passo da
  conversa principal.

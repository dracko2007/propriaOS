# M — RELATO DA FRENTE MOTOR (build134) — MOTOR 9.16 → 9.17

Arquivo trabalhado: `build134/comp-motor/propria.c` (4.359 → 4.716
linhas; a build133 NÃO foi tocada). `--versao` imprime
`Propria 9.17 (motor nativo em C)`. Bloco de changelog v9.17 no
cabeçalho, no estilo dos anteriores. **Builtins: 82 = 81 + `dica`**
(extração mecânica dos `strcmp(nome, ...)` — a única diferença é
`dica`); nenhuma assinatura mudou.

## M1 — fim do piscar (buffer duplo + disciplina)

- **`gui_desenhar_rotulos(j)`**: a camada inteira (decorações
  7–11, realce da área 6, rótulos 1) é renderizada num **Pixmap
  do tamanho da janela** e mostrada com **um `XCopyArea`** no fim.
  O pixmap nasce pré-preenchido com o fundo real da janela: para
  reproduzir EXATAMENTE a imagem final de antes, `GuiJanela`
  ganhou `fundo`/`larg`/`alt`, gravados em `janela()` na criação
  (o fundo é o pixel `gui_cor_fundo` daquele instante — o
  `background_pixel` da `XCreateSimpleWindow`; `tema()` só troca
  a paleta dos elementos seguintes). Se o pixmap falhar, cai no
  desenho direto antigo. Todos os chamadores (Expose, hover,
  press/release de área, `mudar_texto`, `cartao`,
  `barra_progresso`) ganham o comportamento atômico sem mudar de
  assinatura.
- **`gui_desenhar_botao` / `gui_desenhar_campo` /
  `gui_desenhar_lista`**: mesmo tratamento na janela do widget
  (Pixmap do tamanho do widget → desenha → `XCopyArea` →
  `XFreePixmap`), inclusive o `return` do meio do ramo
  `botao_cor`, que copia antes de sair. O Xft funciona sobre o
  pixmap sem adaptação: `gui_texto/gui_texto_hex` criam o
  `XftDraw` a partir do Drawable recebido. A imagem (tipo 5)
  ficou fora, como pedido (é um `XPutImage` só).
- **Disciplina (Enter/Leave)**: área_clique **sem**
  `tem_cor_fundo` não redesenha mais nada ao entrar/sair — o
  estado `hover` continua registrado, mas sem repaint. Com
  `cor_hover`, o redesenho (agora bufferizado) acontece como
  antes.
- **`mudar_texto` em rótulo**: removido o `XFillRectangle` que
  apagava o texto antigo direto na janela (era o gesto do piscar
  do relógio da barra, a cada segundo). O redesenho bufferizado
  repinta a janela inteira a partir do fundo e cobre a área do
  texto antigo. Nenhum outro caminho dependia daquele apagamento
  (conferido: era o único `XFillRectangle` de "limpeza" sobre a
  janela do pai fora dos desenhos).
- **`mudar_progresso`**: passou a chamar `gui_desenhar_rotulos(j)`
  (via bufferizada, barra incluída) em vez de
  `gui_desenhar_barra(j->xwin, w)` direto.

## M2 — cursor de mão

- `#include <X11/cursorfont.h>` novo. `gui_abrir` cria uma vez
  `gui_cursor_mao` (`XC_hand2`) e `gui_cursor_texto` (`XC_xterm`).
- Aplicados com `XDefineCursor` na criação: tipo 2 (botão e
  botao_cor) → mão; tipo 4 (lista) → mão; tipo 3 (campo) →
  xterm; tipo 5 (imagem) → mão **só quando tem callback**. A
  área_clique (tipo 6, janela InputOnly) recebe a mão via
  `CWCursor` nos atributos de criação. Janela principal e
  demais elementos: cursor padrão, nada definido.

## M3 — balão de legenda, builtin nova `dica(elemento, texto)`

- `GuiWidget` ganhou `char *dica` (str_alloc; NULL = sem dica).
  `dica()` segue o padrão das builtins de GUI
  (`gui_pegar_widget`, `die` com "dica() espera 2 argumentos:
  elemento, texto"); texto vazio **limpa** a dica. A dica antiga
  é liberada na troca e a dica é liberada no `gui_destruir`,
  no padrão dos outros campos str_alloc do widget.
- Máscaras: Enter/Leave tornados **incondicionais** no botão
  (antes só `botao_cor` os recebia) e **adicionados** em campo
  (3), lista (4) e imagem (5). A área (6) já tinha.
- Máquina de estados: globais `gui_dica_alvo`, `gui_dica_desde`
  (ms, `gui_agora_ms`), `gui_dica_visivel`, posição do ponteiro
  do Enter (`x_root`/`y_root`) e a janela do balão
  (`gui_dica_win`, preguiçosa e reutilizada). Enter em elemento
  COM dica registra alvo+instante+posição; Leave do alvo,
  qualquer `ButtonPress`, qualquer `KeyPress` e a destruição da
  janela dona escondem (`XUnmapWindow`) e limpam o alvo.
- Laço `gui_laco`: a espera do `select()` considera o prazo
  (desde + 600 ms) quando há alvo e o balão não está visível; na
  passagem do laço, vencidos os 600 ms com o alvo válido, mostra.
  Mostrar: mede o texto (`gui_larg_texto` + ascent/descent),
  cria/redimensiona o balão como filha da raiz com
  `override_redirect`, fundo `#ffffe1` via `gui_cor`, borda de
  1 px em `gui_cor_borda`, texto `#202020` via `gui_texto_hex`,
  posição ponteiro + (12, 18) aparada à tela
  (`DisplayWidth/Height`). **Desenha ANTES de mapear** e sobe com
  `XMapRaised` — nasce pronto, sem flicker. Um Expose do balão
  redesenha o conteúdo.
- **Limitação registrada (também no código)**: no rótulo
  (tipo 1, sem janela própria) a `dica()` é aceita e guardada,
  mas o balão **não dispara** — quem segue o ponteiro é a janela
  do elemento, e o pai não gera Enter/Leave por rótulo.

## M4 — contenção (auditoria 2026-12-06, área 1, itens 1–3)

1. **Rede nos callbacks**: nova `gui_chamar_seguro(GuiWidget *w,
   Valor *arg, int linha)`, modelada no `gui_disparar_timer`
   (salva/empilha/`setjmp`/restaura), com a diferença pedida: ao
   capturar, **não desativa nada** — só registra
   `Aviso: erro no callback '<nome>': <erro>` no stderr e a vida
   segue. Substituídos todos os `chamar(...)` nus do despacho:
   ButtonPress dos tipos 2, 5 e 6, seleção da lista (4),
   ButtonRelease da área (6), MotionNotify da área (6,
   arrastar) e o Enter (Return/KP_Enter) dentro de `gui_tecla`.
   O temporizador manteve a rede própria; o N_TENTAR não foi
   tocado além da trava. (A rede também tem guarda própria:
   com a pilha cheia, avisa e não chama — nunca escreve fora
   do array.)
2. **Trava da pilha (128)**: conferido por grep — só há três
   `setjmp` sobre `tratadores` (N_TENTAR, timer e a rede nova;
   o jmp_buf do JPEG é outra estrutura e não foi tocado). Nos
   dois pontos pedidos: em `N_TENTAR`, `salvo >= 128` faz
   `die(linha, "tentar/erro aninhado demais (limite de 128)")`
   — o `die()` desvia para o tratador vigente, ou seja, o
   estouro é **erro tratável** pela linguagem; em
   `gui_disparar_timer`, avisa no stderr e **não dispara**.
3. **`juntar()`**: ganhou aridade (`nargs != 2` →
   "juntar() espera 2 argumentos: lista, separador") e a
   checagem de tipo pedida (`args[0].t != V_LIST` →
   "juntar(): o primeiro argumento precisa ser uma lista").
   Os usos reais na árvore são todos de 2 argumentos com lista
   (conferido), nada quebra.

## Compilação — no notebook dele (regra permanente)

- Chroot musl Alpine 3.21.3 de `/home/shiokawa/build133-f4/alpine`
  (o mesmo da F4/build133), trabalho da build134 bindado em
  `/root/trabalho` (cópia por rsync/Tailscale de
  `linguagem-propria/` + `comp-motor` da build134), pacotes da
  receita do 9.16 (com `libxext-dev`), `compilar.sh` limpo:
  **nenhum warning** no log; `--versao` =
  `Propria 9.17 (motor nativo em C)`.
- Binário: ELF 64-bit PIE **musl dinâmico** (o formato de
  sempre), 179.936 B, BuildID
  `5f6ab20cbf0ae5c341c813ebbae50c6f8e6245f9`,
  **sha256 `6bb6c2cef8b8a4027b45233719c781df164e14c803399778dfbe99d98840c175`**
  (conferido no notebook e nesta VM após o retorno).
  Baseline x86-64-v3: `%zmm` 0, opmask `%k` 0, AVX-512 0, até
  `%ymm` 0.
- Um tropeço no caminho, registrado: a primeira compilação
  falhou (`'agora' undeclared` no laço — a variável do bloco dos
  timers não cobre o ponto da dica) e o `| tee` do script de
  build mascarou o erro (o binário velho passou pelo `ldd`).
  Corrigidos a fonte (instante próprio `agora_d`) e o script
  (sem pipe), e a compilação refeita do zero com o binário
  apagado antes — o resultado acima é dessa segunda build.
- Montagens do chroot desfeitas ao fim. Nenhum QEMU foi tocado.

## Suítes — dentro do chroot, com fonte/binário 9.17 em `motor-c/`

| Suíte | Resultado |
|---|---|
| Linguagem (`testar.py --motor=c`) | **12/12** |
| Ponte (`testar-ponte.py`) | **4/4** |
| Compilado (`testar-compilado.py --musl`) | **12/12** |

## Sondas — em `build134/comp-motor/sondas/`, no host do notebook

Binários musl rodados pelo loader do chroot (padrão da
auditoria); S1 sob Xvfb com clique sintético (xdotool,
janela localizada pelo título e clique no centro do botão).

- **S1 clique com erro** (`S1-clique-com-erro.propria`): botão
  cujo callback faz `mudar_texto(99999, "x")`; temporizador
  fecha em 800 ms.
  - **9.17**: stderr `Aviso: erro no callback 'ao_clicar': linha 18: mudar_texto(): elemento invalido ou de janela ja fechada`, stdout `sobreviveu`, **exit 0**. ✓
  - **Controle 9.16**: stderr `Erro: linha 18: ...`, stdout
    vazio, **exit 1** (o processo morreu no clique). ✓ contraste
- **S2 tentar aninhado** (`S2-tentar-aninhado.propria`):
  recursão que abre um `tentar` por nível.
  - **9.17**: `capturado: linha 15: tentar/erro aninhado demais (limite de 128)` + `sobreviveu`, **exit 0**. ✓
  - **Controle 9.16**: **SIGSEGV, exit 139**. ✓ contraste
- **S3 juntar** (`S3-juntar.propria`):
  `tentar { mostre juntar("nao-lista", "-") } erro { mostre "capturado" }`.
  - **9.17**: `capturado` (+ `fim`), **exit 0**. ✓
  - **Controle 9.16**: **SIGSEGV, exit 139**. ✓ contraste
- **S4 parse**: todos os `.propria` das árvores — comp-apps da
  build134 + comp-desktop da build133 + testes/sondas do
  comp-motor — com o motor novo, pelo oráculo
  `PROPRIA_LIMITE_PASSOS=0` (o parse da árvore inteira precede
  a execução; com o limite em 0 a execução morre na 1ª instrução,
  logo esse erro — ou saída 0 — equivale a parse OK; qualquer
  outro erro seria de parse/lexer): **28/28 parse OK, 0 erros**.

## Ressalvas

- O aceite visual (piscar sob carga, foto do cursor de mão e do
  balão após 600 ms) é do coordenador no guest — esta frente
  provou compilação, suítes e as 4 sondas, não a foto.
- A dica em rótulo (tipo 1) fica guardada mas não dispara
  (limitação de desenho, registrada acima e no código).
- Na S1, a primeira tentativa de clique (coordenada fixa após
  `sleep 1`) errou a janela de 800 ms do temporizador nos DOIS
  motores (ambos saíram 0 sem aviso) — descartada; a prova
  válida é a segunda, com a janela localizada pelo título e o
  clique imediato, que produziu o contraste 0×1 acima.

## Resumo (6 linhas)

1. Motor 9.17 pronto em `build134/comp-motor/` (fonte + binário musl, sha256 `6bb6c2ce…c175`), compilado no notebook via chroot Alpine, sem warnings; nada publicado.
2. M1: rótulos/botão/campo/lista desenham em pixmap com um `XCopyArea`; área sem cor_hover não repinta no hover; `mudar_texto`/`mudar_progresso` pela via bufferizada — o piscar perde as três causas.
3. M2+M3: cursor de mão/xterm aplicado na criação dos elementos e builtin nova `dica(elemento, texto)` (82 builtins = 81 + dica) com balão `#ffffe1` após 600 ms, desenhado antes de mapear.
4. M4: callbacks de evento sob a rede `gui_chamar_seguro` (erro vira aviso, app vive), pilha de tratadores travada em 128 (estouro tratável no `tentar`, aviso no timer) e `juntar()` com aridade+tipo conferidos.
5. Provas: suítes 12/12, 4/4 e 12/12; sondas S1–S3 com o comportamento novo no 9.17 e o defeito reproduzido no controle 9.16 (exit 1 na S1; SIGSEGV 139 na S2 e na S3); S4 parse 28/28.
6. Ressalva única de desenho: a dica em rótulo (tipo 1) é guardada mas não dispara, porque o rótulo não tem janela própria para seguir o ponteiro.

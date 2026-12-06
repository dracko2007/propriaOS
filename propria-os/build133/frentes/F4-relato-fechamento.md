# F4 — RELATO DE FECHAMENTO (build133, dupla F4) — MOTOR 9.15 + ALFA

Executor de fechamento, sobre a fonte 9.15 APROVADA pelo revisor
(`F4-revisao.md`). **Nada foi publicado.** O guest do rig NÃO foi
usado (segue com a build132, VM `a132` rodando, intocada).

## 1. O que entrou neste fechamento

### 1.1 Correção do ALFA — exatamente o §4.2 do F4-revisao
Princípio cumprido: o alfa viaja até o desenho; a composição é
contra o que está de fato atrás do widget, na hora de desenhar.

**Diff função a função** (tudo em `build133/comp-motor/propria.c`,
4.178 → 4.352 linhas; a parte da truncagem já era do 9.15 aprovado):

- **Cabeçalho/includes:** `#include <X11/extensions/Xrender.h>`
  novo; bloco de changelog v9.15 ampliado com o alfa (registrado:
  o alfa entra no MESMO 9.15 — o 9.15 nunca saiu desta casa, logo
  NÃO é 9.16). `--versao` segue `Propria 9.15 (motor nativo em C)`.
- **`GuiWidget`:** campos novos só do tipo 5 — `img_argb`,
  `img_pixmap`, `img_pic`, `img_win_pic`, `img_cmap`, `img_vis`
  (recursos do degrau A; zerados pelo `memset` de sempre).
- **`gui_png_decod`:** parou de misturar. Sai a mistura pixel a
  pixel contra `gui_fundo_r/g/b` e o buffer RGB de 3 bytes; o
  buffer de saída é **RGBA reto, 4 bytes/px** (`malloc(w*h*4)`,
  `memcpy` da linha RGBA crua da libpng). `png_set_add_alpha`
  mantido (a=0xff onde o PNG não tem alfa).
- **`gui_jpeg_decod`:** mesmo formato de saída — decodifica para
  uma linha RGB temporária e expande para RGBA com **a=255** em
  todo pixel. (Nota menor: num erro fatal da libjpeg no meio da
  leitura, essa linha temporária vaza antes do `longjmp` — caminho
  de erro que encerra o carregamento, sem efeito cumulativo.)
- **`gui_carregar_rgb`:** sem mudança de assinatura; propaga o
  RGBA (stride 4) ao único consumidor, a `imagem()` — comentário
  atualizado (o nome histórico ficou).
- **`gui_visual_argb` (nova, interna):** procura visual de
  profundidade 32, TrueColor, cujo `XRenderPictFormat` tem
  `alphaMask` ≠ 0 (`XGetVisualInfo` + `XRenderFindVisualFormat`);
  devolve também um colormap novo para esse visual. NULL ⇒ degrau B.
- **`imagem()` — escala:** vizinho-mais-próximo idêntico, mesmos
  índices — só carrega o 4º byte junto (stride 3 → 4). O buffer
  guardado NÃO é pré-multiplicado.
  - **Degrau A:** monta um `XImage` de 32 bits no visual ARGB com
    os pixels **pré-multiplicados** (`canal' = canal·a/255`,
    palavra `(a<<24)|(r'<<16)|(g'<<8)|b'`), `XPutImage` num
    pixmap de 32 bits, `Picture` da imagem via
    `XRenderFindStandardFormat(PictStandardARGB32)`; a
    janela-filha nasce com `XCreateWindow` nesse visual
    (colormap próprio, `background_pixel = 0`, borda 0).
  - **Degrau B (fallback):** sem visual de 32 bits (ou se qualquer
    peça do degrau A falhar), EXATAMENTE o caminho de hoje — a
    mistura contra `gui_fundo_*` agora acontece na escala, com o
    mesmo resultado por pixel da mistura na carga de antes, e
    `XImage`/`XPutImage` opaco na profundidade padrão.
- **`gui_desenhar_imagem`:** degrau A ⇒ cria (uma vez, cache no
  widget) a `Picture` da janela-filha no formato do visual ARGB e
  faz `XRenderComposite(PictOpOver, img_pic, None, img_win_pic,
  0,0,0,0, 0,0,larg,alt)`; degrau B ⇒ o `XPutImage` de sempre.
- **`gui_destruir`:** libera, na ordem inversa, `img_win_pic`,
  `img_pic` (`XRenderFreePicture`), `img_pixmap`
  (`XFreePixmap`) e `img_cmap` (`XFreeColormap`).
- **`tema()`:** `gui_fundo_r/g/b` segue existindo e atualizado,
  mas agora só o degrau B o lê (comentário corrigido). Nenhum
  outro widget foi tocado; geometria/cliques/Expose da imagem
  são os mesmos.
- **NÃO entrou:** o degrau de máscara XShape (plano B do §4.2.3)
  — só é decidido se a FOTO do guest reprovar o degrau A no
  aceite consolidado. Sem `-lXext` novo: o `compilar.sh` é o de
  sempre e já tinha `-lXrender`.

**Regressão zero (por construção):** em `PictOpOver` com a=255,
`canal' = canal` — PNG opaco e JPEG saem bit a bit iguais aos de
hoje; no degrau B, idem pela mesma aritmética de mistura de antes.

**Builtins:** extração mecânica dos `strcmp(nome, "...")` —
**81 no 9.14 = 81 no 9.15 final, conjuntos idênticos.** Nenhuma
builtin nova, nenhuma removida.

### 1.2 Blindagem da ressalva latente (§1.6 do revisor)
`gui_truncar_larg`: NULL passa a ter UM sentido só ("já cabe").
Se o texto não cabe e `larg_max` não comporta nem o "…"
(**inclui `larg_max ≤ 0`**, hoje inalcançável pela trava de 40 px
de `lista()`), o helper devolve uma cópia VAZIA (`str_alloc(0)`)
— o chamador desenha "" em vez do texto integral, que era o
contrário do pretendido. Guarda simples, registrada no código.

## 2. Compilação — NO NOTEBOOK DELE (regra permanente)
- Host Debian sem headers de desenvolvimento ⇒ usado o padrão
  das rodadas anteriores: **chroot Alpine 3.21.3 (musl)** montado
  no notebook em `/home/shiokawa/build133-f4/alpine/`, trabalho
  bindado em `/root/trabalho` (árvore da linguagem + comp-motor
  copiados por rsync/Tailscale). Pacotes: `build-base pkgconf
  python3 libx11-dev libxft-dev libxrender-dev fontconfig-dev
  freetype-dev libpng-dev libjpeg-turbo-dev openssl-dev`.
  Montagens desfeitas ao fim; a árvore fica no notebook para o
  aceite consolidado.
- `compilar.sh` limpo, sem warnings novos: `./propria-c --versao`
  ⇒ **`Propria 9.15 (motor nativo em C)`**.
- **Binário entregue** (`build133/comp-motor/propria-c`,
  175.416 B): ELF 64-bit PIE, **musl** — interpretador
  `/lib/ld-musl-x86_64.so.1`, BuildID
  `03c8d8eaf629d858a71413a78a8a471babc69b41`,
  **sha256 `f4971106b6429898bb8d3fcbb4a049338d4b11ce6c7ed2d90461304c2a984085`**
  (conferido no notebook e nesta VM após o retorno).
- **Nota sobre "estático":** o binário é musl **dinâmico** —
  exatamente como o 9.14 entregue (`build129/comp-motor/.../
  propria-c`: mesmo formato, musl dinâmico PIE, verificado com
  `file`). A tentativa `-static` foi feita e falhou na raiz: o
  Alpine não fornece `libX11.a`/`libfontconfig.a`/`libpng.a`/
  `libjpeg.a` (nem pacotes `*-static` dessas libs existem no
  repositório 3.21) — só há `.so`. Fica o formato do 9.14, que é
  o que o pacote OTA carrega (com as libs em `usr/lib`).
- **Baseline x86-64-v3:** `objdump -d` do binário — instruções
  além do v3: **0** (registros `%zmm`: 0; máscaras opmask `%k`:
  0; menções AVX-512: 0; até `%ymm` deu 0).

## 3. Suítes — COMPLETAS, no notebook, dentro do chroot musl
Com a fonte/binário 9.15 instalados em `motor-c/` da árvore:

| Suíte | Resultado |
|---|---|
| Linguagem (`testar.py --motor=c`) | **12/12** |
| Ponte (`testar-ponte.py`) | **4/4** |
| Compilado (`testar-compilado.py --musl`) | **12/12** |

## 4. Preparado para o aceite consolidado no guest (supervisor)
NÃO rodado aqui (rig ocupado pela build132; instrução expressa):
- `comp-motor/teste-lista-longa.propria` (o de sempre, da F4):
  itens longos terminam em "…" antes da barra; clique no 1º item
  grava o texto INTEGRAL em `marcador-lista.txt`.
- `comp-motor/teste-icone-alfa.propria` + ativos na mesma pasta:
  `icone-alfa.png` (cantos 100% transparentes, círculo vermelho
  opaco, centro azul a=128), `icone-opaco.png`, `foto-teste.jpg`.
  A janela põe um **gradiente Luna `#3f8cf3 → #245edb`** sob os
  três, com `tema("#3a6ea5", …)` — a cor que o ≤9.14 misturava.
  Esperado no degrau A: cantos do ícone-alfa mostram o gradiente
  (sem quadrado `#3a6ea5`), centro semitransparente composto
  sobre o gradiente; opaco e JPEG idênticos à v28.5.
- Critério do §4.2.3 segue valendo: se a foto da bandeja/guest
  mostrar quadrado opaco mesmo no degrau A (IceWM sem
  compositor), o supervisor decide o plano B (máscara XShape).

## 5. Entregáveis
- `build133/comp-motor/propria.c` — fonte final 9.15 (truncagem
  aprovada + alfa §4.2 + blindagem §1.6).
- `build133/comp-motor/propria-c` — binário musl (sha acima).
- `build133/comp-motor/teste-icone-alfa.propria` +
  `icone-alfa.png`/`icone-opaco.png`/`foto-teste.jpg` — teste do
  alfa para o guest.
- `build133/comp-motor/teste-lista-longa.propria` — inalterado.
- Este relato. **Nada publicado** (nem OTA, nem GitHub).

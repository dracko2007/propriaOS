# F4 — REVISÃO independente do motor 9.15 (build133, dupla F4: executor × revisor)

Revisor: esta frente. Método: leitura do diff completo 9.14 → 9.15
(`~/workspace/linguagem-propria/motor-c/propria.c`, 4.123 linhas →
`build133/comp-motor/propria.c`, 4.178 linhas), releitura das funções
citadas no diagnóstico nos dois fontes, conferência do app citado
(`build131/comp-apps/.../ia_conversa.propria`) e `gcc -fsyntax-only`
local (leve, sem produzir binário — compilação/suítes/guest seguem
sendo do fechamento, no notebook, sob o supervisor). Nenhuma fonte do
executor foi editada por esta revisão. Guest do rig NÃO foi tocado
(build132 em curso; nenhum QEMU tocado/morto).

**Resumo: o 9.15 está APROVADO como fonte** — truncagem correta nos
casos reais, diagnóstico sustenta-se em cada função citada, nenhuma
builtin nova, `--versao` 9.15. Duas ressalvas NÃO-bloqueantes no
helper (§1.6 e §1.2) e a correção do alfa da F1 especificada no §4
para entrar junto no fechamento.

---

## 1. A truncagem do 9.15 (`gui_truncar_larg` + uso em `gui_desenhar_lista`)

Diff real conferido: são exatamente os 3 pontos declarados no relato —
(1) helper nova `gui_truncar_larg` (9.15, linhas 1791–1820), (2) o
trecho de desenho em `gui_desenhar_lista` (linhas 1854–1862), (3)
`--versao` + changelog no cabeçalho. Nada mais muda no arquivo.

### 1.1 Texto exatamente no limite — ✅ CONFERE
`if (gui_larg_texto(texto) <= larg_max) return NULL;` — no limite
exato (e abaixo dele) devolve NULL e o chamador desenha o item
original, sem "…". No chamador, `larg_max = larg_util - 12` e o texto
começa em x=6, logo o fim do texto fica em ≤ `larg_util - 6`: dentro
da faixa útil, com 6 px de folga até a faixa da barra/borda.

### 1.2 Texto acima do limite — ✅ CONFERE (com observação menor)
O laço acumula em `melhor` o maior prefixo cuja largura MEDIDA
(`gui_larg_texto`, a mesma função do desenho) cabe em
`alvo = larg_max - largura("…")`, e monta `prefixo + "…"`. Logo, pela
soma das medições, o resultado cabe em `larg_max`.
*Observação (não-bloqueante):* a garantia é pela soma
`larg(prefixo) + larg("…")`; a largura do string final concatenado
não é medida de novo (kerning entre o último caractere e o "…" pode,
em teoria, diferir ±1 px). A folga de 6 px até a faixa da barra
(§1.1) absorve isso na prática. Se o fechamento quiser a garantia
formal, basta medir `out` uma vez e, se passar, recuar um codepoint —
opcional, não exigido por esta revisão.

### 1.3 UTF-8 multibyte no ponto de corte — ✅ CONFERE
O laço avança por codepoints inteiros: o comprimento vem do byte
líder (1/2/3/4; byte de continuação ou inválido → 1) e `melhor` só é
atualizado DEPOIS de o codepoint inteiro caber — uma sequência válida
nunca é partida no corte, e o "…" (U+2026, `\xE2\x80\xA6`) é anexado
em fronteira limpa. Sequência truncada no FIM do texto de entrada é
limitada por `resta` (não lê além do fim).
*Ressalva de entrada inválida (não-bloqueante):* se o item já trouxer
UTF-8 malformado (sequência final incompleta), o trecho malformado é
copiado como está — o helper não piora nem corrige lixo pré-existente;
itens nascem de `fmt()` de textos da linguagem, sempre UTF-8 válido
nos apps reais.

### 1.4 Lista SEM barra de rolagem — ✅ CONFERE
`tem_barra = w->n_itens > vis` é recalculado a cada desenho e
`larg_util = tem_barra ? w->larg - 15 : w->larg`. Sem barra,
`larg_max = larg - 12` e o texto termina em ≤ `larg - 6`, antes da
borda (desenhada em `larg - 1`). Com barra, termina em ≤
`larg - 15 - 6 = larg - 21`, e o trilho começa em `bx = larg - 13`:
sobram 8 px limpos entre o fim do texto (incl. "…") e o trilho.

### 1.5 Item vazio — ✅ CONFERE
`gui_larg_texto("") = 0 <= larg_max` → NULL → desenha o original
(vazio). Sem alocação, sem "…" espúrio. Item NULL não é alcançável:
`w->itens[]` nasce de `fmt()` em `lista()`/`adicionar_item()`.

### 1.6 Largura muito pequena — ⚠️ CONFERE no uso real / NÃO CONFERE latente no helper isolado (não-bloqueante)
- **No uso real, seguro:** `lista()` força `w->larg >= 40` na criação
  (9.14 linha 3757), logo `larg_util >= 25` e `larg_max >= 13` em
  qualquer lista existente — sempre > 0 e acima da largura típica do
  "…" na fonte do motor.
- **Latente:** o helper usa NULL para dois sentidos ("já cabe" e
  "larg_max <= 0"); se um dia `larg_max <= 0` fosse alcançável, o
  chamador desenharia o texto INTEGRAL — o contrário do pretendido.
  E com `0 < larg_max < largura("…")`, o retorno é só "…", mais
  largo que `larg_max`. Hoje inalcançável pela trava de 40 px acima;
  fica registrado para o fechamento decidir se blinda
  (ex.: `larg_max < 1` → desenhar "" em vez do original). **Não é
  item de correção desta rodada.**

### 1.7 Memória e custo — ✅ CONFERE (com observação)
`str_alloc(melhor + 3)` aloca len+1 com NUL (definição linha 179);
cada `trecho` temporário é liberado com `valor_decref(v_str(...))`
no laço, e a cópia final é liberada pelo chamador após `gui_texto`.
Sem vazamento novo.
*Observação:* o laço mede o prefixo do zero a cada codepoint —
O(n²) em medições Xft por item, a cada redesenho. Para os textos
reais (nomes de modelo/arquivo, dezenas de caracteres) é irrelevante;
um item patológico de milhares de caracteres redesenharia devagar.
Aceitável; otimização (medição incremental por trecho de mesma
fonte) só se um dia aparecer item assim.

### 1.8 O item guardado continua integral para `valor()`/callbacks — ✅ CONFERE
O helper só LÊ `w->itens[idx]` e devolve cópia separada; o desenho
usa `vis ? vis : w->itens[idx]` sem escrever no widget. Prova nos
caminhos que consomem o item (inalterados no diff):
- `valor()` (9.14 linhas 3728–3731): devolve `xstrdup(w->itens[w->selecionado])`.
- Callback de clique (9.14 linhas 2301–2304): `xstrdup(w->itens[item])`.
O teste do executor (`teste-lista-longa.propria`, marcador com o
texto integral ao clicar) testa exatamente este contrato — a prova
visual dele é do fechamento (guest).

---

## 2. O diagnóstico se sustenta? — ✅ CONFERE, ponto a ponto

Re-lidas no fonte 9.14 (`~/workspace/linguagem-propria/motor-c/propria.c`):

- **Seleção redesenha SÓ a janela-filha da lista:** no
  `gui_despachar`, ButtonPress em widget tipo 4 (linhas 2287–2307):
  marca `w->selecionado`, chama `gui_desenhar_lista(w)`,
  `XFlush`, e só então o callback com cópia do item. A função
  `gui_desenhar_lista` (linhas 1774–1828) desenha exclusivamente em
  `w->xwin` (fundo, linhas, barra, borda da própria lista). Roda do
  mouse (botões 4/5): idem, sem callback. Nenhuma destruição/criação
  de janela em nenhum desses caminhos.
- **`selecionar_lista()` cirúrgico:** linhas 3777–3799 — ajusta
  `selecionado`/`rolagem` e, se mostrada, só `gui_desenhar_lista(w)`.
- **Expose não remonta:** linhas 2156–2164 — Expose de janela-mãe →
  só `gui_desenhar_rotulos(j)`; de widget tipo 4 → só
  `gui_desenhar_lista(w)`; tipo 5 → só a imagem.
- **Vertical correta:** `gui_desenhar_lista` desenha
  `vis = alt/fh` linhas a partir de `rolagem`
  (`i*fh + fh <= vis*fh <= alt`), cada glifo dentro da sua linha de
  `fh = ascent + descent + 6` px. Nenhum vazamento vertical.
- **Barra sobre o conteúdo (por desenho):** trilho em
  `bx = larg - 13` (11 px + polegar 9 px), desenhado DEPOIS do laço
  dos textos, por cima deles — com o texto sem limite, os dois
  disputavam os mesmos pixels. A geometria da barra não muda no 9.15;
  o que muda é o texto parar antes dela (§1.4).
- **Pisca = app (evidência direta, re-conferida por esta revisão):**
  em `build131/comp-apps/opt/propria/apps/ia_conversa.propria`,
  `ao_mod_sel` (linha 1745) e `ao_sug_sel` (linha 1757) terminam com
  `acao = "atualizar"; fechar(jan)` — o padrão que destrói e remonta
  a janela inteira, exatamente como o diagnóstico descreve (mesmo
  padrão em `ao_proc_sel`/`ao_bib_sel`).

**Veredito do §2: o diagnóstico está correto nas três atribuições —
pisca 100% app (F3), atropelo 100% motor (F4/9.15), barra por desenho
mitigada pela truncagem.**

---

## 3. Builtins novas e `--versao` — ✅ CONFERE

- Extração mecânica de todos os `strcmp(nome, "...")` dos dois
  fontes: **81 nomes em cada um, conjuntos idênticos** — nenhuma
  builtin nova, nenhuma removida. Logo, nada de recusa por nome no
  modo compilado (não há nome novo para recusar).
- `--versao`: o 9.15 imprime `Propria 9.15 (motor nativo em C)`
  (única ocorrência de "9.15" como versão; "9.14" não resta na
  string de versão).
- `gcc -fsyntax-only -std=gnu11 -Wall` (cflags Xft/fontconfig/
  freetype) refeito por esta revisão sobre o fonte entregue:
  **exit 0, sem warnings** — bate com o relato do executor.

---

## 4. Defeito do ALFA (achado da F1) — mecanismo ✅ CONFERE + correção ESPECIFICADA

### 4.1 Mecanismo confirmado no fonte 9.14 (= 9.15, trecho intocado pelo diff)
`gui_png_decod` (9.14 linhas 1834–1890):
- `png_set_add_alpha(..., 0xff, PNG_FILLER_AFTER)` garante canal alfa;
- a mistura acontece **na decodificação, pixel a pixel, contra o RGB
  do fundo do TEMA**: `buf = (canal*a + gui_fundo_{r,g,b}*(255-a))/255`
  (linhas 1871–1873), e o buffer de saída é **RGB de 3 bytes — o alfa
  é descartado ali**.
- `gui_fundo_r/g/b` nasce `(30,58,76)` (#1e3a4c) e é atualizado por
  `tema()` a partir do 1º argumento (linhas 3350–3357). No Luna,
  `tema("#3a6ea5", ...)` (desktop_sessao.propria linha 3040 da árvore
  build133) → todo pixel transparente/semitransparente de ícone vira
  uma mistura com **#3a6ea5 sólido**.
- A jusante não há alfa em lugar nenhum: `imagem()` escala o RGB
  para um `XImage` na profundidade padrão e faz `XPutPixel` opaco
  (linhas 3663–3672); a janela-filha da imagem nasce com fundo
  `gui_cor_fundo` (linha 3683); `gui_desenhar_imagem` é um
  `XPutImage` do retângulo inteiro (linhas 1940–1943). Não há
  XRender, máscara nem picture em todo o motor (grep: zero usos de
  composição com alfa).
- A barra do Luna é um **gradiente** `#3f8cf3 → #245edb`
  (desktop linha 3076): nenhum pixel dela é #3a6ea5, logo o quadrado
  pré-misturado aparece inteiro sobre o gradiente — exatamente o
  sintoma da F1 (§4.4 do relato dela). E como a mistura é no CARGAmento,
  contra uma cor só, **nenhuma** cor de tema pode estar certa em todos
  os lugares (menu branco/azul-claro, pop-ups, gradiente): a F1 está
  certa em dizer que não há correção no `.propria`.

A aritmética da mistura em si está correta (é um *over* bem formado);
o defeito é **onde e quando**: fundo errado (sólido do tema ≠ fundo
real sob o widget, que varia por pixel no gradiente) e cedo demais
(na carga, antes de existir contexto de desenho), com descarte do
alfa que impediria compor depois.

### 4.2 Correção mínima ESPECIFICADA (para o fechamento: 9.15 + alfa juntos)

Princípio: **o alfa viaja até o desenho; a composição é contra o que
estiver de fato atrás do widget, na hora de desenhar. Ícone opaco
(a=255) e JPEG têm de sair bit a bit iguais aos de hoje.**

1. **Decodificação (`gui_png_decod`):** parar de misturar. Buffer de
   saída passa a **RGBA, 4 bytes/px**, copiando `linha[x*4+0..3]`
   crus. `gui_carregar_rgb` propaga o formato (parâmetro/stride);
   `gui_jpeg_decod` devolve o mesmo RGBA com **a=255** em todo pixel.
   `gui_fundo_r/g/b` deixa de ser lido na decodificação (pode ficar
   para compatibilidade, sem uso novo).
2. **Escala (`imagem()`):** o vizinho-mais-próximo atual, sem mudança
   de índices — só carrega o 4º byte junto. Nada de pré-multiplicar
   no buffer guardado: guarda-se RGBA **reto** (não-premultiplicado)
   para a composição ser feita uma única vez, no passo 3.
3. **Apresentação (dois degraus, nesta ordem):**
   - **Degrau A — XRender/ARGB (preferido; `-lXrender` JÁ está no
     `compilar.sh`):** se o servidor oferecer visual ARGB de 32 bits
     (`XRenderFindVisualFormat` sobre visual depth-32), a janela-filha
     da imagem nasce nesse visual (com colormap próprio e
     `background_pixel = 0`), o widget guarda um `Picture` da imagem
     escalada em pixmap de 32 bits com pixels **pré-multiplicados**
     na construção (`r' = r*a/255` etc., formato
     `PictStandardARGB32`), e `gui_desenhar_imagem` vira
     `XRenderComposite(PictOpOver, pic_img, None, pic_janela, ...)`
     sobre o fundo transparente da própria janela — o servidor compõe
     contra o gradiente real da barra/mãe atrás dela.
   - **Degrau B — fallback sem ARGB:** se não houver visual de
     32 bits, manter EXATAMENTE o caminho de hoje (mistura contra
     `gui_fundo_*` + `XPutImage` opaco). Nenhuma regressão onde o
     alfa de verdade não é possível.
   - **Critério de aceite do degrau A no guest:** a foto da bandeja
     Luna é a prova. Se no ambiente real (IceWM sem compositor) a
     janela ARGB não deixar o gradiente aparecer, o degrau A é
     reprovado PELA FOTO e entra o **plano B**: máscara de forma
     (XShape, `XShapeCombineMask` com bitmap de `a >= 128`) na
     janela-filha — transparência 1-bit, interior do ícone com a cor
     crua (sem mistura), exterior mostrando o fundo real; exige
     `-lXext` no `compilar.sh` e `libxext` no chroot musl (verificar
     no fechamento). A decisão A×B é do supervisor, com a foto na mão.
4. **O que NÃO muda:** geometria/cliques/Expose da imagem (a janela-
   filha e o callback seguem os mesmos); JPEG e PNG opaco produzem
   os mesmos pixels de hoje (em *over* com a=255, `r' = r`); nenhum
   outro widget é tocado; nenhuma builtin nova (a correção é toda
   interna a `gui_png_decod`/`gui_carregar_rgb`/`imagem()`/
   `gui_desenhar_imagem`).
5. **Testes que o fechamento roda junto:** suítes 12/12, 4/4, 12/12;
   no guest limpo: (i) bandeja Luna sem quadrados sobre o gradiente,
   (ii) ícone de menu sobre fundo branco sem quadrado azul,
   (iii) um PNG opaco e um JPEG com foto lado a lado com a v28.5
   (regressão zero), (iv) o teste da F4
   (`teste-lista-longa.propria`) na mesma sessão.

---

## 5. Vereditos finais

| Item | Veredito |
|---|---|
| Truncagem: limite exato, multibyte, sem barra, vazio | ✅ CONFERE |
| Truncagem: garantia de cabimento | ✅ CONFERE (obs. kerning §1.2, absorvida pela folga) |
| Truncagem: largura muito pequena | ⚠️ CONFERE no uso real (trava de 40 px); latente no helper (§1.6) — não-bloqueante |
| Item integral p/ `valor()`/callback | ✅ CONFERE |
| Diagnóstico: seleção só redesenha a filha | ✅ CONFERE |
| Diagnóstico: vertical correta; barra por desenho | ✅ CONFERE |
| Diagnóstico: pisca = app (F3) | ✅ CONFERE (evidência direta no app) |
| Nenhuma builtin nova (81 = 81) | ✅ CONFERE |
| `--versao` = 9.15; sintaxe limpa | ✅ CONFERE |
| Alfa (F1): mecanismo no `gui_png_decod` | ✅ CONFERE — correção especificada no §4.2 p/ o fechamento |

**Nenhum item de correção devolvido ao executor da F4.** Pendências
que já eram do fechamento (não desta revisão): compilação musl e de
desenvolvimento no notebook, suítes 12/12 · 4/4 · 12/12 e prova no
guest limpo — agora incluindo a correção do alfa do §4.2 no mesmo
motor, sob coordenação do supervisor.

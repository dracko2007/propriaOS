# F4 — Diagnóstico cedo: pisca da tela Modelos e atropelo de textos de lista
## Motor investigado: 9.14 — `~/workspace/linguagem-propria/motor-c/propria.c` (4.123 linhas)
## App conferido: `ia_conversa.propria` (cópia build131/comp-apps, a vigente na v28.5)

# VEREDITO RESUMIDO (para a F3 agir já)

| Sintoma | Dono da causa | Nível da correção |
|---|---|---|
| **Tela Modelos pisca INTEIRA a cada seleção** | **100% APP** | **F3, no app IA** — o motor NÃO remonta nada na seleção |
| **Texto de item de lista encavalando a barra de rolagem / a borda direita** | **MOTOR 9.14** | **F4, no motor → 9.15** (clipping de desenho, ver §3) |
| Barra de rolagem sobre a área de conteúdo | Motor, por desenho (ver §4) | F4 mitiga no 9.15 ao respeitar a faixa da barra no texto |

A F3 **não** deve esperar o motor para acabar com o pisca: a correção do pisca é dela,
no padrão de callback do app. O motor entra só no atropelo horizontal do texto.

---

# 1. (a) O que o MOTOR faz quando um item de `lista` é selecionado — NÃO remonta

Em `gui_despachar()`, ramo `ButtonPress` sobre widget tipo 4 (`lista`), propria.c:2228-2255 aprox.:

```c
w->selecionado = item;
gui_desenhar_lista(w);          // redesenha SÓ a janela-filha da lista
XFlush(gui_dpy);
if (w->callback) chamar(w->callback, &arg, 1, w->env_cb, linha);
```

- `gui_desenhar_lista(w)` (propria.c:1774) desenha **exclusivamente dentro da
  janela-filha daquela lista** (`w->xwin`, coordenadas 0,0..larg,alt): fundo da
  lista, linhas visíveis, barra, borda. Não toca na janela-mãe, não destrói
  janela nenhuma, não recria widget nenhum.
- A roda do mouse (botões 4/5) faz o mesmo: só `gui_desenhar_lista(w)` se a
  rolagem mudou — sem callback sequer.
- `Expose` da janela-mãe chama só `gui_desenhar_rotulos(j)` (fundos + rótulos
  tipo 1); `Expose` de uma lista chama só `gui_desenhar_lista(w)`. Nenhum
  caminho de Expose remonta a tela.

**Conclusão (a): no motor, selecionar NÃO redesenha a janela inteira nem
remonta coisa alguma — redesenha só a lista, uma vez, antes do callback.**

# 2. (d) Quem reconstrói a tela é o CALLBACK DO APP — evidência

`selecionar_lista()` (propria.c:3777-3794) também é cirúrgico: marca
`w->selecionado`, ajusta `w->rolagem` para o item ficar visível e, se a janela
está mostrada, chama **só** `gui_desenhar_lista(w)`. Foi criado na v9.13
(build126, Frente 9) exatamente para o app NÃO precisar remontar para mostrar
a seleção. O motor já oferece a ferramenta anti-pisca desde a 9.13.

No app, porém, os callbacks de seleção da tela Modelos fazem o oposto
(`ia_conversa.propria`, build131):

```propria
funcao ao_mod_sel(item) { ... mod_sel = i ...; acao = "atualizar"; fechar(jan) }
funcao ao_sug_sel(item) { ... sug_sel = i ...; acao = "atualizar"; fechar(jan) }
```

`fechar(jan)` com a janela mostrada marca `fechar_pedido`; o laço de
`mostrar()` termina; `gui_destruir()` destrói a janela-mãe **e todas as
filhas**; o laço principal do app (`enquanto nao sair { montar(); mostrar(jan) }`)
chama `montar()` → `montar_modelos()` → `cabecalho()` → `janela(...)` NOVA, e
recria **todos** os widgets (rótulos, as duas listas, botões, áreas de clique,
temporizadores) do zero. É essa destruição+recriação integral — janela some e
reaparece — que o dono vê como "a tela pisca inteira a cada seleção".

O mesmo padrão (`acao="atualizar"; fechar(jan)`) está em `ao_proc_sel`,
`ao_bib_sel` etc. — não é um acidente da Modelos, é o padrão do app.

### Por que o app remonta (contexto justo para a F3)
Depois da seleção, a Modelos precisa mostrar conteúdo NOVO que não existia na
montagem: o rótulo "Selecionado: …", o aviso de cabimento e, na lista de
sugeridos, o detalhe (link + nota quebrados em N rótulos). O motor não tem
builtin de remover/esconder widget, e rótulo só muda via `mudar_texto()` sobre
um id já criado. Ou seja: **com o vocabulário atual, ou o app pré-cria esses
rótulos vazios na montagem e os preenche com `mudar_texto()` (sem remontar),
ou remonta.** A F4 não vai inventar builtin nova para isto nesta rodada: a
correção do pisca cabe à F3 com o que já existe (`selecionar_lista` já destaca
a linha no lugar; `mudar_texto` atualiza rótulo existente no lugar). Se a F3
concluir que pré-criar é inviável num ponto concreto, que o registre — aí sim
se discute builtin nova, com a recusa por nome no modo compilado.

# 3. (b) Clipping do texto da lista — DEFEITO DO MOTOR (raiz do atropelo)

`gui_desenhar_lista()` (propria.c:1774-1828 aprox.):

```c
int larg_util = tem_barra ? w->larg - 15 : w->larg;   // faixa útil calculada…
// …mas usada SÓ no preenchimento da linha selecionada:
XFillRectangle(..., 1, i*fh+1, larg_util-2, fh-1);
// o TEXTO é desenhado sem limite nenhum:
gui_texto(w->xwin, 6, i*fh + 3 + gui_ascent(), w->itens[idx]);
```

- **Não há clipping horizontal do texto**: nenhuma truncagem por largura
  medida (`gui_larg_texto` existe e é usado em botões/rótulos, mas não aqui),
  nenhum `XSetClipRectangles`, nenhum clip no `XftDraw` (`gui_texto_hex`
  cria o `XftDraw` sem clip). A string inteira é desenhada a partir de x=6.
- O único limite é a borda física da janela-filha: o servidor X corta o que
  passa de `w->larg`. Dentro da janela, o texto **atravessa a faixa da barra
  de rolagem e encosta na borda direita** — visualmente "atropela" o que está
  ao lado (barra/borda) e é cortado a seco no fim da janela, sem reticências.
- Na vertical o motor está correto: desenha só `vis = alt/fh` linhas a partir
  de `rolagem`; linha de lista não vaza para a linha de baixo nem para fora
  por baixo.
- Quando o atropelo aparece na Modelos: itens longos (rótulo + " - " +
  tamanho + " (ativo)"/" (ja na estante)") e, nas outras telas do mesmo app,
  nomes de arquivo .gguf / títulos de notas — qualquer item cuja largura
  medida passe de `larg-15`. Com janela estreita/maximização diferente, piora.

**Correção da F4 no motor 9.15 (só desenho, sem mudar contrato):**
em `gui_desenhar_lista()`, truncar o texto DESENHADO (o item guardado não
muda — `valor()` e o callback continuam recebendo o texto integral) para
caber em `larg_util - 12` px medidos com `gui_larg_texto()`, cortando em
fronteira UTF-8 e acrescentando "…" quando cortar. A barra e a borda passam a
ficar sempre limpas.

# 4. (c) A barra de rolagem é desenhada sobre a área de conteúdo?

Sim, por desenho da v9.9: a barra mora **dentro** da largura da lista
(trilho em `bx = larg-13`, 11 px, polegar 9 px), desenhada **depois** dos
textos, por cima deles, seguida da borda. Como o texto não respeitava
`larg_util` (§3), texto e barra disputavam os mesmos pixels — a barra pintava
por cima do meio/fim das linhas longas. Com a truncagem do 9.15, o texto para
antes da faixa da barra e a sobreposição some; a geometria da barra em si
(posição/tamanho do polegar) não muda.

# 5. O que a F3 faz com isto (nível certo de cada correção)

1. **Pisca = app.** Trocar o padrão dos callbacks de seleção da Modelos
   (`ao_mod_sel`/`ao_sug_sel`, e avaliar `ao_proc_sel`/`ao_bib_sel`) de
   `fechar(jan)`+remontagem para atualização no lugar: o destaque já é do
   motor (clique e `selecionar_lista` redesenham só a lista); os rótulos de
   detalhe/"Selecionado:"/aviso devem nascer pré-criados na montagem e ser
   preenchidos/limpos com `mudar_texto()`. Onde um detalhe tiver número
   variável de linhas, pré-criar o máximo e deixar as sobras vazias.
2. **Atropelo horizontal = motor 9.15 (F4).** A F3 não precisa truncar as
   linhas no app (e não deve: o item integral é o valor do callback). Pode
   deixar os textos como estão.
3. Nada neste diagnóstico pede builtin nova.

---
*Diagnóstico por leitura de código (motor 9.14 + app vigente), linhas
citadas da cópia em `~/workspace/linguagem-propria/motor-c/propria.c`.
A correção do §3 segue neste mesmo build133 em `comp-motor/` (motor 9.15)
com a suíte completa; o relato final fica em `F4-relato.md`.*

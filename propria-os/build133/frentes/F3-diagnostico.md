# F3 — Diagnóstico (Fase 1, SOMENTE LEITURA) — Tela Modelos sem atropelo

- **Data:** 2026-12-06 · **Árvore analisada:** `build131/comp-apps` (apps **9.3.27**), arquivo único da tela: `opt/propria/apps/ia_conversa.propria` (2663 linhas; `montar_modelos()` a partir da linha 2261).
- **Evidência do dono:** foto `captura-2026-12-06_13-10-38.png` (hardware real) — lida neste diagnóstico.
- **Portão de sequência:** `build132/NOTAS-132.md` e `build132/comp-apps` **ainda não existem** → Fase 2 (copiar árvore nova + corrigir) **não iniciada**, por regra. `build133/frentes/F4-diagnostico.md` **ainda não existe** → a combinação app×motor do pisca fica registrada como hipótese forte do lado do app (item 1) + ponto de conferência com a F4 (item 4).

---

## 1. O PISCA — causa raiz (lado do app, provada no código)

**Selecionar um modelo destrói e recria a janela inteira.** Os handlers de seleção da tela Modelos são:

```
funcao ao_mod_sel(item) { ... mod_sel = i ...; acao = "atualizar"; fechar(jan) }
funcao ao_sug_sel(item) { ... sug_sel = i ...; acao = "atualizar"; fechar(jan) }
```

(`ao_mod_sel`/`ao_sug_sel`, logo após o comentário "tela Modelos: selecoes e acoes", ~linhas 1745-1767.)

O laço principal é `enquanto nao sair { montar(); mostrar(jan); ... }`: `fechar(jan)` encerra `mostrar()`, o laço chama `montar()` → `montar_modelos()` → `cabecalho()` cria **uma janela nova** (`janela(...)`), com reposição em `jan_x/jan_y`, restauração de maximizado via ajudante externo, recriação de todos os widgets. É exatamente o sintoma da foto/queixa: *"toda vez que seleciono algo ele pisca, a tela some depois aparece novamente"*.

Agravantes, todos no caminho da seleção:

1. **Sem teste de "mudou?"** — clicar na linha **já selecionada** remonta igual. Não há `se i == mod_sel { retorne }`.
2. **`montar_modelos()` chama `ler_modelos()` a cada remontagem** (linha 2263), que executa `python3 ia.py modelos` (subprocesso + leitura da estante) — trabalho pesado entre o sumiço e o reaparecimento, alongando o vão escuro do pisca.
3. **O mesmo padrão se repete** em `ao_copiar_link`, nos avisos de `ao_usar_sel`/`ao_baixar_sel` e nas seleções das telas irmãs (`ao_proc_sel`, `ao_bib_sel`) — ou seja, é o padrão da casa neste app, não um deslize pontual. A correção da F3 é **só na tela Modelos** (regra da frente), sem quebrar o padrão das outras telas.
4. **Contraste com o que já existe no próprio app:** a conversa já sabe atualizar **sem remontar** — `avisar()` usa `mudar_texto(rot_aviso, ...)` no lugar ("avisar SEM remontar a janela", comentário da build125), o medidor usa `mudar_texto`/`barra_progresso`, e a seleção de texto usa o ajudante de banda sem fechar janela. Ou seja: **há primitiva de atualização no lugar**; a tela Modelos é que não a usa para seleção.

**O que a seleção realmente muda** (e que não exige janela nova): (a) o destaque na lista — a própria tela já chama `selecionar_lista(idl, mod_sel)` ao montar, primitiva que, se o motor aceitar sobre a lista viva, dispensa remontar; (b) o rótulo `Selecionado: ...` ao lado de [Usar o selecionado] — atualizável por `mudar_texto` guardando o id do rótulo; (c) na lista de sugeridos, o bloco de detalhe (link + nota + aviso de cabimento) — é o único pedaço de altura variável (ver item 4).

### Hipótese descartada como causa principal
- Roda do mouse: a build127 (Frente 3) já corrigiu o caso `maxoff == 0` em `ao_area("modelos")` e restringiu a `area_clique` à faixa da barra; com detalhe aberto `mod_total_alt (350) > mod_view_alt (266)`, rolar remonta por desenho (mesmo mecanismo da conversa) — contribui para "pisca ao rolar", mas **não** explica o pisca **ao selecionar**, que é o `fechar(jan)` dos handlers acima.
- `vigiar_tamanho()`: `montar_modelos()` só registra `temporizador(150, tique_rapido)` — o tique de 900 ms que vigia tamanho não roda nesta tela; não é fonte do pisca aqui.

---

## 2. OS ATROPELOS — geometria (números com `tam_l=680, tam_a=580`, o padrão)

### 2.1 Link oficial e descrição cortados na borda direita — `quebrar(..., 86)` está mal calibrado e não quebra palavra longa
- `quebrar(texto, limite)` quebra **por contagem de caracteres** e **nunca parte uma palavra maior que o limite**: a palavra vira a linha inteira, qualquer que seja o tamanho.
- As URLs dos sugeridos têm **75–107 caracteres sem nenhum espaço** (a da foto, Gemma 4 E4B: **96**). Resultado: `det_link` = **1 linha de 96 caracteres** desenhada com `rotulo(jan, l, 20, ...)` a partir de x=20, sem clip. Na foto ela morre na borda da janela em `.../gemma-4-E4B_` — idêntico ao previsto.
- A nota também quebra em 86: as linhas saem com 83–84 caracteres. Pela foto, a linha útil real da janela (x=20 até a borda, ~640 px) comporta menos que isso na fonte usada — as linhas da descrição cortam à direita ("…mas a convers**[a]**", "…responde bem em **[português]**"). **86 caracteres > largura útil real.** A conversa não sofre disso porque usa quebra **medida** (`medir_texto`); Modelos/Procurar/Guardar/Resumo usam a quebra por contagem — Modelos é onde estoura, por causa da URL.
- **Correção (Fase 2):** quebrar o link por caracteres com pontos de corte (`/`, `-`, `_`) ou em blocos fixos que caibam medidos; reduzir o limite das notas para caber na largura útil (validar com `medir_texto` se disponível nesta tela); e/ou exibir o link encurtado (domínio + nome do arquivo) mantendo o link completo no [Copiar o link] — o botão já existe e já copia a URL inteira (`ao_copiar_link` grava `SUGESTOES[sug_sel]["url"]`).

### 2.2 Duas barras de rolagem sobre o mesmo canto — a barra da região invade a lista
- Lista de sugeridos: `lista(jan, sug_linhas, 20, y, tam_l - 40, 100, ...)` → vai de x=20 a **x=660**; a barra **interna da lista** (motor) mora na borda direita dela.
- Barra da **região rolável**: `cartao(jan, tam_l - 26, mod_view_y, 12, mod_view_alt, ...)` → x=**654–666**, ou seja, **em cima** da borda/barra da lista (e a `area_clique` da barra ocupa x=`tam_l-34`–`tam_l-8`). Na foto: a barra clarinha da lista e a barra laranja grossa da região aparecem coladas/sobrepostas no mesmo canto, a laranja descendo por cima da área do link/descrição.
- O polegar laranja ainda é desproporcional: `altp = mod_view_alt² / mod_total_alt = 266²/350 ≈ 202 px` de altura — um bloco laranja de 202 px ao lado do texto (é o "tijolo" laranja da foto).
- A lista de **instalados** tem o mesmo defeito em miniatura: largura `tam_l-40` sem reserva para a própria barra — na foto a barra interna cai sobre a borda laranja da linha selecionada "(ativo)".
- **Correção (Fase 2):** reservar **sarjeta única** à direita: listas com largura `tam_l - 40 - <sarjeta>` quando houver barra da região, barra da região sozinha na sarjeta; e/ou suprimir a barra da região quando quem rola é a lista. Nada de duas barras no mesmo x.

### 2.3 A "região rolável" não recorta nada — item que entra pela metade sai por baixo
- Não há clip: a região é só aritmética (`mod_view_y`, `mod_view_alt`, `cy`). Os testes de desenho olham **só o topo** do item: lista de sugeridos desenhada se `cy > -20 e cy < mod_view_alt`, mas ela tem **100 px de altura** — começando em cy=200 (view de 266), ela é desenhada até cy=300, **por cima** do que estiver abaixo (botões do rodapé [Voltar]/[Fechar] em `tam_a-48`, textos seguintes). Rótulos idem: linha aceita com `cy + 18 > 0 e cy < mod_view_alt` pode pintar fora da região.
- Com a janela menor (mínimo `tam_a=440`): `mod_view_alt = 126`, `mod_total_alt = 350` → o vazamento é a regra, não a exceção. É o mecanismo concreto do *"a lista de sugeridos sobrepõe o texto de descrição"* da queixa: ao rolar, lista e detalhe se pintam um sobre o outro/fora da faixa porque nenhum dos dois é recortado pelo fundo da região.
- **Correção (Fase 2):** teste de desenho com **fundo** do item (`cy + altura_item <= mod_view_alt` para a lista; idem linhas), ou redesenhar a região com fundo opaco antes dos itens; na prática, com o detalhe de altura controlada (item 4), garantir que lista + detalhe nunca disputem a mesma faixa.

### 2.4 Alturas fixas × conteúdo variável
- Instalados: altura fixa **76** qualquer que seja a contagem (1 modelo = espaço sobrando; 4+ = rolagem interna escondida no mesmo atropelo de 2.2). Sugeridos: **100** fixos para **12 itens** (~4 visíveis) — a rolagem interna da lista é obrigatória e disputa com a rolagem da região (duas rolagens aninhadas na mesma tela: roda sobre a lista rola a lista? roda fora rola a região? — na build127 a região só recebe roda na faixa de 26 px da barra).
- Detalhe do sugerido (foto): `c_det = 24 + 18*(linhas_link + linhas_nota) + 4 = 118` (1 link + 4 nota); `mod_total_alt = 22+108+118+42+36+24 = 350` contra `mod_view_alt = 266` → **84 px de conteúdo nascem fora da vista**, incluindo [Procurar um arquivo .gguf] e o `mod_aviso` — alcançáveis só rolando uma região cuja barra está sobreposta (2.2) e sem recorte (2.3). Na foto os botões [Baixar o selecionado]/[Copiar o link] já nascem em cy=248, colados no fundo da região (y absoluto 502, rodapé em 532).
- O aviso de cabimento dos **instalados** (build131) entra **antes** da região (`y += 44`) e empurra a região para baixo — correto no cálculo, mas encolhe ainda mais a view (266 → 222) quando aparece.

### 2.5 Resumo da foto, item a item
| Na foto | Causa no código |
|---|---|
| Tela some/volta a cada seleção | `fechar(jan)` em `ao_mod_sel`/`ao_sug_sel` + `ler_modelos()` por remontagem (§1) |
| Link cortado em `gemma-4-E4B_` | `quebrar(url, 86)` não parte palavra de 96 chars (§2.1) |
| Descrição cortada à direita | limite 86 > largura útil real da janela (§2.1) |
| Barra laranja grossa sobre o canto/texto | barra da região em x=654–666 sobre a lista que vai até 660; polegar de ~202 px (§2.2) |
| Barra da lista sobre a linha selecionada | lista sem sarjeta para a própria barra (§2.2) |
| Sugeridos × descrição se atropelando | região sem recorte; desenho testado só pelo topo (§2.3) |
| Botões apertados no fundo | total 350 > view 266; detalhe empurra botões para fora da vista (§2.4) |

---

## 3. Plano de correção (Fase 2 — só sobre a árvore da build132, quando o portão abrir)

1. **Pisca (nível app, sem tocar no padrão das outras telas):** seleção de instalados/sugeridos **sem `fechar(jan)`** — guardar os ids da lista e do rótulo "Selecionado:"/detalhe e atualizar no lugar (`selecionar_lista` sobre a lista viva + `mudar_texto`), com no-op se o item clicado já é o selecionado. Se o detalhe do sugerido (altura variável) impedir a atualização puramente local, pré-alocar a faixa do detalhe com altura fixa na montagem (link em até N linhas + nota em até M linhas, com os rótulos criados vazios) para caber o `mudar_texto`. **Conferir com a F4** se o motor exige remontagem para `selecionar_lista`/callback de lista — se a causa também for do motor, a correção sobe de nível conforme o diagnóstico combinado, sem gambiarra no app.
2. **Link:** exibição quebrada em blocos que caibam (corte em `/`/`-`/`_` ou blocos por contagem validada pela largura) **ou** forma curta (domínio + arquivo) com o completo garantido no [Copiar o link]; nota com limite reduzido/validado por `medir_texto`.
3. **Barras:** sarjeta única à direita — listas estreitadas para não chegarem à sarjeta; barra da região (se mantida) só na sarjeta, polegar proporcional são; barra interna da lista sem cair sobre o texto/seleção.
4. **Recorte de verdade:** itens da região só desenhados se couberem inteiros na faixa (`cy + altura <= mod_view_alt`), lista inclusive; alturas das listas derivadas da contagem de itens (teto sensato), sem rolagem aninhada disputando a mesma roda sem dono claro.
5. **Sem regressão:** conversa, Biblioteca, Guardar/Resumir e o gerenciador da build132 (aviso de cabimento, ativação) intactos — diff restrito a `montar_modelos()` + handlers de seleção da tela Modelos (+ helpers de quebra se forem locais à tela).

## 4. Pendente de combinação com a F4
- F4 investiga o mesmo pisca pelo motor (ex.: a lista/motor força redesenho total a cada clique? `selecionar_lista` funciona sobre widget vivo? `mudar_texto` em rótulo desta tela é seguro?). Quando `F4-diagnostico.md` existir, este diagnóstico deve ser relido junto: se o motor já permitir atualização local, a correção é 100% app (§3.1); se não permitir, a F3 registra a dependência e **não** mascara com remontagem "mais rápida".

# F3 — REVISÃO INDEPENDENTE (dupla F3, só leitura) — Tela Modelos, build133

- **Data:** 2026-12-06 · **Revisor:** dupla F3 (revisão/teste; nenhum código editado).
- **Objeto revisado:** `F3-diagnostico.md` (executor, Fase 1) sobre `build131/comp-apps` (apps **9.3.27**, `ia_conversa.propria`, 2663 linhas — conferido por `wc -l`).
- **Fontes cruzadas nesta revisão:** o arquivo do app linha a linha; o motor 9.14 (`~/workspace/linguagem-propria/motor-c/propria.c`); `F4-diagnostico.md` + `F4-relato.md` (motor 9.15 já corrigido no desenho de lista); a foto do dono `captura-2026-12-06_13-10-38.png` (1366×768, ampliada e recortada nesta revisão); recomputação própria de `quebrar()`/geometria em Python sobre as 11 sugestões reais do código.
- **Estado do portão (mudou desde o diagnóstico):** `build132/` **já existe** — apps **9.3.28**. Diff 131→132 no `ia_conversa.propria`: 149 linhas, só da Frente 2 dele (motivo da falha de subida, `ler_motivo()`/`ARQ_MOTIVO`). `ao_mod_sel`, `ao_sug_sel` e `montar_modelos()` estão **byte-idênticos** entre 131 e 132 (verificado por diff função a função) → **todas as conclusões abaixo valem para a árvore da Fase 2, e o portão da Fase 2 está ABERTO.**

---

## 1. Verificação do PISCA (§1 do diagnóstico)

| # | Afirmação do diagnóstico | Veredito | Evidência desta revisão |
|---|---|---|---|
| 1.1 | `ao_mod_sel`/`ao_sug_sel` fazem `acao="atualizar"; fechar(jan)` a cada clique | **CONFERE** | Linhas 1745–1767 do app: ambos os handlers terminam exatamente assim, sem nenhum outro efeito. |
| 1.2 | O laço principal remonta a janela inteira (`montar()` → `montar_modelos()` → `cabecalho()` → `janela(...)` nova) | **CONFERE** | Laço no fim do arquivo: `enquanto nao sair { montar(); mostrar(jan); ... }`; `cabecalho()` (l. 2127) chama `janela(titulo, tam_l, tam_a)` + `posicao(jan, jan_x, jan_y)` + restauração de maximizado por ajudante externo. Reposição/maximizado conferem. |
| 1.3 | Sem teste de "mudou?" — clicar na linha já selecionada remonta igual | **CONFERE** | Nenhum `se i == mod_sel/sug_sel` nos handlers; o loop de casamento por texto ainda por cima **deixa o último** índice em caso de linha duplicada (detalhe que o diagnóstico não notou; inofensivo hoje). |
| 1.4 | `montar_modelos()` chama `ler_modelos()` a cada remontagem (l. 2263), que roda `python3 ia.py modelos` | **CONFERE** | L. 2263 é a 2ª linha de `montar_modelos()`; `ler_modelos()` (l. 517) faz `executar_cmd(["python3", IA_PY, "modelos"])`. **Agravo não citado pelo diagnóstico:** ao *entrar* na tela o subprocesso roda **2×** — `ao_abrir_modelos()` (l. 1729) chama `ler_modelos()` e a remontagem chama de novo. A Fase 2 pode cortar a chamada do `ao_abrir_modelos` sem risco (a montagem relê). |
| 1.5 | O mesmo padrão se repete em `ao_copiar_link`, avisos de `ao_usar_sel`/`ao_baixar_sel`, `ao_proc_sel`, `ao_bib_sel` | **CONFERE** | Lidos um a um: `ao_copiar_link` (l. 1826), ramos de aviso de `ao_usar_sel` ("Esse ja e o modelo ativo.", l. 1769) e de `ao_baixar_sel` (já na estante / licença, l. 1799), `ao_proc_sel` (l. 1859) e `ao_bib_sel` (l. 2005) — todos `acao="atualizar"; fechar(jan)`. |
| 1.6 | Antídoto existe no próprio app: `avisar()` usa `mudar_texto` sem remontar; medidor idem; `selecionar_lista` já é chamado na montagem | **CONFERE COM RESSALVA** | `avisar()` (l. 1407) só usa `mudar_texto(rot_aviso, ...)` **se `tela == "conversa"`**; em qualquer outra tela ela cai no `fechar(jan)`. Ou seja: a primitiva existe, mas `avisar()` **não é reutilizável como está** na tela Modelos — a Fase 2 tem de guardar o id do rótulo novo e chamar `mudar_texto` direto (é o que o plano §3.1 diz; a ressalva é só não tentar "usar o `avisar()`"). Medidor: `mudar_texto(rot_medidor, ...)` em `atualizar_medidor()` — confere. `rotulo()` devolve id guardável (padrão `rot_aviso = rotulo(...)`, l. 2219, e `rot_status = rotulo(...)` nas telas irmãs) — aplicável ao "Selecionado:". |
| 1.7 | `selecionar_lista` sobre a lista viva dispensa remontar (lado do motor) | **CONFERE** | Motor 9.14, `propria.c:3777–3792`: marca `selecionado`, ajusta rolagem e, se mostrada, chama **só** `gui_desenhar_lista(w)`. Idêntico ao que a F4 concluiu (§1/§2 dela). O clique do motor (ButtonPress tipo 4, l. 2228–2255) também já destaca e redesenha só a lista **antes** do callback — ou seja, com callback sem `fechar`, o destaque nem precisa de chamada extra do app. |
| 1.8 | Hipótese descartada: roda do mouse (build127 corrigiu `maxoff==0`) não explica o pisca ao selecionar | **CONFERE** | `ao_area("modelos")`: com `maxm == 0` retorna sem marcar remontagem; a área de clique da região é só a faixa da barra (l. 2430: x=`tam_l-34`, larg. 26) e só existe se `mod_total_alt > mod_view_alt`. Rolar **com** conteúdo excedente remonta por desenho (`tique_rapido`, l. 784) — pisca ao rolar existe, mas é outro mecanismo, como dito. |
| 1.9 | `vigiar_tamanho()` não roda nesta tela (só `temporizador(150, tique_rapido)`) | **CONFERE — com consequência não citada** | `montar_modelos()` registra só o tique de 150 ms (l. 2434); `vigiar_tamanho()` só é chamado pelo `tique()` de 900 ms, ausente aqui. **Consequência:** redimensionar a janela *estando* na tela Modelos **não produz efeito nenhum** até sair e voltar — o roteiro de teste (§5) precisa redimensionar na conversa e só então entrar em Modelos. A Fase 2 deve declarar se mantém esse comportamento (fora do escopo declarado) ou se registra o tique de 900 ms; não pode passar batido no aceite. |

**Veredito do §1: a causa raiz está provada e é 100% do app, em concordância total F3×F4.**

---

## 2. Verificação da GEOMETRIA (§2 do diagnóstico) — recomputação própria

Recomputei com `tam_l=680, tam_a=580` (padrão, l. 163–164), simulando `quebrar()` sobre as URLs/notas reais e medindo texto em DejaVu Sans (a fonte do motor, `propria.c:1465`, size=11).

| # | Afirmação | Veredito | Evidência |
|---|---|---|---|
| 2.1a | `quebrar(texto, limite)` quebra por contagem e nunca parte palavra maior que o limite | **CONFERE** | L. 296–316: palavra sozinha vira a linha qualquer que seja o tamanho; não há corte interno (contraste: `quebrar_med()`, l. 431, mede com `medir_texto` e parte a palavra — ver 2.1d). |
| 2.1b | URLs dos sugeridos têm 75–107 chars sem espaço; a da foto (Gemma 4 E4B) tem 96 | **CONFERE** | Medidas reais das 11 URLs: 75, 75, 77, 77, 79, 81, 94, **96 (Gemma 4)**, 96, 99, 107 (Llama). Todas = 1 "palavra" → `det_link` de 1 linha sempre. |
| 2.1c | Link de 96 chars desenhado de x=20 sem clip morre na borda em `.../gemma-4-E4B_` | **CONFERE** | Largura medida da URL do Gemma 4 ≈ **774 px** contra 660 px úteis (x=20→680). Foto ampliada: o link corta exatamente em `gemma-4-E4B_` (o `_` final visível na borda). |
| 2.1d | Nota em 86 também estoura: linhas de 83–84 chars > largura útil real | **CONFERE** | Simulação: notas longas quebram em linhas de 82–86 chars; a linha de 83 chars da nota do Gemma 4 mede ≈ **680 px** — mais que os 660 úteis e encostando na largura total da janela. Foto: 1ª linha da descrição corta em "…mas a convers[a]" e a 3ª/4ª encostam na borda ("…responde bem em / portugues."). **Reforço ao plano:** o antídoto medido **já existe no mesmo arquivo** (`quebrar_med(texto, larg_px)` + `maior_prefixo`, usados pela conversa) — o diagnóstico citou `medir_texto` como "se disponível nesta tela"; está disponível e pronto, inclusive parte palavra longa. A Fase 2 não precisa inventar quebra por `/`/`-`/`_`: pode usar `quebrar_med` para link e nota. |
| 2.2a | Lista de sugeridos vai de x=20 a x=660; barra da região em x=654–666 → sobreposição | **CONFERE** | `lista(..., 20, ..., tam_l-40=640, 100)` → 20–660. `cartao(tam_l-26=654, ..., 12, ...)` → 654–666. Sobreposição de 6 px com a lista e com a faixa da barra interna dela (motor: trilho em `larg-13`). `area_clique` da região: x=646–672 (diagnóstico diz `tam_l-34`–`tam_l-8` — confere). |
| 2.2b | Polegar laranja desproporcional: `266²/350 ≈ 202 px` | **CONFERE** | Código usa divisão inteira via `/` do motor sobre os valores: `altp = mod_view_alt*mod_view_alt/mod_total_alt` = 202 (mínimo 20). Foto: o bloco laranja ocupa de fato a maior parte do trilho, descendo ao lado do link/descrição. |
| 2.2c | Lista de instalados: barra interna cai sobre a borda laranja da linha selecionada "(ativo)" | **CONFERE COM RESSALVA** | Na foto ampliada, as linhas horizontais laranja da seleção **param** na faixa da barra e o segmento vertical direito some sob ela — o efeito visual descrito existe. Ressalva de mecanismo (F4 §3): o motor pinta o *preenchimento* da seleção só até `larg_util-2`; quem disputa os pixels é o **texto/borda desenhados sem truncagem** — a correção desse pedaço é do motor 9.15 (já feita pela F4), não da sarjeta do app. A Fase 2 da F3 não deve tentar "consertar" isso estreitando a lista de instalados além do necessário. |
| 2.3a | Região rolável sem recorte: desenho testado só pelo topo (`cy < mod_view_alt`) | **CONFERE NO MECANISMO** | Testes reais: rótulos `cy+18 > 0 e cy < mod_view_alt`; botões `cy+28 > 0 e cy < mod_view_alt` — um botão em cy=248 (caso da foto) pinta 248+~28=276 > 266, **10 px abaixo do fundo da região**, por cima da faixa do rodapé. Na foto, [Baixar o selecionado]/[Copiar o link] encostam/sobrepõem a linha de [Voltar]/[Fechar]. |
| 2.3b | "A lista de sugeridos, começando em cy=200, é desenhada até cy=300 por cima do rodapé" | **NÃO CONFERE (exemplo impossível)** | A lista é o **primeiro** item da região: `cy = 22 - mod_rol_yoff`, com `mod_rol_yoff ≥ 0` → **cy da lista ≤ 22 sempre**, fundo ≤ 130 < 266. Ela nunca transborda por baixo nesta tela. Quem transborda são os itens **finais** da sequência (botões/detalhe), como em 2.3a. |
| 2.3c | "É o mecanismo do 'a lista sobrepõe a descrição'" | **NÃO CONFERE NA FOTO** | Na foto ampliada lista e descrição **não se sobrepõem**: há a faixa "Link oficial…" entre elas, cada texto na sua linha. O atropelo real da foto é (i) corte à direita, (ii) barra da região sobre a faixa do texto, (iii) botões do detalhe apertados contra o rodapé. Se o dono relatou sobreposição lista×descrição em outra situação (rolagem?), ela não está nesta foto nem decorre do código pelos motivos acima — **não bloquear a Fase 2 por isso**; o roteiro (§5, passo 6) inclui rolar até o fim e fotografar para caçar o caso, se existir. |
| 2.4a | Detalhe do Gemma 4: `c_det = 24+18*(1+4)+4 = 118`; `mod_total_alt = 350` vs view 266 → 84 px fora da vista | **CONFERE** | Recomputado: nota do Gemma 4 = 4 linhas (83/84/84/10), link = 1 → c_det 118; total `22+108+118+42+36+24 = 350`; view `(580-60)-254 = 266`. [Baixar] nasce em cy=248 (abs. 502), rodapé em 532 — foto confere. **[Procurar um arquivo .gguf] (cy=290) e `mod_aviso` (cy=326) nem são desenhados** no repouso — na foto o botão Procurar de fato **não aparece**, confirmação visual direta. |
| 2.4b | Variante não citada pelo diagnóstico: aviso KV do sugerido | **LACUNA MENOR** | Se `bytes+kv > ram_bytes`, +2 linhas entram em `det_nota` (l. 2337–2345) → c_det 154, total **386**. Na foto não há essas linhas (nota com 4 linhas puras → na máquina do dono o Gemma 4 "cabe" pelo critério). A Fase 2 tem de dimensionar a faixa pré-alocada para o **pior caso com aviso** (ver §4). |
| 2.4c | Instalados: altura fixa 76; sugeridos: 100 fixos para "12 itens (~4 visíveis)" | **CONFERE COM CORREÇÃO** | Alturas conferem (l. 2289/2367). Mas são **11 sugestões, não 12** (contei a lista `SUGESTOES`: 11 entradas). Visíveis: foto mostra 4 linhas cheias nos 100 px (linha de lista ≈ 25 px na foto) — "~4 visíveis" confere. Instalados com 3 modelos (foto) preenchem os 76 px exatos; 4+ rola por dentro — confere. |
| 2.4d | Aviso de cabimento dos instalados entra antes da região (`y += 44`) e encolhe a view 266→222 | **CONFERE** | L. 2303–2310: view cai para 222 e o polegar passa a 140 px. O diagnóstico não levou isso ao §2.4 principal: com aviso + detalhe, total 350 vs view 222 → **128 px fora da vista**. |
| 2.5 | Janela mínima (`tam_a=440`): `mod_view_alt = 126`, total 350 | **CONFERE COM COMPLEMENTO** | 440−60−254 = 126 ✓ (mínimos reais do `vigiar_tamanho()`: `tam_a ≥ 440`, **`tam_l ≥ 520`** — o diagnóstico não computou a largura mínima: a 520, lista tem 480 px e a linha de nota de ~680 px estoura o **dobro** do problema). Com aviso de instalados na mínima: view seria 82, mas o código tem piso `se mod_view_alt < 90 { mod_view_alt = 90 }` (l. 2317) — a região passa a invadir 8 px da faixa do rodapé por construção. Registrar para a Fase 2. |
| 2.6 | Tabela foto×causa (§2.5 do diagnóstico) | **CONFERE em 6 de 7 linhas** | Pisca, link, descrição, barra laranja, botões apertados: todos visíveis e medidos na foto ampliada. Linha "sugeridos × descrição se atropelando": **não confirmada nesta foto** (ver 2.3c). Linha "barra da lista sobre a selecionada": ver ressalva 2.2c. **Nenhum atropelo da foto ficou sem explicação** fora isso: conferi ainda o cabeçalho, "Modelo ativo:", "Selecionado:" e o título "Sugeridos…" — todos íntegros; a barra laranja desce ao lado de link/descrição/botões exatamente como o cálculo prevê; o botão Procurar ausente é explicado por 2.4a. |

---

## 3. Concordância F3 × F4

**CONFERE integralmente.** F4 provou no motor que seleção não remonta nada (redesenha só a filha da lista) e que `selecionar_lista`/`mudar_texto` são o caminho; F3 provou no app que o `fechar(jan)` é o dono do pisca. A condição do §4 do diagnóstico da F3 ("se o motor permitir, correção 100% app") está **satisfeita**: a Fase 2 do pisca é 100% app, sem builtin nova. O atropelo horizontal **dentro das listas** é do motor e a F4 já o corrigiu no 9.15 (truncagem medida com "…", item guardado intacto) — a F3 **não** deve truncar linhas de lista no app.

---

## 4. O plano da Fase 2 (§3 do diagnóstico) resolve? Riscos

| Item do plano | Resolve? | Riscos / exigências desta revisão |
|---|---|---|
| 3.1 Pisca: seleção sem `fechar`, `selecionar_lista` + `mudar_texto`, no-op se já selecionado, detalhe pré-alocado | **Resolve a causa** — desde que cubra TUDO que a seleção muda | **R1 — Faixa pré-alocada × conteúdo variável (risco principal):** o detalhe tem 4 fontes de variação: (a) link (1 linha hoje; se quebrado medido, 2), (b) nota: 1 linha (Qwen 0.6B) a 4 em 86 — **se o limite cair para caber medido (~78 chars úteis), as notas longas vão a 5–6 linhas**, (c) aviso KV: +2–3 linhas, (d) cabeçalho "Link oficial…". Pré-alocar pelo caso da foto (1+4) **trunca** Gemma 3/Llama. Exigência: dimensionar por varredura das 11 sugestões × (nota quebrada no novo limite + aviso) e deixar as sobras em branco via `mudar_texto(id, "")` — e o teste longo→curto→longo (§5.2) é obrigatório (texto-fantasma de seleção anterior é o defeito clássico deste desenho). **R2 — Aviso de cabimento dos INSTALADOS ficou fora do §3.1:** ele mora *antes* da região e muda `mod_view_y` (y+=44). Se a seleção passar a ser local e o aviso não for pré-alocado (2 linhas fixas, preenchidas/vazias), ou o pisca volta nesse caso ou a tela salta 44 px. Idem `mod_aviso` no fim da região e os botões Baixar/Copiar/Procurar, cujas posições hoje dependem de `c_det` — com faixa fixa eles viram estáticos (bom), mas o plano precisa dizê-lo. **R3 — Escopo dos avisos que ficam na tela:** `ao_copiar_link` e os ramos "já é o ativo"/"já na estante"/"licença" de `ao_usar_sel`/`ao_baixar_sel` continuam remontando pelo plano como escrito — o dono continuaria vendo pisca ao tocar [Copiar o link]. Exigência: esses ramos (que **não trocam de tela**) entram no mesmo tratamento local; os ramos que trocam de tela (usar de verdade → conversa; baixar → download) remontam legitimamente. |
| 3.2 Link: blocos por `/`/`-`/`_` ou forma curta + completo no [Copiar o link]; nota com limite validado por `medir_texto` | **Resolve** | Preferir `quebrar_med()` que já existe (2.1d) a inventar corte por separadores. Forma curta é aceitável **se** o teste conferir a área de transferência com a URL **integral** (§5.3). **R4 — `quebrar()` é COMPARTILHADO:** Procurar (`proc_aviso`), Guardar (links sugeridos), Resumo (`res_aviso`/`res_texto`) e, na build132, `ler_motivo()` (`quebrar(frase, 62)`) usam a mesma função. Mudar `quebrar()` por dentro regrediria as quatro telas (ex.: partir palavra no meio no Resumo). Exigência: correção **local à tela Modelos** (chamada com novo limite / `quebrar_med` / helper novo local), `quebrar()` intocado — o plano §3.5 já insinua isso ("helpers locais à tela"); tornar regra explícita. |
| 3.3 Barras: sarjeta única à direita | **Resolve o app; metade é do motor** | Com o 9.15 da F4, o texto da lista já para antes da barra interna — estreitar as listas pela sarjeta da região continua necessário (lista de sugeridos não pode ir até 660 com a barra da região em 654). **R5 — Interação com o 9.15:** a truncagem do motor pode cortar justamente o sufixo informativo ("(ativo)", "(ja na estante)") na largura mínima — não é defeito da F3, mas o aceite consolidado deve fotografar a mínima e registrar. Não duplicar truncagem no app. |
| 3.4 Recorte de verdade (`cy + altura <= mod_view_alt`), alturas por contagem, fim da rolagem aninhada disputada | **Resolve parcialmente — decisão pendente** | O teste de fundo corrige 2.3a. Mas **R6 — dono da roda continua indeciso no plano:** com lista de sugeridos de altura derivada (11 itens × ~25 px = 275 px > view) a rolagem interna **não some**; o desenho atual (roda sobre a lista = motor rola a lista; roda na faixa da barra = região) é defensável e está provado desde a build127 — o plano deve **declarar** esse dono em vez de "sem disputa" genérico, e o roteiro testa os dois (§5.5). Altura por contagem nos instalados: a contagem só muda com download/import (que remontam por troca de tela) — seguro. |
| 3.5 Sem regressão: diff restrito a `montar_modelos()` + handlers da Modelos | **Bom, com 2 adições** | (i) Incluir na lista vigiada o `ler_motivo()`/tela de falha da build132 (usa `quebrar` — ver R4) e o gerenciador de modelos do sistema, que o plano original citava e esta revisão não encontrou tocado pelo app (sem interseção de código: `gerenciador.propria` não referencia a tela). (ii) `avisar()` e o fallback dela **não** podem mudar (a conversa depende do comportamento atual). |

**Veredito do plano: APROVADO COM EXIGÊNCIAS R1–R6.** Nenhuma exige motor novo nem builtin nova; todas são de dimensionamento/escopo dentro do próprio app.

---

## 5. ROTEIRO DE TESTE — Fase 2 (para o aceite consolidado do supervisor, guest limpo)

Pré-condições: guest limpo com o pacote da rodada (apps da Fase 2 sobre a árvore build132/9.3.28 + motor 9.15 da F4), ≥3 modelos instalados na estante (incl. 1 ativo), rede desligada não importa. Fotografar = screenshot do guest inteiro; anotar se a janela **sumiu alguma vez** (pisca) em cada passo.

### 5.1 Entrada e seleção em Instalados (pisca)
1. Conversa → [Modelos]. **Foto 1** (base; conferir subprocesso não é visível — só a tela montada).
2. Clicar na 1ª linha de Instalados **3× seguidas** (a 3ª já é a selecionada). Esperado: **zero piscas** nas 3; destaque muda na 1ª; "Selecionado:" atualiza; cliques 2–3 = no-op visível.
3. Clicar na 2ª e na 3ª linha, **5 cliques alternados** no total. Esperado: zero piscas; janela não muda de posição; se estava maximizada, continua maximizada.
4. Se algum instalado for "nao-cabe": selecionar ele **2×**. Esperado: aviso de cabimento aparece **sem pisca e sem salto de layout** (R2); selecionar um que cabe em seguida: aviso some, sem sobra de texto. **Foto 2.**

### 5.2 Seleção em Sugeridos e detalhe pré-alocado (fantasma)
Sequência obrigatória, **1 clique por item, nesta ordem** (longo→curto→longo):
1. **Gemma 3 4B IT** (nota mais longa + licença) → **Foto 3**: detalhe completo, nenhuma linha cortada à direita.
2. **Qwen3-0.6B** (nota de 1 linha) → **Foto 4**: detalhe curto e **nenhuma linha fantasma** do Gemma (link/nota/aviso residuais = FAIL por R1).
3. **Gemma 4 E4B IT** (o caso da foto do dono) → **Foto 5** (a foto de comparação direta com a do dono): link inteiro visível (quebrado em 2 linhas ou forma curta), nota inteira, [Baixar]/[Copiar o link] visíveis sem encostar no rodapé.
4. Repetir a sequência **mais 2 voltas completas** (6 cliques). Esperado: zero piscas em todos; detalhe sempre exato.

### 5.3 Link e [Copiar o link]
1. Para **cada uma das 11 sugestões** (11 cliques): conferir visualmente que nenhuma linha do detalhe toca a sarjeta da barra nem corta na borda. **Fotos 6–7** (a do Llama — URL de 107 chars — e a do Gemma 3).
2. Com o Llama selecionado: [Copiar o link] **1×**. Esperado: **sem pisca** (R3); aviso "Link copiado" aparece no lugar.
3. Conferir o conteúdo copiado: o arquivo `dados/.sistema/ia/conversa-copia.txt` tem de conter a URL **integral** de 107 chars do Llama (conferir via rig/terminal do guest), mesmo se a exibição for a forma curta.

### 5.4 Ações que ficam na tela (avisos sem pisca)
1. Selecionar o modelo **já ativo** → [Usar o selecionado]: aviso "Esse ja e o modelo ativo." **sem pisca**.
2. Selecionar em Sugeridos um modelo **já na estante** → [Baixar o selecionado]: aviso no lugar, sem pisca.
3. Selecionar **Gemma 3** → [Baixar o selecionado]: aviso de licença no lugar, sem pisca.
4. Selecionar um modelo **não-ativo e que cabe** → [Usar o selecionado]: aí sim troca para a conversa (remontagem legítima); voltar a Modelos e conferir o "(ativo)" na linha certa. **Foto 8.**

### 5.5 Barras e rodas (dono declarado — R6)
1. Roda do mouse **sobre a lista de sugeridos, 3 tiques para baixo**: só a lista rola (o detalhe/região não se move); **3 tiques para cima**: volta. Zero piscas.
2. Roda **sobre a faixa da barra da região, 3 tiques**: a região rola até [Procurar um arquivo .gguf] e o aviso ficarem **inteiros** visíveis; nenhum item pintado pela metade sobre [Voltar]/[Fechar]. **Foto 9** (fundo da rolagem).
3. Arrastar o polegar laranja até o fim e de volta ao topo: polegar proporcional são, **uma só sarjeta** à direita, barra da região nunca sobre texto/lista. **Foto 10** (topo, detalhe aberto — comparação com a foto do dono: não pode haver duas barras no mesmo canto).

### 5.6 Tamanho mínimo e maximizado
1. **Na conversa**, redimensionar a janela ao mínimo (520×440 — é lá que o vigia de tamanho roda; ver 1.9) e entrar em Modelos.
2. Repetir 5.1 passo 3 (3 cliques) e 5.2 passo 3 (Gemma 4): zero piscas; link/nota cabem; registrar se "(ativo)"/"(ja na estante)" foram truncados com "…" pelo motor 9.15 (R5 — registrar, não reprovar a F3). **Foto 11.**
3. Maximizar, repetir 2 cliques em cada lista: zero piscas, geometria íntegra. **Foto 12.**
4. Registrar explicitamente: redimensionar **estando em Modelos** não remonta (comportamento herdado, item 1.9) — o supervisor decide se vira frente própria; não reprovar esta Fase 2 por isso se o restante passar.

### 5.7 Regressão (telas irmãs e vizinhos)
1. **Conversa:** fazer 1 pergunta (ou abrir com histórico), copiar resposta, conferir medidor de contexto atualizando — sem pisca novo. **Foto 13.**
2. **Biblioteca:** selecionar 1 nota **2×** (o padrão antigo de remontagem dela é o esperado aqui — fora do escopo), abrir [Resumir esta nota] e voltar sem aplicar.
3. **Guardar resposta:** abrir, conferir prévia e links sugeridos paginados como antes (R4: quebra compartilhada intocada), [Cancelar].
4. **Procurar:** a partir de Modelos, selecionar 1 .gguf da lista, voltar sem importar; conferir aviso/quebras como antes.
5. **Falha de subida (build132):** se o guest permitir forçar o motivo (modelo que não cabe), conferir o aviso com o PORQUÊ (`ler_motivo`, `quebrar(...,62)`) intacto.
6. Fechar o app por [Fechar] e reabrir: entra na conversa normalmente.

### Critério de aprovação da frente
Zero piscas em 5.1–5.4 e 5.6; zero texto cortado à direita e zero fantasma em 5.2–5.3; uma sarjeta só em 5.5; regressões 5.7 limpas. Qualquer pisca residual deve ser anotado **com o botão exato** que o causou (esperados legítimos: trocas de tela em 5.4.4 e 5.7).

---

## 6. Resumo dos vereditos

- **Pisca (§1): CONFERE por inteiro** — handlers, laço, `ler_modelos()` por remontagem (e 2× na entrada, achado extra), padrão repetido nas irmãs, antídoto existente. Ressalva única: `avisar()` não serve direto fora da conversa; o caminho é id guardado + `mudar_texto`, como o plano diz.
- **Geometria (§2): CONFERE nas medidas centrais** (URLs 75–107/96, nota ~680 px > 660 úteis, barras 654–666 × lista até 660, polegar 202, c_det 118, total 350 × view 266, mínima 126, view 222 com aviso). **NÃO CONFERE em 2 pontos:** o exemplo da lista transbordando de cy=200 (impossível: cy da lista ≤ 22) e a sobreposição lista×descrição (não está na foto nem no código). **Correções menores:** são 11 sugestões (não 12); faltaram a variante com aviso KV (total 386), a largura mínima 520 e o piso de 90 da view.
- **Foto do dono: todos os atropelos visíveis estão explicados** (link cortado em `gemma-4-E4B_`, descrição cortada, duas barras no canto, botões contra o rodapé, Procurar ausente) — exceto a alegada sobreposição lista×descrição, que a foto não mostra.
- **F3×F4: concordância total** — pisca 100% app; atropelo dentro das listas é do motor 9.15 (já corrigido pela F4).
- **Plano da Fase 2: APROVADO COM EXIGÊNCIAS R1–R6** (dimensionar a faixa pré-alocada pelo pior caso c/ aviso e testar fantasma; pré-alocar também o aviso dos instalados; incluir os avisos que ficam na tela no tratamento sem pisca; não tocar no `quebrar()` compartilhado; declarar o dono da roda; vigiar a truncagem do 9.15 na mínima).
- **Portão: ABERTO** — build132 (apps 9.3.28) entregue e a tela Modelos está byte-idêntica à analisada; a Fase 2 pode começar sobre ela.
- **Roteiro de teste pronto no §5** — 13 fotos, contagens de cliques/tiques por passo, critério de aprovação e os piscas legítimos delimitados.

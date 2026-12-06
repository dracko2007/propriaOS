# F3 — RELATO FASE 2 (executor) — Tela Modelos sem pisca e sem atropelo, build133

- **Data:** 2026-12-06 · **Pacote alvo:** v29.5 (**nada publicado**).
- **Base:** `build132/comp-apps` (apps **9.3.28**) → `build133/comp-apps` (apps **9.3.29**). Marcador pré-edição em `build133/logs/comp-apps-base.txt`: sha da árvore base `b6ab7556…`, sha do `ia_conversa.propria` base `d1de68d0…` (2796 linhas). Se a build132 republicar a árvore, re-conferir por esse sha.
- **Escopo respeitado:** o diff **da F3** é restrito a `ia_conversa.propria` (+ `versao.txt`). No `atualizador.propria` a F3 **não tocou** — o diff que hoje aparece nesse arquivo é da **F5** (blocos marcados `build133/F5`, âncora disciplinada), somado sobre esta cópia como previsto. `quebrar()` compartilhado **intocado** (R4). Conversa, Biblioteca, Guardar/Resumir, Procurar, gerenciador e a Frente 2 da build132 (`ler_motivo`/`motivo`) sem nenhuma linha alterada — conferido por `diff -rq` (só 2 arquivos diferem) e pelo diff completo do arquivo.
- **Arquivo final:** `ia_conversa.propria` 2969 linhas, sha256 `7a448630dd0d77164ca0997c5d9e6c20b9d638ede072bbdf74514588196e6b1a`.

## O que mudou, função a função

| Função / trecho | Mudança |
|---|---|
| Globais novos | ids vivos da tela: `mod_lista_id`, `sug_lista_id`, `rot_mod_sel_id`, `mod_cabe_ids`, `det_rot_ids`, `det_link_max`, `det_nota_max`, `det_larg`, `mod_aviso_id` (0 = widget fora da faixa nesta montagem). |
| `ao_abrir_modelos()` | removido o `ler_modelos()` duplicado (a montagem já chama): o subprocesso `ia.py modelos` roda **1×** na entrada, não 2× (achado 1.4 do revisor). |
| `texto_aviso_kv()` (nova) | o texto do aviso KV num lugar só (dimensionamento e exibição usam o mesmo). |
| `det_link_de(s)` / `det_nota_de(s)` (novas) | link e nota (esta com o aviso KV quando `bytes+kv > ram_bytes`) quebrados com **`quebrar_med`** em `det_larg` — nunca cortam à direita; o `quebrar(...,86)` saiu da tela Modelos. |
| `calcular_det_max()` (nova) | varre as **11** sugestões e fixa `det_link_max`/`det_nota_max` pelo **pior caso**: link medido; nota medida **+ aviso KV sempre contado**. |
| `atualizar_detalhe()` (nova) | reescreve os rótulos pré-alocados do detalhe via `mudar_texto`; slot sem conteúdo recebe `""` (sem fantasma). |
| `atualizar_cabe_inst()` (nova) | preenche/esvazia os 2 rótulos pré-alocados do aviso de cabimento dos instalados. |
| `definir_mod_aviso(txt)` (nova) | avisos que ficam na tela: grava `mod_aviso` e, se o rótulo está vivo, `mudar_texto` no lugar. |
| `ao_mod_sel(item)` | **sem `fechar(jan)`**: no-op se reclicar o já selecionado; senão `selecionar_lista` na lista viva + `mudar_texto` do "Selecionado:" + `atualizar_cabe_inst()`. |
| `ao_sug_sel(item)` | idem: no-op ao reclicar; `selecionar_lista` + `atualizar_detalhe()`. Subprocesso fora do caminho de seleção. |
| `ao_usar_sel()` | ramo "Esse ja e o modelo ativo." → `definir_mod_aviso` (sem pisca). O ramo que troca de verdade continua indo à conversa (remontagem legítima). |
| `ao_baixar_sel()` | ramos "já na estante" e "licença" → `definir_mod_aviso` (sem pisca). Download real segue por `iniciar_download` (troca de tela legítima). |
| `ao_copiar_link()` | **sem `fechar(jan)`**: grava a URL **integral** no arquivo de cópia (como antes) e avisa via `definir_mod_aviso`. |
| `montar_modelos()` | ids zerados na entrada; **sarjeta única**: listas com largura `tam_l-66` (acabam em `tam_l-46`), barra da região sozinha em `tam_l-26`; `det_larg = tam_l-66`; altura da lista de instalados derivada da contagem (1→28, 2→52, ≥3→76); "Selecionado:" sempre criado (id guardado); aviso dos instalados em **2 rótulos pré-alocados** com a faixa de 44 px sempre reservada; detalhe **pré-alocado** (1 + `det_link_max` + `det_nota_max` rótulos em posições fixas, `c_det` constante); `mod_aviso` pré-alocado (rótulo criado mesmo vazio); **desenho só de itens inteiros** — todo teste virou `cy >= 0 e cy + altura <= mod_view_alt` (rótulos 18, lista 100, botões 28). |

## Exigências R1–R6, uma a uma

- **R1 (faixa pelo pior caso + fantasma):** `calcular_det_max()` conta nota no novo limite medido **+ aviso KV** para as 11 sugestões. Simulação medida (DejaVu, calibração do revisor): em 680 px → link máx **2**, nota+KV máx **8**, **11 slots**, `c_det=208`; em 520 px → 2 / 9 / 12 slots, `c_det=226` (`logs/f3-sim-geometria.json`). Fantasma: slots vazios recebem `""`; sequência longo→curto→longo limpa em simulação numérica e na GUI (fotos 08→09).
- **R2 (aviso dos instalados pré-alocado):** 2 rótulos criados sempre, faixa de 44 px constante — selecionar um "nao-cabe" preenche sem salto nem pisca (foto 05); selecionar um que cabe esvazia via `atualizar_cabe_inst()`. O `mod_aviso` do fim da região também é pré-alocado.
- **R3 (avisos que ficam na tela):** [Copiar o link], "já é o ativo", "já na estante" e licença passam por `definir_mod_aviso` — nenhum fecha a janela (foto 11 + WID constante). Ramos que trocam de tela (usar de verdade, baixar) remontam legitimamente, como delimitado pelo revisor.
- **R4 (`quebrar()` intocado):** conferido no diff — a função não aparece; a tela Modelos usa só `quebrar_med`/`det_link_de`/`det_nota_de`. Procurar/Guardar/Resumo/`ler_motivo` seguem com o `quebrar()` original.
- **R5 (sarjeta + truncagem do 9.15):** listas estreitadas para `tam_l-66`; a barra da região é a única na sarjeta (foto 03: barra interna da lista e barra laranja separadas por vão). Nenhuma truncagem duplicada no app — a "…" dentro das listas é do motor 9.15; na simulação GUI em 680 px os sufixos "(ativo)"/"(ja na estante)" aparecem inteiros. **Na largura mínima (520) a conferência da truncagem fica para o aceite consolidado** (roteiro §5.6 do revisor) — registrada, não provada aqui.
- **R6 (dono da roda declarado):** comentário no bloco da seleção e em `montar_modelos()`: roda sobre uma lista = a lista rola (motor); roda sobre a faixa da barra = a região rola (`ao_area "modelos"`); roda em outro ponto da região = ninguém (comportamento da build127). A faixa da barra (`tam_l-34`, 26 px) já não alcança a lista (que acaba em `tam_l-46`).

## Roteiro do revisor (§5) — o que foi executado em SIMULAÇÃO (declarado)

Ambiente da simulação: motor **9.15 compilado do `build133/comp-motor`** + o app novo, sob Xvfb 1366×768 nesta VM, com `ia.py` **stub** (3 instalados: 1 ativo, 1 "nao-cabe", 1 "cabe") e cliques por xdotool. **Não é o guest do rig** (claim da F4 ativo; aceite consolidado é do supervisor). Prova de pisca = **ID da janela X (WID)**: remontar cria janela nova e muda o WID; atualizar no lugar mantém.

| Bloco do roteiro | Resultado em simulação |
|---|---|
| 5.1 Entrada/seleção Instalados | Entrar em Modelos mudou o WID (2097155→2097177, troca de tela legítima). Selecionar o 8B "nao-cabe": **WID igual**, destaque + "Selecionado:" + aviso no lugar (foto 05). Reclicar a mesma linha: WID igual (no-op). |
| 5.2 Fantasma longo→curto→longo | Numérico: Gemma 3 (8 slots) → Qwen 0.6B (4) → Gemma 4 (7) → Gemma 3, slots vazios sempre `""`. GUI: item longo (Ternary-Bonsai-8B, link em 2 linhas inteiras — foto 08) → Qwen 0.6B: detalhe curto e **nenhuma linha fantasma** (foto 09). WID constante nas duas seleções. A volta ao Gemma 3 na GUI ficou só no numérico (o clique da simulação caiu no Ternary, não no Gemma 3 — registrado com honestidade). |
| 5.3 Link / Copiar | Todas as 11 URLs: nenhuma linha medida passa de `det_larg` em 680 e em 520 (assert no script). [Copiar o link] na GUI: **WID igual** e o arquivo `conversa-copia.txt` gravou a URL **integral** do selecionado (foto 11). A URL de 107 chars do Llama: exibição em 2 linhas medidas; a cópia usa o mesmo `salvar(url)` — integral por construção, conferida no numérico. |
| 5.4 Avisos sem pisca | Copiar link provado na GUI (foto 11). "Já é o ativo"/"já na estante"/licença: mesmo caminho (`definir_mod_aviso`, sem `fechar`) — provados por código/diff, não por clique na simulação. |
| 5.5 Barras e rodas | Foto 03 (topo): **uma sarjeta só** — barra da região separada da barra interna da lista. Rolar a região pela faixa: itens **inteiros** apenas, [Baixar]/[Copiar o link]/[Procurar] inteiros sem encostar no rodapé (fotos 06/11); WID muda na rolagem (remontagem de rolagem pelo `tique_rapido`, o desenho esperado). Roda sobre a lista rola só a lista (foto 08, lista rolada por dentro). |
| 5.6 Mínima/maximizado | **Não executado** — fica para o aceite consolidado (inclui o item 1.9 do revisor: redimensionar estando em Modelos não remonta, comportamento herdado, fora do escopo). A geometria em 520 foi provada no numérico (R1/R5). |
| 5.7 Regressão | Diff garante: conversa/Biblioteca/Guardar/Resumo/Procurar/`ler_motivo` sem linhas alteradas; auditoria de aridade de callbacks: **61 registros, 0 desencontros**; o app abre e navega na simulação sem erro no log. A conversa com modelo real e a falha de subida da build132 ficam para o aceite consolidado. |

Fotos `f3-` em `build133/aceite/provas/`: `f3-sim-02-modelos-base.png`, `f3-sim-03-sug-qwen06.png` (link em 2 linhas, sarjeta única), `f3-sim-05-inst-8b-aviso.png` (aviso pré-alocado sem pisca), `f3-sim-06-regiao-rolada.png` (itens inteiros no fundo da rolagem), `f3-sim-08-longo-ternary-detalhe.png`, `f3-sim-09-fantasma-qwen06.png` (sem fantasma), `f3-sim-11-copiar-link.png` (aviso no lugar). Todas marcadas `-sim-`: são da simulação Xvfb local, **não** do guest.

## Pendências para o aceite consolidado (supervisor)

1. Roteiro §5 completo no guest limpo (13 fotos), em especial 5.6 (mínima 520×440 com a truncagem "…" do 9.15 — R5) e 5.7.5 (motivo da build132 com modelo que não cabe).
2. A sequência GUI longo→curto→longo com o **Gemma 3** exato (aqui foi Ternary-Bonsai-8B no lugar do primeiro longo).
3. Nota: com a faixa pré-alocada pelo pior caso, `mod_total_alt` sobe para **440** (680 px) — a região rola mais que antes; é o preço declarado do R1 e os botões/aviso seguem alcançáveis por rolagem inteira.

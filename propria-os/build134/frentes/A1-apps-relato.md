# build134 — Frente A1 (apps 9.3.32 → 9.3.33) — relato

Arquivo editado: `comp-apps/opt/propria/apps/ia_conversa.propria` (cópia da build133;
a build133 não foi tocada — diff 133→134 = 160 linhas, todas desta frente).
`comp-apps/versao.txt` → **9.3.33**. Nenhum outro arquivo da árvore de apps mudou;
servicos/shell/desktop intactos.

## Mapa da recon (arquivo pós-edição, linhas atuais; entre parênteses, onde estava na cópia original)

- **Tela de Modelos**: `montar_modelos()` — linha 2642 (orig. 2524). Estrutura: cabeçalho +
  "Modelo ativo" + lista de instalados (NÃO rolável) + [Usar o selecionado] + aviso de
  cabimento pré-alocado (R2/build133) + região rolável com sugeridos, detalhe, [Baixar],
  [Copiar o link], [Procurar] e o aviso `mod_aviso`.
- **Catálogo**: `SUGESTOES` — linha 313 (orig. 289): 11 modelos, cada um com
  `nome` (arquivo .gguf), `bytes` (tamanho esperado exato), `tam_txt` (esperado formatado),
  `kv`, `rotulo`, `url`, `nota` (e `licenca` em 2).
- **Prateleira**: `dados/.sistema/ia/modelos/` — quem enumera é o **ia.py** (serviços,
  `listar_modelos`, conferido na build132, a última árvore de serviços): cada modelo é
  `<nome>.gguf` + o irmão **`<nome>.gguf.info`** (linha 1 = rótulo, linha 2 = URL);
  durante o download existe `<nome>.gguf.tmp` (instalar-modelo.sh). O ativo é o symlink
  `dados/.sistema/ia/modelo.gguf` → `modelos/<nome>`, com `modelo-info.txt` ao lado.
- **Detecção de instalado + tamanho em disco**: `ler_modelos()` — linha 560 (orig. 536):
  roda `ia.py modelos` e monta `modelos_inst[]` com `nome`, **`bytes` = getsize real do
  arquivo em disco** (o ia.py mede com `os.path.getsize`), `rotulo`, `url`, `cabe`; e
  `ativo_nome`/`ativo_rotulo` da linha `ATIVO|...`. Ou seja: **o app já recebia o tamanho
  em disco** — só mostrava ele sozinho, sem o esperado. `modelo_esta_instalado(nome)`
  consulta essa lista.
- **Download**: `iniciar_download()` (orig. 1757) → env `IA_MODELO_*` + `instalar-modelo.sh`
  em nohup; progresso/fim vigiados pelo `tique()` via `download-atual.txt`/`download.fim`.
- **Modelo ativo guardado**: no ia.py (`usar` aponta o symlink + reescreve
  `modelo-info.txt` + derruba o servidor); no app, `ativo_nome`/`ativo_rotulo` de
  `ler_modelos()`.
- **Máquina de estados do banner**: quem LIGA — (1) `tique()` fase `acordando` (linha ~720):
  `servidor_falhou = nao contem(log, "pronta")`; (2) `tique()` fase `pensando`: marcas
  `servidor-caiu.txt` (ARQ_CAIU) e `resposta-fallback.txt` (ARQ_FALLBACK) ligam a flag.
  Quem mostra: `montar_conversa()` (linha 2548) desenha o banner se `servidor_falhou`,
  com `falha_linhas` de `ler_motivo()` (linha 629, lê `motivo-ia.txt`) ou o texto genérico,
  + botão [Tentar de novo] (`ao_tentar`, linha 1754: zera flag+linhas e re-roda `detectar()`).
  Quem DEVIA desligar e não desligava: o caminho da **resposta real** — no `tique()` fase
  `pensando`, ao chegar `resposta.fim`, o código só LIGAVA a flag (marcas) e chamava
  `ler_motivo()` se ela estivesse ligada; **nada zerava `servidor_falhou` quando o turno
  era uma geração genuína**. Se o acordar inicial falhou (flag ligada) e depois um turno
  respondeu de verdade (sem marcas), a flag herdada sobrevivia → banner ao lado da
  resposta e do tok/s (o medidor atualiza em `ler_uso()`/`atualizar_medidor()`, no mesmo
  bloco). Era esse o defeito.

## O que mudou

### A1-a — Excluir modelo
- Novo estado `mod_excluir_nome` (linha 251) e novo callback **`ao_excluir_sel()`**
  (linha 2064, **0 parâmetros** — é o contrato que o motor passa a `botao`, verificado no
  fonte do motor: `chamar(w->callback, NULL, 0, ...)` para botão; 1 arg só para
  lista/área_clique/imagem; 0 para temporizador/ao_enviar).
- Na tela Modelos, nova fileira (a faixa existe sempre, padrão R2 da casa) com o botão
  **"Excluir o selecionado"** (linhas ~2713-2728), desenhado quando há modelo na
  prateleira. Ele opera sobre o modelo **selecionado na lista de instalados** — o
  paradigma desta tela é lista + seleção + ação (o mesmo do [Usar o selecionado]); não
  existe botão por linha neste motor (a lista é um widget único).
- **Confirmação em dois toques** (padrão da casa: `usuarios_terminal.propria` — 1º clique
  arma + explica, botão remonta como **"Confirmar exclusão?"**; o 2º executa):
  1º toque arma `mod_excluir_nome = <nome>` e põe em `mod_aviso` o texto
  "Excluir <rótulo> (<tamanho>)? Toque em Confirmar exclusão para apagar de vez." +
  remonta. Trocar a seleção (`ao_mod_sel`, linha 2003) ou mexer nos sugeridos
  (`ao_sug_sel`, linha 2028) **desarma**. Sem seleção válida, o callback não faz nada.
- **Execução**: `executar_cmd(["rm", "-f", <gguf>, <gguf>.info, <gguf>.tmp])` — argv sem
  shell (o mesmo mecanismo que o `tique()` já usa para apagar os arquivos de marca:
  `["rm", "-f", ...]`), com o caminho montado de `modelos_inst[mod_sel]["nome"]`, que vem
  da listagem do ia.py — **nunca de texto livre**. Apaga os três arquivos-irmão que o
  gerenciador cria por modelo (.gguf, .gguf.info do ia.py importar/listar e do
  instalar-modelo.sh, e o .tmp de download). Depois: `ler_modelos()` redesenha a
  prateleira sem o excluído, `mod_sel = -1`, `mod_aviso` confirma a exclusão e o espaço
  liberado (o espaço livre é consequência natural do `rm`).
- **Se era o ATIVO**: remove também o symlink `modelo.gguf` e o `modelo-info.txt`
  (senão o app apontaria para um arquivo inexistente), zera `servidor_falhou`/
  `falha_linhas` e põe `fase = "sem-modelo"` — exatamente o caminho que `detectar()`
  usa para "modelo ativo ausente" (a conversa cai na tela de baixar/escolher modelo).

### A1-b — Esperado × em disco
- Novos ajudantes `esperado_de(nome)` (linha 602: bytes do catálogo SUGESTOES; 0 = fora
  do catálogo) e `disco_de(nome)` (linha 614: o `bytes` de `modelos_inst`).
- **Prateleira** (linhas ~2662-2685): modelo do catálogo mostra
  `rótulo - esperado <fmt>, em disco <fmt>`; divergindo (bytes exatos diferentes),
  acrescenta **` - tamanho diferente do esperado`** (o padrão de aviso em texto do app,
  como "(ativo)"/"ja na estante"). Modelo importado (fora do catálogo, sem esperado
  conhecido) mantém a linha de sempre, só com o tamanho em disco.
- **Catálogo/sugeridos** (linhas ~2748-2765): mantém o esperado (`tam_txt`) e, se
  instalado, acrescenta `, em disco <fmt>` + o mesmo destaque de divergência, antes do
  "(ja na estante)".
- Formatação: `fmt_tamanho()` do próprio app, nos dois lados da comparação.
- **Mecanismo do tamanho em disco**: nenhum `stat` novo foi preciso — o `ia.py modelos`
  já devolve o `getsize` de cada arquivo no campo `bytes` que `ler_modelos()` guarda;
  a frente só passou a exibir esperado e disco lado a lado e a comparar os bytes exatos.

### A1-c — Banner que não apaga
- No `tique()`, fase `pensando`, ao chegar a resposta (linhas ~855-895): as marcas do
  turno viram variáveis (`caiu_turno`, `fallback_turno`). **Sem nenhuma das duas, o
  turno é uma resposta real → `servidor_falhou = falso` e `falha_linhas = []`** antes de
  `ler_uso()`/`adicionar_conversa()` e da remontagem — a tela nova nasce sem o banner,
  com a resposta e o medidor de tok/s. Com marca de queda ou de fallback, o
  comportamento da build131/132 fica intacto: flag ligada e `ler_motivo()` lê o
  `motivo-ia.txt` normalmente.
- [Tentar de novo] com sucesso: já estava correto e foi conferido — `ao_tentar()` zera
  flag+linhas e, no fim do `acordando`, `servidor_falhou = nao contem(log, "pronta")`
  volta a falso e `falha_linhas` é limpa. Nada mudou nesse caminho.

## Disciplina — verificações

- **Varredura de aridade** (método da auditoria: cruzar registros × definições, com o
  contrato conferido no fonte do motor build134 — botão/temporizador/ao_enviar = 0 args;
  lista/área_clique/imagem = 1 arg): **62 registros verificados** (40 botao, 5 lista,
  2 area_clique, 1 imagem, 13 temporizador, 1 ao_enviar) × 95 funções definidas →
  **0 desencontros**. Antes da edição, a mesma varredura na cópia limpa: 61 registros,
  0 desencontros (o +1 é o botão Excluir novo, com callback de 0 params).
- **Parse**: `propria.lexer` + `propria.Parser` de `~/workspace/linguagem-propria/propria.py`
  sobre o arquivo editado → **PARSE-OK** (244 stmts de topo; 240 antes).
- Nada de `trecho()` novo (o `trecho` do arquivo é função local pré-existente, definida
  na linha 381 desde antes desta frente — nenhum uso novo), nada de `erro err {}`
  (a exclusão usa `tentar { ... } erro {}`), nada de `nao x == ""` (a comparação nova é
  `mod_excluir_nome != m["nome"]`). Nenhuma assinatura existente mudou; nenhuma outra
  tela foi tocada (o acréscimo de 42 px na tela Modelos desloca a região rolável dela,
  que é calculada a partir de `y` — sem sobreposição).

## Ressalvas

1. O [Excluir] é **do selecionado**, não um botão físico por linha: a lista do motor é
   um widget único sem botões por linha, e toda a tela já funciona por
   seleção + ação ([Usar o selecionado]). Cada modelo instalado é excluível por esse
   caminho, com a mesma confirmação.
2. Se o modelo ativo for excluído com o llama-server de pé, o processo segue com o
   arquivo aberto na memória até ser derrubado pelo ia.py numa troca/`usar` — o app já
   não aponta para ele (symlink removido, fase sem-modelo), e o ia.py trata
   `modelo.gguf` ausente como "sem modelo". Não criei comando novo no ia.py porque o
   escopo desta frente é só a árvore de apps.
3. O aviso de exclusão armada mora em `mod_aviso`, que fica no fim da região rolável
   da tela Modelos: com a rolagem no topo e janela pequena, ele pode nascer fora da
   faixa visível — mas o botão remontado como "Confirmar exclusão?" é o sinal visível
   principal, sempre na faixa fixa.
4. A comparação de tamanhos é por **bytes exatos** (esperado do catálogo × getsize):
   um download íntegro bate byte a byte; qualquer diferença, mesmo de 1 byte, marca a
   linha — é o comportamento pedido (arquivo truncado aparece sem baixar de novo).

## Resumo (5 linhas, para a conversa principal)

Apps 9.3.33 pronto na build134: a tela Modelos ganhou [Excluir o selecionado] com
confirmação em dois toques ("Confirmar exclusão?"), apagando .gguf + .gguf.info +
.tmp por `rm` em argv com o nome vindo da listagem (se era o ativo, remove o symlink
e cai no caminho normal de ativo ausente). As linhas da prateleira e do catálogo
mostram esperado × em disco, com "tamanho diferente do esperado" quando divergem.
O banner "o modelo não subiu" agora apaga quando chega uma resposta real (turno sem
marca de queda/fallback limpa a flag no tique), sem tocar no comportamento de falha
das builds 131/132. Aridade: 62 registros × 95 funções, 0 desencontros; parse com o
parser do projeto: PARSE-OK. versao.txt = 9.3.33; build133 intacta.

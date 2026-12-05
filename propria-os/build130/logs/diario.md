# Build130 — diário

## 2026-12-06 — abertura
- SPEC lida (SPEC-ia-obsidian-omp.md manda). Base v27 publicada conferida:
  staging github-ota/v27 manifesto sha256 `8d13bc11…` = o publicado;
  anterior v26 `dc5549ec…`; motor 9.14, shell 9.5.11, desktop 9.4.21,
  apps 9.3.24, servicos 9.4.26.
- Árvores copiadas: comp-servicos ← build128 (9.4.26), comp-apps ← build129
  (9.3.24). Alvos: servicos **9.4.27** (ia.py), apps **9.3.25** (ia_conversa).
- Rig: guest a122 RODANDO (fixture 43 = conteúdo v27, modo UX), sockets
  a122-qmp/a122-ser vivos; serial via ser-cmd.py, cliques via qmp.py
  (escala 1280x800 do drv129).
- Desenho da implementação (ia.py):
  - Vault `dados/Notas/` (PROPRIA_IA_VAULT), `garantir_vault()` semeia a
    cópia do Manual-Propria.md SÓ se o vault não tiver nenhum .md.
  - Índice **v3**: chunks ganham `nota`/`titulo`; mapa `notas` com
    título/tags/links resolvidos (rótulo de link = nome do arquivo se
    único, senão o caminho); **dedupe por texto** (a cópia do vault vence
    a de ia-docs — e some a duplicação antiga manual-arquivo×pasta);
    **impressão digital** (mtime+tamanho por arquivo) no índice —
    carregar_indice reconstrói sozinho quando qualquer fonte muda.
  - `recuperar_contexto()`: primários = os que passam no portão da
    build128 dentro do top-3 (INTACTO); secundários = melhor trecho das
    notas ligadas a 1 salto das notas dos primários, marcados, disputando
    o MESMO orçamento de 3 trechos. Sem primário, sem expansão (o caminho
    "não sei" continua limpo).
  - Fontes: nota do vault cita "Título (§seção)"; legado segue
    "arquivo (§seção)". Lado a lado: `fontes-atuais.txt` gravado a cada
    perguntar (NOTA|id|titulo|secao / DOC|rótulo) — é dele que o app
    tira os links sugeridos do Guardar.
  - Comandos novos: `biblioteca` (mapa, SEM modelo), `guardar-nota`
    (JSON: título/texto/links; tira a linha "Fontes:" do fim; nunca
    sobrescreve — sufixo " 2", " 3"), `resumir-nota` (id por arquivo,
    modelo, stdout = só o resumo), `aplicar-resumo` (JSON: anexa ou
    SUBSTITUI a seção "## Resumo"; nota que começa com
    `<!-- nao-editar -->` ganha a filha "Resumo de X.md" com o link de
    volta).
- Desenho do app (ia_conversa 9.3.25):
  - Rodapé da conversa ganha na linha de status: [Biblioteca] sempre e
    [Guardar resposta] quando a última fala é da IA (some com a seleção
    ativa, que usa o mesmo canto p/ "Copiar seleção").
  - Tela Biblioteca: lista de notas (título + tags), detalhe com as
    ligações de saída CLICÁVEIS (navega de nota em nota, sem modelo),
    [Resumir esta nota].
  - Tela Guardar: título sugerido da última pergunta (campo editável),
    prévia da resposta, links sugeridos das fontes citadas, [Guardar]
    confirma — nada grava sem o toque.
  - Resumo: roda destacado (nohup + .fim, padrão da casa), proposta
    aparece inteira, [Aplicar] grava via ia.py.

## 2026-12-06 — código e testes locais
- ia.py 9.4.27 implementado (vault, índice v3, recuperar_contexto,
  fontes-atuais.txt, comandos novos). Sintaxe OK.
- **Teste unitário local (stdlib, vault de 6 notas com a cadeia
  A→B→C)**: mapa/grafo/tags OK; o pacote da pergunta-teste saiu
  [Horta (primário), Rega (primário), **Mistura da Terra
  (secundário, via link)**] e a fonte citada foi a nota C — sem
  expansão, C fica fora dos primários (provado no mesmo teste).
  Não-sei sem fontes OK; Guardar (sem a linha Fontes:, com o link
  sugerido, índice enxerga na pergunta seguinte) OK; aplicar-resumo
  anexa, substitui sem empilhar, e a nota `nao-editar` gerou a
  filha com o link de volta, original intacto.
- Semente: vault vazio → cópia do Manual criada (título lido do
  primeiro `#`: "Manual Completo da Linguagem Propria"); edição
  posterior do dono nunca é sobrescrita.
- ia_conversa.propria 9.3.25 implementado; parse OK no parser da
  linguagem.
- Empacotamento: **v28 manifesto sha256
  `96f2b82dd407a14ef0f163a7d02b3513ae3ecc39c3dfb32712828fdb47a387d7`**,
  anterior = v27 `8d13bc11…`; servicos 9.4.27 sha `c9034de4…`
  (372.241.990 B); apps 9.3.25 sha `3f60458b…` (111.957 B);
  motor/shell/desktop byte-exatos da v27; walk link manifesto-27
  byte-exato. **Fixture 44 sha256 `17f47574…`** (anterior = fixture
  43 `1ddee054…`; servicos com rótulo real 9.4.27, apps com rótulo
  de fixture 9.3.27 e conteúdo 9.3.25).
- Guest conferido por foto: desktop Propria UX, fixture v43
  aplicada, repo OTA http://10.0.2.2:8081 (throttle_server do host).
- Fixture 44 aplicada no guest (atualizar serial + reiniciar;
  historico ancorou o manifesto 44, corrente integra). Vault de
  prova plantado via Terminal do guest (7 notas). IA aberta:
  modelo ativo do guest = Ternary-Bonsai-8B-PQ2_0 (lento demais
  no guest: ~5 min sem concluir a 1a resposta) -> trocado pelo
  gerenciador para o Qwen3-1.7B padrao.
- Aceite item 5 (Biblioteca): PASSOU - mapa com as 7 notas e
  tags, detalhe com links, salto Calendario de Rega -> Mistura
  da Terra pelo link, tudo sem o modelo.
- Aceite item 1 (cadeia A->B->C): PASSOU - "qual a receita do
  adubo organico da horta?" respondeu a receita (3 partes de
  esterco curtido, 1 de cinza, 1 de borra de cafe) citando
  Horta da Casa, Calendario de Rega e Mistura da Terra (a nota
  C, que so entra pela expansao por link).
- Aceite item 2: **FALHOU** (regressao da build128) - "qual o
  maior animal da savana africana" -> "Nao sabe." COM fonte
  espuria: Manual-Propria.md (§`maior(lista)`). Duas causas:
  (a) o portao deixava passar 1 termo casado de 4 da pergunta
  (o trechinho da funcao maior(lista): nota 0,726, idf 3,63);
  (b) o detector de nao-sei nao conhecia a forma "nao sabe"
  (o 1.7B respondeu na 3a pessoa). CORRIGIDO no ia.py:
  cobertura no caminho do termo unico (pergunta com 3+ termos
  exige 2+ casados), piso de idf tambem nele, e "nao sabe"/
  "desconheco" nas admissoes. Teste local com o corpus real
  (Manual + ia-docs + vault): savana -> pacote vazio; cadeia
  intacta. servicos vira **9.4.28**; manifesto v28 regenerado:
  sha256 `eec8025e...` (staging NAO publicado). Fixture 45
  gerada (anterior = fixture 44) para a re-prova no guest.
- Fixture 45 aplicada no guest (so servicos baixou: 9.4.27 ->
  9.4.28; os demais componentes ja tinham os rotulos reais).
  RE-PROVA: item 2 PASSOU (savana sem fontes, contexto de 87
  tokens; telefone da oficina = nao-sei honesto sem fontes);
  item 1 sem regressao (mesma resposta, mesmas 3 fontes).
- Item 3 (Guardar): PASSOU - nota criada no vault com titulo,
  corpo sem a linha Fontes e Relacionado com os 3 links; na
  conversa seguinte a nota nova foi a 1a fonte citada.
- Item 4 (Resumir): PASSOU nos dois ramos - Contas da Casa
  ganhou a secao ## Resumo; Contrato (nao-editar) gerou a
  filha "Resumo de Contrato.md" com Fonte: [[Contrato]] e o
  original ficou intocado (cat conferido). Cada resumo levou
  ~5-9 min de geracao do 1.7B no guest (~0,3 tok/s).
- Prova de fogo do Tetris: nota "Receita do Tetris" plantada
  no vault (10 notas); geracao em fatias pelo shell serial
  `ia` com o Qwen3-1.7B do guest (o guest nao tem o Qwen3-8B;
  o Bonsai-8B do guest e lento demais ate para o chat).
- Prova de fogo CONCLUIDA (demonstracao): fatia 1 = esqueleto
  HTML real (matriz 20x10 certa; canvas 200x200 errado p/
  10x20; sem area lateral). Fatia 2 = SEM codigo: o 1.7B
  devolveu a lista da receita em topicos. Jogo nao completado
  - registrado cru no NOTAS-130. (Duas capturas iniciais se
  perderam por defeito do meu ouvinte serial; corrigido.)
- RODADA FECHADA: NOTAS-130.md escrito; staging v28 final =
  manifesto eec8025e... (servicos 9.4.28, apps 9.3.25, resto
  byte-exato da v27). NAO publicado - a conversa principal
  verifica e publica.

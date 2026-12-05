# Build130 — IA: biblioteca (Obsidian) + leitor (omp)

**Decisão do dono (2026-12-06 01:48 JST):** "Deixa de lado os pesos, quero implementar obsidian e omp."
A frente de pesos/modelos novos (Qwen3.8-27B, Qwen4-35B-A3B, upgrade do llama.cpp) sai da rodada.
A rodada da IA passa a ser ESTA: implementar o desenho Obsidian + omp sobre a IA Propria local.
Base: v27 (build129). Pacote alvo: **v28**. Trabalho pesado no rig KVM do notebook dele, como sempre.

## O que NÃO é
- Não é instalar o app Obsidian (Electron; fora do desenho do SO).
- Não é instalar o omp (Bun/Rust p/ glibc; o SO é musl enxuto).
- É implementar a FUNÇÃO dos dois, em Propria/Python, sobre o llama-server local existente (8084).

## Frente 1 — A biblioteca (lado Obsidian)
- Pasta-vault na partição de dados: `dados/Notas/` — arquivos `.md` comuns, subpastas livres.
  Formato 100% compatível com um vault do Obsidian: o dono pode abrir a mesma pasta no
  Obsidian do Debian/Windows e editar; a IA lê a pasta, não um formato próprio.
- Convenções respeitadas pelo índice: título = primeiro `#` ou nome do arquivo;
  links `[[nota]]` e `[[pasta/nota]]`; tags `#tag` no texto.
- Semente inicial: o Manual-Propria.md entra como primeira nota (cópia), para o aceite
  ter material real desde o primeiro boot.
- Edição dentro do Propria OS: o Bloco de Notas (v27) abre/edita os `.md` da pasta —
  sem app novo nesta rodada.

## Frente 2 — O leitor (lado omp)
- Índice v2 em ia.py (substituindo o TF-IDF puro de documentos):
  - Mapa da biblioteca construído SEM o modelo: notas, títulos, tags, grafo de links,
    trechos por seção (corte por títulos `##`).
  - Recuperação em duas passadas: (1) casamento por termos com idf (o portão de
    especificidade da build128 fica); (2) **expansão por links**: vizinhos a 1 salto das
    notas acertadas entram como contexto secundário, marcados como tal.
  - Orçamento honesto: o pacote de contexto respeita o teto atual (top-3 × 2400) —
    links disputam o mesmo orçamento, não somam além dele.
  - Citação: "Fontes:" passa a citar NOTAS (título + seção), só no caminho fundamentado
    (regra da build128 mantida).
- O índice reconstrói ao abrir o chat se o vault mudou (mtime/tamanho por arquivo);
  reconstrução é local e rápida — nunca chama o modelo.

## Frente 3 — Modo agente (passos sobre a biblioteca)
Ações da IA sobre o vault, sempre visíveis e confirmadas pelo dono no chat:
- **Guardar na biblioteca**: a resposta (ou a conversa) vira uma nota nova em
  `dados/Notas/`, com título e links sugeridos a partir das notas citadas.
- **Resumir nota**: escolhe uma nota, a IA grava um resumo como seção `## Resumo`
  na própria nota (ou nota-filha `Resumo de X.md` se a original for marcada
  como intocável por começar com `<!-- nao-editar -->`).
- Nada é gravado sem o toque dele em [Guardar]/[Aplicar] — mesmo espírito do
  "Enviar log": a IA propõe, o dono confirma.

## Aceite (guest, rig)
1. Vault de prova com ~6 notas ligadas entre si (incl. uma cadeia A→B→C):
   pergunta cuja resposta está em C, citada via A — a expansão por links tem de
   trazer C para o contexto e a fonte citada ser a nota certa.
2. Pergunta fora da biblioteca → "não sei" SEM fontes (regressão build128).
3. Guardar na biblioteca pelo chat → o arquivo existe no vault, com título/links,
   e o índice novo enxerga a nota na pergunta seguinte.
4. Resumir nota com confirmação → seção gravada; nota com `nao-editar` → nota-filha.
5. Sem modelo carregado, o mapa da biblioteca abre e navega (o leitor não depende
   da LLM para existir).

## Prova de fogo extra (aprovada pelo dono 2026-12-06 01:57)
- Ao fechar o aceite, rodar o **prompt do Tetris dele** (o texto completo com a lista
  obrigatória, entregue a ele em 2026-12-05) pelo pipeline novo no guest: a receita
  entra como nota do vault, o analista monta o dossiê e fatia a geração, o cérebro
  local (Qwen3-8B do guest) gera por partes com conferência da lista entre as partes.
- É demonstração, NÃO critério de aceite: registrar no NOTAS-130 o que saiu (completo?
  jogável? onde quebrou?) com a honestidade de sempre — sem promessa prévia de resultado.

## Fora desta rodada
- Upgrade do llama.cpp / modelos novos / contexto maior (suspenso pelo dono).
- Editor de notas dedicado, grafo visual, sincronização com outros PCs
  (a pasta é o contrato; sync é problema de outra rodada).
- Reranker neural (candidato futuro da camada de leitura, se o idf+links não bastar).

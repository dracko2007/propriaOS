# Núcleo IA Propria — Etapa 11

A IA local do Propria OS Server, com a linguagem Propria no comando.
**Fronteiras honestas (as combinadas):** nada de treinar do zero e
nada de "pensar sozinha". O "aprender" aqui é: (1) uma base de
consulta (RAG) que cresce com os documentos do usuário e (2) um
reajuste periódico (LoRA) sobre um modelo aberto pronto.

## (a) Serviço de modelo local

- **Software:** llama.cpp, binário `llama-server`, construído do
  fonte (cmake, `-DLLAMA_CURL=OFF`). Para o host de prova, build
  dinâmica Linux x86_64; para o OS, o mesmo fonte gera o binário
  que vai em `/opt/propria/sistema/ia/llama-server` no componente
  servicos (ver NOTAS do build100 para o que foi provado onde).
- **Endpoint usado:** o compatível com OpenAI do llama-server —
  `POST /v1/chat/completions` (e `GET /health` para o status).
- **Porta 8084**, somente rede local (regra LAN-only no nft do
  componente servicos, junto das demais portas do NAS).
- **Subida:** gancho no fim do `40-midia.start` (starter da imagem)
  → `sistema/ia/ia.sh`, com guarda anti-duplicidade por /proc e log
  em `dados/.sistema/ia/ia.log` — o padrão das Etapas 6/7/8
  (starters novos não entram na fila do OpenRC nesta base).
- **O modelo NÃO vai no pacote OTA.** Ele vive no disco de dados:
  `dados/.sistema/ia/modelo.gguf`. Chega pelo script
  `sistema/ia/instalar-modelo.sh` (download do HuggingFace) ou por
  cópia manual. Motivo: trocar de modelo não pode exigir reinstalar
  o serviço. Sem modelo, o serviço não sobe e o comando `ia`
  responde com a instrução — nada trava.
- **Modelo de teste desta etapa:** Qwen2.5-0.5B-Instruct Q4_K_M
  (GGUF, HuggingFace `Qwen/Qwen2.5-0.5B-Instruct-GGUF`) — pequeno
  de propósito: prova o pipeline; o uso diário no R620 pede um
  7–14B quantizado no mesmo lugar.

## (b) A linguagem no comando

- **Shell do OS:** `ia <pergunta>`, `ia resumir`, `ia status`,
  `ia reindexar` (componente shell). Sem o serviço no ar, a
  resposta é uma mensagem clara (e a camada de consulta ainda
  devolve o trecho mais relevante dos documentos, quando há).
- **Biblioteca `modulos/ia.propria`:** `ia_url()`, `ia_no_ar()`,
  `ia_perguntar(texto)` (direto ao modelo, via `requisicao()`) e
  `ia_perguntar_com_fontes(texto)` (via RAG, devolve
  `{resposta, fontes}`). A URL é configurável pela variável de
  ambiente `IA_URL` (padrão `http://127.0.0.1:8084`).
  Exemplo rodável: `exemplos/ia_exemplo.propria`.

## (c) RAG sobre os documentos do usuário

- **Fontes indexadas:** o Manual (`Manual-Propria.md`), a
  documentação da linguagem (ESPECIFICACAO.md, GUI.md,
  guia-simples.md — cópias em `/opt/propria/ia-docs/` no aparelho)
  e a pasta `dados/documentos/` (nasce vazia; o usuário joga
  `.md`/`.txt` lá).
- **Desenho honesto de v1:** divisão em trechos por seção (títulos
  markdown), cada trecho com fonte+seção; recuperação por
  **sobreposição de termos com TF-IDF caseiro** (só biblioteca
  padrão do Python) — **sem modelo de embeddings** nesta versão.
- **Citação determinística:** os top-k trechos entram no prompt
  com os rótulos, mas quem imprime `Fontes: Manual-Propria.md
  (§...), ...` é a **camada de consulta** (`sistema/ia/ia.py`), a
  partir dos metadados dos trechos recuperados — nunca o modelo.
- **Índice:** `dados/.sistema/ia/indice.json`. Reindexa na subida
  do serviço quando algo mudou, com `ia reindexar` no shell ou
  `ia.py indexar`.

## (d) Ajuste fino "Propria" (LoRA) — dataset + receita

Divisão de camadas (a combinada, sem exceção):

| Faixa | Papel |
|---|---|
| 7–14B QLoRA na Tesla T4 16 GB | **alvo do ajuste fino** (7–8B confortável, 14B apertado) |
| 70B denso (4-bit ≈ 40 GB) | **só inferência**, na RAM do R620 |
| Qwen3-235B-A22B MoE (235B/22B ativos, Apache-2.0; 4-bit ≈ 120–136 GB) | **só inferência**, na RAM planejada de 512 GB |

Fine-tuning dos grandes está fora: FT completo de 70B ≈ 1,1 TB de
estados de treino; QLoRA de 70B pede ~48 GB de VRAM. Um upgrade
futuro (nota, não requisito) — NVIDIA L4 24 GB low-profile —
subiria o teto do ajuste para ~32B QLoRA.

- **Dataset:** `dataset/dataset.jsonl`, gerado por
  `ia/gerar_dataset.py` (reexecutável) a partir do Manual, dos
  exemplos e dos apps reais do projeto — nenhum par inventado.
  Formato JSONL "messages" (padrão TRL/peft). Contagens e amostras:
  NOTAS do build100 e a saída do gerador.
- **Receita:** `ia/treinar_lora.py` — HF transformers + peft +
  bitsandbytes + TRL (SFTTrainer), QLoRA 4-bit NF4, r=16, alvo
  7–14B na T4. Comandos exatos no cabeçalho do script.
  `--validar` confere o dataset sem GPU.
- **Prova neste ambiente:** ver NOTAS do build100 (o que foi
  provado aqui × o que roda na máquina do usuário).

## (e) Gancho no Saúde

- `ia resumir` no shell: lê os eventos recentes
  (`dados/.sistema/eventos.log`) e os logs/estado do backup e pede
  ao modelo um resumo curto em português simples. A camada de
  consulta ainda lista, por leitura direta dos logs, os problemas
  detectados (linhas com falha/erro/alerta) — o resumo não depende
  só da boa vontade do modelo.
- **Classificação de fotos no app Fotos: só desenho, não
  implementada.** Passo seguinte: um modelo de visão local
  (ex.: llama.cpp multimodal) classificaria as fotos de
  `dados/midia` em categorias gravadas num índice ao lado das
  fotos; o app Fotos só leria o índice. Fica desenhado aqui e
  fora desta etapa.

## (f) Reajuste periódico (mensal)

- `sistema/ia/reajuste-mensal.sh`: (1) reindexa o RAG, (2)
  regenera o dataset incluindo documentos novos de
  `dados/documentos/`, (3) roda o QLoRA de atualização
  (`IA_TREINAR_CMD`) e guarda o adaptador com carimbo
  `dados/.sistema/ia/adaptadores/AAAA-MM/`.
- **Agendamento:** o `ia.sh` arma um laço diário que dispara o
  reajuste no dia `IA_DIA_REAJUSTE` (padrão: dia 1), uma vez por
  mês (marca em `dados/.sistema/ia/ultimo-reajuste.txt`) — o mesmo
  espírito do laço horário da Etapa 6.
- O treino em si roda **na máquina do usuário** (GPU dele); aqui
  prova-se a coleta e a regeneração do dataset.

## Projeções para o R620 (PROJEÇÕES — não medições)

- Inferência do 70B 4-bit e do Qwen3-235B-A22B 4-bit na RAM de
  512 GB (CPU, llama.cpp): ordem de **poucos tokens/s** (estimativa
  por largura de banda de memória DDR3 do R620; serve para
  consultas pesadas de RAG, não para conversa fluida). O modelo de
  conversa diária é o 7–14B ajustado, na T4 ou na RAM.
- Ajuste 7–14B QLoRA na T4 16 GB: viável pela memória (4-bit +
  LoRA); tempos dependem do tamanho do dataset — **nenhum tempo é
  prometido**: ainda não foi medido em hardware real.

# Etapa 11 — Núcleo IA Propria (build100)

IA local do Propria OS Server, com a linguagem Propria no comando.
Fronteiras: nada de treinar do zero; "aprender" = RAG que cresce +
reajuste LoRA periódico. Modelos grandes = só inferência.
Documento de desenho completo: `linguagem-propria/NUCLEO-IA.md`.

## Versões publicadas (repo build100/repo, manifesto v7)

| componente | versão | arquivo | bytes | sha256 |
|---|---|---|---|---|
| motor | 9.4 | motor-9.4.tar.gz | 123557 | 37ee03a8857b62058775cfe40d7efd93d98ac1ef8b0c82b1021a7ec2359ed890 |
| desktop | 9.2.2 | desktop-9.2.2.tar.gz | 11502 | 881e543a0591af1128bbf942c80f529af77c69052a986cf343e79cd898339bbf |
| apps | 9.3.1 | apps-9.3.1.tar.gz | 10570 | 157e3a011b601e7415faa1dd36b9ff4d8e53fb40e62b6eb2232f6b840e9d43f7 |
| shell | 9.5.0 | shell-9.5.0.tar.gz | 20125 | 17503dee17daba2c90a5835b1ad7a6af39d60939b942761f4cc8f0a8d9a1ec9d |
| servicos | 9.4.0 | servicos-9.4.0.tar.gz | 258332001 | f5bd53901aa9e8b4cb1d7b3dcfb6375f244dcec07cb47201f9c4a0cae1f6cb41 |

Manifesto **v7**: sha256
`5cd8f5b688216ba2aee76f4d33431fc6a2f78e06d159f2d01f25eb8ddb7311e7`,
"anterior" = sha do v6
(`62e812f695f6af1bf1468e25622b48742c16665e0111e48c6a214f698252750e`),
assinatura Ed25519 verificada com a chave pública do projeto.

## (a) Serviço de modelo local [servicos 9.4.0]

- llama.cpp `llama-server` construído do fonte (tarball master do
  GitHub, cmake, `-DLLAMA_CURL=OFF -DGGML_OPENMP=OFF`) **duas
  vezes**: host glibc (prova) e **musl no chroot Alpine 3.21**
  (build89/root89, gcc 14.2) — o binário musl + libs
  (libllama/libggml/libmtmd + libssl/libcrypto/libstdc++ de apoio)
  vão no componente em `opt/propria/sistema/ia/` (29 MB), com
  `LD_LIBRARY_PATH` no ia.sh.
- Endpoint: compatível com OpenAI — `POST /v1/chat/completions`,
  `GET /health`. Porta **8084**, somada à lista LAN-only do nft.
- Subida: gancho no fim do `40-midia.start` → `sistema/ia/ia.sh`
  (guarda /proc, log em dados/.sistema/ia/ia.log); o
  `99-ia.start` é o ponto oficial para imagens futuras.
- **Modelo fora do pacote**: `dados/.sistema/ia/modelo.gguf`,
  instalado por `sistema/ia/instalar-modelo.sh` (download HF) ou
  cópia manual. Sem modelo, nada sobe e o `ia` orienta.
- Modelo de teste: **Qwen2.5-0.5B-Instruct Q4_K_M** (GGUF,
  `Qwen/Qwen2.5-0.5B-Instruct-GGUF`), 491.400.032 bytes,
  sha256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.

## (b) Linguagem no comando [shell 9.5.0 + linguagem]

- Shell: `ia <pergunta>`, `ia resumir`, `ia status`,
  `ia reindexar` (dispatch novo; ajuda atualizada; sintaxe
  conferida rodando o shell no motor Python).
- Biblioteca `linguagem-propria/modulos/ia.propria`:
  `ia_url()` (env `IA_URL`, padrão 127.0.0.1:8084), `ia_no_ar()`,
  `ia_perguntar()` via `requisicao()`, e
  `ia_perguntar_com_fontes()` delegando ao ia.py do aparelho.
  Exemplo: `exemplos/ia_exemplo.propria` — rodado no motor C
  contra o serviço (logs/aceite2-propria.txt).

## (c) RAG [servicos: sistema/ia/ia.py + ia-docs]

- Fontes: Manual-Propria.md + ESPECIFICACAO.md + GUI.md +
  guia-simples.md (cópias em `opt/propria/ia-docs/`) e
  `dados/documentos/` (criada pelo ia.sh).
- Trechos por seção markdown com fonte+seção; recuperação por
  **TF-IDF caseiro** (stdlib) — sem embeddings, declarado.
- **Citação determinística**: `Fontes:` impresso pela camada de
  consulta a partir dos metadados — nunca pelo modelo.
- Índice em `dados/.sistema/ia/indice.json` (245 trechos com as 4
  fontes); reindexa na subida se algo mudou, ou `ia reindexar`.

## (d) LoRA — dataset + receita [linguagem: ia/ + dataset/]

- Dataset `linguagem-propria/dataset/dataset.jsonl`: **162
  pares** gerados por `ia/gerar_dataset.py` (reexecutável) —
  Manual 136, apps 17, exemplos 9. Formato JSONL "messages".
  Amostras no relatório da etapa. Validado por
  `treinar_lora.py --validar` (162 válidos, 0 erros).
- Receita `ia/treinar_lora.py`: transformers+peft+bitsandbytes+
  TRL, QLoRA 4-bit NF4 r=16 — alvo **7–14B na Tesla T4 16 GB**
  (a divisão de camadas completa está no NUCLEO-IA.md; 70B e
  Qwen3-235B-A22B são só inferência na RAM do R620).
- **Micro-ajuste provado NESTE ambiente (CPU)**: Qwen2.5-0.5B,
  LoRA r=8 (540.672 parâmetros treináveis), 16 exemplos do
  dataset real, 6 passos — loss 3,4185 → 3,0715; adaptador salvo
  em `build100/treino/adaptador-micro/`
  (adapter_model.safetensors, 2.175.168 bytes). Prova de
  pipeline, não de qualidade. Script: treino/micro_treino.py.

## (e) Gancho no Saúde

- `ia resumir` (shell → ia.py resumir): lê eventos.log +
  backup-loop.log/estado e pede o resumo ao modelo; a camada de
  consulta anexa os problemas por **leitura direta** das linhas
  de falha/erro/alerta. Prova com log plantado (backup falho +
  alerta SMART): os dois problemas mencionados
  (logs/aceite4-resumir.txt). Ressalva honesta: o modelo de 0,5B
  abriu o resumo com "Está tudo bem:" mesmo havendo problema —
  o conteúdo e a lista determinística citam os problemas; com o
  modelo diário (7–14B) a redação melhora, mas a rede de
  segurança é a leitura direta, não o modelo.
- Fotos: classificação **só desenhada** no NUCLEO-IA.md (modelo
  de visão = passo seguinte). Não implementada.

## (f) Reajuste mensal

- `sistema/ia/reajuste-mensal.sh`: reindexa, regenera o dataset
  (inclui documentos novos de dados/documentos — o gerador ganhou
  essa fonte) e roda o QLoRA via `IA_TREINAR_CMD` na máquina do
  usuário. Laço diário armado pelo ia.sh dispara no dia
  `IA_DIA_REAJUSTE` (padrão 1), 1×/mês (marca
  ultimo-reajuste.txt).
- Provado aqui: coleta+regeneração com um documento novo de
  teste (loja.md) → dataset mensal de 163 pares incluindo o
  documento (logs/aceite6-reajuste.txt). O treino em si é GPU do
  usuário.

## Aceite — provas neste ambiente (logs/)

1. **llama-server no ar + curl**: host glibc E musl no chroot
   responderam `/health` e `/v1/chat/completions`
   (logs/aceite1-curl.txt, logs/chroot-server.log).
2. **`ia` responde**: (i) pela biblioteca Propria no motor C
   contra o serviço do host — ia_no_ar, pergunta direta e
   pergunta com fontes (logs/aceite2-propria.txt); (ii) no
   **layout do OS dentro do chroot Alpine**: ia.sh subiu o
   serviço pela porta 8084, indexou 245 trechos e
   `ia.py perguntar` respondeu com fontes
   (logs/aceite-chroot-ia.txt). QEMU guest: NÃO rodado nesta
   etapa (o chroot musl cobre binário+serviço+scripts; o boot
   completo fica para o ciclo de teste com imagem).
3. **RAG com fonte**: "o que faz executar_cmd() e por que ele é
   mais seguro que sistema()?" → resposta correta citando
   `Manual-Propria.md (§executar_cmd(lista))`
   (logs/aceite2-rag.txt). sha256 idem via guia/ESPECIFICACAO.
4. **Resumo do Saúde**: menciona backup falho e alerta de disco
   plantados (logs/aceite4-resumir.txt).
5. **Dataset/pipeline**: dataset válido + micro-ajuste CPU com
   adaptador salvo (acima).

## Velocidade MEDIDA aqui

Método: `timings` do próprio llama-server (POST
/v1/chat/completions), célula compartilhada de 1,5 CPU, modelo
0,5B Q4_K_M, `--threads 4`:

- Geração: **18,4 tok/s** (60 tokens) e **15,3 tok/s** (128
  tokens) — logs/velocidade.txt e aceite1.
- Prompt: 47,8 tok/s (44 tokens, cache frio parcial) a 103 tok/s
  medidos no chroot (37 tokens); varia com cache/carga.
- No chroot musl, mesma ordem de grandeza.

## Projeções para o R620 (PROJEÇÕES — não medições)

- 70B 4-bit (~40 GB) e Qwen3-235B-A22B 4-bit (~120–136 GB) na RAM
  planejada de 512 GB, CPU: poucos tok/s (estimativa por largura
  de banda DDR3) — consultas pesadas de RAG, não conversa.
- Conversa diária: 7–14B quantizado (T4 ou RAM), ordens de
  grandeza acima do 0,5B desta prova.
- QLoRA 7–14B na T4 16 GB: viável por memória; **nenhum tempo de
  treino é prometido** — não medido em hardware real.
- L4 24 GB low-profile subiria o teto de ajuste a ~32B (nota).

## Limitações honestas

- Qualidade do 0,5B é a de um modelo de prova: respostas curtas
  às vezes parafraseiam errado (ex.: prefixo do resumo; uma
  resposta genérica sobre "linguagem"). O desenho (RAG com
  citação determinística + leitura direta dos problemas) foi
  feito para não depender da qualidade dele.
- TF-IDF v1 erra quando a pergunta usa palavras genéricas de
  outra seção (visto: "chaves do dicionário que requisicao
  devolve" caiu em chaves()/valores()). Embeddings = evolução.
- O binário musl foi provado no chroot da mesma família Alpine
  3.21 da imagem, não num boot QEMU completo desta etapa.
- Servicos cresceu 247 MB → 258 MB (o Núcleo: binário+libs 29 MB
  brutos, ~11 MB comprimidos no pacote).

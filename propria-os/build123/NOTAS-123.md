# build123 — IA que finalmente responde (v22)

Rodada do dono, a partir da foto do hardware real na v21: ele digitou
"oi" na conversa da IA e recebeu `Servico de IA indisponivel
(URLError)` + um trecho aleatório do Manual sobre `aparar(texto)`.
Aceite inteiro no rig KVM do dono (guest 1366×768, disco a122.qcow2,
que estava na v21), screenshots lidos um a um em
`build123/aceite/provas/`.

## 1. DIAGNÓSTICO — por que o modelo nunca subia (a causa raiz)

Não era a troca Qwen2.5→Qwen3, nem o caminho do .gguf, nem a VM:
era **instrução ilegal de CPU**.

- No guest, `llama-server.log` mostrava 4 tentativas com apenas
  `llama_server: initializing...` e morte imediata.
- Rodando em primeiro plano: **rc=132 = SIGILL** logo no início
  (`llama-server --version` roda normal, rc=0).
- A `libggml-cpu.so.1.1.1` embarcada tinha **14.951 instruções
  AVX-512 (zmm)**. O CMakeCache da árvore da etapa 11
  (`build89/root89/root/llama.cpp/build/`) confirma:
  **`GGML_NATIVE=ON`** — a lib foi compilada na CPU do sandbox,
  que tem AVX-512, e herdou o conjunto inteiro.
- A CPU do dono (e a do guest, `-cpu host` no mesmo notebook) é um
  **Intel i7-4702MQ (Haswell): AVX2/FMA/F16C, SEM AVX-512**.
  O processo morria na primeira instrução zmm executada.
- Isso explica o parcial que atravessou as builds 119 e 122
  ("llama-server morre no initializing no guest") E a falha no
  hardware real do dono: mesma classe de CPU. Nunca foi a VM.
- As demais libs embarcadas têm 0 zmm (os zmm do libcrypto são
  código com despacho em runtime da OpenSSL — seguro).

### A correção

Rebuild SÓ da `libggml-cpu` no chroot Alpine da build89
(gcc 14.2.0), com baseline explícito x86-64-v3:

```
cmake -DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_AVX2=ON -DGGML_FMA=ON \
      -DGGML_F16C=ON -DGGML_BMI2=ON -DGGML_SSE42=ON \
      -DGGML_AVX512=OFF -DGGML_AVX512_VBMI=OFF -DGGML_AVX512_VNNI=OFF \
      -DGGML_AVX512_BF16=OFF -DGGML_AVX_VNNI=OFF
make -j2 ggml-cpu
```

Nova lib: 1.588.232 B, **0 zmm**, 20.057 ymm (AVX2) — roda de
Haswell em diante (inclui o Ryzen 7 1700X da máquina de projeto).
Provada primeiro por injeção a quente (`LD_LIBRARY_PATH=/tmp/ialib`):
o servidor **carregou o Qwen3-1.7B Q8_0, /health OK em ~17 s** e
respondeu completion em português. Depois provada de novo pelo
caminho de produção, via OTA (abaixo).

⚠️ Nota de futuro: o R620 (Xeon E5 v2, Ivy Bridge) é só AVX — sem
AVX2. Se um dia o serviço de IA rodar nele, precisa de OUTRA lib
(baseline v2). Não construída nesta rodada.

## 2. ZERO JARGÃO (ia.py, servicos 9.4.21)

- `perguntar()` não monta mais `"Servico de IA indisponivel (%s)"`:
  nenhuma exceção aparece para o usuário, em nenhum caminho.
- `resumir()` idem — provado no guest com o servidor fora do ar:
  a saída começa com *"O serviço de IA não respondeu agora; segue
  a leitura direta dos logs."* (arquivo de teste removido depois).
- Na conversa (apps 9.3.19): o estado "o modelo não subiu" ganhou o
  botão **"Tentar de novo"** (`ao_tentar()` re-roda a detecção) —
  antes a janela só informava. Ciclo provado em guest: falhou →
  Tentar de novo (ainda quebrado) → falhou de novo, sem travar →
  causa removida → Tentar de novo → "Acordando a IA…" → pronta
  (provas 08 e 09).

## 3. RESPOSTA FÁCIL (ia.py)

Calibração medida no índice real do guest (245 trechos) antes de
desenhar a regra: o cosseno TF-IDF sozinho NÃO separa lixo de
pergunta real — "oi" marcava 0.541 (inflação de IDF de termo raro),
enquanto perguntas verdadeiras marcavam 0.127–0.284. A regra final
é determinística, em camadas:

1. **Conversa fiada** (saudações, obrigado, tudo bem, tchau) e
   **perguntas sobre a própria assistente** ("quem e voce") são
   respondidas por tabela fechada normalizada — sem RAG, sem
   modelo, sem fontes. Sem essa camada, "quem e voce" casava com
   o "você" de um capítulo do Manual; e o modelo cru se dizia
   "um modelo da Alibaba rodando na nuvem" — agora há também uma
   mensagem de sistema fixa (`SISTEMA_IA`: "Você é a IA Propria…
   roda nesta máquina, sem internet") em toda chamada ao modelo.
2. **Tokenização refeita**: dobra de acentos (versão==versao) +
   radical pobre consistente dos dois lados ("atualizo" casa com
   "atualizar/atualização"; "comando" com "comandos"). Sem isso,
   perguntas reais caíam fora do corte por UM termo flexionado —
   medido: "como atualizo o sistema" e "o que faz o comando
   versao" voltaram a casar com os trechos certos. O índice ganhou
   `versao: 2`; índice velho é reconstruído na hora (nunca casa
   pergunta nova com índice velho em silêncio).
3. **Corte de relevância**: trecho só é relevante com ≥2 termos
   distintos casados e nota ≥0,10 — OU 1 termo único de ≥4 letras
   com nota ≥0,30 (o caso consulta-de-definição, "aparar" 0,453).
   Abaixo disso: **"Não achei isso nos seus documentos."** — sem
   despejar o trecho "menos pior".
4. **Com o modelo no ar**: trecho relevante → resposta sintetizada
   SÓ do contexto + fontes citadas; sem trecho relevante → o
   modelo responde a pergunta geral por si (é uma conversa:
   "qual a capital da Franca" → "A capital da França é Paris.",
   sem fontes). Modelo falhando no meio → cai para o trecho
   relevante em silêncio, ou para o "Não achei…".
5. **Contexto curto de propósito**: medido no guest — avaliar
   ~450 tokens de prompt levou ~60 s nesse CPU; os 3 trechos
   inteiros de antes (~2.200 tokens) estouravam a chamada e a
   resposta degradava. Agora vão os top-2 trechos, cortados em
   1.200 caracteres, e as fontes citadas são as dos trechos
   efetivamente enviados. Pergunta de documento com o modelo no
   ar: **46 s** medidos, resposta certa com fonte. Timeout da
   chamada: 120→240 s.

Bateria completa (modelo fora e no ar) rodada no guest contra o
ia.py novo: saudações → tabela; "aparar" → definição + fonte;
"como atualizo o sistema" → §8.3 + fonte; capital/copa → "Não
achei…" sem o modelo e resposta livre com o modelo; receita de
bolo → "Não achei…" nos dois modos sem trecho (com o modelo, uma
tentativa foi interrompida por uma geração abandonada ocupando o
servidor — comportamento de fila do llama.cpp, não do app).

## 4. ROBUSTEZ DO ACORDAR (garantir_servidor)

- **Fail-fast**: se o processo morre durante a espera (era o caso
  do SIGILL: morria em ~2 s), não espera mais os 90 s inteiros.
- **Pidfile** `llama-server.pid` gravado a cada subida; processo
  velho PRESO (pid com >100 s e sem saúde) é encerrado e a subida
  recomeça limpa; pid recente = outra subida em andamento, só
  espera (sem matar nem duplicar).
- Em falha, o rabo do log vai para `ultimo-erro-ia.txt` (suporte
  lê; o usuário nunca vê). Contrato do `acordar`
  (pronta/falhou/sem-modelo) inalterado.

## 5. OTA v22 — pacote e aceite

- servicos **9.4.21** (ia.py + libggml-cpu nova) e apps **9.3.19**
  (ia_conversa com Tentar de novo). Motor 9.9, shell 9.5.10 e
  desktop 9.4.11 inalterados.
- servicos-9.4.21.tar.gz: sha256
  `e40f0a88ba9ffae045475353aa8b64a95448a80bd021494cd66b4aa413fd21c5`
- apps-9.3.19.tar.gz: sha256
  `8fee873b8878be34a2740e65651ea083cf1f40dadfed6c3c9fb1b37abc67aea2`
- manifesto v22: sha256
  `bdeb3ff346a6b2a317960424cb4f488f20bd864aa4da94f6609122797088c370`,
  anterior = `ccdefd33…` (v21 publicada), assinatura Ed25519
  verificada com a chave pública do workspace.
- Staging em `github-ota/v22/` com `manifesto-21.json/.sig`
  byte-exatos (walk link). **NÃO subido ao GitHub** (ordem da
  rodada; sobe no toque do dono, par da 21 primeiro).

### Aceite no guest (o caminho real, sem injeção)

O guest atualizou pela shell: `atualizar` → assinatura verificada
→ "Corrente de manifestos: encadeamento conferido" → baixou
apps 9.3.17→9.3.19, desktop 9.4.10→9.4.11 e servicos 9.4.18→9.4.21
→ reboot → aplicador de boot aplicou: `manifestos/indice.txt`
ganhou `22.json=bdeb3ff3…` e os três arquivos alterados conferem
byte a byte com as árvores da build123 (ia.py `e3dce84f…`,
libggml-cpu `4bbfb9b3…`, ia_conversa.propria `380f0ace…`).

**Reparo de fixture (declarado)**: o guest guardava como "21.json"
um manifesto INTERMEDIÁRIO da build122 (apps 9.3.17/desktop
9.4.10, hash `5520e5fb…`), não o publicado (`ccdefd33…`) — por
isso o primeiro `atualizar` recusou, alto e certo ("historico
NAO confere - nada foi aplicado"). O aceite restaurou o
21.json/indice.txt guardados para os bytes publicados (o estado
de produção real, que é onde a v22 encadeia) e repetiu: passou.
No notebook do dono, que aplicou a v21 publicada, esse reparo
não existe — a cadeia já está no `ccdefd33…`.

### Os três estados, provados na GUI (screenshots lidos)

- **C — modelo novo** (provas 02–05): conversa abre → "Acordando
  a IA…" → **pronta pelo caminho de produção** (a lib instalada
  pelo OTA, sem nenhum truque de LD_LIBRARY_PATH). "oi" →
  saudação da tabela; "o que faz o comando versao" → "O comando
  `versao` exibe a versão do sistema operacional." +
  `Fontes: Manual-Propria.md (§sistema(comando))`; "qual a
  capital da Franca" → "A capital da França é Paris." (livre,
  sem fontes). X fecha a conversa (provado).
- **B — modelo antigo** (prova 06): banner "Modelo antigo no
  disco (anterior ao Qwen3)… a troca é sua escolha:" + botão
  "Trocar pelo Qwen3 1.7B". Nunca forçado. (A detecção é pela
  presença/conteúdo do `modelo-info.txt`, como desenhado na
  build122 — o estado foi simulado afastando o info, com o
  .gguf do Qwen3 no lugar.)
- **A — sem modelo** (prova 07): "O modelo da IA ainda NÃO está
  nesta máquina… (Qwen3-1.7B, fonte oficial Qwen, ~1,8 GB, uma
  vez só)" + botão "Baixar o modelo agora".
- **Falha de subida** (provas 08–09): banner em linguagem simples
  + "Tentar de novo" funcionando nos dois sentidos.
- Mantido: nada sobe no boot (o serviço só acordou ao abrir a
  conversa), fontes citadas nas respostas de documento.

## Parciais e notas honestas

- O download do modelo pelo botão (estados A/B) NÃO foi
  re-executado nesta rodada (1,83 GB da HuggingFace dentro do
  guest); o caminho é o mesmo `instalar-modelo.sh` que instalou
  o modelo deste próprio guest na build122.
- Tempo de resposta com o modelo neste CPU: ~45–90 s em
  pergunta de documento, ~20–40 s em pergunta livre. É o preço
  do Q8_0 de 1,7B em 4 threads Haswell — funciona, sem pressa.
- A identidade de fábrica do Qwen ("sou da Alibaba") é contida
  pela mensagem de sistema e pela tabela de identidade; uma
  pergunta de identidade FORA da tabela, com o modelo no ar,
  depende dele seguir a mensagem de sistema (seguiu nos testes).
- O `pkill -x llama-server` do BusyBox NÃO matou o servidor nos
  scripts de aceite (o `pidof` achou o processo vivo depois) —
  nos scripts de produção nada depende disso (quem mata/gerencia
  é o garantir_servidor, por pidfile). Fica o registro: em
  scripts futuros, usar pidof/kill por pid.
- Arquivos extras pré-existentes em `github-ota/v22/`
  (apps-9.3.15, desktop-9.4.9, servicos-9.4.14, de 03/dez) foram
  deixados como estavam; a publicação usa os arquivos nomeados
  no manifesto.
- Rig ao fim: VM a123 desligada; o disco `a122.qcow2` fica como
  o disco instalado de teste, agora na v22; o fixture
  `~/propria-aceite/repo122/` passa a servir a v22 (com o par
  manifesto-21 de walk link) e o http.server segue na 8077.

## Arquivos da rodada

- Árvores: `build123/comp-servicos` (9.4.21), `build123/comp-apps`
  (9.3.19); pacotes em `build123/pacote/`.
- Staging: `github-ota/v22/` (manifesto.json/.sig,
  manifesto-21.json/.sig, os dois tarballs).
- Provas: `build123/aceite/provas/` (00–11).

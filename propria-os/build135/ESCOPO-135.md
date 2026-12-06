# build135 — modo nuvem (Gemini) na IA do Propria OS + Tarefas local com endpoints

Decisões do dono (2026-12-06 23:43–23:47):
1. **A nuvem (Gemini, camada gratuita) é o motor PRIMÁRIO/padrão da IA do OS**;
   o LLM local vira a **reserva** (sem internet, sem chave ou cota esgotada →
   cai para o local, com o aviso honesto de sempre).
2. O Tarefas servido pelo OS (127.0.0.1:8085) demora ~10 s para trocar de
   questão porque chama endpoints que não existem localmente e pendura até o
   timeout. Correção em duas camadas: **(a)** os fluxos não podem travar
   (timeout curto + degradação silenciosa) e **(b)** o OS passa a servir os
   endpoints **localmente** — `/api/professor` (e `/api/tts` se o caminho de
   TTS provar) apoiados no próprio motor de IA do OS (nuvem primária, local
   reserva). Os endpoints de produção (Vercel) continuam para o app aberto
   fora do OS.

## Contrato entre frentes (fixo, não renegociar sem o coordenador)

- Chave: `dados/.config/ia-nuvem.conf`, modo **600**, linhas
  `GEMINI_API_KEY=...`, `GEMINI_MODELO=gemini-3.6-flash` (padrão, editável),
  `GEMINI_URL=` opcional (override p/ testes; padrão = endpoint real do
  Google). NUNCA chave embutida em imagem/OTA (regra da casa).
- Provedor escolhido: app grava `IA_DIR/provedor-atual.txt` = `nuvem` ou
  `local`. Sem o arquivo, o ia.py assume `nuvem` se houver chave, senão
  `local`.
- Origem do turno: ia.py grava `IA_DIR/resposta-origem.txt` =
  `nuvem`|`local`|`fallback` ao fim de cada turno de `perguntar`.
- Motivos novos em `motivo-ia.txt` (`codigo|detalhe`): `nuvem-rede`,
  `nuvem-chave`, `nuvem-cota`, `nuvem-erro`, `nuvem-sem-chave` — traduzidos
  em linguagem simples no `_linha_motivo()` do ia.py E no `ler_motivo()` do
  app.
- CLI nova no ia.py: `nuvem estado` → `configurada <modelo>` ou
  `nao-configurada`; `nuvem configurar @arquivo` (lê a chave do arquivo,
  grava a conf 600 e APAGA o arquivo-fonte; imprime `ok`/`erro`);
  `nuvem testar` (chamada mínima ao Gemini; grava `IA_DIR/nuvem-teste.txt`
  = `ok` ou `erro <codigo>` e imprime o mesmo); `nuvem apagar` (remove a
  chave; imprime `ok`).
- Superfície pública no ia.py: `gerar_texto(mensagens, max_tokens, timeout)`
  → `(texto, origem)`: nuvem primária quando é o provedor efetivo e há
  chave; na falha, grava o motivo e cai para o local (acordando o servidor
  via `garantir_servidor()` se preciso). `perguntar` usa essa superfície e
  mantém por cima a honestidade de sempre (eco, fallback rotulado, fontes).
- Uso na nuvem: `_escrever_uso` com os tokens do `usageMetadata` e
  `janela=0` (o app NÃO pode dividir por zero: mostra tokens + taxa, sem %).
- Marca de origem nas notas: frontmatter ganha `provedor: nuvem` ou
  `provedor: local` ao lado de `origem: resposta-da-ia`; o índice ganha o
  campo `provedor`; o 6º campo da linha NOTA do `mapa_biblioteca` vira
  `ia-nuvem` | `ia-local` | `ia` (marcada sem provedor conhecido) | vazio.
  Nota marcada continua FORA do papel de fonte, qualquer que seja o
  provedor.
- TTS (se provar): ajudante único no ia.py, `sintetizar_fala(texto)` →
  bytes MP3 pela TTS de nuvem do Google (fatiar textos longos). Usado pelo
  `/api/tts` local do Tarefas e, se houver player no OS, pelo [Ouvir] da
  F3. TTS local está FORA (veto do dono).

## Frentes

- **F1 (servicos 9.4.31 — ia.py):** provedor Gemini (generateContent,
  `x-goog-api-key`, systemInstruction a partir das mensagens system,
  generationConfig temp 0.2/maxOutputTokens), classificação de erros
  (401/403→chave, 429→cota, 5xx/outros→erro, URLError/timeout→rede),
  `gerar_texto`, CLI `nuvem`, motivos, origem do turno, uso, marca com
  provedor, `sintetizar_fala`. Testes locais com servidor stub (o ia.py
  aceita PROPRIA_BASE_DADOS/PROPRIA_IA_DIR por env).
- **F2 (apps 9.3.34 — ia_conversa.propria):** seletor Local/Nuvem visível e
  persistente (padrão ao abrir: Nuvem quando configurada; sem chave, Nuvem
  aparece "não configurada" com explicação de uma linha e o efetivo é o
  Local); tela de configuração da chave (a chave nunca é reexibida depois
  de salva; [Testar conexão] lê `nuvem-teste.txt`; [Apagar chave]; campo do
  modelo); selo de origem nas respostas (nuvem/local/fallback) lendo
  `resposta-origem.txt`; medidor sem % quando `janela=0`; `acordar` o
  servidor local só quando o provedor efetivo é o local (a vigília da
  reserva é do ia.py); selo da Biblioteca com o provedor da nota.
- **F3 ([Ouvir], condicional):** só se houver player de áudio utilizável no
  OS sem inchar a rodada; senão, desenho registrado e frente separada.
- **F4 (servicos — Tarefas local):** (1) mapear no bundle servido
  (`opt/propria/apps-web/tarefas/app.js`) as chamadas de API: URLs exatas,
  payloads, sondas de backend (há um `127.0.0.1:9000` no bundle) e onde o
  fluxo de trocar de questão espera por elas; (2) implementar no servicos
  um servidor de API local (Python stdlib) que atenda EXATAMENTE essa
  interface, com `/api/professor` apoiado no `gerar_texto` do ia.py e o
  prompt/contrato do professor espelhando
  `~/workspace/tarefas-de-matematica/implementacao` (a app mantém a trava —
  quem tem a resposta certa é o app) e `/api/tts` via `sintetizar_fala` se
  provar; o servidor sobe junto do serviço do Tarefas
  (`opt/propria/sistema/tarefas.sh`, gancho do 40-midia.start); (3) ajustar
  a cópia servida o mínimo necessário para não pendurar (base correta +
  timeouts curtos + degradação silenciosa quando a API local está fora);
  (4) reprodução cronometrada no guest entra no aceite central.

## Numeração e pacote

servicos 9.4.31, apps 9.3.34; motor/shell/desktop byte-exatos da v30.
OTA **v31**: staging `github-ota/v31/`, anterior = v30
`52dae4f4555d5ae9a8c5b3292b5e57ec6ba80537873f720dbe5640ca33bf1769`,
walk link `manifesto-30.json/.sig` byte-exatos da v30. Publicar NÃO é
passo desta rodada — staging assinável + NOTAS-135.md.

## Adendo do coordenador (após as frentes F1/F2)
- **Dependência F2#1 RESOLVIDA:** `ia.py nuvem configurar @arq` aceita a 2ª linha
  `GEMINI_MODELO=<nome>` (letras/dígitos/./-/_) e aplica junto com a chave; o app
  compõe o tmp com as duas linhas e avisa se o modelo digitado não foi aceito.
  Provado nesta VM: conf 600 com chave+modelo, fonte apagada, `nuvem estado`
  responde `configurada gemini-teste-x`; suíte F1 reexecutada: 0 falhas.
- **Frases dos motivos:** a faixa do app (F2) usa a versão acionável (onde corrigir);
  a linha no texto da resposta (F1 `_linha_motivo`) usa a versão curta do contrato.
  Mesma substância, sem contradição — registrado como alinhado.
- **F2#5 confirmado pela F1:** `gerar_texto` acorda a reserva via
  `garantir_servidor()`; `perguntar` com provedor local pré-acorda no main().

# F1 (build135) — provedor de nuvem (Gemini) no ia.py

**Entrega:** `comp-servicos/opt/propria/sistema/ia/ia.py` alterado (só ele, em toda a
árvore da build135). `python3 -m py_compile` limpo. Nada publicado, nenhum rig usado.

## O que foi feito (por item do contrato)

1. **Conf da nuvem** — `BASE_DADOS/.config/ia-nuvem.conf`, linhas `GEMINI_API_KEY=`,
   `GEMINI_MODELO=` (padrão `gemini-3.6-flash`), `GEMINI_URL=` opcional (padrão
   `https://generativelanguage.googleapis.com/v1beta/models`). `_ler_conf_nuvem()` é
   tolerante (ausente/ilegível = não configurada); `_gravar_conf_nuvem()` grava com
   `os.open(..., 0o600)` + `chmod 600`. Nenhuma chave embutida em código.
2. **`chamar_nuvem(mensagens, max_tokens, timeout=60)`** — POST
   `{url}/{modelo}:generateContent`, header `x-goog-api-key`, `systemInstruction`
   a partir das mensagens `system`, `contents` com `user→user`/`assistant→model`,
   `generationConfig {temperature: 0.2, maxOutputTokens}`. Extrai
   `candidates[0].content.parts[].text`, passa por `_sem_pensamento` e grava o uso
   via `_escrever_uso(promptTokenCount, candidatesTokenCount, 0, True, taxa)`
   (taxa = gerados/tempo de parede). Erros viram `NuvemErro(codigo)`:
   401/403→`nuvem-chave`, 429→`nuvem-cota`, outros HTTP→`nuvem-erro`,
   URLError/timeout/rede→`nuvem-rede`. O detalhe é curto (`HTTP 429`, tipo da
   exceção) e passa por `_detalhe_seguro`, que redige a chave se ela aparecer em
   qualquer mensagem — a chave não entra em log, print nem motivo.
3. **`gerar_texto(mensagens, max_tokens, timeout) → (texto, origem)`** — provedor
   efetivo de `IA_DIR/provedor-atual.txt` (`nuvem`/`local`; ausente/inválido →
   `nuvem` se configurada, senão `local`). Nuvem configurada → `chamar_nuvem`; em
   `NuvemErro`, `_gravar_motivo(codigo, detalhe)` e cai para o local. Nuvem pedida
   sem chave → motivo `nuvem-sem-chave` e local. Local (`_gerar_local`): se
   `servidor_no_ar()` é falso **e** há modelo instalado, `garantir_servidor()` uma
   vez; gera via `chamar_modelo`; as exceções do local propagam como antes (quem
   chama trata — assinaturas e comportamento do `perguntar` preservados).
4. **`perguntar`** — usa `gerar_texto` nos dois caminhos (documento e conversa
   livre), mantendo por cima: portão de relevância, pacote do analista, eco
   (`_eh_eco` → fallback rotulado), "não sei" sem fontes, fallback rotulado e
   `NAO_ACHEI`. Ao fim de **cada** turno grava `IA_DIR/resposta-origem.txt`:
   `nuvem`/`local` conforme o provedor que gerou; `fallback` quando a resposta
   final é o trecho rotulado, o `NAO_ACHEI` ou a mensagem de interrupção; a
   conversa fiada/identidade (resposta pronta desta camada) grava `local`.
   Caiu nuvem→local e o local respondeu → a linha de `_linha_motivo()` fecha a
   resposta (padrão build132). `_linha_motivo()` estendido com os 5 códigos novos
   e as frases exatas do contrato.
   No `main()`, o comando `perguntar` só chama `garantir_servidor()` antes quando
   o provedor efetivo é o local — com a nuvem efetiva, a vigília da reserva é do
   `gerar_texto` (senão todo turno de nuvem acordaria o llama-server à toa).
5. **CLI `nuvem`** — `estado` → `configurada <modelo>` / `nao-configurada`;
   `configurar @arquivo` lê a 1ª linha do arquivo, grava a conf 600 preservando
   modelo/url existentes, **apaga o arquivo-fonte**, imprime `ok`/`erro`;
   `testar` faz a chamada mínima ("Diga apenas: ok", 16 tokens, timeout 20),
   grava `IA_DIR/nuvem-teste.txt` = `ok` ou `erro <codigo>` e imprime o mesmo;
   `apagar` remove só a chave da conf (preserva modelo/url), imprime `ok`.
6. **Marca com provedor** — `guardar_nota(dados)` aceita `dados["provedor"]`
   (`nuvem`/`local`; outro valor é ignorado) e escreve `provedor: <x>` no
   frontmatter logo após a `MARCA_ORIGEM`. O `indexar` lê `provedor:` do
   frontmatter (`_provedor_nota`) para o campo `provedor` da nota e dos trechos
   (versão do índice continua 4; índice v4 antigo sem o campo lê `None` em todo
   lugar — provado no teste s8). `mapa_biblioteca`: 6º campo =
   `ia-nuvem`/`ia-local` com provedor, `ia` quando só há a marca, vazio sem
   marca. A exclusão de notas marcadas do papel de fonte **não mudou** (provado:
   nota marcada com termos raros únicos retorna pacote vazio do
   `recuperar_contexto`, e a fixture comum segue recuperável).
7. **`sintetizar_fala(texto)` → bytes MP3 ou None** — endpoint público
   `translate.google.com/translate_tts` (`tl=pt-BR`, `client=tw-ob`), fatiamento
   por fronteira de frase com teto de ~180 caracteres (frase maior que o teto é
   cortada na última palavra), MP3 das fatias concatenados, timeout de 20 s por
   fatia; qualquer falha (inclusive texto vazio) → `None`, nunca exceção.

## Decisões dentro do contrato

- **Timeout da nuvem dentro de `gerar_texto`:** limitado a 60 s
  (`min(timeout, 60)`) — os timeouts locais (600/1500 s) são tetos de geração em
  CPU; aplicá-los à nuvem deixaria um turno pendurado por minutos numa API que
  responde em segundos. O `chamar_nuvem` direto respeita o `timeout` recebido.
- **Motivo da queda regravado após geração local boa:** o `garantir_servidor()`
  limpa o `motivo-ia.txt` ao subir com sucesso; sem regravar, a frase do motivo
  (item 4 do contrato) sumiria justamente no caminho nuvem→local com o servidor
  inicialmente fora do ar. `gerar_texto` guarda `(codigo, detalhe)` da queda e o
  regrava depois que o local responde. Efeito colateral aceitável: o
  `motivo-ia.txt` permanece com o código da nuvem ao fim de um turno respondido
  pelo local — o app só lê o motivo nos avisos de fallback, e o próximo
  `garantir_servidor` o limpa/regrava.
- **Unificação dos desfechos de falha no `perguntar`:** o antigo caminho de
  baixo (servidor fora do ar ao chegar) e o de exceção (servidor morreu no meio)
  viraram um só bloco por caminho (documento/livre), distinguindo pelo
  `servidor_no_ar()` capturado antes da geração: estava no ar → marca de queda +
  desfecho de interrupção/fallback puro (como antes); não estava → fallback/
  `NAO_ACHEI` com a linha do motivo (como o caminho de baixo da build132).
- **Origem da conversa fiada = `local`:** a resposta pronta é desta camada, sem
  provedor; `local` é o selo honesto (não é trecho nem `NAO_ACHEI`, logo não é
  `fallback` pela definição do contrato).

## Testes (nesta VM, sem rede real)

Suíte própria em `aceite/provas/teste-f1-ia-nuvem.py`: ambiente temporário via
`PROPRIA_BASE_DADOS`/`PROPRIA_IA_DIR`/`PROPRIA_IA_VAULT`, fixtures reais da
build132 (`fixture-notas/`), stub HTTP do Gemini (sucesso com `usageMetadata`,
variantes 429/401 e porta fechada) e stub do llama-server no formato OpenAI
(`/health`, `/tokenize`, `/slots`, `/v1/chat/completions`). 9 cenários em
processos isolados, **79 verificações, 0 falhas**:

- **(a) s1** — turno de documento e conversa livre respondem pela nuvem; origem
  `nuvem` gravada; uso `prompt=42 gerados=7 janela=0` com taxa; requisição ao
  stub confere header `x-goog-api-key`, path `.../gemini-3.6-flash:generateContent`,
  `systemInstruction`, `generationConfig` (0.2/1200); a chave não aparece em
  nenhum arquivo fora da conf.
- **(b) s2** — 429 → motivo `nuvem-cota` no `motivo-ia.txt`, reserva local
  responde com fontes, linha "A cota gratuita da nuvem acabou por hoje." fecha a
  resposta, origem `local`. **s3** — 401 → `NuvemErro nuvem-chave` (detalhe sem a
  chave) e queda para o local via `gerar_texto`; porta fechada → `nuvem-rede`;
  as 5 frases de `_linha_motivo()` conferidas literalmente. **s4** — provedor
  `nuvem` forçado sem chave → local + motivo `nuvem-sem-chave`; provedor `local`
  forçado não grava motivo.
- **(c) s5** — CLI por subprocesso: `estado` antes/depois, `configurar @arquivo`
  (conf em **0o600**, chave da 1ª linha, modelo/url prévios preservados,
  arquivo-fonte apagado), `testar` → `ok` e, com o stub em 429, →
  `erro nuvem-cota` (arquivo `nuvem-teste.txt` idem), `apagar` remove só a chave.
- **(d) s6** — `guardar_nota` com `provedor: nuvem` gera o frontmatter exato
  (`---` / marca / `provedor: nuvem` / `---`), o índice carrega `provedor` na
  nota e nos trechos, o `mapa_biblioteca` mostra `ia-nuvem`; sem provedor, o
  selo continua `ia`; nota marcada segue fora das fontes.
- **(e) regressão s8/s9** — não há suíte automatizada pré-existente para o ia.py
  nas builds 131–134 (o aceite da build132 foi em guest, por prints; conferido
  nas árvores), então a regressão foi comportamental, reproduzindo os cenários
  das builds 123/128/131/132 contra o stub local: documento com fontes e origem
  `local` sem motivo grudado; eco → fallback rotulado + marca + origem
  `fallback`; "Não sei." sem fontes; fiada; `--sem-modelo` rotulado; índice v4
  sem o campo `provedor` → selo volta a `ia`; servidor fora e sem modelo →
  fallback rotulado / `NAO_ACHEI` com origem `fallback` (s9). TTS (s7):
  curto/longo fatiado/vazio/falha → MP3 concatenado ou `None`, sem exceção
  (urlopen substituído no processo de teste).

## Desvios do contrato

Nenhum. Os pontos de interpretação (timeout da nuvem em `gerar_texto`, regravação
do motivo, origem da fiada) estão registrados acima como decisões, dentro do
contrato. O aceite em guest (KVM) fica com o coordenador, como combinado.

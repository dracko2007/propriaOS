# Build132 — diário

## 2026-12-06 — abertura
- Rodada de correções da IA aprovada pelo dono (13:10 JST), pacote alvo: **v29**.
  Base: v28.5 publicada (manifesto `ebdfdb90…`; desktop 9.4.24, servicos 9.4.29,
  apps 9.3.27; motor 9.14 e shell 9.5.11 byte-exatos).
- **Aritmética da cadeia CONFIRMADA na fonte da shell 9.5.11**
  (build126/comp-shell, `caminhar_cadeia`): candidatos v+0.5 e v+1 a cada passo;
  de 28.5, o alvo 29 é o passo direto +0,5 (anterior do manifesto novo =
  sha da v28.5 = o ultimo_sha de quem está na 28.5). Nome da versão: **29**.
- FRENTE 1: nota nascida de resposta da IA ganha marca de origem
  (`origem: resposta-da-ia`, frontmatter YAML — convenção do Obsidian),
  sai da fundamentação e do fallback do analista, ganha selo na Biblioteca
  e marca/desmarca manual no app (resolve a nota do Tetris pré-marca).
- FRENTE 2: o motivo da falha de subida do modelo vira `motivo-ia.txt`
  (memoria/arquivo/desconhecido), traduzido em linguagem simples no app
  e na resposta do shell — fim do "não subiu" sem explicação.
- Árvores copiadas da build131: comp-servicos → **9.4.30**, comp-apps →
  **9.3.28**; desktop/motor/shell byte-exatos da v28.5. Auditoria de
  metadados da cópia: idêntica (uid/gid/modo) exceto o `__pycache__`
  removido de propósito.
- Rig: no início da rodada o notebook do dono NÃO está no Debian (ele
  está no Propria, na máquina real) — conector Meu PC e SSH fora do ar.
  Código e testes locais primeiro; o aceite no guest entra quando o
  host voltar.
- FRENTE 1 + FRENTE 2 implementadas no código (ia.py 9.4.30 e
  ia_conversa 9.3.28). **Testes locais do ia.py: 38/38** — Guardar nasce
  marcado (frontmatter), índice v4 com origem_ia, fallback nunca serve
  nota marcada (não-sei honesto ou outra fonte), link não é brecha,
  filha do Resumir nasce marcada, marcar a intocável não quebra o
  nao-editar, motivos arquivo/corrompido/memória/desconhecido com as
  frases certas, e regressões das builds 128/130/131 verdes.
  (Armadilha de teste anotada: o portão de especificidade pede corpus
  realista — fixture pequena reprovava por IDF, não por defeito.)
- **ORDEM DO DONO (13:21): "vou reiniciar, comece do zero no KVM"** —
  o aceite NÃO usa mais o estado acumulado da fixture 48. Guest novo:
  instalação limpa do ISO 9.1.3 em disco novo, corrente OTA aplicada
  em ordem até a v29 do staging local, aceite das duas frentes nesse
  guest limpo. Vault de prova e modelos (1.7B + 8B) se replantam lá.
- Staging v29 empacotado e verificado: manifesto sha
  733437241140944ae1cf718f45311c784d1114b17bb623ec463317d4c3a59a93
  (servicos 9.4.30 f28fa5ef 372.291.307 B; apps 9.3.28
  9d51bfa6 114.322 B; motor/shell/desktop byte-exatos da v28.5;
  walk link manifesto-28.5 byte-exato). Parse do app refeito apos
  corrigir um erro de digitacao meu (in->em): PARSE OK, 224 decls.
- Host de volta no Debian ~13:23. Aceite do zero: VM nova "a132"
  (disco novo 24G), ISO 9.1.3 live com 4096 MB; modprobe ext4/vfat
  ANTES do instalador (P1 da build117); senha de fixture do guest:
  aceite132 (so deste guest de rig).
- Guest NOVO "a132" (disco 24G): ISO 9.1.3 live 4096 MB ->
  modprobe ext4/vfat (P1) -> instalador grafico completo
  (disco sda, cabo, espaco livre 23 GiB, senha de fixture
  aceite132) -> boot instalado. Cadeia VAZIA no guest limpo
  ("o primeiro manifesto aceito ancora"). atualizar.conf
  criado a mao: repositorio=http://10.0.2.2:8081 (layout JIS
  do guest: "=" = Shift+menos, ":" = tecla do apostrofo).
- Corrente aplicada EM ORDEM no guest limpo, via repo132
  servido no host:8081: fixture A (= a propria v28.5,
  manifesto ebdfdb90 - o guest ancorou e baixou os 5
  componentes) -> reiniciar -> aplicada; fixture B (= o
  staging v29, 73343724) -> encadeamento conferido, so
  apps 9.3.28 + servicos 9.4.30 baixaram -> reiniciar ->
  greeter -> desktop 9.4.24 no ar.
- Incidente de aceite (registrado com honestidade): apos estagiar a fixture B, a
  primeira tentativa de reinicio pelo menu errou as coordenadas do menu de
  dois niveis do desktop 9.4.24 (o clique caiu em Sair -> tela de login, nao
  em Reiniciar). Resultado: a fixture B ficou ESTAGIADA (pendentes/ com os
  dois tarballs e o manifesto 29 ancorado no indice) mas NAO aplicada - o
  guest seguiu rodando servicos 9.4.29/apps 9.3.27, detectado pela ausencia
  da marca no ia.py aplicado. O preparo da IA (notas + modelos) rodou nesse
  interim sob o 9.4.29, sem impacto (instalador de modelos identico).
  Reinicio correto via Iniciar -> Energia -> Reiniciar -> Confirmar:
  aplicador aplicou apps 9.3.28 + servicos 9.4.30 (versao.txt da loja
  conferido; ia.py da loja com a MARCA, 12 ocorrencias). Guest AGORA na v29.
- Preparo no guest limpo: 8 notas plantadas (tar via repo http), 1.7B baixado
  pelo instalar-modelo.sh do sistema e ATIVO (1.834.426.016 B exatos), 8B
  baixado do espelho local do rig (5.027.783.488 B) e marcado nao-cabe.
- ACEITE FRENTE 2(c) + regressao RAG: pergunta do adubo -> resposta GERADA
  correta com Fontes Horta/Calendario/Mistura (cadeia por links viva no
  guest limpo), medidor 520 tokens, sem banner (b132-21).
- ACEITE FRENTE 1(a): Guardar -> tela avisa que a nota nasce marcada
  (b132-22); Biblioteca mostra o selo [resposta da IA] na linha da nota
  (b132-24) e o detalhe "Origem: resposta da IA - fica como registro; a IA
  nao a usa como fonte." + [Remover a marca da IA] (b132-25); o .md no
  disco abre com o frontmatter "origem: resposta-da-ia" (b132-38).
- Regressao aviso de cabimento: selecionar o 8B em Modelos mostra o aviso
  da build131 (b132-26).
- ACEITE FRENTE 2(a): com o 8B ativo, o banner do app diz "O modelo nao
  coube na memoria desta maquina (Qwen3-8B-Q4_K_M.gguf (5,0 GB)). Feche
  outros programas e tente de novo." (b132-27).
- ACEITE FRENTE 1(b): mesma pergunta do adubo com o servidor morto ->
  fallback ROTULADO com o trecho da Horta da Casa (nota do dono), NUNCA o
  eco da nota marcada, + a frase do motivo no fim da resposta (b132-29).
- ACEITE FRENTE 1(c): pergunta do Tetris com a nota plantada DESMARCADA ->
  trecho dela servido (b132-30); [Marcar como resposta da IA] na
  Biblioteca (selo aparece, b132-31) -> mesma pergunta responde "Nao achei
  isso nos seus documentos." + motivo (b132-32); [Remover a marca] -> o
  trecho volta (b132-33).
- ACEITE FRENTE 2(b): 1.7B ativo com o arquivo renomeado para .bak
  (b132-34) -> banner "O arquivo do modelo Qwen3-1.7B-Q8_0.gguf sumiu ou
  esta corrompido. Baixe de novo ou escolha outro em Modelos." e a mesma
  explicacao dentro da resposta (b132-35). Arquivo restaurado depois.
- Saude final: apos restaurar, o 1.7B gera a resposta normal de novo
  (b132-36) e o app reaberto esta limpo, sem banner (b132-37). Observacao
  menor: ao recuperar de uma falha dentro da MESMA sessao do app, o banner
  generico antigo pode ficar visivel por um turno a mais (some ao
  reabrir); o motivo em si e limpo corretamente - nenhum motivo errado
  foi exibido.
- Guest deixado LIGADO, na v29 aplicada, 1.7B ativo, vault com 9 notas
  (a do Tetris desmarcada de novo; a do adubo marcada, produto real do
  Guardar).

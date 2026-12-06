# Build 132 — v29: a IA marca as próprias respostas e explica por que o modelo não subiu

Rodada de correções da IA aprovada pelo dono em 2026-12-06 13:10 JST, a
partir do que ele viu no hardware real na v28.5: com o Gemma 4 ativo, o
servidor morreu e o app serviu, como "trecho das notas", uma resposta
antiga do Qwen3 salva via Guardar — a biblioteca citando a si mesma. E o
app dizia só "o modelo não subiu", sem dizer por quê. As duas frentes
desta rodada fecham esses dois buracos.

**Staging pronto para publicar (NÃO publicado por esta rodada):**
`github-ota/v29/` — manifesto v29 sha256
`733437241140944ae1cf718f45311c784d1114b17bb623ec463317d4c3a59a93`,
anterior = v28.5 (`ebdfdb90…`), walk link manifesto-28.5.json/.sig
byte-exato do staging v28.5.

## Versões

| componente | versão | observação |
|---|---|---|
| motor | 9.14 | byte-exato da v28.5 |
| shell | 9.5.11 | byte-exato da v28.5 |
| desktop | 9.4.24 | byte-exato da v28.5 |
| servicos | **9.4.30** | ia.py: marca de origem + motivo da falha |
| apps | **9.3.28** | ia_conversa: selo/marcar na Biblioteca + banner com o motivo |

Aritmética da cadeia confirmada na fonte da shell 9.5.11
(`caminhar_cadeia`): os candidatos por passo são +0,5 e +1; de 28.5 o
passo direto é **29**.

## Frente 1 — nota nascida de resposta da IA não é fonte de verdade

- **Marca de origem**: o Guardar (e a nota-filha do Resumir) grava a nota
  com frontmatter YAML no topo: `origem: resposta-da-ia` — campo discreto,
  legível, compatível com Obsidian. A seção `## Resumo` dentro de nota do
  dono NÃO marca a nota dele.
- **O analista não serve nota marcada**: o índice (v4) registra a origem
  de cada nota; a recuperação pula os trechos marcados ao montar os
  primários (varre além do top-k para a nota marcada não roubar o lugar
  de uma fonte de verdade) e a expansão por [[links]] também não entra em
  nota marcada. A nota continua na Biblioteca e no mapa.
- **Biblioteca**: a linha da nota marcada ganha o selo `[resposta da IA]`;
  o detalhe mostra "Origem: resposta da IA - fica como registro; a IA
  não a usa como fonte." e o botão **[Remover a marca da IA]**; nota sem
  marca tem **[Marcar como resposta da IA]** com a explicação ao lado. É
  o toque que resolve a nota do Tetris do dono, criada antes da marca
  existir. Marcar/desmarcar reescreve só a linha da marca (idempotente;
  nota com `<!-- nao-editar -->` recebe a marca logo após o comentário,
  sem quebrar a detecção da nota-filha).

## Frente 2 — a IA explica por que o modelo não subiu

- O ia.py grava o motivo em `dados/.sistema/ia/motivo-ia.txt`
  (`codigo|detalhe`) a cada tentativa de subida e limpa a cada sucesso:
  - **memoria** — o log do servidor traz o fit-abort do llama.cpp
    ("failed to fit"/"unable to fit"/OOM) ou o modelo ativo já está
    marcado `nao-cabe` pelo aviso da build131 → "O modelo não subiu: não
    coube na memória desta máquina (Qwen3-8B-Q4_K_M.gguf (5,0 GB)).
    Feche outros programas e tente de novo." (nome **e tamanho** do
    modelo);
  - **arquivo** — o arquivo do modelo ativo sumiu, ou existe mas não tem
    a assinatura GGUF → "O modelo não subiu: o arquivo <nome> sumiu ou
    está corrompido. Baixe o modelo de novo ou escolha outro na tela
    Modelos.";
  - **desconhecido** — a última linha curta do erro gravado, sem despejar
    log.
- A frase do motivo fecha a resposta de fallback (e o não-sei) no shell
  `ia` e no app; no app, o banner de falha mostra as linhas do motivo ao
  lado do [Tentar de novo] em vez do texto genérico. Servidor morto no
  meio de uma geração mantém a mensagem honesta atual (marcador
  servidor-caiu), sem mudança.

## Base do aceite — DO ZERO (ordem do dono, 2026-12-06 13:21)

Nada de fixture acumulada: disco novo no rig (`a132.qcow2`, 24G),
instalação limpa pelo instalador gráfico a partir do ISO 9.1.3 (com o
workaround conhecido do P1: `modprobe ext4; modprobe vfat` antes de
abrir o instalador), senha de fixture `aceite132`, e a corrente OTA
aplicada **em ordem** a partir de um repo local único servindo a v28.5
real e a v29 do staging:

1. `atualizar` → a v28.5 ancora o histórico local (guest virgem) e baixa
   os 5 componentes; reboot pelo menu → aplicados (apps 9.3.27, desktop
   9.4.24, motor 9.14, servicos 9.4.29, shell 9.5.11).
2. Manifesto trocado para a v29 → `atualizar` confere o encadeamento e
   baixa **só** apps 9.3.28 + servicos 9.4.30 (os demais pulados por hash
   igual); reboot pelo menu → aplicados (versao.txt da loja conferido;
   ia.py aplicado contém a marca).
3. Preparo: 8 notas de prova plantadas no vault; Qwen3-1.7B baixado
   pelo `instalar-modelo.sh` do próprio sistema e ativado
   (1.834.426.016 B exatos); Qwen3-8B baixado do espelho do rig para a
   estante (5.027.783.488 B), já marcado `nao-cabe` pelo aviso de
   cabimento.

**Incidente de aceite (transparência):** na primeira tentativa de reboot
após estagiar a v29, o clique sintético errou o menu de dois níveis do
desktop 9.4.24 e caiu em "Sair" (tela de login) em vez de "Reiniciar" —
a v29 ficou estagiada mas não aplicada, e o preparo dos modelos rodou
ainda sob o servicos 9.4.29 (instalador de modelos idêntico, sem
impacto). Detectado pela ausência da marca no ia.py aplicado, corrigido
com o reboot pelo caminho certo (Iniciar → Energia → Reiniciar →
Confirmar) e reverificado na loja de componentes antes de qualquer
prova das frentes.

## Aceite no guest limpo (fotos em `aceite/provas/`)

**Frente 1**
- (a) Pergunta do adubo → resposta gerada; [Guardar resposta] → a tela
  avisa "A nota nasce marcada como resposta da IA: fica na biblioteca
  como registro, mas NÃO vira fonte das próximas respostas." (b132-22);
  a Biblioteca lista a nota com o selo `[resposta da IA]` (b132-24) e o
  detalhe com a origem e [Remover a marca da IA] (b132-25); o .md no
  disco abre com `---\norigem: resposta-da-ia\n---` (b132-38). ✔
- (b) Com o 8B ativo (servidor morto), a mesma pergunta recebe o
  fallback **rotulado** com o trecho da **Horta da Casa** — a nota do
  dono, com o texto dela ("Deixar a mistura descansar 15 dias…"), nunca
  o eco da nota marcada — e a frase do motivo fecha a resposta
  (b132-29). ✔
- (c) Nota plantada "Receita do Tetris" (resposta antiga, sem marca):
  desmarcada, o trecho dela é servido no fallback (b132-30); marcada
  pelo botão da Biblioteca (selo aparece, b132-31), a mesma pergunta
  responde "Não achei isso nos seus documentos." + motivo (b132-32);
  desmarcada, o trecho volta (b132-33). ✔

**Frente 2** (guest de 4096 MB, o caso real do dono)
- (a) 8B ativo → o banner do app: "O modelo não coube na memória desta
  máquina (Qwen3-8B-Q4_K_M.gguf (5,0 GB)). Feche outros programas e
  tente de novo." (b132-27). ✔
- (b) 1.7B ativo com o arquivo renomeado para `.bak` → o banner: "O
  arquivo do modelo Qwen3-1.7B-Q8_0.gguf sumiu ou está corrompido.
  Baixe de novo ou escolha outro em Modelos." — e a mesma explicação
  dentro da resposta (b132-35). Arquivo restaurado ao fim. ✔
- (c) Caminho normal com o 1.7B: resposta gerada correta com Fontes
  (Horta da Casa, Calendario de Rega e Mistura da Terra — a cadeia por
  links A→B→C viva no guest limpo), medidor em 520 tokens, nenhum
  banner (b132-21); repetido após restaurar o arquivo (b132-36). ✔

**Sem regressões**: fallback rotulado da build131 (b132-29); aviso de
cabimento em Modelos (b132-26); memória de conversa e medidor
(b132-21/36); Biblioteca/Guardar/Resumir de pé (o botão Resumir segue
no detalhe de cada nota); desktop/motor/shell byte-exatos. A detecção
de eco segue provada nos testes locais (nunca disparou ao vivo no
guest — o 1.7B parafraseou de verdade, como na build131).

**Testes locais**: 38/38 sobre o ia.py novo (marca no Guardar e na
filha do Resumir, ciclo completo marcar→some do fallback→desmarcar→
volta, expansão por links pulando marcada, motivos memoria/arquivo/
desconhecido com as frases combinadas, e as regressões de eco/fontes/
não-sei).

## Limites honestos

- Ao recuperar de uma falha **dentro da mesma sessão do app**, o banner
  genérico antigo pode ficar visível por um turno a mais (some ao
  reabrir o app — b132-37); o motivo em si é limpo no sucesso e nenhum
  motivo errado foi exibido. Candidato a polimento numa próxima rodada
  de apps.
- A frase de ajuda ao lado de [Marcar como resposta da IA] encosta na
  borda direita da janela (cosmético, pré-existente no layout da tela).
- O botão [Tentar de novo] sobrepõe levemente a segunda linha do banner
  quando o motivo tem nome de arquivo longo; o texto segue legível.
- A causa "desconhecido" foi provada nos testes locais, não ao vivo no
  guest (os dois casos vivos foram memoria e arquivo, os do dono).
- O guest ficou ligado, na v29 aplicada, 1.7B ativo, vault com 9 notas
  (a do Tetris desmarcada de novo; a do adubo marcada, produto real do
  Guardar).

## Publicação

Pelo fluxo contínuo do dono: a conversa principal verifica e publica a
v29 (walk link manifesto-28.5 primeiro, componentes, manifesto por
último) e sobe as fontes da build132 ao GitHub, como nas rodadas
anteriores.

# Build 130 — IA: biblioteca Obsidian + analista estilo omp (v28)

Rodada da SPEC `SPEC-ia-obsidian-omp.md`: o desenho do dono em três
papéis — a LLM local é o **cérebro**, a camada nova do `ia.py` é o
**analista** (lê a biblioteca ANTES, sem gastar o modelo, e monta o
dossiê), e o vault `dados/Notas/` em Markdown é a **secretária**
(memória organizada, compatível com Obsidian). Nem o app Obsidian
(Electron) nem o binário omp (glibc) entram: é a FUNÇÃO dos dois,
em Python/Propria, sobre o llama-server de sempre (8084).

## Componentes da v28 (staging, NÃO publicado)

| componente | versão | observação |
|---|---|---|
| servicos | **9.4.28** | ia.py: vault + índice v3 + analista + comandos novos; correção do aceite (ver abaixo) |
| apps | **9.3.25** | ia_conversa: telas Biblioteca / Guardar / Resumo |
| motor | 9.14 | byte-exato da v27 |
| shell | 9.5.11 | byte-exato da v27 |
| desktop | 9.4.21 | byte-exato da v27 |

- Manifesto v28 sha256: **`eec8025e7f244234ce2eb16162ca57820345fa653325d39772e8672f814f9be4`**
  (anterior = v27 `8d13bc11…`; walk link manifesto-27.json/.sig
  byte-exato do staging v27; assinatura verificada na geração).
- servicos-9.4.28.tar.gz: sha256 `3cd8384f…`, 372.278.880 B.
- apps-9.3.25.tar.gz: sha256 `3f60458b…`, 111.957 B.
- Staging em `~/workspace/propria-os/github-ota/v28/`. **A conversa
  principal verifica e publica** (fluxo do dono).

## O que foi construído

**Frente 1 — a biblioteca (secretária).** `dados/Notas/` com `.md`
puros, subpastas livres, título = primeiro `#` ou nome do arquivo,
links `[[nota]]`/`[[pasta/nota]]`, tags `#tag` — um vault Obsidian
de verdade (o dono edita a mesma pasta no Obsidian do Debian/
Windows). Vault vazio ganha a semente: cópia do Manual-Propria.md
(só semeia se NÃO houver nenhum .md; nunca sobrescreve). Edição
dentro do Propria OS: o Bloco de Notas da v27 abre os .md — nenhum
app novo nesta rodada.

**Frente 2 — o analista (omp).** Índice **v3** no ia.py: mapa da
biblioteca construído SEM o modelo (notas, títulos, tags, grafo de
links, trechos cortados por `##`), com impressão digital
(mtime/tamanho por arquivo) — mudou o vault, o índice reconstrói
sozinho na próxima pergunta, local e rápido. Recuperação em duas
passadas dentro do MESMO orçamento de sempre (top-3 × 2400 chars):
(1) os primários pelo portão de relevância da build128; (2)
**expansão por links**: o melhor trecho de cada nota ligada (1
salto) às notas dos primários entra como contexto SECUNDÁRIO,
marcado como tal, disputando o mesmo teto — link não soma
contexto além do teto. Citações por nota ("Título (§seção)"), só
no caminho fundamentado (regra da build128 intacta — e reforçada,
ver a correção abaixo).

**Frente 3 — modo agente, sempre com a confirmação do dono.**
Botão **[Biblioteca]** na conversa (mapa navegável: lista com
tags, detalhe com os links clicáveis que saltam de nota em nota —
não chama o modelo); **[Guardar resposta]** (a última resposta
vira nota nova em `dados/Notas/`, com título editável e os links
sugeridos das notas citadas; a linha "Fontes:" é removida do corpo;
nunca sobrescreve — sufixo " 2", " 3"); **[Resumir esta nota]** (a
IA propõe, a tela mostra a proposta, e só o **[Aplicar]** grava:
`## Resumo` na própria nota — reaplicar SUBSTITUI a seção — ou,
se a nota começa com `<!-- nao-editar -->`, a nota-filha
`Resumo de X.md` com `Fonte: [[X]]`).

Sem regressão: memória de conversa, medidor de contexto/tok/s,
compactação, gerenciador de modelos e o portão da build128 foram
exercitados no guest durante o aceite (troca de modelo pelo
gerenciador inclusa).

## Aceite no guest (rig KVM do notebook do dono, VM a122)

Vault de prova com 7 notas, cadeia A→B→C: Horta da Casa →
[[Calendario de Rega]] → [[Mistura da Terra]] (a receita do adubo
só existe na nota C, escrita sem os termos da pergunta).

1. **Cadeia por link — PASSOU.** "qual a receita do adubo
   organico da horta?" → "3 partes de esterco curtido, 1 parte de
   cinza de madeira e 1 parte de borra de café", citando Horta da
   Casa, Calendario de Rega e **Mistura da Terra** (a nota C, que
   só entra pela expansão). Provado duas vezes (9.4.27 e 9.4.28).
   Fotos b130-08 e b130-12.
2. **Fora da biblioteca — FALHOU na 9.4.27, CORRIGIDO, PASSOU na
   9.4.28.** Na primeira passada, "qual o maior animal da savana
   africana" respondeu "Não sabe." **com fonte espúria**
   (Manual-Propria.md, §`maior(lista)`) — a regressão exata da
   build128, por duas causas: (a) o portão aceitava 1 termo casado
   de 4 da pergunta (o trechinho da função `maior(lista)` tinha
   nota 0,726 e idf 3,63); (b) o detector de "não sei" não
   conhecia a forma "não sabe" (o Qwen3-1.7B respondeu na 3ª
   pessoa). Correção no ia.py: cobertura no caminho do termo
   único (pergunta com 3+ termos de conteúdo exige 2+ casados;
   termo único fica para a pergunta curta de 1–2 termos, que é
   para o que ele existe), piso de idf também nesse caminho, e
   "nao sabe"/"desconheco" nas admissões. Re-prova no guest: a
   pergunta da savana foi respondida do conhecimento do modelo
   ("é o elefante") **sem nenhuma fonte** (contexto de 87 tokens,
   nenhum trecho enviado); a pergunta em estilo de documento
   ("qual o telefone da oficina do bairro") recebeu um não-sei
   honesto, sem inventar número e **sem Fontes**. Fotos b130-09
   (a falha), b130-10 e b130-11 (a correção).
3. **Guardar — PASSOU.** [Guardar resposta] → tela com título
   pré-preenchido e links sugeridos das notas citadas →
   [Guardar] → arquivo `qual a receita do adubo organico da
   horta.md` criado no vault com `# título`, corpo SEM a linha
   Fontes e `Relacionado: [[Horta da Casa]], [[Calendario de
   Rega]], [[Mistura da Terra]]` (conferido por `cat` no Terminal
   do guest). Na pergunta seguinte (conversa nova), a nota nova
   foi a PRIMEIRA fonte citada — o índice a enxergou sozinho.
   Fotos b130-13 a b130-17.
4. **Resumir — PASSOU (os dois ramos).** Contas da Casa: proposta
   mostrada → [Aplicar] → seção `## Resumo` gravada na nota
   (conferido por `cat`). Contrato (começa com
   `<!-- nao-editar -->`): proposta → [Aplicar] → aviso "a nota é
   intocável: o resumo virou a nota-filha" e `Resumo de
   Contrato.md` criada com o resumo e `Fonte: [[Contrato]]`;
   Contrato.md conferido byte a byte — INTOCADO. Fotos b130-18 a
   b130-23. (No guest, cada resumo levou ~5–9 min de geração do
   Qwen3-1.7B a ~0,3 tok/s — velocidade do ambiente de aceite,
   não do fluxo.)
5. **Biblioteca sem modelo — PASSOU.** A tela Biblioteca abre o
   mapa (notas + tags), o detalhe mostra os links e o toque num
   link salta para a nota ligada (Calendario de Rega → Mistura
   da Terra), tudo servido pelo `ia.py biblioteca`, sem nenhuma
   chamada ao modelo nesse caminho. Fotos b130-05 a b130-07.

Observações honestas do aceite:
- A citação de nota sem seções `##` mostra "(§Título)" (a seção é
  o próprio H1) — consistente com o desenho "Título (§seção)".
- O modelo ativo do guest era o Ternary-Bonsai-8B-PQ2_0, lento
  demais no guest (~5 min sem concluir uma resposta); o aceite
  seguiu com o Qwen3-1.7B padrão, trocado pelo próprio
  gerenciador de modelos do app.
- A semente do Manual NÃO entrou no vault do guest porque ele já
  tinha as 7 notas de prova quando a IA rodou pela primeira vez —
  comportamento desenhado (só semeia vault vazio); a semente foi
  provada nos testes locais (título lido do Manual, edição do
  dono preservada).

## Prova de fogo — Tetris pela pipeline nova (demonstração)

A receita do dono virou a nota `Receita do Tetris.md` no vault
(estrutura em 3 partes + a lista de conferência), e a geração foi
pedida em fatias pelo comando `ia` do shell, com a conferência da
lista entre uma fatia e outra. **Condições reais (sem promessa,
como manda a SPEC):** o guest NÃO tem o Qwen3-8B — quem gerou
foi o **Qwen3-1.7B** padrão, a ~0,3 tok/s no ambiente do aceite
(o Bonsai-8B do guest é lento demais até para o chat). Logs crus
em `aceite/tetris-fatia1.log` e `aceite/tetris-fatia2.log`.

**O que a pipeline fez certo:** nas duas fatias o analista
encontrou a nota da receita e citou as seções certas dela
(§Parte 1 - estrutura; §Parte 2 - pecas e movimento) — o dossiê
chegou ao modelo nas duas vezes.

**Fatia 1 (estrutura) — código real, com 2 furos na lista.**
Saiu um esqueleto HTML completo e bem formado: canvas, CSS de
fundo escuro e a matriz lógica **20×10 correta**
(`Array.from({length: 20}, () => Array(10).fill(0))`), parando
no limite da fatia ("// Código da lógica do jogo aqui").
Furos conferidos: o canvas saiu **200×200** (quadrado para um
tabuleiro 10×20 — as células sairiam distorcidas; o certo seria
200×400) e **faltou a área lateral** (próxima peça/pontos) que a
receita pedia.

**Fatia 2 (peças e movimento) — NÃO saiu código.** O modelo
devolveu a própria lista da receita em 3 tópicos ("7 pecas: I,
O, T, S, Z, J, L com cores diferentes. Rotacao, movimento
lateral e colisao...") — resumiu o dossiê em vez de executar a
tarefa, apesar do "So o codigo" no pedido. A geração em fatias
**quebrou aqui**; a fatia 3 nem foi tentada.

**Veredito cru: o jogo NÃO foi completado e NÃO é jogável.** A
pipeline nova (nota → analista → fatias) funcionou na mecânica
— a receita foi achada, citada e fatiada — mas o cérebro
disponível no guest (1.7B) não sustentou a geração: acertou o
esqueleto e tropeçou na geometria; na fatia seguinte, trocou
código por resumo. É o mesmo teto de modelo já visto nas
tentativas anteriores do Tetris neste hardware; a prova fica
como demonstração registrada, não como critério (a SPEC assim o
define). Duas tentativas iniciais de captura da fatia 1 se
perderam por um defeito do MEU ouvinte serial (a janela de
escuta colapsava no primeiro dado); corrigido o ouvinte, a
resposta foi capturada na íntegra — registrado por honestidade.

## Arquivos

- Árvores: `build130/comp-servicos` (9.4.28), `build130/comp-apps` (9.3.25).
- Empacotadores: `build130/empacotar-v28.py` (v28 com 9.4.27 +
  fixture 44), `build130/empacotar-v28b.py` (9.4.28 + fixture 45).
- Fixtures do rig: `build130/fixture-repo44/`, `build130/fixture-repo45/`
  (no host: repo144/repo145).
- Provas: `build130/aceite/provas/b130-01…b130-24` (24 fotos);
  logs crus da prova de fogo em `build130/aceite/tetris-fatia*.log`.
- Diário: `build130/logs/diario.md`.
- Estado do guest ao fechar: a122 ligado, fixture 45 aplicada
  (servicos 9.4.28), vault com 10 notas (7 de prova + a guardada
  + a filha do Contrato + a receita do Tetris).

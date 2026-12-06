# F5 — REVISÃO independente (build133, autorreparo do histórico de atualizações)

Revisor da dupla F5. Nenhuma árvore do executor foi editada. Tudo
abaixo foi refeito nesta sessão: leitura linha a linha da shell
9.5.11 / apps 9.3.27 / desktop 9.4.24→9.4.26, hash da shell contra
o tarball da fixture 48, auditoria de aridade própria e uma
**simulação própria do estado envenenado**
(`build133/logs/f5-sim-revisor.py`, Python, réplica fiel da
semântica de `conferir_guardados()` + do reparo desenhado no
diagnóstico §2.1) — foi ela que achou o item C1 abaixo.

## Resumo dos vereditos

| Item | Veredito |
|---|---|
| 0. Correção de base: shell mora em `comp-shell`, não em comp-servicos | ✅ CONFERE (verificado por hash, §1) |
| 1. Diagnóstico §1 (mecanismo do defeito nas 3 peças) | ✅ CONFERE (§2) |
| 2. Desenho do autorreparo (diagnóstico §2) | ⚠️ CONFERE COM 1 CORREÇÃO OBRIGATÓRIA (C1) + 3 precisões (C2–C4) — §3 |
| 3. Desenho do app sem âncora de salto (§3 do diagnóstico) | ✅ CONFERE no desenho; implementação gated (§4) |
| 4. Item 3 implementado: desktop 9.4.26 mostra o `erro=` | ✅ CONFERE (diff + aridade + fotos de simulação conferidas) — §5 |
| 5. Itens 1–2 implementados | ⏳ NÃO HÁ O QUE REVISAR AINDA: portão fechado (`build132/NOTAS-132.md` não existe; `build133/comp-shell` e `comp-apps` não criados) — §6 |
| 6. Roteiro do estado envenenado (bancada + guest do supervisor) | Entregue no §7 |

---

## 1. Correção de base (shell = comp-shell) — ✅ CONFERE

Verificação própria, não só a palavra do executor:

- `find` em `build131/comp-servicos` e `build132/comp-servicos`
  por `propria_os.propria`: **0 arquivos**. O tarball
  `servicos-9.4.29.tar.gz` também não o contém (idem diagnóstico).
- `build128/comp-shell/opt/propria/sistema/propria_os.propria`
  (shell 9.5.11, 1758 linhas): sha256
  `a0b118a0282238b0acaae5799e2838f7f19b39be316649737069056a7dd57bb3`
  — **byte-idêntico** ao arquivo de mesmo caminho extraído de
  `build131/fixture-repo48/shell-9.5.11.tar.gz` (extração e hash
  refeitos aqui).
- Consequência aceita: o item 1 será implementado em
  `build133/comp-shell` derivado de `build128/comp-shell`, bump
  esperado **9.5.12**; qualquer menção a comp-servicos para a
  shell (enunciado original da frente) está superada. Itens 1–2
  seguem gated: árvores da build132 existem (servicos 9.4.30,
  apps 9.3.28) mas `build132/NOTAS-132.md` **não existe** nesta
  data — portão FECHADO, conferido com `ls`.

## 2. Diagnóstico §1 contra o código — ✅ CONFERE (4/4 mecanismos)

1. **Shell, `conferir_guardados()`** (build128/comp-shell,
   l. 336–370): índice lido para dicionário `nome→sha` — linha
   duplicada sobrescreve em silêncio (`tamanho(par)==2`, sem
   contagem); itera `arquivos_manifestos()` = **`ls` do diretório**
   (l. 322–334) e exige `m["anterior"] == sha do arquivo anterior
   na ordem do ls`. Com só `25.5.json`+`28.5.json` no disco, o elo
   exigido da 28.5 é o sha da 25.5, mas o campo é o sha da 28 →
   "elo quebrado". Exatamente o quadro do dono. E nenhum chamador
   repara: `comando_atualizar()` l. 621–626 e
   `comando_verificar()` l. 893–897 abortam/gravam
   `erro=historico de atualizacoes nao confere` e morrem — falha
   permanente, pois o estado local nunca muda sozinho. ✅
2. **`caminhar_cadeia()` inalcançável no envenenamento** (l. 468):
   parte de `conf_cadeia["ultimo_sha"]` local e só é chamada
   DEPOIS do `se nao conf_cadeia["ok"]` nos dois comandos. ✅
3. **App ancora salto sem conferir nada** (build131/comp-apps
   `atualizador.propria`, worker Python embutido l. 397–399):
   `copyfile` do manifesto + `open(indice,'a').write(...)` — sem
   ler o índice, sem comparar `anterior`, sem detectar
   duplicidade; rodar 2× ancora 2×. ✅ (Detalhe a mais, sem
   correção: o worker sai com `OK_PREP` antes da âncora quando
   nenhum componente muda, l. ~393 — comportamento atual sadio,
   a âncora disciplinada deve manter essa ordem.)
4. **Desktop joga o `erro=` fora** (9.4.24, `verificar_atualizacao`):
   parser só captura `versao`/`componentes`; `versao==""` →
   `retorne 0` em silêncio. ✅

## 3. Desenho do autorreparo (§2 do diagnóstico) — ⚠️ 1 correção obrigatória + 3 precisões

O princípio está certo e é seguro no essencial: verdade = corrente
**servida e assinada**; caminhada **para trás** a partir do alvo
verificado pelo chamador (assinatura do `manifesto.json` é
conferida ANTES de `conferir_guardados()` nos dois comandos —
l. 609–617 do `atualizar` e l. 885–892 do `verificar`, conferido);
cada elo provado por sha256+assinatura; trabalho em `tmp-ota` e
índice só regravado no fim; backup `indice.txt.pre-reparo`;
componentes/`pendentes/`/versão aplicada fora do alcance.
**Caso "corrente servida TAMBÉM quebrada" — CONFERE na simulação:**
assinatura inválida no elo do meio (27) → o reparo aborta com o
índice **byte-idêntico** ao de antes e nenhum arquivo novo em
`manifestos/` (Caso B da simulação). O reparo não piora o índice.

### C1 — OBRIGATÓRIA: sem corrigir a ORDEM de `conferir_guardados()`, o reparo NÃO cura nem o caso do dono

O diagnóstico §2.4 trata a ordem como "risco conhecido / fora do
escopo mínimo" e diz que a regravação ordenada do índice
"mitiga o caso real". **Não mitiga — provado na simulação:**
`conferir_guardados()` itera a ordem do **`ls`**, não a do índice.
Na ordem alfabética, **`28.5.json` vem ANTES de `28.json`**
(`'5' < 'j'`). Depois de um reparo perfeito (26/27/28 ancorados,
índice regravado na ordem da corrente), a reconferência exigida
pelo próprio §2.1 passo 5 devolve **"elo quebrado em 28.5.json"**
— o reparo "completa" e o estado continua envenenado, para
sempre. (Caso A da simulação: reparo ok → `conferir` pós-reparo
**falso** com a conferir atual; **verdadeiro** com a variante que
itera na ordem do índice.)

**Correção exigida (promover o §2.4 a parte do item 1):**
`conferir_guardados()` passa a iterar **na ordem das linhas do
índice, somente arquivos indexados** (duplicidade detectada nessa
mesma leitura, como o §2.4 já prevê). Isso resolve junto o
**Caso C (arquivo órfão)**: um `99.json` estranho em `manifestos/`
hoje quebra a conferência mesmo com índice perfeito; com a
iteração pelo índice, órfão é ignorado (no máximo logado) em vez
de envenenar a corrente — o desenho atual (§2.1 passo 4: "não
apaga, mas não entra no índice") só fecha se a conferência for
pelo índice. `mostrar_historico()` usa a mesma lista — ganha a
ordem certa de graça.

### C2 — Precisão: o critério de ÂNCORA do passo 3 é ambíguo e, lido ao pé da letra, aborta o caso do dono

O passo 3 exige que o elo mais antigo "não tenha `anterior`, ou o
`anterior` dele seja o sha de um manifesto local". No hardware do
dono só há `25.5.json`+`28.5.json` no disco, e o `anterior` da
25.5 aponta para a v25, **que não está no disco** — na leitura
literal, o reparo aborta exatamente no caso que existe para
curar (Caso A2 da simulação: aborta, índice intocado — seguro,
mas inútil). **Definir antes de implementar:** vale o princípio
que a própria shell já usa para a primeira âncora (comentário da
Etapa 6/D1 em `arquivos_manifestos`): manifesto **baixado do
repo e com assinatura válida** ancora a corrente por si só. Com
essa leitura (Caso A da simulação), o reparo cura. Registrar a
escolha no código e no log do reparo ("reancorado a partir da
v25.5 servida e assinada; histórico anterior a ela não
reconstruído").

### C3 — Precisão: "menor/maior versão local" tem de sair dos ARQUIVOS, não do índice

O índice é o artefato envenenado (mente nas duas direções). O
passo 2 ("menor versão local guardada") e o teto do passo 4
("maior versão já ancorada") devem ser derivados de
`arquivos_manifestos()` (nomes em disco), declarado
explicitamente na implementação. Caso de borda a definir junto: **maior
versão em disco MAIOR que o alvo servido** (repo atrás da
máquina) — o desenho não diz o que acontece com esse rabo;
recomendação do revisor: abortar o reparo (não dá para validar o
rabo com a corrente servida) mantendo o erro original.

### C4 — Ressalva (não bloqueia): trocar o arquivo da 25.5 muda o HISTÓRICO, não o aplicado — registrar

As duas edições da v25.5 diferem de verdade: a 1ª
(`5a63bc22…`) traz desktop **9.4.15** e a corrigida
(`a387649e…`) desktop **9.4.16** (`build127/logs/diario.md:116`,
conferido). Se a máquina tiver APLICADO a 1ª edição, substituir o
manifesto local pelo servido faz `atualizar historico` afirmar
9.4.16 onde o aplicado é 9.4.15. O reparo continua correto no
que promete (não toca `componentes/` nem `versao.txt` aplicados —
Caso A da simulação: aplicado fica 9.4.15, intocado; e
`verificar` compara o manifesto-alvo com o `versao.txt` real,
não com o histórico, logo nenhuma atualização é dada como feita
sem ter sido). **Pedido:** o log do reparo deve nomear o sha
local substituído ("25.5.json local `5a63bc22…` substituído pelo
servido `a387649e…`"), para a divergência histórico×aplicado ser
auditável — o `indice.txt.pre-reparo` já guarda a evidência.

### Casos de borda — placar da simulação (`logs/f5-sim-revisor.py`)

| Caso | Resultado |
|---|---|
| A — veneno do dono (25.5 3× nas 2 edições + salto 25.5→28.5) | Reparo reconstrói 25.5→26→27→28→28.5, índice 1 linha/versão com o hash servido, backup criado, componente aplicado intocado. **Mas a reconferência com a conferir atual FALHA (C1)**; com conferir-por-índice, OK |
| A2 — âncora na leitura literal do passo 3 | Aborta sem tocar em nada → daí a C2 |
| B — corrente servida quebrada (assinatura da 27 inválida) | Aborta, índice byte-idêntico, nenhum arquivo novo ✅ (o reparo NÃO piora) |
| C — arquivo órfão `99.json` fora da corrente | Reparo ok, mas a conferir atual continua quebrada; conferir-por-índice ignora o órfão ✅ via C1 |
| D — duplicidade com o MESMO sha (app ancora 2× o mesmo manifesto) | Conferir 9.5.11 atual devolve **ok=verdadeiro** — duplicidade invisível hoje, como diz o §2.4; a detecção explícita é mesmo necessária ✅ desenho certo |

Divergência aplicado×manifesto local (a outra pergunta da
tarefa): o desenho é seguro **por construção** — o reparo só
escreve em `manifestos/` + `indice.txt` (+backup), teto = maior
versão **ancorada** (não aplica nada acima dela), e a versão
aplicada vive em `componentes/<nome>/versao.txt`, fora do
alcance. Único efeito colateral é o de registro da C4.

## 4. Desenho do item 2 — app sem âncora de salto — ✅ CONFERE (desenho)

Contra o worker real (l. 373–399): ele já baixa com a função
`baixar()` própria, já verifica Ed25519 via `openssl pkeyutl`
(l. 376) e já tem `sha()` — a caminhada em Python do §3 do
diagnóstico reusa só o que já existe ali, sem dependência nova.
A ordem "componentes preparados → âncora" é a atual e o desenho
a mantém. A recusa com mensagem clara (mandando usar o aviso do
desktop ou `atualizar` no Terminal) cobre o salto impossível.
Dois lembretes para a implementação gated: (i) o caso "versão já
no índice com sha DIFERENTE" tem de cair na recusa/reparo, nunca
em append (o desenho diz isso — cobrar no diff); (ii) a
caminhada do app e a da shell têm de aceitar os mesmos passos
(v+0.5/v+1) e o mesmo teto, para os dois caminhos não divergirem.

## 5. Item 3 implementado — desktop 9.4.26 — ✅ CONFERE

Diff próprio `build131/comp-desktop` (9.4.24) →
`build133/comp-desktop` (9.4.26, `versao.txt` conferido), isolado
o que é F5 do que é F1/F2 (menu Luna, `ao_todos_luna(arg)`,
tray_modo — fora desta frente):

1. **Parser:** captura `erro=` com `comeca_com`+`resto_depois(l,5)`
   ANTES do `dividir(l,"=")` — motivo contendo `=` não trunca. ✅
2. **Aviso:** `versao==""` + `erro!=""` → janela própria
   "Atualizações" (500×150, só [Fechar], sem Sim/Não), flag
   `atualiz_erro_mostrado` posta ANTES de mostrar (uma vez por
   sessão, sem repetir a cada tique), `registrar_log("atualizacao",
   "erro-verificacao", motivo)`, e o arquivo de estado **não** é
   apagado pelo aviso. ✅
3. **Precedência:** `versao!=""` segue para o pop-up de oferta de
   sempre, sem aviso de erro por cima. ✅
4. **Aridade:** auditoria própria
   (`build133/logs/auditar_aridade.py` sobre a árvore nova):
   59 registros, **0 desencontros** — `botao(...,
   fechar_aviso_erro_atualizacao)` com handler de 0 parâmetros,
   como o despacho do `botao` exige. ✅
5. **Fotos de simulação do executor, conferidas visualmente:**
   `f5-sim-erro-verificacao.png` — o aviso aparece com o motivo
   real do dono ("historico de atualizacoes nao confere"), texto
   cabe na janela, [Fechar] visível; `f5-sim-saudavel-popup.png`
   — pop-up de oferta intacto (v29.5, Sim/Não). São simulação
   local declarada (motor+Xvfb), **não** prova de guest — o
   relato do executor declara isso honestamente. ✅ com essa
   ressalva; a prova de guest fica para o aceite consolidado.

Observação menor, sem correção: motivo de erro muito longo
(>~55 caracteres) pode encostar na borda da janela de 500 px —
os motivos que a shell grava hoje são curtos; se um dia houver
motivo longo, quebrar em 2 linhas. Não bloqueia.

## 6. Itens 1–2 implementados — ⏳ PENDENTES DO PORTÃO (sem diff para revisar)

Nesta data: `build133/comp-shell` **não existe**,
`build133/comp-apps` **não existe**, `F5-relato.md` declara os
itens 1–2 "desenhados, não implementados" e `build132/NOTAS-132.md`
**não existe** — consistente com o portão fechado. Quando
pousarem, a revisão do diff deve cobrar, item a item:
(1) `reparar_historico()` para trás a partir do alvo assinado +
**C1 (conferir pelo índice)** + C2 (âncora definida) + C3
(versões pelos arquivos) + log nomeando sha substituído (C4) +
backup + regravação atômica + reconferência; bump shell
**9.5.12** sobre `build128/comp-shell`; (2) âncora disciplinada
no worker do app (direto sem duplicar / salto com caminhada /
recusa com a mensagem), bump somado sobre o apps da árvore
pós-build132; (3) os testes do §7 refeitos contra o código real.

## 7. ROTEIRO DO ESTADO ENVENENADO (bancada do revisor → guest limpo do supervisor)

### 7.0 Fixture do repositório (comum aos dois palcos)

Repo local assinado com a chave de teste do rig, contendo a
corrente íntegra e servida nos nomes que o OTA usa de verdade
(conferido em `github-ota/v26|v28.5|v29`: cada rodada serve
`manifesto.json` + `manifesto-<anterior>.json`, e a release
acumula todos):

- `manifesto-25.5.json` na **edição corrigida** (a que a corrente
  servida encadeia) + `.sig`; idem `manifesto-26.json`,
  `manifesto-27.json`, `manifesto-28.json`, `manifesto-28.5.json`;
- `manifesto.json` = uma versão NOVA acima da aplicada (ex.:
  alvo de teste com 1 componente mudado, para o pop-up ter o que
  oferecer) + `.sig`, com `anterior` = sha da 28.5;
- à parte, guardar os bytes da **1ª edição** da 25.5 (mesmo
  `anterior`, um componente com versão menor — no mundo real:
  desktop 9.4.15 × 9.4.16) só para cunhar a linha venenosa do
  índice (o arquivo em disco é o da edição corrigida).

### 7.1 Bancada/simulação (já executada pelo revisor — repetir à vontade)

`python3 build133/logs/f5-sim-revisor.py` — fabrica o veneno,
roda conferir/reparo/conferir e imprime os Casos A, A2, B, C, D
do §3. Serve para regredir o DESENHO; com o código real da shell
9.5.12, o mesmo roteiro roda no palco 7.2.

### 7.2 Guest limpo (supervisor; um guest por vez, NUNCA matar o QEMU)

Pré: claim próprio fresco em `build133/logs/rig-claim-F5.txt`,
guest limpo do ISO 9.1.3 (disco novo, 1366×768), corrente
aplicada em ordem até a 25.5, `atualizar.conf` apontando para a
fixture 7.0.

1. **Controle saudável:** `atualizar verificar` → estado sem
   `erro=`, pop-up da versão nova aparece (foto `f5-01`).
2. **Envenenar** (na partição de dados do guest): deixar em
   `dados/.sistema/manifestos/` só `25.5.json` (edição corrigida)
   e `28.5.json`; gravar o `indice.txt` do dono, nesta ordem:
   `25.5.json=<sha da 1ª edição>`, `25.5.json=<sha corrigido>` ×2,
   `28.5.json=<sha da 28.5>`. Apagar o estado e rodar
   `atualizar verificar` com a shell **9.5.11**: esperado o
   defeito reproduzido — `atualizacao-disponivel.txt` com
   `versao=` vazio + `erro=historico de atualizacoes nao confere`
   (foto/arquivo `f5-02`).
3. **Desktop novo, shell velha:** boot com o desktop 9.4.26 sobre
   o estado do passo 2 → o **aviso discreto de erro** aparece uma
   vez (foto `f5-03`), em vez do silêncio.
4. **Fixture F5 completa** (shell 9.5.12 + apps novo): rodar
   `atualizar verificar` → observar, nesta ordem: log do reparo
   nomeando elos reancorados (e o sha substituído, C4);
   `indice.txt.pre-reparo` criado; `indice.txt` regravado com
   **uma linha por versão** (25.5 com o sha servido, 26/27/28
   ancorados, ordem da corrente); estado **sem `erro=`** e com a
   versão nova da fixture.
5. **Pop-up de volta:** nova sessão → o pop-up de atualização
   **aparece no mesmo ciclo pós-reparo** (foto `f5-04`);
   `atualizar historico` mostra "corrente integra (OK)";
   `componentes/*/versao.txt` e a versão aplicada **idênticos**
   aos de antes do reparo (o reparo não atualizou nada sozinho).
6. **Corrente servida quebrada:** trocar a `.sig` da 27 na
   fixture por uma inválida, re-envenenar como no passo 2 e rodar
   `atualizar verificar` → reparo **recusa**, `indice.txt`
   byte-idêntico ao envenenado (sha256 antes/depois), erro
   original no estado, aviso discreto no desktop (foto `f5-05`).
7. **App Atualizador (novo):** sobre histórico limpo na 25.5,
   preparar a atualização-alvo de salto → intermediários
   ancorados **em ordem, uma linha cada**; repetir o preparo →
   **nenhuma linha nova** no índice; com a fixture sem um
   intermediário, o preparo **recusa ancorar** e mostra a
   mensagem que manda usar o aviso do desktop ou o `atualizar`
   do Terminal.

Fotos em `build133/aceite/provas/` com prefixo `f5-`, cada uma
declarando o guest no `F5-relato.md` (adendo do executor).

## Correções exigidas à F5 (antes/junto da implementação gated)

1. **C1 (obrigatória):** `conferir_guardados()` itera na ordem do
   índice e só arquivos indexados — sem isso o reparo não cura
   nem o caso real (28.5 antes de 28 no `ls`). O §2.4 sai de
   "risco conhecido" e vira parte do item 1.
2. **C2:** definir a âncora do reparo como "elo servido com
   assinatura válida ancora por si só" (princípio da 1ª âncora
   da própria shell), senão o passo 3 aborta o caso do dono.
3. **C3:** menor/maior versão local derivadas dos arquivos em
   disco; definir o rabo "local à frente do repo" (recomendado:
   abortar o reparo).
4. **C4 (log):** o reparo registra o sha local substituído por
   versão (divergência histórico×aplicado auditável).

Nenhuma correção ao item 3 (desktop 9.4.26): **aprovado** nesta
revisão, com a prova de guest pendente no aceite consolidado.

# F5 — Relato da FASE 2 (itens 1 e 2 implementados + bancada) — build133, pacote alvo v29.5

- **Data:** 2026-12-06 · **Nada publicado por esta frente.** Item 3 (desktop 9.4.26) já entregue na Fase 1 — não refeito.
- Correções obrigatórias do revisor (`F5-revisao.md`) **incorporadas**: C1–C4, item a item no §3.

## 0. Bases usadas (shas registrados, como pedido)

| Árvore | Base | Sha |
|---|---|---|
| shell | `build128/comp-shell` **9.5.11** (cópia conferida com `diff -r` vazio antes de editar) | `propria_os.propria` base: `a0b118a0282238b0acaae5799e2838f7f19b39be316649737069056a7dd57bb3` |
| apps | `build133/comp-apps` **sobre a cópia da F3** (`build133/logs/comp-apps-base.txt` existia: base build132/comp-apps 9.3.28, árvore-sha `b6ab75562535ae34f2c4f0adf966625e498f00341877cf680dca7f42fb1003f9`, ia_conversa base `d1de68d05e490a659c2416968ca8c91034f982710df614b27cf4b26275e83595`) | `atualizador.propria` base (= build132, intocado pela F3): `0f71d2dc3efa0ef3730dc938b0d7a4dd1e2ad6027d4eb3d76bcc023842f34b3d` |

Resultado: shell `propria_os.propria` novo sha `da792ebb96adca2342ef4583512122015107732f9084931ca9987adf387d856e`; apps `atualizador.propria` novo sha `c76a095afcf36e3ae143f5b38f31053906b79791a55c03b58f8c10f96737a161`. Diffs escopados conferidos: em `comp-shell` só mudaram `propria_os.propria` + `versao.txt`; em `comp-apps` vs build132 só `atualizador.propria` (F5), `ia_conversa.propria` (F3) + `versao.txt`.

## 1. Item 1 — shell 9.5.11 → **9.5.12** (`build133/comp-shell`)

Tudo em `opt/propria/sistema/propria_os.propria` (1758 → 2035 linhas):

1. **`conferir_guardados()` reescrita (C1):** itera **na ordem das linhas do `indice.txt`, somente arquivos indexados** — a ordem do `ls` (`28.5.json` antes de `28.json`) não é mais usada, e arquivo órfão em `manifestos/` é ignorado em vez de envenenar a corrente. **Duplicidade de linha detectada explicitamente**: `ok=falso`, detalhe `"indice com linha duplicada para <nome>"` (inclusive duplicidade com o mesmo sha — Caso D). Índice vazio com arquivos em disco = ferida reparável; arquivo indexado ausente do disco = erro nomeado. `mostrar_historico()` ganha a ordem certa de graça e passa a apontar o `indice.txt.pre-reparo` quando ele existe.
2. **Nova `reparar_historico(repo, local, tmp, man_alvo, soma_alvo)`:** caminhada **para trás** a partir do manifesto servido (assinatura já verificada pelo chamador), candidatos v−0,5/v−1 (maior primeiro), teto 40 passos, cada elo provado por assinatura Ed25519 (mesmo `openssl pkeyutl`), `versao` e `sha256 == anterior` esperado — tudo em `tmp-ota`, sem ler o índice para nada. Aplicação só depois da corrente inteira conferir: copia os manifestos servidos verificados **até a maior versão em disco** (reparo ≠ atualização), backup **`indice.txt.pre-reparo`** antes de regravar, regravação **atômica** (`indice.txt.tmp` + `mv`), uma linha por versão na ordem da corrente com o **hash servido** (a edição corrigida da 25.5 vence a 1ª). Nunca apaga componente, nunca toca `componentes/`, `pendentes/` ou a versão aplicada. Registra em `registrar("sistema","atualizar","reparo", …)` e anuncia na tela.
3. **Integração:** `comando_atualizar()` e `comando_verificar()` chamam o reparo **no lugar do aborto seco** quando `conferir_guardados()` falha, e **reconfere obrigatoriamente** depois; reparo que não cura = erro original preservado (tela no `atualizar`, `erro=historico de atualizacoes nao confere` no estado do `verificar`). No `verificar`, o reparo que cura segue o fluxo normal **no mesmo ciclo** (o pop-up volta sem outro boot). O texto de `ajuda` foi atualizado para o novo comportamento.

## 2. Item 2 — app Atualizador (apps 9.3.29 da F3 → **9.3.30**, somado)

Editado **sobre** `build133/comp-apps` (a árvore da F3; `ia_conversa.propria` dela intocado), só `atualizador.propria` + `versao.txt`. O worker Python embutido ganhou a **âncora disciplinada** (helpers `ler_indice()`/`ancorar()`/`fmt_v()` + bloco novo no lugar do `copyfile`+append cego), mantida a ordem atual (componentes preparados → `pendentes.json` → âncora):

- **Duplicidade no índice** ou **alvo já ancorado com sha diferente** → recusa ancorar, mensagem mandando rodar `atualizar` no Terminal (que repara).
- **Alvo já ancorado com o mesmo sha** → não duplica a linha.
- **Próximo elo** (`anterior` == último sha do índice) ou histórico vazio → ancora direto.
- **Salto** → caminhada em Python pelos intermediários do repo (mesmos passos v+0,5/v+1 e teto 40 da shell; assinatura + `versao` + `anterior` por elo), ancora intermediários **em ordem** e só então o alvo.
- **Caminhada impossível** → **não ancora nada** e devolve `ERR:Salto de versoes sem corrente completa no repositorio - nada foi ancorado. Use o aviso de atualizacao do desktop ou o comando atualizar no Terminal, que repara o historico.`

## 3. Como C1–C4 foram atendidas

- **C1 (bloqueante):** `conferir_guardados()` pelo índice (ordem das linhas, só indexados) — ver §1.1. Provado na bancada: Caso A (reparo perfeito reconferido OK; com a conferir antiga seria "elo quebrado em 28.5.json") e Caso C (órfão `99.json` ignorado com índice perfeito).
- **C2 (âncora):** definida no código e no log como **"elo servido com assinatura válida ancora por si só"** (princípio da 1ª âncora da Etapa 6/D1): o reparo não exige que o `anterior` do elo mais antigo case com nada local — o anúncio/log diz `reancorado a partir da v<menor> servida e assinada - historico anterior a ela nao reconstruido`. É o que cura o caso do dono (o `anterior` da 25.5 aponta para a v25, fora do disco).
- **C3 (versões pelos arquivos):** menor/maior versão local derivadas de `arquivos_manifestos()` (nomes em disco via `numero()`), nunca do índice. **Rabo local à frente do repo** (maior em disco > alvo servido) → reparo **aborta** com detalhe próprio, sem tocar em nada.
- **C4 (log nomeia o sha substituído):** para cada manifesto cujo arquivo local difere do servido, o registro do reparo traz `"<v>.json local <sha> substituido pelo servido <sha>"` — provado no Caso A2 da bancada (abaixo).

## 4. Bancada — estado envenenado contra repo-fixture (SEM guest)

Método: notebook do dono via Meu PC (Debian, root), layout `/opt/propria` descartável (não existia; removido no fim), motor C 9.15 compilado de `build133/comp-motor`, shell **9.5.12 real** rodando `atualizar verificar`, e o **worker real extraído** do `atualizador.propria` novo (`extrair_worker.py`, compila em `py_compile`). Repo-fixture local assinado com chave de teste: corrente 25.5(corr., desktop 9.4.16) → 26 → 27 → 28 → 28.5 → 29.5(alvo), 1ª edição da 25.5 (desktop 9.4.15) para a linha venenosa, variantes `repo-quebrado` (sig da 27 inválida) e `repo-sem-elo` (sem manifesto-27). Scripts versionados em `build133/logs/f5-bancada/` (`gerar_fixture.py`, `extrair_worker.py`, `rodar_bancada.sh`, `caso-a2.sh`); saída integral em `build133/logs/f5-bancada-resultado.txt` e `f5-bancada-caso-a2.txt`.

**Resultado: 20 PASS, 0 FAIL** (Casos A–F do roteiro do revisor §7.1, adaptados ao código real):

| Caso | Resultado |
|---|---|
| A — veneno do dono (25.5 ×3 nas duas edições + salto 25.5→28.5) | reparo anunciado; estado **sem `erro=` e com `versao=29.5`**; índice regravado com 1 linha/versão na ordem da corrente e o sha servido na 25.5; `indice.txt.pre-reparo` byte-igual ao envenenado; 26/27/28 ancorados; componente aplicado intocado (shell 9.5.11) |
| A2 — disco com o arquivo da **1ª edição** da 25.5 | anúncio/log nomeia os dois shas (`…local f4156719… substituido pelo servido 792bc527…` — hashes **da fixture**); arquivo em disco vira o servido; estado saudável (C4) |
| B — corrente servida quebrada (sig da 27 inválida) | **recusa**: estado com o erro original, índice **byte-idêntico**, nenhum arquivo novo em `manifestos/` |
| C — órfão `99.json` + índice perfeito | ignorado (C1): 29.5 oferecida, sem `erro=` |
| D — duplicidade com o mesmo sha | detectada, curada pelo reparo; índice final com exatamente 1 linha |
| E — worker: salto 25.5→29.5 sobre histórico limpo | `OK_PREP`; intermediários ancorados em ordem, 1 linha cada, alvo por último; **repetir o preparo não duplica linha** |
| F — worker: salto sem o elo 27 no repo | `ERR:Salto de versoes…`; índice intocado; **nada ancorado** |

Ressalvas honestas: a bancada roda a shell fora do SO (layout `/opt/propria` no Debian, `logs.py` ausente → `registrar()` cai no `tentar` dele, sem persistir o log do dia — no sistema real o `registrar` grava via `logs.py`); as fotos de guest continuam sendo do aceite consolidado.

## 5. Roteiro executável do aceite no guest (para o supervisor consolidar)

Pré: claim próprio fresco em `build133/logs/rig-claim-F5.txt`, nenhum claim alheio vigente, guest limpo do ISO 9.1.3 (disco novo, 1366×768) — **um guest por vez, QEMU nunca morto à força**, rig livre da build132.

1. **Fixture v29.5** com os componentes novos: shell **9.5.12**, apps **9.3.30**, desktop **9.4.26** (+ os demais da rodada) e o repo-fixture do §7.0 do `F5-revisao.md` (corrente íntegra 25.5→28.5 nas duas edições da 25.5 + alvo novo acima da aplicada).
2. **Controle saudável:** guest íntegro na 25.5 → `atualizar verificar` → estado sem `erro=`, pop-up da versão nova (foto `f5-01`).
3. **Envenenar** a partição de dados como no §7.2 passo 2 do revisor (só 25.5 corrigida + 28.5 em disco; índice `25.5=<ed1>`, `25.5=<corr>` ×2, `28.5=<sha28.5>`) → `atualizar verificar` com a shell **9.5.11** reproduz `erro=historico de atualizacoes nao confere` (foto/arquivo `f5-02`).
4. **Desktop 9.4.26 + shell velha:** boot → aviso discreto de erro aparece uma vez (foto `f5-03`).
5. **Fixture F5 completa aplicada:** `atualizar verificar` → log do reparo nomeando elos e o sha substituído (C4); `indice.txt.pre-reparo` criado; índice regravado 1 linha/versão com 26/27/28 ancorados; estado sem `erro=` e com a versão nova.
6. **Pop-up de volta na mesma sessão pós-reparo** (foto `f5-04`); `atualizar historico` = "corrente integra (OK)"; `componentes/*/versao.txt` idênticos aos de antes do reparo.
7. **Corrente servida quebrada:** sig da 27 inválida na fixture + re-envenenar → reparo recusa, índice byte-idêntico (sha antes/depois), erro original no estado, aviso discreto no desktop (foto `f5-05`).
8. **App Atualizador 9.3.30:** sobre histórico limpo na 25.5, preparar o alvo de salto → intermediários em ordem, 1 linha cada; repetir → nenhuma linha nova; fixture sem um intermediário → recusa sem ancorar, com a mensagem que manda usar o aviso do desktop ou o `atualizar` do Terminal.

Fotos em `build133/aceite/provas/` com prefixo `f5-`, cada uma declarando o guest neste relato (adendo do aceite).

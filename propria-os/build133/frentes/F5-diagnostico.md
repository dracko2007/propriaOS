# F5 — Diagnóstico e plano (Fase 1, leitura/desenho) — Autorreparo do histórico de atualizações

- **Data:** 2026-12-06 · **Pacote alvo:** v29.5 (build133). Nada publicado por esta frente.
- **Árvores lidas (v28.5):** shell **9.5.11** (`propria_os.propria` — ver §0, onde ela mora de verdade), apps **9.3.27** (`build131/comp-apps/opt/propria/apps/atualizador.propria`), desktop **9.4.24** (`build131/comp-desktop/.../desktop_sessao.propria`), conferidos contra `build133/comp-desktop` (9.4.25, F1) no item 3.
- **Diagnóstico de origem:** fechado na conversa principal, no hardware real do dono (evidência em §1). Este documento não reabre hipótese: mapeia o defeito no código, desenha as 3 correções e fixa portões/aceite.

---

## 0. Onde cada peça mora (fato de árvore, conferido arquivo a arquivo)

| Peça | Arquivo real | Versão v28.5 |
|---|---|---|
| Shell (`atualizar`, `atualizar verificar`, corrente) | `opt/propria/sistema/propria_os.propria`, componente **shell** — árvore própria `comp-shell` (última editada: `build128/comp-shell`, 9.5.11; byte-idêntica ao `propria_os.propria` do tarball `shell-9.5.11.tar.gz` da fixture 48 da build131 — diff vazio, conferido nesta fase) | 9.5.11 |
| App Atualizador | `build131/comp-apps/opt/propria/apps/atualizador.propria` | apps 9.3.27 |
| Desktop (pop-up) | `build131/comp-desktop/opt/propria/apps/desktop_sessao.propria`, `verificar_atualizacao()` | desktop 9.4.24 |

⚠️ **Divergência com o enunciado da frente:** a shell **não** mora na árvore de serviços — `comp-servicos` (build131 e build132) não contém `propria_os.propria` (conferido: `find` vazio; o tarball `servicos-9.4.29.tar.gz` também não o contém). Ela é o componente `shell`, com árvore `comp-shell`. **Consequência para a Fase 2:** além de copiar `build132/comp-servicos`/`comp-apps` quando o portão abrir, a F5 precisa criar `build133/comp-shell` a partir de `build128/comp-shell` (a fonte viva da 9.5.11) — ou da árvore que a conversa principal indicar se a build132 tiver criado uma. Sem isso, o item 1 (o coração da frente) não tem onde ser editado. Registrado aqui para a conversa principal confirmar no portão.

**Estado dos portões no momento deste diagnóstico:**
- `build132/comp-servicos` (9.4.30) e `build132/comp-apps` (9.3.28) **já existem**, mas `build132/NOTAS-132.md` **ainda não** → portão da Fase 2 (itens 1 e 2) **FECHADO**. Nenhuma cópia/edição feita nessas árvores.
- `build133/frentes/F1-relato.md` **existe** (F1 entregou desktop 9.4.25 sobre `build133/comp-desktop`) → portão do item 3 **ABERTO**. A função `verificar_atualizacao()` na árvore da F1 está byte-a-byte como na 9.4.24 (a F1 não tocou nesse trecho — conferido por leitura direta, linhas 1283–1358 da árvore build133).

---

## 1. O defeito, ancorado na evidência e no código

**Evidência (hardware real do dono, partição de dados):**
- `dados/.sistema/atualizacao-disponivel.txt` (12:30:04): `versao=` vazio + `erro=historico de atualizacoes nao confere`.
- `dados/.sistema/manifestos/indice.txt`: (a) `25.5.json` **3×** — 1ª com o hash da primeira edição da v25.5 (`5a63bc22…`, publicação dupla de 2026-12-05), depois com o da edição corrigida (`a387649e…`); (b) salto **25.5 → 28.5** sem 26/27/28 — o app Atualizador ancorou a 28.5 direto; o `anterior` da 28.5 é o hash da 28, que não consta.

**Como o código produz exatamente esse quadro:**

### 1.1 Shell — `conferir_guardados()` (propria_os.propria, ~l. 337–370)
- Lê `indice.txt` para um **dicionário** `nome → sha`: linha duplicada **sobrescreve** a anterior (a última vence, sem nenhum alarme sobre a duplicidade em si).
- Itera os arquivos de `manifestos/` na ordem do `ls` e exige, para cada arquivo além do primeiro: `manifesto.anterior == sha256(arquivo anterior)`. Com só `25.5.json` e `28.5.json` no disco, o elo exigido é `28.5.anterior == sha256(25.5.json)` — mas `28.5.anterior` é o hash da **28** → **"elo quebrado"** → `ok=falso`.
- Se a linha que vence no dicionário for a da edição errada, o mesmo ponto acusa **"ADULTERADO"**.
- **Não há nenhum caminho de reparo:** `comando_atualizar()` (~l. 622) e `comando_verificar()` (~l. 893) tratam `ok=falso` como aborto terminal. O `verificar` grava `erro=historico de atualizacoes nao confere` e morre aí — para sempre, porque o estado local nunca muda sozinho. É a falha permanente que o dono viu.

### 1.2 Shell — a caminhada existente NÃO cobre este caso
A build116/126 já tem `caminhar_cadeia()` (~l. 466): anda **para a frente** a partir do *último guardado confiável* (`conf_cadeia["ultimo_sha"]`), tentando candidatos v+0.5/v+1, conferindo assinatura+`anterior` de cada elo. Ela resolve "máquina sadia que pulou versões publicadas". Mas ela é **inalcançável** no estado envenenado: tanto `atualizar` quanto `verificar` abortam **antes**, no `se nao conf_cadeia["ok"]` — a caminhada pressupõe um histórico local íntegro de onde partir, e é exatamente ele que está quebrado. O reparo precisa de uma âncora que **não** dependa do índice local: a corrente **servida** (assinada).

### 1.3 App Atualizador — a âncora de salto (atualizador.propria, worker Python embutido, ~l. 397–399)
No fim do modo `preparar`, o worker faz, **sem conferir corrente nenhuma**:
```python
shutil.copyfile(TMP+'/manifesto.json', SIS+'/manifestos/'+str(man['versao'])+'.json')
open(SIS+'/manifestos/indice.txt', 'a').write(str(man['versao'])+'.json='+sha(TMP+'/manifesto.json')+'\n')
```
- Não lê o índice, não compara `man['anterior']` com o último sha guardado, não caminha intermediários, não detecta duplicidade (rodar duas vezes ancora duas vezes — é também uma das fontes plausíveis de linha repetida no índice).
- Contraste com a shell pós-build107/M1: ela só ancora **depois** de todos os componentes baixados e conferidos, e com a corrente conferida antes. O app ficou para trás nessa disciplina.
- Resultado no hardware real: 28.5 ancorada direto sobre 25.5 → §1.1 quebra no boot seguinte → §1.4 silencia.

### 1.4 Desktop — o `erro=` jogado fora (desktop_sessao.propria, `verificar_atualizacao()`)
- O parser lê só `versao` e `componentes`. A linha `erro=` **não é nem capturada**.
- `se versao_nova == "" { retorne 0 }` — com erro, a função sai em silêncio, indistinguível de "sistema atualizado". Falha silenciosa, exatamente como diagnosticado.

---

## 2. Correção 1 — Autorreparo do histórico (shell, `propria_os.propria`)

### 2.1 Desenho: `reparar_historico(repo, local, tmp)`
Nova função, chamada por `comando_atualizar()` e `comando_verificar()` **no lugar do aborto seco** quando `conferir_guardados()` devolve `ok=falso` (e, no `atualizar`, também quando o índice tiver duplicidade detectável mesmo com `ok=verdadeiro` — ver 2.4). Pré-condição: manifesto servido (`manifesto.json` + `.sig`) já baixado e com assinatura verificada pelo chamador (o fluxo atual já garante isso antes da conferência).

**Princípio:** a verdade é a corrente **servida e assinada**; o índice local é um cache dela. Reparo = reconstruir o cache andando a corrente servida. Componente aplicado e versão aplicada **não são tocados** — o reparo só mexe em `dados/.sistema/manifestos/*.json` e `indice.txt`.

**Algoritmo (caminhada para trás a partir do alvo servido, sem depender de nada local):**
1. `alvo` = manifesto servido já verificado; `esperado` = sha256 dele; `v` = `alvo.versao`; lista `elos = []`.
2. Enquanto `v` for maior que a **menor versão local guardada** (ou até o manifesto corrente não ter `anterior`):
   - Tenta os candidatos `v−0.5` e `v−1` (o maior primeiro — espelho dos passos da caminhada existente): baixa `manifesto-<cand>.json` + `.sig` para `tmp-ota` (apagando resíduo antes, como `caminhar_cadeia` já faz), verifica a assinatura Ed25519 (mesmo `openssl pkeyutl` da casa), confere `texto(m.versao) == texto(cand)` e `sha256(arquivo) == esperado_anterior` (o campo `anterior` do elo já coletado).
   - Candidato que confere vira elo: `esperado = m.anterior`, `v = cand`, segue. Nenhum candidato confere → **reparo aborta** (ver 2.3). Teto de 40 passos, como na caminhada existente.
3. Ao terminar, `elos` (invertidos) + o manifesto mais antigo formam a corrente servida completa entre a âncora mais antiga e o alvo. **Conferência final obrigatória:** o elo mais antigo tem de casar com algo defensável — ou ele não tem `anterior`, ou o `anterior` dele é o sha de um manifesto local **cujo arquivo confere com o servido** (mesma versão, mesmo sha). Se a corrente servida não alcança nenhuma âncora local nem um início de corrente, aborta (não se inventa história).
4. **Aplicação do reparo (só manifestos):**
   - Para cada versão da corrente reconstruída **até a maior versão já ancorada localmente** (no caso do dono: 28.5 — reparar não é atualizar; versão acima da aplicada só entra se já estava ancorada): se o arquivo local difere do servido verificado (ou falta), copia o verificado por cima. **Duplicidade resolve aqui:** o hash que vale é o da corrente servida (a edição corrigida `a387649e…` vence a primeira `5a63bc22…`; se o arquivo local for o da edição velha, ele é substituído pelo servido assinado — é um manifesto, não um componente).
   - Regrava `indice.txt` **do zero, atomicamente** (escreve `indice.txt.tmp`, `mv` por cima): exatamente **uma linha por versão**, na ordem da corrente, `"<v>.json=<sha servido>"`. Nada de append.
   - Arquivos locais de versões **fora** da corrente servida reconstruída: **não apaga** (conservador); mas eles também não entram no índice novo — e `conferir_guardados()` itera arquivos do diretório… (ver 2.4, ajuste necessário).
   - Registra no log de eventos (`registrar("sistema","atualizar","reparo", ...)`) e mostra na tela: "Histórico de atualizações reparado: N manifestos reancorados pela corrente assinada do repositório." No `verificar`, o estado gravado **não** leva `erro=` se o reparo curou (segue o fluxo normal e pode oferecer a versão nova).
5. Depois do reparo, o chamador **roda `conferir_guardados()` de novo** e só segue se `ok=verdadeiro`. Reparo que não cura = erro de sempre, com o motivo original preservado.

### 2.2 Por que para trás (e não reusar `caminhar_cadeia` como está)
`caminhar_cadeia` parte de `ultimo_sha` local — que no envenenamento é justamente o que não se pode confiar (o "último" pelo `ls` é a 28.5 de salto, e o índice mente). A caminhada para trás parte do manifesto servido **assinado** e de hashes encadeados nele: cada passo é provado por sha256+assinatura, sem ler o índice local para nada além de saber *até onde* reparar. Os helpers existentes (`baixar_um`, verificação openssl, formato de âncora de `ancorar_elos`) são reusados no que couber.

### 2.3 Salvaguardas (o reparo nunca pode piorar o estado)
- Assinatura inválida, elo faltando, sha divergente ou corrente servida que não alcança âncora local → **aborta sem tocar em nada** (trabalha em `tmp-ota`; o índice só é regravado no passo 4, depois de tudo conferido) e o erro original é o que vai para a tela/arquivo de estado.
- Nunca apaga componente, nunca mexe em `componentes/`, `pendentes/` ou na versão aplicada; nunca ancora versão **acima** da maior já ancorada (reparo ≠ atualização disfarçada).
- Backup do índice envenenado antes da regravação: `indice.txt.pre-reparo` no mesmo diretório (evidência + volta manual possível).

### 2.4 Ajuste companheiro em `conferir_guardados()`
- Detectar **duplicidade** explicitamente: se uma linha se repete para o mesmo nome (mesmo com o sha "certo" vencendo no dicionário), devolver `ok=falso` com detalhe próprio (`"indice com linha duplicada para <nome>"`) — hoje a duplicidade passa despercebida quando a última linha é a boa, e é ela que o reparo precisa enxergar como ferida.
- A ordem de iteração deve ser a **ordem do índice reconstruído** ou ordenação por versão — o `ls` alfabético quebra com versões de larguras diferentes (ex.: `9.json` depois de `28.5.json`). Fora do escopo mínimo se o aceite não pedir; fica registrado como risco conhecido, com a regravação ordenada do reparo mitigando o caso real.

### 2.5 Onde entra em cada comando
- `comando_verificar()`: `ok=falso` → tenta `reparar_historico()` → reconferiu OK → segue o fluxo normal (inclusive oferecer versão nova no mesmo ciclo: é o que faz o pop-up voltar a aparecer **sem esperar outro boot**). Falhou → grava o `erro=` de sempre.
- `comando_atualizar()`: idem, antes de qualquer download de componente.
- `atualizar historico` (`mostrar_historico()`): passa a **mostrar** a corrente reparada íntegra; opcionalmente aponta o `indice.txt.pre-reparo` quando ele existe. (Sem reparo automático aqui — comando de leitura não deve escrever; o reparo mora em verificar/atualizar.)

---

## 3. Correção 2 — O app Atualizador não ancora salto sozinho (apps, `atualizador.propria`)

No worker Python embutido (`iniciar_worker`, trecho da âncora ~l. 397–399), trocar a âncora direta por **âncora disciplinada**, na mesma ordem da shell:

1. Antes de ancorar, o worker lê o índice local e monta o mapa `versão → sha` **detectando duplicidade**; pega o último sha da corrente (pela ordem das linhas válidas).
2. **Caso direto** (`man.anterior == último sha`, ou histórico vazio): ancora como hoje — mas só se a versão **ainda não** estiver no índice (se estiver com o mesmo sha, não duplica a linha; se estiver com sha diferente, é ferida → cai no caso 3).
3. **Caso salto** (`man.anterior != último sha`): o worker **executa a caminhada** equivalente à da shell, em Python (ele já baixa e verifica assinatura com `openssl` via subprocess — mesmo padrão): baixa `manifesto-<v>.json`+`.sig` dos intermediários (passos v+0.5/v+1 a partir da última versão local, conferindo assinatura, `versao` e `anterior` de cada elo, como `caminhar_cadeia`), ancora os intermediários **em ordem** (arquivo + linha) e só então o alvo.
4. **Caminhada impossível** (elo faltando/não confere/sem rede para o intermediário): **não ancora nada** e devolve status de erro claro para a UI, ex.: `ERR:Salto de versoes sem corrente completa no repositorio - nada foi ancorado. Use o aviso de atualizacao do desktop ou o comando 'atualizar' no Terminal, que repara o historico.` (a mensagem final segue o item 2 da especificação: executar a caminhada **ou** recusar mandando usar o aviso/terminal — o desenho acima faz a caminhada e só recusa quando ela é impossível).
5. A âncora do alvo continua **depois** de os componentes estarem preparados (ordem atual do worker já é essa: `pendentes.json` gravado antes da âncora — manter).

Nota de implementação: o worker é gerado como string dentro do `.propria`; a caminhada entra como linhas de código Python nessa mesma string, no estilo existente (sem dependências novas: `urllib`/`subprocess`/`hashlib` já são usados ali). Bump de versão do componente apps na Fase 2, somando com o que a F3 tiver feito na mesma árvore (regra do portão: editar sobre o trabalho dela, nunca recopiar por cima).

---

## 4. Correção 3 — Erro de verificação visível no desktop (desktop, `desktop_sessao.propria`)

**Portão ABERTO** (F1-relato existe; trecho conferido intacto na árvore build133). Desenho — e implementação nesta mesma rodada, logo após este diagnóstico:

1. `verificar_atualizacao()` passa a capturar a linha `erro=` (via `comeca_com(linha, "erro=")` + `resto_depois(linha, 5)` — helpers que o próprio arquivo já define; o parser atual por `dividir(l,"=")` truncaria um motivo que contivesse `=`).
2. Se `versao == ""` e `erro != ""`: mostra **uma vez por sessão** um aviso discreto — janelinha pequena própria (`jan_atualiz_erro`, flag `atualiz_erro_mostrado`), título "Atualizações", texto `Não consegui verificar atualizações: <motivo curto>` + botão [Fechar]. "Discreto": sem o formato de pop-up de oferta (sem Sim/Não, sem apagar o arquivo de estado — o `vigiar_atualizacao()` continua dono da limpeza nos caminhos de sucesso).
3. Se `versao != ""` (mesmo que haja `erro=` residual — não ocorre no formato atual da shell, que grava um ou outro), o pop-up de oferta tem precedência e o aviso de erro não aparece.
4. Log da sessão: `registrar_log("atualizacao", "erro-verificacao", <motivo>)`, para o aceite enxergar o aviso no log mesmo sem foto.
5. Bump do componente desktop somando sobre a F1 (9.4.25 → **9.4.26**), registrado no relato da F5 para o empacotamento da v29.5 não confundir com a 9.4.25 da F1.

---

## 5. Aceite desenhado (guest limpo, quando o rig for da F5)

Pré-condições do rig: claim próprio em `build133/logs/rig-claim-F5.txt` fresco, nenhum claim alheio vigente, build132 já terminou o guest dela; **um guest por vez, QEMU nunca morto à força**. Guest **limpo**: instalação do zero do ISO 9.1.3, disco novo, 1366×768, corrente aplicada em ordem até a versão-base do aceite; repo-fixture local com a corrente íntegra assinada (25.5 nas duas edições para montar o veneno + 26/27/28/28.5 + uma versão nova acima da aplicada, para o pop-up ter o que oferecer).

**Roteiro:**
1. **Saudável (controle):** no guest limpo e íntegro, `atualizar verificar` com versão nova no fixture → pop-up aparece (prova de que o caminho bom não regrediu).
2. **Envenenar** (na partição de dados do guest, com o sistema parado ou via shell do próprio guest): reconstruir o índice do dono — `25.5.json` 3× (1ª linha com `5a63bc22…`, depois `a387649e…`), sem 26/27/28, com `28.5.json` ancorada direto (arquivo da 28.5 presente, `anterior` = hash da 28). Rodar `atualizar verificar` com a shell **antiga** (ou só conferir o arquivo de estado) → reproduz `erro=historico de atualizacoes nao confere` (linha de base do defeito).
3. **Aplicar a fixture da F5** (shell nova + apps novo + desktop novo) e rodar `atualizar verificar` → esperado: reparo registrado no log, `indice.txt` regravado íntegro (uma linha por versão, 25.5 com o hash servido, 26/27/28 ancorados, ordem da corrente), `conferir` OK, e o arquivo de estado **sem** `erro=` e **com** a versão nova do fixture.
4. **Pop-up:** boot/sessão nova no guest → o pop-up de atualização **aparece** (foto `f5-…`), e o desktop, no estado envenenado pré-reparo (passo 2 com desktop novo, se a ordem das fixtures permitir), mostra o **aviso discreto de erro** em vez de silêncio (foto).
5. **App:** no app Atualizador novo, preparar uma atualização de salto sobre um histórico limpo → intermediários ancorados em ordem, sem duplicidade; repetir o preparo → nenhuma linha duplicada nova.
6. **Integridade pós-reparo:** `atualizar historico` mostra "corrente integra (OK)"; versão aplicada e componentes **idênticos** aos de antes do reparo (o reparo não atualizou nada sozinho).

Fotos em `build133/aceite/provas/` com prefixo `f5-`; cada prova declara o guest onde foi feita no `F5-relato.md`.

---

## 6. Resumo da Fase 2 (quando os portões abrirem)

| Item | Árvore de trabalho | Base | Bump esperado |
|---|---|---|---|
| 1 — autorreparo (shell) | `build133/comp-shell` (a criar — ver §0) | `build128/comp-shell` 9.5.11 (ou indicação da conversa principal) | shell 9.5.12 |
| 1/2 — apps | `build133/comp-apps` (copiar de `build132/comp-apps` quando `NOTAS-132.md` existir; se a F3 já tiver copiado/editado, editar sobre o dela) | apps 9.3.28 (+ F3) | somar sobre a versão que estiver na árvore |
| 3 — desktop | `build133/comp-desktop` (**feito nesta rodada**, portão da F1 aberto) | desktop 9.4.25 (F1) | desktop 9.4.26 |


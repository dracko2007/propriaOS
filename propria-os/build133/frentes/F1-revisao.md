# F1 — REVISÃO independente (build133, desktop 9.4.25)

Revisor da dupla F1. Não editei nenhuma árvore do executor; minhas
provas rodaram em fixture própria (`/tmp/f1rev`, Xvfb :98,
1366×768, motor 9.14 recompilado por mim de
`linguagem-propria/motor-c/propria.c`, desktop = arquivo atual
de `build133/comp-desktop`, md5 idêntico ao da árvore:
`a4aaa888720298db580d737229a2d010`). Fotos minhas em
`build133/aceite/provas/` com prefixo `f1-rev-`.
O guest do rig NÃO foi usado (build132, claim alheio) — revisão
de fonte + simulação local, como mandado.

## 1. Auditoria de aridade

**Script do executor, rodado por mim: CONFERE o resultado.**
Nos 3 `.propria` da build133: **68 registros, 1 desencontro
antes (build131: `ao_todos_luna(0)` em `area_clique`), 0 depois**.
Na build131 o mesmo script reproduz exatamente o 1.

**A contagem "68", porém, NÃO CONFERE — o script subconta.**
Ele trunca cada chamada no primeiro `)` (`trecho.split(")")[0]`),
então perde todo callback que vem DEPOIS de uma chamada aninhada
na mesma primitiva. Minha auditoria independente, com parser de
parênteses balanceados (ignorando linhas de comentário), acha:

| Árvore | Registros reais | Desencontros |
|---|---|---|
| build131 (antes) | 71 | **1** (`ao_todos_luna`) |
| build133 à época da F1 | 71 | **0** |
| build133 atual (com o `botao` novo da F5) | 72 | **0** |

Os 3 registros que o script dele perde são todos
`imagem(...)` com `icone_exibicao(...)` antes do callback:
2× `ao_clicar_icone(1)` e 1× `ao_nada(1)` — **os 3 com aridade
certa**. Ou seja: a conclusão que importa (1 antes, **0 depois**,
`ao_todos_luna` era a única instância da classe) **CONFERE sob
auditoria mais forte que a dele**; só o total "68" está errado
(o certo é 71). Item de correção para o executor: corrigir o
script (parênteses balanceados) e o número no relato — a
correção de código NÃO muda.

**Callback fora da tabela dele: NÃO EXISTE — CONFERE.**
Conferi no fonte do motor: `gui_arg_callback()` (motor 9.14 e
9.15) lista exatamente as 7 primitivas da tabela dele
(`botao`, `botao_cor`, `lista`, `ao_enviar`, `temporizador`,
`imagem`, `area_clique`). Funções não são valores na linguagem
(sem registro indireto por variável/string — grep nos 3 fontes
só acha referências diretas como último argumento dessas
primitivas); `campo` só ganha callback via `ao_enviar`
(coberto). Nenhum outro mecanismo de registro existe.

**Mecanismo da morte, conferido por mim no motor 9.14:**
`gui_despachar` chama o callback de `area_clique` com 1
argumento e `chamar()` faz `die()` em desencontro —
`"%s espera %d argumentos, recebeu %d"` (propria.c:3912), o
texto exato citado do pacote de crash do dono. A correção
`ao_todos_luna() → ao_todos_luna(arg)` é a raiz certa.

## 2. Diff contra build131/comp-desktop

**Os 4 pontos lógicos da F1: CONFERE, cirúrgicos.** No
`desktop_sessao.propria` são 5 hunks textuais, todos em código
só-Luna:
1. `ao_todos_luna(arg)` + comentário (a correção);
2. Explorador → ícone do Gestor em `abrir_menu_luna` (ação
   continua "Arquivos", com guarda `tem_chave`);
3. "Executar..." sem ícone — 2 hunks do mesmo ponto: guarda
   `icone != ""` em `item_menu_luna` + `ic_d = ""` no laço;
4. Bandeja Luna: `bateria.png` → `icones/luna/tray_modo.png`,
   dentro do ramo Luna de `atualizar_bandeja`.

**Ramo Propria UX intocado: CONFERE pelo diff** — nenhum hunk
toca função do UX; no hunk da bandeja só muda a linha do ramo
`modo_luna`, o `senao` (UX) está byte-idêntico.

**⚠️ NÃO CONFERE mais a frase do relato "o diff total contra a
build131 é só …"** — era verdade às 04:29 (hora do relato),
mas às 04:32 a **F5 gravou no mesmo arquivo** (mesma versão
9.4.25) os hunks dela: leitura da linha `erro=` em
`vigiar_atualizacao`, o aviso `mostrar_aviso_erro_atualizacao`
e o global `atualiz_erro_mostrado` (≈46 linhas, marcados
"build133 (F5)" nos comentários). Não é trabalho nem defeito
da F1 — mas o supervisor não deve atribuir o diff total atual
à F1, e o aceite deve saber que a 9.4.25 de agora = F1 + F5.

## 3. Simulação local refeita por mim (Xvfb 1366×768)

Reproduzível. Dois tropeços de fixture, nenhum do código:
(a) minha primeira montagem usou só os ícones do comp-desktop
e o painel Programas morreu em `imagem(): arquivo nao
encontrado: icones/atualizador.png` — esses 9 ícones vêm do
comp-apps no sistema instalado; mesclei o fixture do executor
(arquivos comuns byte-idênticos) e seguiu; (b) um
`windowclose` externo meu no painel Energia deixou a janela
stale e gerou um `fechar(): janela invalida` (linha 2347) que
matou a 1ª tentativa de logoff — repeti o logoff limpo, sem o
artefato (abaixo).

| Item crítico | Resultado meu | Evidência |
|---|---|---|
| "Todos os programas" abre, sessão vive | ✅ **CONFERE** | modo teste E real: janela `Programas` aberta, processo VIVO, stderr sem o erro de aridade (`f1-rev-A-todos-abriu.png`) |
| Item dentro do painel lança o app | ✅ **CONFERE** (despacho) | clique em Configurações no painel → marcador `Configurações` (teste) e `lancado: Configurações` (real) |
| Painel de Controle abre Configurações | ✅ **CONFERE** (despacho) | menu Luna (420,426) → marcador `Configurações` (teste) e `lancado: Configurações` (real) |
| [Desligar o computador] | ✅ **CONFERE** | abre a janela `Energia` (`f1-rev-B-energia.png`) |
| [Fazer logoff] | ✅ **CONFERE** | repetição limpa: janela `Encerrando` em +1 s, processo vivo, **stderr útil vazio** (`f1-rev-C-logoff.png`); o fim da sessão em si (kill do X) não acontece sob Xvfb — como no relato dele, vale a prova da build131 no hardware |

**Ressalva honesta sobre "lança o app" em modo real (vale para
a minha simulação E para a do executor):** o `lancar` real
passa por `/opt/propria/sistema/app-vigia.sh` (componente
serviços), que **não existe neste sandbox** — o clique despacha
e o desktop registra `lancado:`, mas a janela do app não se
materializa pela via real aqui. A janela de Configurações da
foto dele (`f1-sim-programas-config.png`) só pode ter vindo de
lançamento direto do app (existe `config-direto.log` no
fixture dele) — e eu reproduzi exatamente isso: lançamento
direto de `configuracoes.propria` no meu fixture abre a janela
"Configurações" (`f1-rev-B-config-direto.png`). Despacho do
desktop ✓ + app abre ✓; a cadeia completa clique→vigia→janela
só é provável no guest limpo (roteiro §6 do relato dele).

## 4. "Configurações não funciona" — veredito

**CONFERE: a explicação do executor é a única consistente com
as evidências disponíveis.** (i) Não há defeito no caminho do
Configurações: o despacho Luna (`ao_item_luna →
escolher("Configurações") → lancar`, e o Painel de Controle)
é o mesmo código intocado desde a build131 e funcionou nas
minhas simulações pelos DOIS caminhos; o app em si abre.
(ii) No Luna, a outra rota para o Configurações é o painel
Programas — que só abre pelo botão que **matava a sessão**:
o dono estava, pela linha do tempo do próprio log dele, num
ciclo de 3 mortes em ~1 min; qualquer clique nessa janela cai
em sessão morta/recém-renascida e "não funciona".
(iii) Nenhuma hipótese alternativa sobrevive: app quebrado
(refutado — abre), item do menu quebrado (refutado — despacha),
regressão da F1 (o caminho não está no diff).
Limite da minha verificação: o pacote de crash do dono não
está no workspace — conferi a citação dele contra o mecanismo
real do motor (texto do `die` idêntico) e contra o
comportamento reproduzido, não o pacote em si. A prova final
continua sendo o clique no Painel de Controle no guest limpo,
como o próprio executor roteirizou.

## Resumo dos itens de correção (para o executor/supervisor)

1. Script de aridade subconta (68 → real 71); corrigir o
   script e o número no relato. **Conclusão 1→0 CONFERE.**
2. O diff total atual contra a build131 inclui os hunks da
   **F5** no mesmo arquivo/versão — não atribuir à F1.
3. Nenhuma correção de código da F1 é necessária: os 4 pontos
   estão certos, cirúrgicos e o UX está intocado.

# RELATÓRIO F1 — build138-remoto: diagnóstico na fonte do sintoma S1

**Sintoma S1:** na sessão remota (xrdp/Xvnc, usuário comum `teste`, desktop 9.4.27 da v31), os apps não abrem ao clicar, sem pacote de crash e sem erro visível.

**Fontes (só leitura, nada editado):**
- DESK = `build133/comp-desktop/opt/propria/apps/desktop_sessao.propria` (9.4.27, byte-exato na v31)
- MOTOR = `build134/comp-motor/propria.c` (9.17)
- VIGIA = `build135/comp-servicos/opt/propria/sistema/app-vigia.sh`; REMOTA = `build135/comp-servicos/opt/propria/sistema/server/sessao-remota.sh`; LOGS = `build135/comp-servicos/opt/propria/sistema/logs.py`; EVENTO = `build133/comp-shell/opt/propria/sistema/evento.py` (não está na árvore de serviços; mora no componente shell)
- Evidência: `build137-terminal/evidencia/desktop-remoto.log` (5 avisos, linha 2408), `2026-12-07.log`, `ACHADOS-PASSO1.md`, `metadados-particao.txt`; mecanismo da linha 2408 já provado em `build137-terminal/DIAG-servidor.md` §4 (não repetido aqui, só estendido).

**Resumo executivo:** S1 não tem uma causa única; tem uma causa primária provada (H1, na forma corrigida abaixo), um amplificador provado de invisibilidade (H3) e uma fragilidade real que pode matar lançamentos individuais em silêncio (H2). H4 explica falhas de um subconjunto de apps mesmo com o lançamento são. A frase "os apps não abrem" é, na evidência disponível, sobretudo "o painel Programas e o menu não abrem": os 5 cliques registrados na sessão remota são `ao_todos_luna` ×4 e `ao_iniciar_img` ×1 — o usuário nunca chegou a um clique que alcançasse `lancar()` (não há nenhuma linha `lancado:` no `desktop-remoto.log`, embora `lancar()` a emita em DESK:272 no stdout da sessão, que a REMOTA anexa a esse mesmo log).

---

## H1 — fechar() com die antes da ação aborta o callback

**Veredito: CONFIRMADA no mecanismo; REFUTADA na forma literal para o caminho principal de lançamento; CONFIRMADA para todos os caminhos de ABERTURA de painel e para o caminho de negação. É a causa primária de S1.**

### O mecanismo (já provado no DIAG §4, recapitulado em 3 linhas)
Janela destruída por fora (WM_DELETE/DestroyNotify, MOTOR:2715-2722) zera `ativa` no motor sem avisar a camada Propria; a flag do DESK fica `verdadeiro`; o próximo `fechar()` cai em `gui_pegar` (MOTOR:1738-1742) → `die()` (MOTOR:532-537) → `longjmp` para o tratador mais próximo. Como nenhum `fechar_*` tem `tentar/erro`, o tratador é o `gui_chamar_seguro` do callback inteiro (MOTOR:2740-2762): **tudo o que o callback ainda ia fazer depois do ponto do die não executa**, e a flag nunca é zerada (a linha seguinte ao `fechar()` é inalcançável), logo o defeito é auto-perpetuante na sessão.

### Mapa completo dos caminhos (ordem real fechar × ação)

| Caminho | Ordem no código | Se um fechar_* der die, o que se perde |
|---|---|---|
| **Painel Programas** — `ao_todos_luna` (DESK:2786) → `ao_programas_menu` (2419) | `fechar_menu()` (2420, que chama `fechar_programas()` em 295), `fechar_janelas()`, `fechar_bandeja()` — **tudo ANTES** de criar a janela (2438-2452) | **A janela Programas inteira: nunca abre.** É exatamente a assinatura da evidência (4 dos 5 avisos são `ao_todos_luna` via linha 2408). Como Programas é a única lista completa de apps, isto sozinho produz "os apps não abrem". |
| **Menu Iniciar** — `ao_iniciar_img` (2643) → `ao_iniciar` (2647) | ramo alternar: `fechar_menu()` (2653) e nada mais; ramo abrir: `fechar_janelas/fechar_conf/fechar_bandeja/fechar_datahora` (2661-2664) **ANTES** de `abrir_menu_luna()`/criar o menu | No ramo alternar, o die em `fechar_programas` acontece depois de o menu já ter fechado (perde-se "só" a sanidade do estado — a flag de Programas fica presa para sempre). Se a janela morta for a do próprio menu/janelas/conf/bandeja/datahora, o menu **não abre** nesse clique. 1 dos 5 avisos é deste caminho. |
| **Item de app no menu/Programas** — `ao_area_menu` (2244) / imagem → `ao_clicar_icone` (2116) → `escolher` (2003) | apps da Central: `lancar()` (2018) **antes** de `fechar_menu()` (2019); apps fixos: `lancar()` dentro dos `se` (2024-2110) e `fechar_menu()` só no fim (2111) | **O lançamento NÃO se perde** — `lancar()` já despachou (é assíncrono, `&` em DESK:271). Perde-se o fecho limpo: menu/Programas ficam com flag presa e o painel morto continua "aberto" no estado. Ou seja: por este caminho o app abriria mesmo com o defeito — refutação da forma literal da H1. |
| **Acesso negado** — `escolher` (2005-2009) | `fechar_menu()` **ANTES** de `mostrar_negado()` | O aviso "não liberado" nunca aparece: para app barrado, o clique parece não fazer nada (relevante p/ usuário comum, ver H4). |
| **Meus Documentos (Luna)** — `ao_item_luna` (2766), ramo `pc:documentos` | `lancar()` (2779) antes de `fechar_menu()` (2780); ramo negado: `fechar_menu()` antes de `mostrar_negado()` | Igual ao `escolher`: lança; o negado some. |
| **Painel Energia** — `ao_energia_menu` (2379) | `fechar_menu/fechar_janelas/fechar_bandeja` (2380-2382) **ANTES** de criar o painel | Painel nunca abre. |
| **Confirmação desligar/reiniciar** — `pedir_confirmacao` (1768) | `fechar_menu/fechar_janelas/fechar_bandeja` (1769-1771) **ANTES** de criar a janela de confirmação | A confirmação nunca aparece: Desligar/Reiniciar "não respondem". |
| **Confirmar (ação de energia)** — `ao_confirmar` (1738) | `fechar_conf()` (1740) **ANTES** de agendar/mostrar encerrando (1744-1760) | Se `janela_conf` estiver morta, **a ação de desligar/reiniciar se perde inteira**. |
| **Linha de energia** — `ao_linha_energia` (2352) | `fechar_energia()` (2359) **ANTES** de `ao_desligar/ao_reiniciar/ao_suspender/ao_sair` | Idem: ação de energia perdida se o painel Energia estiver morto. |
| **Prompt do botão de energia** — `abrir_prompt_energia` (1674) | `fechar_menu/fechar_janelas/fechar_bandeja` (1675-1677) antes de criar | Prompt nunca abre. `ao_prompt_desligar/suspender`: `fechar_prompt()` antes da ação — mesma perda se `jan_prompt` morto. |
| **Lista de janelas** — `ao_janelas` (2278) | ramo abrir: `fechar_menu/fechar_bandeja` (2288-2289) antes de criar | Lista nunca abre. |
| **Popup Data/Hora (Luna)** — `abrir_datahora` (2603) | `fechar_menu/fechar_bandeja/fechar_janelas/fechar_conf` (2612-2615) antes de criar | Popup nunca abre. `ao_datahora_mais` (2593): `fechar_datahora()` **antes** de `escolher("Configurações")` — lançamento perdido se o popup estiver morto. `ao_datahora_segundos/data`: `fechar_datahora()` antes de `abrir_datahora()` — perde o reabrir (o ajuste de exibição parece não responder). |
| **Bandeja** — `ao_bandeja_abrir` (1223) | `fechar_menu/fechar_janelas/fechar_datahora/fechar_conf/fechar_bandeja` (1268-1272) antes de `abrir_pop_status()` | Painel de status nunca abre. |
| **Pop-up de atualização** — `ao_atualiz_sim` (1413) | `fechar(jan_atualiz)` cru (1415, sem função irmã) **ANTES** de disparar o download (1418) e `abrir_atualiz_progresso()` (1423) | Se o pop-up estiver morto por fora, o Sim não baixa nada e não mostra progresso. (`ao_atualiz_nao` só perde o fecho.) |
| **Ícones da área de trabalho** | **Não passam pelo DESK**: quem pinta os ícones é `pcmanfm --desktop` (REMOTA:64); os `.desktop` executam o comando direto (ex.: o da IA criado no xinitrc local), sem `escolher/lancar/fechar_*` | Fora do alcance de H1. Se um ícone de desktop falhar na sessão remota, a causa é H2/H4 (ambiente/permissão do comando direto), não este defeito. |
| **Apps da Central** | entram por `itens_visiveis()` (1965-1969) e são lançados pelo ramo da Central do `escolher` (2013-2021): `lancar()` antes de `fechar_menu()` | Lançamento não se perde por H1; mas a Central em si é app de administração (H4) e a lista completa só é alcançável pelo painel Programas — que H1 bloqueia. |

### Por que nasceu na sessão remota
Na sessão local os painéis são docados (strut + regras do IceWM, DIAG §1); na remota são janelas comuns do IceWM sobre Xvnc, expostas a fechamento pelo WM — o gatilho externo específico continua **PROVÁVEL** (DIAG §4), o mecanismo é **PROVADO**.

---

## H2 — /tmp/apps, chmod e o vigia silencioso

**Veredito: REFUTADA como causa geral de S1 nesta sessão; CONFIRMADA como fragilidade real que pode matar lançamentos individuais sem rastro. Não explica os cliques evidenciados (eles nem chegaram a `lancar()`, ver H1).**

Ordem real de criação e permissões prováveis:
1. `/tmp` é tmpfs (some a cada boot). Quem cria `/tmp/apps` primeiro depende de quem lança primeiro. Na sessão evidenciada, a sessão local (root) já rodava desde 20:57 e lançou apps às 20:57-20:58 (`2026-12-07.log`: usuarios-terminal, configurações, saúde, terminal) — cada `lancar()` de root faz `mkdir -p /tmp/apps; chmod 1777 /tmp/apps` (DESK:271). Logo, às 21:01, quando a sessão remota abriu, `/tmp/apps` **provavelmente já existia em 1777**, e o `chmod` do usuário comum (ignorado com `2>/dev/null`, separadores `;` — a falha do chmod **não** impede o `nohup` seguinte) era desnecessário.
2. O ponto fraco real não é o diretório: são os **arquivos por app**. O VIGIA faz `mkdir -p /tmp/apps` **sem chmod** (VIGIA:39) e roda o app com `/bin/sh -c "$*" >> "$LOG" 2>&1` (VIGIA:44). Se `/tmp/apps/<slug>.log` já existe de root com 644 (caso dos apps que o root abriu na sessão local: terminal, configurações, saúde, usuarios-terminal), o `>>` do usuário comum falha **antes** de o app executar — o shell do vigia sai com erro sem rodar o comando. RC≠0 leva o vigia à montagem do pacote de crash: `mkdir -p dados/.sistema/crashes/<pacote> || exit 0` (VIGIA:56) — como usuário comum isso também falha (ver H3) e o vigia **sai em silêncio, sem pacote e sem marca** `/tmp/propria-crash`. Resultado: para slugs já tocados por root, o app não abre, não gera crash e não deixa rastro — fenótipo idêntico a S1, em subconjunto.
3. Vetores de criação "errada" do diretório sem 1777, se uma sessão de usuário comum fosse a primeira após o boot: o próprio `lancar()` se corrige (o criador é dono, o chmod passa); mas `captura-tecla.sh` (serviços: `mkdir -p /tmp/apps` sem chmod, contexto de root) e o `desktop_gui.propria` antigo (mkdir sem chmod) criariam 755 de root — cenário possível, não o da evidência.
4. Correção desenhada (proposta, não implementada): no VIGIA, `chmod 1777 /tmp/apps 2>/dev/null` junto ao mkdir (VIGIA:39) **e** log por usuário (`/tmp/apps/<slug>-<usuario>.log`) ou fallback: se o `>>` falhar, rodar o app sem redireção em vez de não rodar. O princípio violado hoje é "o vigia nunca impede o app de rodar" (cabeçalho do VIGIA) — com o `>>` falho, impede.

---

## H3 — logs.py/evento.py como usuário comum: a ausência de rastros

**Veredito: CONFIRMADA como explicação da ausência de rastros (efeito provado na evidência; mecanismo provado no código). NÃO explica o não-abrir — são duas coisas separadas, como a tarefa suspeitava.**

Prova no efeito: no log do dia `2026-12-07.log`, a janela da sessão remota (21:01:24-21:08:13 JST) tem **zero** linhas — nem `sessao|desktop|inicio`, nem nenhum `abrir`/`fechar-*` do usuário `teste` — enquanto a sessão local de root, concorrente no mesmo arquivo, registra normalmente antes (20:57-21:00) e depois (21:08:09-13, o reboot). O desktop remoto não estava morto (o `desktop-remoto.log`, gravado no HOME do usuário, tem os 5 avisos): ele tentou registrar e nada chegou ao log persistente.

Mecanismo, em camadas, todas silenciosas por desenho:
- DESK: `registrar_log`/`registrar_sessao` (330-349) envolvem tudo em `tentar/erro` e ignoram o resultado de `executar_cmd`.
- LOGS: `registrar()` (logs.py:196-262) captura **toda** exceção e retorna sempre 0 ("Falhar ao logar NUNCA derruba quem chama"). Como usuário comum: `os.makedirs(LOGS)` sobre `.sistema` de root é ok se já existe, mas abrir `dados/.sistema/logs/2026-12-07.log` (arquivo do dia criado por root) em append falha com PermissionError → engolido. A trava `.lock` (mkdir em dir de root) idem.
- EVENTO: mesmo desenho (`registrar` faz `makedirs(SIS)` + append em `eventos.log` de root; falhas não sobem — e o VIGIA ainda chama logs.py/evento.py com `>/dev/null 2>&1`, VIGIA:73-74).
- `salvar()` do motor (MOTOR:3046-3059) também falha em silêncio (retorna 0, sem die): escritas do DESK em `dados/.config/ux.conf` e `dados/.sistema/abrir-config.txt` (DESK:2521, 2566, 2595) simplesmente não acontecem na sessão remota, sem abortar o callback — efeito colateral: ajustes de relógio/config feitos pelo usuário remoto não persistem, e o atalho "Mais..." abre as Configurações (se abrir) sem a marca de seção.

Ressalva honesta: os bits exatos de permissão de `dados/.sistema/` não foram capturados na evidência (os metadados listam nomes/mtimes, não donos/modos). O efeito (zero linhas na janela, com a sessão viva) + o desenho do código tornam a falha de escrita a única explicação consistente; a confirmação de bancada é um `ls -l` na partição.

Consequência para S1: mesmo os lançamentos que **funcionassem** na sessão remota não deixariam `desktop|<slug>|abrir` no log do dia — por isso "sem erro visível" não é evidência de "nada foi clicado".

---

## H4 — apps que falhariam por ambiente/permissão mesmo com o lançamento são

**Veredito: CONFIRMADA para um subconjunto nomeado; o ambiente base da sessão remota é melhor do que a hipótese supõe.**

Ambiente: a REMOTA **provê** o essencial — DISPLAY vem do xrdp, `XDG_RUNTIME_DIR=/tmp/runtime-$USUARIO` criado 700 (REMOTA:33-34), `dbus-launch` avaliado (REMOTA:57), HOME redefinido para `dados/usuarios/<nome>` (REMOTA:26-30), `MOZ_DISABLE_CONTENT_SANDBOX=1` para o Firefox (REMOTA:55). Não há ausência genérica de DISPLAY/dbus/XDG a corrigir.

Classificação dos 24 itens de `itens_visiveis()` (DESK:1946), pelo comando do `escolher` (2003-2111):

| Grupo | Apps | Destino como usuário comum |
|---|---|---|
| **Barrados por desenho** (nem aparecem: `app_admin` DESK:1873-1879 + `permitido` 1883-1899 filtram de `itens_visiveis`) | Configurações, Central de apps, Atualizador, Usuários Terminal, Painel do NAS, Instalar o Propria OS | Não é falha: é a política. Mas com H1, mesmo o aviso de negado some quando o clique vem de fora do menu filtrado (ex.: ícone). |
| **Escrita fora da pasta do usuário falha** (admitido no cabeçalho da REMOTA:20-23) | VPN, Compartilhar | Abrem, mas as gravações em `dados/` como root no console falham como usuário comum — função degradada/quebrada na prática. **CONFIRMADO na fonte pela admissão do próprio script.** |
| **Provável degradação** (leem/escrevem em `dados/.sistema/...` de root) | IA Propria (modelos/notas/serviço local), Saúde (logs do dia em `.sistema/logs`), Desligar (app chama o fluxo de energia, que exige root) | IA e Saúde abrem com funções parciais ou erros internos silenciosos; Desligar não consegue desligar. Classificação PROVÁVEL: as fontes dos apps (componente apps) não faziam parte do material desta tarefa, logo o ponto exato de escrita não foi verificado arquivo a arquivo. |
| **Dependem de serviço local** (não de ambiente) | Torrent (firefox → 127.0.0.1:8080), Arquivos do NAS (:8081), Tarefas de Matemática (:8085) | Abrem o Firefox; o conteúdo depende de o serviço estar no ar no servidor. |
| **Devem funcionar** se lançados | Terminal (xterm), Firefox, Arquivos, Fotos e Vídeos, Monitor (xfce4-taskmanager), Gestor de arquivos (pcmanfm), Calculadora, Bloco de Notas, Captura de Tela*, Dispositivos* | Leitura/HOME do usuário. (*Captura e Dispositivos podem ter ações pontuais com privilégio — gravar captura fora do HOME, montar/ejetar — não verificáveis sem as fontes do componente apps.) |
| **Apps da Central** (registro `dados/.config/apps-central.txt`) | comando arbitrário do registro | Indeterminado por natureza; e a leitura do registro em si (`carregar_central_apps`, DESK:1930-1941, dentro de `tentar/erro`) falha em silêncio se o arquivo não for legível — a lista nasce vazia sem aviso. |

Nota: os apps `.propria` são lançados como `./propria-c apps/<app>.propria` com cwd herdado do desktop (`/opt/propria`, pois a REMOTA faz `cd /opt/propria` em :58 e o laço roda dali) — caminho relativo são; nenhum app do registro usa caminho absoluto quebrado.

---

## Correção desenhada (entregue em `propostas/F1/`)

**Enumeração completa do padrão defeituoso** — `grep "fechar("` no DESK encontra 21 chamadas; **todas** estavam no padrão "fechar() antes de zerar, sem tentar/erro", em 15 funções:

- Com flag booleana (flag zerada depois do fechar): `fechar_conf` (281), `fechar_menu` (290), `fechar_janelas` (2260), `fechar_energia` (2347), `fechar_programas` (2408 — a da evidência), `fechar_prompt` (1659).
- Com handle numérico (handle zerado depois do fechar): `fechar_bandeja` (368), `fechar_crash` (449), `fechar_aviso_erro_atualizacao` (1388), `fechar_atualiz_progresso` (1453), `fechar_resultado` (1489), `fechar_datahora` (2547, únicos que já zeravam o handle, mas depois), `ao_fechar_aviso` (1903).
- Sem função irmã (fechar cru no callback): `ao_atualiz_nao` (1408), `ao_atualiz_sim` (1415).

**Forma robusta aplicada** (idêntica nas 15): guardar o handle em local → **zerar flag e handle antes** → `tentar { fechar(local) } erro {}`. Assim, com a janela já destruída por fora: o die é absorvido no ponto, a flag nunca fica presa, o callback chamador continua e a ação seguinte (abrir o painel, lançar, confirmar a energia) executa. Nenhuma outra linha do arquivo muda.

**Arquivos da proposta:**
- `propostas/F1/trechos-corrigidos.propria` — as 15 funções corrigidas, completas.
- `propostas/F1/desktop_sessao.propria` — o DESK 9.4.27 inteiro com a correção aplicada (corte limpo: diff de 93 linhas contra o original, só nestas funções; as 21 chamadas `fechar(` passam a ser `fechar(jan)` dentro de `tentar/erro`).

**Fora desta proposta (registrado, não desenhado):** o endurecimento do VIGIA da H2 (chmod + log por usuário/fallback sem redireção) e a questão de permissões de `dados/.sistema/` da H3 são frentes de serviços/permissões, não do desktop; a correção de fundo alternativa (o motor expor um "fechar se aberta" sem die) fica como opção de motor para rodada própria.

## Classificação final

| Hipótese | Veredito |
|---|---|
| H1 mecanismo (die aborta o callback e prende a flag) | **CONFIRMADA** (prova: MOTOR:1738-1742, 532-537, 2740-2762; DESK:2404-2411, 286-296; evidência: 5 avisos na linha 2408) |
| H1 forma literal ("todo clique passa por fechar antes de lancar") | **REFUTADA** para `escolher`/`ao_clicar_icone`/`ao_item_luna` (lancar precede o fechar: DESK:2018-2019, 2024-2111, 2779-2780); **CONFIRMADA** para abertura de painéis (Programas/Iniciar/Energia/Janelas/DataHora/Bandeja/Confirmação/Prompt), para o negado e para as ações de energia — e é isso que a evidência mostra clicado |
| H2 (/tmp/apps + vigia) | **REFUTADA** como causa geral nesta sessão (dir provavelmente já 1777 pela sessão local de root; chmod falho não bloqueia o nohup); **CONFIRMADA** como fragilidade: log por slug de root (644) faz o `>>` do vigia falhar e o app não roda, com saída silenciosa do vigia (VIGIA:39, 44, 56) |
| H3 (logs/evento silenciosos) | **CONFIRMADA** para a ausência de rastros (zero linhas da sessão remota no log do dia, com a sessão viva; LOGS registrar engole tudo e retorna 0; DESK:330-349); **não** é causa do não-abrir |
| H4 (ambiente/permissão por app) | **CONFIRMADA** no subconjunto: VPN/Compartilhar (admitido em REMOTA:20-23), 6 apps barrados por desenho, IA/Saúde/Desligar prováveis degradados; ambiente base (DISPLAY/XDG/dbus/HOME) **REFUTADO** como problema genérico (REMOTA:26-34, 55-58) |

**Diagnóstico de S1 em uma frase:** na sessão remota, a janela Programas foi destruída por fora uma primeira vez; a partir daí, todo clique em "Todos os programas"/Iniciar morria no `fechar()` da linha 2408 antes de abrir qualquer painel (H1), o usuário nunca alcançou um `lancar()`, e nada disso apareceu no log do dia porque as escritas de log da sessão de usuário comum falham em silêncio por desenho (H3) — sem crash porque o motor 9.17 contém o die no callback.

# F1 — Luna funcional (build133, pacote alvo v29.5)

Frente: o programa do desktop (`opt/propria/apps/desktop_sessao.propria`,
componente desktop **9.4.24 → 9.4.25**). Base: cópia de
`build131/comp-desktop`; `versao.txt` = 9.4.25. Ícones/wallpaper/
`interface-aplicar.sh` NÃO foram tocados por esta frente (são da F2;
as mudanças dela já estão na árvore e o diff total contra a build131
é só: `versao.txt`, `desktop_sessao.propria` (F1),
`interface-aplicar.sh` + `bliss.png` + `icones/luna/lixeira.png` (F2)).

## BASE DAS PROVAS (ordem do dono, 2026-12-06 13:21 JST)

**Nenhuma prova desta frente foi feita em guest ainda.** Quando o
rig voltou (notebook reiniciado), havia claim fresco de outra
frente (`build133/logs/rig-claim-F4.txt`, 04:17 UTC) e o guest que
subiu é o **a132, da build132** (guest limpo dela, em instalação) —
um guest por vez, claim alheio: a F1 não tocou no rig. As provas
abaixo são de **SIMULAÇÃO LOCAL declarada**: o `desktop_sessao`
real (9.4.25) rodando no motor 9.14 recompilado, sob Xvfb em
**1366×768**, com cliques reais por xdotool nas coordenadas reais
do menu — o mesmo código, o mesmo motor, a mesma geometria do
guest. A prova que vale — clique a clique no **guest limpo**
(instalação do zero do ISO 9.1.3, disco novo, corrente OTA em
ordem até a v29.5) — está com o roteiro pronto no fim e roda
quando o claim for da F1. Fotos da simulação em
`build133/aceite/provas/` com prefixo `f1-sim-`.

## 1. O defeito que derrubava a sessão — CAUSA PROVADA no hardware real

**Fonte da causa: o pacote de crash real do dono
`2026-12-06_123137-sessao-grafica`**, enviado por ele às 12:31:43
pelo botão [Enviar log] (máquina dele na v28.5, desktop 9.4.24):

> `linha 1220: ao_todos_luna espera 0 argumentos, recebeu 1`

Linha do tempo do log dele: trocou para o Luna (~12:31:20, sessão
nova) → abriu o menu (12:31:35) → clicou **"Todos os programas"**
→ a sessão gráfica inteira caiu; morreu de novo às 12:31:45 pelo
mesmo código e uma terceira vez às 12:32:27 (código 143).

**Mecanismo (conferido no fonte do motor 9.14):** o despacho de
`area_clique` chama o callback SEMPRE com 1 argumento
(`chamar(w->callback, &arg, 1, ...)` em `gui_despachar`), e o
`chamar()` de função do usuário é fatal em desencontro de
aridade (`if (nargs != f->nparams) die(...)` → `exit(1)` fora de
`tentar`). O `ao_todos_luna` era o ÚNICO handler do arquivo
definido com 0 parâmetros registrado numa `area_clique`.
Resultado: clicar "Todos os programas ▸" no Luna não abria
painel nenhum — matava o processo do desktop e a sessão caía
(renascia em 2 s pelo laço da sessão, sem o painel). É exatamente
o "não funciona" do dono. O aceite da build131 fotografou o menu
Luna aberto mas **nunca clicou** o "Todos os programas" nele —
foi assim que o defeito passou.

**Reprodução local (antes da correção):** na simulação, o clique
em "Todos os programas" matou o processo com
`Erro: linha 3136: ao_todos_luna espera 0 argumentos, recebeu 1`
(a linha difere porque o arquivo da simulação é o da build133;
a função e o erro são os mesmos do pacote do dono).

**Correção (raiz, 1 assinatura):**
`funcao ao_todos_luna()` → `funcao ao_todos_luna(arg)` — o
argumento é o texto guardado na área, ignorado como nos demais
handlers. Nada mais no caminho mudou: o handler chama o mesmo
`ao_programas_menu()` de sempre.

**Prova local (depois):** clique em "Todos os programas" →
painel **Programas abre** com os 23 apps em duas colunas e a
**sessão fica viva** (`f1-sim-todos-programas-abriu.png`);
clicar um item dentro do painel (Configurações) lança o app
(`f1-sim-programas-config.png`).

## 2. Auditoria da CLASSE inteira (não só da instância)

Script `build133/logs/auditar_aridade.py`: para cada primitiva
com callback do motor, confere parâmetros da função registrada ×
argumentos que o despacho entrega — `botao`/`botao_cor`/
`ao_enviar`/`temporizador` → 0; `imagem`/`area_clique`/`lista`
→ 1. Rodado nos TRÊS `.propria` do componente desktop:

| Arquivo | Registros auditados | Desencontros ANTES | DEPOIS |
|---|---|---|---|
| desktop_sessao.propria | 58 | **1 (ao_todos_luna)** | 0 |
| login_sessao.propria | 4 | 0 | 0 |
| desktop_gui.propria (protótipo) | 6 | 0 | 0 |
| **Total** | **68** | **1** | **0** |

Ou seja: varridos todos os handlers de `area_clique`, `botao`,
`botao_cor`, `imagem`, `lista`, `ao_enviar` e `temporizador`
dos dois modos (UX e Luna) — o `ao_todos_luna` era a única
instância da classe no componente inteiro. Nenhuma outra
correção de aridade foi necessária.

## 3. Tabela item a item do menu Luna (simulação local, 1366×768)

Modo de prova: (T) = modo de teste do desktop
(`PROPRIA_DESKTOP_TESTE`: o `lancar` grava o nome canônico do app
no marcador — prova o despacho item→app); (R) = modo real, com o
app abrindo de verdade pelo `app-vigia.sh`.

| Item do menu Luna | Abre? | O que abre / marcador | Prova |
|---|---|---|---|
| Navegador | ✅ | Firefox | T |
| Bloco de Notas | ✅ | Bloco de Notas | T (+ guest b131-73) |
| Calculadora | ✅ | Calculadora (janela aberta) | T + R |
| Terminal | ✅ | Terminal | T |
| Explorador de Arquivos | ✅ | Arquivos (ícone corrigido, §4) | T |
| Fotos e Vídeos | ✅ | Fotos e Vídeos | T |
| Painel do NAS | ✅ | Painel do NAS | T |
| Central de apps | ✅ | Central de apps | T |
| **Todos os programas ▸** | ❌→✅ | **matava a sessão** → painel Programas abre, sessão viva | R, §1 |
| — dentro: Configurações | ✅ | app Configurações abre | R |
| Meus Documentos | ✅ | pcmanfm em dados/documentos | T |
| Meu Computador | ✅ | Gestor de arquivos | T |
| **Painel de Controle (= Configurações)** | ✅ | Configurações (janela aberta) | T + R |
| VPN | ✅ | VPN | T |
| Compartilhar | ✅ | Compartilhar | T |
| Monitor | ✅ | Monitor | T |
| Saúde | ✅ | Saúde | T |
| Executar... | ✅ | Terminal (ícone removido, §4) | T |
| [Fazer logoff] | ✅ | fluxo `ao_sair`: janela "Encerrando" + fim de sessão agendado (no hardware real → tela de login, provado na build131 b131-76) | R |
| [Desligar o computador] | ✅ | painel "Energia e sessão" (Desligar/Reiniciar/Suspender/Sair) | R, `f1-sim-energia-luna.png` |

**Sobre o "Configurações não funciona" do dono:** nenhum
defeito foi achado no caminho do item — o despacho
`ao_item_luna → escolher("Configurações") → lancar` é o mesmo
que abriu o app no guest da build131 (b131-77) e abriu na
simulação em modo real, pelos DOIS caminhos (menu Luna e painel
Programas). A explicação consistente com a linha do tempo do
log dele: a sessão estava no ciclo de morte/renascimento do
defeito do §1 (três óbitos em ~1 min a partir do clique no
"Todos os programas") — clique em qualquer item nessa janela
caía numa sessão morta ou recém-renascida. A prova no guest
limpo (§6) inclui o clique no Painel de Controle para fechar
a questão em hardware (emulado) de verdade.

## 4. Desvios de uso repassados pela F2 (território desta frente)

Do `frentes/F2-relato.md` (os 24 arquivos de ícone Luna são
byte-idênticos aos do pacote do dono; os desvios eram de
apontamento no `.propria`):

1. **Explorador de Arquivos com ícone errado** — usava
   `arquivos.png` (pasta); no preview é o `gestor.png`.
   **Corrigido:** no laço da coluna esquerda de
   `abrir_menu_luna`, o par do "Arquivos" desenha o ícone do
   "Gestor de arquivos" (com guarda `tem_chave`); a AÇÃO
   continua a do app Arquivos. Visível em
   `f1-sim-menu-luna-corrigido.png` (ícone do Explorador =
   ícone do Meu Computador, como no preview).
2. **Executar... com ícone** — no preview NÃO tem ícone.
   **Corrigido:** `item_menu_luna` aceita ícone `""` (não
   desenha a imagem; o rótulo fica no mesmo x dos demais) e o
   laço da coluna direita passa `""` para o "Executar...".
   Visível na mesma foto.
3. **Bandeja: `bateria.png` do UX no slot da bateria** —
   **Corrigido:** o slot usa `icones/luna/tray_modo.png`, do
   pacote (a condição de existir bateria não mudou; o ramo UX
   continua com `bateria.png`, intocado).
4. **Quadrados escuros atrás dos ícones da bandeja** —
   investigado até a raiz, e a raiz **NÃO é o `.propria`**:
   é o motor 9.14. O `gui_png_decod` mistura o alfa de cada PNG
   contra o RGB do **fundo do tema** (`gui_fundo`, de
   `tema("#3a6ea5", ...)` no Luna) ao CARREGAR a imagem — pixel
   transparente de ícone vira `#3a6ea5` sólido, e esse quadrado
   aparece sobre o gradiente da barra (que vai de `#3f8cf3` a
   `#245edb`, nenhum dos dois é `#3a6ea5`). Não há correção no
   desktop sem regressão: trocar o fundo do tema do Luna só
   mudaria a cor do quadrado na bandeja e criaria quadrados
   azuis nos ícones do menu (fundo branco/azul-claro) e dos
   pop-ups, que usam o mesmo processo e o mesmo fundo de tema.
   **Correção de verdade é no motor** (misturar contra o fundo
   real sob o widget, ou compor com alfa de verdade via
   XRender) — fica registrada para a frente do motor (F4),
   com o mecanismo e as linhas (`gui_png_decod` /
   `gui_fundo_r/g/b` em `propria.c`).

## 5. Sem regressão (simulação local)

- **Modo Propria UX intacto:** o diff do `.propria` só toca
  código do ramo Luna (`item_menu_luna`, `abrir_menu_luna`,
  `ao_todos_luna`, lista da bandeja do Luna). Menu UX abre
  idêntico (`f1-sim-menu-ux.png`), Configurações lança pelo
  menu UX, e o botão [Programas] do UX abre o mesmo painel
  (`f1-sim-ux-programas.png`).
- **Energia/logoff:** fluxos da build131 intocados (nenhuma
  linha deles no diff); painel de energia e [Fazer logoff]
  exercitados no Luna (§3).
- Parse/execução: o arquivo corrigido sobe e roda inteiro na
  simulação (menu, painel, apps, energia, logoff).

## 6. Prova de guest — PENDENTE (roteiro pronto)

Quando o guest limpo existir para a build133 e o claim for da
F1 (`build133/logs/rig-claim-F1.txt` antes de usar; um guest
por vez; nunca matar QEMU à força):

1. Guest limpo: instalação do zero (ISO 9.1.3, disco novo) →
   corrente OTA em ordem até a v29.5 em teste (ou ancorar no
   guest limpo que a build132 deixar na v29, se a coordenação
   pedir — declarar a base no relatório de aceite).
2. Resolução **1366×768**, entrar no modo Luna.
3. Clicar item a item (a tabela do §3), com foto de cada app
   aberto; **o clique em "Todos os programas" com a sessão
   viva depois dele** é a foto-chave (o verificador vai repetir
   esse clique de forma independente).
4. Conferir `/tmp/apps/*.log` e `dados/.sistema/crashes/` —
   nenhum pacote novo da sessão gráfica.
5. Rodapé: [Desligar o computador] → painel de energia;
   [Fazer logoff] → tela de login.
6. Voltar ao Propria UX e fotografar o menu (regressão zero).
7. Fotos em `build133/aceite/provas/` com prefixo `f1-` (as
   `f1-sim-` atuais são da simulação local e ficam como
   registro do diagnóstico, não como aceite).

# F2 — Luna visual fiel (build133, pacote alvo v29.5)

Frente: ícones Luna, wallpaper Bliss e seu modo de exibição,
`etc/propria/interface-aplicar.sh` e as chaves do PCManFM que ele
aplica. O programa do desktop (`.propria`) NÃO foi tocado — é da F1;
os desvios que moram nele estão listados no fim, para a F1.

Referências (lei): `tema-luna-dono/propriaOS-xp-luna/preview/preview_desktop_xp.png`
(1280×800) e `preview_icones_xp.png` — lidas e conferidas com zoom
antes de qualquer correção.

## BASE DAS PROVAS (ordem do dono, 2026-12-06 13:21 JST)

**Nenhuma prova desta frente foi feita em guest ainda.** O notebook
estava fora do Debian durante toda a janela de trabalho (o dono no
Propria OS real; o diário da build132 registra o mesmo), então rig,
SSH e conector Meu PC ficaram fora do ar — sem claim, sem guest.
Tudo abaixo é prova LOCAL (fonte, hash e simulação), declarada como
tal. A prova que vale — wallpaper sem corte e ícones no lugar —
só conta no **guest limpo** (instalação do zero do ISO 9.1.3, disco
novo, corrente OTA em ordem) em **1366×768**, quando o rig voltar e
o claim for desta frente. Roteiro dessa prova no fim do relatório.

## 1. Wallpaper — o corte e a correção

**Diagnóstico.** O `bliss.png` do pacote do dono é um desenho de
1280×800 (proporção 1,60). O painel do dono é 1366×768 (1,78).
O `interface-aplicar.sh` (build129→131) só acertava a chave
`wallpaper=` no `desktop-items-0.conf` — via `pcmanfm --set-wallpaper`,
que **não acerta o modo** — e a guarda `if ! grep wallpaper=` pulava
tudo quando o caminho já estava certo (o estado exato da máquina do
dono). O PCManFM então exibia no modo padrão de preenchimento (crop):
amplia até cobrir a tela e o excedente do desenho some — a queixa
"laterais cortadas" / imagem nunca inteira como no preview.

**Decisão (fit sozinho × re-escala), julgada contra a foto.** No
preview o desenho ocupa o quadro inteiro, de borda a borda, sem
tarjas. Só `wallpaper_mode=fit` com o arquivo 1280×800 num painel
1366×768 mostraria a imagem inteira mas com **tarjas laterais de
~69 px** que NÃO existem no preview. Por isso a correção principal
é a **re-escala do arquivo**: o Bliss foi **redesenhado em 1366×768**
(mesma composição, geometria medida pixel a pixel no original:
gradiente do céu por paradas de cor amostradas, duas nuvens de
elipses sobrepostas, colina clara, faixa inferior e colina escura
recortada em y=711 — diferença média de 0,9/255 contra o original
redimensionado). Em 1366×768 ele é 1:1 com o painel: inteiro, sem
corte e sem tarja, igual ao preview. Como segunda peça, o script
passa a garantir **`wallpaper_mode=fit`** (a imagem nunca é cortada,
em qualquer resolução) e **`desktop_bg=#266cda`** (o azul do topo do
céu; as faixas do fit, onde existirem, não viram tarjas pretas).

**O que mudou no `interface-aplicar.sh`** (só no ramo Luna):
- checagem por chave (caminho + `wallpaper_mode=fit` +
  `desktop_bg=#266cda`); qualquer chave fora do lugar dispara a
  correção — inclusive na máquina do dono, onde o caminho já estava
  certo e o modo errado;
- aplicar = editar o `desktop-items-0.conf` (função `acerta_chave`);
  com o PCManFM vivo, usa o caminho já provado na build129/131
  (mata com `-9` — com TERM ele regravaria a config —, edita e
  relança `pcmanfm --desktop`); sem instância viva, edita direto;
- lógica provada em bancada local (harness com o código real):
  estado "caminho certo + modo crop" → corrigido; segunda execução
  → nada a fazer (idempotente); arquivo sem as chaves → insere após
  o `[*]`. `sh -n` limpo.
- hashes: bliss.png novo `9ecee1f0…` (1366×768);
  interface-aplicar.sh `d886f4d7…`.

**Provas locais:** `aceite/provas/f2-bliss-lado-a-lado.png` —
SIMULAÇÃO local (declarada): à esquerda o preview do dono; à
direita o Bliss novo em 1366×768 com os três ícones e a faixa da
barra, mostrando a composição inteira. **Não é foto de guest.**

## 2. Ícones — tabela item a item contra as duas fotos

Método: hash SHA-256 de cada arquivo de `icones/luna/` da build133
contra o arquivo de mesmo nome no pacote do dono
(`tema-luna-dono/.../build106/comp-desktop/opt/propria/icones/`) +
conferência visual na grade `aceite/provas/f2-icones-grade.png`
(prova LOCAL de fonte, não de guest).

### Arquivos (folha de ícones `preview_icones_xp.png`)

| Ícone da foto | Arquivo | No sistema (build133) | Bate? |
|---|---|---|---|
| Iniciar (verde, bandeira) | iniciar_xp.png | idêntico (hash) | ✅ |
| Usuário do cabeçalho | usuario_xp.png | idêntico (hash) | ✅ |
| Terminal | terminal.png | idêntico (hash) | ✅ |
| Navegador | firefox.png | idêntico (hash) | ✅ |
| Arquivos/pasta | arquivos.png | idêntico (hash) | ✅ |
| Fotos e Vídeos | fotos.png | idêntico (hash) | ✅ |
| VPN (escudo) | vpn.png | idêntico (hash) | ✅ |
| Compartilhar | compartilhar.png | idêntico (hash) | ✅ |
| Torrent | torrent.png | idêntico (hash) | ✅ |
| Painel do NAS | painel.png | idêntico (hash) | ✅ |
| Monitor | monitor.png | idêntico (hash) | ✅ |
| Explorador/gestor | gestor.png | idêntico (hash) | ✅ |
| Painel de Controle | config.png | idêntico (hash) | ✅ |
| Central de apps | central.png | idêntico (hash) | ✅ |
| Instalar o Propria OS | instalador.png | idêntico (hash) | ✅ |
| Saúde (cruz vermelha) | saude.png | idêntico (hash) | ✅ |
| Bloco de Notas | notepad.png | idêntico (hash) | ✅ |
| Calculadora | calc.png | idêntico (hash) | ✅ |
| Bandeja: Wi-Fi | tray_wifi.png | idêntico (hash) | ✅ |
| Bandeja: som | tray_som.png | idêntico (hash) | ✅ |
| Bandeja: USB | tray_usb.png | idêntico (hash) | ✅ |
| Bandeja: brilho | tray_brilho.png | idêntico (hash) | ✅ |
| Bandeja: modo/bateria | tray_modo.png | idêntico (hash) | ✅ (arquivo; uso ver abaixo) |
| Bandeja: VPN | tray_vpn.png | idêntico (hash) | ✅ |

Ou seja: **nenhum arquivo de ícone do conjunto Luna foi trocado
pelo porte** — os 24 arquivos são byte-idênticos aos do pacote do
dono (o único extra da pasta é o `desligar.png`, que já vinha da
build131 e não aparece nas fotos). Os desvios estão no **uso**:

### Uso (área de trabalho, menu, bandeja — contra `preview_desktop_xp.png`)

| Item da foto | Como está (build131, foto b131-61/72 do guest) | Bate? | Correção |
|---|---|---|---|
| Desktop: Meu Computador = gestor.png | gestor.png | ✅ | — |
| Desktop: Meus Documentos = arquivos.png | arquivos.png | ✅ | — |
| Desktop: **Lixeira = cruz vermelha (saude.png) na foto** | `Icon=user-trash` (balde escuro do tema do sistema, fora do conjunto) | ❌ | **Corrigido nesta frente:** criado `icones/luna/lixeira.png` (balde claro estilo XP, papel amassado; hash `1f6cb7f2…`) e o script aponta a Lixeira para ele. **Ressalva honesta:** a cruz vermelha da foto é quase certamente um placeholder do desenho do dono (é o mesmo ícone da Saúde no menu da mesma foto, e o pacote não traz nenhum ícone de lixeira); desenhei uma lixeira de verdade no estilo do conjunto em vez de repetir a cruz. Se o dono quiser a cruz literal, é uma linha no script. |
| Desktop: **ordem** Meu Computador → Meus Documentos → Lixeira | PCManFM ordena por nome: Lixeira, Meu Computador, Meus Documentos (visto em b131-61) | ❌ | Sem correção nesta frente: quem ordena é o PCManFM (alfabético), não há chave de ordem personalizada conhecida no `desktop-items-0.conf`; limitação já registrada na build131. Fica para decisão do dono/F1. |
| Desktop: rótulo "Meus Documentos" inteiro | guest mostra "Meus Document…" quebrado em duas linhas (largura da célula do PCManFM) | ⚠️ | Comportamento do PCManFM; sem chave conhecida nesta frente. Registrado. |
| Menu esq.: Navegador, Bloco de Notas, Calculadora, Terminal, Fotos e Vídeos, Painel do NAS, Central de apps | mesmos ícones luna (foto b131-72) | ✅ | — |
| Menu esq.: **Explorador de Arquivos = gestor.png na foto** | usa **arquivos.png** (pasta) — o par `["Arquivos","Explorador de Arquivos"]` no `desktop_sessao.propria` busca o ícone do app Arquivos | ❌ | **Território da F1** (`.propria`, linhas ~2747/2796): o rótulo "Explorador de Arquivos" deve desenhar o ícone do app "Gestor de arquivos" (gestor.png), mantendo a ação atual. |
| Menu dir.: Meus Documentos, Meu Computador, Painel de Controle, VPN, Compartilhar, Monitor, Saúde | mesmos ícones luna (b131-72) | ✅ | — |
| Menu dir.: Instalar o Propria OS = instalador.png | só aparece em sistema não instalado (regra da build131) | ✅ | — (no guest limpo de instalação, conferir; na mídia live ele existe) |
| Menu dir.: **Executar... sem ícone na foto** | desenha terminal.png (o par `["Terminal","Executar..."]` passa por `item_menu_luna`, que sempre desenha imagem) | ❌ | **Território da F1:** Executar... precisa de item sem ícone, como no preview. |
| Barra: botão Iniciar | iniciar_xp.png | ✅ | — |
| Barra: cabeçalho do menu | usuario_xp.png | ✅ | — |
| Bandeja: fileira wifi, som, USB, brilho, **modo**, VPN — direto sobre o gradiente azul | no guest b131-61: só wifi/som/USB/VPN, sobre **quadradinhos escuros**; o código (linhas ~3035-3045) usa `icones/bateria.png` (ícone do UX) no lugar de `luna/tray_modo.png`, e brilho/bateria só entram quando o hardware é detectado (no guest, nenhum dos dois) | ❌ | **Território da F1:** trocar o slot da bateria pelo `luna/tray_modo.png` do pacote (o arquivo está lá, idêntico) e rever o fundo escuro dos slots da bandeja (os PNGs têm fundo transparente — o quadrado nasce no desenho da barra). No hardware do dono (bateria + backlight existem) a fileira completa é wifi/som/USB/brilho/modo/VPN. |

## 3. Modo Propria UX

Intocado: `diff -rq` build131 × build133 em `comp-desktop` mostra
**somente** `versao.txt` (F1, 9.4.25), `interface-aplicar.sh` e
`recursos/wallpapers/bliss.png` (esta frente, ambos só agem no ramo
Luna) e o arquivo novo `icones/luna/lixeira.png`. Ícones do UX,
temas e `.propria` byte-idênticos.

## 4. Prova de guest — PENDENTE (roteiro pronto)

**Atualização 13:22 JST:** o notebook reiniciou e o rig VOLTOU
(uptime de segundos, Debian, `rig status` = nenhuma VM rodando).
Há um claim fresco de outra frente — `build133/logs/rig-claim-F4.txt`
(04:17 UTC, <40 min) — e a build132 vai instalar o guest limpo
dela primeiro (ordem do dono registrada no diário da 132). Pela
regra de um guest por vez e claim fresco alheio, a F2 NÃO subiu VM:
a prova abaixo espera a vez (guest limpo da 132 na v29 como base,
ou guest limpo próprio da 133, conforme a coordenação).

Quando houver guest limpo disponível e o claim for da F2:
1. Claim em `build133/logs/rig-claim-F2.txt` (data/hora) antes de
   usar; um guest por vez; nunca matar QEMU à força.
2. Guest limpo: instalação do zero (ISO 9.1.3, disco novo) →
   corrente OTA em ordem até a v29.5 em teste (ou ancorar no guest
   limpo que a build132 deixar na v29, se a coordenação pedir).
3. Resolução **1366×768**; entrar no modo Luna; rodar o
   `interface-aplicar.sh` (vem com a sessão) e conferir no guest:
   `~/.config/pcmanfm/default/desktop-items-0.conf` com
   `wallpaper=.../bliss.png`, `wallpaper_mode=fit`,
   `desktop_bg=#266cda` — e o **modo que o PCManFM grava hoje**
   (descoberta do item 1 da tarefa: ler o arquivo ANTES da correção,
   no guest limpo recém-instalado, para registrar o padrão real).
4. Fotos em `build133/aceite/provas/` com prefixo `f2-`:
   desktop Luna inteiro (wallpaper completo, 3 ícones com a
   lixeira nova), menu aberto, bandeja — e montar o lado a lado
   com o preview do dono na mesma proporção.
5. Voltar ao Propria UX e fotografar (regressão zero).

Geradores das peças novas (reprodutibilidade):
`build133/logs/gerar_bliss.py` e `build133/logs/gerar_lixeira.py`.

# Propria OS — Etapa 5: Propria UX (build94)

Data: 2026-11-29. Base: OS 9.1 (Etapa 4) + OTA cumulativo.
Trabalho em `~/workspace/propria-os/build94/`; linguagem em
`~/workspace/linguagem-propria/` (motor 9.4).

## Trabalho prévio — merges (nenhuma linha regride)

- **shell 9.1.1** = conteúdo do shell OTA 9.0.2 (ajuda nova, textos
  FTPS/HTTPS, **zero `sistema(`**) + `aplicar-senha.sh` **parametrizado**
  da imagem 9.1 (`PROPRIA_BASE_DADOS`, usado pelo instalador) + branding
  Propria UX no `versao`. Verificado no host e no guest
  (`grep -c 'sistema('` = 0; `PROPRIA_BASE_DADOS` presente).
  `linguagem-propria/sistema/propria_os.propria` sincronizado com esta
  versão.
- **desktop 9.2 (base UX)** = desktop OTA 9.1 (menu com apps +
  indicador `Disp: N`) + item **"Instalar o Propria OS"** da imagem
  9.0.1 + todas as novidades do UX abaixo.

## Motor 9.4 (`motor-c/propria.c`; backup `propria-9.3.c.bak`)

Novas primitivas (GUI.md atualizado para v9.4):

- `tela()` → dicionário `{largura, altura}` do root window (Xlib).
- `tema(fundo, botao, texto)` — cores hex "#rrggbb" para os elementos
  criados depois (borda acompanha o texto; cor Xft acompanha).
- `painel(janela)` — marca a janela como barra: WM_CLASS própria
  `propria-barra`/`PropriaBarra`. **Correção importante:** a primeira
  versão também gravava `_NET_WM_WINDOW_TYPE_DOCK`; medido no QEMU, o
  IceWM move janelas com esse tipo para a borda **superior** — foi
  removido. A camada Dock vem só do winoptions do IceWM.
- `posicao()` agora grava `XSizeHints` com **USPosition|PSize** — sem
  isso o IceWM ignorava a posição pedida e empilhava as janelas no
  canto superior esquerdo. Com isso, apps abrem centrados e a barra
  fica no rodapé **mesmo com app aberto** (o bug conhecido da Etapa 3).
- `sha256(texto)` — OpenSSL, hex minúsculo de 64 chars. Espelho no
  motor Python (hashlib) e delegação no motor.propria.
- **Texto Xft**: `XftDrawStringUtf8` com "DejaVu Sans:size=11"
  (fontconfig) e **fallback por glifo** para "Noto Sans CJK JP"
  (desenho por trechos). Some o hack UTF-8→Latin-1: acentos e japonês
  renderizam com antialiasing. Se o Xft não abrir, volta à fonte core.
- `--versao` → `Propria 9.4 (motor nativo em C)`. `compilar.sh` linka
  `-lXft -lXrender -lfontconfig`. O componente motor inclui
  `usr/lib/libXft.so.2.3.8` e `libXrender.so.1.3.0` (+ symlinks) por
  garantia — no guest elas já existiam via Firefox, mas o componente
  não depende disso.

## Suítes da linguagem (host)

- `./testar` **12/12** nas 6 configurações (default, c, arvore, vm,
  propria, propria-c). Caso novo: `exemplos/sha256.propria` com os
  vetores FIPS ("" e "abc").
- GUI: `testar-gui.sh`, `gui2`, `gui3`, `gui4` e o novo
  **`testar-gui5.sh`** (tela/tema/painel/sha256/japonês) — todos PASSOU
  em modo normal **e** ASan/UBSan, em 1280×800 e 1920×1080 (Xvfb).
- Screenshots lidos: `testes/gui-v9/tela5-1920x1080.png` (japonês
  renderizado, tema aplicado, barra no rodapé) e zooms de texto Xft em
  `build94/zoom-texto-*.png`.

## Sessão Propria UX (componente desktop 9.2)

- Lê `dados/.config/ux.conf` e chama `tema()` antes de criar a barra.
- Geometria 100% de `tela()`: barra com a largura real em
  y=altura−40 (`painel()`), relógio/indicador ancorados à direita
  (largura estimada conforme data/segundos ligados), menu 470×320
  encostado na barra, apps centrados.
- Menu Iniciar: cabeçalho **"Propria UX"**, grade de **13 ícones PNG
  clicáveis** (`opt/propria/icones/*.png`, gerados com PIL na paleta,
  fundo opaco) + rótulos: Terminal, Firefox, Arquivos, Fotos e Vídeos,
  VPN, Compartilhar, Torrent, Painel do NAS, Monitor, Gestor de
  arquivos, Configurações, Central de apps, Instalar o Propria OS.
  (Só o ícone é clicável; o rótulo é texto.)
- IceWM: tema próprio `etc/icewm/themes/PropriaUX/default.theme`
  (paleta nas molduras/títulos/botões/menus) via `Theme=` nas
  preferences; winoptions: `PropriaBarra` = Dock sem moldura em todos
  os workspaces; `PropriaGUI` = sem título/borda e **fora** da camada
  Dock (apps com comportamento normal).
- **Fundo do desktop**: o xinitrc aplica o `fundo_desktop` do
  ux.conf de dois jeitos — `sed -i` direto no modelo do sistema
  `/etc/xdg/pcmanfm/default/pcmanfm.conf` (o caminho que o PCManFM
  realmente lê; a sessão roda com `HOME=/`, então a config de
  usuário sozinha não bastava — defeito achado e corrigido no aceite,
  desktop **9.2.1**) e geração da config de usuário com guarda de
  HOME. Vale no próximo início do X.

## Apps novos (componente apps 9.2)

- `configuracoes.propria` — presets Oceano/Grafite/Verde/Vinho/Claro,
  alternar segundos e data do relógio; salva em
  `dados/.config/ux.conf` e encerra a sessão (o loop do xinitrc a
  relança já configurada). Persistente após reboot (provado).
- `central.propria` — **Central de apps**: catálogo curado de 15
  pacotes Alpine 3.21 com descrição em pt, origem ([repo local] =
  /media/sda/apks: wget, bridge, vlan, usb-modeswitch, scanelf;
  [repo remoto] os demais) e estado via `apk info -e`. Instalar/
  remover com botão **Confirmar** antes; resultado na tela; janela
  remontada após cada operação.
- `cadeia.propria` — livro-razão didático da loja: elos com hash do
  anterior via `sha256()`, salvar/carregar em
  `dados/cadeia-loja.json`, `verificar()` re-percorre a corrente.
  Provado no host (motores C e Python): íntegra → adulteração de um
  elo → "QUEBRADA no elo 1". Também rodou íntegro dentro do guest.
  Citado em `ESPECIFICACAO.md` e `guia-simples.md`.

## Repositório build94/repo (cumulativo, assinado)

| componente | versão | tar.gz | sha256 |
|---|---|---|---|
| motor | 9.4 | 123557 B | 37ee03a8… |
| desktop | 9.2.1 | 11151 B | 568d4ea1… |
| apps | 9.2 | 9860 B | 3962e662… |
| shell | 9.1.1 | 7576 B | 1558104a… |
| servicos | 9.0.1 | 93072 B | b69d1f19… |

Manifesto (`manifesto.json`, 834 B) assinado com a chave do projeto
(Ed25519, `openssl pkeyutl -sign -rawin`) e verificado com a pública
antes do aceite e após a republicação do desktop 9.2.1.

## Aceite QEMU (imagem 9.1 combinada-teste pristine → OTA → uso)

Drivers: `testar_ota94.py` (OTA+regressões), `testar_fix94.py`,
`testar_fix2_94.py`, `testar_fix3_94.py`, `testar_fix4_94.py`
(persistência), `testar_fix5/6_94.py` (diagnóstico do fundo),
`testar_fix7_94.py` (OTA do desktop 9.2.1 + prova do fundo)
(cliques XTest via `clicar.py`; janelas localizadas por título via
`localizar.py`). Logs e resultados em `logs/`.

- OTA: os 5 componentes baixados e aplicados (motor 9.2→9.4,
  apps 9.0→9.2, desktop 9.0.1→9.2, servicos 9.0→9.0.1,
  **shell 9.1→9.1.1**), assinatura verificada, `versao` mostra
  "Ambiente: Propria UX" e motor 9.4. Aceite principal: **32/33**
  (a única "falha", login do painel via hostfwd, era timing — o login
  pelo próprio guest devolveu JWT).
- **Barra no rodapé com app aberto**: `fix-fotos-barra.png` — Fotos
  aberto e barra embaixo com relógio à direita.
- **Menu com ícones**: visível aberto nas capturas do guest
  (cabeçalho "Propria UX", grade de ícones) e nas provas de host.
- **Configurações**: cliques reais no guest — tema **Vinho** aplicado
  (pixel da barra (58,29,38)), relógio **sem segundos**, ux.conf
  gravado; persistência após reboot verificada no boot seguinte
  (barra vinho em (0,760,1280,40), relógio sem segundos).
- **Fundo do desktop**: após o OTA do desktop **9.2.1** (correção do
  xinitrc), boot com ux.conf vinho → área de trabalho inteira vinho
  (pixel (58,29,38); `desktop_bg=#3a1d26` no modelo) —
  `fix7-fundo-vinho.png`, driver fix7 **8/8**.
- **Central de apps**: catálogo com estados em screenshot; o pacote
  **bridge** (repo local) foi **instalado pela própria Central** com
  cliques (seleção → Instalar → Confirmar → "OK: bridge instalado." e
  `[instalado]` na lista; `apk info` confirma no sistema).
- Regressões: shell (versao/ajuda/discos), serviços de pé, painel sem
  .config, cadeia íntegra no guest.

## Resoluções — onde cada uma foi provada

- **QEMU: 1280×800** (o guest não tem `xrandr`; a imagem não permite
  forçar 1920×1080 no QEMU deste ambiente).
- **Xvfb com a sessão real: 1280×800 e 1920×1080** — barra de largura
  total no rodapé e relógio na direita nas duas
  (`host-sessao-1920-menu.png`, `host-sessao-1280-*.png`).

## Limitações honestas

- No menu, só o **ícone** é clicável (o rótulo ao lado não).
- O relógio ancora à direita por **estimativa** de largura do texto
  (varia com fonte/conteúdo; medido correto nos testes).
- O tema "Claro" muda a sessão, mas as molduras do IceWM seguem o
  tema fixo PropriaUX (paleta oceano).
- O fundo do desktop (pcmanfm) só muda no próximo início do X; a
  barra/menu mudam na hora (sessão relança ao salvar).
- A posição das janelas depende do USPosition respeitado pelo IceWM
  (provado neste IceWM 2.x da imagem).

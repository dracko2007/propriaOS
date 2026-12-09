# RUNBOOK-139 — aceite da build139-luna-shell no rig (para executar com acesso de escrita ao notebook)

Data de preparo: 2026-12-09 ~09:10 JST. Motivo: nesta sessão proativa os POSTs
ao agente muse-pc são bloqueados pelo runtime (`RemoteDisconnected`;
`backgroundEgressRestrictions: read_only_preparation`). GETs funcionam
(`status`, `rig`, `ler`, `listar`). NADA do aceite foi executado — nem
baseline, nem depois. Este roteiro deixa a execução pronta para o agente
principal (ou outra sessão com escrita liberada).

## Pré-condição (verificada 2026-12-09 ~09:00)
- Notebook no Debian, `pc.py status` responde (master, sda2 em /, uptime ~8,4 h).
- `pc.py rig` → "nenhuma VM rodando" (rig livre).
- Guest `a132.qcow2` existe em `~/propria-aceite/discos/` (17.037.721.600 B,
  modificado 2026-12-08 00:02). Estado: conteúdo v31 + resíduo de bancada da
  build138 (usuário `remoto` criado, dirs 700 → 711, `/etc/ld-musl-x86_64.path`
  + `dados/usrlib-copia`; staging 138 restaurada dos `.bak-138`).
  Ver `build138-remoto/rig-depois/RELATORIO.md`, seção "Estado final do guest".
- Pacote v32 conferido localmente: `github-ota/v32/` — desktop 9.4.29
  sha `0b93b4ce…`, servicos 9.4.33 sha `aa342e2d…`, manifesto sha `e2ad06fa…`
  (todos batem com o NOTAS-139). NÃO publicar, NÃO subir fontes.

## Ferramentas no host (tudo em ~/propria-aceite/scripts/)
- `vm.sh start a132` (2048 MB, boot do disco; sem ISO) / `stop` / `status`.
  UMA VM por vez. NUNCA matar o QEMU à força (usa `vm.sh stop`, QMP quit).
- `qmp.py a132 shot <png>` / `click <x> <y>` (resolução 1280x800) /
  `key <qcode>` / `status` / `powerdown`.
- `drv132.py a132 <shot|click|dclick|drag|type|key|sleep>` — driver com
  arrasto e digitação (RES padrão 1366x768; para 1280x800 exportar
  `RES=1280x800`).
- `ser132.py [seg] [cmd]` — console serial do guest (socket run/a132-ser.sock).
- `gssh2.py <porta> <user> <senha> <cmd>` — SSH ao guest via hostfwd.
  Atenção: o SSH do guest entrega shell ENJAULADA (sem /var/log nem HOME)
  — serve para checagens leves, NÃO para coleta (build138 rig-antes).
- Coleta real: terminal local no guest (xterm, como root, digitado via QMP)
  + montagem OFFLINE read-only do qcow2 no host (`qemu-nbd`) com a VM
  desligada (método da build138 rig-antes/depois).
- Credenciais de fixture do guest: as registradas no RELATORIO da build138
  (rig-antes, seção "Ambiente e método"). Não reimpressas aqui.

## Rede do guest (método da build138 rig-antes)
- `vm.sh` usa rede user SEM hostfwd. Depois do boot, adicionar em tempo de
  execução via socket de monitor (`run/a132-mon.sock`, HMP):
  `hostfwd_add net0 tcp::3389-:3389` (RDP) e `hostfwd_add net0 tcp::2222-:22`
  (SSH). Os forwards morrem com a VM. Não tocar em nenhum arquivo do rig.
- Sessão remota: `xfreerdp3` sob `Xvfb :99` (1280x800), dirigido por
  `xdotool`, foto com `scrot`. Pacotes de ferramenta no host (build138):
  `freerdp3-x11`, `scrot`, `sshpass`; já existiam `xvfb-run`, `xdotool`,
  ImageMagick. Verificar se ainda estão instalados antes de começar.
- Ponto em aberto: o caminho usado nas builds 132/138 para trazer os PNGs
  do host para `~/workspace/propria-os/.../rig/` NÃO está documentado nos
  arquivos lidos — resolver no ato (ex.: base64 em pedaços via exec, ou
  transferência Tailscale) e registrar o método no NOTAS-139.

## 0. Preparação (VM desligada, via montagem offline qemu-nbd)
- Montar o qcow2 read-write com cuidado (só para estes dois ajustes; a
  instalação da staging usa o mesmo caminho — ver seção 2):
  - `ux.conf` em `/opt/propria/dados/.config/ux.conf`: `interface=luna`.
  - Conferir e anotar o estado baseline dos arquivos NO GUEST (não no host):
    `ls -la /etc/icewm`, `cat /etc/icewm/preferences` (ShowTaskBar, Theme),
    `cat /etc/icewm/winoptions` (PropriaBarra), `ls -la /root/.icewm ~/.icewm`
    (H2 do NOTAS-139), `ls -la /opt/propria/dados/.config/ux.conf`.
- Desmontar e desconectar o nbd antes de ligar a VM.

## 1. BASELINE (v31, sem staging) — sessão LOCAL Luna
1. `pc.py rig iniciar a132`; aguardar o greeter; `qmp.py a132 shot` de
   confirmação. Login local pelo greeter (usuário da instalação).
2. Foto da área de trabalho em `rig/baseline/01-desktop-luna.png` — as duas
   barras aparecem? O relógio do IceWM mostra segundos?
3. No xterm local (root): `xwininfo -root -tree` (a "Barra Propria" tem
   pai-frame do IceWM?); `xprop` nela (WM_CLASS, _NET_WM_STRUT_PARTIAL,
   _NET_FRAME_EXTENTS); `_NET_WORKAREA` (via `xprop -root`).
4. Clique Iniciar (foto do menu) → Desligar o computador (foto do painel
   Energia) → Desligar → Confirmar. Observar: desliga? Se não, ler
   `dados/.sistema/energia.log` e o log do dia e anotar ONDE a cadeia para —
   ESTA é a atribuição final da Frente B.
5. Bandeja: clique no ícone de SOM (painel abre? slider responde? log
   bandeja-som) e no de BRILHO (idem). Declarar o que o guest NÃO tem de
   hardware real (backlight/som) — sem fingir prova.
6. Sessão REMOTA (xrdp, usuário `remoto`, Luna): foto (esperado na v31:
   barra do IceWM visível + Barra Propria emoldurada); `sudo -u remoto cat
   /etc/icewm/preferences` deve FALHAR na v31 (prova do buraco dos modos
   640/2750).

## 2. DEPOIS — instalar a staging no guest (VM DESLIGADA, montagem offline)
Arquivos em `build139-luna-shell/comp-desktop/` e `comp-servicos/`.
Instalar nos DOIS lugares (caminho vivo + `dados/.sistema/componentes/<comp>/`),
preservando o modo de cada destino salvo, com `.bak-139` de cada original
(padrão da build138, coleta `24-instala.txt`):
- `comp-desktop/etc/propria/xinitrc` → `/etc/propria/xinitrc` (750) e
  `componentes/desktop/etc/propria/xinitrc`.
- `comp-desktop/etc/propria/interface-aplicar.sh` → `/etc/propria/` (755) e
  `componentes/desktop/etc/propria/`.
- `comp-desktop/etc/propria/icewm-casca.sh` (NOVO) → `/etc/propria/` (644) e
  `componentes/desktop/etc/propria/`.
- `comp-desktop/etc/propria/barra_strut.py` → `/etc/propria/` (644) e
  `componentes/desktop/etc/propria/`.
- `comp-desktop/etc/icewm/preferences` e `winoptions` → `/etc/icewm/` (644)
  e `componentes/desktop/etc/icewm/`.
- `comp-desktop/opt/propria/apps/desktop_sessao.propria` → `/opt/propria/apps/`
  e `componentes/desktop/opt/propria/apps/` (modos atuais de cada destino;
  conferir no ato — na build138 eram 644 vivo / 640 componente).
- `comp-desktop/etc/propria/popup_vigia.py` → `/etc/propria/` e
  `componentes/desktop/etc/propria/` (modos atuais; na build138 660).
- `comp-desktop/etc/propria/sessao-loop.sh` → `/etc/propria/` e componente
  (conferir se mudou vs. v31.5; modo do destino).
- `comp-servicos/etc/local.d/40-midia.start` → `/etc/local.d/` (750) e
  `componentes/servicos/etc/local.d/`.
- `comp-servicos/opt/propria/sistema/energia.sh` → `/opt/propria/sistema/`
  e `componentes/servicos/opt/propria/sistema/` (modos atuais; na build138
  754 vivo / 750 componente).
- `comp-servicos/opt/propria/sistema/energia-vigia.sh` (NOVO, se existir na
  staging) → idem; `app-vigia.sh` → `/opt/propria/sistema/` e componente
  (conferir se a staging 139 o altera vs. v31.5).
- `comp-servicos/opt/propria/sistema/server/sessao-remota.sh` e `servidor.sh`
  → `/opt/propria/sistema/server/` e `componentes/servicos/.../server/`
  (modos atuais; na build138 755 vivo / 750 componente).
- Conferir sha256 de cada arquivo instalado vs. staging; registrar a tabela
  (coleta `24-instala-139.txt`). Desmontar, desconectar nbd, ligar a VM.
  A guarda do 40-midia roda no boot (normaliza /etc/icewm para o+r/o+x).

## 3. DEPOIS — verificações (mesma ordem do baseline)
- Local Luna: foto — UMA barra só, sem moldura; `/var/log/barra-strut.log`
  com "sem moldura (dock limpo)"; `_NET_WORKAREA` com 40 px a menos; janela
  maximizada NÃO passa por baixo da barra.
- Menu Iniciar abre; slots funcionam (abrir um app, aparece no slot; clique
  minimiza/restaura).
- Bandeja SOM e BRILHO como no baseline (declarar limite de hardware).
- ENERGIA local: Iniciar → Desligar o computador → Desligar → Confirmar →
  o guest DESLIGA até o QEMU sair, com a trilha completa em
  `dados/.sistema/energia.log` (pedido, passos, "tudo pronto"). NUNCA usar
  `vm.sh stop`/quit como substituto da prova — o desligamento tem que vir
  DO MENU; só depois de provado (ou de constatada a falha com a trilha no
  log) usar o fluxo normal de parada.
- Remota Luna: foto — UMA barra só; energia pelo menu remoto também desliga
  (regressão da v31.5 não pode voltar).
- Modo Propria UX: trocar `interface=ux` no ux.conf, reiniciar a sessão,
  foto — INTOCADO (barra UX como sempre, nenhum efeito da imposição Luna).

## 4. Registro e limpeza
- Fotos e coletas em `build139-luna-shell/rig/baseline/` e `rig/depois/`;
  logs brutos em `rig/depois/logs/` (coleta-final via montagem offline).
- Desfechos no NOTAS-139.md (Frente A, Frente B com a causa provada, som,
  brilho, o que o rig não prova).
- Restaurar a staging dos `.bak-139` no fim (padrão da build138) OU deixar
  registrado o estado final exato do guest — decidir no ato e anotar.
- Guest desligado pelo fluxo normal; rig livre ("nenhuma VM rodando").

## Restrições duras (não negociáveis)
- NUNCA matar o QEMU à força. NÃO publicar a v32 nem subir fontes ao GitHub.
- Nada declarado como provado sem o guest.

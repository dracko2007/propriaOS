# NOTAS-TERMINAL.md — Rodada Terminal 9.1.3 (build110-terminal)

Rodada aprovada pelo dono em 2026-12-02 ~18:57 JST: aplicar a
rodada atual (motor 9.6 + correções 107–110) na edição Terminal
e entregar as imagens para o upload junto da ISO 9.1.3. **O
upload NÃO foi feito por esta rodada** (é da Muse). Repo OTA
build100 **congelado** — nada publicado. Árvores build106–110 e
artefatos da 9.1.3 principal **intocados**.

## Entregáveis (em `~/workspace/`)

| Arquivo | Tamanho | sha256 |
|---|---|---|
| `propria-os-terminal-9.1.3.iso` | 411.041.792 B | `4e465c61eb9703ad906054fed4a922a383fa9651320345a931c46212c825f6a0` |
| `propria-os-terminal-9.1.3-completa.img` | 480.247.808 B | `1d222e903718f44ae7d97846bc2290445d98c3522dab7242309ea99e5251d6b7` |

Base: edição Terminal Wi-Fi da build99wifi
(`propria-os-terminal-wifi.iso`, 411.041.792 B, sha256
`3a381f79…`; completa 480.247.808 B, `02db127e…`). Os tamanhos
finais são idênticos aos da edição anterior — só o conteúdo
mudou. A completa de produção é **pristina, nunca bootada**
(a Parte B do aceite bootou uma CÓPIA, apagada ao encerrar).

Método: mesma receita da build99/99wifi — `build_apkovl.py`
(build93, herda uid/gid/modo do tar original; unix_chkpwd
0/42/02755 conferido nos dois apkovls: produção 3.659
entradas, teste 3.664), `xorriso -as mkisofs` sobre a isotree
da Alpine 3.21.9 (`build_iso_term.sh`), imagem combinada pelo
`build_combined_w.py` adaptado (`build_combined_t.py`, GPT +
PROPRIA_DADOS ext4 de 63 MiB a partir de 394 MiB, total
458 MiB).

**Incidente de percurso:** a limpeza de disco aprovada pelo
dono (2026-12-02) apagou o `boot/grub/efi.img` da isotree da
build99 (payload `*.img`). Restaurado da ISO Alpine original
(1.474.560 B) antes da montagem; sem ele o xorriso recusa a
ISO EFI. A ISO final confere em tamanho com a edição anterior.

## O que foi aplicado

### 1. Motor 9.4 → 9.6
- Binário substituído nas duas árvores pelo do componente
  motor 9.6 (`build106/pacotes/motor-9.6.tar.gz`, sha256 do
  tarball conferido: `e7500be12acb17ccebc97f93a4a05226ca6b08a9f540d9dfe405ff4e260f07ff`;
  binário sha256 `154cb649a89b76eabaccd6eb7639ccf52eef3a47f090ba230b395b2def6acd71`).
- As libs do componente (libXft.so.2.3.8, libXrender.so.1.3.0)
  já eram byte-idênticas às da árvore Terminal — nada a trocar.
- **Identidade provada no guest**: `/opt/propria/propria-c
  --versao` → `Propria 9.6 (motor nativo em C)`.
- A semântica nova (fechar janela cancela os temporizadores
  dela; erro de elemento em timer avisa e desarma o timer, sem
  matar o processo) vale diretamente para a tela de login —
  exercitada em todos os fluxos do aceite (app vivo ao fim de
  cada um, inclusive após relançamento forçado por pkill).

### 2. wifi.sh do Terminal — os três defeitos da rodada corrigidos
O `opt/propria/sistema/wifi.sh` do Terminal era código próprio
e tinha os três problemas que as builds 107–109 corrigiram no
`rede.sh` da edição principal:
- **(a) TOCTOU**: gravava `/tmp/wpa_supplicant.conf` e só
  depois `chmod 600` → agora **nasce 0600** (`install -m 600
  /dev/null` antes do conteúdo; o redirecionamento trunca
  mantendo o modo; chmod final mantido como cinto).
- **(b) Formato antigo**: `ssid="…"`/`psk="…"` com escape de
  aspas/barra (a função `esc()`, removida) → agora
  **`ssid=<hex>`** (via `od`) + **`psk=<64 hex>`** pré-computado
  pelo `wpa_passphrase` **lendo a senha do stdin** (nunca argv;
  só a linha `psk=` entra no arquivo — a linha-comentário com a
  senha em claro do wpa_passphrase nunca é gravada). Rede
  aberta: `key_mgmt=NONE`, sem `psk=`. **Validação em BYTES**
  (UTF-8, `wc -c`): vazia = rede aberta; **64 hex = PSK cru
  verbatim** (decisão da build109, sem PBKDF2); fora de 8–63
  bytes = erro explícito (`WIFIERR:senha-invalida`) **antes**
  de tocar em qualquer arquivo ou processo.
- **(c) DHCP de fase única** (`udhcpc -n -q`, sem renovação) →
  **duas fases** espelhando o rede.sh da build109: fase 1
  `timeout 45 udhcpc -n -q -t 6 -T 3 -p <pidfile>`; fase 2
  residente `udhcpc -b -p <pidfile> </dev/null >/dev/null
  2>&1` (a herança de fds importa: quem chama o wifi.sh é a
  tela de login, pelo cano de stdout do motor C).
- **Prova unitária em chroot Alpine (6/6)**: o bloco de geração
  foi extraído do wifi.sh editado e executado — PSK idêntico
  byte a byte ao `hashlib.pbkdf2_hmac('sha1', …)` de referência;
  rede aberta sem psk; senha de 5 bytes recusada SEM criar
  arquivo; 64-hex maiúsculo gravado verbatim em minúsculas;
  40×'á' (80 bytes) recusado por bytes; senha com aspas/barra
  (`a"b\cdefgh`) gera PBKDF2 exato e a conf só contém hex.

### 3. terminal_login.propria — segredos nasce-0600 e tmp garantido
- Novo `preparar_conf()`: `install -m 600 /dev/null` em
  `dados/.config/terminal.conf` **antes** de cada `salvar()`
  (o `salvar()` do motor é `fopen "wb"` — trunca mantendo o
  modo, prova da build108), chamado por `salvar_servidor()` e
  `salvar_wifi()`; chmod 600 final mantido como cinto. Antes:
  o arquivo nascia 0644 com a senha do Wi-Fi dentro.
- O temporário da senha da sessão (`terminal-pass.tmp`) agora
  **nasce 0600** (`install` antes do `salvar()`) e tem
  **remoção garantida**: além da remoção que o `conectar.sh`
  já fazia ao ler, a app executa `rm -f` do tmp logo após o
  `conectar.sh` retornar — cobre os caminhos em que ele nem
  roda.
- Smoke de parse com o motor 9.6 real em chroot: limpo (a
  execução só para no `tela()` por falta de DISPLAY, como
  esperado fora do X).

### 4. console.sh — root.hash nasce 0600
O console de emergência gravava `dados/.config/root.hash` e só
depois rodava chmod (a própria documentação dizia 0600, o
código tinha a janela). Agora `install -m 600` antes do
`printf`. **Provado de ponta a ponta na imagem de produção**
(Parte B abaixo): senha criada pelo fluxo real, login root, e
`stat -c %a …/root.hash` = **600** (screenshot lido).

### 5. Identidade da edição
- Subtítulo da tela de login: "Cliente magro - a sessao roda
  no servidor Propria OS **(edicao 9.1.3)**." — visível em
  todos os screenshots do aceite.
- `LEIA-ME.txt`: título e corpo atualizados (edição 9.1.3,
  motor 9.6, formato hex/PBKDF2, validação 8–63 bytes, DHCP
  residente, nasce-0600). Comentário do `xinitrc`: motor 9.6.

### Varredura de escritores de segredo (árvore inteira)
Inventário completo por grep (`salvar(`, redirects, `>`, nos
caminhos de senha/Wi-Fi): terminal_login.propria (3 salvamentos
— todos nasce-0600 agora), console.sh (root.hash corrigido;
chpasswd por cano, sem arquivo), 05-console.start (lê o hash,
aplica por cano), wifi.sh (conf corrigida; rede-estado.tmp e
wpa.log não carregam segredo), conectar.sh (lê e apaga o tmp;
só escreve /tmp/rdp.log), 00-dados/04-rede/90-desktop/xinitrc
(nenhum segredo). A leitura de conf é por `sed` — sem
source/eval, como na build108.

## O que NÃO se aplica (com evidência)

Varredura da árvore Terminal (3.432 arquivos; `opt/propria`
contém apenas apps/terminal_login.propria, o motor e
sistema/{wifi,conectar,console}.sh):

- **expandir.py, instalar.py, BLKPG/GPT, lacunas B/C da
  auditoria**: não existem na imagem (o Terminal não instala
  nem expande disco; o único `.py` da árvore é um helper de
  menu do IceWM de estoque). 
- **OTA/`atualizar`/componentes.py (M1, M2)**: não existem —
  o Terminal não tem maquinaria OTA (adiado pelo dono,
  "futuramente"); grep `atualizar` em opt/etc = 0.
- **Serviços de NAS (S1, S3, B1, B2)**: qBittorrent, File
  Browser, Samba, vsftpd, Nextcloud, xrdp/sesman, ia.sh,
  aplicar-senha.sh, usuarios.py — **nenhum existe na árvore**;
  o censo no guest mostra **zero portas TCP ouvindo**.
- **rede.sh/rede.conf da edição principal**: o Terminal usa
  wifi.sh + terminal.conf próprios — divergência registrada e
  corrigida no item 2 acima, no mesmo padrão.
- **Desktop/tray/pop-up de atualização**: a edição Terminal
  não tem componente desktop; é um app kiosk fullscreen.
- **Starters 95–99, hooks de backup/eventos/publicar**: não
  existem (sem serviços de NAS para pendurar).

## Aceite (QEMU, uma VM por vez, screenshots LIDOS)

Drivers: `testar_wifi_t.py` e `testar_cabo_t.py` (logs em
`logs/aceite-wifi-t.log` e `logs/aceite-cabo-t.log`); a imagem
de teste difere da de produção só no console de diagnóstico +
xdotool + o servidor DHCP de teste (abaixo).

### Wi-Fi — 36/38 na corrida, 38/38 com as reproduções
Boot sem cabo (`-nic none`), tela de login renderizada com
"(edicao 9.1.3)" e "sem conexao" (screenshot lido); motor 9.6
no guest; zero portas TCP; etapa Configurar Wi-Fi pela GUI:
sem interface → erro honesto; terminal.conf com wifi_ssid/
wifi_senha e **modo 600**; hwsim (2 rádios) + AP WPA2 na wlan1
+ **servidor DHCP de teste em C estático** (`dhcp-teste.c`,
porte fiel do `dhcp-teste.py` das builds 101–110 — só na
imagem de teste): `wifi.sh conectar` → **WIFIOK:192.168.77.10**,
`wpa_state=COMPLETED`, conf gerada com ssid em hex + psk =
PBKDF2 esperado + **modo 600** + sem a senha em claro, DHCP
OFFER+ACK registrados, **udhcpc residente (fase 2) vivo** com
pidfile, chamador retornou sem travar; app relançada mostra
"Wi-Fi RedeTeste (192.168.77.10)" (screenshot lido); senha
inválida pela GUI → estado "senha fora do padrao" na tela
(screenshot lido), app viva; restauração da senha boa pela
GUI → reconectado; reboot → conf persiste e o boot reaplica
(estado menciona a rede; sem rádios após o reboot, o estado é
o erro honesto de interface ausente — screenshot lido).

Os dois itens não-OK da corrida, resolvidos por evidência:
- **Ping ao AP dentro do guest**: falhou **também na
  build99wifi** (mesmo harness) — artefato topológico: os dois
  rádios vivem no mesmo netns e o endereço do AP é um endereço
  LOCAL do guest; a prova L3 substantiva é o handshake DHCP
  completo pelo ar (DISCOVER/OFFER/REQUEST/ACK nas duas
  direções, lease configurado e rota instalada), que passou.
- **"Conf intacta após senha inválida"**: o grep da corrida
  voltou vazio uma vez; a reprodução dedicada (serial **e**
  GUI, `diag_conf.py`/`diag_gui2.py`) mostra a conf
  **byte-idêntica (md5 `ffebfa9a…` antes = depois)** com o psk
  correto — a validação retorna antes de qualquer escrita,
  como o código manda. Atribuído a artefato do transporte
  serial do harness; a propriedade está demonstrada.

### Cabo + produção — 14/15 (o FALHOU é artefato do harness)
Parte A (imagem de teste, `-nic user`): eth0 com IP via DHCP,
estado "cabo (10.0.2.15)" na tela (screenshot lido), zero
portas; tentativa RDP pela GUI a servidor inexistente
(10.0.2.2) com "lembrar" ligado → volta limpa ao login com
"Nao foi possivel conectar. Confira servidor, usuario e
senha." (screenshot lido); **terminal-pass.tmp não sobrevive**;
terminal.conf só com `servidor=10.0.2.2` e **modo 600**; app
viva. O item "senha da sessão não está nos dados" saiu FALHOU
por um defeito do MEU split de marcadores (o eco do comando
contém o padrão buscado); a saída real do `grep -r` entre os
marcadores, registrada no segmento POSFALHA do log, está
**vazia** — a propriedade vale.
Parte B (**cópia** da imagem de produção, `-nic none`): boot
até a tela de login renderizada (screenshot lido); fluxo real
do console.sh no tty1 via sendkey — criar senha do root,
login, e `stat` do root.hash = **600** (screenshot lido).

### Regressão do par Terminal ↔ Server — PARCIAL, com motivo
A sessão RDP completa contra o Server **não foi refeita
nesta rodada**: a imagem-fixture do Server (build98) foi
apagada na limpeza de disco aprovada pelo dono em 2026-12-02.
A prova do par está de pé das builds 99/99wifi (12/12 com o
motor 9.4) e a troca de motor não toca o caminho RDP (o
`conectar.sh` e a invocação do xfreerdp estão inalterados).
Do lado do Terminal, tudo foi provado nesta rodada (acima).
Não se inventou prova de par.

## Lacunas honestas
- **DHCP sem fio no hardware real**: nesta rodada o DHCP sem
  fio foi demonstrado no sandbox (servidor de teste sobre o AP
  hwsim) — avanço sobre a build99wifi, onde não era
  demonstrável. O que continua sendo prova do **Surface do
  dono**: associar e pegar IP do **roteador real** dele, com o
  rádio Marvell de verdade (o sandbox prova o código, não o
  hardware).
- **Sessão RDP do par**: parcial, pelo motivo acima.
- **FN keys/teclas especiais do Surface**: fora do alcance
  desta imagem (o Terminal é kiosk; nada mudou nesse ponto).

## Observações fora de escopo (registradas, NÃO corrigidas)
- O `00-dados.start` do Terminal mantém o padrão antigo de
  desambiguação (`blkid | grep LABEL | head -n 1`, família C3)
  e o fallback por loop usa `losetup -o` sem sizelimit
  (família C1-B). São fundação da imagem live; o Terminal não
  tem instalador nem expansão de partição de dados além do
  tamanho fixo da imagem combinada. Correção pertence a uma
  rodada de fundação, se o dono quiser.
- O `conectar.sh` passa a senha da sessão no argv do xfreerdp
  (`/p:`) — exposição documentada e aceita desde a Etapa 9
  (FreeRDP 2.11 não tem `/from-stdin` nesta build). A senha
  nunca toca o disco: tmp nasce 0600, é apagado pelo
  conectar.sh e pela app, e o grep nos dados pós-sessão veio
  vazio (provado).

## Arquivos desta rodada
- Árvores: `ovl/` (produção) e `ovl-teste/` (teste) em
  build110-terminal; apkovls `apkovl-term-913.tar.gz` e
  `apkovl-term-913-teste.tar.gz`.
- Scripts: `build_iso_term.sh`, `build_combined_t.py`,
  `dhcp-teste.c`, drivers `testar_wifi_t.py`,
  `testar_cabo_t.py`, diagnósticos `diag_conf.py`,
  `diag_gui.py`, `diag_gui2.py`.
- Evidência visual: `t913-*.png` (14 screenshots lidos).
- Logs: `logs/aceite-wifi-t.log` (36/38 + reproduções),
  `logs/aceite-cabo-t.log` (14/15), `logs/diag-*.out`.
- Discos/imagens de teste de scratch: **apagados** ao
  encerrar, como mandado.

# Propria OS Terminal — revisão Wi-Fi (build99wifi)

Revisão da imagem do Terminal (Etapa 9, build99) com suporte a Wi-Fi,
pensada para o Surface Pro 1/2 do usuário (Wi-Fi Marvell Avastar,
driver `mwifiex` mainline). Regras do Terminal mantidas: nenhum
serviço do NAS, zero portas ouvindo, senha de SESSÃO nunca persistida
(a senha da REDE Wi-Fi é configuração do aparelho e persiste, como já
persistia o endereço do servidor).

## Entregáveis (pristine, nunca bootados)

Em `~/workspace/propria-os/`:

| arquivo | bytes | sha256 |
|---|---|---|
| propria-os-terminal-wifi.iso | 411.041.792 | 3a381f79aa9c0ba8b11d6e54d1ba2296ec32d4103198d18b3489ca0ef6af3e20 |
| propria-os-terminal-wifi-completa.img | 480.247.808 | 02db127e13532e2322533369c5d822cd9b24fd69831aff9d4754c3e4d7c197fb |

(ISO original da Etapa 9: 409.993.216 B — crescimento de 1 MiB, a
pilha wpa.) NÃO enviados ao Drive (entrega é do agente principal).

## O que mudou no overlay (ovl/ e ovl-teste/)

- `usr/sbin/wpa_supplicant`, `wpa_cli`, `wpa_passphrase` (do apk
  wpa_supplicant-2.10-r11 da própria árvore da ISO) +
  `usr/lib/libnl-3.so.200*`, `libnl-genl-3.so.200*` (libnl3) e
  `libpcsclite.so.1*` (pcsc-lite-libs). Auditoria readelf: todas as
  NEEDED do wpa_supplicant satisfeitas (ssl/crypto/dbus já estavam).
- `opt/propria/sistema/wifi.sh` (novo): lê
  `dados/.config/terminal.conf` (chaves `wifi_ssid`/`wifi_senha`).
  Subcomandos: `aplicar` (boot), `conectar`, `estado`. Estado em
  `/opt/propria/rede-estado.tmp` no formato `tipo|ssid|detalhe`.
  Gera `/tmp/wpa_supplicant.conf` em RAM (0600, SSID/PSK escapados),
  sobe o supplicant na wlan0 (ou primeira `wlan*`), espera
  `wpa_state=COMPLETED`/carrier até 20 s e pede DHCP via udhcpc.
  Saída de uma linha: `WIFIOK:<ip>` ou `WIFIERR:<motivo>`.
- `etc/local.d/04-rede.start`: bloco de IP estático original
  preservado; no fim chama `wifi.sh aplicar` — eth0 com carrier tem
  prioridade (cabo); sem cabo, tenta o Wi-Fi configurado; sem nada,
  grava o estado `semrede`.
- `opt/propria/apps/terminal_login.propria`: linha de estado da rede
  na tela de login ("Rede: cabo (…)", "Rede: Wi-Fi <ssid> (…)", erro
  detalhado, ou "sem conexao"); botão **Configurar Wi-Fi** abre a
  etapa 3 (campos Rede (SSID) e Senha da rede pré-preenchidos do
  terminal.conf, nota de que a senha da rede fica salva no aparelho,
  botões Conectar/Voltar); Conectar salva no terminal.conf
  preservando as demais chaves, roda `wifi.sh conectar` e volta ao
  login mostrando o estado resultante. Leitura do conf agora separa
  na PRIMEIRA `=` (SSID/senha com `=`/espaços sobrevivem).
- `opt/propria/LEIA-ME.txt`: seção "Rede (cabo ou Wi-Fi)".

### Bug real achado e corrigido durante os testes
O `wpa_supplicant` 2.10 do Alpine **não aceita a opção `-f`
(arquivo de log)** nesta compilação: imprime o texto de uso e sai.
A primeira versão do wifi.sh usava `-f` e o supplicant nunca subia.
Correção: log por redirecionamento do shell (`>>"$WPALOG" 2>&1`).
Os artefatos finais foram reconstruídos DEPOIS da correção
(conferido no apkovl de produção: linha 116 = redirecionamento).

## Censo de firmware (dentro do guest, boot real)
`/lib/firmware` do modloop-lts vem populado. `mrvl/` contém
`pcie8897_uapsta.bin.zst`, `pcieuart8997_combo_v4.bin.zst`,
`pcieusb8997_combo_v4.bin.zst`, `sd8688.bin.zst`,
`sd8688_helper.bin.zst`, **`sd8787_uapsta.bin.zst`** (o chip
Avastar 88W8787 do Surface Pro 1/2), `sd8797`, `sd8801`, `sd8887`,
`sd8897` (lista cortada no head). Também há `iwlwifi-*` (100, 1000,
105, 135, 2000, …) e Atheros (`ath10k`, `ath11k`, `ath9k_htc`,
`ath3k`, `ath6k`). Kernel 6.12.114-lts: `MWIFIEX=m`, `CFG80211=m`,
`MAC80211=m`, `MAC80211_HWSIM=m` — módulos carregam via modprobe
(provado: radios virtuais sobem e associam).

## Provas (logs em build99wifi/logs/, screenshots na raiz de build99wifi/)

### Regressão do par com cabo — 12/12 (`aceite-regressao.log`)
Mesmo roteiro do aceite da Etapa 9 (segmento socket, Server da
build99): sonda X.224 OK, ping OK, sessões RDP da alice
(PCManFM com `marca-A.txt`) e do bruno (`marca-B.txt`) lidas em
screenshot, retorno ao login limpo, `grep` SEM senha de sessão nos
dados, terminal.conf intacto. Extras da revisão:
`rede-estado.tmp = cabo||ip:10.99.0.3` e a tela de login lida
mostrando **"Rede: cabo (10.99.0.3)"** (`reg-login-cabo.png`).

### Wi-Fi sem cabo (-nic none) — rodada final 19/24 (`aceite-wifi.log`)
- GUI completa lida em screenshots: login com "Rede: sem conexao -
  conecte o cabo ou configure o Wi-Fi" (`wifi-login-semrede.png`);
  tela **Configurar Wi-Fi** (`wifi-tela-config.png`); campos
  preenchidos (`wifi-tela-preenchida.png`); sem interface, o login
  mostra "Rede: Wi-Fi RedeTeste - interface sem fio nao encontrada"
  (`wifi-login-erro.png`).
- Persistência: `wifi_ssid`/`wifi_senha` gravados no terminal.conf
  pela GUI (preservando `servidor=`); após reboot continuam lá e o
  boot reaplica a lógica (estado menciona a rede) — provado nas 3
  rodadas; a tela de login pós-reboot foi lida e conferida na
  rodada 1 (`wifi-login-reboot.png` da rodada 1; o da rodada 3
  saiu preto — captura antes do desktop subir, artefato de tempo,
  a persistência em si está provada via serial nas 3 rodadas).
- **Associação WPA2 REAL via radios virtuais mac80211_hwsim**
  (AP wpa_supplicant mode=2 na wlan1, cliente = wifi.sh de
  produção na wlan0), provada de três jeitos independentes:
  cliente `wpa_state=COMPLETED` (ssid=RedeTeste, WPA2-PSK/CCMP);
  lado do AP `all_sta` com `flags=[AUTH][ASSOC][AUTHORIZED] aid=1`;
  dmesg `wlan0: authenticated` + `wlan0: associated`. A tela de
  login relançada mostrou o estado com precisão cirúrgica:
  **"Rede: Wi-Fi RedeTeste - associou, mas nao obteve endereco
  (DHCP)"** (`wifi-login-conectado.png`).

### O que NÃO foi demonstrável nesta célula (limites honestos)
- **DHCP sobre o Wi-Fi**: o busybox do guest NÃO tem o applet
  `udhcpd` (`busybox udhcpd` → "applet not found"; `--list` só tem
  udhcpc/udhcpc6) e não há outro servidor DHCP instalável no guest
  (sem python3/perl). Ou seja: não existia servidor DHCP no
  harness. O `udhcpc` do wifi.sh rodou a janela inteira de
  tentativas e desistiu limpo (`WIFIERR:sem-dhcp`) — comportamento
  correto do cliente sem servidor. Numa rede real, o servidor é o
  roteador; esta perna se prova no Surface.
- **ICMP entre os dois radios no mesmo kernel** é poluído pela
  entrega local do Linux (ping com `-I wlan0` falha e ping sem IP
  no cliente "passa" — ambos artefatos do mesmo kernel ser os dois
  lados). Não usado como evidência em nenhum sentido.
- **Hardware Marvell de verdade**: firmware presente e driver no
  kernel (censo acima), mas a associação final no chip Avastar só
  se prova no Surface do usuário — como previsto na tarefa.

## Arquivos de trabalho
- Drivers: `testar_wifi.py` (aceite Wi-Fi), `testar_regressao.py`
  (regressão cabo), `debug_hwsim.py`/`debug2_dhcp.py` (depurações
  que isolaram o bug do `-f` e a ausência do udhcpd).
- Logs: `logs/aceite-wifi.log` (19/24), `logs/aceite-regressao.log`
  (12/12), `logs/teste-wifi-run{1,2,3}.log`, `logs/debug-hwsim.log`,
  `logs/debug2.log`.
- Imagens de teste (não pristine, já bootadas): `teste-wifi.img`,
  `teste-cabo.img`, `terminal-wifi-teste.iso` — só para reprodução.

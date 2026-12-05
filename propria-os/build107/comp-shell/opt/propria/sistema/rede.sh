#!/bin/sh
# Propria OS 9.1.1 - rede do aparelho (cabo ou Wi-Fi).
#
# Subcomandos:
#   aplicar            (boot, via 04-rede.start) se houver cabo com
#                      link+IP, fica no cabo; senao, se a particao de
#                      dados tiver .config/rede.conf com uma rede
#                      Wi-Fi escolhida na instalacao, conecta nela.
#   escanear           lista os SSIDs visiveis, um por linha (ou
#                      uma linha "WIFIERR:<motivo>")
#   conectar <arq>     conecta numa rede: <arq> temporario (0600)
#                      com linhas "ssid=" e "senha="; o arquivo e
#                      APAGADO apos a leitura. Imprime
#                      "WIFIOK:<ip>" ou "WIFIERR:<motivo>".
#   estado             imprime o estado atual: uma linha
#                      "tipo|ssid|detalhe" (tipo: cabo|wifi|semrede)
#
# A senha do Wi-Fi NUNCA aparece em log nem no estado: ela so
# existe no rede.conf (0600) da particao de dados e no
# wpa_supplicant.conf gerado EM RAM (/tmp) a cada conexao.
#
# O wpa_supplicant 2.10 do Alpine nao aceita a flag -f (log em
# arquivo): a saida dele e redirecionada para /tmp/rede.log.

CONF=/opt/propria/dados/.config/rede.conf
ESTADO=/opt/propria/rede-estado.tmp
WPACONF=/tmp/rede-wpa.conf
WPALOG=/tmp/rede.log

log() { echo "rede: $*"; }

# build107/M3b: alem dos nomes classicos (wlan*/eth*) que o
# Alpine+mdev gera, aceita os nomes PREVISIVEIS (wlp*/wlx*,
# enp*/ens*/eno*/enx*) - numa base com eudev/udev a placa pode
# nascer com esses nomes e o Wi-Fi/cabo "sumia" sem explicacao.
# A ordem preserva a preferencia historica: classico primeiro.
iface_wifi() {
  for padrao in wlan wlp wlx wl; do
    for i in /sys/class/net/$padrao*; do
      [ -e "$i" ] || continue
      basename "$i"
      return 0
    done
  done
  return 1
}

iface_cabo() {
  for padrao in eth enp ens eno enx en; do
    for i in /sys/class/net/$padrao*; do
      [ -e "$i" ] || continue
      basename "$i"
      return 0
    done
  done
  return 1
}

ip_de() { ip -4 addr show "$1" 2>/dev/null | sed -n 's/.*inet \([0-9.]*\)\/.*/\1/p' | head -1; }

esc() {
  # escapa \ e " para o wpa_supplicant.conf (senha/SSID com esses
  # caracteres quebrariam o arquivo sem isto)
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

grava_estado() { printf '%s|%s|%s\n' "$1" "$2" "$3" > "$ESTADO"; }

# conectar_wifi <ssid> <senha>: sobe o wpa_supplicant (conf em
# RAM), espera associar e pede IP por DHCP. Devolve 0 e imprime
# so o IP em stdout; o motivo da falha vai para o stderr.
conectar_wifi() {
  SSID="$1"; SENHA="$2"
  IFACE=$(iface_wifi) || { echo "sem interface Wi-Fi" >&2; return 1; }
  ip link set "$IFACE" up 2>/dev/null
  # wpa_supplicant anterior NESTA interface (ex.: o do
  # escaneamento): encerra so o dela, pelo socket de controle -
  # nunca derruba supplicant de outra interface.
  wpa_cli -i "$IFACE" terminate >/dev/null 2>&1
  sleep 1
  mkdir -p /var/run/wpa_supplicant
  {
    echo "ctrl_interface=/var/run/wpa_supplicant"
    echo "network={"
    printf '  ssid="%s"\n' "$(esc "$SSID")"
    if [ -n "$SENHA" ]; then
      printf '  psk="%s"\n' "$(esc "$SENHA")"
    else
      echo "  key_mgmt=NONE"
    fi
    echo "}"
  } > "$WPACONF"
  chmod 600 "$WPACONF"
  wpa_supplicant -B -i "$IFACE" -c "$WPACONF" >>"$WPALOG" 2>&1
  n=0
  while [ $n -lt 20 ]; do
    st=$(wpa_cli -i "$IFACE" status 2>/dev/null | sed -n 's/^wpa_state=//p')
    [ "$st" = "COMPLETED" ] && break
    sleep 1; n=$((n + 1))
  done
  if [ "$st" != "COMPLETED" ]; then
    echo "nao associou (senha errada ou rede fora de alcance)" >&2
    return 1
  fi
  # build107/M3a: udhcpc RESIDENTE. A forma antiga (-n -q)
  # encerrava ao obter o lease e ninguem renovava: o Wi-Fi
  # caia quando o lease do roteador vencia. Sem -n/-q, o
  # udhcpc do BusyBox se daemoniza ao conseguir o lease e fica
  # renovando; o 'timeout 45' limita so a espera do PRIMEIRO
  # lease (o processo pai sai com 0 ao daemonizar). Antes,
  # encerra um udhcpc anterior desta interface (reconexao)
  # pelo pidfile (-p: sem ele o udhcpc NAO grava pidfile).
  PIDF=/var/run/udhcpc."$IFACE".pid
  if [ -f "$PIDF" ]; then
    kill "$(cat "$PIDF" 2>/dev/null)" 2>/dev/null
    sleep 1
  fi
  if ! timeout 45 udhcpc -i "$IFACE" -t 6 -T 3 -p "$PIDF" >/dev/null 2>&1; then
    echo "associou, mas o DHCP nao respondeu" >&2
    return 1
  fi
  IP=$(ip_de "$IFACE")
  [ -n "$IP" ] || { echo "sem endereco IP" >&2; return 1; }
  echo "$IP"
  return 0
}

case "$1" in
  aplicar)
    CABO=$(iface_cabo) && {
      [ "$(cat /sys/class/net/"$CABO"/carrier 2>/dev/null)" = "1" ] && {
        IPC=$(ip_de "$CABO")
        [ -n "$IPC" ] && { log "cabo ($CABO): $IPC"; grava_estado cabo "" "$IPC"; exit 0; }
      }
    }
    if [ -f "$CONF" ]; then
      SSID=$(sed -n 's/^wifi_ssid=//p' "$CONF" | head -1)
      SENHA=$(sed -n 's/^wifi_senha=//p' "$CONF" | head -1)
      if [ -n "$SSID" ]; then
        log "tentando a rede Wi-Fi salva: $SSID"
        IP=$(conectar_wifi "$SSID" "$SENHA") \
          && { log "Wi-Fi ($SSID): $IP"; grava_estado wifi "$SSID" "$IP"; exit 0; }
        log "Wi-Fi nao conectou; o aparelho segue sem rede"
      fi
    fi
    grava_estado semrede "" ""
    log "sem rede (cabo sem link e nenhum Wi-Fi salvo)"
    ;;
  escanear)
    IFACE=$(iface_wifi) || { echo "WIFIERR:sem interface Wi-Fi neste computador"; exit 0; }
    ip link set "$IFACE" up 2>/dev/null
    mkdir -p /var/run/wpa_supplicant
    if ! wpa_cli -i "$IFACE" ping 2>/dev/null | grep -q PONG; then
      printf 'ctrl_interface=/var/run/wpa_supplicant\n' > /tmp/rede-wpa-scan.conf
      chmod 600 /tmp/rede-wpa-scan.conf
      wpa_supplicant -B -i "$IFACE" -c /tmp/rede-wpa-scan.conf >>"$WPALOG" 2>&1
      # espera o supplicant responder (ate ~10 s): sob carga ele
      # demora mais que o 1 s fixo antigo para subir
      n=0
      while [ $n -lt 10 ]; do
        wpa_cli -i "$IFACE" ping 2>/dev/null | grep -q PONG && break
        sleep 1; n=$((n + 1))
      done
    fi
    wpa_cli -i "$IFACE" scan >/dev/null 2>&1
    # espera os resultados aparecerem (ate ~10 s por tentativa):
    # o primeiro scan, emitido logo apos o supplicant subir, pode
    # se perder enquanto ele/driver ainda inicializa — re-emite o
    # scan quando a janela volta vazia (ate 3 tentativas)
    RES=""
    tent=0
    while [ $tent -lt 3 ]; do
      n=0
      while [ $n -lt 10 ]; do
        RES=$(wpa_cli -i "$IFACE" scan_results 2>/dev/null \
          | awk -F'\t' 'NR>1 && $5!="" {print $5}' | sort -u)
        [ -n "$RES" ] && break
        sleep 1; n=$((n + 1))
      done
      [ -n "$RES" ] && break
      tent=$((tent + 1))
      [ $tent -lt 3 ] && wpa_cli -i "$IFACE" scan >/dev/null 2>&1
    done
    [ -n "$RES" ] && echo "$RES"
    ;;
  conectar)
    ARQ="$2"
    [ -f "$ARQ" ] || { echo "WIFIERR:arquivo de conexao ausente"; exit 0; }
    SSID=$(sed -n 's/^ssid=//p' "$ARQ" | head -1)
    SENHA=$(sed -n 's/^senha=//p' "$ARQ" | head -1)
    rm -f "$ARQ"
    [ -n "$SSID" ] || { echo "WIFIERR:rede nao escolhida"; exit 0; }
    if IP=$(conectar_wifi "$SSID" "$SENHA" 2>/tmp/rede-erro.txt); then
      grava_estado wifi "$SSID" "$IP"
      echo "WIFIOK:$IP"
    else
      echo "WIFIERR:$(cat /tmp/rede-erro.txt 2>/dev/null | head -1)"
    fi
    ;;
  estado)
    [ -f "$ESTADO" ] && cat "$ESTADO" || echo "semrede||"
    ;;
  *)
    echo "uso: rede.sh aplicar|escanear|conectar <arq>|estado" >&2
    exit 2
    ;;
esac

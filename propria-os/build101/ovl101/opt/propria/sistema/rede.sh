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

iface_wifi() {
  for i in /sys/class/net/wlan*; do
    [ -e "$i" ] || continue
    basename "$i"
    return 0
  done
  return 1
}

iface_cabo() {
  for i in /sys/class/net/eth*; do
    [ -e "$i" ] || continue
    basename "$i"
    return 0
  done
  return 1
}

ip_de() { ip -4 addr show "$1" 2>/dev/null | sed -n 's/.*inet \([0-9.]*\)\/.*/\1/p' | head -1; }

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
    printf '  ssid="%s"\n' "$SSID"
    if [ -n "$SENHA" ]; then
      printf '  psk="%s"\n' "$SENHA"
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
  if ! timeout 45 udhcpc -i "$IFACE" -n -q -t 6 -T 3 >/dev/null 2>&1; then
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
      sleep 1
    fi
    wpa_cli -i "$IFACE" scan >/dev/null 2>&1
    sleep 5
    wpa_cli -i "$IFACE" scan_results 2>/dev/null \
      | awk -F'\t' 'NR>1 && $5!="" {print $5}' | sort -u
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

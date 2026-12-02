#!/bin/sh
# Propria OS Terminal: rede do aparelho (cabo x Wi-Fi).
#
# Chamado pelo 04-rede.start no boot (subcomando "aplicar") e pela
# tela de login (subcomando "conectar", depois que o usuario salva
# a rede na etapa "Configurar Wi-Fi"). Escreve o estado da rede em
# /opt/propria/rede-estado.tmp (RAM - o rootfs live e tmpfs), no
# formato "tipo|ssid|detalhe", detalhe = "ip:<endereco>" ou
# "erro:<motivo>"; a tela de login le esse arquivo para mostrar
# "Rede: ..." antes do login no Server.
#
# Regras (as do Terminal):
# - cabo com link tem prioridade (comportamento original da
#   Etapa 9: DHCP da eth0, ou o IP estatico do terminal.conf, que
#   o 04-rede.start aplica ANTES de chamar este script);
# - sem cabo, com wifi_ssid no terminal.conf: gera o
#   wpa_supplicant.conf NA RAM (/tmp, 0600 - a senha da rede nao
#   ganha uma segunda copia em disco), sobe o wpa_supplicant na
#   wlan0 e pede DHCP;
# - wifi_ssid/wifi_senha sao configuracao do APARELHO e moram no
#   terminal.conf (particao de dados), como o endereco do
#   servidor. A senha de SESSAO (a do login no Server) nunca
#   passa por aqui e nunca e gravada.
# - nenhum servico e aberto: wpa_supplicant/udhcpc sao clientes.
#
# Saida do "conectar": uma linha WIFIOK:<ip> ou WIFIERR:<motivo>.

CONF=/opt/propria/dados/.config/terminal.conf
ESTADO=/opt/propria/rede-estado.tmp
WPACONF=/tmp/wpa_supplicant.conf
WPAPID=/tmp/wpa-wlan0.pid
WPALOG=/tmp/wpa.log

chave() {
  # valor = resto da linha apos "chave=" (aceita espacos no valor)
  [ -f "$CONF" ] || return 0
  sed -n "s/^$1=//p" "$CONF" 2>/dev/null | head -n 1
}

gravar_estado() {
  printf '%s|%s|%s\n' "$1" "$2" "$3" > "$ESTADO" 2>/dev/null
}

ip_de() {
  ip -4 addr show dev "$1" 2>/dev/null | \
    sed -n 's/^[[:space:]]*inet \([0-9.]*\)\/.*/\1/p' | head -n 1
}

esc() {
  # escapa \ e " para o wpa_supplicant.conf
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

iface_wifi() {
  if [ -e /sys/class/net/wlan0 ]; then
    echo wlan0
    return 0
  fi
  for d in /sys/class/net/wlan*; do
    [ -e "$d" ] || continue
    basename "$d"
    return 0
  done
  return 1
}

conectar_wifi() {
  SSID=$(chave wifi_ssid)
  SENHA=$(chave wifi_senha)
  if [ -z "$SSID" ]; then
    gravar_estado semrede "" "erro:Wi-Fi nao configurado"
    echo "WIFIERR:sem-configuracao"
    return 0
  fi
  # a interface pode demorar a aparecer (modulo/firmware no boot)
  IFACE=""
  N=0
  while [ $N -lt 10 ]; do
    IFACE=$(iface_wifi) && break
    sleep 1
    N=$((N + 1))
  done
  if [ -z "$IFACE" ]; then
    gravar_estado wifi "$SSID" "erro:interface sem fio nao encontrada"
    echo "WIFIERR:sem-interface"
    return 0
  fi
  # (re)gera a configuracao do wpa_supplicant na RAM
  {
    echo "ctrl_interface=/var/run/wpa_supplicant"
    echo "network={"
    printf '    ssid="%s"\n' "$(esc "$SSID")"
    if [ -n "$SENHA" ]; then
      printf '    psk="%s"\n' "$(esc "$SENHA")"
      echo "    key_mgmt=WPA-PSK"
    else
      echo "    key_mgmt=NONE"
    fi
    echo "}"
  } > "$WPACONF"
  chmod 600 "$WPACONF"
  # derruba instancias anteriores (reconexao pela tela)
  if [ -f "$WPAPID" ]; then
    kill "$(cat "$WPAPID" 2>/dev/null)" 2>/dev/null
    sleep 1
  fi
  killall wpa_supplicant 2>/dev/null
  pkill -f "udhcpc -i $IFACE" 2>/dev/null
  sleep 1
  ip link set "$IFACE" up 2>/dev/null
  mkdir -p /var/run/wpa_supplicant
  # (sem -f: o wpa_supplicant 2.10 do Alpine nao aceita a opcao
  # de arquivo de log nesta compilacao - ele imprime o uso e sai;
  # o log vai por redirecionamento do shell)
  wpa_supplicant -B -i "$IFACE" -c "$WPACONF" -P "$WPAPID" \
    >>"$WPALOG" 2>&1
  # espera associar (wpa_state=COMPLETED; alternativa: carrier=1)
  ASSOC=""
  N=0
  while [ $N -lt 20 ]; do
    ST=$(wpa_cli -i "$IFACE" status 2>/dev/null | grep '^wpa_state=')
    if [ "$ST" = "wpa_state=COMPLETED" ]; then
      ASSOC=1
      break
    fi
    if [ "$(cat /sys/class/net/"$IFACE"/carrier 2>/dev/null)" = "1" ] \
       && [ $N -ge 3 ]; then
      ASSOC=1
      break
    fi
    sleep 1
    N=$((N + 1))
  done
  if [ -z "$ASSOC" ]; then
    gravar_estado wifi "$SSID" "erro:nao associou (confira nome e senha da rede)"
    echo "WIFIERR:nao-associou"
    return 0
  fi
  timeout 45 udhcpc -i "$IFACE" -n -q -t 6 -T 3 >/dev/null 2>&1
  IP=$(ip_de "$IFACE")
  if [ -n "$IP" ]; then
    gravar_estado wifi "$SSID" "ip:$IP"
    echo "WIFIOK:$IP"
  else
    gravar_estado wifi "$SSID" "erro:associou, mas nao obteve endereco (DHCP)"
    echo "WIFIERR:sem-dhcp"
  fi
  return 0
}

aplicar() {
  # cabo com link? (o IP estatico do terminal.conf ja foi
  # aplicado pelo 04-rede.start; o DHCP da eth0 roda no servico
  # networking, antes dos starters locais)
  if [ -e /sys/class/net/eth0 ]; then
    LINK=$(cat /sys/class/net/eth0/carrier 2>/dev/null)
    if [ "$LINK" = "1" ]; then
      IP=$(ip_de eth0)
      if [ -n "$IP" ]; then
        gravar_estado cabo "" "ip:$IP"
      else
        gravar_estado cabo "" "erro:sem endereco (DHCP)"
      fi
      echo "REDE:cabo"
      return 0
    fi
  fi
  SSID=$(chave wifi_ssid)
  if [ -n "$SSID" ]; then
    conectar_wifi
    return 0
  fi
  gravar_estado semrede "" "erro:sem cabo e sem Wi-Fi configurado"
  echo "REDE:semrede"
  return 0
}

case "$1" in
  conectar) conectar_wifi ;;
  estado)   cat "$ESTADO" 2>/dev/null || echo "semrede||erro:estado desconhecido" ;;
  *)        aplicar ;;
esac
exit 0

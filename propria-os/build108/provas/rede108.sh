#!/bin/sh
# rede108.sh - prova G (udhcpc em duas fases) + H (injecao via
# SSID/senha) rodando o rede.sh REAL do build108 num chroot
# Alpine (o do build106) com stubs de ip/wpa_cli/wpa_supplicant/
# udhcpc e /sys/class/net falso. Chamado por:
#   unshare -rmpf sh rede108.sh
# O SSID de teste e o payload do adendo da segunda revisao:
#   Test$(touch /tmp/pwn_ssid)"';\id``
# (expansao de shell, aspas, ponto-e-virgula e backticks de uma
# vez). Nem o shell nem o wpa_supplicant.conf podem executar
# ou ser injetados: o conf tem de trazer ssid= so em hex e
# psk= PBKDF2 de 64 hex, com o bloco network integro.
R=/tmp/r108
H=/tmp/h108
CHROOT=/home/hatch/workspace/propria-os/build106/chroot
REDE=/home/hatch/workspace/propria-os/build108/comp-shell/opt/propria/sistema/rede.sh
rm -rf "$R"
mkdir -p "$R"
mount --bind "$CHROOT" "$R"
mount -t tmpfs tmpfs "$R/tmp"
mount -t tmpfs tmpfs "$R/opt"
mkdir -p "$R/opt/propria/sistema"
cp "$REDE" "$R/opt/propria/sistema/rede.sh"
mount -t tmpfs tmpfs "$R/run"
mount -t tmpfs tmpfs "$R/sys/class"
mkdir -p "$R/sys/class/net/wlan0"
mount -t proc proc "$R/proc"
mkdir -p "$R/stubs" "$R/h108"
mount --bind "$H/stubs" "$R/stubs"
mount --bind "$H" "$R/h108"
cp "$H/entrada.txt" "$R/tmp/entrada.txt"
rm -f "$H/udhcpc.log" "$H/wpa-gerado.conf" "$H/timeout.log"

chroot "$R" /bin/sh -c 'PATH=/stubs:/usr/bin:/bin:/usr/sbin:/sbin sh /opt/propria/sistema/rede.sh conectar /tmp/entrada.txt' \
  > "$H/saida.txt" 2> "$H/erros.txt"
echo "rc-conectar=$?" >> "$H/saida.txt"

{
  echo "== saida do rede.sh conectar: $(cat "$H/saida.txt")"
  if [ -e "$R/tmp/pwn_ssid" ]; then echo "FALHA: /tmp/pwn_ssid foi CRIADO (injecao!)"; else echo "OK: /tmp/pwn_ssid nao existe"; fi
  if [ -e "$R/tmp/pwn_psk" ]; then echo "FALHA: /tmp/pwn_psk foi CRIADO (injecao!)"; else echo "OK: /tmp/pwn_psk nao existe"; fi
  echo "== wpa_supplicant.conf gerado:"
  cat "$H/wpa-gerado.conf" 2>/dev/null | sed 's/^/    /'
  . "$H/esperado.sh"
  SSID_HEX=$(sed -n 's/^  ssid=//p' "$H/wpa-gerado.conf")
  PSK_HEX=$(sed -n 's/^  psk=//p' "$H/wpa-gerado.conf")
  [ "$SSID_HEX" = "$ESP_SSID_HEX" ] && echo "OK: ssid= e exatamente o hex do payload" || echo "FALHA: ssid hex diverge"
  [ "$PSK_HEX" = "$ESP_PSK" ] && echo "OK: psk= e o PBKDF2-HMAC-SHA1 esperado (64 hex)" || echo "FALHA: psk diverge"
  [ "$(grep -c 'network={' "$H/wpa-gerado.conf")" = "1" ] && echo "OK: um unico bloco network={" || echo "FALHA: bloco network"
  grep -q 'ssid="' "$H/wpa-gerado.conf" && echo "FALHA: ssid com aspas" || echo "OK: nenhum ssid/psk entre aspas"
  echo "== chamadas udhcpc (args | processo pai):"
  cat "$H/udhcpc.log" 2>/dev/null | sed 's/^/    /'
  L1=$(sed -n '1p' "$H/udhcpc.log")
  L2=$(sed -n '2p' "$H/udhcpc.log")
  echo "== passagens pelo timeout:"
  cat "$H/timeout.log" 2>/dev/null | sed 's/^/    /'
  case "$L1" in *"-n"*"-q"*) echo "OK: fase 1 tem -n -q (lease inicial limitado)" ;; *) echo "FALHA: fase 1 inesperada" ;; esac
  case "$L2" in *"-b"*) echo "OK: fase 2 tem -b (residente)" ;; *) echo "FALHA: fase 2 inesperada" ;; esac
  NT=$(grep -c . "$H/timeout.log" 2>/dev/null || echo 0)
  [ "$NT" = "1" ] && echo "OK: timeout invocado UMA vez (so a fase 1); a fase 2 roda sem timeout" || echo "FALHA: timeout invocado $NT vezes"
} > "$H/vereditos.txt" 2>&1
cat "$H/vereditos.txt"

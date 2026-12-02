#!/bin/sh
# AP falso para o aceite Wi-Fi (teste): mac80211_hwsim com 2
# radios; wlan1 vira AP WPA2 "RedeTeste" com DHCP; wlan0 fica
# livre para o cliente (o rede.sh do instalador).
modprobe mac80211_hwsim radios=2
sleep 3
ip link set wlan0 address 02:00:00:00:00:01 2>/dev/null
ip link set wlan1 address 02:00:00:00:00:02 2>/dev/null
cat > /tmp/ap.conf <<'EOF'
ctrl_interface=/var/run/wpa_supplicant
network={
  ssid="RedeTeste"
  psk="senhaWifi123"
  mode=2
  frequency=2437
  key_mgmt=WPA-PSK
}
EOF
chmod 600 /tmp/ap.conf
wpa_supplicant -B -i wlan1 -c /tmp/ap.conf >>/tmp/ap.log 2>&1
sleep 2
ip addr add 192.168.77.1/24 dev wlan1
# SO NO TESTE: o firewall do Propria OS derruba UDP/67 nao
# solicitado que chega a um socket comum - o AP falso mora
# dentro do proprio guest, entao o teste limpa as regras.
# (No uso real o DHCP e do roteador e o rede.sh e so cliente,
# via udhcpc/socket de pacote, que nao passa por essa regra.)
nft flush ruleset 2>/dev/null
# o live nao tem udhcpd: o DHCP do teste e um script python
# minimo (no mundo real, o roteador do usuario faz esse papel)
nohup python3 /tmp/dhcp-teste.py > /tmp/dhcp.log 2>&1 &
sleep 1
echo AP-SETUP-FIM
wpa_cli -i wlan1 status 2>/dev/null | grep -E 'wpa_state|ssid|mode'

#!/bin/sh
# dentro.sh - roda SOB 'unshare -rm': monta o chroot Alpine
# (o do build106) com /sys/class/net falso + stubs e executa
# o rede.sh REAL indicado em REDE109, subcomando conectar,
# com o arquivo de entrada em /h109/entrada.txt (bind do host:
# da para conferir do lado de fora se ele foi apagado).
#   REDE109   caminho (host) do rede.sh a testar
#   STUBS109  nome da pasta de stubs dentro de provas/
#   MODO109   arquivo (saida p/ /tmp/h109/saida.txt) | fds
#             (stdout fica no pipe de quem chamou - prova do
#             item 3, lida pelo fds109.py)
R=/tmp/r109
H=/tmp/h109
P=/home/hatch/workspace/propria-os/build109/provas
CHROOT=/home/hatch/workspace/propria-os/build106/chroot
rm -rf "$R"
mkdir -p "$R"
mount --bind "$CHROOT" "$R"
mount -t tmpfs tmpfs "$R/tmp"
mount -t tmpfs tmpfs "$R/opt"
mkdir -p "$R/opt/propria/sistema"
cp "$REDE109" "$R/opt/propria/sistema/rede.sh"
mount -t tmpfs tmpfs "$R/run"
mount -t tmpfs tmpfs "$R/sys/class"
mkdir -p "$R/sys/class/net/wlan0"
mount -t proc proc "$R/proc"
mkdir -p "$R/stubs" "$R/h109"
mount --bind "$P/$STUBS109" "$R/stubs"
mount --bind "$H" "$R/h109"
if [ "$MODO109" = "fds" ]; then
  chroot "$R" /bin/sh -c 'PATH=/stubs:/usr/bin:/bin:/usr/sbin:/sbin sh /opt/propria/sistema/rede.sh conectar /h109/entrada.txt'
else
  chroot "$R" /bin/sh -c 'PATH=/stubs:/usr/bin:/bin:/usr/sbin:/sbin sh /opt/propria/sistema/rede.sh conectar /h109/entrada.txt' \
    > "$H/saida.txt" 2> "$H/erros.txt"
  echo "rc-conectar=$?" >> "$H/saida.txt"
fi

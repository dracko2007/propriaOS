#!/bin/sh
# nomes108.sh - prova do J (build108): derivacao disco<->particao
# com nomes sinteticos (sda4, nvme0n1p4, mmcblk0p4, sdb12,
# nvme0n1p12) rodando o codigo REAL de:
#   - 00-dados.start: disco_de() (shell, sysfs readlink)
#   - instalar.py: disco_pai() e nome_part()
#   - expandir.py: achar_particao() (le /proc/mounts + sysfs)
# num chroot Alpine com /sys e /proc/mounts falsos (arquivos
# comuns). Chamado por: unshare -rm sh nomes108.sh
R=/tmp/r108n
H=/tmp/nomes108
CHROOT=/home/hatch/workspace/propria-os/build106/chroot
SERV=/home/hatch/workspace/propria-os/build108/comp-servicos
OVL=/home/hatch/workspace/propria-os/build104/ovl104
rm -rf "$R" "$H"
mkdir -p "$R" "$H"
mount --bind "$CHROOT" "$R"
mount -t tmpfs tmpfs "$R/sys"
mount -t tmpfs tmpfs "$R/proc"
mkdir -p "$R/sys/class/block" "$R/sys/devices" "$R/teste" "$R/h108"
mount --bind "$H" "$R/h108"
cp "$SERV/opt/propria/sistema/instalador/instalar.py" "$R/teste/"
cp "$SERV/opt/propria/sistema/ota/expandir.py" "$R/teste/"
cp "$OVL/opt/propria/sistema/ota/ota_comum.py" "$R/teste/"
sed -n '/^disco_de()/,/^}/p' "$SERV/etc/local.d/00-dados.start" > "$R/teste/funcs.sh"

# sysfs falso: discos e particoes como diretorios + symlinks
# no layout do kernel (class/block/<nome> -> devices/...)
mkdev() { # disco part num
  mkdir -p "$R/sys/devices/$1/$2"
  echo "$3" > "$R/sys/devices/$1/$2/partition"
  echo 200000000 > "$R/sys/devices/$1/size"
  ln -sfn "/sys/devices/$1" "$R/sys/class/block/$1"
  ln -sfn "/sys/devices/$1/$2" "$R/sys/class/block/$2"
}
mkdev sda sda4 4
mkdev nvme0n1 nvme0n1p4 4
mkdev nvme0n1 nvme0n1p12 12
mkdev mmcblk0 mmcblk0p4 4
mkdev sdb sdb12 12

cat > "$R/teste/driver.py" <<'EOF'
import sys
sys.path.insert(0, "/teste")
import instalar, expandir

CASOS = [("sda", 4, "sda4"), ("nvme0n1", 4, "nvme0n1p4"),
         ("nvme0n1", 12, "nvme0n1p12"), ("mmcblk0", 4, "mmcblk0p4"),
         ("sdb", 12, "sdb12")]
for disco, num, part in CASOS:
    pai = instalar.disco_pai("/dev/" + part)
    nome = instalar.nome_part(disco, num)
    with open("/proc/mounts", "w") as f:
        f.write("/dev/%s /opt/propria/dados ext4 rw,relatime 0 0\n" % part)
    achado = expandir.achar_particao()
    esperado = ("/dev/" + disco, num, "/dev/" + part)
    print("%-12s disco_pai=%-9s nome_part=%-12s achar_particao=%s %s"
          % (part, pai, nome, achado,
             "OK" if (pai == disco and nome == part
                      and achado == esperado) else "FALHA"))
EOF

chroot "$R" /bin/sh -c '
. /teste/funcs.sh
for p in sda4 nvme0n1p4 nvme0n1p12 mmcblk0p4 sdb12; do
  echo "disco_de($p) = $(disco_de $p)"
done
python3 /teste/driver.py' > "$H/resultado.txt" 2>&1
cat "$H/resultado.txt"
cp "$H/resultado.txt" /home/hatch/workspace/propria-os/build108/provas/nomes-resultado.txt

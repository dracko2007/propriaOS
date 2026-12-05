#!/usr/bin/env python3
# Prepara o disco N do cenario build113: GPT com ESP de 256 MiB
# SEM NOME (o caso real do Debian - o instalador antigo nao
# achava o ESP pelo nome) com \EFI\debian\grubx64.efi +
# \EFI\BOOT\BOOTX64.EFI, uma raiz ext4 de 4 GiB com um sistema
# minimo ("Debian GNU/Linux 13 (trixie)" no os-release, hostname
# debian-falso) e o resto LIVRE para a instalacao do Propria.
import os
import subprocess
import sys
import tarfile

B = "/home/hatch/workspace/propria-os/build113"
PAYLOAD = ("/home/hatch/workspace/propria-os/build104/ovl104"
           "/opt/propria/instalador/payload")
ST = os.path.join(B, "fakedeb")
N = os.path.join(B, "disco-n.img")
ESP_IMG = os.path.join(B, "esp-n.img")
P2_IMG = os.path.join(B, "raiz-n.img")


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("FALHOU:", " ".join(cmd), "\n", r.stdout, r.stderr)
        sys.exit(1)
    return r


# ---------- raiz falsa (minirootfs Alpine com roupa de Debian)
if os.path.exists(ST):
    subprocess.run(["rm", "-rf", ST])
os.makedirs(ST)
with tarfile.open(os.path.join(B, "pacotes",
                               "alpine-minirootfs.tar.gz")) as t:
    t.extractall(ST)
os.makedirs(os.path.join(ST, "boot"), exist_ok=True)
run(["cp", os.path.join(PAYLOAD, "vmlinuz-lts"),
     os.path.join(ST, "boot/vmlinuz-debian")])
run(["cp", os.path.join(PAYLOAD, "initramfs-lts"),
     os.path.join(ST, "boot/initrd.img-debian")])
with open(os.path.join(ST, "etc/os-release"), "w") as f:
    f.write('PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n'
            'NAME="Debian GNU/Linux"\n'
            'VERSION_ID="13"\n'
            'VERSION="13 (trixie)"\n'
            'ID=debian\n')
with open(os.path.join(ST, "etc/hostname"), "w") as f:
    f.write("debian-falso\n")
with open(os.path.join(ST, "MARCA-OUTRO-SISTEMA.txt"), "w") as f:
    f.write("sistema vizinho do cenario build113\n")
inittab = os.path.join(ST, "etc/inittab")
txt = open(inittab).read()
if "ttyS0" not in txt or "#ttyS0" in txt:
    with open(inittab, "a") as f:
        f.write("ttyS0::respawn:/sbin/getty -L ttyS0 115200 "
                "vt100\n")

# ---------- particao raiz (ext4 com a staging)
if os.path.exists(P2_IMG):
    os.remove(P2_IMG)
with open(P2_IMG, "wb") as f:
    f.truncate(4096 * 1024 * 1024)
run(["mkfs.ext4", "-q", "-L", "debianroot", "-d", ST, P2_IMG])
uuid = run(["tune2fs", "-l", P2_IMG]).stdout
uuid = [l for l in uuid.splitlines()
        if "UUID" in l][0].split()[-1].strip()
print("UUID raiz falsa:", uuid)

# ---------- GRUB standalone do "debian"
early = os.path.join(B, "early.cfg")
with open(early, "w") as f:
    f.write("search --no-floppy --file --set=root "
            "/EFI/debian/grub.cfg\n"
            "configfile ($root)/EFI/debian/grub.cfg\n")
grubcfg = os.path.join(B, "grub-debian.cfg")
with open(grubcfg, "w") as f:
    f.write('set timeout=2\n'
            'menuentry "Debian GNU/Linux (cenario)" {\n'
            "  linux /boot/vmlinuz-debian root=UUID=%s rw "
            "console=tty0 console=ttyS0\n"
            "  initrd /boot/initrd.img-debian\n"
            "}\n" % uuid)
efi = os.path.join(B, "grubx64-fake.efi")
run(["grub-mkimage", "-O", "x86_64-efi", "-o", efi,
     "-c", early, "-p", "/EFI/debian",
     "-d", "/usr/lib/grub/x86_64-efi",
     "fat", "ext2", "part_gpt", "linux", "normal", "configfile",
     "search", "search_fs_file", "search_fs_uuid", "boot"])

# ---------- ESP (FAT32) populada via mtools
if os.path.exists(ESP_IMG):
    os.remove(ESP_IMG)
with open(ESP_IMG, "wb") as f:
    f.truncate(256 * 1024 * 1024)
run(["mkfs.vfat", "-F", "32", "-n", "ESP", ESP_IMG])
run(["mmd", "-i", ESP_IMG, "::/EFI"])
run(["mmd", "-i", ESP_IMG, "::/EFI/debian"])
run(["mmd", "-i", ESP_IMG, "::/EFI/BOOT"])
run(["mcopy", "-i", ESP_IMG, efi, "::/EFI/debian/grubx64.efi"])
run(["mcopy", "-i", ESP_IMG, grubcfg, "::/EFI/debian/grub.cfg"])
run(["mcopy", "-i", ESP_IMG, efi, "::/EFI/BOOT/BOOTX64.EFI"])
print(run(["mdir", "-i", ESP_IMG, "-s", "::/"]).stdout)

# ---------- disco final: GPT, nomes VAZIOS, resto livre
if os.path.exists(N):
    os.remove(N)
with open(N, "wb") as f:
    f.truncate(20 * 1024 ** 3)
run(["sgdisk", "-Z", N])
run(["sgdisk", "-n", "1:2048:+256M", "-t", "1:EF00", N])
run(["sgdisk", "-n", "2:0:+4G", "-t", "2:8300", N])
print(run(["sgdisk", "-p", N]).stdout)
run(["dd", "if=" + ESP_IMG, "of=" + N, "bs=512", "seek=2048",
     "conv=notrunc,sparse", "status=none"])
run(["dd", "if=" + P2_IMG, "of=" + N, "bs=512", "seek=526336",
     "conv=notrunc,sparse", "status=none"])
run(["sgdisk", "-v", N])
print("disco N pronto:", N)

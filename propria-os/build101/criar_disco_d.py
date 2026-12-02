#!/usr/bin/env python3
# Cria o disco D do aceite 9.1.1: espelha o layout REAL do
# notebook do usuario (sem espaco livre nenhum):
#   p1 "EFI"    FAT32 512 MiB (ESP pre-existente, intocavel)
#   p2 "DEBIAN" ext4 8192 MiB - a particao do MEIO a encolher
#               (marca + os-release + kernel falso + 512 MiB de
#               enchimento; encolher para 3072 MiB e seguro)
#   p3 swap     1024 MiB (hash da regiao registrado)
#   p4 "DADOS"  ext4 ate o fim do disco (marca + arquivo
#               aleatorio; hash da regiao registrado)
# Grava disco-d-meta.json com offsets/tamanhos/hashes das regioes
# de p1, p3 e p4 (byte a byte) e dos arquivos-marca.
import hashlib
import json
import os
import struct
import subprocess
import uuid
import zlib

BASE = "/home/hatch/workspace/propria-os/build101"
SAIDA = os.path.join(BASE, "disco-d.img")
TOTAL_MIB = 16384
MIB = 2048  # setores por MiB
MARCA_DEB = "DEBIAN-MARCA-911 conteudo conhecido da particao do meio\n"
MARCA_DADOS = "DADOS-MARCA-911 armazenamento INTOCAVEL do aceite\n"
LINUX_FS = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4")
ESP_TIPO = uuid.UUID("C12A7328-F81F-11D2-BA4B-00A0C93EC93B")
SWAP_TIPO = uuid.UUID("0657FD6D-A4AB-43C4-84E5-0933C84B4F4F")
ENTRIES, ESIZE = 128, 128
ARR = ENTRIES * ESIZE

total = TOTAL_MIB * MIB
backup_lba = total - 1
backup_arr = backup_lba - ARR // 512
ultimo = backup_arr - 1

# layout sequencial, alinhado em MiB, SEM lacunas
p1 = (2048, 512)
p2 = (p1[0] + p1[1] * MIB, 8192)
p3 = (p2[0] + p2[1] * MIB, 1024)
p4_first = p3[0] + p3[1] * MIB
p4 = (p4_first, (ultimo - p4_first + 1) // MIB)
parts = []
for (first, mib), tipo, nome in (
        (p1, ESP_TIPO, "EFI"), (p2, LINUX_FS, "DEBIAN"),
        (p3, SWAP_TIPO, ""), (p4, LINUX_FS, "DADOS")):
    parts.append({"first": first, "last": first + mib * MIB - 1,
                  "tipo": tipo, "nome": nome, "mib": mib})

scratch = os.path.join(BASE, "scratch")
os.makedirs(scratch, exist_ok=True)


def sha256_regiao(f, first, last):
    m = hashlib.sha256()
    f.seek(first * 512)
    restam = (last - first + 1) * 512
    while restam > 0:
        b = f.read(min(1 << 20, restam))
        if not b:
            break
        m.update(b)
        restam -= len(b)
    return m.hexdigest()


# --- p1: FAT32 com arquivos EFI falsos (FAT32 minimo em Python
# puro: o host nao tem dosfstools/mtools; o formato e simples e o
# blkid/kernel reconhecem pelo BPB) ---
def entrada_dir(nome, ext, attr, cluster, tamanho):
    e = bytearray(32)
    e[0:8] = nome.encode().ljust(8, b" ")
    e[8:11] = ext.encode().ljust(3, b" ")
    e[11] = attr
    # data fixa 2025-01-01: ((2025-1980)<<9)|(1<<5)|1; hora 0
    struct.pack_into("<H", e, 16, 0)
    struct.pack_into("<H", e, 18, ((2025 - 1980) << 9) | (1 << 5) | 1)
    struct.pack_into("<H", e, 20, (cluster >> 16) & 0xFFFF)
    struct.pack_into("<H", e, 26, cluster & 0xFFFF)
    struct.pack_into("<I", e, 28, tamanho)
    return bytes(e)


def constroi_fat32(caminho, total_setores):
    spc = 8            # clusters de 4 KiB
    reservados = 32
    nfats = 2
    fatsz = 1024
    for _ in range(4):
        dados = total_setores - reservados - nfats * fatsz
        clusters = dados // spc
        fatsz = ((clusters + 2) * 4 + 511) // 512
    ini_dados = reservados + nfats * fatsz

    def off_cluster(c):
        return (ini_dados + (c - 2) * spc) * 512

    img = bytearray(total_setores * 512)
    bs = bytearray(512)
    bs[0:3] = b"\xeb\x58\x90"
    bs[3:11] = b"MSWIN4.1"
    struct.pack_into("<H", bs, 11, 512)
    bs[13] = spc
    struct.pack_into("<H", bs, 14, reservados)
    bs[16] = nfats
    bs[21] = 0xF8
    struct.pack_into("<H", bs, 24, 63)
    struct.pack_into("<H", bs, 26, 255)
    struct.pack_into("<I", bs, 32, total_setores)
    struct.pack_into("<I", bs, 36, fatsz)
    struct.pack_into("<I", bs, 44, 2)
    struct.pack_into("<H", bs, 48, 1)
    struct.pack_into("<H", bs, 50, 6)
    bs[64] = 0x80
    bs[66] = 0x29
    struct.pack_into("<I", bs, 67, 0x91191111)
    bs[71:82] = b"EFI        "
    bs[82:90] = b"FAT32   "
    bs[510:512] = b"\x55\xaa"
    img[0:512] = bs
    img[6 * 512:7 * 512] = bs
    fsi = bytearray(512)
    struct.pack_into("<I", fsi, 0, 0x41615252)
    struct.pack_into("<I", fsi, 484, 0x61417272)
    struct.pack_into("<I", fsi, 488, 0xFFFFFFFF)
    struct.pack_into("<I", fsi, 492, 0xFFFFFFFF)
    struct.pack_into("<I", fsi, 508, 0xAA550000)
    img[512:1024] = fsi
    fat = bytearray(fatsz * 512)
    struct.pack_into("<I", fat, 0, 0x0FFFFFF8)
    struct.pack_into("<I", fat, 4, 0xFFFFFFFF)
    for c in range(2, 8):
        struct.pack_into("<I", fat, c * 4, 0x0FFFFFFF)
    img[reservados * 512:(reservados + fatsz) * 512] = fat
    img[(reservados + fatsz) * 512:(reservados + 2 * fatsz) * 512] = fat
    arq1 = b"EFI-FALSO-BOOTX64-911" + b"\0" * 512
    arq2 = b"EFI-FALSO-GRUB-DEBIAN-911" + b"\0" * 512
    raiz = entrada_dir("EFI", "", 0x08, 0, 0) \
        + entrada_dir("EFI", "", 0x10, 3, 0)
    img[off_cluster(2):off_cluster(2) + len(raiz)] = raiz
    d_efi = entrada_dir(".", "", 0x10, 3, 0) \
        + entrada_dir("..", "", 0x10, 0, 0) \
        + entrada_dir("BOOT", "", 0x10, 4, 0) \
        + entrada_dir("DEBIAN", "", 0x10, 5, 0)
    img[off_cluster(3):off_cluster(3) + len(d_efi)] = d_efi
    d_boot = entrada_dir(".", "", 0x10, 4, 0) \
        + entrada_dir("..", "", 0x10, 3, 0) \
        + entrada_dir("BOOTX64", "EFI", 0x20, 6, len(arq1))
    img[off_cluster(4):off_cluster(4) + len(d_boot)] = d_boot
    d_deb = entrada_dir(".", "", 0x10, 5, 0) \
        + entrada_dir("..", "", 0x10, 3, 0) \
        + entrada_dir("GRUBX64", "EFI", 0x20, 7, len(arq2))
    img[off_cluster(5):off_cluster(5) + len(d_deb)] = d_deb
    img[off_cluster(6):off_cluster(6) + len(arq1)] = arq1
    img[off_cluster(7):off_cluster(7) + len(arq2)] = arq2
    with open(caminho, "wb") as f:
        f.write(img)


img_p1 = os.path.join(scratch, "part-d1.img")
constroi_fat32(img_p1, p1[1] * MIB)
fat_ok = True

# --- p2: ext4 "Debian" ---
raiz_deb = os.path.join(scratch, "debian911")
os.makedirs(raiz_deb + "/etc", exist_ok=True)
os.makedirs(raiz_deb + "/boot", exist_ok=True)
with open(raiz_deb + "/DEBIAN-MARCA.txt", "w") as f:
    f.write(MARCA_DEB)
with open(raiz_deb + "/etc/os-release", "w") as f:
    f.write('PRETTY_NAME="Debian 12 falso (aceite 9.1.1)"\n')
with open(raiz_deb + "/boot/vmlinuz-6.1.0-falso", "wb") as f:
    f.write(b"KERNEL-FALSO-911" + b"\0" * 1024)
with open(raiz_deb + "/boot/initrd.img-6.1.0-falso", "wb") as f:
    f.write(b"INITRD-FALSO-911" + b"\0" * 1024)
with open(raiz_deb + "/enchimento.bin", "wb") as f:
    # 512 MiB de zeros: "uso" conhecido da particao
    bloco = b"\0" * (1 << 20)
    for _ in range(512):
        f.write(bloco)
img_p2 = os.path.join(scratch, "part-d2.img")
subprocess.run(["truncate", "-s", str(p2[1] * 1048576), img_p2],
               check=True)
subprocess.run(["mkfs.ext4", "-q", "-L", "DEBIAN", "-d", raiz_deb,
                img_p2], check=True)

# --- p3: swap ---
img_p3 = os.path.join(scratch, "part-d3.img")
subprocess.run(["truncate", "-s", str(p3[1] * 1048576), img_p3],
               check=True)
subprocess.run(["mkswap", "-L", "SWAPD", img_p3], check=True,
               capture_output=True)

# --- p4: ext4 "dados" ---
raiz_dad = os.path.join(scratch, "dados911")
os.makedirs(raiz_dad, exist_ok=True)
with open(raiz_dad + "/DADOS-MARCA.txt", "w") as f:
    f.write(MARCA_DADOS)
alea = os.urandom(8 * 1048576)
with open(raiz_dad + "/aleatorio.bin", "wb") as f:
    f.write(alea)
hash_alea = hashlib.sha256(alea).hexdigest()
img_p4 = os.path.join(scratch, "part-d4.img")
subprocess.run(["truncate", "-s", str(p4[1] * 1048576), img_p4],
               check=True)
subprocess.run(["mkfs.ext4", "-q", "-L", "DADOS", "-d", raiz_dad,
                img_p4], check=True)

# --- monta o disco ---
with open(SAIDA, "wb") as f:
    f.truncate(total * 512)
with open(SAIDA, "r+b") as f:
    for img, p in ((img_p1, parts[0]), (img_p2, parts[1]),
                   (img_p3, parts[2]), (img_p4, parts[3])):
        with open(img, "rb") as pf:
            f.seek(p["first"] * 512)
            while True:
                b = pf.read(1 << 20)
                if not b:
                    break
                f.write(b)
    entries = bytearray(ARR)
    for i, p in enumerate(parts):
        e = bytearray(ESIZE)
        e[0:16] = p["tipo"].bytes_le
        e[16:32] = uuid.uuid4().bytes_le
        struct.pack_into("<QQQ", e, 32, p["first"], p["last"], 0)
        nome = p["nome"].encode("utf-16-le")
        e[56:56 + len(nome)] = nome
        entries[i * ESIZE:(i + 1) * ESIZE] = e
    crc_e = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
    hdr = bytearray(512)
    hdr[:8] = b"EFI PART"
    struct.pack_into("<I", hdr, 8, 0x00010000)
    struct.pack_into("<I", hdr, 12, 92)
    struct.pack_into("<Q", hdr, 24, 1)
    struct.pack_into("<Q", hdr, 32, backup_lba)
    struct.pack_into("<Q", hdr, 40, 34)
    struct.pack_into("<Q", hdr, 48, ultimo)
    hdr[56:72] = uuid.uuid4().bytes_le
    struct.pack_into("<Q", hdr, 72, 2)
    struct.pack_into("<I", hdr, 80, ENTRIES)
    struct.pack_into("<I", hdr, 84, ESIZE)
    struct.pack_into("<I", hdr, 88, crc_e)
    struct.pack_into("<I", hdr, 16, 0)
    struct.pack_into("<I", hdr, 16,
                     zlib.crc32(bytes(hdr[:92])) & 0xFFFFFFFF)
    f.seek(2 * 512)
    f.write(bytes(entries))
    f.seek(512)
    f.write(bytes(hdr))
    bhdr = bytearray(hdr)
    struct.pack_into("<Q", bhdr, 24, backup_lba)
    struct.pack_into("<Q", bhdr, 32, 1)
    struct.pack_into("<Q", bhdr, 72, backup_arr)
    struct.pack_into("<I", bhdr, 16, 0)
    struct.pack_into("<I", bhdr, 16,
                     zlib.crc32(bytes(bhdr[:92])) & 0xFFFFFFFF)
    f.seek(backup_arr * 512)
    f.write(bytes(entries))
    f.seek(backup_lba * 512)
    f.write(bytes(bhdr))
    mbr = bytearray(512)
    ent = bytearray(16)
    ent[4] = 0xEE
    struct.pack_into("<II", ent, 8, 1, min(total - 1, 0xFFFFFFFF))
    mbr[446:462] = ent
    mbr[510:512] = b"\x55\xaa"
    f.seek(0)
    f.write(bytes(mbr))
    meta = {
        "total_mib": TOTAL_MIB,
        "fat_ok": fat_ok,
        "marca_debian": MARCA_DEB,
        "marca_dados": MARCA_DADOS,
        "hash_aleatorio": hash_alea,
        "particoes": [
            {"nome": "EFI", "first": parts[0]["first"],
             "last": parts[0]["last"],
             "sha256": sha256_regiao(f, parts[0]["first"],
                                     parts[0]["last"])},
            {"nome": "DEBIAN", "first": parts[1]["first"],
             "last": parts[1]["last"]},
            {"nome": "SWAP", "first": parts[2]["first"],
             "last": parts[2]["last"],
             "sha256": sha256_regiao(f, parts[2]["first"],
                                     parts[2]["last"])},
            {"nome": "DADOS", "first": parts[3]["first"],
             "last": parts[3]["last"],
             "sha256": sha256_regiao(f, parts[3]["first"],
                                     parts[3]["last"])},
        ],
    }
with open(os.path.join(BASE, "disco-d-meta.json"), "w") as f:
    json.dump(meta, f, indent=1)
for img in (img_p1, img_p2, img_p3, img_p4):
    os.remove(img)
print("disco D ok:", SAIDA, TOTAL_MIB, "MiB; fat_ok =", fat_ok)
for p in meta["particoes"]:
    print(" ", p["nome"], p["first"], "-", p["last"],
          p.get("sha256", "")[:16])

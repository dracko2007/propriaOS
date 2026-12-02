#!/usr/bin/env python3
# Cria o disco B do aceite: 8 GiB, GPT, UMA particao ext4 de 2 GiB
# ("Debian falso") com /DEBIAN-MARCA.txt de conteudo conhecido e o
# restante do disco LIVRE.
import os
import struct
import subprocess
import uuid
import zlib

SAIDA = "/home/hatch/workspace/propria-os/build101/disco-b.img"
TOTAL_MIB = 8192
PART_MIB = 2048
MARCA = "DEBIAN-FALSO-MARCA-93 conteudo conhecido da particao vizinha\n"
LINUX_FS = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4")
ENTRIES, ESIZE = 128, 128
ARR = ENTRIES * ESIZE

total = TOTAL_MIB * 2048
backup_lba = total - 1
backup_arr = backup_lba - ARR // 512
first = 2048
last = first + PART_MIB * 2048 - 1

raiz = "/home/hatch/workspace/propria-os/build101/scratch/debianfalso"
os.makedirs(raiz + "/etc", exist_ok=True)
with open(raiz + "/DEBIAN-MARCA.txt", "w") as f:
    f.write(MARCA)
with open(raiz + "/etc/os-release", "w") as f:
    f.write('PRETTY_NAME="Debian falso (aceite Etapa 4)"\n')

part = "/home/hatch/workspace/propria-os/build101/scratch/part-b.img"
subprocess.run(["truncate", "-s", str(PART_MIB * 1048576), part], check=True)
subprocess.run(["mkfs.ext4", "-q", "-L", "DEBIAN", "-d", raiz, part],
               check=True)
with open(SAIDA, "wb") as f:
    f.truncate(total * 512)
with open(SAIDA, "r+b") as f:
    with open(part, "rb") as pf:
        f.seek(first * 512)
        while True:
            b = pf.read(1 << 20)
            if not b:
                break
            f.write(b)
    entries = bytearray(ARR)
    e = bytearray(ESIZE)
    e[0:16] = LINUX_FS.bytes_le
    e[16:32] = uuid.uuid4().bytes_le
    struct.pack_into("<QQQ", e, 32, first, last, 0)
    nome = "DEBIAN".encode("utf-16-le")
    e[56:56 + len(nome)] = nome
    entries[0:ESIZE] = e
    crc_e = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
    hdr = bytearray(512)
    hdr[:8] = b"EFI PART"
    struct.pack_into("<I", hdr, 8, 0x00010000)
    struct.pack_into("<I", hdr, 12, 92)
    struct.pack_into("<Q", hdr, 24, 1)
    struct.pack_into("<Q", hdr, 32, backup_lba)
    struct.pack_into("<Q", hdr, 40, 34)
    struct.pack_into("<Q", hdr, 48, backup_lba - ARR // 512 - 1)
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
os.remove(part)
print("disco B ok:", SAIDA, TOTAL_MIB, "MiB; particao Debian",
      PART_MIB, "MiB em", first, "-", last)

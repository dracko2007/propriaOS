#!/usr/bin/env python3
"""Lista recursivamente uma imagem FAT12/16/32 (somente leitura)."""
import struct
import sys

img = open(sys.argv[1], "rb").read()
bps = struct.unpack_from("<H", img, 11)[0]
spc = img[13]
rsvd = struct.unpack_from("<H", img, 14)[0]
nfats = img[16]
root_entries = struct.unpack_from("<H", img, 17)[0]
fatsz16 = struct.unpack_from("<H", img, 22)[0]
fatsz32 = struct.unpack_from("<I", img, 36)[0]
root_cluster = struct.unpack_from("<I", img, 44)[0]
fatsz = fatsz32 or fatsz16
fat_off = rsvd * bps
data_off = (rsvd + nfats * fatsz) * bps + root_entries * 32
is32 = fatsz32 > 0


def cluster_off(c):
    return data_off + (c - 2) * spc * bps


def fat_next(c):
    if is32:
        return struct.unpack_from("<I", img, fat_off + c * 4)[0] & 0x0FFFFFFF
    return struct.unpack_from("<H", img, fat_off + c * 2)[0]


def read_chain(c):
    out = b""
    seen = set()
    while 2 <= c < (0x0FFFFFF8 if is32 else 0xFF8) and c not in seen:
        seen.add(c)
        out += img[cluster_off(c): cluster_off(c) + spc * bps]
        c = fat_next(c)
    return out


def walk(data, prefix):
    lfn = ""
    for i in range(0, len(data) - 31, 32):
        e = data[i: i + 32]
        if e[0] == 0x00:
            break
        if e[0] == 0xE5:
            lfn = ""
            continue
        attr = e[11]
        if attr == 0x0F:  # LFN
            lfn = e[1:11].decode("utf-16le", "ignore") + \
                e[14:26].decode("utf-16le", "ignore") + \
                e[28:32].decode("utf-16le", "ignore") + lfn
            continue
        name83 = e[0:8].decode("ascii", "ignore").strip()
        ext = e[8:11].decode("ascii", "ignore").strip()
        if name83 in (".", ".."):
            lfn = ""
            continue
        nome = lfn.split("\x00")[0] or (name83 + ("." + ext if ext else ""))
        lfn = ""
        clus = (struct.unpack_from("<H", e, 20)[0] << 16) | \
            struct.unpack_from("<H", e, 26)[0]
        size = struct.unpack_from("<I", e, 28)[0]
        path = prefix + "/" + nome
        if attr & 0x10:
            print("DIR ", path)
            walk(read_chain(clus), path)
        else:
            print("FILE", path, size)


if is32:
    walk(read_chain(root_cluster), "")
else:
    root_off = (rsvd + nfats * fatsz) * bps
    walk(img[root_off: root_off + root_entries * 32], "")

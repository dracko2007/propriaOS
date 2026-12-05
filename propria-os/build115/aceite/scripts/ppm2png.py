#!/usr/bin/env python3
"""Converte PPM (P6) em PNG usando so a stdlib (zlib+struct)."""
import struct, sys, zlib

def ler_ppm(path):
    with open(path, "rb") as f:
        magic = f.readline().strip()
        assert magic == b"P6", magic
        line = f.readline()
        while line.startswith(b"#"):
            line = f.readline()
        w, h = map(int, line.split())
        maxv = int(f.readline())
        assert maxv == 255
        data = f.read()
    return w, h, data

def chunk(tipo, dados):
    c = struct.pack(">I", len(dados)) + tipo + dados
    c += struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
    return c

def escrever_png(path, w, h, data):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += data[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)

if __name__ == "__main__":
    w, h, data = ler_ppm(sys.argv[1])
    escrever_png(sys.argv[2], w, h, data)
    nz = sum(1 for i in range(0, len(data), 9973) if data[i] != 0)
    tot = len(data) // 9973 + 1
    print(f"{sys.argv[1]}: {w}x{h}, sampled nonzero {nz}/{tot}")

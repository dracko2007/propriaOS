#!/usr/bin/env python3
# Verificacao de GPT no HOST (primaria + backup): CRCs do
# cabecalho e das entradas, posicao do backup no ultimo LBA,
# particoes (tipo, first, last, nome). Uso:
#   gptcheck.py <imagem>  -> imprime JSON resumido; exit 0 se a
#   GPT estiver integra (CRCs ok, backup consistente).
import json
import struct
import sys
import uuid
import zlib


def ler_gpt(f, total_setores):
    f.seek(512)
    hdr = f.read(512)
    if hdr[:8] != b"EFI PART":
        return None
    hsize = struct.unpack_from("<I", hdr, 12)[0]
    crc_hdr = struct.unpack_from("<I", hdr, 16)[0]
    h = bytearray(hdr[:hsize])
    struct.pack_into("<I", h, 16, 0)
    ok_hdr = (zlib.crc32(bytes(h)) & 0xFFFFFFFF) == crc_hdr
    backup_lba = struct.unpack_from("<Q", hdr, 32)[0]
    last_lba = struct.unpack_from("<Q", hdr, 48)[0]
    arr_lba = struct.unpack_from("<Q", hdr, 72)[0]
    n = struct.unpack_from("<I", hdr, 80)[0]
    esz = struct.unpack_from("<I", hdr, 84)[0]
    crc_arr = struct.unpack_from("<I", hdr, 88)[0]
    f.seek(arr_lba * 512)
    arr = f.read(n * esz)
    ok_arr = (zlib.crc32(arr) & 0xFFFFFFFF) == crc_arr
    parts = []
    for i in range(n):
        e = arr[i * esz:(i + 1) * esz]
        if e[:16] == b"\x00" * 16:
            continue
        tipo = str(uuid.UUID(bytes_le=e[:16]))
        first, last = struct.unpack_from("<QQ", e, 32)
        nome = e[56:128].decode("utf-16-le", "replace").rstrip("\x00")
        parts.append({"tipo": tipo, "first": first, "last": last,
                      "setores": last - first + 1, "nome": nome})
    return {"ok_hdr": ok_hdr, "ok_arr": ok_arr,
            "backup_lba": backup_lba, "last_usable": last_lba,
            "arr_lba": arr_lba, "particoes": parts}


def main():
    img = sys.argv[1]
    import os
    total = os.path.getsize(img) // 512
    with open(img, "rb") as f:
        prim = ler_gpt(f, total)
        if prim is None:
            print(json.dumps({"erro": "sem GPT primaria"}))
            return 1
        # backup: cabecalho no ultimo LBA
        f.seek((total - 1) * 512)
        bhdr = f.read(512)
        ok_b = bhdr[:8] == b"EFI PART"
        barr_lba = None
        ok_barr = False
        if ok_b:
            barr_lba = struct.unpack_from("<Q", bhdr, 72)[0]
            n = struct.unpack_from("<I", bhdr, 80)[0]
            esz = struct.unpack_from("<I", bhdr, 84)[0]
            crc_arr = struct.unpack_from("<I", bhdr, 88)[0]
            f.seek(barr_lba * 512)
            arr = f.read(n * esz)
            ok_barr = (zlib.crc32(arr) & 0xFFFFFFFF) == crc_arr
    integra = (prim["ok_hdr"] and prim["ok_arr"] and ok_b
               and ok_barr and prim["backup_lba"] == total - 1)
    print(json.dumps({"total_setores": total, "primaria": prim,
                      "backup_hdr_ok": ok_b,
                      "backup_arr_ok": ok_barr,
                      "backup_no_ultimo_lba":
                      prim["backup_lba"] == total - 1,
                      "integra": integra}, indent=1))
    return 0 if integra else 1


if __name__ == "__main__":
    sys.exit(main())

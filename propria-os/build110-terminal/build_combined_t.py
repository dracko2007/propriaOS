import os, struct, subprocess, sys, uuid, zlib

ENTRIES = 248
ESIZE = 128
ARR_BYTES = ENTRIES * ESIZE          # 31744 = 62 setores
LINUX_FS = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4")
BASE = "/home/hatch/workspace/propria-os/build110-terminal"

def build(iso, saida, total_mib, fixture="dadosdisco"):
    iso = os.path.join(BASE, iso)
    saida = os.path.join(BASE, saida)
    iso_size = os.path.getsize(iso)
    data_start_mib = iso_size // 1048576 + 2
    data_start_lba = data_start_mib * 2048
    total_sectors = total_mib * 2048
    backup_lba = total_sectors - 1
    backup_arr_lba = backup_lba - ARR_BYTES // 512
    data_last_lba = backup_arr_lba - 1
    dados_bytes = (data_last_lba - data_start_lba + 1) * 512
    part = os.path.join(BASE, "scratch", "part-dados.img")
    subprocess.run(["truncate", "-s", str(dados_bytes), part], check=True)
    subprocess.run(["mkfs.ext4", "-q", "-L", "PROPRIA_DADOS", "-d",
                    os.path.join(BASE, fixture), part], check=True)
    subprocess.run(["cp", iso, saida], check=True)
    subprocess.run(["truncate", "-s", f"{total_mib}M", saida], check=True)
    subprocess.run(["dd", f"if={part}", f"of={saida}", "bs=1M",
                    f"seek={data_start_mib}", "conv=notrunc",
                    "status=none"], check=True)
    os.remove(part)
    with open(saida, "r+b") as f:
        f.seek(512)
        hdr = bytearray(f.read(512))
        hsize = struct.unpack_from("<I", hdr, 12)[0]
        f.seek(2 * 512)
        entries = bytearray(f.read(ARR_BYTES))
        novo = bytearray(ESIZE)
        novo[0:16] = LINUX_FS.bytes_le
        novo[16:32] = uuid.uuid4().bytes_le
        struct.pack_into("<QQQ", novo, 32, data_start_lba, data_last_lba, 0)
        nome = "PROPRIA_DADOS".encode("utf-16-le")
        novo[56:56 + len(nome)] = nome
        for i in range(ENTRIES):
            if entries[i * ESIZE:(i + 1) * ESIZE] == b"\x00" * ESIZE:
                entries[i * ESIZE:(i + 1) * ESIZE] = novo
                break
        crc_e = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
        struct.pack_into("<Q", hdr, 32, backup_lba)
        struct.pack_into("<Q", hdr, 48, data_last_lba)
        struct.pack_into("<I", hdr, 88, crc_e)
        struct.pack_into("<I", hdr, 16, 0)
        struct.pack_into("<I", hdr, 16,
                         zlib.crc32(bytes(hdr[:hsize])) & 0xFFFFFFFF)
        f.seek(2 * 512); f.write(bytes(entries))
        f.seek(512); f.write(bytes(hdr))
        bhdr = bytearray(hdr)
        struct.pack_into("<Q", bhdr, 24, backup_lba)
        struct.pack_into("<Q", bhdr, 32, 1)
        struct.pack_into("<Q", bhdr, 72, backup_arr_lba)
        struct.pack_into("<I", bhdr, 16, 0)
        struct.pack_into("<I", bhdr, 16,
                         zlib.crc32(bytes(bhdr[:hsize])) & 0xFFFFFFFF)
        f.seek(backup_arr_lba * 512); f.write(bytes(entries))
        f.seek(backup_lba * 512); f.write(bytes(bhdr))
        ent = bytearray(16)
        ent[1:4] = b"\xfe\xff\xff"; ent[4] = 0x83; ent[5:8] = b"\xfe\xff\xff"
        struct.pack_into("<II", ent, 8, data_start_lba,
                         data_last_lba - data_start_lba + 1)
        f.seek(446 + 16); f.write(bytes(ent))
    print(saida, "ok - dados:", dados_bytes // 1048576,
          "MiB a partir de", data_start_mib, "MiB; total", total_mib, "MiB")

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else "dadosdisco")

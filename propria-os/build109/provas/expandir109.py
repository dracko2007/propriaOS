#!/usr/bin/env python3
# expandir109.py - prova dinamica do adendo 1 (teto do loop em TODO boot).
# Importa o expandir.py REAL da arvore build109 com stubs injetados:
# ota_comum via sys.modules, achar_particao/tamanho_disco monkeypatched,
# fcntl.ioctl gravador, subprocess.run gravador. Disco = arquivo com
# GPT valida montada a mao. Cenarios:
#   A = particao JA expandida (caminho de "idempotencia"): o
#       LOOP_SET_STATUS64 com o sizelimit da extensao TEM de rodar
#       mesmo assim, antes do resize2fs, e a GPT nao pode mudar.
#   B = particao ainda nao expandida: GPT reescrita + mesmos ioctls.
import os, struct, sys, tempfile, types, zlib

OTA = os.path.expanduser(
    "~/workspace/propria-os/build109/comp-servicos/opt/propria/sistema/ota")
sys.path.insert(0, OTA)

LOGS = []
stub = types.ModuleType("ota_comum")
stub.dados_montados = lambda: True
stub.log = lambda m: LOGS.append(m)
sys.modules["ota_comum"] = stub

import expandir  # noqa: E402  (o modulo real, sob teste)

TOTAL = 200000          # setores de 512
NENT, ESIZE, ELBA = 128, 128, 2
ARR = (NENT * ESIZE + 511) // 512       # 32 setores
BACKUP_LBA = TOTAL - 1
BACKUP_ARR = BACKUP_LBA - ARR
NOVO_ULTIMO = BACKUP_ARR - 1
FIRST = 2048

CHAMADAS = []           # ("ioctl", req) / ("resize", argv)


def montar_gpt(caminho, ultimo):
    with open(caminho, "wb") as f:
        f.write(b"\x00" * TOTAL * 512)
    with open(caminho, "r+b") as f:
        mbr = bytearray(512)
        mbr[446 + 4] = 0xEE
        struct.pack_into("<I", mbr, 446 + 8, 1)
        struct.pack_into("<I", mbr, 446 + 12, TOTAL - 1)
        f.seek(0); f.write(bytes(mbr))
        entries = bytearray(NENT * ESIZE)
        entries[0:16] = b"\x01" * 16                     # type GUID != 0
        struct.pack_into("<QQ", entries, 32, FIRST, ultimo)
        crc_e = zlib.crc32(bytes(entries)) & 0xFFFFFFFF
        hdr = bytearray(512)
        hdr[0:8] = b"EFI PART"
        struct.pack_into("<I", hdr, 12, 92)               # hsize
        struct.pack_into("<Q", hdr, 24, 1)                # current LBA
        struct.pack_into("<Q", hdr, 32, BACKUP_LBA)
        struct.pack_into("<Q", hdr, 48, TOTAL - 34)      # last usable
        struct.pack_into("<Q", hdr, 72, ELBA)
        struct.pack_into("<I", hdr, 80, NENT)
        struct.pack_into("<I", hdr, 84, ESIZE)
        struct.pack_into("<I", hdr, 88, crc_e)
        struct.pack_into("<I", hdr, 16, 0)
        struct.pack_into("<I", hdr, 16,
                         zlib.crc32(bytes(hdr[:92])) & 0xFFFFFFFF)
        f.seek(ELBA * 512); f.write(bytes(entries))
        f.seek(512); f.write(bytes(hdr))


def rodar(ultimo_inicial):
    del CHAMADAS[:]; del LOGS[:]
    d = tempfile.mkdtemp(prefix="exp109-")
    disco = os.path.join(d, "disco.img")
    fonte = os.path.join(d, "devloop0")       # "loop" no nome = caminho loop
    open(fonte, "wb").close()
    montar_gpt(disco, ultimo_inicial)
    antes = open(disco, "rb").read()

    expandir.achar_particao = lambda: (disco, 1, fonte)
    expandir.tamanho_disco = lambda d_: TOTAL * 512

    import fcntl
    ioctl_real = fcntl.ioctl
    sizelimits = []

    def ioctl_falso(fd, req, arg=0, mutate=True):
        CHAMADAS.append(("ioctl", req))
        if req == expandir.LOOP_SET_STATUS64:
            sizelimits.append(struct.unpack_from("<Q", bytes(arg), 32)[0])
        return arg
    fcntl.ioctl = ioctl_falso

    class R:
        returncode = 0; stdout = ""; stderr = ""
    expandir.subprocess = types.SimpleNamespace(
        run=lambda argv, **kw: (CHAMADAS.append(("resize", argv)), R())[1])
    try:
        rc = expandir.expandir()
    finally:
        fcntl.ioctl = ioctl_real
    depois = open(disco, "rb").read()
    return rc, antes, depois, sizelimits


falhas = []
def ok(cond, msg):
    print(("OK   " if cond else "FALHA") + " " + msg)
    if not cond:
        falhas.append(msg)

# ---------- Cenario A: ja expandida ----------
rc, antes, depois, sl = rodar(NOVO_ULTIMO)
tam = (NOVO_ULTIMO - FIRST + 1)
ok(rc == 0, "A: expandir() rc=0")
ok(antes == depois, "A: GPT byte-identica (nenhuma escrita)")
ok(sl == [tam * 512], "A: LOOP_SET_STATUS64 1x com sizelimit=%d bytes "
   "(extensao da particao)" % (tam * 512))
reqs = [c[1] for c in CHAMADAS if c[0] == "ioctl"]
ok(expandir.LOOP_GET_STATUS64 in reqs, "A: GET_STATUS64 precede o SET")
ok(expandir.LOOP_SET_CAPACITY in reqs, "A: LOOP_SET_CAPACITY chamado")
ordem = [c[0] for c in CHAMADAS]
resize = [c[1] for c in CHAMADAS if c[0] == "resize"]
ok(resize and resize[0][2] == "%ds" % tam,
   "A: resize2fs com tamanho explicito %ds" % tam)
idx_set = max(i for i, c in enumerate(CHAMADAS)
              if c[0] == "ioctl" and c[1] == expandir.LOOP_SET_STATUS64)
idx_resize = ordem.index("resize")
ok(idx_set < idx_resize, "A: SET_STATUS64 ANTES do resize2fs")

# ---------- Cenario B: ainda nao expandida ----------
rc, antes, depois, sl = rodar(100000)
ok(rc == 0, "B: expandir() rc=0")
ok(antes != depois, "B: GPT reescrita")
novo_last = struct.unpack_from("<Q", depois, ELBA * 512 + 40)[0]
ok(novo_last == NOVO_ULTIMO, "B: entrada esticada ate %d" % NOVO_ULTIMO)
bhdr = depois[BACKUP_LBA * 512:(BACKUP_LBA + 1) * 512]
ok(bhdr[0:8] == b"EFI PART", "B: cabecalho de backup no fim do disco")
ok(sl == [tam * 512], "B: LOOP_SET_STATUS64 com o mesmo sizelimit")
resize = [c[1] for c in CHAMADAS if c[0] == "resize"]
ok(resize and resize[0][2] == "%ds" % tam,
   "B: resize2fs com tamanho explicito %ds" % tam)

print("RESULTADO: " + ("TUDO OK" if not falhas else
      "FALHAS: %s" % falhas))
sys.exit(1 if falhas else 0)

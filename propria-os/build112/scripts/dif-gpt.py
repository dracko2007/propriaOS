#!/usr/bin/env python3
# Diferencial host da logica GPT do p5b-expandir.propria:
# alimenta o cabecalho+entradas REAIS do disco-prova.img e
# compara (byte a byte) o cabecalho primario remontado e o
# CRC das entradas com a construcao struct/zlib do Python
# (a mesma do expandir.py).
import subprocess
import struct
import sys
import zlib

IMG = "/home/hatch/workspace/propria-os/build112/disco-prova.img"
MOTOR = "/home/hatch/workspace/linguagem-propria/motor-c/propria-c"
MOD = "/home/hatch/workspace/propria-os/build112/comp-servicos/opt/propria/modulos"
PROVAS = "/home/hatch/workspace/propria-os/build112/provas"

with open(IMG, "rb") as f:
    f.seek(512)
    hdr = f.read(512)
    f.seek(2 * 512)
    entries = f.read(32 * 512)
with open("/tmp/gpt-hdr.bin", "wb") as f:
    f.write(hdr)
with open("/tmp/gpt-entries.bin", "wb") as f:
    f.write(entries)

total = 4194304  # 2 GiB
hsize = struct.unpack_from("<I", hdr, 12)[0]
elba = struct.unpack_from("<Q", hdr, 72)[0]
nent, esize = struct.unpack_from("<II", hdr, 80)
arr = (nent * esize + 511) // 512
backup_lba = total - 1
backup_arr = backup_lba - arr
novo_ultimo = backup_arr - 1
primeiro, ultimo = struct.unpack_from("<QQ", entries, 32)

e2 = bytearray(entries[:nent * esize])
struct.pack_into("<Q", e2, 40, novo_ultimo)
crc_e = zlib.crc32(bytes(e2)) & 0xFFFFFFFF
h = bytearray(hdr)
struct.pack_into("<Q", h, 32, backup_lba)
struct.pack_into("<Q", h, 48, novo_ultimo)
struct.pack_into("<I", h, 88, crc_e)
struct.pack_into("<I", h, 16, 0)
struct.pack_into("<I", h, 16, zlib.crc32(bytes(h[:hsize])) & 0xFFFFFFFF)

PROP = r'''
importar "%s/disco.propria"
importar "%s/crc32.propria"
funcao hex(dados, n) {
  seja s = ""
  seja i = 0
  enquanto i < n {
    s = s + sis_hexbyte(sis_byte(dados, i))
    i = i + 1
  }
  retorne s
}
funcao ler_tudo(caminho, n) {
  seja fd = abrir(caminho, "leitura")
  seja d = ler_bytes(fd, n)
  fechar_fd(fd)
  retorne d
}
funcao montar_hdr(base_hdr, hsize, meu_lba, backup, ultimo_usavel, elba_e, crc_ent) {
  seja hh = sis_fatia(base_hdr, 0, 16) + empacotar("<I", 0) + sis_fatia(base_hdr, 20, 4) + empacotar("<Q", meu_lba) + empacotar("<Q", backup) + sis_fatia(base_hdr, 40, 8) + empacotar("<Q", ultimo_usavel) + sis_fatia(base_hdr, 56, 16) + empacotar("<Q", elba_e) + sis_fatia(base_hdr, 80, 8) + empacotar("<I", crc_ent) + sis_fatia(base_hdr, 92, 420)
  seja crc_h = crc32(hh, hsize)
  retorne sis_fatia(hh, 0, 16) + empacotar("<I", crc_h) + sis_fatia(hh, 20, 492)
}
seja hdr = ler_tudo("/tmp/gpt-hdr.bin", 512)
seja entries = ler_tudo("/tmp/gpt-entries.bin", 16384)
seja hsize = desempacotar("<I", hdr, 12)[0]
seja elba = desempacotar("<Q", hdr, 72)[0]
seja novo_ultimo = %d
seja entries2 = sis_fatia(entries, 0, 40) + empacotar("<Q", novo_ultimo) + sis_fatia(entries, 48, 16384 - 48)
seja crc_e = crc32(entries2, 16384)
mostre "CRCE " + crc_e
seja hn = montar_hdr(hdr, hsize, 1, %d, novo_ultimo, elba, crc_e)
mostre "HDR " + hex(hn, 512)
''' % (MOD, PROVAS, novo_ultimo, backup_lba)

prog = "/home/hatch/workspace/propria-os/build112/scripts/.tmp-gpt.propria"
with open(prog, "w") as f:
    f.write(PROP)
r = subprocess.run([MOTOR, prog], capture_output=True, text=True)
if r.returncode != 0:
    print("motor falhou:", r.stderr)
    sys.exit(1)
linhas = r.stdout.strip().split("\n")
crce_pr = int(linhas[0].split(" ")[1])
hdr_pr = bytes.fromhex(linhas[1].split(" ", 1)[1])
print("crc das entradas:", "IDENTICO" if crce_pr == crc_e else
      "DIFERE (%d != %d)" % (crce_pr, crc_e))
print("cabecalho primario:", "IDENTICO" if hdr_pr == bytes(h) else "DIFERE")
ok = crce_pr == crc_e and hdr_pr == bytes(h)
print("DIFERENCIAL GPT:", "PASSOU" if ok else "FALHOU")
sys.exit(0 if ok else 1)

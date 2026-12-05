#!/usr/bin/env python3
# Diferencial build112 x builds 107-109 (host): os buffers que
# a disco.propria monta para o BLKPG e para o loop_info64 tem
# que ser BYTE A BYTE iguais aos que o Python de
# instalar.py/expandir.py monta com struct/ctypes - e a leitura
# do loop_info64 tem que bater com o struct.unpack.
import subprocess
import struct
import sys

MOTOR = "/home/hatch/workspace/linguagem-propria/motor-c/propria-c"
MOD = "/home/hatch/workspace/propria-os/build112/comp-servicos/opt/propria/modulos"


def py_blkpg(op, num, first, last):
    """A construcao EXATA de instalar.py:_blkpg (build113)."""
    part = bytearray(152)
    struct.pack_into("<qq", part, 0, first * 512,
                     (last - first + 1) * 512)
    struct.pack_into("<i", part, 16, num)
    arg = bytearray(24)
    struct.pack_into("<iii", arg, 0, op, 0, 152)
    # bytes 16..24 = ponteiro (fora da comparacao de conteudo)
    return bytes(arg[:16]), bytes(part)


PROP = r'''
importar "%s/disco.propria"
funcao hex(dados, n) {
  seja s = ""
  seja i = 0
  enquanto i < n {
    s = s + sis_hexbyte(sis_byte(dados, i))
    i = i + 1
  }
  retorne s
}
para caso em [[3, 7, 2048, 8388607], [1, 12, 100, 199], [2, 1, 0, 0], [3, 2, 123456789, 234567890]] {
  seja buf = disco_blkpg_buffer(caso[0], caso[1], caso[2], caso[3])
  mostre "ARG " + hex(buf, 16)
  mostre "PART " + hex(sis_fatia(buf, 24, 152), 152)
}
# loop_info64 fabricado: interpretar e remontar o sizelimit
seja bruto = empacotar("<QQQQQIIII64s64s32sQQ", 111, 222, 333, 4096, 555555, 7, 0, 0, 9, "arquivo.img", "", "", 0, 0)
seja st = disco_loop_interpretar(bruto)
mostre "LOOP " + st["device"] + "," + st["inode"] + "," + st["rdevice"] + "," + st["offset"] + "," + st["sizelimit"] + "," + st["numero"] + "," + st["flags"]
seja novo = sis_fatia(bruto, 0, 32) + empacotar("<Q", 999999) + sis_fatia(bruto, 40, 192)
mostre "LOOPNOVO " + hex(novo, 232)
''' % MOD

prog = "/home/hatch/workspace/propria-os/build112/scripts/.tmp-dif.propria"
with open(prog, "w") as f:
    f.write(PROP)
r = subprocess.run([MOTOR, prog], capture_output=True, text=True)
if r.returncode != 0:
    print("motor falhou:", r.stderr)
    sys.exit(1)
linhas = r.stdout.strip().split("\n")

casos = [(3, 7, 2048, 8388607), (1, 12, 100, 199), (2, 1, 0, 0),
         (3, 2, 123456789, 234567890)]
ok = True
for i, (op, num, first, last) in enumerate(casos):
    arg_py, part_py = py_blkpg(op, num, first, last)
    arg_pr = bytes.fromhex(linhas[2 * i].split(" ", 1)[1])
    part_pr = bytes.fromhex(linhas[2 * i + 1].split(" ", 1)[1])
    mesmo = arg_py == arg_pr and part_py == part_pr
    ok = ok and mesmo
    print("BLKPG op=%d num=%d first=%d last=%d: %s" %
          (op, num, first, last, "IDENTICO" if mesmo else "DIFERE"))

loop_linha = linhas[2 * len(casos)]
esperado = "LOOP 111,222,333,4096,555555,7,9"
print("loop_info64 interpretar:", "IDENTICO" if loop_linha == esperado
      else "DIFERE (%s)" % loop_linha)
ok = ok and loop_linha == esperado

# remontagem do sizelimit: python troca offset 32 e compara tudo
bruto = struct.pack("<QQQQQIIII64s64s32sQQ", 111, 222, 333, 4096,
                    555555, 7, 0, 0, 9, b"arquivo.img", b"", b"", 0, 0)
novo_py = bruto[:32] + struct.pack("<Q", 999999) + bruto[40:]
novo_pr = bytes.fromhex(linhas[2 * len(casos) + 1].split(" ", 1)[1])
mesmo = novo_py == novo_pr
print("loop sizelimit remontado:", "IDENTICO" if mesmo else "DIFERE")
ok = ok and mesmo
print("DIFERENCIAL BLKPG/LOOP:", "PASSOU" if ok else "FALHOU")

# --- auditoria dos NUMEROS (a licao da build112: o
# diferencial de buffers nao exercita o numero do ioctl;
# duas constantes nasceram com a conversao decimal errada e
# so o guest viu). Confere cada constante da disco.propria
# contra o _IO/_IOR/_IOW calculado aqui.
import re


def _IO(t, n):
    return (t << 8) | n


def _IOR(t, n, s):
    return (2 << 30) | (s << 16) | (t << 8) | n


ESPERADO = {
    "DISCO_BLKPG": _IO(0x12, 105),
    "DISCO_BLKGETSIZE64": _IOR(0x12, 114, 8),
    "LOOP_SET_CAPACITY": 0x4C07,
    "LOOP_GET_STATUS64": 0x4C05,
    "LOOP_SET_STATUS64": 0x4C04,
    "LOOP_CONFIGURE": 0x4C0A,
}
fonte = open(MOD + "/disco.propria").read()
okn = True
for nome, esp in ESPERADO.items():
    m = re.search(r"seja %s = (\d+)" % nome, fonte)
    valor = int(m.group(1)) if m else -1
    bate = valor == esp
    okn = okn and bate
    print("CONSTANTE %s = %d (esperado %d): %s" %
          (nome, valor, esp, "OK" if bate else "ERRADA"))
print("AUDITORIA DE CONSTANTES:", "PASSOU" if okn else "FALHOU")
sys.exit(0 if (ok and okn) else 1)

#!/usr/bin/env python3
# sim108_inprocess.py - complemento do sim108.py: roda o main()
# do instalar.py NO PROCESSO, com tamanho_disco substituido
# (o sysfs nao tem o disco falso sdz108; num disco real essa
# funcao le /sys/class/block/<disco>/size e funciona). Todo o
# resto e o codigo real: plano, GPT, stubs no PATH.
# Uso: sim108_inprocess.py <dir> <dump:ok|fail> <fsck:N>
import importlib.util, os, struct, sys

TOTAL = 16777216
FIRST, LAST = 2048, 12584959
IMG = "/tmp/sim108-disco.img"
BASE = os.path.dirname(os.path.abspath(__file__))


def last_da_particao(img):
    with open(img, "rb") as f:
        f.seek(2 * 512)
        entries = f.read(128 * 128)
    return struct.unpack_from("<Q", entries, 40)[0]


def main():
    diretorio, dump, fsck = sys.argv[1], sys.argv[2], sys.argv[3]
    spec = importlib.util.spec_from_file_location(
        "instalar_sob_teste", os.path.join(diretorio, "instalar.py"))
    instalar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(instalar)
    instalar.tamanho_disco = lambda dev: TOTAL
    if os.path.exists(IMG):
        os.remove(IMG)
    with open(IMG, "wb") as f:
        f.truncate(TOTAL * 512)
    if os.path.lexists("/dev/sdz108"):
        os.remove("/dev/sdz108")
    os.symlink(IMG, "/dev/sdz108")
    gpt = instalar.gpt_novo("/dev/sdz108")
    instalar.gpt_adicionar(gpt, instalar.TIPO_LINUX, FIRST, LAST,
                           "vitima")
    instalar.escrever_gpt("/dev/sdz108", gpt)
    last_antes = last_da_particao(IMG)

    plano = "/tmp/sim108-plano.txt"
    senha = "/tmp/sim108-senha.txt"
    status = "/tmp/sim108-status.txt"
    with open(senha, "w") as f:
        f.write("senha-de-teste\n")
    with open(plano, "w") as f:
        f.write("disco=sdz108\nmodo=encolher\n"
                "particao_encolher=sdz108p1\nencolher_para_mib=1024\n"
                "firmware=bios\nconfirmar_destruicao=INSTALAR\n"
                "confirmacao=sdz108\narquivo_senha=%s\n"
                "status=%s\n" % (senha, status))
    os.environ["PATH"] = os.path.join(BASE, "stubs") + ":" + \
        os.environ["PATH"]
    os.environ["STUB_DUMP"] = dump
    os.environ["STUB_FSCK"] = fsck
    sys.argv = ["instalar.py", plano]
    try:
        rc = instalar.main()
    except Exception as e:
        rc = "excecao: %r" % e
    st = open(status).read().strip() if os.path.exists(status) else ""
    last_depois = last_da_particao(IMG)
    print("dump=%s fsck=%s: rc=%s | last antes=%d depois=%d | %s"
          % (dump, fsck, rc, last_antes, last_depois,
             "GPT INTACTA" if last_depois == last_antes
             else "GPT ESCRITA"))
    print("   status: %s" % st[:180])
    os.remove("/dev/sdz108")


if __name__ == "__main__":
    main()

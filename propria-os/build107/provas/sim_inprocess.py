#!/usr/bin/env python3
# sim_inprocess.py - complemento da sim_instalador.py: roda o
# main() do instalar.py NO PROCESSO, com tamanho_disco
# substituido (o sysfs nao tem o disco falso sdz107; num disco
# real essa funcao le /sys/class/block/<disco>/size e funciona).
# Todo o resto e o codigo real: plano, GPT, stubs no PATH.
# Uso: sim_inprocess.py <dir> <A|C>   (A=dumpe2fs falha, C=tudo ok)
import importlib.util, os, struct, subprocess, sys

TOTAL = 16777216
FIRST, LAST = 2048, 12584959
IMG = "/tmp/sim107-disco.img"
BASE = os.path.dirname(os.path.abspath(__file__))


def last_da_particao(img):
    with open(img, "rb") as f:
        f.seek(2 * 512)
        entries = f.read(128 * 128)
    return struct.unpack_from("<Q", entries, 40)[0]


def main():
    diretorio, cenario = sys.argv[1], sys.argv[2]
    spec = importlib.util.spec_from_file_location(
        "instalar_sob_teste", os.path.join(diretorio, "instalar.py"))
    instalar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(instalar)
    instalar.tamanho_disco = lambda dev: TOTAL
    if os.path.exists(IMG):
        os.remove(IMG)
    with open(IMG, "wb") as f:
        f.truncate(TOTAL * 512)
    if os.path.lexists("/dev/sdz107"):
        os.remove("/dev/sdz107")
    os.symlink(IMG, "/dev/sdz107")
    gpt = instalar.gpt_novo("/dev/sdz107")
    instalar.gpt_adicionar(gpt, instalar.TIPO_LINUX, FIRST, LAST,
                           "vitima")
    instalar.escrever_gpt("/dev/sdz107", gpt)
    last_antes = last_da_particao(IMG)

    plano = "/tmp/sim107-plano.txt"
    senha = "/tmp/sim107-senha.txt"
    status = "/tmp/sim107-status.txt"
    with open(senha, "w") as f:
        f.write("senha-de-teste\n")
    with open(plano, "w") as f:
        f.write("disco=sdz107\nmodo=encolher\n"
                "particao_encolher=sdz107p1\nencolher_para_mib=1024\n"
                "firmware=bios\nconfirmar_destruicao=INSTALAR\n"
                "confirmacao=sdz107\narquivo_senha=%s\n"
                "status=%s\n" % (senha, status))
    os.environ["PATH"] = os.path.join(BASE, "stubs") + ":" + \
        os.environ["PATH"]
    os.environ["STUB_DUMP"] = "fail" if cenario == "A" else "ok"
    os.environ["STUB_FSCK"] = "0"
    sys.argv = ["instalar.py", plano]
    rc = instalar.main()
    st = open(status).read().strip() if os.path.exists(status) else ""
    last_depois = last_da_particao(IMG)
    print("cenario %s: rc=%s | last antes=%d depois=%d | status: %s"
          % (cenario, rc, last_antes, last_depois, st))
    os.remove("/dev/sdz107")


if __name__ == "__main__":
    main()

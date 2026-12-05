#!/usr/bin/env python3
# sim108.py - prova do C2 (build107) + aperto D (build108).
#
# Monta uma imagem GPT esparsa de 8 GiB com UMA particao ext de
# 6 GiB (first=2048, last=12584959) usando o PROPRIO codigo GPT
# do instalar.py sob teste, expoe como /dev/sdz107 (symlink) e
# roda o main() real com stubs no PATH (dumpe2fs/e2fsck/
# resize2fs/blkid/partprobe/mkfs/mount). O plano pede encolher
# para 1024 MiB. Cenarios:
#   A) dumpe2fs FALHA   -> codigo NOVO: aborta, GPT intacta.
#                         codigo VELHO (9.1.2): escreve entrada
#                         GPT VAZIA (last=2047 < first=2048).
#   B) e2fsck rc=8      -> codigo NOVO: aborta, GPT intacta.
#   C) tudo ok          -> codigo NOVO: GPT escrita com o novo
#                         last calculado (2101247); a simulacao
#                         morre DEPOIS, no mount stub (esperado).
# Uso: sim_instalador.py <dir-do-instalar.py> <rotulo>
import hashlib, importlib.util, os, struct, subprocess, sys

TOTAL = 16777216          # setores de 512B (8 GiB)
FIRST, LAST = 2048, 12584959   # particao "vitima" de 6 GiB
STUBS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stubs")
IMG = "/tmp/sim107-disco.img"


def regioes_gpt(img):
    with open(img, "rb") as f:
        ini = f.read(34 * 512)
        f.seek((TOTAL - 33) * 512)
        fim = f.read(33 * 512)
    return hashlib.sha256(ini + fim).hexdigest()


def last_da_particao(img):
    with open(img, "rb") as f:
        f.seek(2 * 512)
        entries = f.read(128 * 128)
    return struct.unpack_from("<Q", entries, 40)[0]


def montar_imagem(instalar):
    if os.path.exists(IMG):
        os.remove(IMG)
    with open(IMG, "wb") as f:
        f.truncate(TOTAL * 512)
    gpt = instalar.gpt_novo("/dev/sdz107")
    instalar.gpt_adicionar(gpt, instalar.TIPO_LINUX, FIRST, LAST,
                           "vitima")
    instalar.escrever_gpt("/dev/sdz107", gpt)


def rodar(instalar_path, stub_dump, stub_fsck):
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
    env = dict(os.environ)
    env["PATH"] = STUBS + ":" + env["PATH"]
    env["STUB_DUMP"] = stub_dump
    env["STUB_FSCK"] = stub_fsck
    r = subprocess.run([sys.executable, instalar_path, plano],
                       capture_output=True, text=True, env=env,
                       timeout=120)
    st = ""
    if os.path.exists(status):
        st = open(status).read()
    return r, st


def main():
    diretorio, rotulo = sys.argv[1], sys.argv[2]
    spec = importlib.util.spec_from_file_location(
        "instalar_sob_teste", os.path.join(diretorio, "instalar.py"))
    instalar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(instalar)
    # So para CRIAR a imagem: o sysfs nao tem o disco falso.
    # O processo testado (subprocess, arquivo real) nao usa
    # este patch - la dentro, ler_gpt le a GPT pronta do disco.
    instalar.tamanho_disco = lambda dev: TOTAL
    if os.path.lexists("/dev/sdz107"):
        os.remove("/dev/sdz107")
    os.symlink(IMG, "/dev/sdz107")
    alvo = os.path.join(diretorio, "instalar.py")
    resultados = []

    # --- Cenario A: dumpe2fs falhando ---
    montar_imagem(instalar)
    antes = regioes_gpt(IMG)
    r, st = rodar(alvo, "fail", "0")
    depois = regioes_gpt(IMG)
    last = last_da_particao(IMG)
    resultados.append(("A dumpe2fs-falha", r.returncode, st.strip(),
                       "GPT intacta" if antes == depois
                       else "GPT ALTERADA (last=%d)" % last))

    # --- Cenario B: e2fsck com erro (rc=8) ---
    montar_imagem(instalar)
    antes = regioes_gpt(IMG)
    r, st = rodar(alvo, "ok", "8")
    depois = regioes_gpt(IMG)
    last = last_da_particao(IMG)
    resultados.append(("B e2fsck-rc8", r.returncode, st.strip(),
                       "GPT intacta" if antes == depois
                       else "GPT ALTERADA (last=%d)" % last))

    # --- Cenario D: e2fsck rc=2 (build108: deve abortar) ---
    montar_imagem(instalar)
    antes = regioes_gpt(IMG)
    r, st = rodar(alvo, "ok", "2")
    depois = regioes_gpt(IMG)
    last = last_da_particao(IMG)
    resultados.append(("D e2fsck-rc2", r.returncode, st.strip(),
                       "GPT intacta" if antes == depois
                       else "GPT ALTERADA (last=%d)" % last))

    # --- Cenario C: tudo ok ---
    montar_imagem(instalar)
    antes = regioes_gpt(IMG)
    r, st = rodar(alvo, "ok", "0")
    depois = regioes_gpt(IMG)
    last = last_da_particao(IMG)
    resultados.append(("C tudo-ok", r.returncode, st.strip(),
                       "GPT escrita (last=%d)" % last
                       if antes != depois else "GPT intacta"))

    print("=== %s ===" % rotulo)
    for nome, rc, st, gpt in resultados:
        print("[%s] rc=%s | status final: %s | %s" % (nome, rc, st, gpt))
    os.remove("/dev/sdz107")


if __name__ == "__main__":
    main()

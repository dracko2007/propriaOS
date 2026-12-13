#!/usr/bin/env python3
# Prova (a) da frente C: roda o componentes.py REAL corrigido sobre
# uma fixture e confere o sombreamento incremental:
#   1o boot copia tudo; 2o boot copia 0 (so stat); arquivo com
#   tamanho ou mtime alterado e copiado; removidos.txt apaga o alvo;
#   log por componente com copiados/pulados/tempo no ota.log.
# O unico ponto simulado e dados_montados() (a fixture nao e um
# mountpoint) e o redirecionamento da raiz "/" para a raiz fixture
# (via os.path.join interceptado so para o primeiro arg "/").
import importlib.util
import os
import re
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ_WS = os.path.abspath(os.path.join(AQUI, "..", "..", ".."))
ALVOS = {
    "build142/comp-servicos": os.path.join(
        RAIZ_WS, "build142", "comp-servicos", "opt", "propria",
        "sistema", "ota", "componentes.py"),
    "overlay (imagem)": os.path.join(
        RAIZ_WS, "overlay", "opt", "propria", "sistema", "ota",
        "componentes.py"),
}
OTA_COMUM = os.path.join(RAIZ_WS, "overlay", "opt", "propria",
                         "sistema", "ota", "ota_comum.py")

FALHAS = []


def confere(cond, msg):
    print(("  ok: " if cond else "  FALHA: ") + msg)
    if not cond:
        FALHAS.append(msg)


def rodar(alvo_nome, alvo_path, com_removidos):
    print("== componentes.py de %s ==" % alvo_nome)
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="prova-comp-"))
    staging = os.path.join(tmp, "staging")
    dados = os.path.join(tmp, "dados")
    raiz = os.path.join(tmp, "raiz")
    os.makedirs(staging)
    os.makedirs(os.path.join(dados, ".sistema", "componentes", "teste"))
    os.makedirs(raiz)
    shutil.copy2(alvo_path, os.path.join(staging, "componentes.py"))
    shutil.copy2(OTA_COMUM, os.path.join(staging, "ota_comum.py"))

    base = os.path.join(dados, ".sistema", "componentes", "teste")
    arquivos = {
        "etc/local.d/00-dados.start": "#!/bin/sh\necho dados\n",
        "opt/propria/sistema/marca-boot.sh": "#!/bin/sh\n# marcas\n",
        "opt/propria/sistema/ota/componentes.py": "# copia de si\n",
    }
    mt = 1_700_000_000_000_000_000
    for rel, conteudo in arquivos.items():
        p = os.path.join(base, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(conteudo)
        os.utime(p, ns=(mt, mt))
    with open(os.path.join(base, "versao.txt"), "w") as f:
        f.write("9.9.9\n")
    if com_removidos:
        with open(os.path.join(base, "removidos.txt"), "w") as f:
            f.write("# aposentar\netc/local.d/obsoleto.start\n")
        obsoleto = os.path.join(raiz, "etc", "local.d",
                                "obsoleto.start")
        os.makedirs(os.path.dirname(obsoleto), exist_ok=True)
        with open(obsoleto, "w") as f:
            f.write("#!/bin/sh\n# velho\n")

    sys.path.insert(0, staging)
    import ota_comum
    ota_comum.DADOS = dados
    ota_comum.SIS = os.path.join(dados, ".sistema")
    ota_comum.COMPONENTES = os.path.join(dados, ".sistema",
                                         "componentes")
    ota_comum.LOG = os.path.join(dados, ".sistema", "ota.log")

    spec = importlib.util.spec_from_file_location(
        "componentes_prova", os.path.join(staging, "componentes.py"))
    comp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(comp)
    comp.dados_montados = lambda: True  # unico ponto simulado

    join_real = os.path.join

    def join_falso(a, *resto):
        # Intercepta so as chamadas do proprio componentes.py:
        # join("/", "<rel com diretorio>") -> join(raiz, rel).
        # As chamadas internas do os.path.realpath sao join("/",
        # componente) sem "/" no segundo argumento e passam
        # intactas (senao o realpath do removidos quebra).
        if a == "/" and len(resto) == 1 and "/" in resto[0]:
            a = raiz
        return join_real(a, *resto)

    def executar():
        os.path.join = join_falso
        try:
            return comp.main()
        finally:
            os.path.join = join_real

    def linhas_boot_tempos():
        with open(ota_comum.LOG) as f:
            return [l for l in f if "boot-tempos: componentes/" in l]

    def placar(linha):
        m = re.search(r"copiados (\d+), pulados (\d+)", linha)
        return (int(m.group(1)), int(m.group(2))) if m else None

    # --- boot 1: copia tudo
    confere(executar() == 0, "boot 1 retorna 0")
    for rel, conteudo in arquivos.items():
        d = os.path.join(raiz, rel)
        confere(os.path.isfile(d) and open(d).read() == conteudo,
                "boot 1 copiou %s com o conteudo certo" % rel)
        confere(os.stat(d).st_mtime_ns ==
                os.stat(os.path.join(base, rel)).st_mtime_ns,
                "boot 1 preservou o mtime de %s (copy2)" % rel)
    ls = linhas_boot_tempos()
    confere(len(ls) == 1 and placar(ls[-1]) == (3, 0),
            "boot 1 loga copiados 3, pulados 0: %s"
            % (ls[-1].strip() if ls else "SEM LINHA"))
    confere(bool(ls) and "levou" in ls[-1] and "uptime" in ls[-1],
            "boot 1 loga o tempo do componente")
    if com_removidos:
        confere(not os.path.exists(obsoleto),
                "removidos.txt apagou etc/local.d/obsoleto.start")

    # --- boot 2: copia 0, so stat
    confere(executar() == 0, "boot 2 retorna 0")
    ls = linhas_boot_tempos()
    confere(placar(ls[-1]) == (0, 3),
            "boot 2 loga copiados 0, pulados 3: %s" % ls[-1].strip())

    # --- boot 3: um arquivo muda o mtime, outro muda o tamanho
    p1 = os.path.join(base, "etc/local.d/00-dados.start")
    os.utime(p1, ns=(mt + 5_000_000_000, mt + 5_000_000_000))
    p2 = os.path.join(base, "opt/propria/sistema/marca-boot.sh")
    with open(p2, "a") as f:
        f.write("# mudou o tamanho\n")
    confere(executar() == 0, "boot 3 retorna 0")
    ls = linhas_boot_tempos()
    confere(placar(ls[-1]) == (2, 1),
            "boot 3 loga copiados 2, pulados 1: %s" % ls[-1].strip())
    confere(open(os.path.join(raiz, "opt/propria/sistema/"
                              "marca-boot.sh")).read().endswith(
                                  "# mudou o tamanho\n"),
            "boot 3 trouxe o conteudo novo do arquivo alterado")
    shutil.rmtree(tmp)
    print()


for nome, path in ALVOS.items():
    rodar(nome, path, com_removidos=(nome.startswith("build142")))

if FALHAS:
    print("PROVA (a) FALHOU: %d item(ns)" % len(FALHAS))
    sys.exit(1)
print("PROVA (a) PASSOU")

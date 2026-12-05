#!/usr/bin/env python3
# PORTA B (pre-cozimento, HARD FAIL): identidade componente x overlay.
#   1. versao.txt do registro == versao esperada de cada componente;
#   2. registro embutido (ovl110/opt/propria/componentes/<c>) ==
#      arvore-fonte editada (comp-edit/<c>): arquivos e symlinks,
#      sem faltas nem sobras;
#   3. caminhos reais: todo arquivo/symlink da arvore-fonte (menos
#      versao.txt) existe em ovl110/<path> com hash/destino igual;
#   4. fundacao nos caminhos reais == arvore do servicos 9.4.5
#      (00-dados.start, 03-expandir.start, expandir.py,
#      componentes.py, instalar.py) + BLKPG = 0x1269 nas duas
#      copias e nenhuma atribuicao da constante errada;
#   5. comp/ (pristino) x comp-edit/: diferem SOMENTE nos 3
#      arquivos de literais de release documentados.
# Qualquer divergencia: exit 1 (o cozimento NAO prossegue).
import hashlib
import os
import sys

B110 = "/home/hatch/workspace/propria-os/build110"
OVL = os.path.join(B110, "ovl110")
COMP = os.path.join(B110, "comp")
EDIT = os.path.join(B110, "comp-edit")
ESPERADO = {"motor": "9.6", "desktop": "9.4.1", "apps": "9.3.5",
            "shell": "9.5.7", "servicos": "9.4.6"}
EDITADOS = {"shell/opt/propria/sistema/propria_os.propria",
            "apps/opt/propria/apps/instalador.propria",
            "servicos/opt/propria/sistema/instalador/instalar.py"}
# divergencias permitidas entre a arvore pristina (comp/, dos
# tarballs de origem) e a embutida (comp-edit/): os literais de
# release (EDITADOS) + as correcoes da Porta A com bump
# (desktop_sessao.propria, nextcloud-setup.sh e os versao.txt
# dos dois componentes corrigidos)
PERMITIDOS = {
    "motor": set(),
    "desktop": {"versao.txt",
                "opt/propria/apps/desktop_sessao.propria"},
    "apps": {"opt/propria/apps/instalador.propria"},
    "shell": {"opt/propria/sistema/propria_os.propria"},
    "servicos": {"versao.txt",
                 "opt/propria/sistema/instalador/instalar.py",
                 "opt/propria/sistema/server/nextcloud-setup.sh"},
}
FUNDACAO = ["etc/local.d/00-dados.start",
            "etc/local.d/03-expandir.start",
            "opt/propria/sistema/ota/expandir.py",
            "opt/propria/sistema/ota/componentes.py",
            "opt/propria/sistema/instalador/instalar.py"]
falhas = []


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def arvore(raiz):
    """rel -> ('f', sha) | ('l', destino)"""
    out = {}
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames.sort()
        for nome in sorted(dirnames + filenames):
            full = os.path.join(dirpath, nome)
            rel = os.path.relpath(full, raiz)
            if os.path.islink(full):
                out[rel] = ("l", os.readlink(full))
            elif os.path.isfile(full):
                out[rel] = ("f", sha(full))
    return out


def compara(nome, a, b):
    """a e b: dicts de arvore(). Registra divergencias."""
    for rel in sorted(set(a) | set(b)):
        if rel not in a:
            falhas.append("%s: %s so em B" % (nome, rel))
        elif rel not in b:
            falhas.append("%s: %s so em A" % (nome, rel))
        elif a[rel] != b[rel]:
            falhas.append("%s: %s DIVERGE" % (nome, rel))


for c, vesp in ESPERADO.items():
    reg = os.path.join(OVL, "opt/propria/componentes", c)
    with open(os.path.join(reg, "versao.txt")) as f:
        v = f.read().strip()
    if v != vesp:
        falhas.append("%s: versao.txt do registro = %s (esperado %s)"
                      % (c, v, vesp))
    a_reg = arvore(reg)
    a_edit = arvore(os.path.join(EDIT, c))
    compara("%s registro x fonte" % c, a_reg, a_edit)
    # caminhos reais
    for rel, val in a_edit.items():
        if rel == "versao.txt":
            continue
        real = os.path.join(OVL, rel)
        if not os.path.lexists(real):
            falhas.append("%s: caminho real AUSENTE: %s" % (c, rel))
        elif val[0] == "l":
            if not os.path.islink(real) or os.readlink(real) != val[1]:
                falhas.append("%s: symlink real DIVERGE: %s"
                              % (c, rel))
        elif sha(real) != val[1]:
            falhas.append("%s: caminho real DIVERGE: %s" % (c, rel))
    print("%s %s: registro=%d entradas, identidade OK ate aqui"
          % (c, vesp, len(a_reg)), flush=True)

for rel in FUNDACAO:
    real = os.path.join(OVL, rel)
    fonte = os.path.join(EDIT, "servicos", rel)
    if sha(real) != sha(fonte):
        falhas.append("fundacao DIVERGE do servicos 9.4.6: %s" % rel)
print("fundacao: 5 arquivos conferidos contra o servicos 9.4.6")

for rel in ("opt/propria/sistema/instalador/instalar.py",
            "opt/propria/sistema/ota/expandir.py"):
    with open(os.path.join(OVL, rel), encoding="utf-8") as f:
        txt = f.read()
    if "BLKPG = 0x1269" not in txt:
        falhas.append("%s: BLKPG = 0x1269 NAO encontrado" % rel)
    if "BLKPG = 0x40181269" in txt or \
            "(1 << 30) | (24 << 16) | (0x12 << 8) | 105" in txt:
        falhas.append("%s: constante BLKPG ERRADA presente" % rel)
print("BLKPG: 0x1269 nas duas copias; constante errada ausente")

dif = []
for c in ESPERADO:
    a = arvore(os.path.join(COMP, c))
    b = arvore(os.path.join(EDIT, c))
    for rel in sorted(set(a) | set(b)):
        if a.get(rel) != b.get(rel):
            dif.append("%s/%s" % (c, rel))
            if rel not in PERMITIDOS[c]:
                falhas.append("pristino x editado: divergencia NAO "
                              "documentada em %s/%s" % (c, rel))
print("pristino x editado: diferem so em %s" % dif)

if falhas:
    print("\nPORTA B: FALHOU (%d divergencias)" % len(falhas))
    for f in falhas[:60]:
        print("  -", f)
    sys.exit(1)
print("\nPORTA B: PASSOU - identidade componente x overlay total")

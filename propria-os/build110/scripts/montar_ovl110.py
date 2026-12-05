#!/usr/bin/env python3
# Monta o ovl110 (overlay da ISO 9.1.3) a partir do ovl104 (9.1.2):
#   1. copia ovl104 -> build110/ovl110 (base intocada);
#   2. comp-edit/ = copias editaveis das arvores dos componentes
#      finais, com os literais de release aplicados (9.1.3);
#   3. registro (opt/propria/componentes/<c>) substituido pela
#      arvore editada, VERBATIM;
#   4. arvore editada (sem versao.txt) sobreposta nos caminhos
#      reais do ovl110.
# Literais de release (unicos desvios das arvores pristinas,
# aplicados identicos no registro e nos caminhos reais - mesmo
# procedimento do build104, que so trocou 3 literais do shell):
#   shell  propria_os.propria: "Propria OS 9.1" -> "9.1.3" (ajuda,
#          banner) e "motor Propria 9.4" -> "motor Propria 9.6";
#   apps   instalador.propria: titulo e rotulo de boas-vindas
#          "9.1.2" -> "9.1.3" (texto visivel ao usuario);
#   servicos instalar.py: menuentry do GRUB "Propria OS 9.1.2"
#          -> "Propria OS 9.1.3" (visivel no boot do instalado).
# Comentarios historicos ("9.1.2: ...") NAO sao literais de
# release e ficam como estao nas arvores.
import os
import shutil
import subprocess
import sys

B110 = "/home/hatch/workspace/propria-os/build110"
OVL104 = "/home/hatch/workspace/propria-os/build104/ovl104"
OVL110 = os.path.join(B110, "ovl110")
COMP = os.path.join(B110, "comp")
FIX = os.path.join(B110, "comp-fix")
EDIT = os.path.join(B110, "comp-edit")
COMPS = ["motor", "desktop", "apps", "shell", "servicos"]
# fonte de cada componente: as pristinas de comp/, exceto as
# corrigidas na Porta A (comp-fix/: desktop 9.4.1, servicos 9.4.6)
FONTE = {"motor": COMP, "desktop": FIX, "apps": COMP,
         "shell": COMP, "servicos": FIX}

EDITS = [
    ("shell/opt/propria/sistema/propria_os.propria",
     [("Propria OS 9.1 - ajuda", "Propria OS 9.1.3 - ajuda", 1),
      ("   Propria OS 9.1\"\n", "   Propria OS 9.1.3\"\n", 1),
      ("Propria OS 9.1 - motor Propria 9.4 (nativo em C)",
       "Propria OS 9.1.3 - motor Propria 9.6 (nativo em C)", 1)]),
    ("apps/opt/propria/apps/instalador.propria",
     [("# Instalador grafico do Propria OS 9.1.2",
       "# Instalador grafico do Propria OS 9.1.3", 1),
      ("Bem-vindo ao instalador do Propria OS 9.1.2",
       "Bem-vindo ao instalador do Propria OS 9.1.3", 1)]),
    ("servicos/opt/propria/sistema/instalador/instalar.py",
     [("menuentry \\\"Propria OS 9.1.2\\\"",
       "menuentry \\\"Propria OS 9.1.3\\\"", 1)]),
]


def run(cmd):
    subprocess.run(cmd, shell=True, check=True)


def main():
    if os.path.exists(OVL110):
        print("ovl110 ja existe - removendo")
        run("rm -rf %s" % OVL110)
    if os.path.exists(EDIT):
        run("rm -rf %s" % EDIT)
    print("1) copiando ovl104 -> ovl110 ...", flush=True)
    run("cp -a --no-preserve=ownership %s %s" % (OVL104, OVL110))
    print("2) comp-edit a partir das fontes ...", flush=True)
    os.makedirs(EDIT)
    for c in COMPS:
        run("cp -a --no-preserve=ownership %s %s"
            % (os.path.join(FONTE[c], c), os.path.join(EDIT, c)))
    for rel, subs in EDITS:
        p = os.path.join(EDIT, rel)
        with open(p, encoding="utf-8") as f:
            txt = f.read()
        for old, new, n in subs:
            c = txt.count(old)
            assert c == n, "%s: %r aparece %d vezes (esperado %d)" \
                % (rel, old, c, n)
            txt = txt.replace(old, new)
        with open(p, "w", encoding="utf-8") as f:
            f.write(txt)
        print("   editado:", rel)
    for c in COMPS:
        reg = os.path.join(OVL110, "opt/propria/componentes", c)
        print("3) componente %s: registro + caminhos reais" % c,
              flush=True)
        run("rm -rf %s" % reg)
        run("cp -a --no-preserve=ownership %s %s"
            % (os.path.join(EDIT, c), reg))
        # overlay nos caminhos reais (tudo menos versao.txt)
        src = os.path.join(EDIT, c)
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames.sort()
            rel = os.path.relpath(dirpath, src)
            for nome in sorted(dirnames + filenames):
                if rel == "." and nome == "versao.txt":
                    continue
                s = os.path.join(dirpath, nome)
                d = os.path.join(OVL110, rel, nome) \
                    if rel != "." else os.path.join(OVL110, nome)
                if os.path.islink(s):
                    if os.path.lexists(d):
                        os.remove(d)
                    os.symlink(os.readlink(s), d)
                elif os.path.isdir(s):
                    os.makedirs(d, exist_ok=True)
                    shutil.copystat(s, d)
                else:
                    shutil.copy2(s, d)
    print("4) starters em /etc/local.d do ovl110:")
    ld = os.path.join(OVL110, "etc/local.d")
    for n in sorted(os.listdir(ld)):
        print("   ", n)
    print("MONTAGEM OK")


if __name__ == "__main__":
    main()

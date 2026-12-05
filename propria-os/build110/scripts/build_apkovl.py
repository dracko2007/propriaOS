#!/usr/bin/env python3
# Constroi o apkovl da 9.1 a partir de ovl91/, herdando uid/gid/mode
# do apkovl original da 9.0 para cada caminho conhecido (duas etapas
# logicas: 1. coleta de metadados do tar original; 2. escrita do tar
# novo com os mesmos metadados - unix_chkpwd fica 0/42 rwxr-sr-x).
# Arquivos novos: root/nogroup (0/65534), 755 se executavel, senao 644.
# Uso: build_apkovl.py <tar-original> <dir-overlay> <saida.tar.gz>
import os
import sys
import tarfile

orig, raiz, saida = sys.argv[1], sys.argv[2], sys.argv[3]
meta = {}
with tarfile.open(orig, "r:gz") as t:
    for m in t.getmembers():
        nome = m.name[2:] if m.name.startswith("./") else m.name
        meta[nome] = (m.uid, m.gid, m.mode)

with tarfile.open(saida, "w:gz", compresslevel=6) as out:
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames.sort()
        for nome in sorted(dirnames + filenames):
            full = os.path.join(dirpath, nome)
            rel = os.path.relpath(full, raiz)
            st = os.lstat(full)
            ti = tarfile.TarInfo("./" + rel)
            uid, gid, mode = meta.get(rel, (0, 65534, None))
            ti.uid, ti.gid = uid, gid
            ti.uname, ti.gname = "", ""
            ti.mtime = int(st.st_mtime)
            if os.path.islink(full):
                ti.type = tarfile.SYMTYPE
                ti.linkname = os.readlink(full)
                ti.mode = 0o777
                out.addfile(ti)
            elif os.path.isdir(full):
                ti.type = tarfile.DIRTYPE
                ti.mode = mode if mode is not None else 0o755
                out.addfile(ti)
            else:
                ti.type = tarfile.REGTYPE
                ti.size = st.st_size
                if mode is not None:
                    ti.mode = mode
                else:
                    ti.mode = 0o755 if (st.st_mode & 0o111) else 0o644
                with open(full, "rb") as f:
                    out.addfile(ti, f)
print("ok:", saida)

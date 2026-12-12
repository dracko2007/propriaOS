#!/usr/bin/env python3
"""Provas da FRENTE F (build140) sobre o empacotar-v32.5.py:
(a) todo membro sai uid=gid=0, uname=gname=root, mtime fixo;
(b) duas reconstrucoes do mesmo conteudo geram sha256
    identicos, mesmo com mtimes de disco diferentes;
(c) preparar_staging recusa destino final ja publicado.
Roda sobre um tarball base falso, pequeno, em /tmp.
"""
import importlib.util
import io
import os
import sys
import tarfile
import time
from pathlib import Path

RAIZ_TESTE = Path("/tmp/prova-f-empacotador")
MOD = (Path.home() / "workspace/propria-os/build140-auditoria"
       / "empacotar-v32.5.py")
spec = importlib.util.spec_from_file_location("emp325", MOD)
emp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emp)


def membro(nome, dados, modo=0o644, mtime=1700000000.5):
    info = tarfile.TarInfo(nome)
    info.size = len(dados)
    info.mode = modo
    info.mtime = mtime
    info.uid = 1000
    info.gid = 65534
    info.uname = "alguem"
    info.gname = "nogroup"
    info.type = tarfile.REGTYPE
    return info, io.BytesIO(dados)


def main():
    if RAIZ_TESTE.exists():
        import shutil
        shutil.rmtree(RAIZ_TESTE)
    staging = RAIZ_TESTE / "staging"
    staging.mkdir(parents=True)
    (staging / "versao.txt").write_text("9.99\n", encoding="utf-8")
    (staging / "novo.txt").write_text("arquivo novo\n", encoding="utf-8")
    (staging / "x.start").write_text("#!/bin/sh\n", encoding="utf-8")

    base = RAIZ_TESTE / "base.tar.gz"
    with tarfile.open(base, "w:gz") as t:
        for nome, dados, modo in [
                ("./versao.txt", b"9.98\n", 0o640),
                ("./etc/local.d/x.start", b"#!/bin/sh\n# velho\n", 0o750),
                ("./opt/dados.txt", b"conteudo copiado\n", 0o644)]:
            info, buf = membro(nome, dados, modo)
            t.addfile(info, buf)

    mods = {"./versao.txt": (staging / "versao.txt", 0o640)}
    novos = {"./opt/novo.txt": (staging / "novo.txt", 0o644,
                                "./opt/dados.txt")}

    # (b) reprodutibilidade: mtimes da staging diferentes
    saidas = []
    for i, toque in enumerate((1500000000, 1799999999)):
        for arq in staging.iterdir():
            os.utime(arq, (toque, toque))
        destino = RAIZ_TESTE / ("saida%d.tar.gz" % i)
        emp.reconstruir(base, destino, mods, novos)
        saidas.append(destino)
    h = [emp.sha256(s) for s in saidas]
    assert h[0] == h[1], ("sha diferentes", h)
    print("(b) reprodutibilidade OK: sha256 identico nas 2 rodadas:", h[0])

    # cabecalho gzip com mtime 0
    bruto = saidas[0].read_bytes()
    assert bruto[:3] == b"\x1f\x8b\x08"
    assert bruto[4:8] == b"\x00\x00\x00\x00", bruto[4:8]
    print("    gzip header mtime = 0 OK")

    # (a) normalizacao de todos os membros
    with tarfile.open(saidas[0]) as t:
        membros = t.getmembers()
        nomes = [m.name for m in membros]
        for m in membros:
            assert m.uid == 0 and m.gid == 0, (m.name, m.uid, m.gid)
            assert m.uname == "root" and m.gname == "root", (
                m.name, m.uname, m.gname)
            assert m.mtime == emp.MTIME_FIXO, (m.name, m.mtime)
    assert "./opt/novo.txt" in nomes, nomes
    assert nomes.index("./opt/novo.txt") == nomes.index("./opt/dados.txt") + 1
    print("(a) normalizacao OK: %d membros, uid=gid=0, uname=gname=root,"
          " mtime=%d; novo inserido apos o irmao" % (len(membros),
                                                     emp.MTIME_FIXO))

    # guarda da build139 continua de pe sobre o pacote de teste
    mapa_n, mapa_v = emp.reconstruir(base, RAIZ_TESTE / "saida2.tar.gz",
                                     mods, novos)
    emp.guarda("teste", mapa_n, mapa_v, mods, novos)
    print("    guarda pos-reconstrucao OK (sha/modo fora da tabela = base)")

    # (c) recusa sobre staging final ja publicado (simulado)
    final = RAIZ_TESTE / "v32.5"
    final.mkdir()
    (final / "manifesto.json").write_text("{}\n", encoding="utf-8")
    tmp = RAIZ_TESTE / "v32.5.tmp"
    try:
        emp.preparar_staging(tmp, final)
    except SystemExit as e:
        print("(c) recusa OK sobre final ja publicado:", e)
    else:
        raise AssertionError("preparar_staging nao recusou final publicado")
    assert (final / "manifesto.json").exists()
    assert not tmp.exists()
    # e o caminho feliz: sem final publicado, o tmp nasce
    final2 = RAIZ_TESTE / "v32.5-livre"
    tmp2 = RAIZ_TESTE / "v32.5-livre.tmp"
    emp.preparar_staging(tmp2, final2)
    assert tmp2.is_dir()
    emp.finalizar_staging(tmp2, final2)
    assert final2.is_dir() and not tmp2.exists()
    print("    caminho feliz OK: tmp criado e renomeado no fim")
    print("PROVA EMPACOTADOR: TODAS PASSARAM")


if __name__ == "__main__":
    main()

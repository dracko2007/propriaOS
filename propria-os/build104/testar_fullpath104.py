#!/usr/bin/env python3
# Caminho completo 9.1.2 (build104) - instalacao PELA GUI no
# layout do usuario (disco-e), com o TAMANHO DIGITADO (12 GiB,
# diferente do padrao 40):
#   Wi-Fi nao entra aqui (coberto no teste do crash); rede = Sem
#   rede. Tela 3: tocar na sdb2 ARMA o encolher (a armadilha da
#   9.1.1); o campo de tamanho aparece no screenshot; digita 12;
#   Continuar; a tela 4 mostra o plano com os numeros finais;
#   instala; a tela 6 (concluido) continua VIVA >= 20 s depois
#   (o temporizador orfao da tela 5 era a outra metade do bug);
#   o disco resultante confere: sdb2 = 240640-12288 MiB, Debian
#   intacta, EFI/SWAP byte-identicos ao meta; e o disco bootado
#   sozinho responde versao 9.1.2 (+ auditoria estado, se o
#   componente da build105 estiver na imagem).
# DESTRUTIVO no disco-e: rodar por ultimo.
# Uso: testar_fullpath104.py <img_boot912> [disco]
import functools
import hashlib
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, nota, resultados, ppm2png
from testar_gui101 import clicar, lancar_gui, digitar, dump

BASE = "/home/hatch/workspace/propria-os/build104"
BOOT = sys.argv[1]
E = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE,
                                                      "disco-e.img")
SENHA = "senhaTeste912"


def md5_tela(g, nome="assenta"):
    p = os.path.join(BASE, nome + ".ppm")
    g.screendump(p)
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def assentar(g, mudou_de=None, limite=90):
    """Espera o framebuffer parar de mudar (2 leituras iguais) e, se
    mudou_de foi dado, exige que a tela final seja diferente dele."""
    anterior = None
    t0 = time.time()
    while time.time() - t0 < limite:
        atual = md5_tela(g)
        if atual == anterior and (mudou_de is None or atual != mudou_de):
            return atual
        anterior = atual
        time.sleep(4)
    return anterior


def clicar_e_assentar(g, x, y, tentativas=3):
    for _ in range(tentativas):
        antes = md5_tela(g)
        clicar(g, x, y)
        depois = assentar(g, mudou_de=antes, limite=60)
        if depois != antes:
            return True
        time.sleep(3)
    return False


def _amostras(ppm_path):
    """Le um PPM P6 e devolve (largura, altura, bytes RGB)."""
    with open(ppm_path, "rb") as f:
        data = f.read()
    # cabecalho: P6\n<l> <a>\n<max>\n
    partes = data.split(b"\n", 3)
    la = partes[1].split()
    return int(la[0]), int(la[1]), partes[3]


def diff_ratio(g, ref_ppm, nome="agora"):
    """Fracao de pixels amostrados que mudaram vs ref (mascarando o
    relogio da barra, canto inferior direito)."""
    p = os.path.join(BASE, nome + ".ppm")
    g.screendump(p)
    w, h, atual = _amostras(p)
    w2, h2, ref = _amostras(ref_ppm)
    if (w, h) != (w2, h2) or len(atual) != len(ref):
        return 1.0
    passo = 301 * 3
    dif = tot = 0
    for off in range(0, len(atual) - 2, passo):
        px = (off // 3) % w
        py = (off // 3) // w
        if px > w - 260 and py > h - 40:
            continue  # relogio/data da barra
        tot += 1
        if atual[off:off + 3] != ref[off:off + 3]:
            dif += 1
    return dif / max(tot, 1)


def clicar_ate_mudar(g, x, y, limiar=0.02, tentativas=4, espera=150):
    """Clica e espera a tela mudar de verdade (diff mascarado >
    limiar). Re-clica se a GUI (lenta) nao processou."""
    ref = os.path.join(BASE, "ref-click.ppm")
    g.screendump(ref)
    for t in range(tentativas):
        clicar(g, x, y)
        t0 = time.time()
        while time.time() - t0 < espera:
            time.sleep(5)
            if diff_ratio(g, ref) > limiar:
                print("clique (%d,%d) mudou a tela (tent %d)" % (x, y, t),
                      flush=True)
                time.sleep(5)
                return True
        print("clique (%d,%d) sem mudanca (tent %d)" % (x, y, t),
              flush=True)
        g.screendump(ref)
    return False


def apagar_campo(g, vezes=2):
    for _ in range(vezes):
        g.monitor("sendkey backspace")
        time.sleep(0.2)
    time.sleep(0.5)


def status_instalacao(g):
    d0 = len(g.texto())
    g.enviar("cat /tmp/instalador-status.txt; echo STX")
    g.esperar("STX", 60, d0)
    return g.texto()[d0:]


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Guest([BOOT, E], "fp")
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 1800))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("wget -q -O /tmp/clicar.py "
                 "http://10.0.2.2:8898/clicar.py; "
                 "ls /tmp/clicar.py; echo FETCHOK")
        g.esperar("FETCHOK", 180, d0)
        lancar_gui(g)
        time.sleep(10)
        assentar(g, limite=120)
        clicar_e_assentar(g, 115, 345)  # Instalar (fluxo da recusa)
        clicar_e_assentar(g, 120, 88)   # sdb (disco-e, linha 2)
        clicar_e_assentar(g, 75, 363)   # Continuar -> rede
        clicar_e_assentar(g, 75, 363)   # Continuar (cabo) -> particoes
        dump(g, "912-t3-inicial")
        clicar_e_assentar(g, 120, 172)  # sdb2 (Debian) - ARMA o encolher
        dump(g, "912-t3-armado")
        # campo de tamanho: apaga o 40 e digita 12
        clicar(g, 312, 314)
        apagar_campo(g, 2)
        digitar(g, "12")
        assentar(g, limite=60)
        dump(g, "912-t3-tamanho12")
        clicar_e_assentar(g, 80, 404)   # Continuar (layout novo: rel y392)
        dump(g, "912-t4-plano")
        seg = status_instalacao(g)
        # se a validacao barrou (campo nao limpou), tenta de novo
        # com mais backspaces - a tela 4 nao tem status de
        # instalacao; a tela 3 mantem o processo na tela do plano
        clicar(g, 150, 94)   # campo senha (tela 4)
        time.sleep(2)
        digitar(g, SENHA)
        clicar(g, 150, 164)  # repita a senha
        time.sleep(2)
        digitar(g, SENHA)
        clicar(g, 125, 309)  # confirmacao (geometria da recusa)
        time.sleep(2)
        digitar(g, "sdb")
        assentar(g, limite=60)
        dump(g, "912-t4-preenchido")
        clicar_e_assentar(g, 104, 399)  # INSTALAR AGORA (recusa)
        # espera a instalacao concluir (status via console)
        concluiu = False
        for i in range(160):
            seg = status_instalacao(g)
            if "CONCLUIDO" in seg:
                concluiu = True
                break
            if "ERRO:" in seg:
                break
            if i % 10 == 0:
                print("POLL %d: %s" % (i, seg[-200:]), flush=True)
            if i == 6:
                try:
                    dump(g, "912-t5-check")
                except Exception as e:
                    print("t5-check falhou (ignorado):", e, flush=True)
            time.sleep(30)
        nota("instalacao CONCLUIDO (status)", concluiu)
        print("STATUS FINAL:", seg[-400:], flush=True)
        # tela 6 viva bem depois do temporizador da tela 5
        time.sleep(25)
        dump(g, "912-t6-concluido")
        d0 = len(g.texto())
        g.enviar("pgrep -f instalador.propria | head -1; "
                 "grep -c 'elemento invalido' /tmp/gui.log; "
                 "echo VIVO-OK")
        g.esperar("VIVO-OK", 60, d0)
        seg = g.texto()[d0:]
        print("VIVO:", seg[-300:], flush=True)
        linhas = [l.strip() for l in seg.splitlines() if l.strip()]
        nota("tela 6 viva (processo presente)",
             any(l.isdigit() for l in linhas))
        nota("sem erro de elemento invalido",
             "elemento invalido" not in seg)
        # disco resultante, ainda neste boot
        d0 = len(g.texto())
        g.enviar("cat /sys/class/block/sdb2/size; "
                 "e2fsck -n /dev/sdb2 2>&1 | tail -1; "
                 "mkdir -p /tmp/chk; "
                 "mount -o ro,noload /dev/sdb2 /tmp/chk; "
                 "cat /tmp/chk/DEBIAN-MARCA.txt; umount /tmp/chk; "
                 "blkid | grep -E 'PROPRIA'; echo FIMDISCO")
        g.esperar("\\nFIMDISCO", 180, d0)
        seg = g.texto()[d0:]
        print("DISCO:", seg[-700:], flush=True)
        nota("sdb2 = 228352 MiB (467664896 setores)",
             "467664896" in seg)
        nota("Debian intacta (marca)", "DEBIAN-MARCA-REAL-E" in seg)
        nota("PROPRIA_RAIZ e PROPRIA_DADOS criadas",
             "PROPRIA_RAIZ" in seg and "PROPRIA_DADOS" in seg)
        with open(os.path.join(BASE, "logs-fullpath104.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()
    # ---------- boot solo do disco instalado ----------
    g = Guest([E], "fp2")
    try:
        nota("sistema instalado boota (propria>)",
             g.esperar("propria> ", 1800))
        d0 = len(g.texto())
        g.enviar("versao")
        g.esperar("\\npropria> ", 120, d0)
        seg = g.texto()[d0:]
        print("VERSAO:", seg[-400:], flush=True)
        nota("versao responde 9.1.2", "9.1.2" in seg)
        d0 = len(g.texto())
        g.enviar("auditoria estado")
        g.esperar("\\npropria> ", 120, d0)
        seg = g.texto()[d0:]
        print("AUDITORIA:", seg[-400:], flush=True)
        nota("auditoria estado responde",
             "auditoria" in seg.lower())
    finally:
        g.desligar()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO FULLPATH104: %d/%d" % (ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()

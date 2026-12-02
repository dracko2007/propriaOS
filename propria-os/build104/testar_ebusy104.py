#!/usr/bin/env python3
# Aceite EBUSY 9.1.2 (build104) - o erro real do usuario:
#   "partprobe /dev/sda :: Resource busy" no meio da instalacao.
# O disco-alvo "em uso" nao pode mais abortar a instalacao:
#  variante limpo: swap do alvo ATIVO + particao do alvo montada
#    (o que a sessao live faz sozinha: pcmanfm mount_on_startup=1)
#    -> o instalar.py libera tudo (swapoff + umount) e conclui,
#    sem precisar do BLKPG;
#  variante hostil: alem disso, um processo com o cwd dentro de
#    uma montagem do alvo (o fs continua vivo mesmo depois do
#    umount -l) -> o partprobe falha EBUSY -> a releitura cai
#    para o BLKPG particao por particao -> conclui igual;
#  e na hostil, ao final, o MESMO plano roda de novo (retomada):
#  o encolhimento ja feito e reconhecido e a instalacao conclui
#  outra vez - o caminho "reinicie e continue" do usuario real,
#  cuja 9.1.1 morreu no partprobe depois de encolher e gravar a
#  tabela.
# Uso: testar_ebusy104.py <img_boot> <limpo|hostil> <disco> <nome>
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build104"
SENHA = "SenhaEBUSY104"
WIFISENHA = "senhaWifi123"


def plano(g, nome_arq="planoeb.ini"):
    d0 = len(g.texto())
    g.enviar(
        "printf 'disco=sdb\\nmodo=encolher\\n"
        "particao_encolher=sdb2\\nencolher_para_mib=3072\\n"
        "firmware=ambos\\n"
        "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
        "arquivo_senha=/tmp/senhaeb.txt\\n"
        "status=/tmp/instalador-status.txt\\n' "
        "> /tmp/" + nome_arq + "; "
        "printf '" + SENHA + "\\n' > /tmp/senhaeb.txt; "
        "chmod 600 /tmp/senhaeb.txt; echo PLANO-OK")
    return g.esperar("PLANO-OK", 30, d0)


def instalar(g, nome_arq="planoeb.ini", rotulo="INSTALOU"):
    g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
             "/tmp/" + nome_arq + " > /tmp/inst-eb.log 2>&1; "
             "echo " + rotulo + "=$?; "
             "cat /tmp/instalador-status.txt")
    ok = g.esperar("\\n" + rotulo + "=", 3000)
    seg = g.texto()
    m = re.search("\\n" + rotulo + r"=(\d+)", seg)
    return ok, (m.group(1) if m else "?")


def main():
    boot, variante, disco, nome = sys.argv[1:5]
    g = Guest([boot, disco], nome)
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        # ---------- ambiente hostil ----------
        d0 = len(g.texto())
        cmds = ("swapon /dev/sdb3; "
                "mkdir -p /tmp/h1 /tmp/h2; "
                "mount -o ro /dev/sdb2 /tmp/h1; ")
        if variante == "hostil":
            cmds += ("mount -o ro /dev/sdb1 /tmp/h2; "
                     "sh -c 'cd /tmp/h2 && sleep 900' & ")
        cmds += ("sleep 1; grep '^/dev/sdb' /proc/mounts; "
                 "grep sdb3 /proc/swaps; echo HOSTIL-OK")
        g.enviar(cmds)
        g.esperar("HOSTIL-OK", 60, d0)
        seg = g.texto()[d0:]
        print("HOSTIL:", seg[-500:], flush=True)
        nota("swap do alvo ativo antes", "/dev/sdb3" in seg)
        nota("particao do alvo montada antes", "/tmp/h1" in seg)
        if variante == "hostil":
            nota("montagem com cwd preso (h2) ativa",
                 "/tmp/h2" in seg)
        # ---------- instalacao ----------
        nota("plano gravado", plano(g))
        ok, rc = instalar(g)
        nota("instalar.py terminou", ok)
        nota("instalar.py exit 0 (com o disco 'em uso')", rc == "0")
        seg = g.texto()
        nota("status CONCLUIDO", "CONCLUIDO" in seg)
        d0 = len(g.texto())
        g.enviar("cat /tmp/inst-eb.log; echo FIMLOG")
        g.esperar("\\nFIMLOG", 30, d0)
        log = g.texto()[d0:]
        print("INSTLOG:", log[-2600:], flush=True)
        nota("liberacao: swapoff registrado",
             "desligando o swap" in log)
        nota("liberacao: umount registrado", "desmontando" in log)
        if variante == "hostil":
            nota("partprobe EBUSY -> caiu para o BLKPG",
                 "particao por particao (BLKPG)" in log)
            # ---------- retomada: mesmo plano, 2a vez ----------
            nota("plano da retomada gravado",
                 plano(g, "planoeb2.ini"))
            ok2, rc2 = instalar(g, "planoeb2.ini", "REINSTALOU")
            nota("retomada terminou", ok2)
            nota("retomada exit 0", rc2 == "0")
            nota("retomada CONCLUIDO", "CONCLUIDO" in g.texto())
            d0 = len(g.texto())
            g.enviar("grep -E 'ja esta encolhida|ja existe' "
                     "/tmp/inst-eb.log; echo FIMRET")
            g.esperar("\\nFIMRET", 30, d0)
            seg2 = g.texto()[d0:]
            print("RETOMADA:", seg2[-400:], flush=True)
            nota("retomada reconheceu o encolhimento pronto",
                 "ja esta encolhida" in seg2)
        else:
            nota("sem BLKPG no caminho limpo",
                 "particao por particao (BLKPG)" not in log)
        # ---------- disco resultante ----------
        d0 = len(g.texto())
        g.enviar("cat /sys/class/block/sdb2/size; "
                 "e2fsck -n /dev/sdb2 2>&1 | tail -1; "
                 "mkdir -p /tmp/chk; "
                 "mount -o ro,noload /dev/sdb2 /tmp/chk; "
                 "cat /tmp/chk/DEBIAN-MARCA.txt; "
                 "umount /tmp/chk; echo FIMDISCO")
        g.esperar("\\nFIMDISCO", 120, d0)
        seg = g.texto()[d0:]
        print("DISCO:", seg[-600:], flush=True)
        nota("sdb2 com 3072 MiB (6291456 setores)",
             "6291456" in seg)
        nota("Debian do meio intacta (marca legivel)",
             "DEBIAN-MARCA" in seg)
        with open(os.path.join(BASE, "logs-ebusy104-%s.txt"
                               % variante), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO EBUSY104-%s: %d/%d"
          % (variante, ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()

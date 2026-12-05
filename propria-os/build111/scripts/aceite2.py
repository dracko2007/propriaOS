#!/usr/bin/env python3
# aceite2.py - fases 2-4 da build111 dirigidas por SSH (root via
# servico do proprio sistema instalado) + serial (shell Propria)
# + QMP (cliques/dumps). O console serial do produto NAO tem
# MODO TESTE (o shell reinicia em loop - provado na sonda); o
# MODO TESTE das builds anteriores era do iniciar.sh da imagem
# de diagnostico.
#   fase2: boot; SSH; semeia fixtures + atualizar.conf; roda a
#          verificacao; dump do pop-up p/ calibracao
#   fase2b: boot; pop-up; clica NAO; estado continua
#   fase3: boot; pop-up; clica SIM; download; pendentes
#   fase4: boot (aplica); provas da feature (shell via serial,
#          arquivos via SSH, cliques via QMP, SSH recusado)
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness111 import Guest, nota, resultados, ppm2png
import functools
import http.server
import threading

BASE = "/home/hatch/workspace/propria-os/build111"
B = os.path.join(BASE, "disco-b111.img")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
SENHA = "senhaTeste111"
SEGREDO = "SEGREDO-QUE-NAO-PODE-SAIR111"
DADOS = "/opt/propria/dados"
LOGS = DADOS + "/.sistema/logs"

POP_SIM = (459, 462)
POP_NAO = (565, 462)
TRAY_SOM = (808, 780)
SOM_AUMENTAR = (1191, 672)
SOM_FECHAR = (991, 714)
INICIAR = (50, 780)
MENU_TERMINAL = (100, 438)

_ask = "/tmp/askpass111b.sh"
with open(_ask, "w") as f:
    f.write("#!/bin/sh\necho %s\n" % SENHA)
os.chmod(_ask, 0o755)


def ssh(comando, usuario="root", timeout=120, senha=SENHA):
    ask = "/tmp/askpass-x.sh"
    with open(ask, "w") as f:
        f.write("#!/bin/sh\necho %s\n" % senha)
    os.chmod(ask, 0o755)
    env = dict(os.environ, SSH_ASKPASS=ask,
               SSH_ASKPASS_REQUIRE="force", DISPLAY=":0")
    r = subprocess.run(
        ["ssh", "-o", "StrictHostKeyChecking=no",
         "-o", "UserKnownHostsFile=/dev/null",
         "-o", "PreferredAuthentications=password",
         "-o", "PubkeyAuthentication=no",
         "-o", "NumberOfPasswordPrompts=1",
         "-o", "ConnectTimeout=15",
         "-p", "2223", "%s@127.0.0.1" % usuario, comando],
        capture_output=True, text=True, timeout=timeout, env=env)
    return r.returncode, r.stdout + r.stderr


def servidor_repo():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=REPO)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def dump(g, nome):
    ppm = os.path.join(BASE, "logs", nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", nome + ".png"))


def esperar_desktop(g, nome_dump, espera=30):
    time.sleep(espera)
    dump(g, nome_dump)


def fase2():
    print("=== FASE 2 (SSH): fixtures + verificar + dump",
          flush=True)
    httpd = servidor_repo()
    g = Guest([B], "b111g2")
    try:
        nota("instalado boota ate o shell",
             g.esperar("propria> ", 900))
        time.sleep(20)  # servicos (dropbear) sobem
        rc, out = ssh("id; echo SSH-ROOT-OK")
        nota("SSH root com a senha da instalacao", rc == 0 and
             "uid=0" in out)
        print("SSH-SEG:", out[-300:].replace("\n", " | "), flush=True)
        rc, out = ssh("printf 'repositorio=http://10.0.2.2:8899\\n' "
                      "> " + DADOS + "/.config/atualizar.conf; "
                      "echo CONF-OK")
        nota("atualizar.conf -> repo local", "CONF-OK" in out)
        fix = [
            ("2026-11-28",
             "2026-11-28 09:00:00 | sessao | console | inicio | "
             "shell do Propria OS\n"
             "2026-11-28 09:05:00 | desktop | terminal | abrir | \n"
             "2026-11-28 09:07:00 | seguranca | ssh | "
             "login-recusado | usuario admin de 10.0.2.55\n"
             "2026-11-28 09:09:00 | sistema | app-instalador | "
             "erro | Falha de teste semeada\n"),
            ("2026-11-29",
             "2026-11-29 10:00:00 | shell | console | comando | "
             "versao (ok)\n"
             "2026-11-29 10:02:00 | desktop | bandeja-som | "
             "volume-mais | \n"),
            ("2026-12-01",
             "2026-12-01 08:00:00 | sessao | console | inicio | "
             "shell do Propria OS\n"
             "2026-12-01 08:03:00 | sistema | atualizar | "
             "aplicada | manifesto 9 (semeado)\n"),
        ]
        for dia, conteudo in fix:
            corpo = conteudo.replace("'", "'\\''")
            rc, out = ssh("mkdir -p " + LOGS + "; printf '%s' '" +
                          corpo + "' > " + LOGS + "/" + dia +
                          ".log; echo FIX-OK")
            nota("fixture " + dia + " semeada", "FIX-OK" in out)
        rc, out = ssh(
            "mkdir -p " + DADOS + "/.sistema/secdb; "
            "printf '{\"packages\":[{\"pkg\":{\"name\":\"busybox\","
            "\"secfixes\":{\"999.0\":[\"CVE-2026-0001\"]}}}]}' > " +
            DADOS + "/.sistema/secdb/main.json; "
            "printf '{\"packages\":[]}' > " + DADOS +
            "/.sistema/secdb/community.json; "
            "date '+%Y-%m-%d %H:%M:%S' > " + DADOS +
            "/.sistema/secdb/secdb-data.txt; echo SECDB-OK; "
            "cat " + DADOS + "/.sistema/secdb/secdb-data.txt")
        nota("fixture secdb semeada (busybox/CVE-2026-0001)",
             "SECDB-OK" in out)
        rc, out = ssh("cd /opt/propria && printf 'atualizar "
                      "verificar\\nsair\\n' | PROPRIA_VERIFICACAO=1 "
                      "./propria-c sistema/propria_os.propria "
                      "> /tmp/verif.log 2>&1; cat " + DADOS +
                      "/.sistema/atualizacao-disponivel.txt; "
                      "echo VERIF-FIM", timeout=600)
        nota("verificacao rodou", "VERIF-FIM" in out)
        nota("estado: versao=10 encontrada", "versao=10" in out)
        print("VERIF-SEG:", out[-500:].replace("\n", " | "),
              flush=True)
        esperar_desktop(g, "f2-popup", 40)
        nota("dump do desktop com pop-up capturado",
             os.path.exists(os.path.join(BASE, "logs",
                                         "f2-popup.png")))
        with open(os.path.join(BASE, "logs",
                               "transcript-g2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        try:
            ssh("poweroff", timeout=30)
        except Exception:
            pass
        time.sleep(5)
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    fase2()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)

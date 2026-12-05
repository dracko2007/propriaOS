#!/usr/bin/env python3
# Aceite build111 - feature de logs (SPEC-logs.md) entregue VIA OTA
# (manifesto v10) sobre a ISO ASSADA 9.1.3.
#   fase1: live (copia da ISO assada) + disco B vazio 8 GiB ->
#          instalar.py (plano do MODO TESTE, senha senhaTeste111)
#   fase2: boot do instalado; semeia fixtures (dias de novembro,
#          secdb com CVE falsa) e o atualizar.conf (repo local);
#          roda a verificacao (instancia PROPRIA_VERIFICACAO);
#          dump do desktop com o pop-up para calibracao de clique
#   fase2b: boot; pop-up presente; clica NAO; pop-up some; o
#          arquivo de estado continua (volta na proxima sessao)
#   fase3: boot (checagem natural do boot); pop-up de volta;
#          clica SIM; download assinado; pendentes gravados
#   fase4: boot (aplica no boot); registro/boots-falhos/eventos;
#          a feature FUNCIONANDO: shell (agora x3 colapsado, eco
#          sem o conteudo, logs/logs hoje/logs seguranca com o
#          resumo e o veredito de seguranca), desktop (bandeja
#          Som x3 colapsado, menu, Terminal), logs.conf liga/
#          desliga, auto-exclusao dos diarios pos-atualizacao e
#          SSH recusado -> categoria seguranca.
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness111 import Guest, nota, resultados, ppm2png

BASE = "/home/hatch/workspace/propria-os/build111"
A = os.path.join(BASE, "teste-a.img")
B = os.path.join(BASE, "disco-b111.img")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
SENHA = "senhaTeste111"
SEGREDO = "SEGREDO-QUE-NAO-PODE-SAIR111"
DADOS = "/opt/propria/dados"
LOGS = DADOS + "/.sistema/logs"

# coordenadas (tela 1280x800; calibradas pelos dumps da fase2)
POP_SIM = (459, 462)
POP_NAO = (565, 462)
TRAY_SOM = (808, 780)
SOM_AUMENTAR = (1191, 672)
SOM_FECHAR = (991, 714)
INICIAR = (50, 780)
MENU_TERMINAL = (100, 438)


def dump(g, nome):
    ppm = os.path.join(BASE, "logs", nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", nome + ".png"))


def seg(g, d0):
    return g.texto()[d0:]


def cmd(g, comando, marca, timeout=60):
    d0 = len(g.texto())
    g.enviar(comando + "; echo " + marca)
    ok = g.esperar("\n" + marca, timeout, d0)
    return ok, seg(g, d0)


def servidor_repo():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=REPO)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def fase1():
    print("=== FASE 1: live (ISO assada) + instalar em B", flush=True)
    if os.path.exists(B):
        os.remove(B)
    with open(B, "wb") as f:
        f.truncate(8 * 1024 ** 3)
    g = Guest([A, B], "b111f1")
    try:
        nota("boot live ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        ok, _ = cmd(g, "printf 'disco=sdb\\nmodo=livre\\n"
                    "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
                    "arquivo_senha=/tmp/senha111.txt\\n"
                    "status=/tmp/instalador-status.txt\\n' "
                    "> /tmp/plano111.ini; "
                    "printf '" + SENHA + "\\n' > /tmp/senha111.txt; "
                    "chmod 600 /tmp/senha111.txt", "PLANO-OK", 30)
        nota("plano de teste gravado", ok)
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano111.ini "
                 "> /tmp/inst.log 2>&1; echo INSTALOU=$?; "
                 "cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3000)
        s = g.texto()
        import re
        m = re.search(r"\nINSTALOU=(\d+)", s)
        nota("instalar.py terminou", ok)
        nota("instalar.py exit 0", bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO", "CONCLUIDO" in s)
        with open(os.path.join(BASE, "logs",
                               "transcript-f1.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


def fase2():
    print("=== FASE 2: instalado; fixtures + verificar; dump",
          flush=True)
    httpd = servidor_repo()
    g = Guest([B], "b111f2")
    try:
        nota("instalado boota ate o shell",
             g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        ok, _ = cmd(g, "printf 'repositorio=http://10.0.2.2:8899\\n' "
                    "> " + DADOS + "/.config/atualizar.conf", "C1", 30)
        nota("atualizar.conf -> repo local", ok)
        # fixtures: dias passados no formato da SPEC
        fix = [
            ("2026-11-28",
             "2026-11-28 09:00:00 | sessao | console | inicio | "
             "shell do Propria OS\\n"
             "2026-11-28 09:05:00 | desktop | terminal | abrir | \\n"
             "2026-11-28 09:07:00 | seguranca | ssh | "
             "login-recusado | usuario admin de 10.0.2.55\\n"
             "2026-11-28 09:09:00 | sistema | app-instalador | "
             "erro | Falha de teste semeada\\n"),
            ("2026-11-29",
             "2026-11-29 10:00:00 | shell | console | comando | "
             "versao (ok)\\n"
             "2026-11-29 10:02:00 | desktop | bandeja-som | "
             "volume-mais | \\n"),
            ("2026-12-01",
             "2026-12-01 08:00:00 | sessao | console | inicio | "
             "shell do Propria OS\\n"
             "2026-12-01 08:03:00 | sistema | atualizar | "
             "aplicada | manifesto 9 (semeado)\\n"),
        ]
        for dia, conteudo in fix:
            ok, _ = cmd(g, "mkdir -p " + LOGS + "; printf '" +
                        conteudo + "' > " + LOGS + "/" + dia + ".log",
                        "FIX" + dia, 30)
            nota("fixture " + dia + " semeada", ok)
        # fixture secdb: busybox instalado < 999.0 com CVE falsa
        ok, s = cmd(g, "mkdir -p " + DADOS + "/.sistema/secdb; "
                    "printf '{\"packages\":[{\"pkg\":{\"name\":"
                    "\"busybox\",\"secfixes\":{\"999.0\":"
                    "[\"CVE-2026-0001\"]}}}]}' > " + DADOS +
                    "/.sistema/secdb/main.json; "
                    "printf '{\"packages\":[]}' > " + DADOS +
                    "/.sistema/secdb/community.json; "
                    "date '+%Y-%m-%d %H:%M:%S' > " + DADOS +
                    "/.sistema/secdb/secdb-data.txt; "
                    "cat " + DADOS + "/.sistema/secdb/secdb-data.txt",
                    "SECDB-OK", 30)
        nota("fixture secdb semeada (busybox/CVE-2026-0001)", ok)
        # a verificacao, como o desktop/boot fazem (instancia
        # interna PROPRIA_VERIFICACAO=1)
        ok, s = cmd(g, "cd /opt/propria && printf 'atualizar "
                    "verificar\\nsair\\n' | PROPRIA_VERIFICACAO=1 "
                    "./propria-c sistema/propria_os.propria "
                    "> /tmp/verif.log 2>&1; cat " + DADOS +
                    "/.sistema/atualizacao-disponivel.txt",
                    "VERIF-FIM", 300)
        nota("verificacao rodou", ok)
        nota("estado: versao=10 encontrada",
             "versao=10" in s)
        print("VERIF-SEG:", s[-700:].replace("\n", " | "), flush=True)
        # desktop + pop-up para calibracao
        g.enviar("chvt 7; echo VT7")
        time.sleep(20)
        dump(g, "f2-popup")
        nota("dump do desktop com pop-up capturado",
             os.path.exists(os.path.join(BASE, "logs",
                                         "f2-popup.png")))
        with open(os.path.join(BASE, "logs",
                               "transcript-f2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


def fase2b():
    print("=== FASE 2b: pop-up de volta; clica NAO", flush=True)
    httpd = servidor_repo()
    g = Guest([B], "b111f2b")
    try:
        nota("boot ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        g.enviar("chvt 7; echo VT7")
        time.sleep(45)  # checagem do boot + desktop + tique
        dump(g, "f2b-antes")
        g.clicar(*POP_NAO)
        time.sleep(4)
        dump(g, "f2b-depois")
        nota("dumps pre/pos NAO capturados",
             os.path.exists(os.path.join(BASE, "logs",
                                         "f2b-depois.png")))
        ok, s = cmd(g, "cat " + DADOS +
                    "/.sistema/atualizacao-disponivel.txt",
                    "ESTADO-FIM", 30)
        nota("arquivo de estado CONTINUA apos o NAO "
             "(volta na proxima sessao)", "versao=10" in s)
        with open(os.path.join(BASE, "logs",
                               "transcript-f2b.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


def fase3():
    print("=== FASE 3: pop-up de volta; clica SIM; download",
          flush=True)
    httpd = servidor_repo()
    g = Guest([B], "b111f3")
    try:
        nota("boot ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        g.enviar("chvt 7; echo VT7")
        time.sleep(45)
        dump(g, "f3-antes")
        g.clicar(*POP_SIM)
        # o download (servicos ~259 MB) roda em segundo plano no
        # desktop; o resultado vai para /tmp/apps/atualizar.log
        ok = False
        ini = time.time()
        while time.time() - ini < 900:
            time.sleep(20)
            _, s = cmd(g, "cat /tmp/apps/atualizar.log 2>/dev/null",
                       "DLG", 30)
            if "sera aplicada no proximo boot" in s:
                ok = True
                break
            if "Erro:" in s or "ERRO" in s:
                break
        nota("download assinado concluiu ('sera aplicada no "
             "proximo boot')", ok)
        print("ATUALIZAR-LOG:", s[-600:].replace("\n", " | "),
              flush=True)
        time.sleep(3)
        dump(g, "f3-resultado")
        ok2, s2 = cmd(g, "ls " + DADOS + "/.sistema/pendentes/",
                      "PEND-FIM", 30)
        nota("pendentes gravados (tarballs da v10)",
             "shell-9.5.8.tar.gz" in s2 and
             "desktop-9.4.2.tar.gz" in s2 and
             "servicos-9.4.7.tar.gz" in s2)
        with open(os.path.join(BASE, "logs",
                               "transcript-f3.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


def fase4():
    print("=== FASE 4: aplica no boot; a feature funcionando",
          flush=True)
    httpd = servidor_repo()
    g = Guest([B], "b111f4")
    try:
        nota("boot pos-aplicacao ate o shell",
             g.esperar("propria> ", 900))
        # --- comandos no shell Propria (a feature registrando) ---
        d0 = len(g.texto())
        for c in ("agora", "agora", "agora",
                  "eco " + SEGREDO, "versao"):
            g.enviar(c)
            time.sleep(1)
        g.enviar("logs hoje")
        ok = g.esperar("repetido ×3", 60, d0)
        s = seg(g, d0)
        nota("shell: agora x3 COLAPSADO no log do dia", ok)
        nota("shell: 'eco (ok)' registrado SEM o conteudo",
             "eco (ok)" in s and SEGREDO not in s)
        nota("shell: sessao console inicio registrada",
             "sessao | console | inicio" in s)
        d0 = len(g.texto())
        g.enviar("logs")
        ok = g.esperar("Resumo de logs - 2026-11", 120, d0)
        s = seg(g, d0)
        nota("comando 'logs': resumo mensal de novembro", ok)
        nota("resumo: veredito 'recomendada: sim' (CVE fixture)",
             "recomendada: sim" in s)
        nota("resumo: evento de seguranca de novembro em destaque",
             "login-recusado" in s)
        print("RESUMO-SEG:", s[-900:].replace("\n", " | "),
              flush=True)
        # --- console root: registro, arquivos, corrente ---
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        ok, s = cmd(g, "for c in motor desktop apps shell "
                    "servicos; do printf '%s=' $c; cat "
                    "/opt/propria/componentes/$c/versao.txt; done",
                    "FIMVER", 30)
        for esp in ("motor=9.6", "desktop=9.4.2", "apps=9.3.6",
                    "shell=9.5.8", "servicos=9.4.7"):
            nota("registro pos-OTA: " + esp, esp in s)
        ok, s = cmd(g, "cat " + DADOS + "/.sistema/boots-falhos; "
                    "ls " + LOGS, "FIMARQ", 30)
        nota("boots-falhos = 0", "\n0\n" in s or " 0" in s)
        nota("logs: resumo-2026-11.md presente",
             "resumo-2026-11.md" in s)
        nota("logs: dias fixture ainda presentes (pre-exclusao)",
             "2026-11-28.log" in s)
        ok, s = cmd(g, "cat " + LOGS + "/$(date +%F).log",
                    "FIMDIA", 30)
        print("DIA-SEG:", s[-1500:].replace("\n", " | "), flush=True)
        nota("dia: sessao boot (manutencao --boot)",
             "sessao | sistema | boot" in s)
        nota("dia: sessao desktop inicio",
             "sessao | desktop | inicio" in s)
        nota("dia: sistema atualizar aplicada (espelho eventos)",
             "sistema | atualizar | aplicada" in s)
        ok, s = cmd(g, "grep -r '" + SEGREDO + "' " + LOGS + "/ "
                    "2>/dev/null; python3 "
                    "/opt/propria/sistema/evento.py verificar; "
                    "grep -a 'logs-dia' " + DADOS +
                    "/.sistema/eventos.log | tail -4", "FIMEV", 60)
        nota("NENHUM segredo/conteudo vazou para os logs",
             SEGREDO not in s)
        nota("corrente de eventos INTEGRA pos-OTA",
             "INTEGRA" in s)
        nota("dias ancorados na corrente (logs-dia)",
             "logs-dia 2026-11-28" in s and
             "logs-dia 2026-12-01" in s)
        ok, s = cmd(g, "cat " + DADOS + "/.sistema/ota.log",
                    "FIMOTA", 30)
        print("OTA-LOG:", s[-500:].replace("\n", " | "), flush=True)
        # --- desktop: cliques reais virando log ---
        g.enviar("chvt 7; echo VT7")
        time.sleep(25)
        dump(g, "f4-desktop")
        g.clicar(*TRAY_SOM)
        time.sleep(3)
        dump(g, "f4-som")
        for _ in range(3):
            g.clicar(*SOM_AUMENTAR)
            time.sleep(1)
        g.clicar(*SOM_FECHAR)
        time.sleep(2)
        g.clicar(*INICIAR)
        time.sleep(3)
        dump(g, "f4-menu")
        g.clicar(*MENU_TERMINAL)
        time.sleep(8)
        dump(g, "f4-terminal")
        ok, s = cmd(g, "cat " + LOGS + "/$(date +%F).log",
                    "FIMDIA2", 30)
        print("DIA2-SEG:", s[-1200:].replace("\n", " | "),
              flush=True)
        nota("desktop: bandeja-som clique abrir-lista",
             "desktop | bandeja-som | clique | abrir-lista" in s)
        nota("desktop: volume-mais COLAPSADO x3",
             "volume-mais |  (repetido ×3)" in s or
             "volume-mais | (repetido ×3)" in s)
        nota("desktop: menu Iniciar registrado",
             "desktop | iniciar | menu | abrir" in s)
        nota("desktop: Terminal aberto registrado",
             "desktop | terminal | abrir" in s)
        # --- logs.conf desliga SO o desktop ---
        ok, s1 = cmd(g, "grep -c ' | desktop | ' " + LOGS +
                     "/$(date +%F).log", "CNT1", 30)
        import re
        m1 = re.search(r"\n(\d+)\n", s1)
        n1 = int(m1.group(1)) if m1 else -1
        cmd(g, "printf 'registrar_desktop = nao\\n' > " + DADOS +
            "/.config/logs.conf", "CONF1", 30)
        g.clicar(*TRAY_SOM)
        time.sleep(2)
        g.clicar(*SOM_AUMENTAR)
        time.sleep(2)
        g.clicar(*SOM_FECHAR)
        time.sleep(1)
        ok, s2 = cmd(g, "grep -c ' | desktop | ' " + LOGS +
                     "/$(date +%F).log", "CNT2", 30)
        m2 = re.search(r"\n(\d+)\n", s2)
        n2 = int(m2.group(1)) if m2 else -2
        nota("logs.conf registrar_desktop=nao: NENHUMA linha nova "
             "de desktop (%d -> %d)" % (n1, n2), n1 == n2 and n1 > 0)
        cmd(g, "rm " + DADOS + "/.config/logs.conf", "CONF2", 30)
        g.clicar(*TRAY_SOM)
        time.sleep(2)
        g.clicar(*SOM_AUMENTAR)
        time.sleep(2)
        g.clicar(*SOM_FECHAR)
        time.sleep(1)
        ok, s3 = cmd(g, "grep -c 'volume-mais' " + LOGS +
                     "/$(date +%F).log", "CNT3", 30)
        nota("logs.conf removido: desktop volta a registrar",
             "volume-mais" in s3)
        # --- auto-exclusao dos diarios (atualizacao aplicada) ---
        ok, s = cmd(g, "python3 /opt/propria/sistema/logs.py "
                    "manutencao; ls " + LOGS, "FIMEXC", 120)
        print("EXC-SEG:", s[-700:].replace("\n", " | "), flush=True)
        nota("auto-exclusao: dias fixture APAGADOS",
             "2026-11-28.log" not in s and
             "2026-12-01.log" not in s)
        nota("auto-exclusao: resumo-2026-11.md PRESERVADO",
             "resumo-2026-11.md" in s)
        nota("auto-exclusao: resumo-parcial-2026-12.md gerado",
             "resumo-parcial-2026-12.md" in s)
        ok, s = cmd(g, "grep -a 'logs-apagados' " + LOGS +
                    "/$(date +%F).log; python3 "
                    "/opt/propria/sistema/evento.py verificar",
                    "FIMEXC2", 60)
        nota("exclusao registrada no dia (logs-apagados)",
             "logs-apagados" in s)
        nota("corrente INTEGRA apos a exclusao", "INTEGRA" in s)
        # --- SSH recusado -> seguranca ---
        import subprocess
        with open("/tmp/askpass111.sh", "w") as f:
            f.write("#!/bin/sh\necho senhaErrada111\n")
        os.chmod("/tmp/askpass111.sh", 0o755)
        env = dict(os.environ, SSH_ASKPASS="/tmp/askpass111.sh",
                   SSH_ASKPASS_REQUIRE="force", DISPLAY=":0")
        r = subprocess.run(
            ["ssh", "-o", "StrictHostKeyChecking=no",
             "-o", "UserKnownHostsFile=/dev/null",
             "-o", "PreferredAuthentications=password",
             "-o", "PubkeyAuthentication=no",
             "-o", "NumberOfPasswordPrompts=1",
             "-o", "ConnectTimeout=15",
             "-p", "2223", "nas@127.0.0.1", "true"],
            capture_output=True, text=True, timeout=60, env=env)
        nota("SSH com senha errada RECUSADO pelo guest",
             r.returncode != 0 and
             ("denied" in (r.stderr + r.stdout).lower() or
              "refused" in (r.stderr + r.stdout).lower() or
              "closed" in (r.stderr + r.stdout).lower()))
        print("SSH-SEG:", (r.stderr + r.stdout)[-300:].replace(
            "\n", " | "), flush=True)
        time.sleep(3)
        ok, s = cmd(g, "python3 /opt/propria/sistema/logs.py "
                    "manutencao; grep -a 'seguranca' " + LOGS +
                    "/$(date +%F).log | tail -3", "FIMSSH", 120)
        print("SSHLOG-SEG:", s[-600:].replace("\n", " | "),
              flush=True)
        nota("SSH recusado virou linha de SEGURANCA no dia",
             "seguranca | ssh | login-recusado" in s)
        with open(os.path.join(BASE, "logs",
                               "transcript-f4.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    qual = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    if qual in ("tudo", "fase1"):
        fase1()
    if qual in ("tudo", "fase2"):
        fase2()
    if qual in ("fase2b",):
        fase2b()
    if qual in ("fase3",):
        fase3()
    if qual in ("fase4",):
        fase4()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)

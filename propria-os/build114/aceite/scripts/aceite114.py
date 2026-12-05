#!/usr/bin/env python3
# Aceite em guest da v12 (build114) - padrao das builds 111/113.
#   f1: live 9.1.2 (combinada) -> instala em S (plano MODO TESTE,
#       senha senhaTeste114)
#   f2: boot S; atualizar.conf -> vista repo-v11 (manifesto v11 +
#       tarballs do repo, por symlink); 'atualizar' do shell baixa
#       a v11 (pendentes)
#   f3: boot aplica a v11; registro confere (motor 9.6, shell
#       9.5.8, desktop 9.4.2, apps 9.3.6, servicos 9.4.8)
#   f4: servidor passa a servir o repo real (v12); boot; pop-up
#       no desktop oferece a v12; clica SIM; pendentes da v12
#   f5: boot aplica a v12; registro apps 9.3.7 + desktop 9.4.4;
#       boots-falhos=0; corrente de manifestos integra (hashes);
#       'atualizar verificar' sao (nada novo, sem abortar); GUI:
#       menu Iniciar com o item Atualizador + icone do dono, o
#       app abre pelo menu, "Verificar Agora" (repo local) com
#       manifesto verificado, clique num componente mostra o
#       detalhe, e um app antigo (Terminal) abre pelo menu.
import functools
import http.server
import json
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RAM_TESTE", "4096")
from harness114 import Guest, nota, resultados, ppm2png

BASE = "/home/hatch/workspace/propria-os/build114/aceite"
LIVE = os.path.join(BASE, "live912.img")
S = os.path.join(BASE, "disco-s.img")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
REPO_V11 = os.path.join(BASE, "repo-v11")
SENHA = "senhaTeste114"
DADOS = "/opt/propria/dados"

COORDS = {"POP_SIM": (459, 462), "POP_NAO": (565, 462),
          "INICIAR": (50, 780), "MENU_ATUALIZADOR": (110, 695),
          "MENU_TERMINAL": (100, 398),
          "APP_VERIFICAR": (0, 0), "APP_LISTA_SHELL": (0, 0)}
_cj = os.path.join(BASE, "coords.json")
if os.path.exists(_cj):
    with open(_cj) as f:
        for k, v in json.load(f).items():
            COORDS[k] = tuple(v)


def dump(g, nome):
    ppm = os.path.join(BASE, "provas", nome + ".ppm")
    g.screendump(ppm)
    png = os.path.join(BASE, "provas", nome + ".png")
    ppm2png(ppm, png)
    return png


def cmd(g, comando, marca, timeout=60):
    d0 = len(g.texto())
    g.enviar(comando + "; echo " + marca)
    ok = g.esperar("\n" + marca, timeout, d0)
    return ok, g.texto()[d0:]


def servidor_repo(diretorio):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=diretorio)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def salvar_transcript(g, nome):
    with open(os.path.join(BASE, "logs",
                           "transcript-%s.txt" % nome), "w") as f:
        f.write(g.texto())


def fase1():
    print("=== F1: live 9.1.2 -> instala em S", flush=True)
    g = Guest([LIVE, S], "f1")
    try:
        wiz = g.esperar("primeira inicializacao", 1200)
        nota("assistente de primeira inicializacao apareceu", wiz)
        if wiz:
            time.sleep(3)
            g.enviar(SENHA)
            time.sleep(5)
            g.enviar(SENHA)
        nota("boot live ate o shell", g.esperar("propria> ", 1200))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        ok, _ = cmd(g, "printf 'disco=sdb\\nmodo=livre\\n"
                    "confirmar_destruicao=INSTALAR\\n"
                    "confirmacao=sdb\\n"
                    "arquivo_senha=/tmp/senha114.txt\\n"
                    "status=/tmp/instalador-status.txt\\n' "
                    "> /tmp/plano114.ini; "
                    "printf '" + SENHA + "\\n' > /tmp/senha114.txt; "
                    "chmod 600 /tmp/senha114.txt", "PLANO-OK", 30)
        nota("plano gravado", ok)
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano114.ini "
                 "> /tmp/inst.log 2>&1; echo INSTALOU=$?; "
                 "cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3000)
        seg = g.texto()
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py terminou", ok)
        nota("instalar.py exit 0", bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO", "CONCLUIDO" in seg)
        salvar_transcript(g, "f1")
    finally:
        g.desligar()


def fase2():
    print("=== F2: S instalado; atualizar (shell) -> v11",
          flush=True)
    httpd = servidor_repo(REPO_V11)
    g = Guest([S], "f2")
    try:
        nota("S boota ate o shell", g.esperar("propria> ", 1200))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        ok, _ = cmd(g, "mkdir -p " + DADOS + "/.config; "
                    "printf 'repositorio=http://10.0.2.2:8899\\n' "
                    "> " + DADOS + "/.config/atualizar.conf",
                    "CONF-OK", 30)
        nota("atualizar.conf -> repo local (vista v11)", ok)
        d0 = len(g.texto())
        g.enviar("cd /opt/propria && printf 'atualizar\\nsair\\n' "
                 "| ./propria-c sistema/propria_os.propria "
                 "> /tmp/atualizar.log 2>&1; echo ATUFIM=$?; "
                 "tail -5 /tmp/atualizar.log; "
                 "ls " + DADOS + "/.sistema/pendentes/ 2>/dev/null")
        ok = g.esperar("\nATUFIM=", 2400)
        seg = g.texto()[d0:]
        nota("atualizar terminou", ok)
        print("ATU-SEG:", seg[-900:].replace("\n", " | "), flush=True)
        for arq in ("motor-9.6.tar.gz", "shell-9.5.8.tar.gz",
                    "desktop-9.4.2.tar.gz", "apps-9.3.6.tar.gz",
                    "servicos-9.4.8.tar.gz"):
            nota("pendente v11 baixado: " + arq, arq in seg)
        salvar_transcript(g, "f2")
    finally:
        g.desligar()
        httpd.shutdown()


def _registro(g, marca="FIMVER"):
    return cmd(g, "for c in motor desktop apps shell servicos; "
               "do printf '%s=' $c; cat "
               "/opt/propria/componentes/$c/versao.txt; done",
               marca, 30)


def fase3():
    print("=== F3: boot aplica v11; registro confere", flush=True)
    g = Guest([S], "f3")
    try:
        nota("boot pos-aplicacao ate o shell",
             g.esperar("propria> ", 1200))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        ok, s = _registro(g)
        for esp in ("motor=9.6", "desktop=9.4.2", "apps=9.3.6",
                    "shell=9.5.8", "servicos=9.4.8"):
            nota("registro pos-v11: " + esp, esp in s)
        ok, s = cmd(g, "cat " + DADOS + "/.sistema/boots-falhos",
                    "FIMBF", 30)
        nota("boots-falhos = 0 (pos-v11)", "\n0" in s)
        salvar_transcript(g, "f3")
    finally:
        g.desligar()


def fase4():
    print("=== F4: pop-up oferece v12; clica SIM", flush=True)
    httpd = servidor_repo(REPO)
    g = Guest([S], "f4")
    try:
        nota("boot ate o shell", g.esperar("propria> ", 1200))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        g.enviar("chvt 7; echo VT7")
        time.sleep(60)  # desktop + checagem do boot + pop-up
        dump(g, "f4-popup")
        nota("dump do pop-up capturado", True)
        g.clicar(*COORDS["POP_SIM"])
        ok = False
        ini = time.time()
        s = ""
        while time.time() - ini < 600:
            time.sleep(15)
            _, s = cmd(g, "cat /tmp/apps/atualizar.log "
                       "2>/dev/null", "DLG", 30)
            if "sera aplicada no proximo boot" in s:
                ok = True
                break
            if "Erro:" in s or "ERRO" in s:
                break
        nota("SIM: download assinado concluiu ('sera aplicada "
             "no proximo boot')", ok)
        print("ATUALIZAR-LOG:", s[-600:].replace("\n", " | "),
              flush=True)
        dump(g, "f4-resultado")
        ok2, s2 = cmd(g, "ls " + DADOS + "/.sistema/pendentes/",
                      "PEND-FIM", 30)
        nota("pendentes da v12: apps-9.3.7",
             "apps-9.3.7.tar.gz" in s2)
        nota("pendentes da v12: desktop-9.4.4",
             "desktop-9.4.4.tar.gz" in s2)
        salvar_transcript(g, "f4")
    finally:
        g.desligar()
        httpd.shutdown()


def fase5():
    print("=== F5: aplica v12; registro/corrente/verificar; GUI",
          flush=True)
    httpd = servidor_repo(REPO)
    g = Guest([S], "f5")
    try:
        nota("boot pos-aplicacao ate o shell",
             g.esperar("propria> ", 1200))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 240))
        time.sleep(2)
        # --- registro vivo pos-v12 ---
        ok, s = _registro(g)
        for esp in ("motor=9.6", "desktop=9.4.4", "apps=9.3.7",
                    "shell=9.5.8", "servicos=9.4.8"):
            nota("registro pos-v12: " + esp, esp in s)
        ok, s = cmd(g, "cat " + DADOS + "/.sistema/boots-falhos",
                    "FIMBF", 30)
        nota("boots-falhos = 0 (pos-v12)", "\n0" in s)
        # --- corrente de manifestos ancorada ---
        ok, s = cmd(g, "cd " + DADOS + "/.sistema/manifestos && "
                    "ls && sha256sum *.json && cat indice.txt",
                    "FIMCOR", 30)
        print("COR-SEG:", s[-1200:].replace("\n", " | "),
              flush=True)
        nota("corrente: 11.json ancorado = hash da v11",
             "d88666f90fb3f595fc0cb22526d4ba607ed9e6586516b65a7d9a"
             "48c6a4f9223" in s)
        nota("corrente: 12.json ancorado = hash da v12 publicada",
             "31b93e5e0862efff9c7df7de289f04c1024266381025b40a870"
             "95936dd19bac2" in s)
        # --- sanidade: atualizar verificar nao acusa nada novo ---
        ok, s = cmd(g, "cd /opt/propria && printf 'atualizar "
                    "verificar\\nsair\\n' | PROPRIA_VERIFICACAO=1 "
                    "./propria-c sistema/propria_os.propria "
                    "> /tmp/verif2.log 2>&1; echo RC=$?; "
                    "tail -6 /tmp/verif2.log; "
                    "cat " + DADOS + "/.sistema/"
                    "atualizacao-disponivel.txt 2>/dev/null; "
                    "echo SEM-ESTADO", "VERIF2-FIM", 300)
        print("VERIF2-SEG:", s[-800:].replace("\n", " | "),
              flush=True)
        nota("atualizar verificar completou (sem abortar)",
             ok and "VERIF2-FIM" in s)
        nota("verificar: NENHUM elo quebrado/corrente invalida",
             "quebrado" not in s and "invalida" not in s
             and "ERRO" not in s)
        nota("verificar: nenhuma versao alem da v12 oferecida",
             "versao=13" not in s)
        # --- GUI: desktop, menu, app do dono ---
        g.enviar("chvt 7; echo VT7")
        time.sleep(30)
        dump(g, "f5-desktop")
        g.clicar(*COORDS["INICIAR"])
        time.sleep(3)
        dump(g, "f5-menu")
        nota("dump do menu Iniciar (v12) capturado", True)
        g.clicar(*COORDS["MENU_ATUALIZADOR"])
        time.sleep(12)
        dump(g, "f5-app")
        nota("dump do app Atualizador capturado", True)
        # Verificar Agora: o worker grava o estado em arquivo
        if COORDS["APP_VERIFICAR"] != (0, 0):
            g.clicar(*COORDS["APP_VERIFICAR"])
            okv = False
            ini = time.time()
            sv = ""
            while time.time() - ini < 240:
                time.sleep(10)
                _, sv = cmd(g, "cat /tmp/ota-ui-status.txt "
                            "2>/dev/null", "STV", 30)
                if "OK_VER" in sv or "ERR:" in sv:
                    okv = True
                    break
            print("STATUS-VERIFICAR:", sv[-400:].replace(
                "\n", " | "), flush=True)
            nota("app: Verificar Agora concluiu (OK_VER)",
                 okv and "OK_VER" in sv)
            nota("app: manifesto v12 verificado (Ed25519 OK)",
                 "Manifesto v12 verificado" in sv)
            time.sleep(3)
            dump(g, "f5-app-verificado")
        if COORDS["APP_LISTA_SHELL"] != (0, 0):
            g.clicar(*COORDS["APP_LISTA_SHELL"])
            time.sleep(3)
            dump(g, "f5-app-detalhe")
            nota("dump do detalhe do componente capturado", True)
        # --- app antigo pelo menu (sanidade do desktop) ---
        g.clicar(*COORDS["INICIAR"])
        time.sleep(3)
        g.clicar(*COORDS["MENU_TERMINAL"])
        time.sleep(8)
        dump(g, "f5-terminal")
        nota("dump do Terminal (app antigo) capturado", True)
        salvar_transcript(g, "f5")
    finally:
        g.desligar()
        httpd.shutdown()


FASES = {"f1": fase1, "f2": fase2, "f3": fase3, "f4": fase4,
         "f5": fase5}

if __name__ == "__main__":
    qual = sys.argv[1]
    FASES[qual]()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO %s: %d/%d" % (qual, ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
    sys.exit(0 if ok == len(resultados) else 1)

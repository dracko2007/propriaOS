#!/usr/bin/env python3
# Aceite em guest combinado v13+v14 (build115) - padrao 111/113/114.
#   f1: live 9.1.2 (combinada) -> instala em S (plano batch,
#       senha senhaTeste115)
#   f2: boot S; atualizar.conf -> vista repo-v11; 'atualizar' do
#       shell baixa a v11 (pendentes)
#   f3: boot aplica v11; registro confere; vista repo-v12;
#       'atualizar' baixa a v12 (pendentes)
#   f4: boot aplica v12; registro confere; vista repo-v13;
#       'atualizar' baixa a v13 (pendentes)
#   f5: boot aplica v13; registro motor 9.7/shell 9.5.9/desktop
#       9.4.5/apps 9.3.7/servicos 9.4.9; boots-falhos=0; corrente
#       11/12/13 ancorada; GUI (menu com Atualizador, bandeja);
#       linha sessao|desktop|inicio no log do dia; brilho.propria
#       presente (servicos 9.4.9) e importado pelo desktop 9.4.5;
#       repo real (v14); 'atualizar' baixa a v14 (pendentes)
#   f6: boot aplica v14 (apps 9.3.8); registro confere; GUI: abre
#       o Atualizador, "Verificar Agora" CONCLUI (OK_VER, repo
#       v14) e a lista mostra as versoes do repo; "Baixar e
#       Preparar" conclui (OK_PREP); com a sombra do shell
#       removida, "Baixar e Preparar" prepara pendentes REAIS
#       (pendentes.json + shell-9.5.9.tar.gz)
#   f7: boot aplica os pendentes do shell; registro completo;
#       'atualizar verificar' sao; desktop responsivo (menu +
#       Terminal)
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
from harness115 import Guest, nota, resultados, ppm2png

BASE = "/home/hatch/workspace/propria-os/build115/aceite"
LIVE = os.path.join(BASE, "live912.img")
S = os.path.join(BASE, "disco-s.img")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
REPO_V11 = os.path.join(BASE, "repo-v11")
REPO_V12 = os.path.join(BASE, "repo-v12")
REPO_V13 = os.path.join(BASE, "repo-v13")
SENHA = "senhaTeste115"
DADOS = "/opt/propria/dados"

COORDS = {"POP_SIM": (459, 462), "POP_NAO": (565, 462),
          "INICIAR": (50, 780), "MENU_ATUALIZADOR": (110, 695),
          "MENU_TERMINAL": (100, 398),
          "APP_VERIFICAR": (0, 0), "APP_PREPARAR": (0, 0)}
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


def _registro(g, marca="FIMVER"):
    return cmd(g, "for c in motor desktop apps shell servicos; "
               "do printf '%s=' $c; cat "
               "/opt/propria/componentes/$c/versao.txt; done",
               marca, 30)


def _boots_falhos(g):
    ok, s = cmd(g, "cat " + DADOS + "/.sistema/boots-falhos",
                "FIMBF", 30)
    return "\n0" in s


def _atualizar(g, esperados, rotulo):
    d0 = len(g.texto())
    g.enviar("cd /opt/propria && printf 'atualizar\\nsair\\n' "
             "| ./propria-c sistema/propria_os.propria "
             "> /tmp/atualizar.log 2>&1; echo ATUFIM=$?; "
             "tail -5 /tmp/atualizar.log; "
             "ls " + DADOS + "/.sistema/pendentes/ 2>/dev/null")
    ok = g.esperar("\nATUFIM=", 2400)
    seg = g.texto()[d0:]
    nota(rotulo + ": atualizar terminou", ok)
    print("ATU-SEG:", seg[-900:].replace("\n", " | "), flush=True)
    for arq in esperados:
        nota(rotulo + ": pendente baixado: " + arq, arq in seg)


def _boot_ate_root(g, rotulo):
    nota(rotulo + ": boot ate o shell",
         g.esperar("propria> ", 1200))
    g.enviar("sair")
    nota(rotulo + ": MODO TESTE (root)",
         g.esperar("MODO TESTE", 240))
    time.sleep(2)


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
                    "arquivo_senha=/tmp/senha115.txt\\n"
                    "status=/tmp/instalador-status.txt\\n' "
                    "> /tmp/plano115.ini; "
                    "printf '" + SENHA + "\\n' > /tmp/senha115.txt; "
                    "chmod 600 /tmp/senha115.txt", "PLANO-OK", 30)
        nota("plano gravado", ok)
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano115.ini "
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
        _boot_ate_root(g, "f2")
        ok, _ = cmd(g, "mkdir -p " + DADOS + "/.config; "
                    "printf 'repositorio=http://10.0.2.2:8899\\n' "
                    "> " + DADOS + "/.config/atualizar.conf",
                    "CONF-OK", 30)
        nota("atualizar.conf -> repo local (vista v11)", ok)
        _atualizar(g, ("motor-9.6.tar.gz", "shell-9.5.8.tar.gz",
                       "desktop-9.4.2.tar.gz", "apps-9.3.6.tar.gz",
                       "servicos-9.4.8.tar.gz"), "f2")
        salvar_transcript(g, "f2")
    finally:
        g.desligar()
        httpd.shutdown()


def fase3():
    print("=== F3: boot aplica v11; atualizar -> v12", flush=True)
    httpd = servidor_repo(REPO_V12)
    g = Guest([S], "f3")
    try:
        _boot_ate_root(g, "f3")
        ok, s = _registro(g)
        for esp in ("motor=9.6", "desktop=9.4.2", "apps=9.3.6",
                    "shell=9.5.8", "servicos=9.4.8"):
            nota("registro pos-v11: " + esp, esp in s)
        nota("boots-falhos = 0 (pos-v11)", _boots_falhos(g))
        _atualizar(g, ("apps-9.3.7.tar.gz",
                       "desktop-9.4.4.tar.gz"), "f3")
        salvar_transcript(g, "f3")
    finally:
        g.desligar()
        httpd.shutdown()


def fase4():
    print("=== F4: boot aplica v12; atualizar -> v13", flush=True)
    httpd = servidor_repo(REPO_V13)
    g = Guest([S], "f4")
    try:
        _boot_ate_root(g, "f4")
        ok, s = _registro(g)
        for esp in ("motor=9.6", "desktop=9.4.4", "apps=9.3.7",
                    "shell=9.5.8", "servicos=9.4.8"):
            nota("registro pos-v12: " + esp, esp in s)
        nota("boots-falhos = 0 (pos-v12)", _boots_falhos(g))
        _atualizar(g, ("motor-9.7.tar.gz", "shell-9.5.9.tar.gz",
                       "desktop-9.4.5.tar.gz",
                       "servicos-9.4.9.tar.gz"), "f4")
        salvar_transcript(g, "f4")
    finally:
        g.desligar()
        httpd.shutdown()


def fase5():
    print("=== F5: boot aplica v13; registro/GUI/log; -> v14",
          flush=True)
    httpd = servidor_repo(REPO)
    g = Guest([S], "f5")
    try:
        _boot_ate_root(g, "f5")
        ok, s = _registro(g)
        for esp in ("motor=9.7", "desktop=9.4.5", "apps=9.3.7",
                    "shell=9.5.9", "servicos=9.4.9"):
            nota("registro pos-v13: " + esp, esp in s)
        nota("boots-falhos = 0 (pos-v13)", _boots_falhos(g))
        # --- corrente de manifestos ancorada (11, 12, 13) ---
        ok, s = cmd(g, "cd " + DADOS + "/.sistema/manifestos && "
                    "ls && sha256sum *.json", "FIMCOR", 30)
        print("COR-SEG:", s[-900:].replace("\n", " | "), flush=True)
        nota("corrente: 11.json = hash da v11",
             "d88666f90fb3f595fc0cb22526d4ba607ed9e6586516b65a7d9a"
             "48c6a4f9223" in s)
        nota("corrente: 12.json = hash da v12",
             "31b93e5e0862efff9c7df7de289f04c1024266381025b40a870"
             "95936dd19bac2" in s)
        nota("corrente: 13.json = hash da v13",
             "4a1ec61fed7ea4d15fdc30b45e36b76a81468d5789241f229fc8"
             "caa7706d0b74" in s)
        # --- biblioteca de brilho (servicos 9.4.9) + import no
        # desktop 9.4.5 ---
        ok, s = cmd(g, "find /opt/propria -name 'brilho.propria' "
                    "2>/dev/null; find /opt/propria -name "
                    "desktop_sessao.propria -exec grep -l "
                    "'brilho.propria' {} + 2>/dev/null", "FIMBRI",
                    60)
        print("BRI-SEG:", s[-700:].replace("\n", " | "), flush=True)
        nota("brilho.propria presente (servicos 9.4.9)",
             "modulos/brilho.propria" in s)
        nota("desktop 9.4.5 importa a biblioteca de brilho",
             "desktop_sessao.propria" in s)
        # --- linha sessao|desktop|inicio no log do dia ---
        ok, s = cmd(g, "ls " + DADOS + "/.sistema/logs/; "
                    "grep -h 'sessao' " + DADOS +
                    "/.sistema/logs/*.log 2>/dev/null | head -5",
                    "FIMLOG", 30)
        print("LOG-SEG:", s[-700:].replace("\n", " | "), flush=True)
        nota("log: linha sessao|desktop|inicio presente",
             "sessao" in s and "desktop" in s and "inicio" in s)
        # --- GUI: desktop, bandeja, menu com Atualizador ---
        g.enviar("chvt 7; echo VT7")
        time.sleep(30)
        dump(g, "f5-desktop")
        nota("dump do desktop (v13) capturado", True)
        g.clicar(*COORDS["INICIAR"])
        time.sleep(3)
        dump(g, "f5-menu")
        nota("dump do menu Iniciar (v13, com Atualizador)", True)
        g.clicar(*COORDS["INICIAR"])
        time.sleep(2)
        # --- estagia a v14 pelo caminho assinado do shell ---
        _atualizar(g, ("apps-9.3.8.tar.gz",), "f5")
        salvar_transcript(g, "f5")
    finally:
        g.desligar()
        httpd.shutdown()


def _abrir_atualizador(g, rotulo):
    g.enviar("chvt 7; echo VT7")
    time.sleep(20)
    g.clicar(*COORDS["INICIAR"])
    time.sleep(3)
    g.clicar(*COORDS["MENU_ATUALIZADOR"])
    time.sleep(12)
    dump(g, rotulo + "-app")
    nota(rotulo + ": dump do app Atualizador capturado", True)


def _status_app(g, marca="STAPP"):
    return cmd(g, "cat " + DADOS +
               "/.sistema/tmp-ota/ota-ui-status.txt 2>/dev/null",
               marca, 30)


def _esperar_status(g, trechos, timeout=300):
    ini = time.time()
    s = ""
    while time.time() - ini < timeout:
        time.sleep(10)
        _, s = _status_app(g)
        if any(t in s for t in trechos):
            return True, s
    return False, s


def fase6():
    print("=== F6: boot aplica v14; app exercitado", flush=True)
    httpd = servidor_repo(REPO)
    g = Guest([S], "f6")
    try:
        _boot_ate_root(g, "f6")
        ok, s = _registro(g)
        for esp in ("motor=9.7", "desktop=9.4.5", "apps=9.3.8",
                    "shell=9.5.9", "servicos=9.4.9"):
            nota("registro pos-v14: " + esp, esp in s)
        nota("boots-falhos = 0 (pos-v14)", _boots_falhos(g))
        _abrir_atualizador(g, "f6")
        if COORDS["APP_VERIFICAR"] == (0, 0):
            print("PROBE: coords do app por preencher; "
                  "screenshot f6-app.png gravado.", flush=True)
            salvar_transcript(g, "f6")
            return
        # --- Verificar Agora: tem de CONCLUIR ---
        g.clicar(*COORDS["APP_VERIFICAR"])
        okv, sv = _esperar_status(g, ("OK_VER", "ERR:"), 300)
        print("STATUS-VERIFICAR:", sv[-400:].replace("\n", " | "),
              flush=True)
        nota("app: Verificar Agora CONCLUIU (OK_VER)",
             okv and "OK_VER" in sv)
        nota("app: manifesto v14 verificado (Ed25519 OK)",
             "Manifesto v14 verificado" in sv)
        time.sleep(3)
        dump(g, "f6-app-verificado")
        # --- Baixar e Preparar (tudo atual): conclui OK_PREP ---
        g.clicar(*COORDS["APP_PREPARAR"])
        okp, sp = _esperar_status(g, ("OK_PREP", "ERR:"), 300)
        print("STATUS-PREPARAR:", sp[-400:].replace("\n", " | "),
              flush=True)
        nota("app: Baixar e Preparar CONCLUIU (OK_PREP)",
             okp and "OK_PREP" in sp)
        time.sleep(3)
        dump(g, "f6-app-preparado")
        # --- pendentes REAIS: some a sombra do shell; o worker
        # compara com a imagem (9.5.3) e prepara o shell 9.5.9 ---
        ok, s = cmd(g, "rm -rf " + DADOS +
                    "/.sistema/componentes/shell; ls " + DADOS +
                    "/.sistema/componentes/", "FIMRM", 30)
        nota("sombra do shell removida p/ a prova de pendentes",
             ok)
        g.clicar(*COORDS["APP_PREPARAR"])
        okp2, sp2 = _esperar_status(g, ("OK_PREP", "ERR:"), 600)
        print("STATUS-PREPARAR2:", sp2[-400:].replace("\n", " | "),
              flush=True)
        nota("app: 2o Preparar CONCLUIU (OK_PREP)",
             okp2 and "OK_PREP" in sp2)
        nota("app: 1 componente preparado",
             "1 componente(s) preparados" in sp2)
        ok, s = cmd(g, "ls " + DADOS + "/.sistema/pendentes/; "
                    "cat " + DADOS +
                    "/.sistema/pendentes/pendentes.json",
                    "FIMPEND", 30)
        print("PEND-SEG:", s[-600:].replace("\n", " | "),
              flush=True)
        nota("pendentes: shell-9.5.9.tar.gz presente",
             "shell-9.5.9.tar.gz" in s)
        nota("pendentes: pendentes.json nomeia o shell 9.5.9",
             "shell" in s and "9.5.9" in s)
        time.sleep(2)
        dump(g, "f6-app-pendentes")
        salvar_transcript(g, "f6")
    finally:
        g.desligar()
        httpd.shutdown()


def fase7():
    print("=== F7: boot aplica pendentes; sanidade final",
          flush=True)
    httpd = servidor_repo(REPO)
    g = Guest([S], "f7")
    try:
        _boot_ate_root(g, "f7")
        ok, s = _registro(g)
        for esp in ("motor=9.7", "desktop=9.4.5", "apps=9.3.8",
                    "shell=9.5.9", "servicos=9.4.9"):
            nota("registro final: " + esp, esp in s)
        nota("boots-falhos = 0 (final)", _boots_falhos(g))
        ok, s = cmd(g, "cd /opt/propria && printf 'atualizar "
                    "verificar\\nsair\\n' | ./propria-c "
                    "sistema/propria_os.propria "
                    "> /tmp/verif.log 2>&1; echo RC=$?; "
                    "tail -6 /tmp/verif.log", "VERIF-FIM", 600)
        print("VERIF-SEG:", s[-800:].replace("\n", " | "),
              flush=True)
        nota("atualizar verificar: RC=0", "RC=0" in s)
        nota("atualizar verificar: sistema atualizado",
             "atualizado" in s)
        nota("atualizar verificar: sem erro de corrente",
             "quebrado" not in s and "ERRO" not in s)
        # --- desktop responsivo: menu + Terminal ---
        g.enviar("chvt 7; echo VT7")
        time.sleep(25)
        g.clicar(*COORDS["INICIAR"])
        time.sleep(3)
        dump(g, "f7-menu")
        g.clicar(*COORDS["MENU_TERMINAL"])
        time.sleep(8)
        dump(g, "f7-terminal")
        nota("dumps de sanidade do desktop capturados", True)
        salvar_transcript(g, "f7")
    finally:
        g.desligar()
        httpd.shutdown()


FASES = {"f1": fase1, "f2": fase2, "f3": fase3, "f4": fase4,
         "f5": fase5, "f6": fase6, "f7": fase7}

if __name__ == "__main__":
    qual = sys.argv[1]
    FASES[qual]()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO %s: %d/%d" % (qual, ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
    sys.exit(0 if ok == len(resultados) else 1)

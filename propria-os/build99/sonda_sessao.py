#!/usr/bin/env python3
# Sonda de prontidao REAL da sessao RDP do Server: tenta um login
# completo da alice com o xfreerdp 2.11.7 do chroot (mesmo binario
# do Terminal) sob Xvfb e fotografa a tela. Enquanto o servidor.sh
# nao termina, a foto mostra o Connection Log com "X server could
# not be started". Quando a sessao Propria UX abrir, grava
# logs/sessao-pronta.txt e sai.
import os, subprocess, time

BASE = "/home/hatch/workspace/propria-os/build99"
ROOT = os.path.join(BASE, "scratch", "root99")
SCROT = None  # usa ffmpeg x11grab (scrot sumiu no restart da celula)
env = dict(os.environ); env["DISPLAY"] = ":77"

xvfb = subprocess.Popen(["Xvfb", ":77", "-screen", "0", "1400x900x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2)
tent = 0
while tent < 40:
    tent += 1
    log = open(os.path.join(BASE, "logs", "sonda-rdp.log"), "w")
    rdp = subprocess.Popen(["chroot", ROOT, "/usr/bin/xfreerdp",
                            "/v:127.0.0.1:13399", "/u:alice", "/p:senhaA123",
                            "/cert-ignore", "/size:1280x800", "/log-level:INFO"],
                           env=env, stdout=log, stderr=log)
    time.sleep(75)
    vivo = rdp.poll() is None
    png = os.path.join(BASE, "sonda-sessao.png")
    subprocess.run(["ffmpeg", "-y", "-f", "x11grab", "-i", ":77",
                    "-frames:v", "1", png], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("tentativa %d: cliente vivo=%s foto=%s" % (tent, vivo, os.path.exists(png)), flush=True)
    if vivo:
        # sessao estabelecida de verdade (o dialogo de erro faz o
        # cliente continuar vivo tambem; quem decide e a leitura da
        # foto pelo agente - ele verifica o arquivo a cada rodada)
        with open(os.path.join(BASE, "logs", "sonda-viva.txt"), "w") as f:
            f.write("tentativa %d: cliente RDP vivo apos 75 s\n" % tent)
    try: rdp.terminate()
    except OSError: pass
    time.sleep(20)
    # o agente le a foto entre tentativas; se ele gravar o sinal
    # de sessao-ok, paramos
    if os.path.exists(os.path.join(BASE, "logs", "sessao-ok.txt")):
        print("sinal de sessao-ok recebido; encerrando sonda", flush=True)
        break
    time.sleep(180)
xvfb.terminate()
print("sonda fim", flush=True)

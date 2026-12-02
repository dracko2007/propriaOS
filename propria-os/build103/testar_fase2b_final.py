#!/usr/bin/env python3
# Fase 2b FINAL (build103): persistencia Wi-Fi pura contra os artefatos
# FINAIS publicados (manifesto v9 sha 489993ee..., shell 9.5.2
# aec928b3...). A fase2b anterior (13/13) correu contra uma iteracao
# anterior do manifesto; esta rodada fecha a lacuna.
# Fixture: dados-952.img ja esta no estado "v9 aplicado + rede.conf
# com RedeTeste salva" (verificado via debugfs antes da rodada).
# Boot SEM cabo (-nic none): o boot-apply do shell deve reconectar
# o Wi-Fi salvo sozinho; listar mostra a RedeTeste; desligar encerra.
# Uso: python3 testar_fase2b_final.py
# Regras da celula: matar SO o proprio PID do QEMU (nunca pkill);
# ISOLINUX parado no prompt 'boot:' -> o digitador do Guest digita
# 'lts' via sendkey; logs com flush a cada linha.
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testar_relistar2 as T

BASE = T.BASE
DADOS = T.DADOS
SENHA = T.SENHA
RES = os.path.join(BASE, "logs", "aceite103-fase2b-final.log")

resultados = []
def nota(nome, ok, detalhe=""):
    resultados.append((nome, bool(ok)))
    linha = ("OK: " if ok else "FALHOU: ") + nome + ((" :: " + detalhe) if detalhe else "")
    print(linha, flush=True)
    with open(RES, "a") as f: f.write(linha + "\n")

# Os helpers importados usam T.nota; desvia para o nosso log.
T.nota = nota
Guest = T.Guest
shell_cmd = T.shell_cmd
salva_transcript = T.salva_transcript
checagens_disco = T.checagens_disco
checagens_wifi_disco = T.checagens_wifi_disco

def wifi_status_ate(g, trecho, tentativas=4, pausa=20, timeout=180):
    for k in range(tentativas):
        ok, seg = shell_cmd(g, "wifi status", "Rede: ", timeout)
        if trecho in seg: return True, seg
        print("wifi status: tentativa %d sem %r; aguardando %ds" % (k + 1, trecho, pausa), flush=True)
        time.sleep(pausa)
    return False, seg

def wifi_listar_tentativas(g, tentativas=5, pausa=10):
    for k in range(tentativas):
        ok, seg = shell_cmd(g, "wifi listar", "Redes Wi-Fi visiveis", 240)
        if ok and "RedeTeste" in seg: return True, seg
        print("listar: tentativa %d sem RedeTeste; aguardando %ds" % (k + 1, pausa), flush=True)
        time.sleep(pausa)
    return False, seg

def fase2b_final():
    print("=== FASE 2b FINAL (boot sem cabo, artefatos finais v9) ===", flush=True)
    g = None
    try:
        g = Guest(no_net=True)
        print("QEMU pid=%d (sem rede cabeada)" % g.pid, flush=True)
        nota("boot-sem-cabo: shell abriu", g.esperar("propria> ", 1500))
        time.sleep(30)  # boot-apply (rede.sh aplicar) em segundo plano
        ok, seg = wifi_status_ate(g, "Rede: Wi-Fi RedeTeste (IP 192.168.77.")
        nota("boot-sem-cabo: wifi status conectado SEM conectar manual", ok)
        print("SEG-WIFISTATUS-SEMCABO:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "rede", "192.168.77.", 120)
        nota("boot-sem-cabo: rede mostra wlan0 com 192.168.77.10 e NENHUM eth0",
             ok and "eth0:" not in seg and "inet 192.168.77.10" in seg)
        print("SEG-REDE-SEMCABO:", seg[-300:], flush=True)
        ok, seg = wifi_listar_tentativas(g)
        nota("boot-sem-cabo: wifi listar mostra RedeTeste (pos-conexao)", ok)
        print("SEG-LISTAR-SEMCABO:", seg[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot-sem-cabo: desligar: mensagem do shell", okmsg)
        nota("boot-sem-cabo: VM desligou", g.aguardar_saida(240))
        g.vivo = False
        pth = salva_transcript(g, "transcript-fase2b-final.txt")
        with open(pth) as f: txt = f.read()
        nota("fase2b-final: senha ausente do transcript completo", SENHA not in txt)
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
    time.sleep(2)
    d = checagens_disco("pos-fase2b-final", "9.5.2")
    checagens_wifi_disco("pos-fase2b-final")
    nota("pos-fase2b-final: rede-boot.log registra Wi-Fi (boot-apply)",
         "Wi-Fi (RedeTeste)" in d["rede_boot"] or "wifi" in d["rede_boot"].lower())

if __name__ == "__main__":
    os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
    with open(RES, "w") as f: f.write("=== FASE 2b FINAL ===\n")
    fase2b_final()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO fase2b-final: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(RES, "a") as f: f.write("=== RESULTADO fase2b-final: %d/%d ===\n" % (ok, len(resultados)))

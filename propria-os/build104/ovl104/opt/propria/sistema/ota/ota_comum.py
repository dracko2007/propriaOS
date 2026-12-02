# ota_comum.py - constantes e log do sistema OTA do Propria OS 9.0.
# Parte do nucleo OTA (so na imagem, nunca num componente atualizavel).
import os, time

DADOS = "/opt/propria/dados"
SIS = os.path.join(DADOS, ".sistema")
COMPONENTES = os.path.join(SIS, "componentes")
ANTERIORES = os.path.join(SIS, "anteriores")
PENDENTES = os.path.join(SIS, "pendentes")
LOG = os.path.join(SIS, "ota.log")
CONTADOR = os.path.join(SIS, "boots-falhos")
AGUARDANDO = os.path.join(SIS, "aguardando-boot-ok")
IMAGEM_COMPONENTES = "/opt/propria/componentes"


def dados_montados():
    return os.path.ismount(DADOS)


def log(msg):
    linha = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        os.makedirs(SIS, exist_ok=True)
        with open(LOG, "a") as f:
            f.write(linha + "\n")
    except OSError:
        pass
    print("ota: " + msg)


def ler_contador():
    try:
        with open(CONTADOR) as f:
            return int(f.read().strip() or "0")
    except (OSError, ValueError):
        return 0


def gravar_contador(n):
    try:
        with open(CONTADOR, "w") as f:
            f.write(str(n) + "\n")
    except OSError:
        pass

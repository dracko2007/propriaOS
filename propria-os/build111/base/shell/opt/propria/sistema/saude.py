# saude.py - saude dos discos do NAS (Etapa 6, B).
#
# Usado pelo comando `discos` do shell e pelo app Saude (GUI).
# Para cada disco inteiro de /proc/partitions (sda, vda, nvme0n1...):
#   modelo (smartctl -i), SMART (smartctl -H: PASSED/FAILED) e
#   temperatura (smartctl -A) quando o smartctl souber responder.
# Sem SMART de verdade (ex.: disco virtual do QEMU), a linha diz
# "SMART indisponivel" - nunca inventa resultado.
# Tambem: espaco do disco de dados (df) e estado da corrente de
# eventos (evento.py, D2).
#
# Saida (uma linha por item, separador |):
#   DISCO|sda|modelo|SMART PASSED|42C
#   DISCO|sdb|desconhecido|SMART indisponivel|--
#   DADOS|livre=<n>|usado=<n>|total=<n>
#   EVENTOS|integra|<n>          ou  EVENTOS|quebrada|<seq>
import os, re, shutil, subprocess, sys

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import evento as _evento
except Exception:
    _evento = None


def discos():
    nomes = []
    try:
        with open("/proc/partitions") as f:
            for linha in f:
                p = linha.split()
                if len(p) == 4 and re.fullmatch(
                        r"(sd[a-z]|vd[a-z]|hd[a-z]|nvme\d+n\d+|mmcblk\d+)",
                        p[3]):
                    nomes.append(p[3])
    except OSError:
        pass
    return sorted(set(nomes))


def smartctl(dev):
    try:
        r = subprocess.run(["smartctl", "-H", "-A", "-i", "/dev/" + dev],
                           capture_output=True, text=True, timeout=30)
        return r.stdout + r.stderr
    except Exception:
        return ""


def analisar(dev, texto):
    modelo, saude, temp = "desconhecido", "SMART indisponivel", "--"
    for linha in texto.splitlines():
        l = linha.strip()
        if modelo == "desconhecido":
            for chave in ("Device Model:", "Model Number:", "Model Family:"):
                if l.startswith(chave):
                    modelo = l.split(":", 1)[1].strip()
        if "overall-health" in l or "SMART Health Status" in l:
            if "PASSED" in l or l.endswith("OK"):
                saude = "SMART PASSED"
            elif "FAILED" in l:
                saude = "SMART FAILED"
        if temp == "--":
            if "Temperature_Celsius" in l or "Airflow_Temperature" in l:
                p = l.split()
                if len(p) >= 10 and p[9].isdigit():
                    temp = p[9] + "C"
            elif l.startswith("Current Drive Temperature"):
                m = re.search(r"(\d+)", l.split(":", 1)[1])
                if m:
                    temp = m.group(1) + "C"
            elif l.startswith("Temperature:"):
                m = re.search(r"(\d+)", l.split(":", 1)[1])
                if m:
                    temp = m.group(1) + "C"
    return modelo, saude, temp


def main():
    texto = len(sys.argv) > 1 and sys.argv[1] == "texto"
    for dev in discos():
        modelo, saude, temp = analisar(dev, smartctl(dev))
        if texto:
            linha = "%s: %s" % (dev, saude)
            if temp != "--":
                linha += ", " + temp
            if modelo != "desconhecido":
                linha += " (%s)" % modelo
            print(linha)
        else:
            print("DISCO|%s|%s|%s|%s" % (dev, modelo, saude, temp))
    if texto:
        return 0
    alvo = DADOS if os.path.isdir(DADOS) else "/"
    try:
        u = shutil.disk_usage(alvo)
        g = 1073741824.0
        print("DADOS|livre=%.1f GiB|usado=%.1f GiB|total=%.1f GiB" % (u.free / g, u.used / g, u.total / g))
    except OSError:
        print("DADOS|indisponivel")
    if _evento is not None:
        ok, n, seq, _linha = _evento.verificar()
        if ok:
            print("EVENTOS|integra|%d" % n)
        else:
            print("EVENTOS|quebrada|%s" % seq)
    else:
        print("EVENTOS|indisponivel|0")
    return 0


if __name__ == "__main__":
    sys.exit(main())

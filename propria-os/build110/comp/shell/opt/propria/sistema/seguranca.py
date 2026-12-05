# seguranca.py - vigilancia de seguranca do atualizador (Etapa 6, C).
#
# Compara os pacotes apk INSTALADOS com a base de seguranca oficial
# do Alpine (secdb) da release 3.21:
#   https://secdb.alpinelinux.org/v3.21/main.json
#   https://secdb.alpinelinux.org/v3.21/community.json
# Formato real do secdb: {"packages": [{"pkg": {"name": N,
#   "secfixes": {"<versao-corrigida>": ["CVE-...", ...]}}}]}.
# Pacote instalado com versao ABAIXO de uma versao corrigida =
# AVISO (nome, instalada, corrigida, CVEs daquela correcao).
# A comparacao de versoes usa `apk version -t` (a regra oficial do
# apk); sem apk no PATH, usa um comparador interno equivalente
# simplificado (so para testes fora do guest).
#
# Cache: a ultima copia boa fica em dados/.sistema/secdb/ com a data
# em secdb-data.txt. Copia com menos de 24 h e usada direto (e o que
# torna o aceite reproduzivel com um secdb-fixture semeado); copia
# velha ou ausente -> baixa do oficial; se a rede falhar, usa o
# cache mesmo velho e DIZ que usou.
#
# REGRA DO USUARIO: isto SO AVISA. Nada aqui instala, baixa pacote
# apk nem altera o sistema.
#
# Saida:
#   SECDB-FONTE cache <data> | download <data> | cache-fallback <data>
#   AVISO <nome> instalado=<v> corrigido=<v> cves=<lista>
#   AVISOS <n>   |   NENHUM-AVISO   |   SECDB-INDISPONIVEL
import json, os, subprocess, sys, time, urllib.request

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
CACHE = os.path.join(DADOS, ".sistema", "secdb")
BASE = "https://secdb.alpinelinux.org/v3.21"
ARQS = ["main.json", "community.json"]
FRESCURA_S = 24 * 3600


def _data_cache():
    try:
        with open(os.path.join(CACHE, "secdb-data.txt")) as f:
            return f.read().strip()
    except OSError:
        return ""


def _baixar():
    os.makedirs(CACHE, exist_ok=True)
    baixados = {}
    for nome in ARQS:
        with urllib.request.urlopen(BASE + "/" + nome, timeout=30) as r:
            baixados[nome] = r.read()
    for nome, conteudo in baixados.items():
        with open(os.path.join(CACHE, nome), "wb") as f:
            f.write(conteudo)
    data = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(CACHE, "secdb-data.txt"), "w") as f:
        f.write(data + "\n")
    return data


def obter_secdb():
    """Retorna (lista_de_pacotes_secdb, fonte) ou (None, None)."""
    data = _data_cache()
    fresco = False
    if data:
        try:
            t = time.mktime(time.strptime(data, "%Y-%m-%d %H:%M:%S"))
            fresco = (time.time() - t) < FRESCURA_S
        except ValueError:
            fresco = False
    fonte = None
    if fresco and all(os.path.isfile(os.path.join(CACHE, a)) for a in ARQS):
        fonte = "cache " + data
    else:
        try:
            fonte = "download " + _baixar()
        except Exception:
            if all(os.path.isfile(os.path.join(CACHE, a)) for a in ARQS):
                fonte = "cache-fallback " + (data or "sem data")
            else:
                return None, None
    pacotes = []
    for nome in ARQS:
        with open(os.path.join(CACHE, nome), encoding="utf-8") as f:
            doc = json.load(f)
        for entrada in doc.get("packages", []):
            pkg = entrada.get("pkg", {})
            if pkg.get("name") and pkg.get("secfixes"):
                pacotes.append((pkg["name"], pkg["secfixes"]))
    return pacotes, fonte


def instalados():
    db = os.environ.get("PROPRIA_APK_DB", "/lib/apk/db/installed")
    res = {}
    nome = None
    try:
        with open(db, encoding="utf-8", errors="replace") as f:
            for linha in f:
                linha = linha.strip()
                if linha.startswith("P:"):
                    nome = linha[2:]
                elif linha.startswith("V:") and nome:
                    res[nome] = linha[2:]
                    nome = None
    except OSError:
        pass
    return res


_tem_apk = None


def _vercmp_fallback(a, b):
    # Comparador simplificado de versoes apk (tokens numericos/alpha).
    import re
    def tok(v):
        rev = 0
        m = re.search(r"-r(\d+)$", v)
        if m:
            rev = int(m.group(1))
            v = v[:m.start()]
        partes = [(0, int(t)) if t.isdigit() else (1, t)
                  for t in re.findall(r"\d+|[a-zA-Z]+", v)]
        return partes + [(0, rev)]
    ta, tb = tok(a), tok(b)
    for x, y in zip(ta, tb):
        if x != y:
            return -1 if x < y else 1
    return (len(ta) > len(tb)) - (len(ta) < len(tb))


def menor(a, b):
    """True se a versao a < b (regra do apk quando disponivel)."""
    global _tem_apk
    if _tem_apk is None:
        try:
            subprocess.run(["apk", "version", "-t", "1.0", "1.0"],
                           capture_output=True, timeout=10)
            _tem_apk = True
        except Exception:
            _tem_apk = False
    if _tem_apk:
        try:
            r = subprocess.run(["apk", "version", "-t", a, b],
                               capture_output=True, text=True, timeout=10)
            return r.stdout.strip() == "<"
        except Exception:
            pass
    return _vercmp_fallback(a, b) < 0


def main():
    pacotes, fonte = obter_secdb()
    if pacotes is None:
        print("SECDB-INDISPONIVEL")
        return 0
    print("SECDB-FONTE " + fonte)
    indice = dict(pacotes)
    avisos = []
    for nome, instalada in sorted(instalados().items()):
        if nome not in indice:
            continue
        corrigida, cves = None, []
        for fv, lista in indice[nome].items():
            if menor(instalada, fv):
                if corrigida is None or menor(corrigida, fv):
                    corrigida, cves = fv, list(lista)
        if corrigida:
            avisos.append((nome, instalada, corrigida, cves))
    for nome, inst, corr, cves in avisos:
        mostra = ",".join(cves[:6])
        if len(cves) > 6:
            mostra += ",+%d" % (len(cves) - 6)
        print("AVISO %s instalado=%s corrigido=%s cves=%s"
              % (nome, inst, corr, mostra))
    if avisos:
        print("AVISOS %d" % len(avisos))
    else:
        print("NENHUM-AVISO")
    return 0


if __name__ == "__main__":
    sys.exit(main())

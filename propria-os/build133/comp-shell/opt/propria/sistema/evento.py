# evento.py - log de eventos encadeado por hashes (Etapa 6, D2).
#
# Arquivo: dados/.sistema/eventos.log, uma linha por evento:
#   seq|instante|evento|hash_anterior|hash_linha
#   hash_linha = sha256("seq|instante|evento|hash_anterior")
#   genesis: hash_anterior = 64 zeros.
# Qualquer adulteracao de uma linha quebra a corrente DAQUELA linha
# em diante; a verificacao aponta a seq/linha exata da quebra.
#
# Uso:
#   evento.py registrar <texto do evento>
#   evento.py verificar          -> "INTEGRA N" ou "QUEBRADA seq=X linha=Y"
#   evento.py ultimos [n]        -> ultimas n linhas (puras)
#   evento.py espelhar           -> espelha ota.log (aplicada/rollback)
#                                   para a corrente, com offset proprio.
import hashlib, os, sys, time

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
SIS = os.path.join(DADOS, ".sistema")
ARQ = os.path.join(SIS, "eventos.log")
ZEROS = "0" * 64


def _ler_linhas():
    try:
        with open(ARQ, encoding="utf-8", errors="replace") as f:
            return [l.rstrip("\n") for l in f if l.strip()]
    except OSError:
        return []


def verificar():
    """Retorna (ok, n, seq_quebra, linha_quebra)."""
    linhas = _ler_linhas()
    anterior = ZEROS
    for idx, linha in enumerate(linhas, 1):
        partes = linha.split("|")
        if len(partes) != 5:
            return (False, len(linhas), idx, idx)
        seq, instante, evento, h_ant, h_linha = partes
        if h_ant != anterior:
            return (False, len(linhas), seq, idx)
        esperado = hashlib.sha256(
            ("%s|%s|%s|%s" % (seq, instante, evento, h_ant)).encode()
        ).hexdigest()
        if esperado != h_linha:
            return (False, len(linhas), seq, idx)
        anterior = h_linha
    return (True, len(linhas), None, None)


def registrar(evento):
    evento = " ".join(str(evento).split())  # sem | nem quebras
    os.makedirs(SIS, exist_ok=True)
    trava = ARQ + ".lock"
    for _ in range(100):
        try:
            os.mkdir(trava)
            break
        except FileExistsError:
            time.sleep(0.05)
    try:
        linhas = _ler_linhas()
        if linhas:
            ult = linhas[-1].split("|")
            seq = int(ult[0]) + 1
            anterior = ult[4]
        else:
            seq, anterior = 1, ZEROS
        instante = time.strftime("%Y-%m-%d %H:%M:%S")
        base = "%d|%s|%s|%s" % (seq, instante, evento, anterior)
        h = hashlib.sha256(base.encode()).hexdigest()
        with open(ARQ, "a", encoding="utf-8") as f:
            f.write(base + "|" + h + "\n")
        return seq
    finally:
        try:
            os.rmdir(trava)
        except OSError:
            pass


def espelhar():
    """Le ota.log a partir do offset guardado e registra na corrente
    os eventos de atualizacao aplicada e de rollback. Idempotente."""
    ota = os.path.join(SIS, "ota.log")
    off_arq = os.path.join(SIS, "eventos-ota.offset")
    try:
        with open(off_arq) as f:
            off = int(f.read().strip() or "0")
    except (OSError, ValueError):
        off = 0
    try:
        with open(ota, encoding="utf-8", errors="replace") as f:
            f.seek(0, 2)
            if off > f.tell():
                off = 0
            f.seek(off)
            novas = f.readlines()
            novo_off = f.tell()
    except OSError:
        return 0
    n = 0
    for linha in novas:
        texto = linha.strip()
        if "ROLLBACK executado" in texto:
            registrar("rollback: " + texto[:110])
            n += 1
        elif "atualizacao aplicada" in texto:
            registrar("atualizacao-aplicada: " + texto[:110])
            n += 1
    os.makedirs(SIS, exist_ok=True)
    with open(off_arq, "w") as f:
        f.write(str(novo_off) + "\n")
    return n


def main():
    if len(sys.argv) < 2:
        print("uso: evento.py registrar|verificar|ultimos|espelhar")
        return 2
    cmd = sys.argv[1]
    if cmd == "registrar":
        registrar(" ".join(sys.argv[2:]))
        print("registrado")
    elif cmd == "verificar":
        ok, n, seq, linha = verificar()
        if ok:
            print("INTEGRA %d" % n)
        else:
            print("QUEBRADA seq=%s linha=%s total=%d" % (seq, linha, n))
    elif cmd == "ultimos":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        for l in _ler_linhas()[-n:]:
            print(l)
    elif cmd == "espelhar":
        print("espelhados %d" % espelhar())
    return 0


if __name__ == "__main__":
    sys.exit(main())

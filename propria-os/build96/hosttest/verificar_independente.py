# Verificacao INDEPENDENTE do lista.json (host): implementacao
# separada de Merkle + sha256 dos arquivos + openssl verify com a
# publica exportada. Uso:
#   verificar_independente.py <dir_midia> <arquivo_esperado...>
# Sai 0 se tudo confere; imprime o veredito linha a linha.
import hashlib, json, os, subprocess, sys

MIDIA = sys.argv[1]


def merkle(hashes):
    # mesma especificacao documentada, codigo escrito do zero:
    # pares sha256(esq||dir); impar promovida; vazia = sha256("").
    if not hashes:
        return hashlib.sha256(b"").hexdigest()
    nivel = [bytes.fromhex(h) for h in hashes]
    while len(nivel) > 1:
        prox = []
        i = 0
        while i + 1 < len(nivel):
            prox.append(hashlib.sha256(nivel[i] + nivel[i + 1]).digest())
            i += 2
        if i < len(nivel):
            prox.append(nivel[i])
        nivel = prox
    return nivel[0].hex()


def main():
    with open(os.path.join(MIDIA, "lista.json"), encoding="utf-8") as f:
        doc = json.load(f)
    entradas = sorted(doc["arquivos"], key=lambda e: e["nome"])
    ok = True
    for e in entradas:
        p = os.path.join(MIDIA, e["nome"])
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
        confere = h.hexdigest() == e["sha256"] and \
            os.path.getsize(p) == e["tamanho"]
        print("arquivo %s: sha256 %s (lista %s)" % (
            e["nome"], "CONFERE" if confere else "DIFERE",
            e["sha256"][:16]))
        ok = ok and confere
    raiz = merkle([e["sha256"] for e in entradas])
    print("merkle recalculada: %s" % raiz)
    print("merkle na lista   : %s" % doc["merkle_raiz"])
    print("raiz: %s" % ("CONFERE" if raiz == doc["merkle_raiz"] else "DIFERE"))
    ok = ok and raiz == doc["merkle_raiz"]
    canon = json.dumps({"arquivos": entradas,
                        "merkle_raiz": doc["merkle_raiz"]},
                       sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode("utf-8")
    with open("/tmp/canon-host.bin", "wb") as f:
        f.write(canon)
    with open("/tmp/canon-host.sig", "wb") as f:
        f.write(bytes.fromhex(doc["assinatura"]))
    r = subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin",
         "-inkey", os.path.join(MIDIA, "lista.json.pub"), "-rawin",
         "-in", "/tmp/canon-host.bin", "-sigfile", "/tmp/canon-host.sig"],
        capture_output=True, text=True)
    sig_ok = r.returncode == 0 and "Verified Successfully" in (
        r.stdout + r.stderr)
    print("assinatura (openssl, publica exportada): %s"
          % ("VALIDA" if sig_ok else "INVALIDA"))
    ok = ok and sig_ok
    print("VEREDITO: %s" % ("INTEGRA" if ok else "FALHOU"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

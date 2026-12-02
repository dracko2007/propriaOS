#!/usr/bin/env python3
"""Ponte do sistema: liga as regras escritas em Propria ao cliente torrent.

Camadas:
  Propria (suas regras) -> esta ponte (Python) -> qBittorrent Web API -> rede torrent

Uso:
  python3 gerenciador_torrent.py            # mostra o estado e o que faria
  python3 gerenciador_torrent.py --aplicar  # aplica pausa/retomada conforme a meta

Configure endereco/credenciais do qBittorrent pelas variaveis de ambiente
QBIT_URL (padrao http://localhost:8080), QBIT_USER e QBIT_PASS.
Semeie apenas conteudo que voce tem direito de distribuir.
"""
import json, os, sys, urllib.request, urllib.error, http.cookiejar

BASE = os.environ.get("QBIT_URL", "http://localhost:8080").rstrip("/")
META_RATIO = float(os.environ.get("META_RATIO", "2.0"))

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def post(path, data):
    req = urllib.request.Request(BASE + path, data=urllib.parse.urlencode(data).encode())
    return opener.open(req, timeout=10).read().decode()

def get_json(path):
    with opener.open(BASE + path, timeout=10) as r:
        return json.loads(r.read().decode())

def main():
    aplicar = "--aplicar" in sys.argv
    user, pw = os.environ.get("QBIT_USER", ""), os.environ.get("QBIT_PASS", "")
    try:
        if user:
            post("/api/v2/auth/login", {"username": user, "password": pw})
        torrents = get_json("/api/v2/torrents/info")
    except (urllib.error.URLError, OSError) as e:
        print(f"qBittorrent nao alcancavel em {BASE}: {e}")
        print("Instale/abra o qBittorrent no NAS e ative a Web UI para gerenciar de verdade.")
        return 1
    for t in torrents:
        ratio = t.get("ratio", 0)
        acao = "continuar semeando" if ratio < META_RATIO else "meta atingida"
        print(f"{t['name']}: ratio {ratio:.2f} (meta {META_RATIO}) -> {acao}")
        if aplicar and ratio >= META_RATIO and t["state"] not in ("pausedUP", "stoppedUP"):
            post("/api/v2/torrents/stop", {"hashes": t["hash"]})
            print("  pausado.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

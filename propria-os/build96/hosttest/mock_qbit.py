# Mock minimo da WebAPI do qBittorrent para teste de bancada.
# Guarda os torrents adicionados em memoria; info devolve estado
# "uploading" (semeando) para hashes conhecidos.
import json, re, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

TORRENTS = {}  # infohash -> dict


def bdecode(data, i=0):
    c = data[i:i + 1]
    if c == b"i":
        j = data.index(b"e", i)
        return int(data[i + 1:j]), j + 1
    if c == b"l":
        out, i = [], i + 1
        while data[i:i + 1] != b"e":
            v, i = bdecode(data, i)
            out.append(v)
        return out, i + 1
    if c == b"d":
        out, i = {}, i + 1
        while data[i:i + 1] != b"e":
            k, i = bdecode(data, i)
            v, i = bdecode(data, i)
            out[k] = v
        return out, i + 1
    j = data.index(b":", i)
    n = int(data[i:j])
    return data[j + 1:j + 1 + n], j + 1 + n


import hashlib


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/api/v2/app/version"):
            self._resp(200, b"v5.0.0-mock")
        elif self.path.startswith("/api/v2/torrents/info"):
            m = re.search(r"hashes=([0-9a-f]+)", self.path)
            h = m.group(1) if m else ""
            lst = [TORRENTS[h]] if h in TORRENTS else []
            self._resp(200, json.dumps(lst).encode())
        else:
            self._resp(404, b"")

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path.startswith("/api/v2/torrents/add"):
            # extrai o .torrent do multipart (unico bloco bencode d8:)
            ini = corpo.find(b"d8:announce")
            if ini < 0:
                ini = corpo.find(b"\r\n\r\nd")
                ini += 4
            torrent, _fim = bdecode(corpo, ini)
            info_b = torrent[b"info"]
            # infohash: precisa do bencode cru do info; re-bencoda
            # (o mock so confere plausibilidade, nao o hash exato)
            import io

            def benc(o):
                if isinstance(o, int):
                    return b"i" + str(o).encode() + b"e"
                if isinstance(o, bytes):
                    return str(len(o)).encode() + b":" + o
                if isinstance(o, list):
                    return b"l" + b"".join(benc(x) for x in o) + b"e"
                if isinstance(o, dict):
                    p = [b"d"]
                    for k in sorted(o):
                        p.append(benc(k))
                        p.append(benc(o[k]))
                    p.append(b"e")
                    return b"".join(p)

            ih = hashlib.sha1(benc(info_b)).hexdigest()
            TORRENTS[ih] = {"hash": ih, "name": info_b[b"name"].decode(),
                            "state": "uploading",
                            "size": info_b[b"length"]}
            with open("/tmp/mock-adds.log", "a") as f:
                f.write(ih + " " + info_b[b"name"].decode() + "\n")
            self._resp(200, b"Ok.")
        elif self.path.startswith("/api/v2/torrents/delete"):
            m = re.search(rb"hashes=([0-9a-f]+)", corpo)
            if m:
                TORRENTS.pop(m.group(1).decode(), None)
            self._resp(200, b"")
        else:
            self._resp(404, b"")

    def _resp(self, cod, corpo):
        self.send_response(cod)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


HTTPServer(("127.0.0.1", 18080), H).serve_forever()

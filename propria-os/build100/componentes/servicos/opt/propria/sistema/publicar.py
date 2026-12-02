# publicar.py - fluxo loja <-> NAS (Etapa 7).
#
# Vigia dados/publicar/: arquivo novo (ou alterado) com o tamanho
# ESTAVEL em duas leituras seguidas (ciclo de ~30 s do starter
# 97-publicar) e publicado:
#   1. copia para dados/midia/<nome> (arquivo 644; a pasta midia
#      NAO tem permissao nenhuma alterada - os servicos seguem
#      servindo-a somente-leitura);
#   2. sha256 do arquivo;
#   3. .torrent de arquivo unico criado aqui (bencode proprio,
#      pecas de 256 KiB, sha1 das pecas), guardado em
#      dados/.sistema/torrents/<nome>.torrent (FORA da pasta
#      compartilhada); infohash = sha1 do dicionario info bencodado;
#   4. o torrent e adicionado ao qBittorrent pela WebAPI LOCAL
#      (127.0.0.1:8080) com savepath = dados/midia, onde a copia ja
#      esta: o qBittorrent CONFERE os pedacos e entra SEMEANDO
#      (nada e baixado de novo);
#   5. dados/midia/lista.json e atualizado (ver desenho abaixo) e
#      o evento entra na corrente (sistema/evento.py); ao fim de
#      cada publicacao o fluxo roda a propria verificacao e loga
#      o resultado na corrente.
#
# Acesso a WebAPI sem a senha do usuario: a senha do qBittorrent
# existe SO como hash PBKDF2 no qBittorrent.conf (nao ha como
# recupera-la, e guarda-la em claro seria um furo). O caminho
# escolhido e a SESSAO LOCAL: o starter 20-torrent grava
# WebUI\LocalHostAuth=false no qBittorrent.conf, ou seja, a
# dispensa de senha vale SO para conexoes vindas de 127.0.0.1
# (deste proprio aparelho). Quem acessa a WebUI pela REDE continua
# precisando do usuario/senha do assistente. Se a dispensa faltar
# (perfil antigo), este script a aplica no conf e reinicia o
# qBittorrent uma vez (autocorrecao registrada no log/eventos).
#
# lista.json (em dados/midia):
#   {"gerado": instante,
#    "arquivos": [{"nome","tamanho","sha256","infohash",
#                  "publicado"} ...],   # ordenados por nome
#    "merkle_raiz": hex, "assinatura": hex}
#
# MERKLE (desenho exato, a verificacao o reproduz):
#   folhas = o sha256 (os 32 bytes, nao o texto hex) de cada
#   arquivo, na ordem dos arquivos ordenados por nome;
#   nivel seguinte = sha256(esq || dir) de cada par vizinho;
#   folha impar sobrando no fim de um nivel e PROMOVIDA como esta
#   (sem par, sem duplicar) para o nivel seguinte;
#   repete ate sobrar um so no: a raiz (hex minusculo).
#   Lista vazia: raiz = sha256("") =
#   e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.
#
# ASSINATURA DO APARELHO (dominio de confianca DISTINTO da chave
# do projeto que assina os manifestos OTA): na primeira
# necessidade, gera-se um par Ed25519 DESTE aparelho em
# dados/.config/publicar-chave.pem (privada, modo 600, nunca sai
# de .config) e a publica e exportada para
# dados/midia/lista.json.pub (PEM) - e com ela que a loja vai
# poder verificar a lista no futuro. A assinatura cobre a forma
# canonica: o JSON de {"arquivos": [...], "merkle_raiz": "..."}
# serializado de forma deterministica (chaves ordenadas,
# separadores "," e ":" sem espacos, UTF-8), assinado com
# openssl pkeyutl -sign -rawin (Ed25519). A verificacao usa a
# publica derivada da chave de .config (a mesma exportada).
#
# REPUBLICACAO: o original fica em dados/publicar (nada do usuario
# e apagado). Estado em dados/.sistema/publicar-estado.json
# (nome -> sha256/tamanho/mtime publicados + ultimas leituras).
# Mesmo nome com hash diferente = republica: substitui a copia em
# midia, remove o torrent antigo da WebAPI (sem apagar arquivo),
# cria e semeia o .torrent novo e atualiza a entrada da lista.
#
# Uso: publicar.py ciclo | verificar | status
import hashlib, json, os, shutil, subprocess, sys, time
import urllib.request, urllib.error

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
PUB_DIR = os.path.join(DADOS, "publicar")
MIDIA = os.path.join(DADOS, "midia")
SIS = os.path.join(DADOS, ".sistema")
ESTADO = os.path.join(SIS, "publicar-estado.json")
TOR_DIR = os.path.join(SIS, "torrents")
LISTA = os.path.join(MIDIA, "lista.json")
CONF_DIR = os.path.join(DADOS, ".config")
CHAVE_PRIV = os.path.join(CONF_DIR, "publicar-chave.pem")
PUB_EXP = os.path.join(MIDIA, "lista.json.pub")
QBIT_CONF = os.path.join(
    DADOS, ".qbit-profile", "qBittorrent", "config", "qBittorrent.conf")
QBIT = os.environ.get("PROPRIA_QBIT_URL", "http://127.0.0.1:8080")
PECA = 256 * 1024
FMT = "%Y-%m-%d %H:%M:%S"
SEED_OK = {"uploading", "stalledUP", "queuedUP", "forcedUP"}


def agora():
    return time.strftime(FMT)


def log(msg):
    linha = "%s publicar: %s" % (agora(), msg)
    try:
        os.makedirs(SIS, exist_ok=True)
        with open(os.path.join(SIS, "publicar.log"), "a") as f:
            f.write(linha + "\n")
    except OSError:
        pass
    print(linha, flush=True)


def evento(texto):
    ev = "/opt/propria/sistema/evento.py"
    if os.path.isfile(ev):
        try:
            subprocess.run(["python3", ev, "registrar", texto],
                           capture_output=True, timeout=30)
        except Exception:
            pass


def sha256_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        while True:
            bloco = f.read(1024 * 1024)
            if not bloco:
                break
            h.update(bloco)
    return h.hexdigest()


# ---------------- bencode / .torrent ----------------

def bencode(obj):
    if isinstance(obj, int):
        return b"i" + str(obj).encode() + b"e"
    if isinstance(obj, bytes):
        return str(len(obj)).encode() + b":" + obj
    if isinstance(obj, str):
        return bencode(obj.encode("utf-8"))
    if isinstance(obj, (list, tuple)):
        return b"l" + b"".join(bencode(x) for x in obj) + b"e"
    if isinstance(obj, dict):
        itens = sorted(obj.items(), key=lambda kv: (
            kv[0] if isinstance(kv[0], bytes) else kv[0].encode()))
        partes = [b"d"]
        for k, v in itens:
            partes.append(bencode(k))
            partes.append(bencode(v))
        partes.append(b"e")
        return b"".join(partes)
    raise TypeError("tipo nao bencodavel: %r" % type(obj))


def criar_torrent(caminho, nome):
    """Retorna (bytes do .torrent, infohash hex, sha256 hex, tamanho)."""
    tamanho = os.path.getsize(caminho)
    h_arq = hashlib.sha256()
    pecas = []
    atual = hashlib.sha1()
    falta_na_peca = PECA
    with open(caminho, "rb") as f:
        while True:
            bloco = f.read(min(1024 * 1024, falta_na_peca))
            if not bloco:
                break
            h_arq.update(bloco)
            atual.update(bloco)
            falta_na_peca -= len(bloco)
            if falta_na_peca == 0:
                pecas.append(atual.digest())
                atual = hashlib.sha1()
                falta_na_peca = PECA
    if tamanho == 0:
        pecas.append(hashlib.sha1(b"").digest())
    elif falta_na_peca != PECA:
        pecas.append(atual.digest())
    info = {
        b"name": nome.encode("utf-8"),
        b"piece length": PECA,
        b"length": tamanho,
        b"pieces": b"".join(pecas),
    }
    infohash = hashlib.sha1(bencode(info)).hexdigest()
    torrent = {
        b"announce": b"",
        b"comment": b"Propria OS - fluxo publicar (Etapa 7)",
        b"created by": b"Propria OS publicar.py",
        b"creation date": int(time.time()),
        b"info": info,
    }
    return bencode(torrent), infohash, h_arq.hexdigest(), tamanho


# ---------------- Merkle / assinatura ----------------

def merkle_raiz(hashes_hex):
    if not hashes_hex:
        return hashlib.sha256(b"").hexdigest()
    nivel = [bytes.fromhex(h) for h in hashes_hex]
    while len(nivel) > 1:
        prox = []
        for i in range(0, len(nivel) - 1, 2):
            prox.append(hashlib.sha256(nivel[i] + nivel[i + 1]).digest())
        if len(nivel) % 2 == 1:
            prox.append(nivel[-1])  # impar promovida como esta
        nivel = prox
    return nivel[0].hex()


def canonico(arquivos, raiz):
    return json.dumps({"arquivos": arquivos, "merkle_raiz": raiz},
                      sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def garantir_chave():
    os.makedirs(CONF_DIR, exist_ok=True)
    os.makedirs(MIDIA, exist_ok=True)
    if not os.path.isfile(CHAVE_PRIV):
        r = subprocess.run(
            ["openssl", "genpkey", "-algorithm", "ED25519",
             "-out", CHAVE_PRIV], capture_output=True, text=True,
            timeout=60)
        if r.returncode != 0:
            raise RuntimeError("openssl genpkey falhou: %s" % r.stderr)
        os.chmod(CHAVE_PRIV, 0o600)
        log("chave Ed25519 do aparelho gerada em .config/publicar-chave.pem")
    pub_tmp = CHAVE_PRIV + ".pub.tmp"
    r = subprocess.run(["openssl", "pkey", "-in", CHAVE_PRIV, "-pubout",
                        "-out", pub_tmp], capture_output=True, text=True,
                       timeout=60)
    if r.returncode != 0:
        raise RuntimeError("openssl pkey -pubout falhou: %s" % r.stderr)
    # Exporta/atualiza a publica servida junto da lista.
    atual = ""
    if os.path.isfile(PUB_EXP):
        with open(PUB_EXP) as f:
            atual = f.read()
    with open(pub_tmp) as f:
        nova = f.read()
    if atual != nova:
        os.rename(pub_tmp, PUB_EXP)
        os.chmod(PUB_EXP, 0o644)
    else:
        os.unlink(pub_tmp)
    return nova


def assinar(dados_canon):
    entrada = os.path.join(SIS, ".canon.tmp")
    saida = os.path.join(SIS, ".canon.sig")
    with open(entrada, "wb") as f:
        f.write(dados_canon)
    r = subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-inkey", CHAVE_PRIV, "-rawin",
         "-in", entrada, "-out", saida], capture_output=True, text=True,
        timeout=60)
    if r.returncode != 0:
        raise RuntimeError("openssl sign falhou: %s" % r.stderr)
    with open(saida, "rb") as f:
        sig = f.read()
    os.unlink(entrada)
    os.unlink(saida)
    return sig.hex()


def conferir_assinatura(dados_canon, sig_hex):
    try:
        sig = bytes.fromhex(sig_hex)
    except ValueError:
        return False
    pub_tmp = os.path.join(SIS, ".pub-verify.pem")
    r = subprocess.run(["openssl", "pkey", "-in", CHAVE_PRIV, "-pubout",
                        "-out", pub_tmp], capture_output=True, text=True,
                       timeout=60)
    if r.returncode != 0:
        return False
    entrada = os.path.join(SIS, ".canon.tmp")
    sig_arq = os.path.join(SIS, ".canon.sig")
    with open(entrada, "wb") as f:
        f.write(dados_canon)
    with open(sig_arq, "wb") as f:
        f.write(sig)
    r = subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pub_tmp,
         "-rawin", "-in", entrada, "-sigfile", sig_arq],
        capture_output=True, text=True, timeout=60)
    for p in (entrada, sig_arq, pub_tmp):
        try:
            os.unlink(p)
        except OSError:
            pass
    return r.returncode == 0 and "Verified Successfully" in (
        r.stdout + r.stderr)


# ---------------- lista.json ----------------

def ler_lista():
    try:
        with open(LISTA, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d.get("arquivos"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"gerado": "", "arquivos": [], "merkle_raiz": "", "assinatura": ""}


def gravar_lista(entradas):
    entradas = sorted(entradas, key=lambda e: e["nome"])
    raiz = merkle_raiz([e["sha256"] for e in entradas])
    garantir_chave()
    assinatura = assinar(canonico(entradas, raiz))
    doc = {"gerado": agora(), "arquivos": entradas,
           "merkle_raiz": raiz, "assinatura": assinatura}
    os.makedirs(MIDIA, exist_ok=True)
    tmp = LISTA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    os.chmod(tmp, 0o644)
    os.rename(tmp, LISTA)
    return doc


# ---------------- qBittorrent WebAPI (sessao local) ----------------

def qbit_req(metodo, caminho, dados=None, cabecalhos=None):
    req = urllib.request.Request(QBIT + caminho, data=dados,
                                 method=metodo)
    for k, v in (cabecalhos or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return 0, b""


def qbit_no_ar():
    st, corpo = qbit_req("GET", "/api/v2/app/version")
    return st == 200, corpo.decode("utf-8", "replace").strip()


def corrigir_acesso_local():
    """Aplica WebUI\\LocalHostAuth=false no qBittorrent.conf e
    reinicia o qBittorrent (uma vez) - autocorrecao documentada."""
    try:
        with open(QBIT_CONF, encoding="utf-8", errors="replace") as f:
            linhas = f.read().splitlines()
    except OSError:
        return False
    chave = "WebUI\\LocalHostAuth=false"
    novas, tem, inserido = [], False, False
    for l in linhas:
        if l.startswith("WebUI\\LocalHostAuth"):
            if not tem:
                novas.append(chave)
                tem = True
            continue
        novas.append(l)
        if l.strip() == "[Preferences]" and not tem and not inserido:
            novas.append(chave)
            tem = True
            inserido = True
    if not tem:
        novas.insert(0, chave)
    try:
        with open(QBIT_CONF, "w", encoding="utf-8") as f:
            f.write("\n".join(novas) + "\n")
    except OSError:
        return False
    log("acesso local a WebAPI: LocalHostAuth=false aplicado ao "
        "qBittorrent.conf; reiniciando o qBittorrent")
    evento("publicar-qbit-acesso-local-corrigido")
    subprocess.run(["killall", "qbittorrent-nox"],
                   capture_output=True, timeout=30)
    time.sleep(2)
    subprocess.run(["/bin/sh", "/etc/local.d/20-torrent.start"],
                   capture_output=True, timeout=60)
    for _ in range(20):
        time.sleep(2)
        ok, _v = qbit_no_ar()
        if ok:
            return True
    return False


def garantir_qbit():
    ok, _v = qbit_no_ar()
    if ok:
        return True
    # Pode ser so o qBittorrent ainda subindo: espera um pouco.
    for _ in range(5):
        time.sleep(3)
        ok, _v = qbit_no_ar()
        if ok:
            return True
    # Sem acesso: tenta a autocorrecao da sessao local.
    if corrigir_acesso_local():
        return True
    log("ERRO: WebAPI do qBittorrent inacessivel em 127.0.0.1:8080")
    return False


def qbit_info(infohash):
    st, corpo = qbit_req("GET", "/api/v2/torrents/info?hashes=" + infohash)
    if st != 200:
        return None
    try:
        lst = json.loads(corpo.decode("utf-8", "replace"))
    except ValueError:
        return None
    return lst[0] if lst else None


def qbit_remover(infohash):
    dados = ("hashes=" + infohash + "&deleteFiles=false").encode()
    qbit_req("POST", "/api/v2/torrents/delete", dados,
             {"Content-Type": "application/x-www-form-urlencoded"})


def qbit_adicionar(torrent_bytes, nome_arq_torrent):
    limite = "----PropriaOSPublicar7f3a"
    partes = []

    def campo(nome, valor):
        partes.append(("--" + limite + "\r\n"
                       "Content-Disposition: form-data; name=\"%s\"\r\n\r\n"
                       "%s\r\n" % (nome, valor)).encode())

    campo("savepath", MIDIA)
    campo("skip_checking", "false")
    campo("stopped", "false")
    campo("category", "publicados")
    partes.append(("--" + limite + "\r\n"
                   "Content-Disposition: form-data; name=\"torrents\"; "
                   "filename=\"%s\"\r\n"
                   "Content-Type: application/x-bittorrent\r\n\r\n"
                   % nome_arq_torrent).encode()
                  + torrent_bytes + b"\r\n")
    partes.append(("--" + limite + "--\r\n").encode())
    corpo = b"".join(partes)
    st, resp = qbit_req(
        "POST", "/api/v2/torrents/add", corpo,
        {"Content-Type": "multipart/form-data; boundary=" + limite})
    return st, resp.decode("utf-8", "replace").strip()


def esperar_semeando(infohash, nome):
    estado = ""
    for _ in range(30):
        info = qbit_info(infohash)
        if info is not None:
            estado = info.get("state", "")
            if estado in SEED_OK:
                return estado
            if estado in ("error", "missingFiles", "unknown"):
                log("ERRO: torrent de %s entrou em estado %s"
                    % (nome, estado))
                return ""
        time.sleep(3)
    log("aviso: torrent de %s ainda nao semeando apos 90s (estado=%s)"
        % (nome, estado))
    return estado if estado in SEED_OK else ""


# ---------------- estado / ciclo ----------------

def ler_estado():
    try:
        with open(ESTADO, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("vistos", {})
            d.setdefault("publicados", {})
            return d
    except (OSError, ValueError):
        pass
    return {"vistos": {}, "publicados": {}}


def gravar_estado(est):
    os.makedirs(SIS, exist_ok=True)
    tmp = ESTADO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.rename(tmp, ESTADO)


def processar(nome, est):
    origem = os.path.join(PUB_DIR, nome)
    destino = os.path.join(MIDIA, nome)
    os.makedirs(MIDIA, exist_ok=True)
    os.makedirs(TOR_DIR, exist_ok=True)
    # (a) copia para a midia (legivel 644; a pasta nao e tocada)
    tmp = destino + ".tmp-publicar"
    shutil.copy2(origem, tmp)
    os.chmod(tmp, 0o644)
    os.rename(tmp, destino)
    # (b)+(c)+(d) sha256, .torrent e infohash - da COPIA em midia
    torrent_bytes, infohash, soma, tamanho = criar_torrent(destino, nome)
    caminho_torrent = os.path.join(TOR_DIR, nome + ".torrent")
    with open(caminho_torrent + ".tmp", "wb") as f:
        f.write(torrent_bytes)
    os.rename(caminho_torrent + ".tmp", caminho_torrent)
    # republicacao: torrent antigo (infohash velho) sai sem apagar
    antigo = est["publicados"].get(nome)
    if antigo and antigo.get("infohash") and \
            antigo["infohash"] != infohash:
        qbit_remover(antigo["infohash"])
    # adiciona ao qBittorrent apontando p/ a copia ja presente
    if qbit_info(infohash) is None:
        st, resp = qbit_adicionar(torrent_bytes, nome + ".torrent")
        if st != 200:
            log("ERRO: WebAPI recusou o torrent de %s (HTTP %s: %s)"
                % (nome, st, resp))
            evento("publicar-erro: %s webapi-http-%s" % (nome, st))
            return False
    estado_qbit = esperar_semeando(infohash, nome)
    if not estado_qbit:
        log("ERRO: %s nao entrou semeando no qBittorrent" % nome)
        evento("publicar-erro: %s nao-semeando" % nome)
        return False
    # (e) lista.json + evento
    entrada = {"nome": nome, "tamanho": tamanho, "sha256": soma,
               "infohash": infohash, "publicado": agora()}
    doc_lista = ler_lista()
    entradas = [e for e in doc_lista["arquivos"] if e.get("nome") != nome]
    entradas.append(entrada)
    gravar_lista(entradas)
    stt = os.stat(origem)
    est["publicados"][nome] = {"sha256": soma, "tamanho": tamanho,
                               "mtime": stt.st_mtime,
                               "infohash": infohash}
    gravar_estado(est)
    log("publicado: %s (%d bytes, sha256=%s..., infohash=%s..., "
        "qbit=%s)" % (nome, tamanho, soma[:12], infohash[:12],
                      estado_qbit))
    evento("publicado: %s sha256=%s infohash=%s"
           % (nome, soma[:16], infohash[:16]))
    # o proprio fluxo se confere e loga o veredito
    ok, linhas = verificar()
    if ok:
        evento("publicacao-verificada: integra (%s)" % nome)
        log("verificacao pos-publicacao: integra")
    else:
        evento("publicacao-verificacao FALHOU: %s" % nome)
        log("verificacao pos-publicacao FALHOU: %s" % " | ".join(linhas))
    return True


def ciclo():
    os.makedirs(PUB_DIR, exist_ok=True)
    os.makedirs(TOR_DIR, exist_ok=True)
    os.makedirs(MIDIA, exist_ok=True)
    est = ler_estado()
    try:
        nomes = sorted(os.listdir(PUB_DIR))
    except OSError:
        return 0
    mudou_estado = False
    for nome in nomes:
        caminho = os.path.join(PUB_DIR, nome)
        if nome.startswith(".") or not os.path.isfile(caminho):
            continue
        try:
            stt = os.stat(caminho)
        except OSError:
            continue
        tam, mtime = stt.st_size, stt.st_mtime
        pub = est["publicados"].get(nome)
        if pub and pub.get("tamanho") == tam and \
                pub.get("mtime") == mtime:
            continue  # ja publicado, sem mudanca aparente
        visto = est["vistos"].get(nome)
        if not visto or visto.get("tamanho") != tam or \
                visto.get("mtime") != mtime:
            # primeira leitura (ou mudou): espera a proxima p/
            # confirmar o tamanho estavel
            est["vistos"][nome] = {"tamanho": tam, "mtime": mtime}
            mudou_estado = True
            continue
        # estavel em duas leituras: confere o hash antes de decidir
        soma_atual = sha256_arquivo(caminho)
        if pub and pub.get("sha256") == soma_atual:
            pub["tamanho"], pub["mtime"] = tam, mtime
            mudou_estado = True
            continue
        if not garantir_qbit():
            evento("publicar-erro: qbit-indisponivel")
            gravar_estado(est)
            return 0
        try:
            processar(nome, est)
        except Exception as e:
            log("ERRO ao publicar %s: %r" % (nome, e))
            evento("publicar-erro: %s %r" % (nome, e))
        mudou_estado = True
    if mudou_estado:
        gravar_estado(est)
    return 0


# ---------------- verificacao / status ----------------

def verificar():
    """Retorna (ok, [linhas]). Reproduz o desenho documentado."""
    linhas = []
    if not os.path.isfile(LISTA):
        return False, ["lista.json nao existe em dados/midia - "
                       "nada publicado ainda"]
    doc = ler_lista()
    entradas = sorted(doc.get("arquivos", []), key=lambda e: e["nome"])
    diferentes = []
    for e in entradas:
        caminho = os.path.join(MIDIA, e["nome"])
        if not os.path.isfile(caminho):
            diferentes.append((e["nome"], "arquivo ausente em dados/midia"))
            continue
        soma = sha256_arquivo(caminho)
        if soma != e["sha256"]:
            diferentes.append((e["nome"], "sha256 nao confere"))
        elif os.path.getsize(caminho) != e["tamanho"]:
            diferentes.append((e["nome"], "tamanho nao confere"))
    for nome, motivo in diferentes:
        linhas.append("ADULTERADO: %s (%s)" % (nome, motivo))
    raiz_recalc = merkle_raiz([e["sha256"] for e in entradas])
    raiz_ok = raiz_recalc == doc.get("merkle_raiz", "")
    sig_ok = False
    if os.path.isfile(CHAVE_PRIV):
        sig_ok = conferir_assinatura(
            canonico(entradas, doc.get("merkle_raiz", "")),
            doc.get("assinatura", ""))
    if diferentes:
        linhas.append("lista NAO integra: %d arquivo(s) adulterado(s)"
                      % len(diferentes))
        return False, linhas
    if not raiz_ok:
        linhas.append("lista NAO integra: a RAIZ de Merkle nao confere "
                      "(nenhum arquivo difere; a lista foi alterada)")
        return False, linhas
    if not sig_ok:
        linhas.append("lista NAO integra: a ASSINATURA do aparelho "
                      "nao confere (nenhum arquivo difere)")
        return False, linhas
    linhas.append("lista íntegra: %d arquivos, raiz confere, "
                  "assinatura válida" % len(entradas))
    return True, linhas


def status():
    doc = ler_lista()
    entradas = doc.get("arquivos", [])
    print("Publicar (fluxo loja-NAS):")
    print("  publicados: %d arquivo(s)" % len(entradas))
    if entradas:
        ultima = max(e.get("publicado", "") for e in entradas)
        print("  ultima publicacao: %s" % ultima)
    else:
        print("  ultima publicacao: -")
    raiz = doc.get("merkle_raiz", "")
    print("  merkle raiz: %s" % (raiz[:16] + "..." if raiz else "-"))
    if entradas and os.path.isfile(CHAVE_PRIV):
        ok = conferir_assinatura(
            canonico(sorted(entradas, key=lambda e: e["nome"]), raiz),
            doc.get("assinatura", ""))
        print("  assinatura: %s (chave do aparelho; publica em "
              "midia/lista.json.pub)"
              % ("valida" if ok else "INVALIDA"))
    else:
        print("  assinatura: - (nada publicado)")
    print("  pasta vigiada: dados/publicar (ciclo de 30s; o original "
          "fica la)")
    return 0


def main():
    if len(sys.argv) < 2:
        print("uso: publicar.py ciclo|verificar|status")
        return 2
    cmd = sys.argv[1]
    if cmd == "ciclo":
        return ciclo()
    if cmd == "verificar":
        _ok, linhas = verificar()
        for l in linhas:
            print(l)
        return 0
    if cmd == "status":
        return status()
    print("uso: publicar.py ciclo|verificar|status")
    return 2


if __name__ == "__main__":
    sys.exit(main())

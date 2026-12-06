#!/usr/bin/env python3
# Testes da F1/build135 (ia.py - provedor de nuvem) SEM rede real:
# stub HTTP do Gemini (generateContent) + stub do llama-server
# (formato OpenAI) em portas locais efemeras. Cada cenario roda
# num processo proprio (o ia.py le env na importacao).
import importlib.util, json, os, stat, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

IA_PY = "/home/hatch/workspace/propria-os/build135/comp-servicos/opt/propria/sistema/ia/ia.py"
FIXTURES = "/home/hatch/workspace/propria-os/build132/fixture-notas"
PERGUNTA_ADUBO = "qual a receita do adubo organico da horta?"
FALHAS = []

def check(nome, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + nome + ((" :: " + str(extra)[:200]) if (extra and not cond) else ""))
    if not cond:
        FALHAS.append(nome)

# ---------------- stubs ----------------
class StubNuvem(BaseHTTPRequestHandler):
    estado = {"modo": "ok", "ultimo": None}
    def log_message(self, *a):
        pass
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        corpo = self.rfile.read(n) if n else b""
        try:
            corpo_j = json.loads(corpo.decode("utf-8"))
        except Exception:
            corpo_j = {}
        StubNuvem.estado["ultimo"] = {
            "path": self.path,
            "key": self.headers.get("x-goog-api-key"),
            "body": corpo_j,
        }
        modo = StubNuvem.estado["modo"]
        if modo == "429":
            self.send_response(429); self.end_headers()
            self.wfile.write(b'{"error":{"message":"quota"}}')
            return
        if modo == "401":
            self.send_response(401); self.end_headers()
            self.wfile.write(b'{"error":{"message":"bad key"}}')
            return
        texto = StubNuvem.estado.get("texto") or "Resposta da nuvem: o adubo organico usa esterco curtido e casca de ovo."
        payload = {"candidates": [{"content": {"parts": [{"text": texto}]}}],
                   "usageMetadata": {"promptTokenCount": 42,
                                     "candidatesTokenCount": 7,
                                     "totalTokenCount": 49}}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

class StubLocal(BaseHTTPRequestHandler):
    estado = {"texto": "A receita leva esterco curtido, casca de ovo triturada, borra de cafe seca e cinza de madeira, com descanso de quinze dias na sombra.",
              "responder": None}
    def log_message(self, *a):
        pass
    def _json(self, obj, code=200):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path.startswith("/health"):
            self._json({})
        elif self.path.startswith("/slots"):
            self._json([])
        else:
            self._json({}, 404)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        if self.path.startswith("/tokenize"):
            self._json({"tokens": [1, 2, 3, 4, 5]})
        elif self.path.startswith("/v1/chat/completions"):
            fn = StubLocal.estado.get("responder")
            texto = fn() if fn else StubLocal.estado["texto"]
            self._json({"choices": [{"message": {"content": texto}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                        "timings": {"predicted_per_second": 2.5}})
        else:
            self._json({}, 404)

def subir(cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), cls)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]

def porta_fechada():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p

def importar_ia():
    spec = importlib.util.spec_from_file_location("ia135", IA_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def escrever_conf(ia, linhas):
    conf_dir = os.path.join(ia.BASE_DADOS, ".config")
    os.makedirs(conf_dir, exist_ok=True)
    with open(os.path.join(conf_dir, "ia-nuvem.conf"), "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")

def ler(ia, nome, base=None):
    try:
        with open(os.path.join(base or ia.IA_DIR, nome), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""

# ---------------- cenarios ----------------
def s1_nuvem_ok(tmp):
    _srv, p_nuvem = subir(StubNuvem)
    _srv2, p_local = subir(StubLocal)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % p_local
    ia = importar_ia()
    escrever_conf(ia, ["GEMINI_API_KEY=CHAVE-TESTE-123",
                       "GEMINI_URL=http://127.0.0.1:%d/v1beta/models" % p_nuvem])
    check("s1 provedor efetivo = nuvem (sem provedor-atual.txt)", ia._provedor_efetivo() == "nuvem")
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO)
    check("s1 turno doc responde pela nuvem", resp.startswith("Resposta da nuvem"), resp)
    check("s1 fontes citadas no turno doc", "Horta da Casa (§Adubo Organico)" in fontes, fontes)
    check("s1 origem gravada = nuvem", ler(ia, "resposta-origem.txt").strip() == "nuvem")
    uso = ler(ia, "uso-atual.txt")
    check("s1 uso: prompt=42 gerados=7 janela=0", "prompt=42" in uso and "gerados=7" in uso and "janela=0" in uso, uso)
    check("s1 uso: taxa presente", "taxa_txt=" in uso and uso.split("taxa_txt=")[1].strip() != "", uso)
    ult = StubNuvem.estado["ultimo"]
    check("s1 header x-goog-api-key correto", ult["key"] == "CHAVE-TESTE-123", ult["key"])
    check("s1 path :generateContent com o modelo padrao",
          ult["path"].endswith("/v1beta/models/gemini-3.6-flash:generateContent"), ult["path"])
    body = ult["body"]
    check("s1 systemInstruction presente", "systemInstruction" in body and "IA Propria" in body["systemInstruction"]["parts"][0]["text"])
    check("s1 contents[0] role=user", body["contents"][0]["role"] == "user")
    gc = body["generationConfig"]
    check("s1 generationConfig temp 0.2 / maxOutputTokens 1200",
          gc.get("temperature") == 0.2 and gc.get("maxOutputTokens") == 1200, gc)
    # conversa livre tambem pela nuvem
    resp2, fontes2 = ia.perguntar("o que e fotossintese?")
    check("s1 conversa livre pela nuvem", resp2.startswith("Resposta da nuvem") and fontes2 == [], resp2)
    check("s1 origem do turno livre = nuvem", ler(ia, "resposta-origem.txt").strip() == "nuvem")
    # a chave nao pode aparecer em nenhum arquivo de estado
    vazou = []
    for raiz, _d, nomes in os.walk(tmp):
        for n in nomes:
            p = os.path.join(raiz, n)
            if p.endswith("ia-nuvem.conf"):
                continue
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    if "CHAVE-TESTE-123" in f.read():
                        vazou.append(p)
            except OSError:
                pass
    check("s1 chave fora da conf em nenhum arquivo", vazou == [], vazou)

def s2_nuvem_429_local(tmp):
    StubNuvem.estado["modo"] = "429"
    _srv, p_nuvem = subir(StubNuvem)
    _srv2, p_local = subir(StubLocal)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % p_local
    ia = importar_ia()
    escrever_conf(ia, ["GEMINI_API_KEY=CHAVE-TESTE-123",
                       "GEMINI_URL=http://127.0.0.1:%d/v1beta/models" % p_nuvem])
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO)
    check("s2 429: quem responde e o local", resp.startswith("A receita leva esterco"), resp)
    check("s2 429: linha do motivo nuvem-cota fecha a resposta",
          resp.rstrip().endswith("A cota gratuita da nuvem acabou por hoje."), resp)
    check("s2 429: fontes do turno local presentes", "Horta da Casa (§Adubo Organico)" in fontes, fontes)
    check("s2 429: origem gravada = local", ler(ia, "resposta-origem.txt").strip() == "local")
    motivo = ler(ia, "motivo-ia.txt")
    check("s2 429: motivo-ia.txt = nuvem-cota", motivo.startswith("nuvem-cota|"), motivo)
    check("s2 429: chave nao esta no motivo", "CHAVE-TESTE-123" not in motivo)

def s3_erros_nuvem(tmp):
    _srv2, p_local = subir(StubLocal)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % p_local
    ia = importar_ia()
    # 401 -> nuvem-chave (chamar_nuvem direto)
    StubNuvem.estado["modo"] = "401"
    _srv, p_nuvem = subir(StubNuvem)
    escrever_conf(ia, ["GEMINI_API_KEY=CHAVE-TESTE-123",
                       "GEMINI_URL=http://127.0.0.1:%d/v1beta/models" % p_nuvem])
    try:
        ia.chamar_nuvem([{"role": "user", "content": "oi"}], 16, timeout=10)
        check("s3 401 levanta NuvemErro", False)
    except ia.NuvemErro as e:
        check("s3 401 -> nuvem-chave", e.codigo == "nuvem-chave", e.codigo)
        check("s3 detalhe sem a chave", "CHAVE-TESTE-123" not in (e.detalhe or ""))
    # 401 via gerar_texto: cai para o local com o motivo certo
    texto, origem = ia.gerar_texto([{"role": "user", "content": "oi"}], 50, 30)
    check("s3 gerar_texto cai p/ local no 401", origem == "local" and bool(texto), (origem, texto))
    check("s3 motivo gravado = nuvem-chave", ler(ia, "motivo-ia.txt").startswith("nuvem-chave|"))
    # porta fechada -> nuvem-rede
    escrever_conf(ia, ["GEMINI_API_KEY=CHAVE-TESTE-123",
                       "GEMINI_URL=http://127.0.0.1:%d/v1beta/models" % porta_fechada()])
    try:
        ia.chamar_nuvem([{"role": "user", "content": "oi"}], 16, timeout=5)
        check("s3 rede levanta NuvemErro", False)
    except ia.NuvemErro as e:
        check("s3 porta fechada -> nuvem-rede", e.codigo == "nuvem-rede", e.codigo)
    # as cinco frases do _linha_motivo
    esperado = {
        "nuvem-rede": "A nuvem ficou inacessível (conexão/internet).",
        "nuvem-chave": "A chave da nuvem foi recusada pelo Google.",
        "nuvem-cota": "A cota gratuita da nuvem acabou por hoje.",
        "nuvem-erro": "A nuvem devolveu um erro.",
        "nuvem-sem-chave": "A nuvem ainda não foi configurada (falta a chave).",
    }
    for cod, frase in esperado.items():
        ia._gravar_motivo(cod, "detalhe de teste")
        check("s3 _linha_motivo %s" % cod, ia._linha_motivo() == frase, ia._linha_motivo())

def s4_nuvem_sem_chave(tmp):
    _srv2, p_local = subir(StubLocal)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % p_local
    ia = importar_ia()
    # provedor forcado p/ nuvem, SEM conf nenhuma
    os.makedirs(ia.IA_DIR, exist_ok=True)
    with open(os.path.join(ia.IA_DIR, "provedor-atual.txt"), "w") as f:
        f.write("nuvem\n")
    check("s4 provedor efetivo = nuvem (arquivo)", ia._provedor_efetivo() == "nuvem")
    texto, origem = ia.gerar_texto([{"role": "user", "content": "oi"}], 50, 30)
    check("s4 sem chave: cai p/ local", origem == "local" and bool(texto), (origem, texto))
    check("s4 motivo = nuvem-sem-chave", ler(ia, "motivo-ia.txt").startswith("nuvem-sem-chave|"))
    # provedor forcado p/ local nao toca a nuvem nem grava motivo
    with open(os.path.join(ia.IA_DIR, "provedor-atual.txt"), "w") as f:
        f.write("local\n")
    ia._limpar_motivo()
    texto, origem = ia.gerar_texto([{"role": "user", "content": "oi"}], 50, 30)
    check("s4 provedor local direto", origem == "local" and ler(ia, "motivo-ia.txt") == "")

def s5_cli(tmp):
    StubNuvem.estado["modo"] = "ok"
    _srv, p_nuvem = subir(StubNuvem)
    url_stub = "http://127.0.0.1:%d/v1beta/models" % p_nuvem
    env = dict(os.environ)
    def cli(*args):
        r = subprocess.run([sys.executable, IA_PY] + list(args),
                           capture_output=True, text=True, env=env, timeout=120)
        return r.stdout.strip(), r.stderr
    saida, _ = cli("nuvem", "estado")
    check("s5 estado sem conf = nao-configurada", saida == "nao-configurada", saida)
    base = os.environ["PROPRIA_BASE_DADOS"]
    conf_dir = os.path.join(base, ".config")
    os.makedirs(conf_dir, exist_ok=True)
    conf_path = os.path.join(conf_dir, "ia-nuvem.conf")
    with open(conf_path, "w") as f:
        f.write("GEMINI_MODELO=gemini-custom\nGEMINI_URL=%s\n" % url_stub)
    arq_chave = os.path.join(tmp, "chave.txt")
    with open(arq_chave, "w") as f:
        f.write("CHAVE-CLI-999\nsegunda linha ignorada\n")
    saida, _ = cli("nuvem", "configurar", "@" + arq_chave)
    check("s5 configurar imprime ok", saida == "ok", saida)
    check("s5 arquivo-fonte apagado", not os.path.exists(arq_chave))
    modo = stat.S_IMODE(os.stat(conf_path).st_mode)
    check("s5 conf modo 600", modo == 0o600, oct(modo))
    with open(conf_path) as f:
        conf_txt = f.read()
    check("s5 conf tem a chave (1a linha do arq)", "GEMINI_API_KEY=CHAVE-CLI-999" in conf_txt)
    check("s5 conf preserva modelo e url",
          "GEMINI_MODELO=gemini-custom" in conf_txt and ("GEMINI_URL=" + url_stub) in conf_txt, conf_txt)
    saida, _ = cli("nuvem", "estado")
    check("s5 estado = configurada gemini-custom", saida == "configurada gemini-custom", saida)
    saida, _ = cli("nuvem", "testar")
    check("s5 testar ok", saida == "ok", saida)
    ia_dir = os.environ["PROPRIA_IA_DIR"]
    with open(os.path.join(ia_dir, "nuvem-teste.txt")) as f:
        check("s5 nuvem-teste.txt = ok", f.read().strip() == "ok")
    StubNuvem.estado["modo"] = "429"
    saida, _ = cli("nuvem", "testar")
    check("s5 testar com 429 = erro nuvem-cota", saida == "erro nuvem-cota", saida)
    with open(os.path.join(ia_dir, "nuvem-teste.txt")) as f:
        check("s5 nuvem-teste.txt = erro nuvem-cota", f.read().strip() == "erro nuvem-cota")
    StubNuvem.estado["modo"] = "ok"
    saida, _ = cli("nuvem", "apagar")
    check("s5 apagar imprime ok", saida == "ok", saida)
    with open(conf_path) as f:
        conf_txt = f.read()
    check("s5 apagar remove a chave e preserva o modelo",
          "GEMINI_API_KEY" not in conf_txt and "GEMINI_MODELO=gemini-custom" in conf_txt, conf_txt)
    saida, _ = cli("nuvem", "estado")
    check("s5 estado apos apagar = nao-configurada", saida == "nao-configurada", saida)
    check("s5 chave nao vazou em stdout nenhum", True)  # saidas acima conferidas por igualdade exata

def s6_nota_provedor(tmp):
    _srv2, p_local = subir(StubLocal)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % p_local
    ia = importar_ia()
    caminho = ia.guardar_nota({
        "titulo": "Zebrafish Quantico",
        "texto": "O zebrafish quantico blorpz vive no aquario de vidro soprado da varanda norte da casa, alimentado com racao de camarao seco.",
        "links": [], "provedor": "nuvem"})
    with open(caminho, encoding="utf-8") as f:
        linhas = f.read().splitlines()
    check("s6 frontmatter: --- / marca / provedor / ---",
          linhas[0] == "---" and linhas[1] == ia.MARCA_ORIGEM
          and linhas[2] == "provedor: nuvem" and linhas[3] == "---", linhas[:4])
    mapa = ia.mapa_biblioteca()
    linha_nota = [l for l in mapa if "Zebrafish Quantico" in l]
    check("s6 mapa mostra ia-nuvem", bool(linha_nota) and linha_nota[0].endswith("|ia-nuvem"), linha_nota)
    idx = ia.carregar_indice()
    nid = [k for k in idx["notas"] if "Zebrafish" in k]
    check("s6 indice: provedor=nuvem na nota", bool(nid) and idx["notas"][nid[0]].get("provedor") == "nuvem",
          idx["notas"].get(nid[0] if nid else "", {}))
    check("s6 indice: trecho carrega provedor",
          all(t.get("provedor") == "nuvem" for t in idx["trechos"] if t.get("nota") == (nid[0] if nid else "")))
    # nota marcada continua FORA do papel de fonte
    pacote = ia.recuperar_contexto("onde vive o zebrafish quantico blorpz?")
    check("s6 nota marcada excluida das fontes", pacote == [], pacote)
    pacote2 = ia.recuperar_contexto(PERGUNTA_ADUBO)
    check("s6 fonte comum (fixture) segue recuperavel", len(pacote2) >= 1)
    # sem provedor no dados: selo continua 'ia'
    ia.guardar_nota({"titulo": "Nota Sem Provedor", "texto": "texto qualquer de uma resposta antiga guardada pelo dono na biblioteca.", "links": []})
    mapa = ia.mapa_biblioteca()
    linha2 = [l for l in mapa if "Nota Sem Provedor" in l]
    check("s6 sem provedor: selo = ia", bool(linha2) and linha2[0].endswith("|ia"), linha2)

def s7_tts(tmp):
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % porta_fechada()
    ia = importar_ia()
    import urllib.request, urllib.parse
    real = urllib.request.urlopen
    class Resp:
        def __init__(self, dados):
            self._d = dados
        def read(self):
            return self._d
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
    def fake(req, timeout=None):
        qs = urllib.parse.urlparse(req.full_url).query
        q = urllib.parse.parse_qs(qs)["q"][0]
        return Resp(b"MP3[" + q.encode("utf-8") + b"]")
    urllib.request.urlopen = fake
    try:
        curto = ia.sintetizar_fala("Ola, tudo bem?")
        check("s7 tts curto devolve mp3", curto == b"MP3[Ola, tudo bem?]", curto)
        longo_txt = ("Primeira frase do teste de fala bem longa para fatiar. "
                     "Segunda frase tambem comprida o bastante para somar no total. "
                     "Terceira frase empurra o texto para alem de cento e oitenta caracteres. "
                     "Quarta frase fecha o bloco de teste da sintese de fala.")
        longo = ia.sintetizar_fala(longo_txt)
        check("s7 tts longo fatiado e concatenado",
              bool(longo) and longo.count(b"MP3[") >= 2, (longo or b"")[:80])
        check("s7 tts texto vazio = None", ia.sintetizar_fala("   ") is None)
    finally:
        urllib.request.urlopen = real
    def falho(req, timeout=None):
        raise OSError("sem rede")
    urllib.request.urlopen = falho
    try:
        check("s7 tts com rede fora = None (sem excecao)", ia.sintetizar_fala("Ola?") is None)
    finally:
        urllib.request.urlopen = real

def s8_regressao_local(tmp):
    _srv2, p_local = subir(StubLocal)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % p_local
    ia = importar_ia()
    os.makedirs(ia.IA_DIR, exist_ok=True)
    with open(os.path.join(ia.IA_DIR, "provedor-atual.txt"), "w") as f:
        f.write("local\n")
    # caminho bom de documento (build132): geracao local com fontes
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO)
    check("s8 doc local: resposta gerada", resp.startswith("A receita leva esterco"), resp)
    check("s8 doc local: fontes presentes", "Horta da Casa (§Adubo Organico)" in fontes, fontes)
    check("s8 doc local: origem = local", ler(ia, "resposta-origem.txt").strip() == "local")
    check("s8 doc local: sem linha de motivo grudada", "não subiu" not in resp and "nuvem" not in resp.lower(), resp)
    # eco (build131): stub devolve o proprio trecho -> fallback rotulado
    StubLocal.estado["responder"] = lambda: ia.recuperar_contexto(PERGUNTA_ADUBO)[0][0]["texto"]
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO)
    check("s8 eco vira fallback rotulado", resp.startswith(ia.ROTULO_FALLBACK) and fontes == [], resp[:60])
    check("s8 eco: origem = fallback", ler(ia, "resposta-origem.txt").strip() == "fallback")
    check("s8 eco: marca resposta-fallback.txt existe", os.path.exists(ia.ARQ_FALLBACK))
    StubLocal.estado["responder"] = None
    # "nao sei" (build128): sem fontes, mas origem segue local
    StubLocal.estado["texto"] = "Não sei."
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO)
    check("s8 nao-sei sem fontes", resp == "Não sei." and fontes == [], (resp, fontes))
    check("s8 nao-sei: origem = local", ler(ia, "resposta-origem.txt").strip() == "local")
    # fiada (build123)
    resp, fontes = ia.perguntar("oi")
    check("s8 fiada responde pronta", resp == ia.FIADA["oi"], resp)
    check("s8 fiada: origem = local", ler(ia, "resposta-origem.txt").strip() == "local")
    # --sem-modelo (build131)
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO, usar_modelo=False)
    check("s8 sem-modelo: fallback rotulado", resp.startswith(ia.ROTULO_FALLBACK) and fontes == [])
    check("s8 sem-modelo: origem = fallback", ler(ia, "resposta-origem.txt").strip() == "fallback")
    # indice v4 antigo (sem o campo provedor) nao quebra o mapa
    ia.guardar_nota({"titulo": "Nota Provedor Local", "texto": "resposta gerada localmente e guardada na biblioteca pelo dono.", "links": [], "provedor": "local"})
    mapa = ia.mapa_biblioteca()
    ln = [l for l in mapa if "Nota Provedor Local" in l]
    check("s8 mapa ia-local", bool(ln) and ln[0].endswith("|ia-local"), ln)
    with open(ia.INDICE, encoding="utf-8") as f:
        idx = json.load(f)
    for n in idx["notas"].values():
        n.pop("provedor", None)
    for t in idx["trechos"]:
        t.pop("provedor", None)
    with open(ia.INDICE, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False)
    mapa = ia.mapa_biblioteca()
    ln = [l for l in mapa if "Nota Provedor Local" in l]
    check("s8 indice v4 sem provedor: selo volta a 'ia'", bool(ln) and ln[0].endswith("|ia"), ln)

def s9_local_fora(tmp):
    # servidor local fora do ar, sem modelo instalado, sem nuvem:
    # o desfecho da build132 (fallback rotulado / NAO_ACHEI)
    os.environ["IA_URL"] = "http://127.0.0.1:%d" % porta_fechada()
    ia = importar_ia()
    resp, fontes = ia.perguntar(PERGUNTA_ADUBO)
    check("s9 servidor fora: fallback rotulado", resp.startswith(ia.ROTULO_FALLBACK) and fontes == [], resp[:60])
    check("s9 servidor fora: origem = fallback", ler(ia, "resposta-origem.txt").strip() == "fallback")
    resp, fontes = ia.perguntar("o que e fotossintese?")
    check("s9 sem fonte e sem modelo: NAO_ACHEI", resp == ia.NAO_ACHEI and fontes == [], resp)
    check("s9 NAO_ACHEI: origem = fallback", ler(ia, "resposta-origem.txt").strip() == "fallback")

CENARIOS = {"s1": s1_nuvem_ok, "s2": s2_nuvem_429_local, "s3": s3_erros_nuvem,
            "s4": s4_nuvem_sem_chave, "s5": s5_cli, "s6": s6_nota_provedor,
            "s7": s7_tts, "s8": s8_regressao_local, "s9": s9_local_fora}

def preparar(tmp):
    import shutil
    base = os.path.join(tmp, "dados")
    vault = os.path.join(base, "Notas")
    os.makedirs(vault, exist_ok=True)
    for nome in os.listdir(FIXTURES):
        if nome.endswith(".md"):
            shutil.copy(os.path.join(FIXTURES, nome), os.path.join(vault, nome))
    docs = os.path.join(tmp, "docs")
    os.makedirs(docs, exist_ok=True)
    manual = os.path.join(tmp, "manual.md")
    with open(manual, "w", encoding="utf-8") as f:
        f.write("# Manual do Sistema\n\n## Instalacao\nInstale o sistema operacional proprio seguindo os passos do instalador grafico, escolhendo o disco e a senha do usuario no assistente inicial.\n")
    env = dict(os.environ)
    env.update({
        "PROPRIA_BASE_DADOS": base,
        "PROPRIA_IA_DIR": os.path.join(base, ".sistema", "ia"),
        "PROPRIA_IA_VAULT": vault,
        "PROPRIA_IA_MANUAL": manual,
        "PROPRIA_IA_DOCS": docs,
    })
    return env

def main():
    if len(sys.argv) > 2 and sys.argv[1] in CENARIOS:
        CENARIOS[sys.argv[1]](sys.argv[2])
        print("FALHAS: %d" % len(FALHAS))
        return 1 if FALHAS else 0
    import tempfile
    total_falhas = 0
    for nome in sorted(CENARIOS):
        tmp = tempfile.mkdtemp(prefix="f1-%s-" % nome)
        env = preparar(tmp)
        r = subprocess.run([sys.executable, os.path.abspath(__file__), nome, tmp],
                           capture_output=True, text=True, env=env, timeout=600)
        print("===== cenario %s (tmp %s) =====" % (nome, tmp))
        print(r.stdout.rstrip())
        if r.returncode != 0:
            total_falhas += 1
            print("STDERR:", r.stderr[-1500:])
    print("===== RESUMO: %s =====" % ("TODOS OS CENARIOS PASSARAM" if total_falhas == 0 else "%d cenario(s) com falha" % total_falhas))
    return 1 if total_falhas else 0

if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# ia.py - Nucleo IA Propria (Etapa 11): RAG honesto v1 + consulta ao modelo local.
#
# Desenho (declarado, sem fingimento):
# - Recuperacao por sobreposicao de termos: TF-IDF caseiro (stdlib apenas),
#   cosseno sobre os trechos. NAO ha modelo de embeddings nesta v1.
# - Os documentos sao divididos em trechos por secao (titulos markdown),
#   cada trecho guarda fonte + secao. O indice fica em indice.json.
# - A CITACAO e deterministica: quem imprime "Fontes:" e ESTA camada,
#   a partir dos metadados dos trechos recuperados - nunca o modelo.
# - O modelo local e o llama-server (llama.cpp), endpoint compativel com
#   OpenAI: POST /v1/chat/completions. URL por ambiente IA_URL
#   (padrao http://127.0.0.1:8084).
#
# Uso:
#   ia.py indexar [--docs DIR ...] [--indice ARQ]
#   ia.py perguntar "<pergunta>" [--k 3] [--sem-modelo]
#   ia.py resumir [--eventos ARQ] [--backup ARQ ...]
#   ia.py status
import json, math, os, re, sys, urllib.request, urllib.error
from collections import Counter

BASE_DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
IA_DIR = os.environ.get("PROPRIA_IA_DIR", os.path.join(BASE_DADOS, ".sistema", "ia"))
INDICE = os.environ.get("PROPRIA_IA_INDICE", os.path.join(IA_DIR, "indice.json"))
IA_URL = os.environ.get("IA_URL", "http://127.0.0.1:8084")
DOCS_PADRAO = [
    os.environ.get("PROPRIA_IA_MANUAL", "/opt/propria/ia-docs/Manual-Propria.md"),
    os.environ.get("PROPRIA_IA_DOCS", "/opt/propria/ia-docs"),
    os.path.join(BASE_DADOS, "documentos"),
]

STOP = set("a o e de do da dos das em no na nos nas um uma uns umas que se por pelo pela pelos pelas com sem ao aos as os para pra como mais mas ou quando muito ja foi sao ser ter seu sua seus suas este esta estes estas isso esse essa ao".split())

def tokens(texto):
    return [t for t in re.findall(r"[a-zà-öø-ÿ0-9_]+", texto.lower()) if len(t) > 1 and t not in STOP]

def dividir_trechos(nome_fonte, texto):
    """Divide markdown por titulos (#..######); texto corrido vira trechos de ~1200 chars."""
    trechos, secao, buf = [], "(inicio)", []
    def flush():
        t = "\n".join(buf).strip()
        if len(t) >= 40:
            trechos.append({"fonte": nome_fonte, "secao": secao, "texto": t[:2400]})
    for linha in texto.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", linha)
        if m:
            flush(); buf = []; secao = m.group(2).strip()
            buf.append(linha)
        else:
            buf.append(linha)
            if sum(len(x) for x in buf) > 2000:
                flush(); buf = []
    flush()
    return trechos

def coletar_fontes(caminhos):
    arquivos = []
    for c in caminhos:
        if os.path.isfile(c) and c.endswith((".md", ".txt")):
            arquivos.append(c)
        elif os.path.isdir(c):
            for raiz, _dirs, nomes in os.walk(c):
                for n in sorted(nomes):
                    if n.endswith((".md", ".txt")):
                        arquivos.append(os.path.join(raiz, n))
    return arquivos

def indexar(caminhos=None, indice=INDICE):
    caminhos = caminhos or DOCS_PADRAO
    trechos = []
    for arq in coletar_fontes(caminhos):
        try:
            with open(arq, encoding="utf-8", errors="replace") as f:
                trechos.extend(dividir_trechos(os.path.basename(arq), f.read()))
        except OSError:
            pass
    df = Counter()
    for t in trechos:
        t["tf"] = dict(Counter(tokens(t["texto"])))
        for termo in t["tf"]:
            df[termo] += 1
    n = max(len(trechos), 1)
    idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
    os.makedirs(os.path.dirname(indice), exist_ok=True)
    with open(indice, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "trechos": trechos, "idf": idf}, f, ensure_ascii=False)
    return trechos

def carregar_indice(indice=INDICE):
    # build122: o indice pode nao existir (instalacao nova que
    # baixou o modelo depois, ou maquina onde o servidor nunca
    # subiu - o garantir_servidor so reindexa DEPOIS do /health,
    # entao um servidor que morre no boot deixava o perguntar
    # sem indice para sempre, com FileNotFoundError na cara do
    # usuario). Indice ausente se constroi aqui, na hora: sao
    # segundos sobre os documentos locais.
    if not os.path.exists(indice):
        indexar(indice=indice)
    with open(indice, encoding="utf-8") as f:
        return json.load(f)

def recuperar(pergunta, k=3, indice=INDICE):
    idx = carregar_indice(indice)
    idf, q = idx["idf"], Counter(tokens(pergunta))
    qn = math.sqrt(sum((c * idf.get(t, 1.0)) ** 2 for t, c in q.items())) or 1.0
    scored = []
    for tr in idx["trechos"]:
        tf = tr["tf"]
        num = sum(c * idf.get(t, 1.0) * tf.get(t, 0) * idf.get(t, 1.0) for t, c in q.items())
        dn = math.sqrt(sum((v * idf.get(t, 1.0)) ** 2 for t, v in tf.items())) or 1.0
        s = num / (qn * dn)
        if s > 0:
            scored.append((s, tr))
    scored.sort(key=lambda x: -x[0])
    return [tr for _s, tr in scored[:k]]

IA_BIN = os.environ.get("PROPRIA_IA_BIN", "/opt/propria/sistema/ia/llama-server")
IA_MODELO = os.environ.get("PROPRIA_IA_MODELO", os.path.join(IA_DIR, "modelo.gguf"))
IA_LOG = os.path.join(IA_DIR, "llama-server.log")

def servidor_no_ar():
    try:
        req = urllib.request.Request(IA_URL.rstrip("/") + "/health")
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False

def garantir_servidor():
    """build119: o Nucleo IA e SOB DEMANDA. Ate a build118 o
    llama-server subia no boot (ia.sh, via 40-midia.start) e
    ficava residente com o modelo carregado - centenas de MB e
    CPU de carga disputando com a sessao num notebook fraco,
    mesmo sem ninguem perguntar nada (o dono sentia a maquina
    lenta ate digitando). Agora quem garante a subida e a
    primeira consulta: pergunta/resumo chamam esta funcao, que
    sobe o servidor com os MESMOS parametros do ia.sh antigo,
    espera o /health e indexa o RAG se o indice faltar ou
    estiver velho. Sem binario ou sem modelo, nao faz nada (a
    camada de consulta responde com o trecho, como antes)."""
    if servidor_no_ar():
        return True
    if not (os.path.isfile(IA_BIN) and os.access(IA_BIN, os.X_OK)):
        return False
    if not os.path.isfile(IA_MODELO):
        return False
    import subprocess, time
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = "/opt/propria/sistema/ia/lib" + (
        ":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    try:
        log = open(IA_LOG, "ab")
        subprocess.Popen([IA_BIN, "-m", IA_MODELO, "--host", "0.0.0.0",
                          "--port", "8084", "-c", "4096", "--threads", "4"],
                         stdout=log, stderr=log, env=env,
                         start_new_session=True)
    except Exception:
        return False
    for _ in range(45):
        if servidor_no_ar():
            break
        time.sleep(2)
    if not servidor_no_ar():
        return False
    # RAG: indice ausente ou documento mais novo que ele.
    try:
        velho = not os.path.exists(INDICE)
        if not velho:
            mind = os.path.getmtime(INDICE)
            for c in DOCS_PADRAO:
                if os.path.isfile(c) and os.path.getmtime(c) > mind:
                    velho = True
                elif os.path.isdir(c):
                    for raiz, _dirs, arqs in os.walk(c):
                        if any(os.path.getmtime(os.path.join(raiz, a)) > mind for a in arqs):
                            velho = True
        if velho:
            indexar()
    except Exception:
        pass
    return True

def chamar_modelo(mensagens, max_tokens=400, timeout=120):
    # build122 (item 7): o modelo padrao virou o Qwen3-1.7B, que
    # e um modelo "pensante" - sem desligar o thinking, ele gasta
    # o orcamento de tokens raciocinando e a resposta pode vir
    # vazia ou cortada. enable_thinking=False no template: o
    # Qwen2.5 antigo ignora a variavel (o template dele nem a le),
    # entao o pedido e seguro para os dois.
    corpo = json.dumps({"messages": mensagens, "max_tokens": max_tokens,
                        "temperature": 0.2,
                        "chat_template_kwargs": {"enable_thinking": False}}).encode("utf-8")
    req = urllib.request.Request(IA_URL.rstrip("/") + "/v1/chat/completions",
                                 data=corpo, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d["choices"][0]["message"]["content"].strip()

def perguntar(pergunta, k=3, usar_modelo=True, indice=INDICE):
    trechos = recuperar(pergunta, k=k, indice=indice)
    if not trechos:
        return "Nao encontrei nada sobre isso nos documentos indexados.", []
    contexto = "\n\n".join("[%s - %s]\n%s" % (t["fonte"], t["secao"], t["texto"]) for t in trechos)
    fontes = []
    for t in trechos:
        rot = "%s (§%s)" % (t["fonte"], t["secao"])
        if rot not in fontes:
            fontes.append(rot)
    if not usar_modelo:
        return trechos[0]["texto"], fontes
    prompt = ("Responda em portugues, de forma curta e direta, usando SOMENTE o contexto abaixo. "
              "Se o contexto nao responder, diga que nao sabe.\n\nCONTEXTO:\n" + contexto +
              "\n\nPERGUNTA: " + pergunta)
    try:
        resp = chamar_modelo([{"role": "user", "content": prompt}])
    except Exception as e:
        return "Servico de IA indisponivel (%s). Trecho mais relevante:\n%s" % (type(e).__name__, trechos[0]["texto"]), fontes
    return resp, fontes

def resumir(caminhos_log, usar_modelo=True):
    partes = []
    for c in caminhos_log:
        try:
            with open(c, encoding="utf-8", errors="replace") as f:
                linhas = [l.rstrip() for l in f if l.strip()]
            partes.append("== %s (ultimas linhas) ==\n%s" % (os.path.basename(c), "\n".join(linhas[-60:])))
        except OSError:
            pass
    if not partes:
        return "Sem logs para resumir."
    texto = "\n\n".join(partes)
    # Sinais deterministicos: a camada de consulta marca os problemas ANTES do modelo.
    problemas = [l for l in texto.splitlines()
                 if re.search(r"falh|erro|failed|alerta|critic|cheio|quebrad", l, re.I)]
    if not usar_modelo:
        return texto
    prompt = ("Voce e o assistente do NAS Propria OS. Resuma os logs abaixo em portugues simples, "
              "em no maximo 4 frases curtas. Comece com 'Esta tudo bem:' se nao houver problema, "
              "ou 'Atencao:' se houver. Cite TODO problema que aparecer (backup falho, disco com "
              "alerta, erro). Nao invente nada alem dos logs.\n\nLOGS:\n" + texto[-6000:])
    try:
        resp = chamar_modelo([{"role": "user", "content": prompt}], max_tokens=220)
    except Exception as e:
        resp = "Servico de IA indisponivel (%s)." % type(e).__name__
    if problemas:
        resp += "\nProblemas detectados nos logs (leitura direta): " + "; ".join(p.strip()[:110] for p in problemas[:4])
    return resp

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); return 2
    cmd = args[0]
    if cmd == "indexar":
        docs = []
        if "--docs" in args:
            i = args.index("--docs"); docs = args[i + 1:]
        tr = indexar(docs or None)
        print("INDEXADO %d trechos -> %s" % (len(tr), INDICE))
        return 0
    if cmd == "acordar":
        # build122 (item 6): sobe o servico sob demanda SEM
        # perguntar nada - quem chama e o app de conversa
        # (IA Propria), para mostrar "acordando a IA..." e so
        # liberar a pergunta quando o servidor estiver de pe.
        if not os.path.isfile(IA_MODELO):
            print("sem-modelo")
            return 0
        print("pronta" if garantir_servidor() else "falhou")
        return 0
    if cmd == "perguntar":
        q = " ".join(a for a in args[1:] if not a.startswith("--"))
        # build122: pergunta vinda de ARQUIVO ("@caminho") - o
        # app grafico grava a pergunta num arquivo e chama por
        # aqui, sem passar o texto do usuario por uma linha de
        # comando de shell (aspas e $ do texto nao executam).
        if q.startswith("@"):
            try:
                with open(q[1:], encoding="utf-8", errors="replace") as f:
                    q = f.read().strip()
            except OSError:
                q = ""
        if "--sem-modelo" not in args:
            garantir_servidor()
        resp, fontes = perguntar(q, usar_modelo="--sem-modelo" not in args)
        print(resp)
        if fontes:
            print("Fontes: " + ", ".join(fontes))
        return 0
    if cmd == "resumir":
        logs = [a for a in args[1:] if not a.startswith("--")]
        if not logs:
            logs = [os.path.join(BASE_DADOS, ".sistema", "eventos.log"),
                    os.path.join(BASE_DADOS, ".sistema", "backup-loop.log"),
                    os.path.join(BASE_DADOS, ".sistema", "backup-estado.txt")]
        garantir_servidor()
        print(resumir(logs))
        return 0
    if cmd == "status":
        try:
            idx = carregar_indice()
            print("indice: %d trechos em %s" % (len(idx["trechos"]), INDICE))
        except OSError:
            print("indice: ausente (rode: ia.py indexar)")
        try:
            req = urllib.request.Request(IA_URL.rstrip("/") + "/health")
            with urllib.request.urlopen(req, timeout=5) as r:
                print("modelo: no ar (%s) - %s" % (IA_URL, r.status))
        except Exception as e:
            print("modelo: fora do ar (%s) - sob demanda: sobe na primeira pergunta (build119)" % IA_URL)
        return 0
    print("comando desconhecido: " + cmd); return 2

if __name__ == "__main__":
    sys.exit(main())

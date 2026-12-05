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

STOP = set("a o e de do da dos das em no na nos nas um uma uns umas que se por pelo pela pelos pelas com sem ao aos as os para pra como mais mas ou quando muito ja foi sao ser ter seu sua seus suas este esta estes estas isso esse essa ao qual quais quem onde quanto quanta quantos quantas meu minha meus minhas nosso nossa dele dela faz fazer sobre entre tambem pode podem quero saber dizer significa cade algo alguma algum coisa coisas era sao era foi foram esta estou estao vai vou".split())

# build123: conversa fiada NAO e pergunta para documento.
# Saudacao e cortesia tem resposta curta e simpatica desta
# camada, sem RAG e sem modelo - foi o que o dono viu de
# errado na foto da v21: ele digitou "oi" e recebeu um
# trecho aleatorio do Manual (o token "oi" casava dentro de
# um exemplo de codigo), com o erro tecnico "(URLError)"
# na frente. A comparacao e sobre a pergunta normalizada
# (minusculas, sem pontuacao, espacos colapsados).
FIADA = {
    "oi": "Olá! Estou por aqui — posso ajudar com os seus documentos e com o sistema. É só perguntar.",
    "ola": "Olá! Estou por aqui — posso ajudar com os seus documentos e com o sistema. É só perguntar.",
    "e ai": "Olá! Estou por aqui — posso ajudar com os seus documentos e com o sistema. É só perguntar.",
    "opa": "Olá! Estou por aqui — posso ajudar com os seus documentos e com o sistema. É só perguntar.",
    "bom dia": "Bom dia! No que posso ajudar?",
    "boa tarde": "Boa tarde! No que posso ajudar?",
    "boa noite": "Boa noite! No que posso ajudar?",
    "obrigado": "Por nada! Se precisar de mais alguma coisa, é só chamar.",
    "obrigada": "Por nada! Se precisar de mais alguma coisa, é só chamar.",
    "valeu": "Por nada! Se precisar de mais alguma coisa, é só chamar.",
    "tudo bem": "Tudo bem por aqui — rodando localmente nesta máquina. E você, no que posso ajudar?",
    "como vai": "Tudo bem por aqui — rodando localmente nesta máquina. E você, no que posso ajudar?",
    "oi tudo bem": "Olá, tudo bem! No que posso ajudar?",
    "ola tudo bem": "Olá, tudo bem! No que posso ajudar?",
    "tchau": "Até logo!",
    "ate logo": "Até logo!",
    "boa": "Combinado! Se precisar de mais alguma coisa, é só chamar.",
    "beleza": "Combinado! Se precisar de mais alguma coisa, é só chamar.",
}

# build123: perguntas SOBRE a propria assistente tambem nao
# sao pergunta para documento ("quem e voce" casava com o
# "voce" de um capitulo do Manual). Identidade curta e certa:
# ela e local, roda nesta maquina, sem internet - o modelo
# cru respondia ser "da Alibaba, na nuvem".
IDENTIDADE = {
    "quem e voce": "Sou a IA Propria, o assistente local do Propria OS. Rodo nesta máquina, sem internet, e respondo sobre os seus documentos e sobre o sistema.",
    "quem e vc": "Sou a IA Propria, o assistente local do Propria OS. Rodo nesta máquina, sem internet, e respondo sobre os seus documentos e sobre o sistema.",
    "o que voce e": "Sou a IA Propria, o assistente local do Propria OS. Rodo nesta máquina, sem internet, e respondo sobre os seus documentos e sobre o sistema.",
    "voce e quem": "Sou a IA Propria, o assistente local do Propria OS. Rodo nesta máquina, sem internet, e respondo sobre os seus documentos e sobre o sistema.",
    "como voce se chama": "Me chamo IA Propria — sou o assistente local do Propria OS, rodando nesta máquina.",
    "qual o seu nome": "Me chamo IA Propria — sou o assistente local do Propria OS, rodando nesta máquina.",
    "qual e o seu nome": "Me chamo IA Propria — sou o assistente local do Propria OS, rodando nesta máquina.",
}

def conversa_fiada(pergunta):
    norm = re.sub(r"[^a-zà-öø-ÿ0-9 ]+", " ", pergunta.lower())
    norm = " ".join(norm.split())
    norm = _dobrar(norm)
    if norm in FIADA:
        return FIADA[norm]
    return IDENTIDADE.get(norm)

def _dobrar(t):
    """build123: dobra acentos (versão==versao) - quem digita
    sem acento (o comum no teclado do terminal) tem que casar
    com o texto acentuado dos documentos, e vice-versa."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t)
                   if unicodedata.category(c) != "Mn")

_SUFIXOS = ("amentos", "amento", "imentos", "imento", "adoras", "adores",
            "adora", "ador", "acoes", "acao", "idades", "idade",
            "ando", "endo", "indo", "adas", "ados", "ada", "ado",
            "idas", "idos", "ida", "ido", "ava", "aria", "eria", "iria",
            "aste", "este", "iste", "ou", "am", "ar", "er", "ir",
            "as", "es", "os", "a", "e", "o", "s")

def _radical(t):
    """build123: radical pobre e CONSISTENTE (vale o mesmo
    para o indice e para a pergunta - e a consistencia que
    casa "atualizo" com "atualizar/atualização" e "comando"
    com "comandos", coisa que o casamento exato nao fazia:
    perguntas de verdade caiam fora do corte de relevancia
    por um unico termo flexionado)."""
    for _ in range(3):
        for suf in _SUFIXOS:
            if t.endswith(suf) and len(t) - len(suf) >= 4:
                t = t[: -len(suf)]
                break
        else:
            break
    return t

def tokens(texto):
    brutos = re.findall(r"[a-zà-öø-ÿ0-9_]+", texto.lower())
    return [_radical(t) for t in (_dobrar(x) for x in brutos)
            if len(t) > 1 and t not in STOP]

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
        json.dump({"versao": 2, "trechos": trechos, "idf": idf}, f, ensure_ascii=False)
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
        idx = json.load(f)
    # build123: indice de versao antiga tem os termos sem
    # dobra de acento e sem radical (a tokenizacao mudou) -
    # casar pergunta nova com indice velho erraria tudo em
    # silencio. Versao diferente = reconstroi na hora.
    if idx.get("versao") != 2:
        indexar(indice=indice)
        with open(indice, encoding="utf-8") as f:
            idx = json.load(f)
    return idx

def recuperar_com_notas(pergunta, k=3, indice=INDICE):
    """Retorna [(nota, trecho, casados)] ordenado por nota.
    'casados' = os termos distintos da pergunta presentes no
    trecho - a relevancia da build123 usa nota E cobertura,
    porque a nota sozinha engana: um termo raro da pergunta
    ("oi", dentro de um exemplo de codigo) infla o IDF e um
    trecho qualquer passava com nota 0,54, maior que a de
    perguntas de verdade (0,13-0,28, medido no indice real).
    """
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
            casados = [t for t in q if tf.get(t, 0) > 0]
            scored.append((s, tr, casados))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]

# build123: o corte de relevancia. Com 2+ termos casados e
# nota minima, o trecho fala mesmo do assunto. Com 1 termo
# so, ele precisa ser um termo especifico (4+ letras - uma
# definicao, tipo "aparar") e a nota precisa ser alta -
# termo curto de 1-3 letras nunca sustenta um trecho.
NOTA_MINIMA = 0.10
NOTA_TERMO_UNICO = 0.30

def trecho_relevante(nota, casados):
    if len(casados) >= 2:
        return nota >= NOTA_MINIMA
    if len(casados) == 1:
        return len(casados[0]) >= 4 and nota >= NOTA_TERMO_UNICO
    return False

def recuperar(pergunta, k=3, indice=INDICE):
    return [tr for _s, tr, _c in recuperar_com_notas(pergunta, k=k, indice=indice)]

IA_BIN = os.environ.get("PROPRIA_IA_BIN", "/opt/propria/sistema/ia/llama-server")
IA_MODELO = os.environ.get("PROPRIA_IA_MODELO", os.path.join(IA_DIR, "modelo.gguf"))
IA_LOG = os.path.join(IA_DIR, "llama-server.log")
IA_PID = os.path.join(IA_DIR, "llama-server.pid")
IA_ERRO = os.path.join(IA_DIR, "ultimo-erro-ia.txt")

# build123: quem a IA e - sem esta linha, o modelo respondia
# "sou um modelo da Alibaba rodando na nuvem" (a identidade
# de fabrica do Qwen), o contrario da resposta facil e certa
# numa maquina local e offline.
SISTEMA_IA = ("Você é a IA Propria, o assistente local do Propria OS. "
              "Você roda nesta máquina, sem internet. Responda em "
              "português, de forma curta, direta e simpática.")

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
    # build123: processo velho PRESO (subiu mas nunca ficou
    # saudavel - ex.: uma tentativa anterior interrompida)
    # nao pode bloquear as proximas: se o pid do arquivo tem
    # mais de 100 s e a saude nao responde, ele e encerrado
    # e a subida recomeca limpa. Pid recente = outra subida
    # em andamento; ai so espera, sem matar nem duplicar.
    try:
        if os.path.exists(IA_PID):
            idade = time.time() - os.path.getmtime(IA_PID)
            with open(IA_PID) as f:
                pid_velho = int(f.read().strip())
            if idade > 100 and pid_velho > 0:
                try:
                    os.kill(pid_velho, 15)
                    time.sleep(2)
                    os.kill(pid_velho, 0)
                    os.kill(pid_velho, 9)
                except OSError:
                    pass
                os.unlink(IA_PID)
    except Exception:
        pass
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = "/opt/propria/sistema/ia/lib" + (
        ":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    try:
        log = open(IA_LOG, "ab")
        proc = subprocess.Popen([IA_BIN, "-m", IA_MODELO, "--host", "0.0.0.0",
                                 "--port", "8084", "-c", "4096", "--threads", "4"],
                                stdout=log, stderr=log, env=env,
                                start_new_session=True)
        with open(IA_PID, "w") as f:
            f.write(str(proc.pid))
    except Exception:
        return False
    # build123: se o processo MORRER durante a espera (foi o
    # caso do SIGILL da lib ggml: ele morria em ~2 s), nao
    # faz sentido esperar os 90 s inteiros - a falha e
    # imediata e a tentativa seguinte pode ser rapida.
    for _ in range(45):
        if servidor_no_ar():
            break
        if proc.poll() is not None:
            break
        time.sleep(2)
    if not servidor_no_ar():
        # Guarda o rabo do log do servidor para diagnostico
        # (suporte le ultimo-erro-ia.txt, nao o usuario).
        try:
            with open(IA_LOG, encoding="utf-8", errors="replace") as f:
                rabo = f.readlines()[-20:]
            with open(IA_ERRO, "w", encoding="utf-8") as f:
                f.writelines(rabo)
        except OSError:
            pass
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

def chamar_modelo(mensagens, max_tokens=400, timeout=240):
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

NAO_ACHEI = "Não achei isso nos seus documentos."

def perguntar(pergunta, k=3, usar_modelo=True, indice=INDICE):
    # build123 (a rodada da "resposta facil", foto do dono):
    # 1) conversa fiada responde aqui mesmo, sem RAG/modelo;
    # 2) documento so entra com trecho RELEVANTE (nota +
    #    cobertura) - abaixo do corte, nada de despejar o
    #    trecho "menos pior" como se fosse resposta;
    # 3) com o modelo no ar e sem documento relevante, ele
    #    responde a pergunta geral por si (e uma conversa,
    #    nao uma prova); com documento, responde do contexto
    #    e as fontes sao citadas;
    # 4) NENHUM erro tecnico aparece para o usuario: se o
    #    modelo falhar no meio, cai para o trecho relevante
    #    (quando ha) em silencio, ou para o NAO_ACHEI.
    fiada = conversa_fiada(pergunta)
    if fiada is not None:
        return fiada, []
    notas = recuperar_com_notas(pergunta, k=k, indice=indice)
    relevantes = [tr for s, tr, c in notas if trecho_relevante(s, c)]
    fontes = []
    for t in relevantes:
        rot = "%s (§%s)" % (t["fonte"], t["secao"])
        if rot not in fontes:
            fontes.append(rot)
    if not usar_modelo:
        if relevantes:
            return relevantes[0]["texto"], fontes
        return NAO_ACHEI, []
    if servidor_no_ar():
        if relevantes:
            # build123: o contexto vai CURTO de proposito - no
            # hardware da casa (i7 Haswell), avaliar ~450
            # tokens de prompt levou ~60 s; os 3 trechos
            # inteiros de antes (~2.200 tokens) estouravam o
            # tempo da chamada e a resposta caia no trecho
            # cru. Top-2 trechos, cada um cortado em 1.200
            # caracteres, e as fontes citadas sao as dos
            # trechos EFETIVAMENTE enviados ao modelo.
            enviados = relevantes[:2]
            contexto = "\n\n".join("[%s - %s]\n%s" % (t["fonte"], t["secao"], t["texto"][:1200]) for t in enviados)
            fontes_env = []
            for t in enviados:
                rot = "%s (§%s)" % (t["fonte"], t["secao"])
                if rot not in fontes_env:
                    fontes_env.append(rot)
            prompt = ("Responda em português, de forma curta e direta, usando SOMENTE o contexto abaixo. "
                      "Se o contexto não responder, diga que não sabe.\n\nCONTEXTO:\n" + contexto +
                      "\n\nPERGUNTA: " + pergunta)
            try:
                resp = chamar_modelo([{"role": "system", "content": SISTEMA_IA},
                                      {"role": "user", "content": prompt}])
                return resp, fontes_env
            except Exception:
                return relevantes[0]["texto"], fontes
        try:
            resp = chamar_modelo([{"role": "system", "content": SISTEMA_IA},
                                  {"role": "user", "content": pergunta}])
            return resp, []
        except Exception:
            return NAO_ACHEI, []
    if relevantes:
        return relevantes[0]["texto"], fontes
    return NAO_ACHEI, []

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
        resp = chamar_modelo([{"role": "system", "content": SISTEMA_IA},
                              {"role": "user", "content": prompt}], max_tokens=220)
    except Exception:
        # build123: nada de nome de excecao na tela de ninguem.
        resp = "O serviço de IA não respondeu agora; segue a leitura direta dos logs."
    if problemas:
        resp += "\nProblemas detectados nos logs (leitura direta): " + "; ".join(p.strip()[:110] for p in problemas[:4])
    return resp

# ================= build124 (Frente 4): gestao de modelos =========
# Pedido do dono: baixar modelos sugeridos (so oficiais Qwen),
# TROCAR o modelo ativo entre os instalados sem baixar nada, e
# IMPORTAR um .gguf que ele mesmo baixou (validado de verdade).
# Desenho:
#   - os modelos moram em IA_DIR/modelos/<arquivo>.gguf, cada um
#     com um <arquivo>.info ao lado (linha 1 = rotulo legivel,
#     linha 2 = URL de origem, vazia para importados);
#   - o ATIVO continua sendo o IA_MODELO (modelo.gguf) de
#     sempre - agora um SYMLINK para modelos/<arquivo>. O
#     garantir_servidor nao muda: isfile segue o link;
#   - trocar o ativo com o servidor no ar exige derruba-lo
#     (ele esta com o modelo velho na memoria): 'usar' mata o
#     pid do pidfile e apaga o pidfile; a proxima chamada a
#     garantir_servidor sobe com o modelo novo. Nada fica
#     rodando no boot por causa disto: continua sob demanda.
MODELOS_DIR = os.path.join(IA_DIR, "modelos")
MODELO_INFO = os.path.join(IA_DIR, "modelo-info.txt")


def _info_de(caminho_info):
    rotulo, url = "", ""
    try:
        with open(caminho_info, encoding="utf-8", errors="replace") as f:
            linhas = [l.strip() for l in f.readlines()]
        if linhas:
            # Formato antigo (ate a build123): o info era SO a
            # URL. Formato novo: rotulo na linha 1, URL na 2.
            if linhas[0].startswith("http"):
                url = linhas[0]
            else:
                rotulo = linhas[0]
                if len(linhas) > 1:
                    url = linhas[1]
    except OSError:
        pass
    return rotulo, url


def _nome_legado():
    # Nome de arquivo para um modelo.gguf pre-build124 (arquivo
    # regular, sem pasta de modelos), a partir do info velho.
    _r, url = _info_de(MODELO_INFO)
    if "Qwen3-1.7B" in url:
        return "Qwen3-1.7B-Q8_0.gguf", "Qwen3-1.7B (Q8_0)"
    if "Qwen2.5-0.5B" in url:
        return "Qwen2.5-0.5B-Q4_K_M.gguf", "Qwen2.5-0.5B (Q4_K_M)"
    return "modelo-importado.gguf", "Modelo importado"


def organizar_modelos():
    """Migra um modelo.gguf antigo (arquivo regular) para a
    pasta de modelos e deixa o symlink no lugar. Idempotente.
    Imprime 'organizado <nome>' ou 'nada'."""
    os.makedirs(MODELOS_DIR, exist_ok=True)
    if os.path.islink(IA_MODELO) or not os.path.isfile(IA_MODELO):
        return "nada"
    nome, rotulo = _nome_legado()
    destino = os.path.join(MODELOS_DIR, nome)
    if os.path.exists(destino):
        nome = "modelo-importado.gguf"
        destino = os.path.join(MODELOS_DIR, nome)
    _r, url = _info_de(MODELO_INFO)
    os.rename(IA_MODELO, destino)
    with open(destino + ".info", "w", encoding="utf-8") as f:
        f.write(rotulo + "\n" + url + "\n")
    os.symlink(destino, IA_MODELO)
    return "organizado " + nome


def ativo_nome():
    if os.path.islink(IA_MODELO):
        return os.path.basename(os.readlink(IA_MODELO))
    if os.path.isfile(IA_MODELO):
        return _nome_legado()[0]
    return ""


def listar_modelos():
    """Linhas para o app: 'ATIVO|<nome>' e, por modelo,
    'MODELO|<arquivo>|<bytes>|<rotulo>|<url>'."""
    organizar_modelos()
    saida = ["ATIVO|" + ativo_nome()]
    try:
        nomes = sorted(os.listdir(MODELOS_DIR))
    except OSError:
        nomes = []
    for nome in nomes:
        if not nome.endswith(".gguf"):
            continue
        caminho = os.path.join(MODELOS_DIR, nome)
        rotulo, url = _info_de(caminho + ".info")
        if not rotulo:
            rotulo = nome[:-5]
        try:
            tam = os.path.getsize(caminho)
        except OSError:
            tam = 0
        saida.append("MODELO|%s|%d|%s|%s" % (nome, tam, rotulo, url))
    return saida


def usar_modelo(nome):
    """Aponta o ativo para modelos/<nome> e derruba o servidor
    (para a proxima pergunta subir com o modelo novo)."""
    if "/" in nome or not nome.endswith(".gguf"):
        print("invalido")
        return 1
    caminho = os.path.join(MODELOS_DIR, nome)
    if not os.path.isfile(caminho):
        print("invalido")
        return 1
    rotulo, url = _info_de(caminho + ".info")
    if os.path.islink(IA_MODELO) or os.path.exists(IA_MODELO):
        os.unlink(IA_MODELO)
    os.symlink(caminho, IA_MODELO)
    with open(MODELO_INFO, "w", encoding="utf-8") as f:
        f.write((rotulo or nome[:-5]) + "\n" + url + "\n")
    # Derruba o llama-server: ele esta com o modelo VELHO na
    # memoria. O pidfile e o contrato da casa (build123).
    try:
        with open(IA_PID) as f:
            pid = int(f.read().strip())
        os.kill(pid, 15)
        os.unlink(IA_PID)
    except (OSError, ValueError):
        pass
    print("usando " + nome)
    return 0


def importar_modelo(origem):
    """Valida um .gguf trazido pelo dono e copia para a pasta
    de modelos. Recusa educada e seca (o app traduz): imprime
    'invalido' para qualquer problema - extensao errada,
    arquivo que nao comeca com a assinatura GGUF, ou pequeno
    demais para ser um modelo. 'ja-existe' se ja estava la."""
    import shutil
    base = os.path.basename(origem or "")
    if not base.lower().endswith(".gguf") or not os.path.isfile(origem):
        print("invalido")
        return 1
    try:
        if os.path.getsize(origem) < 1000000:
            print("invalido")
            return 1
        with open(origem, "rb") as f:
            if f.read(4) != b"GGUF":
                print("invalido")
                return 1
    except OSError:
        print("invalido")
        return 1
    os.makedirs(MODELOS_DIR, exist_ok=True)
    destino = os.path.join(MODELOS_DIR, base)
    if os.path.exists(destino):
        print("ja-existe " + base)
        return 0
    shutil.copyfile(origem, destino)
    with open(destino + ".info", "w", encoding="utf-8") as f:
        f.write(base[:-5] + "\n\n")
    print("importado %s %d" % (base, os.path.getsize(destino)))
    return 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); return 2
    cmd = args[0]
    if cmd == "modelos":
        # build124 (Frente 4): a lista que o app de conversa
        # mostra na tela Modelos.
        for linha in listar_modelos():
            print(linha)
        return 0
    if cmd == "usar":
        return usar_modelo(args[1] if len(args) > 1 else "")
    if cmd == "importar":
        return importar_modelo(args[1] if len(args) > 1 else "")
    if cmd == "organizar":
        print(organizar_modelos())
        return 0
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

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
#   ia.py biblioteca                     (build130: o mapa do vault, sem modelo)
#   ia.py guardar-nota <arq.json>        (build130: {titulo, texto, links})
#   ia.py resumir-nota @<arq-com-o-id>   (build130: imprime so o resumo)
#   ia.py aplicar-resumo <arq.json>      (build130: {nota, resumo})
#   ia.py marcar-nota @<arq-com-o-id>    (build132: a nota vira registro da IA)
#   ia.py desmarcar-nota @<arq-com-o-id> (build132: a nota volta a ser fonte)
#   ia.py nuvem estado|configurar @arq|testar|apagar
#                                        (build135: o provedor de nuvem Gemini)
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

# ================= build130: a biblioteca (o vault) =================
# O desenho do dono: LLM = cerebro, esta camada = o ANALISTA
# (le ANTES, sem gastar o modelo), e o vault = a SECRETARIA
# (a memoria organizada). O vault e uma pasta comum de notas
# .md em dados/Notas/ - formato de vault do Obsidian: o dono
# abre a MESMA pasta no Obsidian do Debian/Windows e edita;
# aqui dentro quem le e este indice. Convencoes: titulo =
# primeiro "# " da nota (ou o nome do arquivo); links
# [[nota]] e [[pasta/nota]]; tags #tag no texto.
VAULT_DIR = os.environ.get("PROPRIA_IA_VAULT", os.path.join(BASE_DADOS, "Notas"))

def garantir_vault():
    """Cria dados/Notas/ e, SOMENTE se ele nao tiver nenhuma
    nota, semeia a copia do Manual-Propria.md - a biblioteca
    nasce com material real, e a copia e do dono (ele edita,
    apaga, reorganiza; a semente nunca volta por cima)."""
    try:
        os.makedirs(VAULT_DIR, exist_ok=True)
        for raiz, _dirs, nomes in os.walk(VAULT_DIR):
            if any(n.endswith(".md") for n in nomes):
                return
    except OSError:
        return
    manual = os.environ.get("PROPRIA_IA_MANUAL",
                            "/opt/propria/ia-docs/Manual-Propria.md")
    try:
        with open(manual, encoding="utf-8", errors="replace") as f:
            texto = f.read()
        with open(os.path.join(VAULT_DIR, "Manual-Propria.md"), "w",
                  encoding="utf-8") as f:
            f.write(texto)
    except OSError:
        pass

_RE_LINK = re.compile(r"\[\[([^\]]+)\]\]")
_RE_TAG = re.compile(r"(?:^|\s)#([A-Za-zÀ-ÖØ-öø-ÿ0-9_][\wÀ-ÖØ-öø-ÿ-]*)")

def _titulo_nota(texto, nome_arquivo):
    for linha in texto.splitlines()[:60]:
        m = re.match(r"^#\s+(.+)", linha)
        if m:
            return m.group(1).strip()
    return os.path.splitext(nome_arquivo)[0]

def _tags_nota(texto):
    tags = set()
    for linha in texto.splitlines():
        if re.match(r"^#{1,6}\s", linha):
            continue  # titulo de secao nao e tag
        for m in _RE_TAG.finditer(linha):
            tags.add(m.group(1).lower())
    return sorted(tags)

def _links_brutos(texto):
    brutos = []
    for m in _RE_LINK.finditer(texto):
        alvo = m.group(1).split("|")[0].split("#")[0].strip()
        if alvo:
            brutos.append(alvo)
    return brutos

# ================= build132 (Frente 1): a marca de origem ====
# O dono pegou o ciclo na flagra (2026-12-06): perguntou ao
# Gemma 4, o modelo nao subiu, e o fallback serviu a resposta
# ANTIGA do Qwen3 - salva no vault pelo Guardar - como se
# fosse o documento mais relevante. "O problema esta na
# estrutura": resposta da IA nao pode virar fonte de verdade
# da IA. A marca e a linha abaixo, gravada no FRONTMATTER
# YAML da nota (a convencao de propriedades do Obsidian:
# discreta, legivel, nao vira texto da nota). Nota marcada
# continua na Biblioteca (com o selo), mas o analista NUNCA a
# serve: nem fundamentando resposta, nem como trecho de
# fallback - e o dono marca/desmarca qualquer nota no app.
MARCA_ORIGEM = "origem: resposta-da-ia"

def _origem_ia(texto):
    """True se a nota carrega a marca: dentro do frontmatter
    YAML do topo, ou como linha solta nas primeiras linhas
    (a forma das notas intocaveis, onde a marca entra depois
    do <!-- nao-editar --> para nao mexer no comeco dela)."""
    linhas = (texto or "").splitlines()
    if linhas and linhas[0].strip() == "---":
        for l in linhas[1:12]:
            if l.strip() == "---":
                break
            if l.strip() == MARCA_ORIGEM:
                return True
    for l in linhas[:5]:
        if l.strip() == MARCA_ORIGEM:
            return True
    return False

def _provedor_nota(texto):
    """build135 (F1): o provedor gravado no frontmatter da
    nota ('provedor: nuvem'/'provedor: local', ao lado da
    marca de origem). Devolve 'nuvem'/'local' ou None -
    nota antiga, sem a linha, tem provedor desconhecido e o
    indice v4 sem o campo continua valendo (campo ausente
    le como None em todo lugar)."""
    linhas = (texto or "").splitlines()
    if not linhas or linhas[0].strip() != "---":
        return None
    for l in linhas[1:40]:
        if l.strip() == "---":
            break
        if l.startswith("provedor:"):
            valor = l.split(":", 1)[1].strip().lower()
            if valor in ("nuvem", "local"):
                return valor
            return None
    return None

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

def _caminhos_padrao():
    # build130: o vault vem PRIMEIRO - na deduplicacao por
    # texto, a copia da biblioteca vence a de ia-docs (a
    # semente do Manual existe nos dois lugares).
    return [VAULT_DIR] + list(DOCS_PADRAO)

def _impressao_fontes(caminhos):
    """{caminho: [mtime, tamanho]} de tudo que o indice le -
    a impressao digital que o carregar_indice compara para
    saber se o vault (ou qualquer fonte) mudou."""
    out = {}
    for arq in coletar_fontes(caminhos):
        try:
            st = os.stat(arq)
            out[arq] = [int(st.st_mtime), st.st_size]
        except OSError:
            pass
    return out

def indexar(caminhos=None, indice=INDICE):
    # build130: o indice vira v3 - o MAPA da biblioteca.
    # (build132: v4, com o campo origem_ia - ver indexar.)
    # Cada trecho do vault carrega a nota (id = caminho
    # relativo sem .md) e o titulo dela; o mapa "notas"
    # guarda titulo, tags e os links RESOLVIDOS (o grafo que
    # a expansao por links anda). Os documentos antigos
    # (ia-docs, dados/documentos) seguem indexados como
    # antes, sem nota - a citacao deles nao muda.
    garantir_vault()
    caminhos = caminhos or _caminhos_padrao()
    trechos = []
    notas = {}
    vistos = set()
    for arq in coletar_fontes(caminhos):
        try:
            with open(arq, encoding="utf-8", errors="replace") as f:
                texto = f.read()
        except OSError:
            continue
        nota_id, titulo = "", ""
        origem_ia = False
        provedor = None
        if os.path.abspath(arq).startswith(os.path.abspath(VAULT_DIR) + os.sep):
            rel = os.path.relpath(arq, VAULT_DIR)
            nota_id = rel[:-3] if rel.endswith(".md") else rel
            titulo = _titulo_nota(texto, os.path.basename(arq))
            # build132 (Frente 1): a marca de origem da nota
            # (resposta antiga da IA) entra no mapa e em cada
            # trecho dela - e o que o analista consulta para
            # nunca servi-la como fonte.
            origem_ia = _origem_ia(texto)
            # build135 (F1): o provedor da geracao que virou
            # esta nota (frontmatter) entra junto - e o selo
            # ia-nuvem/ia-local da Biblioteca.
            provedor = _provedor_nota(texto)
            if nota_id not in notas:
                notas[nota_id] = {
                    "titulo": titulo,
                    "tags": _tags_nota(texto),
                    "links_brutos": _links_brutos(texto),
                    "arquivo": rel,
                    "alvos": [],
                    "rotulo": "",
                    "origem_ia": origem_ia,
                    "provedor": provedor,
                }
        for tr in dividir_trechos(os.path.basename(arq), texto):
            # Dedupe por texto: o mesmo trecho em duas fontes
            # (a semente do Manual no vault E em ia-docs; e o
            # manual ja entrava dobrado, arquivo + pasta)
            # conta UMA vez - a primeira fonte fica.
            if tr["texto"] in vistos:
                continue
            vistos.add(tr["texto"])
            tr["nota"] = nota_id
            tr["titulo"] = titulo
            tr["origem_ia"] = origem_ia
            tr["provedor"] = provedor
            trechos.append(tr)
    # Resolve os links: pelo id relativo, ou pelo nome do
    # arquivo quando ele e unico no vault (e assim que o
    # Obsidian resolve [[Nome]] solto).
    por_base = {}
    for nid in notas:
        base = os.path.basename(nid).lower()
        por_base.setdefault(base, []).append(nid)
    for nid, n in notas.items():
        base = os.path.basename(nid)
        n["rotulo"] = base if len(por_base[base.lower()]) == 1 else nid
        alvos = []
        for bruto in n["links_brutos"]:
            alvo = bruto[:-3] if bruto.lower().endswith(".md") else bruto
            cand = None
            for nid2 in notas:
                if nid2.lower() == alvo.lower():
                    cand = nid2
                    break
            if cand is None and len(por_base.get(os.path.basename(alvo).lower(), [])) == 1:
                cand = por_base[os.path.basename(alvo).lower()][0]
            if cand is not None and cand != nid and cand not in alvos:
                alvos.append(cand)
        n["alvos"] = alvos
        del n["links_brutos"]
    df = Counter()
    for t in trechos:
        t["tf"] = dict(Counter(tokens(t["texto"])))
        for termo in t["tf"]:
            df[termo] += 1
    n = max(len(trechos), 1)
    idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
    os.makedirs(os.path.dirname(indice), exist_ok=True)
    with open(indice, "w", encoding="utf-8") as f:
        # build132: versao 4 - os trechos e o mapa ganham o
        # campo origem_ia (Frente 1); indice v3 nao tem o
        # campo e o carregar_indice o reconstrói na hora.
        json.dump({"versao": 4, "trechos": trechos, "idf": idf,
                   "notas": notas,
                   "arquivos": _impressao_fontes(caminhos)},
                  f, ensure_ascii=False)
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
    # build130: alem da versao, a IMPRESSAO das fontes - se
    # qualquer arquivo mudou (o dono editou uma nota no
    # Obsidian, o Guardar gravou outra, o resumo entrou), o
    # mapa reconstrói aqui, na hora, sem chamar o modelo:
    # e assim que a pergunta seguinte enxerga a nota nova.
    if idx.get("versao") != 4 or \
            idx.get("arquivos") != _impressao_fontes(_caminhos_padrao()):
        indexar(indice=indice)
        with open(indice, encoding="utf-8") as f:
            idx = json.load(f)
    return idx

def recuperar_com_notas(pergunta, k=3, indice=INDICE):
    """Retorna [(nota, trecho, casados, idf_max)] ordenado
    por nota. 'casados' = os termos distintos da pergunta
    presentes no trecho - a relevancia da build123 usa nota E
    cobertura, porque a nota sozinha engana: um termo raro da
    pergunta ("oi", dentro de um exemplo de codigo) infla o
    IDF e um trecho qualquer passava com nota 0,54, maior
    que a de perguntas de verdade (0,13-0,28, medido no
    indice real). 'idf_max' (build128) = o maior IDF entre os
    casados: a especificidade do melhor termo casado, usada
    pelo corte novo de trecho_relevante.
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
            idf_max = max((idf.get(t, 1.0) for t in casados), default=0.0)
            scored.append((s, tr, casados, idf_max))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]

# build123: o corte de relevancia. Com 2+ termos casados e
# nota minima, o trecho fala mesmo do assunto. Com 1 termo
# so, ele precisa ser um termo especifico (4+ letras - uma
# definicao, tipo "aparar") e a nota precisa ser alta -
# termo curto de 1-3 letras nunca sustenta um trecho.
# build128 (Frente 4): o caminho dos 2+ termos ganha a
# ESPECIFICIDADE - pelo menos um termo casado precisa ser
# especifico (IDF >= IDF_ESPECIFICO). Medido na build125:
# "onde vivem os pinguins da savana" casava 2+ termos
# GENERICOS dos manuais ("vivem", "animais"...) com nota
# 0,173 - dentro da faixa das perguntas de verdade
# (0,13-0,28), entao nota e cobertura NAO separam os dois
# mundos; o que separa e a especificidade: pergunta de
# documento de verdade casa ao menos um termo raro
# ("atualizar", "torrent", "senha" - IDF alto); a pergunta
# geral capturada so casa vocabulario comum (IDF baixo).
# IDF aqui = log((n+1)/(df+1)) + 1: 2,5 ~= termo presente
# em ate ~1/5 dos trechos do indice.
NOTA_MINIMA = 0.10
NOTA_TERMO_UNICO = 0.30
IDF_ESPECIFICO = 2.5

def trecho_relevante(nota, casados, idf_max=0.0, n_termos=0):
    if len(casados) >= 2:
        return nota >= NOTA_MINIMA and idf_max >= IDF_ESPECIFICO
    if len(casados) == 1:
        # build130 (correcao do aceite): dois guardas novos no
        # termo unico. (a) especificidade: idf_max no mesmo
        # piso do caminho de 2+ termos. (b) COBERTURA: se a
        # pergunta tem 3+ termos de conteudo e so UM casou,
        # nao basta - foi o que aconteceu no guest: "qual o
        # maior animal da savana africana" (4 termos) casou so
        # "maior" com o trechinho do Manual que documenta a
        # funcao maior(lista) (nota 0,726, idf 3,63) e o "nao
        # sabe" saiu citando essa fonte espuria. O caminho do
        # termo unico fica para a pergunta CURTA (1-2 termos:
        # uma busca especifica), que e para o que ele existe.
        return (len(casados[0]) >= 4 and nota >= NOTA_TERMO_UNICO
                and idf_max >= IDF_ESPECIFICO and n_termos <= 2)
    return False

# build128 (Frente 4): a resposta "nao sei" NAO cita fontes.
# O dono recebeu do Gemma 4 E do Qwen3-8B: "Nao sei.
# Fontes: Manual-Propria.md (§6.1 O formato)" - a linha de
# fontes e impressa pelo APP a partir da lista que o
# perguntar devolve, nao pelo modelo; se o modelo admitiu
# que o contexto nao responde, citar o trecho que ele NAO
# usou e ruido (e parece deboche). A deteccao e do lado da
# RESPOSTA: comeca com/declara a admissao nas primeiras
# linhas (dobra de acento via _dobrar).
_ADMISSOES = ("nao sei", "nao sabe", "nao encontrei", "nao achei",
              "nao ha inform", "nao possuo inform",
              "nao tenho inform", "o contexto nao",
              "nao esta no contexto", "nao consta", "desconheco",
              "nao foi possivel encontrar")

def _resposta_e_nao_sei(resp):
    ini = _dobrar((resp or "")[:220].lower())
    return any(a in ini for a in _ADMISSOES)

def recuperar(pergunta, k=3, indice=INDICE):
    return [tr for _s, tr, _c, _i in recuperar_com_notas(pergunta, k=k, indice=indice)]

# ================= build130 (Frente 2): o pacote de contexto ====
# O ANALISTA monta o dossie ANTES do modelo: os trechos
# PRIMARIOS sao os de sempre (o portao de relevancia da
# build128, dentro do top-k - INTOCADO), e os SECUNDARIOS
# sao o melhor trecho de cada nota LIGADA (1 salto no grafo
# de [[links]]) as notas dos primarios. Orcamento honesto:
# primario + secundario disputam o MESMO teto de k trechos
# - link nao soma contexto alem do teto, so disputa lugar
# nele. Sem primario nao ha expansao: o caminho do "nao
# sei" continua sem contexto nenhum (build128).
def recuperar_contexto(pergunta, k=3, indice=INDICE):
    """Devolve [(trecho, secundario)] na ordem de envio."""
    idx = carregar_indice(indice)
    notas = idx.get("notas") or {}
    scored = recuperar_com_notas(pergunta, k=10, indice=indice)
    n_termos = len(set(tokens(pergunta)))
    # build132 (Frente 1): trecho de nota MARCADA (resposta
    # antiga da IA) NUNCA e primario - nem fundamenta a
    # resposta, nem cai no trecho de fallback. A varredura
    # passa do top-k justamente para a nota marcada nao
    # roubar o lugar de uma fonte de verdade logo abaixo
    # dela na lista (o portao de relevancia nao muda).
    primarios = []
    for s, tr, c, im in scored:
        if len(primarios) >= k:
            break
        if tr.get("origem_ia"):
            continue
        if trecho_relevante(s, c, im, n_termos):
            primarios.append(tr)
    pacote = [(tr, False) for tr in primarios]
    if not primarios or len(pacote) >= k:
        return pacote
    notas_hit = []
    for tr in primarios:
        n = tr.get("nota")
        if n and n not in notas_hit:
            notas_hit.append(n)
    alvos = []
    for n in notas_hit:
        for a in (notas.get(n) or {}).get("alvos") or []:
            # build132 (Frente 1): a expansao por link tambem
            # nao entra em nota marcada - contexto vizinho
            # nao e brecha para a resposta antiga voltar.
            if (notas.get(a) or {}).get("origem_ia"):
                continue
            if a not in notas_hit and a not in alvos:
                alvos.append(a)
    if not alvos:
        return pacote
    # O melhor trecho de cada nota-alvo: o de maior nota na
    # busca; se a nota nao pontuou nada (o caso classico da
    # cadeia: a resposta mora numa nota que a pergunta nao
    # nomeia), entra o PRIMEIRO trecho dela - e a nota que
    # o dono abriria ao seguir o link.
    melhor = {}
    for s, tr, c, im in scored:
        n = tr.get("nota")
        if n and n not in melhor:
            melhor[n] = tr
    usados = {id(tr) for tr in primarios}
    for a in alvos:
        if len(pacote) >= k:
            break
        tr = melhor.get(a)
        if tr is None:
            for cand in idx["trechos"]:
                if cand.get("nota") == a:
                    tr = cand
                    break
        if tr is not None and id(tr) not in usados:
            pacote.append((tr, True))
            usados.add(id(tr))
    return pacote

def _rotulo_fonte(tr):
    """A citacao: nota do vault cita pelo TITULO; documento
    antigo, pelo arquivo - os dois com a secao."""
    if tr.get("nota"):
        return "%s (§%s)" % (tr.get("titulo") or tr["fonte"], tr["secao"])
    return "%s (§%s)" % (tr["fonte"], tr["secao"])

ARQ_FONTES = os.path.join(IA_DIR, "fontes-atuais.txt")

def _gravar_fontes(trechos):
    """O arquivo que o app le ao montar o Guardar: as fontes
    DESTE turno, uma por linha - NOTA|id|titulo|secao para o
    vault (viram os links sugeridos), DOC|rotulo para o
    resto. Sem fontes, o arquivo fica vazio."""
    try:
        os.makedirs(IA_DIR, exist_ok=True)
        tmp = ARQ_FONTES + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for tr in trechos:
                if tr.get("nota"):
                    f.write("NOTA|%s|%s|%s\n" % (tr["nota"],
                                                 tr.get("titulo") or "",
                                                 tr["secao"]))
                else:
                    f.write("DOC|%s\n" % _rotulo_fonte(tr))
        os.replace(tmp, ARQ_FONTES)
    except OSError:
        pass

IA_MODELO = os.environ.get("PROPRIA_IA_MODELO", os.path.join(IA_DIR, "modelo.gguf"))
IA_BIN_EMBARCADO = "/opt/propria/sistema/ia/llama-server"
IA_BIN_PRISM = os.environ.get("PROPRIA_IA_BIN_PRISM",
                              "/opt/propria/sistema/ia/llama-server-prism")

def _binario_para_modelo():
    """build125 (Frente 4 - fork Prism): o llama-server do
    fork PrismML-Eng/llama.cpp, instalado LADO A LADO como
    llama-server-prism, so e chamado para os arquivos que o
    embarcado NAO le: os formatos PQ2_0/PTQ1_0 da Prism (o
    embarcado devolve erro de layout de tensor no Q2_0
    legado do Ternary-Bonsai-8B, e o arquivo que o fork le
    e o PQ2_0). Os Bonsai de formato comum (Q1_0 do 8B e do
    27B, Q2_0 grupo-64 do 2-4B) foram provados no servidor
    EMBARCADO no aceite da build125 e seguem nele - a rota
    e pela evidencia, nao pelo sobrenome do modelo: no
    guest de 4 GB o fork nao terminou de carregar o 27B em
    120 s (ele reempacota os pesos na carga), enquanto o
    embarcado o respondeu. Todos os demais modelos seguem
    no embarcado, intocado. Sem o binario do fork na
    maquina, tudo cai no embarcado, como antes. A escolha
    e pelo nome do arquivo do modelo ativo (o alvo do link
    modelo.gguf), refeita a cada processo - o ia.py e
    chamado por pergunta, entao trocar de modelo troca o
    servidor junto, sem estado velho."""
    if os.path.isfile(IA_BIN_PRISM) and os.access(IA_BIN_PRISM, os.X_OK):
        try:
            alvo = os.path.basename(os.path.realpath(IA_MODELO)).lower()
        except Exception:
            alvo = ""
        if "pq2_0" in alvo or "ptq1_0" in alvo:
            return IA_BIN_PRISM
    return IA_BIN_EMBARCADO

IA_BIN = os.environ.get("PROPRIA_IA_BIN") or _binario_para_modelo()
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

def _pid_e_servidor(pid):
    """build127 (Frente 8): o pid e de um llama-server (o
    embarcado ou o da rota PRISM)? Le o /proc/<pid>/cmdline;
    zumbi conta como morto (o cmdline dele esta vazio)."""
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return b"llama-server" in f.read()
    except OSError:
        return False


def _esperar_saude_pid(pid, limite_s):
    """build127 (Frente 8): espera o /health de um servidor que
    OUTRA chamada ja subiu e esta CARREGANDO (a carga fria da
    rota PRISM passa de 90 s com folga - no guest, ~14 min).
    True se ficou saudavel; False se o processo morreu no
    caminho ou o teto estourou."""
    import time
    fim = time.time() + limite_s
    while time.time() < fim:
        if servidor_no_ar():
            return True
        if not _pid_e_servidor(pid):
            return False
        time.sleep(2)
    return servidor_no_ar()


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
    camada de consulta responde com o trecho, como antes).
    build132 (Frente 2): TODA saida de falha grava o
    motivo-ia.txt classificado - e a materia-prima da frase
    simples que a tela mostra (ver _linha_motivo)."""
    if servidor_no_ar():
        _limpar_motivo()
        return True
    if not (os.path.isfile(IA_BIN) and os.access(IA_BIN, os.X_OK)):
        _gravar_motivo("desconhecido",
                       "o programa do servidor de IA nao esta nesta maquina")
        return False
    if not os.path.isfile(IA_MODELO):
        # O symlink do ativo aponta para um arquivo que sumiu
        # (ou nem ha symlink): o nome que a tela mostra e o do
        # alvo do link - e o arquivo que o dono procura.
        nome = (os.path.basename(os.readlink(IA_MODELO))
                if os.path.islink(IA_MODELO) else "modelo.gguf")
        _gravar_motivo("arquivo", nome)
        return False
    # Arquivo presente mas ilegivel como GGUF (download
    # cortado, copia errada): o servidor morreria na largada
    # do mesmo jeito - o motivo ja sai pronto daqui.
    try:
        with open(IA_MODELO, "rb") as f:
            if f.read(4) != b"GGUF":
                _gravar_motivo("arquivo", _nome_modelo_ativo())
                return False
    except OSError:
        _gravar_motivo("arquivo", _nome_modelo_ativo())
        return False
    import subprocess, time
    # build127 (Frente 8): o pid do arquivo pode ser de um
    # servidor AINDA CARREGANDO. A versao antiga (build123)
    # fazia duas coisas erradas com ele: a limpeza de "pid
    # velho" o MATAVA se o arquivo tinha mais de 100 s, e a
    # espera de saude desistia em ~90 s - na rota PRISM (carga
    # fria de minutos), o resumir-conversa voltava SEMPRE
    # vazio e a compactacao a frio nunca funcionava; pior, a
    # pergunta seguinte matava a carga em andamento e
    # recomecava do zero. Agora: pid vivo DE UM llama-server =
    # subida em andamento, e o caminho e ESPERAR a saude dele
    # (teto generoso, morte detectada na hora); pid morto ou
    # de OUTRO processo (reciclado) = so limpa o arquivo, sem
    # matar ninguem (matar um pid reciclado derrubaria um
    # processo inocente).
    try:
        if os.path.exists(IA_PID):
            with open(IA_PID) as f:
                pid_velho = int(f.read().strip())
            if pid_velho > 0 and _pid_e_servidor(pid_velho):
                if _esperar_saude_pid(pid_velho, 600):
                    return True
                # morreu durante a espera: limpa e sobe outro
                try:
                    os.unlink(IA_PID)
                except OSError:
                    pass
            elif pid_velho > 0:
                try:
                    os.unlink(IA_PID)
                except OSError:
                    pass
    except Exception:
        pass
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = "/opt/propria/sistema/ia/lib" + (
        ":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    # build125 (Frente 2 - o pedido "aumenta o KV cache"): a
    # janela de contexto era -c 4096 e TODA resposta era
    # cortada em 400 tokens (chamar_modelo) - o Tetris do dono
    # morria no meio por isso, alem do limite do modelo. A
    # janela sobe para 16384 com o cache KV QUANTIZADO
    # (q8_0 no K e no V): no Qwen3-8B o KV fp16 de 16k custaria
    # ~2,3 GB; em q8_0 cai para ~1,15 GB, cabendo na maquina
    # dele (~8 GB, modelo ~5 GB). Se o llama.cpp embarcado um
    # dia nao aceitar as flags de cache (argumento
    # desconhecido = o processo MORRE na largada), a segunda
    # configuracao (8192 fp16, o mesmo ~1,15 GB) assume - a
    # queda so acontece com o processo morto; processo vivo
    # porem lento carregando NAO dispara a queda (ele esta
    # trabalhando, nao falhando). A configuracao que subiu
    # fica registrada em servidor-config.txt (suporte le; a
    # tela nao mostra nada disto).
    configs = [
        ("janela 16384, cache q8_0",
         ["-c", "16384", "--cache-type-k", "q8_0", "--cache-type-v", "q8_0"]),
        ("janela 8192, cache fp16",
         ["-c", "8192"]),
    ]
    subiu = False
    for rotulo_cfg, extra in configs:
        try:
            log = open(IA_LOG, "ab")
            proc = subprocess.Popen([IA_BIN, "-m", IA_MODELO, "--host", "127.0.0.1",
                                     "--port", "8084", "--threads", "4"] + extra,
                                    stdout=log, stderr=log, env=env,
                                    start_new_session=True)
            with open(IA_PID, "w") as f:
                f.write(str(proc.pid))
        except Exception:
            _gravar_motivo("desconhecido",
                           "o servidor de IA nao conseguiu nem partir")
            return False
        # build123: se o processo MORRER durante a espera (foi
        # o caso do SIGILL da lib ggml: ele morria em ~2 s), nao
        # faz sentido esperar o teto inteiro - a falha e
        # imediata e a tentativa seguinte pode ser rapida.
        # build127 (Frente 8): o teto sobe de ~90 s para 600 s
        # ENQUANTO O PROCESSO VIVE - a carga fria da rota PRISM
        # (e a de modelos grandes no embarcado) passa dos 90 s
        # antigos com folga, e desistir no meio deixava o
        # resumir-conversa sempre vazio.
        morreu = False
        fim_espera = time.time() + 600
        while time.time() < fim_espera:
            if servidor_no_ar():
                break
            if proc.poll() is not None:
                morreu = True
                break
            time.sleep(2)
        if servidor_no_ar():
            try:
                with open(os.path.join(IA_DIR, "servidor-config.txt"), "w",
                          encoding="utf-8") as f:
                    f.write(rotulo_cfg + "\n")
            except OSError:
                pass
            subiu = True
            break
        if not morreu:
            # Vivo mas nao respondeu nem em 600 s: nao e erro de
            # argumento - insistir na outra configuracao so
            # recomecaria a mesma carga lenta. Desiste aqui.
            break
        # Morreu na largada (ex.: flag desconhecida): limpa o
        # pidfile e tenta a proxima configuracao.
        try:
            os.unlink(IA_PID)
        except OSError:
            pass
    if not subiu:
        # Guarda o rabo do log do servidor para diagnostico
        # (suporte le ultimo-erro-ia.txt, nao o usuario).
        try:
            with open(IA_LOG, encoding="utf-8", errors="replace") as f:
                rabo = f.readlines()[-20:]
            with open(IA_ERRO, "w", encoding="utf-8") as f:
                f.writelines(rabo)
        except OSError:
            pass
        # build132 (Frente 2): e classifica - memoria ou a
        # linha curta - para a tela nao ficar no "nao subiu".
        codigo, detalhe = _classificar_carga()
        _gravar_motivo(codigo, detalhe)
        return False
    _limpar_motivo()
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

# build125 (Frente 2): os tetos de geracao. Ate a build124
# TODA chamada usava max_tokens=400 - uma resposta de codigo
# (o Tetris do dono) era CORTADA no meio, sempre. Agora cada
# caminho tem o seu teto, e quem manda no comprimento da
# resposta de documento e a INSTRUCAO do prompt ("curta e
# direta"), nao o corte seco:
#   - LIVRE (conversa geral, codigo): 4000 - teto de seguranca
#     para resposta longa de verdade; o modelo para no fim
#     natural muito antes (um Tetris inteiro tem ~900).
#   - DOCUMENTO (sintese do RAG): 1200 - a instrucao manda
#     curta; o teto e so a rede para um deslize verboso.
#   - RESUMO de logs: 220, como sempre (resumo por desenho).
# Os timeouts acompanham: gerar ate 4000 tokens nesta CPU
# (~3-6 tokens/s no 8B) pode passar de 10 minutos; o teto de
# espera e folgado para a resposta longa NAO morrer no meio
# e cair no fallback mudo.
TETO_LIVRE = 4000
TETO_DOCUMENTO = 1200
TIMEOUT_LIVRE = 1500
TIMEOUT_DOCUMENTO = 600

# ================= build126 (Frente 6): o medidor de contexto ====
# O dono, com um modelo grande gerando uma resposta longa:
# "nao sei quantos tokens esta processando, nao sei se e
# viavel". Agora cada chamada ao modelo alimenta o arquivo
# uso-atual.txt (IA_DIR), que o app de conversa le no tique e
# mostra como o medidor (prompt + gerados contra a janela):
#   - ANTES da chamada, o prompt e estimado pelo /tokenize do
#     proprio servidor (o template de chat soma alguns tokens
#     que so o usage final traz exatos);
#   - DURANTE a geracao, uma thread le o /slots do servidor a
#     cada ~1,5 s: n_decoded e o numero REAL de tokens ja
#     gerados no slot ativo e n_ctx e a janela real da
#     configuracao que subiu (16384, ou 8192 na reserva) - o
#     medidor anda AO VIVO, nao so no fim;
#   - NO FIM, o usage da propria resposta (exato) sobrescreve.
# E a Frente 10c mora aqui tambem: se o servidor some no meio
# de uma geracao (morto no logout, OOM, crash), a excecao da
# chamada marca servidor-caiu.txt - o app le a marca quando a
# "resposta" chega e mostra o caminho do Tentar de novo, em
# vez de fingir que nada aconteceu.
JANELA_PADRAO = 16384
ARQ_USO = os.path.join(IA_DIR, "uso-atual.txt")
ARQ_CAIU = os.path.join(IA_DIR, "servidor-caiu.txt")
_janela_vista = [JANELA_PADRAO]


def _escrever_uso(prompt, gerados, janela, exato, taxa=None):
    # build127 (Frente 5): a linha taxa_txt leva a taxa de
    # geracao (tokens/s) ja formatada com uma casa e virgula
    # ("1,3") - vazia enquanto nao ha taxa (a vigia ainda nao
    # viu token ou o turno nao fechou). O app mostra a taxa ao
    # vivo durante a geracao e a exata (dos timings da
    # resposta) no fim do turno.
    try:
        tmp = ARQ_USO + ".tmp"
        taxa_txt = "" if taxa is None else ("%.1f" % taxa).replace(".", ",")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("prompt=%d\ngerados=%d\njanela=%d\nexato=%s\ntaxa_txt=%s\n"
                    % (prompt, gerados, janela, "sim" if exato else "nao",
                       taxa_txt))
        os.replace(tmp, ARQ_USO)
    except OSError:
        pass


def _estimar_prompt(mensagens):
    try:
        texto = "\n".join(m.get("content", "") for m in mensagens)
        corpo = json.dumps({"content": texto}).encode("utf-8")
        req = urllib.request.Request(IA_URL.rstrip("/") + "/tokenize",
                                     data=corpo,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.loads(r.read().decode("utf-8"))
        return len(d.get("tokens", []))
    except Exception:
        return 0


def _vigiar_geracao(parar, prompt_est):
    import time as _tempo
    # build127 (Frente 5): a taxa ao vivo e a media acumulada
    # desde o primeiro token decodificado (estavel mesmo com
    # amostras de ~1,5 s; a taxa EXATA do turno vem dos
    # timings da resposta, em chamar_modelo).
    t_gen = None
    n_gen0 = 0
    while not parar.is_set():
        try:
            req = urllib.request.Request(IA_URL.rstrip("/") + "/slots")
            with urllib.request.urlopen(req, timeout=3) as r:
                slots = json.loads(r.read().decode("utf-8"))
            melhor = None
            for s in slots:
                if not isinstance(s, dict):
                    continue
                nd = s.get("n_decoded", 0)
                if melhor is None or nd > melhor.get("n_decoded", 0):
                    melhor = s
            if melhor is not None:
                if melhor.get("n_ctx"):
                    _janela_vista[0] = int(melhor["n_ctx"])
                nd = int(melhor.get("n_decoded", 0))
                taxa = None
                if nd > 0:
                    agora = _tempo.time()
                    if t_gen is None:
                        t_gen = agora
                        n_gen0 = nd
                    elif agora - t_gen >= 2.0:
                        taxa = (nd - n_gen0) / (agora - t_gen)
                _escrever_uso(prompt_est, nd,
                              _janela_vista[0], False, taxa)
        except Exception:
            pass
        parar.wait(1.5)


def _marcar_queda():
    try:
        with open(ARQ_CAIU, "w", encoding="utf-8") as f:
            f.write("o servidor de IA caiu durante uma geracao\n")
    except OSError:
        pass


# ================= build131 (Frente B): o fallback declarado ====
# O reteste do Tetris com o Qwen3-8B (build130, PROVA-TETRIS-8B)
# pegou a desonestidade na flagra: com o servidor fora do ar, esta
# camada devolvia o trecho recuperado CRU + "Fontes:" - o eco se
# disfarçava de resposta do modelo, e a conferência entre fatias
# aprovava o eco como se fosse geração. A regra nova, sem exceção:
# trecho sem geração NUNCA sai no formato de resposta. Ele sai
# ROTULADO (o texto abaixo abre a resposta), SEM fontes (nada foi
# gerado a partir delas; o Guardar não herda fonte falsa) e com a
# marca resposta-fallback.txt, que o app lê ao fim do turno para
# mostrar o aviso de indisponibilidade com o Tentar de novo.
ROTULO_FALLBACK = ("O modelo está indisponível agora. "
                   "Trecho mais relevante das suas notas/documentos:")
ARQ_FALLBACK = os.path.join(IA_DIR, "resposta-fallback.txt")


def _marcar_fallback():
    try:
        with open(ARQ_FALLBACK, "w", encoding="utf-8") as f:
            f.write("esta resposta e um trecho, nao uma geracao\n")
    except OSError:
        pass


def _limpar_fallback():
    try:
        os.unlink(ARQ_FALLBACK)
    except OSError:
        pass


# ================= build132 (Frente 2): por que nao subiu ====
# No hardware real do dono (2026-12-06): o Gemma 4 gerou a
# 5,2 tok/s e depois o servidor morreu; a tela dizia so "o
# modelo nao subiu" - e ele ficou sem saber se era memoria,
# arquivo ou defeito. O motivo da falha de subida agora e
# CLASSIFICADO na hora (garantir_servidor grava
# motivo-ia.txt: codigo|detalhe) e traduzido em linguagem
# simples nos dois lugares onde a falha aparece: o fim da
# resposta de fallback (a tela do shell) e o aviso do app
# (que le o arquivo por si). Codigos: memoria (nao coube na
# RAM: o fit do llama.cpp abortou ou o aviso 'nao-cabe' da
# build131 ja dizia), arquivo (o .gguf sumiu ou nao e GGUF),
# desconhecido (a linha curta do erro gravado, sem despejar
# o log inteiro em ninguem).
ARQ_MOTIVO = os.path.join(IA_DIR, "motivo-ia.txt")


def _gravar_motivo(codigo, detalhe):
    try:
        os.makedirs(IA_DIR, exist_ok=True)
        limpo = (detalhe or "").replace("|", "/").replace("\n", " ")[:160]
        with open(ARQ_MOTIVO, "w", encoding="utf-8") as f:
            f.write("%s|%s\n" % (codigo, limpo))
    except OSError:
        pass


def _limpar_motivo():
    try:
        os.unlink(ARQ_MOTIVO)
    except OSError:
        pass


def _ler_motivo():
    try:
        with open(ARQ_MOTIVO, encoding="utf-8") as f:
            partes = f.read().strip().split("|", 1)
        if len(partes) == 2:
            return partes[0], partes[1]
    except OSError:
        pass
    return "", ""


def _fmt_tam(nbytes):
    # O formato da casa: GB com virgula e uma casa ("5,0 GB").
    return ("%.1f GB" % (nbytes / 1e9)).replace(".", ",")


def _nome_modelo_ativo():
    return ativo_nome() or "modelo.gguf"


def _classificar_carga():
    """Depois de uma subida que morreu: memoria ou a linha
    curta do erro. O 'nao cabe' da build131 (arquivo + KV de
    16k contra a RAM total) classifica mesmo sem a frase
    exata no log; a frase do fit, quando esta la, confirma -
    os dois sinais apontam para a mesma frase na tela."""
    detalhe = _nome_modelo_ativo()
    try:
        detalhe = "%s (%s)" % (detalhe, _fmt_tam(os.path.getsize(IA_MODELO)))
    except OSError:
        pass
    rabo = ""
    try:
        with open(IA_ERRO, encoding="utf-8", errors="replace") as f:
            rabo = f.read()
    except OSError:
        pass
    baixo = rabo.lower()
    sinais = ("failed to fit", "unable to fit", "out of memory",
              "cannot allocate", "failed to allocate", "bad_alloc")
    cabe, _t, _r = modelo_cabe(IA_MODELO)
    if any(s in baixo for s in sinais) or not cabe:
        return "memoria", detalhe
    linhas = [l.strip() for l in rabo.splitlines() if l.strip()]
    return "desconhecido", (linhas[-1][:110] if linhas
                             else "sem registro do erro")


def _linha_motivo():
    """A frase que fecha a resposta quando o modelo nao
    subiu: o porque, em linguagem simples. '' sem motivo
    gravado (o servidor estava no ar e caiu NO MEIO da
    geracao tem a sua propria mensagem, intocada)."""
    codigo, detalhe = _ler_motivo()
    if codigo == "memoria":
        return ("O modelo não subiu: não coube na memória desta "
                "máquina (%s). Feche outros programas e tente "
                "de novo." % detalhe)
    if codigo == "arquivo":
        return ("O modelo não subiu: o arquivo %s sumiu ou está "
                "corrompido. Baixe o modelo de novo ou escolha "
                "outro na tela Modelos." % detalhe)
    if codigo == "desconhecido" and detalhe:
        return "O modelo não subiu agora. Erro registrado: " + detalhe
    # build135 (F1): os motivos da NUVEM - a frase simples de
    # cada queda do provedor Gemini (o app traduz os mesmos
    # codigos no ler_motivo dele).
    if codigo == "nuvem-rede":
        return "A nuvem ficou inacessível (conexão/internet)."
    if codigo == "nuvem-chave":
        return "A chave da nuvem foi recusada pelo Google."
    if codigo == "nuvem-cota":
        return "A cota gratuita da nuvem acabou por hoje."
    if codigo == "nuvem-erro":
        return "A nuvem devolveu um erro."
    if codigo == "nuvem-sem-chave":
        return "A nuvem ainda não foi configurada (falta a chave)."
    return ""


def _resposta_fallback(trecho_texto):
    _marcar_fallback()
    return ROTULO_FALLBACK + "\n\n" + trecho_texto


def _norm_txt(t):
    return " ".join((t or "").lower().split())


def _eh_eco(resp, trechos):
    # build131 (Frente B): ECO não é geração. Se o texto que
    # "veio do modelo" é idêntico (ou quase: razão de
    # similaridade >= 0,90 no texto normalizado) a um trecho
    # RECUPERADO, o turno inteiro é tratado como fallback -
    # foi o que aconteceu nas três fatias do Tetris: o eco
    # passava por resposta e ainda levava "Fontes:".
    import difflib
    r = _norm_txt(resp)
    if len(r) < 40:
        return False
    for t in trechos:
        c = _norm_txt(t.get("texto"))
        if not c:
            continue
        if r == c or r in c:
            return True
        if difflib.SequenceMatcher(None, r, c).ratio() >= 0.90:
            return True
    return False


def chamar_modelo(mensagens, max_tokens=TETO_DOCUMENTO, timeout=TIMEOUT_DOCUMENTO):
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
    # build126 (Frente 6): a vigia do /slots roda enquanto a
    # geracao roda (medidor ao vivo); o usage final da
    # resposta (exato) fecha o turno no uso-atual.txt.
    import threading, time
    parar = threading.Event()
    prompt_est = _estimar_prompt(mensagens)
    vigia = threading.Thread(target=_vigiar_geracao,
                             args=(parar, prompt_est), daemon=True)
    vigia.start()
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
    finally:
        parar.set()
    uso = d.get("usage") or {}
    if uso:
        # build127 (Frente 5): a taxa EXATA do turno - dos
        # timings que o proprio servidor devolve na resposta
        # (predicted_per_second); sem timings, a media
        # honesta tokens/tempo de parede da chamada.
        taxa_fim = None
        tim = d.get("timings") or {}
        if tim.get("predicted_per_second"):
            try:
                taxa_fim = float(tim["predicted_per_second"])
            except (TypeError, ValueError):
                taxa_fim = None
        if taxa_fim is None:
            dt = time.time() - t0
            ct = int(uso.get("completion_tokens", 0) or 0)
            if dt > 0 and ct > 0:
                taxa_fim = ct / dt
        _escrever_uso(int(uso.get("prompt_tokens", prompt_est) or prompt_est),
                      int(uso.get("completion_tokens", 0) or 0),
                      _janela_vista[0], True, taxa_fim)
    return _sem_pensamento(d["choices"][0]["message"]["content"])


def _sem_pensamento(texto):
    # build125 (achado do aceite): mesmo com o
    # enable_thinking=False, o Qwen3 vazou o bloco <think>
    # numa resposta COM historico - o monologo interno (em
    # ingles!) apareceu no balao do dono, com a tag </think>
    # crua. A defesa que nao depende do template: a resposta
    # e o que vem DEPOIS do ultimo </think>; bloco aberto e
    # nao fechado (resposta cortada no meio do pensar) deixa
    # so o que havia antes dele. Sem tags, nao muda nada.
    texto = texto.strip()
    if "</think>" in texto:
        texto = texto.rsplit("</think>", 1)[1].strip()
    elif "<think>" in texto:
        texto = texto.split("<think>", 1)[0].strip()
    return texto


# ================= build135 (F1): o provedor de nuvem =========
# Decisao do dono (2026-12-06): a nuvem Gemini (camada
# gratuita) vira o motor PRIMARIO da IA do OS; o LLM local
# (llama.cpp) vira a RESERVA - sem internet, sem chave ou com
# a cota esgotada, o turno cai para o local com o aviso
# honesto de sempre (motivo-ia.txt + a linha simples no fim
# da resposta). A chave mora em dados/.config/ia-nuvem.conf
# (modo 600), NUNCA embutida em codigo/imagem/OTA, e nao
# aparece em nenhum log, print ou detalhe de motivo.
NUVEM_CONF = os.path.join(BASE_DADOS, ".config", "ia-nuvem.conf")
NUVEM_URL_PADRAO = "https://generativelanguage.googleapis.com/v1beta/models"
NUVEM_MODELO_PADRAO = "gemini-3.6-flash"
ARQ_PROVEDOR = os.path.join(IA_DIR, "provedor-atual.txt")
ARQ_ORIGEM = os.path.join(IA_DIR, "resposta-origem.txt")
ARQ_NUVEM_TESTE = os.path.join(IA_DIR, "nuvem-teste.txt")
# O teto de espera de UMA chamada a nuvem: a API responde em
# segundos; o timeout longo dos caminhos locais (ate 1500 s
# de geracao em CPU) nao se aplica a ela.
TIMEOUT_NUVEM = 60


class NuvemErro(Exception):
    """A falha da nuvem, ja CLASSIFICADA: codigo e um dos
    motivos nuvem-* do motivo-ia.txt; detalhe e curto e
    NUNCA contem a chave."""

    def __init__(self, codigo, detalhe=""):
        super().__init__(codigo)
        self.codigo = codigo
        self.detalhe = detalhe


def _ler_conf_nuvem():
    """Le a conf da nuvem (linhas CHAVE=valor). Arquivo
    ausente ou ilegivel = {} (nuvem nao configurada)."""
    conf = {}
    try:
        with open(NUVEM_CONF, encoding="utf-8", errors="replace") as f:
            for linha in f:
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                chave, valor = linha.split("=", 1)
                conf[chave.strip()] = valor.strip()
    except OSError:
        pass
    return conf


def _gravar_conf_nuvem(conf):
    """Grava a conf com modo 600 (a chave mora aqui). So as
    tres linhas conhecidas, na ordem fixa."""
    os.makedirs(os.path.dirname(NUVEM_CONF), exist_ok=True)
    linhas = []
    if conf.get("GEMINI_API_KEY"):
        linhas.append("GEMINI_API_KEY=" + conf["GEMINI_API_KEY"])
    if conf.get("GEMINI_MODELO"):
        linhas.append("GEMINI_MODELO=" + conf["GEMINI_MODELO"])
    if conf.get("GEMINI_URL"):
        linhas.append("GEMINI_URL=" + conf["GEMINI_URL"])
    fd = os.open(NUVEM_CONF, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, ("\n".join(linhas) + "\n").encode("utf-8"))
    finally:
        os.close(fd)
    try:
        os.chmod(NUVEM_CONF, 0o600)
    except OSError:
        pass


def _nuvem_configurada(conf=None):
    if conf is None:
        conf = _ler_conf_nuvem()
    return bool(conf.get("GEMINI_API_KEY"))


def _provedor_efetivo():
    """O provedor do turno: o arquivo provedor-atual.txt que
    o app grava ('nuvem'/'local'); sem ele (ou com lixo), a
    regra do contrato: nuvem se houver chave, senao local."""
    try:
        with open(ARQ_PROVEDOR, encoding="utf-8") as f:
            escolha = f.read().strip().lower()
        if escolha in ("nuvem", "local"):
            return escolha
    except OSError:
        pass
    return "nuvem" if _nuvem_configurada() else "local"


def _gravar_origem(origem):
    """A origem DESTE turno (nuvem|local|fallback) em
    resposta-origem.txt - o app le ao fim do turno para o
    selo da resposta."""
    try:
        os.makedirs(IA_DIR, exist_ok=True)
        tmp = ARQ_ORIGEM + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(origem + "\n")
        os.replace(tmp, ARQ_ORIGEM)
    except OSError:
        pass


def _detalhe_seguro(texto, chave=""):
    """Detalhe curto para o motivo: sem quebra de linha, sem
    o separador do arquivo - e com a chave REDIGIDA se ela
    aparecer por acidente em qualquer mensagem de erro."""
    s = " ".join((texto or "").split())[:120]
    if chave:
        s = s.replace(chave, "***")
    return s


def chamar_nuvem(mensagens, max_tokens, timeout=60):
    """Uma geracao no Gemini (generateContent). Devolve o
    texto limpo (sem bloco de pensamento) e grava o uso do
    turno (janela=0: a nuvem nao tem a janela local - o app
    mostra tokens + taxa, sem %). Falha vira NuvemErro com o
    codigo classificado; a chave nunca vaza."""
    import time
    conf = _ler_conf_nuvem()
    chave = conf.get("GEMINI_API_KEY") or ""
    if not chave:
        raise NuvemErro("nuvem-sem-chave", "falta a chave da nuvem")
    modelo = conf.get("GEMINI_MODELO") or NUVEM_MODELO_PADRAO
    base = (conf.get("GEMINI_URL") or NUVEM_URL_PADRAO).rstrip("/")
    url = "%s/%s:generateContent" % (base, modelo)
    sistema = "\n".join(m.get("content", "") for m in mensagens
                        if m.get("role") == "system")
    contents = []
    for m in mensagens:
        papel = m.get("role")
        if papel == "system":
            continue
        contents.append({
            "role": "model" if papel == "assistant" else "user",
            "parts": [{"text": m.get("content", "")}],
        })
    corpo = {"contents": contents,
             "generationConfig": {"temperature": 0.2,
                                  "maxOutputTokens": int(max_tokens)}}
    if sistema:
        corpo["systemInstruction"] = {"parts": [{"text": sistema}]}
    req = urllib.request.Request(
        url, data=json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "x-goog-api-key": chave})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            codigo = "nuvem-chave"
        elif e.code == 429:
            codigo = "nuvem-cota"
        elif e.code == 400:
            # Aceite build135: com uma chave falsa, o Google
            # responde 400 com API_KEY_INVALID no corpo - e
            # recusa da CHAVE, nao um erro generico (o teste de
            # conexao dizia so "devolveu um erro"). Le o corpo
            # e classifica pela causa nomeada; sem o marcador,
            # fica o generico de sempre.
            codigo = "nuvem-erro"
            try:
                corpo_erro = e.read().decode("utf-8", "replace")
            except Exception:
                corpo_erro = ""
            if "API_KEY_INVALID" in corpo_erro or \
                    "API key" in corpo_erro:
                codigo = "nuvem-chave"
        else:
            codigo = "nuvem-erro"
        raise NuvemErro(codigo, _detalhe_seguro("HTTP %d" % e.code, chave))
    except Exception as e:
        # URLError, timeout, rede fora: tudo e nuvem-rede.
        raise NuvemErro("nuvem-rede",
                        _detalhe_seguro("%s: %s" % (type(e).__name__, e),
                                        chave))
    texto = ""
    try:
        partes = d["candidates"][0]["content"]["parts"]
        texto = "".join(p.get("text", "") for p in partes
                        if isinstance(p, dict))
    except (KeyError, IndexError, TypeError):
        texto = ""
    if not texto.strip():
        raise NuvemErro("nuvem-erro", "a resposta da nuvem veio sem texto")
    uso = d.get("usageMetadata") or {}
    prompt_t = int(uso.get("promptTokenCount", 0) or 0)
    gerados_t = int(uso.get("candidatesTokenCount", 0) or 0)
    dt = time.time() - t0
    taxa = (gerados_t / dt) if (dt > 0 and gerados_t > 0) else None
    _escrever_uso(prompt_t, gerados_t, 0, True, taxa)
    return _sem_pensamento(texto)


def _gerar_local(mensagens, max_tokens, timeout):
    """A reserva local: acorda o llama-server UMA vez se ele
    estiver fora do ar e houver modelo instalado (a vigilia
    da reserva e desta camada, nao do app), e gera. As
    excecoes sao as do chamar_modelo de sempre - quem chama
    trata, como o perguntar sempre tratou."""
    if not servidor_no_ar() and os.path.isfile(IA_MODELO):
        garantir_servidor()
    return chamar_modelo(mensagens, max_tokens=max_tokens,
                         timeout=timeout)


def gerar_texto(mensagens, max_tokens=TETO_DOCUMENTO,
                timeout=TIMEOUT_DOCUMENTO):
    """A superficie unica de geracao (build135): devolve
    (texto, origem) com origem 'nuvem' ou 'local'. Provedor
    efetivo nuvem + chave -> tenta a nuvem; na falha, grava o
    motivo classificado e cai para o local. Nuvem pedida sem
    chave -> motivo nuvem-sem-chave e local. O motivo da
    queda e REGRAVADO depois de uma geracao local boa: o
    garantir_servidor limpa o motivo ao subir, e a frase do
    porque precisa sobreviver ao turno para fechar a
    resposta (ver _linha_motivo no perguntar)."""
    prov = _provedor_efetivo()
    motivo_queda = None
    if prov == "nuvem":
        if _nuvem_configurada():
            try:
                return chamar_nuvem(
                    mensagens, max_tokens,
                    timeout=min(timeout or TIMEOUT_NUVEM,
                                TIMEOUT_NUVEM)), "nuvem"
            except NuvemErro as e:
                _gravar_motivo(e.codigo, e.detalhe)
                motivo_queda = (e.codigo, e.detalhe)
        else:
            _gravar_motivo("nuvem-sem-chave", "falta a chave da nuvem")
            motivo_queda = ("nuvem-sem-chave", "falta a chave da nuvem")
    texto = _gerar_local(mensagens, max_tokens, timeout)
    if motivo_queda is not None:
        _gravar_motivo(motivo_queda[0], motivo_queda[1])
    return texto, "local"


# ================= build135 (F1): a fala (TTS de nuvem) ======
# A voz e a TTS publica do Google (o MESMO endpoint que o
# app Tarefas usa no navegador) - sem chave, e a unica rota
# de fala da rodada (TTS local esta fora, veto do dono).
# Texto longo e fatiado por fronteira de frase (~180
# caracteres, o teto pratico do endpoint) e os MP3 sao
# concatenados. Qualquer falha devolve None - NUNCA excecao
# para quem chamou.
TTS_URL = "https://translate.google.com/translate_tts"


def _fatiar_fala(texto, teto=180):
    frases = re.split(r"(?<=[.!?…])\s+", texto)
    fatias, atual = [], ""
    for frase in frases:
        frase = frase.strip()
        if not frase:
            continue
        while len(frase) > teto:
            corte = frase.rfind(" ", 0, teto)
            if corte < 40:
                corte = teto
            pedaco, frase = frase[:corte].strip(), frase[corte:].strip()
            if atual:
                fatias.append(atual)
                atual = ""
            if pedaco:
                fatias.append(pedaco)
        if not frase:
            continue
        if atual and len(atual) + 1 + len(frase) > teto:
            fatias.append(atual)
            atual = frase
        else:
            atual = (atual + " " + frase) if atual else frase
    if atual:
        fatias.append(atual)
    return fatias


def sintetizar_fala(texto):
    """texto -> bytes MP3 (pt-BR) ou None se a nuvem de voz
    nao respondeu. Nunca levanta excecao."""
    import urllib.parse
    limpo = " ".join((texto or "").split())
    if not limpo:
        return None
    partes = []
    try:
        for fatia in _fatiar_fala(limpo):
            url = (TTS_URL + "?ie=UTF-8&tl=pt-BR&client=tw-ob&q="
                   + urllib.parse.quote(fatia))
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                dados = r.read()
            if not dados:
                return None
            partes.append(dados)
    except Exception:
        return None
    return b"".join(partes) if partes else None


# ================= build135 (F1): a CLI 'nuvem' ================

def _nuvem_estado():
    conf = _ler_conf_nuvem()
    if conf.get("GEMINI_API_KEY"):
        print("configurada "
              + (conf.get("GEMINI_MODELO") or NUVEM_MODELO_PADRAO))
    else:
        print("nao-configurada")
    return 0


def _nuvem_configurar(arq):
    """Le a chave da PRIMEIRA linha do arquivo, grava a conf
    (600, preservando modelo/url ja salvos) e APAGA o
    arquivo-fonte - a chave nao fica solta em dois lugares.
    build135 (coordenador, dependencia da F2): a SEGUNDA
    linha, quando presente no formato GEMINI_MODELO=<nome>,
    troca o modelo junto - e o canal que faltava para a tela
    da nuvem salvar chave e modelo numa passada so. Nome de
    modelo aceito: letras/digitos/ponto/traco/sublinhado
    (ele entra no caminho da URL do generateContent)."""
    if arq.startswith("@"):
        arq = arq[1:]
    try:
        with open(arq, encoding="utf-8", errors="replace") as f:
            linhas = f.read().splitlines()
    except OSError:
        print("erro")
        return 1
    chave = linhas[0].strip() if linhas else ""
    if not chave:
        print("erro")
        return 1
    conf = _ler_conf_nuvem()
    conf["GEMINI_API_KEY"] = chave
    for extra in linhas[1:]:
        extra = extra.strip()
        if extra.startswith("GEMINI_MODELO="):
            nome = extra.split("=", 1)[1].strip()
            if nome and all(c.isalnum() or c in "._-" for c in nome):
                conf["GEMINI_MODELO"] = nome
    try:
        _gravar_conf_nuvem(conf)
    except OSError:
        print("erro")
        return 1
    try:
        os.unlink(arq)
    except OSError:
        pass
    print("ok")
    return 0


def _nuvem_testar():
    """A chamada minima ('Diga apenas: ok'): grava e imprime
    'ok' ou 'erro <codigo>' em nuvem-teste.txt - e o arquivo
    que o [Testar conexao] do app le."""
    try:
        chamar_nuvem([{"role": "user", "content": "Diga apenas: ok"}],
                     16, timeout=20)
        resultado = "ok"
    except NuvemErro as e:
        resultado = "erro " + e.codigo
    try:
        os.makedirs(IA_DIR, exist_ok=True)
        with open(ARQ_NUVEM_TESTE, "w", encoding="utf-8") as f:
            f.write(resultado + "\n")
    except OSError:
        pass
    print(resultado)
    return 0


def _nuvem_apagar():
    conf = _ler_conf_nuvem()
    conf.pop("GEMINI_API_KEY", None)
    try:
        _gravar_conf_nuvem(conf)
    except OSError:
        print("erro")
        return 1
    print("ok")
    return 0


NAO_ACHEI = "Não achei isso nos seus documentos."

# ================= build125 (Frente 3): memoria da conversa ====
# A foto do dono: ele perguntou "como calcular a hipotenusa",
# a IA explicou Pitagoras e ofereceu "Quer que eu calcule
# para voce?"; ele respondeu "sim" e ela respondeu "Oi! Como
# posso te ajudar hoje?" - tinha ESQUECIDO tudo. Causa: cada
# pergunta ia sozinha ao modelo, e a camada de conversa fiada
# ainda capturava a continuacao curta ("sim" nao esta na
# tabela, mas "oi" estaria; a saudacao veio do modelo sem
# contexto). Agora a conversa tem memoria de sessao:
#   - o app de conversa grava as trocas anteriores em
#     historico-conversa.json (IA_DIR) ANTES de cada pergunta;
#     esta camada le o arquivo UMA vez e o APAGA (consumo
#     unico: quem nao reescreve - o shell, um teste - nao
#     herda memoria fantasma de uma sessao morta);
#   - com historico, as respostas prontas (saudacao/fiada)
#     NAO disparam: "sim", "quero", "e depois?" sao
#     CONTINUACOES, e quem responde e o modelo COM o
#     historico. Pronta so com a conversa vazia;
#   - o historico entra como mensagens alternadas
#     (usuario/IA) ANTES da pergunta atual; o RAG continua
#     por-pergunta (os trechos NAO sao reinjetados: o que
#     viaja no historico e a RESPOSTA anterior, como foi
#     mostrada);
#   - orcamento: as trocas mais recentes ate ~24.000
#     caracteres (~6-7 mil tokens estimados, dentro da
#     metade da janela de 16384 - a outra metade fica para
#     o RAG, a pergunta e a resposta). Mensagem gigante e
#     aparada na cauda (o fim e o que a continuacao usa).
ARQ_HISTORICO = os.path.join(IA_DIR, "historico-conversa.json")
ORCAMENTO_HIST_CHARS = 24000
ORCAMENTO_HIST_MSG = 8000

def carregar_historico():
    """Le (e consome) o historico gravado pelo app de
    conversa. Devolve [{"role": "user"/"assistant",
    "content": texto}] do mais antigo ao mais novo."""
    try:
        with open(ARQ_HISTORICO, encoding="utf-8") as f:
            bruto = json.load(f)
        os.unlink(ARQ_HISTORICO)
    except (OSError, ValueError):
        return []
    msgs = []
    if isinstance(bruto, list):
        for m in bruto:
            if not isinstance(m, dict):
                continue
            texto = m.get("texto")
            if not isinstance(texto, str) or not texto.strip():
                continue
            if m.get("autor") == "voce":
                msgs.append({"role": "user", "content": texto})
            elif m.get("autor") == "ia":
                msgs.append({"role": "assistant", "content": texto})
    return msgs

def _aparar_historico(msgs):
    """Corta o historico pelo orcamento, mantendo as trocas
    mais recentes INTEIRAS e comecando sempre numa fala do
    usuario (nunca no meio de uma troca)."""
    out = []
    total = 0
    for m in reversed(msgs):
        c = m["content"]
        if len(c) > ORCAMENTO_HIST_MSG:
            c = c[-ORCAMENTO_HIST_MSG:]
        if out and total + len(c) > ORCAMENTO_HIST_CHARS:
            break
        out.append({"role": m["role"], "content": c})
        total += len(c)
    out.reverse()
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out

def perguntar(pergunta, k=3, usar_modelo=True, indice=INDICE, historico=None):
    # build123 (a rodada da "resposta facil", foto do dono):
    # 1) conversa fiada responde aqui mesmo, sem RAG/modelo -
    #    build125: SO com a conversa vazia (ver a Frente 3
    #    acima); com historico, fiada e continuacao vao ao
    #    modelo com a memoria da sessao;
    # 2) documento so entra com trecho RELEVANTE (nota +
    #    cobertura) - abaixo do corte, nada de despejar o
    #    trecho "menos pior" como se fosse resposta;
    # 3) com o modelo no ar e sem documento relevante, ele
    #    responde a pergunta geral por si (e uma conversa,
    #    nao uma prova); com documento, responde do contexto
    #    e as fontes sao citadas;
    # 4) NENHUM erro tecnico aparece para o usuario: se o
    #    modelo falhar no meio, cai para o trecho relevante
    #    (quando ha) ou para o NAO_ACHEI - e desde a build131
    #    (Frente B) o trecho cai ROTULADO como trecho, nunca
    #    disfarçado de geração (ver _resposta_fallback).
    # build135 (F1): a geracao em si e do gerar_texto (nuvem
    # primaria, local reserva); esta funcao continua dona da
    # honestidade por cima dela (eco, nao-sei, fallback) e
    # grava a origem de cada turno em resposta-origem.txt.
    # build125 (Frente 3): com conversa em andamento, NADA de
    # resposta pronta - "sim" depois de "Quer que eu calcule?"
    # e continuacao, nao saudacao. As prontas so existem com o
    # historico vazio (a primeira fala da sessao).
    hist = _aparar_historico(historico or [])
    if not hist:
        fiada = conversa_fiada(pergunta)
        if fiada is not None:
            # build135 (F1): a resposta pronta e desta camada
            # mesmo, sem provedor nenhum - a origem do turno
            # se grava como 'local'.
            _gravar_origem("local")
            return fiada, []
    # build130 (Frente 2): o pacote do analista - primarios
    # pelo portao de sempre + secundarios por link, no mesmo
    # orcamento. O arquivo de fontes recomeca vazio a cada
    # pergunta: o Guardar do app nunca herda fonte velha.
    # build131 (Frente B): a marca de fallback tambem recomeca
    # limpa - ela so existe se ESTE turno cair no trecho.
    _gravar_fontes([])
    _limpar_fallback()
    pacote = recuperar_contexto(pergunta, k=k, indice=indice)
    relevantes = [tr for tr, _sec in pacote]
    secundarios = {id(tr) for tr, sec in pacote if sec}
    fontes = []
    for t in relevantes:
        rot = _rotulo_fonte(t)
        if rot not in fontes:
            fontes.append(rot)
    if not usar_modelo:
        # build131 (Frente B): sem modelo NESTE turno (o --sem-
        # modelo do shell) - o trecho sai ROTULADO, nunca no
        # formato de resposta gerada, e sem fontes.
        # build135 (F1): sem geracao, a origem do turno e
        # 'fallback' nos dois desfechos.
        _gravar_origem("fallback")
        if relevantes:
            return _resposta_fallback(relevantes[0]["texto"]), []
        return NAO_ACHEI, []
    # build135 (F1): a geracao passa pela superficie unica
    # gerar_texto - nuvem primaria, local reserva, e o motivo
    # da queda gravado por ela. O que NAO muda: o portao de
    # relevancia, o eco, o "nao sei" sem fontes e o fallback
    # ROTULADO - a honestidade das builds 128/131 fica por
    # cima da geracao, venha ela de onde vier. E cada saida
    # grava a origem do turno (resposta-origem.txt).
    prov = _provedor_efetivo()
    no_ar_antes = servidor_no_ar()
    if relevantes:
        # build123: o contexto ia CURTO de proposito - na
        # janela de 4096 e com o prefill lento do Haswell,
        # ~450 tokens de prompt ja levavam ~60 s.
        # build125 (Frente 2): a janela subiu para 16384 e
        # o orcamento do RAG subiu junto, MEDIDO no guest
        # (ver NOTAS-125): top-3 trechos de ate 2.400
        # caracteres (~2.100 tokens de contexto). O custo
        # continua sendo o prefill - por isso o teto nao
        # acompanha a janela inteira: contexto maior =
        # espera maior, e a resposta de documento precisa
        # continuar curta pela INSTRUCAO, nao pelo corte.
        # As fontes citadas sao as dos trechos
        # EFETIVAMENTE enviados ao modelo.
        enviados = relevantes[:3]
        # build130: o cabecalho do trecho diz a origem -
        # nota do vault pelo titulo, e o trecho que veio
        # por LINK marcado como tal (o modelo sabe que
        # ele e contexto vizinho, nao o assunto direto).
        def _cab(t):
            nome = t.get("titulo") if t.get("nota") else t["fonte"]
            if id(t) in secundarios:
                return "[%s - %s (nota ligada por link)]" % (nome, t["secao"])
            return "[%s - %s]" % (nome, t["secao"])
        contexto = "\n\n".join("%s\n%s" % (_cab(t), t["texto"][:2400]) for t in enviados)
        fontes_env = []
        for t in enviados:
            rot = _rotulo_fonte(t)
            if rot not in fontes_env:
                fontes_env.append(rot)
        prompt = ("Responda em português, de forma curta e direta, usando SOMENTE o contexto abaixo. "
                  "Se o contexto não responder, diga que não sabe.\n\nCONTEXTO:\n" + contexto +
                  "\n\nPERGUNTA: " + pergunta)
        try:
            # build125 (Frente 3): o historico entra ANTES
            # da pergunta atual - a sintese pode depender
            # do que ja foi dito ("e no servidor?").
            resp, origem = gerar_texto(
                [{"role": "system", "content": SISTEMA_IA}] + hist +
                [{"role": "user", "content": prompt}],
                max_tokens=TETO_DOCUMENTO, timeout=TIMEOUT_DOCUMENTO)
        except Exception:
            # build126 (Frente 10c) + build131 (Frente B) +
            # build132 (Frente 2): a geracao falhou nos dois
            # provedores - o trecho que assume o turno sai
            # ROTULADO e sem fontes; a queda fica marcada
            # para o app; e, quando a geracao nem comecou (o
            # servidor local nao subiu), o PORQUE fecha a
            # resposta, como no caminho de baixo de antes.
            if no_ar_antes or os.path.isfile(IA_MODELO):
                _marcar_queda()
            _gravar_origem("fallback")
            resp = _resposta_fallback(relevantes[0]["texto"])
            if not no_ar_antes:
                motivo = _linha_motivo()
                if motivo:
                    resp += "\n\n" + motivo
            return resp, []
        # build128 (Frente 4): respondeu "nao sei" = o
        # contexto nao foi usado; a lista de fontes volta
        # VAZIA e o app nao imprime a linha "Fontes:" (o
        # caminho bom, fundamentado, continua citando).
        if _resposta_e_nao_sei(resp):
            _gravar_origem(origem)
            return resp, []
        # build131 (Frente B): o modelo "respondeu"
        # devolvendo o proprio trecho do contexto? E ECO,
        # nao geracao - o turno cai no fallback declarado,
        # sem fontes.
        if _eh_eco(resp, enviados):
            _gravar_origem("fallback")
            return _resposta_fallback(enviados[0]["texto"]), []
        _gravar_fontes(enviados)
        # build135 (F1): caiu da nuvem para o local e o local
        # respondeu - a frase simples do motivo fecha a
        # resposta (o padrao da build132, via _linha_motivo).
        if origem == "local" and prov == "nuvem":
            motivo = _linha_motivo()
            if motivo:
                resp += "\n\n" + motivo
        _gravar_origem(origem)
        return resp, fontes_env
    try:
        # build125 (Frentes 2+3): conversa livre COM a
        # memoria da sessao e o teto de resposta longa -
        # e aqui que o "sim" da hipotenusa continua o
        # assunto em vez de recomecar do zero.
        resp, origem = gerar_texto(
            [{"role": "system", "content": SISTEMA_IA}] + hist +
            [{"role": "user", "content": pergunta}],
            max_tokens=TETO_LIVRE, timeout=TIMEOUT_LIVRE)
    except Exception:
        # build126 (Frente 10c): o servidor local estava no
        # ar e sumiu NO MEIO da geracao - a resposta honesta
        # e a da interrupcao, com a marca da queda para o
        # app oferecer o Tentar de novo. Se a geracao nem
        # comecou (a nuvem falhou e a reserva nao subiu, ou
        # nao ha provedor disponivel), vale o desfecho da
        # build132: NAO_ACHEI com o porque em linguagem
        # simples, quando ha um motivo gravado.
        _gravar_origem("fallback")
        if no_ar_antes:
            _marcar_queda()
            return ("A resposta foi interrompida: o serviço de IA parou no meio da geração. "
                    "Toque em Tentar de novo para reabrir o modelo e perguntar outra vez."), []
        if os.path.isfile(IA_MODELO):
            _marcar_queda()
        motivo = _linha_motivo()
        if motivo:
            return NAO_ACHEI + "\n\n" + motivo, []
        return NAO_ACHEI, []
    if origem == "local" and prov == "nuvem":
        motivo = _linha_motivo()
        if motivo:
            resp += "\n\n" + motivo
    _gravar_origem(origem)
    return resp, []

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

def resumir_conversa(msgs):
    """build126 (Frente 7): a COMPACTACAO da conversa. O app
    chama quando o historico se aproxima da janela: as trocas
    antigas viram UM resumo de pontos essenciais (fatos,
    numeros, escolhas, assunto atual, pedidos pendentes),
    feito pelo proprio modelo, e o app troca as mensagens
    antigas por ele - com aviso visivel na tela, nunca em
    silencio. Devolve "" se nao deu (servidor fora, erro) -
    ai o app avisa e mantem a parte recente."""
    if not msgs or not servidor_no_ar():
        return ""
    linhas = []
    for m in msgs:
        quem = "Usuario" if m.get("role") == "user" else "IA"
        linhas.append(quem + ": " + m.get("content", ""))
    transcricao = "\n".join(linhas)
    if len(transcricao) > 30000:
        transcricao = transcricao[-30000:]
    prompt = ("Resuma a conversa abaixo em portugues, em topicos curtos, preservando TODOS os "
              "fatos concretos (nomes, numeros, valores, escolhas e decisoes do usuario), o "
              "assunto atual e qualquer pedido ainda pendente. Nao invente nada que nao "
              "esteja na conversa.\n\nCONVERSA:\n" + transcricao)
    try:
        return chamar_modelo([{"role": "system", "content": SISTEMA_IA},
                              {"role": "user", "content": prompt}],
                             max_tokens=800, timeout=TIMEOUT_DOCUMENTO)
    except Exception:
        _marcar_queda()
        return ""


# ================= build130 (Frente 3): o modo agente ==============
# A IA passa a TRABALHAR sobre a biblioteca - mas so com a
# confirmacao do dono no app (o app mostra a proposta, ele
# toca em Guardar/Aplicar, ai sim estas funcoes gravam).
# Nada aqui chama o modelo sem precisar: o mapa e o guardar
# sao so arquivo; o resumir-nota e o unico que gera texto.

def mapa_biblioteca(indice=INDICE):
    """As linhas do mapa para o app: BIBLIOTECA|<n>|<pasta>
    e NOTA|<id>|<titulo>|<tags por virgula>|<alvos por ;>.
    SEM modelo: e o leitor existindo sozinho (aceite 5).
    build132 (Frente 1): a NOTA ganha o sexto campo - 'ia'
    quando a nota carrega a marca de origem (o selo da
    Biblioteca); apps antigos ignoram o campo extra.
    build135 (F1): com o provedor conhecido no indice, o
    sexto campo vira 'ia-nuvem'/'ia-local'; marcada sem
    provedor conhecido (nota antiga) continua 'ia'."""
    garantir_vault()
    idx = carregar_indice(indice)
    notas = idx.get("notas") or {}
    linhas = ["BIBLIOTECA|%d|%s" % (len(notas), VAULT_DIR)]
    for nid in sorted(notas, key=lambda x: (notas[x].get("titulo") or x).lower()):
        n = notas[nid]
        selo = ""
        if n.get("origem_ia"):
            selo = ("ia-" + n["provedor"]
                    if n.get("provedor") in ("nuvem", "local") else "ia")
        linhas.append("NOTA|%s|%s|%s|%s|%s" % (
            nid, n.get("titulo") or nid, ",".join(n.get("tags") or []),
            ";".join(n.get("alvos") or []), selo))
    return linhas

def _por_marca(texto):
    """O texto COM a marca de origem (idempotente). Nota
    comum: frontmatter YAML no topo (criado ou aproveitado).
    Nota intocavel (<!-- nao-editar --> na primeira linha):
    a linha solta entra LOGO DEPOIS do comentario - mexer no
    comeco dela quebraria a deteccao do nao-editar do
    aplicar_resumo, e o _origem_ia aceita as duas formas."""
    if _origem_ia(texto):
        return texto
    linhas = texto.splitlines()
    fim = "\n" if texto.endswith("\n") else ""
    if linhas and linhas[0].strip() == "---":
        for i in range(1, min(len(linhas), 40)):
            if linhas[i].strip() == "---":
                linhas.insert(i, MARCA_ORIGEM)
                return "\n".join(linhas) + fim
        return texto  # frontmatter sem fecho: nao mexe
    if linhas and linhas[0].lstrip().startswith("<!-- nao-editar -->"):
        linhas.insert(1, MARCA_ORIGEM)
        return "\n".join(linhas) + fim
    return "---\n" + MARCA_ORIGEM + "\n---\n\n" + texto

def _tirar_marca(texto):
    """O texto SEM a marca (idempotente). Se a marca era a
    unica propriedade do frontmatter, o bloco inteiro sai
    junto - a nota volta a ser a nota comum de antes."""
    linhas = texto.splitlines()
    fim = "\n" if texto.endswith("\n") else ""
    if linhas and linhas[0].strip() == "---":
        fecho = None
        for i in range(1, min(len(linhas), 40)):
            if linhas[i].strip() == "---":
                fecho = i
                break
        if fecho is not None and any(l.strip() == MARCA_ORIGEM
                                     for l in linhas[1:fecho]):
            dentro = [l for l in linhas[1:fecho]
                      if l.strip() != MARCA_ORIGEM]
            if not any(l.strip() for l in dentro):
                resto = linhas[fecho + 1:]
                while resto and not resto[0].strip():
                    resto.pop(0)
                return "\n".join(resto) + fim
            return "\n".join([linhas[0]] + dentro
                             + linhas[fecho:]) + fim
    for i, l in enumerate(linhas[:5]):
        if l.strip() == MARCA_ORIGEM:
            del linhas[i]
            return "\n".join(linhas) + fim
    return texto

def definir_origem(nid, marcada, indice=INDICE):
    """Marca/desmarca a nota no ARQUIVO dela (o toque do
    dono na Biblioteca, via comandos marcar/desmarcar-nota).
    True se a nota existe; o indice se reconstrói sozinho na
    proxima leitura, porque a impressao do arquivo muda."""
    idx = carregar_indice(indice)
    n = (idx.get("notas") or {}).get(nid)
    if not n:
        return False
    caminho = os.path.join(VAULT_DIR, n["arquivo"])
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            texto = f.read()
    except OSError:
        return False
    novo = _por_marca(texto) if marcada else _tirar_marca(texto)
    if novo != texto:
        try:
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(novo)
        except OSError:
            return False
    return True

def _nome_arquivo_nota(titulo):
    base = re.sub(r'[\\/:*?"<>|#]', "", titulo or "")
    base = " ".join(base.split()).strip()
    if not base:
        base = "Nota sem titulo"
    return base[:80]

def guardar_nota(dados):
    """Grava a nota nova no vault. Nunca sobrescreve: nome
    ocupado ganha sufixo ' 2', ' 3'... A linha 'Fontes:' do
    fim do texto (impressa pelo perguntar, nao e conteudo)
    sai fora. Os links sugeridos viram a linha 'Relacionado:'
    com os rotulos canonicos do indice."""
    garantir_vault()
    titulo = (dados.get("titulo") or "").strip() or "Nota sem titulo"
    linhas = (dados.get("texto") or "").strip().splitlines()
    while linhas and (not linhas[-1].strip()
                      or linhas[-1].startswith("Fontes:")):
        linhas.pop()
    texto = "\n".join(linhas).strip()
    idx = carregar_indice()
    notas = idx.get("notas") or {}
    alvos = []
    for l in dados.get("links") or []:
        cand = None
        if l in notas:
            cand = l
        else:
            for nid, n in notas.items():
                if (n.get("titulo") or "") == l or n.get("rotulo") == l:
                    cand = nid
                    break
        if cand is not None and cand not in alvos:
            alvos.append(cand)
    base = _nome_arquivo_nota(titulo)
    nome = base + ".md"
    i = 2
    while os.path.exists(os.path.join(VAULT_DIR, nome)):
        nome = "%s %d.md" % (base, i)
        i += 1
    # build132 (Frente 1): a nota NASCE marcada - ela e uma
    # resposta da IA guardada, nao um documento do dono. O
    # frontmatter vai no topo, antes do titulo (o
    # _titulo_nota continua achando o '# ' nas primeiras
    # linhas; o Obsidian le como propriedades da nota).
    # build135 (F1): com o provedor do turno em dados
    # ('provedor': nuvem/local), a linha 'provedor: <x>'
    # entra no frontmatter LOGO APOS a marca - e o que o
    # indice le para o selo ia-nuvem/ia-local da Biblioteca.
    provedor = dados.get("provedor")
    if provedor not in ("nuvem", "local"):
        provedor = None
    conteudo = ("---\n" + MARCA_ORIGEM + "\n"
                + (("provedor: " + provedor + "\n") if provedor else "")
                + "---\n\n# " + titulo + "\n\n" + texto + "\n")
    if alvos:
        conteudo += "\nRelacionado: " + ", ".join(
            "[[%s]]" % (notas[a].get("rotulo") or a) for a in alvos) + "\n"
    caminho = os.path.join(VAULT_DIR, nome)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(conteudo)
    return caminho

def resumir_nota(nid, indice=INDICE):
    """O resumo da nota, gerado pelo modelo a partir do
    texto INTEIRO dela. '' se nao deu (nota sumiu, servidor
    fora) - o app avisa e nao aplica nada."""
    idx = carregar_indice(indice)
    n = (idx.get("notas") or {}).get(nid)
    if not n:
        return ""
    try:
        with open(os.path.join(VAULT_DIR, n["arquivo"]),
                  encoding="utf-8", errors="replace") as f:
            texto = f.read()
    except OSError:
        return ""
    if not servidor_no_ar():
        return ""
    prompt = ("Resuma a nota abaixo em português, em tópicos curtos "
              "(no máximo 6), preservando TODOS os fatos concretos "
              "(nomes, números, valores, decisões). Não invente nada "
              "que não esteja na nota.\n\nNOTA (" + (n.get("titulo") or nid) +
              "):\n" + texto[:8000])
    try:
        return chamar_modelo([{"role": "system", "content": SISTEMA_IA},
                              {"role": "user", "content": prompt}],
                             max_tokens=800, timeout=TIMEOUT_DOCUMENTO)
    except Exception:
        _marcar_queda()
        return ""

def aplicar_resumo(nid, resumo, indice=INDICE):
    """Grava o resumo CONFIRMADO pelo dono. Nota comum: a
    secao '## Resumo' entra no fim - ou SUBSTITUI a que ja
    existe (resumir duas vezes nao empilha). Nota que comeca
    com <!-- nao-editar --> e INTOCAVEL: o resumo vira a
    nota-filha 'Resumo de X.md', com o link de volta.
    Devolve ('aplicado'|'filha', caminho)."""
    idx = carregar_indice(indice)
    notas = idx.get("notas") or {}
    n = notas.get(nid)
    if not n:
        return "", ""
    caminho = os.path.join(VAULT_DIR, n["arquivo"])
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            texto = f.read()
    except OSError:
        return "", ""
    resumo = (resumo or "").strip()
    if not resumo:
        return "", ""
    if texto.lstrip()[:200].startswith("<!-- nao-editar -->"):
        pasta = os.path.dirname(caminho)
        base = "Resumo de " + os.path.splitext(os.path.basename(caminho))[0]
        nome = base + ".md"
        i = 2
        while os.path.exists(os.path.join(pasta, nome)):
            nome = "%s %d.md" % (base, i)
            i += 1
        filha = os.path.join(pasta, nome)
        with open(filha, "w", encoding="utf-8") as f:
            # build132 (Frente 1): a filha tambem e texto da
            # IA - nasce marcada, como a do Guardar. (O resumo
            # aplicado DENTRO da nota comum nao marca a nota:
            # ela continua sendo do dono, com uma secao a mais.)
            f.write("---\n" + MARCA_ORIGEM + "\n---\n\n"
                    "# Resumo de %s\n\n%s\n\nFonte: [[%s]]\n"
                    % (n.get("titulo") or nid, resumo,
                       n.get("rotulo") or nid))
        return "filha", filha
    linhas = texto.splitlines()
    ini = None
    for i, l in enumerate(linhas):
        if re.match(r"^##\s+Resumo\s*$", l):
            ini = i
            break
    secao = ["## Resumo", "", resumo]
    if ini is not None:
        fim = len(linhas)
        for j in range(ini + 1, len(linhas)):
            if re.match(r"^##\s", linhas[j]):
                fim = j
                break
        linhas = linhas[:ini] + secao + ([""] + linhas[fim:] if fim < len(linhas) else [])
        novo = "\n".join(linhas).rstrip() + "\n"
    else:
        novo = texto.rstrip() + "\n\n" + "\n".join(secao) + "\n"
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(novo)
    return "aplicado", caminho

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


# ================= build131 (Frente B): o modelo cabe? =========
# O achado do Tetris, outro lado: o Qwen3-8B (5,0 GB) foi ATIVADO
# num guest de 4096 MB e o llama-server morreu no carregamento
# ("unable to fit model into system memory") - ninguem avisou
# ANTES. Agora o gerenciador estima: tamanho do arquivo + o KV
# do contexto de 16k na configuracao do servidor (q8_0), lido
# dos metadados do proprio GGUF (camadas x cabecas-KV x dimensao
# K+V), contra a RAM total da maquina (/proc/meminfo). Passou da
# RAM -> o app mostra o aviso ANTES de baixar/ativar. Avisar,
# nunca bloquear: com o contexto menor ou folga de swap, a
# decisao continua sendo do dono.
CTX_SERVIDOR = 16384


def _ram_total_bytes():
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for linha in f:
                if linha.startswith("MemTotal:"):
                    return int(linha.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def _gguf_meta(caminho):
    """Le SO o cabecalho de metadados do GGUF (chave/valor do
    inicio do arquivo; os tensores nem sao tocados). Qualquer
    problema -> {} e quem chamou usa a estimativa reserva."""
    import struct
    meta = {}
    try:
        with open(caminho, "rb") as f:
            cab = f.read(24)
            if len(cab) < 24 or cab[:4] != b"GGUF":
                return {}
            _ver, _ntens, nkv = struct.unpack("<IQQ", cab[4:24])

            def _ler_str():
                (n,) = struct.unpack("<Q", f.read(8))
                return f.read(n).decode("utf-8", "replace")

            def _ler_valor(tipo):
                if tipo == 0:
                    return struct.unpack("<B", f.read(1))[0]
                if tipo == 1:
                    return struct.unpack("<b", f.read(1))[0]
                if tipo == 2:
                    return struct.unpack("<H", f.read(2))[0]
                if tipo == 3:
                    return struct.unpack("<h", f.read(2))[0]
                if tipo == 4:
                    return struct.unpack("<I", f.read(4))[0]
                if tipo == 5:
                    return struct.unpack("<i", f.read(4))[0]
                if tipo == 6:
                    return struct.unpack("<f", f.read(4))[0]
                if tipo == 7:
                    return f.read(1) != b"\x00"
                if tipo == 8:
                    return _ler_str()
                if tipo == 9:
                    (et,) = struct.unpack("<I", f.read(4))
                    (n,) = struct.unpack("<Q", f.read(8))
                    return [_ler_valor(et) for _ in range(n)]
                if tipo == 10:
                    return struct.unpack("<Q", f.read(8))[0]
                if tipo == 11:
                    return struct.unpack("<q", f.read(8))[0]
                if tipo == 12:
                    return struct.unpack("<d", f.read(8))[0]
                raise ValueError("tipo gguf desconhecido")

            for _ in range(nkv):
                chave = _ler_str()
                (tipo,) = struct.unpack("<I", f.read(4))
                meta[chave] = _ler_valor(tipo)
    except (OSError, ValueError, struct.error):
        return {}
    return meta


def _kv_estimado_bytes(caminho, tamanho):
    """KV de 16k com q8_0: camadas x cabecas-KV x (dim K + dim V)
    x 16384 tokens x 34/32 bytes (q8_0 guarda 32 valores + a
    escala por bloco). Sem metadados legiveis, a reserva
    conservadora e 25% do tamanho do arquivo."""
    try:
        meta = _gguf_meta(caminho)
        arq = meta.get("general.architecture", "")
        camadas = meta.get(arq + ".block_count")
        kv_heads = meta.get(arq + ".attention.head_count_kv")
        dim_k = meta.get(arq + ".attention.key_length")
        dim_v = meta.get(arq + ".attention.value_length", dim_k)
        if camadas and kv_heads and dim_k:
            por_token = int(camadas) * int(kv_heads) * (int(dim_k) + int(dim_v))
            return int(por_token * CTX_SERVIDOR * 34 / 32)
    except (TypeError, ValueError):
        pass
    return int(tamanho * 0.25)


def modelo_cabe(caminho):
    """(cabe, total_estimado, ram_total): arquivo + KV de 16k
    contra a RAM da maquina. RAM ilegivel -> cabe (sem base
    para avisar, nao se inventa alarme)."""
    try:
        tamanho = os.path.getsize(caminho)
    except OSError:
        return True, 0, 0
    ram = _ram_total_bytes()
    if ram <= 0:
        return True, 0, 0
    total = tamanho + _kv_estimado_bytes(caminho, tamanho)
    return total <= ram, total, ram


def listar_modelos():
    """Linhas para o app: 'ATIVO|<nome>' e, por modelo,
    'MODELO|<arquivo>|<bytes>|<rotulo>|<url>|<cabe>' - o sexto
    campo (build131) diz 'cabe' ou 'nao-cabe' na RAM desta
    maquina (modelo + KV de 16k); apps antigos ignoram o
    campo extra."""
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
        cabe, _tot, _ram = modelo_cabe(caminho)
        saida.append("MODELO|%s|%d|%s|%s|%s"
                     % (nome, tam, rotulo, url,
                        "cabe" if cabe else "nao-cabe"))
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
    # build131 (Frente B): ativar um modelo que nao cabe sai
    # com o aviso na linha (o app ja o mostrou na tela de
    # Modelos, a partir do campo 'cabe' da listagem; aqui e a
    # vez de quem usa o shell). Avisar, nunca bloquear.
    cabe, _tot, _ram = modelo_cabe(caminho)
    if not cabe:
        print("AVISO: este modelo pode nao caber na memoria desta maquina")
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
    if cmd == "nuvem":
        # build135 (F1): a gestao do provedor de nuvem -
        # estado/configurar/testar/apagar. A chave entra por
        # ARQUIVO (o padrao da casa: nada sensivel por linha
        # de comando) e o arquivo-fonte e apagado ao gravar.
        sub = args[1] if len(args) > 1 else ""
        if sub == "estado":
            return _nuvem_estado()
        if sub == "configurar":
            return _nuvem_configurar(args[2] if len(args) > 2 else "")
        if sub == "testar":
            return _nuvem_testar()
        if sub == "apagar":
            return _nuvem_apagar()
        print("erro")
        return 1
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
    if cmd == "biblioteca":
        # build130: o mapa do vault para o app - sem modelo,
        # sem servidor: so o indice (que reconstrói sozinho
        # se o vault mudou).
        for linha in mapa_biblioteca():
            print(linha)
        return 0
    if cmd == "guardar-nota":
        # build130: o app gravou a proposta CONFIRMADA em
        # JSON ({titulo, texto, links}); aqui ela vira a nota.
        arq = args[1] if len(args) > 1 else ""
        if arq.startswith("@"):
            arq = arq[1:]
        try:
            with open(arq, encoding="utf-8") as f:
                dados = json.load(f)
        except (OSError, ValueError):
            print("erro")
            return 1
        try:
            caminho = guardar_nota(dados)
        except OSError:
            print("erro")
            return 1
        print("guardada " + caminho)
        return 0
    if cmd == "resumir-nota":
        # build130: o id da nota vem por ARQUIVO (o padrao da
        # casa: nada do usuario por linha de comando). Imprime
        # SO o resumo; vazio = nao deu.
        arq = args[1] if len(args) > 1 else ""
        if arq.startswith("@"):
            arq = arq[1:]
        try:
            with open(arq, encoding="utf-8") as f:
                nid = f.read().strip()
        except OSError:
            nid = ""
        if nid:
            garantir_servidor()
            r = resumir_nota(nid)
            if r:
                print(r)
        return 0
    if cmd == "aplicar-resumo":
        # build130: {nota, resumo} confirmados pelo dono.
        arq = args[1] if len(args) > 1 else ""
        if arq.startswith("@"):
            arq = arq[1:]
        try:
            with open(arq, encoding="utf-8") as f:
                dados = json.load(f)
            tipo, caminho = aplicar_resumo(dados.get("nota", ""),
                                           dados.get("resumo", ""))
        except (OSError, ValueError):
            tipo, caminho = "", ""
        if tipo:
            print(tipo + " " + caminho)
            return 0
        print("erro")
        return 1
    if cmd in ("marcar-nota", "desmarcar-nota"):
        # build132 (Frente 1): o toque do dono na Biblioteca.
        # O id vem por ARQUIVO (o padrao da casa). Marcar tira
        # a nota do papel de fonte (inclusive uma antiga, de
        # antes da marca existir - o caso da nota do Tetris);
        # desmarcar devolve a nota ao analista.
        arq = args[1] if len(args) > 1 else ""
        if arq.startswith("@"):
            arq = arq[1:]
        try:
            with open(arq, encoding="utf-8") as f:
                nid = f.read().strip()
        except OSError:
            nid = ""
        if nid and definir_origem(nid, cmd == "marcar-nota"):
            print("marcada" if cmd == "marcar-nota" else "desmarcada")
            return 0
        print("erro")
        return 1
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
        if "--sem-modelo" not in args and _provedor_efetivo() == "local":
            # build135 (F1): com a nuvem como provedor efetivo,
            # o servidor local e RESERVA - quem o acorda e o
            # gerar_texto, so se a nuvem falhar. Acordar aqui
            # gastaria a maquina a toa em todo turno de nuvem.
            garantir_servidor()
        # build125 (Frente 3): a memoria da conversa, se o app
        # a gravou para ESTA pergunta (consumo unico na
        # leitura - ver carregar_historico).
        resp, fontes = perguntar(q, usar_modelo="--sem-modelo" not in args,
                                 historico=carregar_historico())
        print(resp)
        if fontes:
            print("Fontes: " + ", ".join(fontes))
        return 0
    if cmd == "resumir-conversa":
        # build126 (Frente 7): recebe "@arquivo.json" no MESMO
        # formato do historico (lista de {"autor","texto"}),
        # imprime SO o resumo no stdout (o app captura). Vazio
        # no stdout = nao deu (o app avisa e segue).
        arq = args[1] if len(args) > 1 else ""
        if arq.startswith("@"):
            arq = arq[1:]
        msgs = []
        try:
            with open(arq, encoding="utf-8") as f:
                bruto = json.load(f)
            if isinstance(bruto, list):
                for m in bruto:
                    if isinstance(m, dict) and isinstance(m.get("texto"), str):
                        if m.get("autor") == "voce":
                            msgs.append({"role": "user", "content": m["texto"]})
                        elif m.get("autor") == "ia":
                            msgs.append({"role": "assistant", "content": m["texto"]})
        except (OSError, ValueError):
            msgs = []
        if msgs:
            garantir_servidor()
            r = resumir_conversa(msgs)
            if r:
                print(r)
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

#!/usr/bin/env python3
# tarefas-api.py - Propria OS (build135, F4): API local do app
# Tarefas de Matematica, na porta 9000 (127.0.0.1) - EXATAMENTE a
# base que o bundle servido ja procura (API_BASE =
# "http://127.0.0.1:9000" em src/backend.ts; a "deteccao de
# backend" do app e so o hostname ser localhost/127.0.0.1).
#
# Por que existe: dentro do OS nada escutava na 9000, e o fluxo do
# Professor espera POST /api/professor/exercises com timeout de
# 8 s (aguardado antes da licao comecar) - era a espera de ~10 s
# por troca de questao. Com esta API no ar, as rotas respondem na
# hora: exercises/status/prefetch leem um cache em memoria (a
# geracao roda em thread de fundo, a rota NUNCA espera o modelo),
# /api/professor e /api/tts usam o motor de IA do OS (ia.py).
#
# Rotas (contratos espelhados de
# tarefas-de-matematica/implementacao/server.js e api/*.js):
#   GET|HEAD /api/health                 -> {ok, profiles, uptime}
#   POST     /api/professor              -> {passos:[{mostrar,falar}],
#                                           resultado_final} (Vercel)
#   GET      /api/tts?lang=&text=        -> audio/mpeg (Vercel)
#   POST     /api/professor/exercises    -> {exercises, source,
#                                     cached, generating, modelReady,
#                                     model, lastError}
#   POST     /api/professor/prefetch     -> {queued, cached,
#                                     generating, modelReady}
#   GET      /api/professor/status       -> {modelReady, model,
#                                     cached, generating, queued,
#                                     lastError, tokPerSec}
#   resto (chat, jp-chat, students, progress...) -> 404 JSON rapido:
#   o cliente ja degrada (banco local / localStorage / voz do
#   aparelho) quando a resposta nao e ok.
#
# Motor de IA: importa sistema/ia/ia.py POR CAMINHO, de forma
# preguicosa, e consome a superficie da F1:
#   gerar_texto(mensagens, max_tokens, timeout) -> (texto, origem)
#   sintetizar_fala(texto) -> bytes MP3 | None
# Se o import ou a chamada falhar, SO o endpoint falha (com o erro
# no mesmo formato {error} da Vercel) - o servidor nao cai.
#
# Testes: TAREFAS_IA_STUB_MOD=/caminho/modulo_falso.py troca o
# ia.py por um modulo com as mesmas duas funcoes;
# TAREFAS_API_PORT muda a porta (padrao 9000).
#
# Somente biblioteca padrao. Sobe/desce junto do tarefas.sh.

import importlib.util
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORTA = int(os.environ.get("TAREFAS_API_PORT", "9000"))
INICIO = time.time()
MODELO_ROTULO = "propria-ia"
CACHE_ALVO = 16          # igual ao CACHE_TARGET_PER_KEY do server.js
MAX_CORPO = 1 << 20      # 1 MB: nenhum pedido legitimo chega perto

# ------------------------------------------------------------------
# Prompt do professor: COPIA EXATA de PROFESSOR_SYSTEM_PROMPT de
# implementacao/api/professor.js (== src/professorExplica.ts).
# Quem tem a resposta certa e o app; o modelo so redige, e o
# cliente confere cada igualdade (trava) antes de mostrar.
# ------------------------------------------------------------------
PROFESSOR_SYSTEM_PROMPT = """Você é um professor de matemática paciente, falando com uma criança brasileira.
Sua única tarefa: explicar, passo a passo, como se chega à RESPOSTA CERTA que o
aplicativo já calculou. Você NUNCA muda a resposta, NUNCA inventa outra conta e
NUNCA diz um resultado diferente do que foi dado.

Regras:
- Passos curtos: um passo = uma ideia só. No máximo 6 passos.
- Linguagem simples, frases curtas, tom encorajador. Nada de termos técnicos sem
  explicar com palavras do dia a dia.
- TODA conta que você afirmar tem que aparecer como igualdade no campo "mostrar"
  (ex.: "7 + 8 = 15"). Nunca afirme um resultado só em palavras: o aplicativo
  confere cada igualdade escrita; afirmação sem igualdade não é verificada e a
  explicação é recusada.
- Se a criança deu uma resposta errada, o PRIMEIRO passo comenta com carinho onde
  o caminho dela desviou, sem repetir "errado" — e os passos seguintes mostram o
  caminho certo. Se ela ainda não respondeu, explique direto.
- Termine convidando a criança a tentar a próxima sozinha (uma pergunta curta),
  num passo próprio, sem conta nova.
- Responda SOMENTE com o JSON pedido, sem texto fora dele.

Formato da resposta (JSON):
{
  "passos": [
    {"mostrar": "texto curto do passo, com as igualdades escritas (×, ÷, =)",
     "falar": "o mesmo passo por extenso, como se lê em voz alta
               (ex.: '3 vezes 4 é igual a 12'), SEM nenhum símbolo
               (nada de ×, ÷, =, +, −, /) e sem frases repetidas ou circulares"}
  ],
  "resultado_final": <conforme a representação do tipo, abaixo>
}

Representação do resultado_final (o aplicativo informa o tipo no pedido):
- tipo "numero": só o número (ex.: 105).
- tipo "fracao": a fração como texto "numerador/denominador" (ex.: "3/4"),
  NUNCA decimal.
- tipo "divisao-resto": o objeto {"quociente": 3, "resto": 2}. Nos passos, a
  igualdade de conferência é "divisor × quociente + resto = dividendo"
  (ex.: "5 × 3 + 2 = 17"); a frase escolar "3 e sobram 2" pode aparecer no
  "falar" e como texto no "mostrar", mas a igualdade conferida é essa."""


def formatar_resposta_certa(valor):
    # espelha formatarRespostaCerta() do professor.js
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False)
    if valor is None:
        return ""
    return str(valor)


def montar_prompt_usuario(pedido):
    # espelha montarPromptUsuario() do professor.js, linha a linha
    marcos = pedido.get("marcos")
    if isinstance(marcos, list) and marcos:
        marcos_txt = "; ".join(str(m) for m in marcos)
    else:
        marcos_txt = "—"
    crianca = pedido.get("resposta_da_crianca")
    if crianca is not None and str(crianca) != "":
        crianca_txt = str(crianca)
    else:
        crianca_txt = "a criança pediu a explicação antes de responder"
    linhas = [
        f"Tarefa: {pedido.get('enunciado') or ''}",
        f"Operação: {pedido.get('operacao') or ''}",
        f"Tipo do resultado: {pedido.get('tipo') or 'numero'}",
        f"RESPOSTA CERTA (não mude): {formatar_resposta_certa(pedido.get('resposta_certa'))}",
        f"Marcos do caminho certo: {marcos_txt}",
        f"Resposta da criança: {crianca_txt}",
    ]
    if pedido.get("motivo_recusa"):
        linhas.append(f"A tentativa anterior foi recusada porque {pedido['motivo_recusa']}. Corrija.")
    if pedido.get("simplificar"):
        linhas.append("Explique de novo, mais devagar: passos ainda mais curtos, uma ideia só por passo, com palavras bem simples.")
    linhas.append("Explique como chegar à RESPOSTA CERTA.")
    return "\n".join(linhas)


def extrair_json_do_modelo(texto):
    # espelha extrairJsonDoModelo() do professor.js
    if not isinstance(texto, str):
        return None
    limpo = re.sub(r"```(?:json)?", "", texto, flags=re.IGNORECASE)
    ini = limpo.find("{")
    fim = limpo.rfind("}")
    if ini < 0 or fim <= ini:
        return None
    try:
        return json.loads(limpo[ini:fim + 1])
    except Exception:
        return None


# ------------------------------------------------------------------
# Motor de IA do OS (ia.py da F1) - import preguicoso por caminho.
# ------------------------------------------------------------------
_ia_lock = threading.Lock()
_ia_mod = None
_ia_erro = None


def _caminho_ia():
    stub = os.environ.get("TAREFAS_IA_STUB_MOD")
    if stub:
        return stub
    aqui = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(aqui, "ia", "ia.py")


def ia_modulo():
    """Devolve o modulo ia.py (ou o stub de teste), ou None."""
    global _ia_mod, _ia_erro
    if _ia_mod is not None or _ia_erro is not None:
        return _ia_mod
    with _ia_lock:
        if _ia_mod is not None or _ia_erro is not None:
            return _ia_mod
        caminho = _caminho_ia()
        try:
            spec = importlib.util.spec_from_file_location("propria_ia", caminho)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, "gerar_texto"):
                raise AttributeError("ia.py sem gerar_texto() (superficie da F1)")
            _ia_mod = mod
        except Exception as e:  # import falhar NAO derruba o servidor
            _ia_erro = f"{type(e).__name__}: {e}"
            print(f"tarefas-api: ia.py indisponivel ({_ia_erro})", flush=True)
        return _ia_mod


def gerar_texto(mensagens, max_tokens, timeout):
    """(texto, origem) ou (None, motivo) - nunca levanta."""
    mod = ia_modulo()
    if mod is None:
        return None, _ia_erro or "ia.py indisponivel"
    try:
        texto, origem = mod.gerar_texto(mensagens, max_tokens, timeout)
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
    if not texto:
        return None, "motor de IA devolveu texto vazio"
    return texto, origem


def sintetizar_fala(texto):
    """bytes MP3 ou None - nunca levanta."""
    mod = ia_modulo()
    if mod is None or not hasattr(mod, "sintetizar_fala"):
        return None
    try:
        audio = mod.sintetizar_fala(texto)
    except Exception:
        return None
    return audio if isinstance(audio, (bytes, bytearray)) and audio else None


# ------------------------------------------------------------------
# Fabrica de exercicios: cache em memoria + geracao em fundo.
# A rota exercises NUNCA espera o modelo (e o defeito original):
# entrega o que o cache tem e manda repor em background - o
# cliente completa com o banco deterministico dele.
# ------------------------------------------------------------------
class Fabrica:
    def __init__(self):
        self.lock = threading.Lock()
        self.cache = {}          # chave -> [exercicio, ...]
        self.fila = []           # chaves aguardando geracao
        self.gerando = False
        self.ultimo_erro = None
        self.topicos = {}        # "g{grade}t{idx}" -> rotulo do topico

    @staticmethod
    def chave(grade, topic_index, level):
        tier = int(round(float(level) or 1))
        tier = min(3, max(1, tier))
        return f"g{grade}t{topic_index}L{tier}"

    def contar(self, chave):
        with self.lock:
            return len(self.cache.get(chave, []))

    def pegar(self, chave, n):
        with self.lock:
            lote = self.cache.get(chave, [])
            dados, resto = lote[:n], lote[n:]
            self.cache[chave] = resto
            return dados

    def enfileirar(self, chave):
        with self.lock:
            if chave in self.fila or len(self.cache.get(chave, [])) >= CACHE_ALVO:
                return False
            self.fila.append(chave)
            return True

    def bombear(self):
        with self.lock:
            if self.gerando or not self.fila:
                return
            self.gerando = True
        threading.Thread(target=self._trabalhar, daemon=True).start()

    def _trabalhar(self):
        try:
            while True:
                with self.lock:
                    if not self.fila:
                        return
                    chave = self.fila.pop(0)
                self._gerar(chave)
        finally:
            with self.lock:
                self.gerando = False

    def _gerar(self, chave):
        m = re.match(r"g(\d+)t(\d+)L(\d+)$", chave)
        if not m:
            return
        grade, topic_index, tier = int(m.group(1)), int(m.group(2)), int(m.group(3))
        topico = self.topicos.get(f"g{grade}t{topic_index}", "")
        pedido = (
            f"Crie 6 exercícios de matemática para uma criança do {grade}º ano"
            f" (tópico {topic_index}: {topico or 'matemática da série'}),"
            f" dificuldade nível {tier} de 3 (1=fundamentos, 2=desafio, 3=mestre)."
            " Responda SOMENTE com um JSON no formato:"
            ' {"exercises": [{"prompt": "enunciado curto", "answer": "resposta",'
            ' "choices": ["resposta", "distrator", "distrator", "distrator"],'
            ' "steps": ["passo 1", "passo 2"]}]}.'
            " A resposta certa TEM que estar entre as choices, os distratores"
            " têm que ser diferentes dela, e toda conta dos steps tem que conferir."
        )
        texto, motivo = gerar_texto(
            [{"role": "user", "content": pedido}], 1024, 120)
        if texto is None:
            with self.lock:
                self.ultimo_erro = motivo
            return
        dados = extrair_json_do_modelo(texto)
        itens = dados.get("exercises") if isinstance(dados, dict) else None
        if not isinstance(itens, list):
            # tolera o modelo devolver a lista direto, sem o envelope
            ini, fim = texto.find("["), texto.rfind("]")
            if ini >= 0 and fim > ini:
                try:
                    itens = json.loads(texto[ini:fim + 1])
                except Exception:
                    itens = None
        validos = []
        for item in itens or []:
            ex = validar_exercicio(item)
            if ex:
                validos.append(ex)
        if not validos:
            with self.lock:
                self.ultimo_erro = "o modelo não devolveu exercícios válidos"
            return
        with self.lock:
            atual = self.cache.get(chave, [])
            vistos = {e["prompt"] for e in atual}
            for ex in validos:
                if ex["prompt"] not in vistos and len(atual) < CACHE_ALVO:
                    atual.append(ex)
                    vistos.add(ex["prompt"])
            self.cache[chave] = atual
            self.ultimo_erro = None


def validar_exercicio(item):
    # espelha asExercise() de src/professorLLM.ts
    if not isinstance(item, dict):
        return None
    prompt, answer = item.get("prompt"), item.get("answer")
    choices, steps = item.get("choices"), item.get("steps")
    if not isinstance(prompt, str) or not isinstance(choices, list):
        return None
    if not isinstance(answer, (str, int, float)) or isinstance(answer, bool):
        return None
    return {
        "prompt": prompt,
        "answer": str(answer),
        "choices": [str(c) for c in choices],
        "steps": [str(s) for s in steps] if isinstance(steps, list) else [],
        "source": "banco" if item.get("source") == "banco" else "ia",
    }


FABRICA = Fabrica()


# ------------------------------------------------------------------
# HTTP
# ------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "tarefas-api/1.0"

    # -- utilidades -------------------------------------------------
    def log_message(self, fmt, *args):
        sys.stdout.write("tarefas-api: %s\n" % (fmt % args))
        sys.stdout.flush()

    def _cors(self):
        origem = self.headers.get("Origin")
        self.send_header("Access-Control-Allow-Origin", origem or "http://127.0.0.1:8085")
        self.send_header("Vary", "Origin")

    def _json(self, status, obj):
        corpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _erro(self, status, msg):
        self._json(status, {"error": msg})

    def _corpo_json(self):
        """(objeto, erro) - erro ja respondido quando nao e None."""
        try:
            tam = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tam = 0
        if tam > MAX_CORPO:
            self._erro(413, "corpo grande demais")
            return None, True
        bruto = self.rfile.read(tam) if tam > 0 else b""
        if not bruto:
            return {}, None
        try:
            return json.loads(bruto.decode("utf-8")), None
        except Exception:
            self._erro(400, "JSON inválido")
            return None, True

    @staticmethod
    def _inteiro(valor):
        try:
            f = float(valor)
        except (TypeError, ValueError):
            return None
        return int(f) if f == int(f) else None

    def _validar_grade_topico_level(self, dados):
        """(grade, topicIndex, level) ou None (erro ja respondido).
        Mensagens iguais as do server.js."""
        grade = self._inteiro(dados.get("grade"))
        if grade is None or grade < 1 or grade > 12:
            self._erro(400, "grade precisa ser inteiro de 1 a 12")
            return None
        topic_index = self._inteiro(dados.get("topicIndex"))
        if topic_index is None or topic_index < 0 or topic_index > 3:
            self._erro(400, "topicIndex precisa ser inteiro de 0 a 3")
            return None
        try:
            level = float(dados.get("level"))
        except (TypeError, ValueError):
            level = float("nan")
        if level != level or level < 1 or level > 3:
            self._erro(400, "level precisa ser um número de 1 a 3")
            return None
        return grade, topic_index, level

    # -- rotas ------------------------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, HEAD, OPTIONS")
        self.send_header("Access-Control-Allow-Headers",
                         self.headers.get("Access-Control-Request-Headers") or "Content-Type, X-Allow-Reset")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self):
        self._rotear()

    def do_GET(self):
        self._rotear()

    def do_POST(self):
        self._rotear()

    def _rotear(self):
        url = urlparse(self.path)
        caminho = url.path
        query = parse_qs(url.query)
        try:
            if caminho == "/api/health":
                return self._health()
            if caminho == "/api/professor":
                return self._professor()
            if caminho == "/api/tts":
                return self._tts(query)
            if caminho == "/api/professor/exercises":
                return self._exercises()
            if caminho == "/api/professor/prefetch":
                return self._prefetch()
            if caminho == "/api/professor/status":
                return self._status(query)
            # chat/jp-chat/students/progress e qualquer outra coisa:
            # 404 JSON limpo e RAPIDO - o cliente degrada sozinho.
            return self._erro(404, "Not Found")
        except BrokenPipeError:
            pass
        except Exception as e:  # nunca derrubar a thread sem resposta
            try:
                self._erro(500, f"{type(e).__name__}: {e}")
            except Exception:
                pass

    def _health(self):
        if self.command not in ("GET", "HEAD"):
            return self._erro(405, "use GET")
        self._json(200, {"ok": True, "profiles": 0,
                         "uptime": int(time.time() - INICIO)})

    def _professor(self):
        # Contrato EXATO do api/professor.js da Vercel.
        if self.command != "POST":
            return self._erro(405, "use POST")
        pedido, erro = self._corpo_json()
        if erro:
            return
        if not isinstance(pedido, dict) or pedido.get("resposta_certa") is None:
            return self._erro(400, "pedido sem resposta_certa: quem tem a resposta certa é o app")
        mensagens = [
            {"role": "system", "content": PROFESSOR_SYSTEM_PROMPT},
            {"role": "user", "content": montar_prompt_usuario(pedido)},
        ]
        texto, motivo = gerar_texto(mensagens, 1024, 25)
        if texto is None:
            # Mesmo papel do 500 "sem chave" da Vercel: o cliente cai
            # no caminho local/gabarito deterministico.
            return self._erro(500, f"motor de IA do Propria OS indisponível: {motivo}")
        explicacao = extrair_json_do_modelo(texto)
        if (not isinstance(explicacao, dict)
                or not isinstance(explicacao.get("passos"), list)
                or "resultado_final" not in explicacao):
            return self._erro(502, "o modelo não devolveu um JSON de explicação válido")
        self._json(200, {"passos": explicacao["passos"],
                         "resultado_final": explicacao["resultado_final"]})

    def _tts(self, query):
        # Contrato EXATO do api/tts.js da Vercel: GET ?lang&text ->
        # audio/mpeg; erros em {error}.
        if self.command != "GET":
            return self._erro(405, "use GET")
        texto = (query.get("text", [""])[0] or "")[:1500].strip()
        if not texto:
            return self._erro(400, "text vazio")
        audio = sintetizar_fala(texto)
        if not audio:
            return self._erro(502, "TTS do Propria OS indisponível")
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.send_header("Content-Length", str(len(audio)))
        self.end_headers()
        self.wfile.write(bytes(audio))

    def _exercises(self):
        if self.command != "POST":
            return self._erro(405, "use POST")
        dados, erro = self._corpo_json()
        if erro:
            return
        val = self._validar_grade_topico_level(dados)
        if val is None:
            return
        grade, topic_index, level = val
        count = self._inteiro(dados.get("count")) or 1
        count = min(24, max(1, count))
        topico = str(dados.get("topic") or "")[:200].strip()
        if topico:
            FABRICA.topicos[f"g{grade}t{topic_index}"] = topico
        chave = FABRICA.chave(grade, topic_index, level)
        exercicios = FABRICA.pegar(chave, count)
        FABRICA.enfileirar(chave)   # repoe em fundo o que entregou
        FABRICA.bombear()
        self._json(200, {
            "exercises": exercicios,
            "source": "ollama" if exercicios else "empty",
            "cached": FABRICA.contar(chave),
            "generating": FABRICA.gerando,
            "modelReady": ia_modulo() is not None,
            "model": MODELO_ROTULO,
            "lastError": FABRICA.ultimo_erro,
        })

    def _prefetch(self):
        if self.command != "POST":
            return self._erro(405, "use POST")
        dados, erro = self._corpo_json()
        if erro:
            return
        grade = self._inteiro(dados.get("grade"))
        if grade is None or grade < 1 or grade > 12:
            return self._erro(400, "grade precisa ser inteiro de 1 a 12")
        try:
            level = float(dados.get("level"))
        except (TypeError, ValueError):
            level = float("nan")
        if level != level or level < 1 or level > 3:
            return self._erro(400, "level precisa ser um número de 1 a 3")
        if dados.get("topicIndex") is None:
            indices = [0, 1, 2, 3]
        else:
            topic_index = self._inteiro(dados.get("topicIndex"))
            if topic_index is None or topic_index < 0 or topic_index > 3:
                return self._erro(400, "topicIndex precisa ser inteiro de 0 a 3")
            indices = [topic_index]
        enfileiradas, cache = [], {}
        for ti in indices:
            chave = FABRICA.chave(grade, ti, level)
            cache[chave] = FABRICA.contar(chave)
            if FABRICA.enfileirar(chave):
                enfileiradas.append(chave)
        FABRICA.bombear()
        self._json(200, {
            "queued": enfileiradas,
            "cached": cache,
            "generating": FABRICA.gerando,
            "modelReady": ia_modulo() is not None,
        })

    def _status(self, query):
        if self.command != "GET":
            return self._erro(405, "use GET")
        grade = self._inteiro(query.get("grade", [None])[0])
        topic_index = self._inteiro(query.get("topicIndex", [None])[0])
        try:
            level = float(query.get("level", ["nan"])[0])
        except (TypeError, ValueError):
            level = float("nan")
        tem_chave = (grade is not None and 1 <= grade <= 12
                     and topic_index is not None and 0 <= topic_index <= 3
                     and level == level and 1 <= level <= 3)
        chave = FABRICA.chave(grade, topic_index, level) if tem_chave else None
        with FABRICA.lock:
            na_fila = len(FABRICA.fila)
        self._json(200, {
            "modelReady": ia_modulo() is not None,
            "model": MODELO_ROTULO,
            "cached": FABRICA.contar(chave) if chave else 0,
            "generating": FABRICA.gerando,
            "queued": na_fila,
            "lastError": FABRICA.ultimo_erro,
            "tokPerSec": None,
        })


def main():
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Handler)
    print(f"tarefas-api: ouvindo em 127.0.0.1:{PORTA}", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

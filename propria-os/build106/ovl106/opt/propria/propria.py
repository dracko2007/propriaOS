#!/usr/bin/env python3
"""Interpretador v1.4 da sua linguagem propria (nome provisorio).
Sintaxe em portugues:
  seja x = 10
  mostre x + 5
  se x > 10 { mostre "grande" } senao { mostre "pequeno" }
  enquanto x > 0 { seja x = x - 1 }
  funcao dobro(n) { retorne n * 2 }
Uso: python3 propria.py exemplos/ola.propria
"""
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

VERSAO = "8.1"

KEYWORDS = {"seja","mostre","se","senao","enquanto","funcao","retorne","verdadeiro","falso","e","ou","nao","para","em","tentar","erro","importar"}


class ContextoExecucao:
    """Estado de UMA execucao: modulos importados, linhas dos comandos,
    argumentos e contador de passos. Cada programa roda com o seu
    contexto, sem vazar estado para o proximo."""
    def __init__(self):
        self.importados = set()
        self.linha_de = {}
        self.argumentos = []
        self.passos = 0
        try: self.limite_passos = int(os.environ.get("PROPRIA_LIMITE_PASSOS", "50000000"))
        except ValueError: self.limite_passos = 50000000
    def contar_passo(self):
        self.passos += 1
        if self.passos > self.limite_passos:
            raise ErroPropria(f"limite de passos excedido ({self.limite_passos}) - possivel loop infinito")

CTX = ContextoExecucao()

def novo_contexto():
    global CTX
    CTX = ContextoExecucao()
    return CTX

class Token:
    def __init__(self, kind, value, linha=1): self.kind, self.value, self.linha = kind, value, linha
    def __repr__(self): return f"Token({self.kind},{self.value!r})"


class ErroPropria(Exception):
    def __init__(self, mensagem):
        super().__init__(mensagem)
        self.trilha = []

def traduzir_erro(e):
    msg = str(e)
    trocas = [
        ("division by zero", "divisao por zero"),
        ("float division by zero", "divisao por zero"),
        ("modulo by zero", "resto de divisao por zero"),
        ("maximum recursion depth exceeded", "limite de recursao excedido (funcao chamando a si mesma sem fim)"),
        ("unsupported operand type(s)", "operacao nao suportada entre esses tipos"),
        ("list index out of range", "posicao fora da lista"),
        ("'NoneType' object is not subscriptable", "valor vazio nao tem posicoes"),
        ("'NoneType' object has no attribute", "valor vazio nao tem esse campo"),
    ]
    for de, para in trocas:
        if de in msg: return msg.replace(de, para)
    return msg

def lexer(src):
    toks, i, n, linha = [], 0, len(src), 1
    while i < n:
        c = src[i]
        if c.isspace():
            if c == "\n": linha += 1
            i += 1; continue
        if c == "#":
            while i < n and src[i] != "\n": i += 1
            continue
        if c == '"':
            j = i + 1; s = ""
            while j < n and src[j] != '"':
                if src[j] == "\\" and j + 1 < n:
                    s += {"n":"\n","t":"\t",'"':'"', "\\":"\\"}.get(src[j+1], src[j+1]); j += 2
                else:
                    if src[j] == "\n": linha += 1
                    s += src[j]; j += 1
            if j >= n: raise SyntaxError(f"linha {linha}: texto sem aspas de fechamento")
            toks.append(Token("TEXTO", s, linha)); i = j + 1; continue
        if c.isdigit():
            j = i; dot = False
            while j < n and (src[j].isdigit() or (src[j] == "." and not dot)):
                if src[j] == ".": dot = True
                j += 1
            txt = src[i:j]; toks.append(Token("NUMERO", float(txt) if dot else int(txt), linha)); i = j; continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"): j += 1
            word = src[i:j]; toks.append(Token(word.upper() if word in KEYWORDS else "NOME", word, linha)); i = j; continue
        two = src[i:i+2]
        if two in ("==","!=","<=",">="): toks.append(Token("OP", two, linha)); i += 2; continue
        if c in "+-*/%<>=(){}[],:": toks.append(Token("OP", c, linha)); i += 1; continue
        raise SyntaxError(f"linha {linha}: caractere inesperado: {c!r}")
    toks.append(Token("FIM", None, linha))
    return toks

# AST nodes are tuples. Parser with precedence:
# ou > e > comparacao > soma > termo > unario > chamada/atomo
class Parser:
    def __init__(self, toks): self.toks, self.pos = toks, 0
    def peek(self): return self.toks[self.pos]
    def eat(self, kind=None, value=None):
        t = self.peek()
        if kind and t.kind != kind: raise SyntaxError(f"linha {t.linha}: esperado {kind}, veio {t}")
        if value and t.value != value: raise SyntaxError(f"linha {t.linha}: esperado {value}, veio {t.value}")
        self.pos += 1; return t
    def at_op(self, v): t = self.peek(); return t.kind == "OP" and t.value == v
    def parse(self):
        stmts = []
        while self.peek().kind != "FIM": stmts.append(self.stmt())
        return stmts
    def block(self):
        self.eat("OP","{"); stmts = []
        while not self.at_op("}"): stmts.append(self.stmt())
        self.eat("OP","}"); return stmts
    def stmt(self):
        linha = self.peek().linha
        node = self.stmt_bruto()
        CTX.linha_de[id(node)] = linha
        return node
    def stmt_bruto(self):
        t = self.peek()
        if t.kind == "SEJA":
            self.eat(); name = self.eat("NOME").value; self.eat("OP","="); return ("seja", name, self.expr())
        if t.kind == "MOSTRE":
            self.eat(); return ("mostre", self.expr())
        if t.kind == "SE":
            self.eat(); cond = self.expr(); then = self.block()
            other = None
            if self.peek().kind == "SENAO": self.eat(); other = self.block()
            return ("se", cond, then, other)
        if t.kind == "ENQUANTO":
            self.eat(); cond = self.expr(); return ("enquanto", cond, self.block())
        if t.kind == "PARA":
            self.eat(); name = self.eat("NOME").value; self.eat("EM")
            return ("para", name, self.expr(), self.block())
        if t.kind == "FUNCAO":
            self.eat(); name = self.eat("NOME").value; self.eat("OP","(")
            params = []
            if not self.at_op(")"):
                params.append(self.eat("NOME").value)
                while self.at_op(","): self.eat(); params.append(self.eat("NOME").value)
            self.eat("OP",")"); return ("funcao", name, params, self.block())
        if t.kind == "RETORNE":
            self.eat(); return ("retorne", self.expr())
        if t.kind == "TENTAR":
            self.eat(); tentativa = self.block()
            self.eat("ERRO"); tratamento = self.block()
            return ("tentar", tentativa, tratamento)
        if t.kind == "IMPORTAR":
            self.eat(); return ("importar", self.expr())
        if t.kind == "NOME" and self.pos + 1 < len(self.toks) and self.toks[self.pos+1].kind == "OP" and self.toks[self.pos+1].value == "[":
            # Atribuicao a um campo de dicionario/lista: produto["preco"] = 3000
            i = self.pos + 1
            while i < len(self.toks) and self.toks[i].kind == "OP" and self.toks[i].value == "[":
                depth = 1; i += 1
                while i < len(self.toks) and depth > 0:
                    if self.toks[i].kind == "OP" and self.toks[i].value == "[": depth += 1
                    if self.toks[i].kind == "OP" and self.toks[i].value == "]": depth -= 1
                    i += 1
            if i < len(self.toks) and self.toks[i].kind == "OP" and self.toks[i].value == "=":
                alvo = self.parse_atomo(); self.eat("OP", "=")
                return ("atribuir_indice", alvo, self.expr())
        if t.kind == "NOME" and self.toks[self.pos+1].kind == "OP" and self.toks[self.pos+1].value == "=":
            name = self.eat().value; self.eat("OP","="); return ("atribuir", name, self.expr())
        return ("expr", self.expr())
    def expr(self): return self.parse_ou()
    def parse_ou(self):
        node = self.parse_e()
        while self.peek().kind == "OU": self.eat(); node = ("ou", node, self.parse_e())
        return node
    def parse_e(self):
        node = self.parse_cmp()
        while self.peek().kind == "E": self.eat(); node = ("e", node, self.parse_cmp())
        return node
    def parse_cmp(self):
        node = self.parse_soma()
        while self.peek().kind == "OP" and self.peek().value in ("==","!=","<","<=",">",">="):
            op = self.eat().value; node = ("bin", op, node, self.parse_soma())
        return node
    def parse_soma(self):
        node = self.parse_termo()
        while self.peek().kind == "OP" and self.peek().value in ("+","-"):
            op = self.eat().value; node = ("bin", op, node, self.parse_termo())
        return node
    def parse_termo(self):
        node = self.parse_unario()
        while self.peek().kind == "OP" and self.peek().value in ("*","/","%"):
            op = self.eat().value; node = ("bin", op, node, self.parse_unario())
        return node
    def parse_unario(self):
        if self.peek().kind == "NAO": self.eat(); return ("nao", self.parse_unario())
        if self.at_op("-"): self.eat(); return ("neg", self.parse_unario())
        return self.parse_atomo()
    def parse_atomo(self):
        t = self.peek()
        if t.kind == "NUMERO": node = ("num", self.eat().value)
        elif t.kind == "TEXTO": node = ("txt", self.eat().value)
        elif t.kind == "VERDADEIRO": self.eat(); node = ("bool", True)
        elif t.kind == "FALSO": self.eat(); node = ("bool", False)
        elif self.at_op("["):
            self.eat(); items = []
            if not self.at_op("]"):
                items.append(self.expr())
                while self.at_op(","): self.eat(); items.append(self.expr())
            self.eat("OP","]"); node = ("lista", items)
        elif self.at_op("{"):
            self.eat(); pares = []
            if not self.at_op("}"):
                while True:
                    kt = self.peek()
                    if kt.kind == "TEXTO": chave = self.eat().value
                    elif kt.kind == "NOME": chave = self.eat().value
                    else: raise SyntaxError(f"chave de dicionario inesperada: {kt}")
                    self.eat("OP", ":"); pares.append((chave, self.expr()))
                    if self.at_op(","): self.eat(); continue
                    break
            self.eat("OP","}"); node = ("dicio", pares)
        elif t.kind == "NOME":
            name = self.eat().value
            if self.at_op("("):
                self.eat(); args = []
                if not self.at_op(")"):
                    args.append(self.expr())
                    while self.at_op(","): self.eat(); args.append(self.expr())
                self.eat("OP",")"); node = ("chama", name, args)
            else: node = ("var", name)
        elif self.at_op("("):
            self.eat(); node = self.expr(); self.eat("OP",")")
        else:
            raise SyntaxError(f"linha {t.linha}: expressao inesperada: {t}")
        while self.at_op("["):
            self.eat(); idx = self.expr(); self.eat("OP","]")
            node = ("indice", node, idx)
        return node

class Retorno(Exception):
    def __init__(self, value): self.value = value

class Env:
    def __init__(self, parent=None): self.vars, self.parent = {}, parent
    def get(self, name):
        if name in self.vars: return self.vars[name]
        if self.parent: return self.parent.get(name)
        raise NameError(f"variavel nao definida: {name}")
    def set(self, name, value): self.vars[name] = value
    def set_reassign(self, name, value):
        """Reatribuicao (sem 'seja'): sobe a cadeia ate o escopo dono do nome."""
        if name in self.vars: self.vars[name] = value
        elif self.parent: self.parent.set_reassign(name, value)
        else: self.vars[name] = value

def fmt(v):
    if v is True: return "verdadeiro"
    if v is False: return "falso"
    if isinstance(v, list): return "[" + ", ".join(fmt(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ", ".join(f'"{k}": {fmt(x)}' for k, x in v.items()) + "}"
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return str(v)

def aplicar_bin(op, x, y):
    if op == "+" and (isinstance(x, str) or isinstance(y, str)): return fmt(x) + fmt(y)
    return {"+": lambda: x+y, "-": lambda: x-y, "*": lambda: x*y, "/": lambda: x/y,
            "%": lambda: x%y, "==": lambda: x==y, "!=": lambda: x!=y,
            "<": lambda: x<y, "<=": lambda: x<=y, ">": lambda: x>y, ">=": lambda: x>=y}[op]()

def avaliar(node, env, funcs):
    k = node[0]
    if k in ("num","txt","bool"): return node[1]
    if k == "var": return env.get(node[1])
    if k == "neg": return -avaliar(node[1], env, funcs)
    if k == "nao": return not avaliar(node[1], env, funcs)
    if k == "e": return bool(avaliar(node[1], env, funcs)) and bool(avaliar(node[2], env, funcs))
    if k == "ou": return bool(avaliar(node[1], env, funcs)) or bool(avaliar(node[2], env, funcs))
    if k == "bin":
        _, op, a, b = node
        return aplicar_bin(op, avaliar(a, env, funcs), avaliar(b, env, funcs))
    if k == "lista": return [avaliar(x, env, funcs) for x in node[1]]
    if k == "dicio": return {chave: avaliar(v, env, funcs) for chave, v in node[1]}
    if k == "indice":
        base, idx = avaliar(node[1], env, funcs), avaliar(node[2], env, funcs)
        if isinstance(base, dict):
            if idx not in base: raise KeyError(f"chave nao encontrada: {idx}")
            return base[idx]
        if not isinstance(idx, int) or idx < 0 or idx >= len(base):
            raise IndexError(f"posicao invalida: {idx}")
        return base[idx]
    if k == "chama":
        _, name, args = node
        vals = [avaliar(a, env, funcs) for a in args]
        return chamar_valores(name, vals, env, funcs)
    raise ValueError(k)

def caminho_permitido(caminho):
    """Resolve o caminho e so aceita dentro da base permitida
    (PROPRIA_BASE_DIR ou a pasta de trabalho atual). Devolve o caminho
    absoluto ou None se tentar escapar da base (path traversal)."""
    base = os.environ.get("PROPRIA_BASE_DIR") or os.getcwd()
    base = os.path.abspath(base)
    alvo = os.path.abspath(os.path.join(base, caminho)) if not os.path.isabs(caminho) else os.path.abspath(caminho)
    if os.path.commonpath([base, alvo]) != base: return None
    return alvo

def sistema_permitido():
    return os.environ.get("PROPRIA_PERMITIR_SISTEMA", "1") != "0"

def chamar_valores(name, vals, env, funcs):
    """Chama uma funcao (nativa ou do usuario) com os valores ja avaliados."""
    if name == "leia":
        return input(fmt(vals[0]) if vals else "")
    if name == "tamanho": return len(vals[0])
    if name == "adicionar":
        vals[0].append(vals[1]); return vals[0]
    if name == "contem": return vals[1] in vals[0]
    if name == "juntar": return fmt(vals[1]).join(fmt(x) for x in vals[0])
    if name == "linhas": return [l for l in fmt(vals[0]).split("\n") if l != ""]
    if name == "salvar":
        caminho = caminho_permitido(fmt(vals[0]))
        if caminho is None: return False
        conteudo = fmt(vals[1])
        try:
            pasta = os.path.dirname(caminho)
            if pasta: os.makedirs(pasta, exist_ok=True)
            with open(caminho, "w", encoding="utf-8") as f: f.write(conteudo)
            return True
        except OSError: return False
    if name == "carregar":
        caminho = caminho_permitido(fmt(vals[0]))
        if caminho is None:
            raise PermissionError(f"caminho fora da pasta permitida: {fmt(vals[0])}")
        try:
            with open(caminho, encoding="utf-8") as f: return f.read()
        except FileNotFoundError: return ""
    if name == "dividir": return fmt(vals[0]).split(fmt(vals[1]))
    if name == "substituir": return fmt(vals[0]).replace(fmt(vals[1]), fmt(vals[2]))
    if name == "maiusculas": return fmt(vals[0]).upper()
    if name == "minusculas": return fmt(vals[0]).lower()
    if name == "aparar": return fmt(vals[0]).strip()
    if name == "comeca_com": return fmt(vals[0]).startswith(fmt(vals[1]))
    if name == "termina_com": return fmt(vals[0]).endswith(fmt(vals[1]))
    if name == "ordenar": return sorted(vals[0])
    if name == "inverter": return list(reversed(vals[0]))
    if name == "soma": return sum(vals[0])
    if name == "maior":
        if not vals[0]: raise ValueError("maior() de lista vazia")
        return max(vals[0])
    if name == "menor":
        if not vals[0]: raise ValueError("menor() de lista vazia")
        return min(vals[0])
    if name == "texto": return fmt(vals[0])
    if name == "numero":
        bruto = fmt(vals[0]).strip()
        try: return float(bruto) if "." in bruto else int(bruto)
        except ValueError: raise ValueError(f"nao e numero: {bruto}")
    if name == "para_json": return json.dumps(vals[0], ensure_ascii=False)
    if name == "de_json":
        texto = fmt(vals[0])
        if texto.strip() == "": return []
        try: return json.loads(texto)
        except ValueError: return []
    # --- v4.0: sistema, tempo, argumentos, rede ---
    if name == "sha256": return hashlib.sha256(fmt(vals[0]).encode("utf-8")).hexdigest()
    if name == "sistema":
        if not sistema_permitido():
            raise PermissionError("sistema() desativado nesta execucao (PROPRIA_PERMITIR_SISTEMA=0)")
        r = subprocess.run(fmt(vals[0]), shell=True, capture_output=True, text=True, timeout=120)
        return r.stdout.rstrip("\n")
    if name == "executar_cmd":
        if not sistema_permitido():
            raise PermissionError("executar_cmd() desativado nesta execucao (PROPRIA_PERMITIR_SISTEMA=0)")
        partes = [fmt(x) for x in vals[0]]
        if not partes: raise ValueError("executar_cmd() recebeu lista vazia")
        r = subprocess.run(partes, shell=False, capture_output=True, text=True, timeout=120)
        return r.stdout.rstrip("\n")
    if name == "agora": return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if name == "argumentos": return list(CTX.argumentos)
    if name == "ambiente": return os.environ.get(fmt(vals[0]), "")
    if name == "buscar":
        req = urllib.request.Request(fmt(vals[0]), headers={"User-Agent": "Propria/" + VERSAO})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="replace")
    if name == "requisicao":
        metodo, url = fmt(vals[0]).upper(), fmt(vals[1])
        opcoes = vals[2] if len(vals) > 2 and isinstance(vals[2], dict) else {}
        cabecalhos = {"User-Agent": "Propria/" + VERSAO}
        if isinstance(opcoes.get("cabecalhos"), dict):
            for k2, v2 in opcoes["cabecalhos"].items(): cabecalhos[fmt(k2)] = fmt(v2)
        corpo = opcoes.get("corpo")
        dados = fmt(corpo).encode("utf-8") if corpo is not None else None
        req = urllib.request.Request(url, data=dados, headers=cabecalhos, method=metodo)
        def cabecalhos_de(resp):
            saida = {}
            for chave, valor in resp.headers.items():
                chave = chave.lower()
                if chave in saida: saida[chave] += "\n" + valor
                else: saida[chave] = valor
            return saida
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return {"status": resp.status, "corpo": resp.read().decode("utf-8", errors="replace"), "cabecalhos": cabecalhos_de(resp)}
        except urllib.error.HTTPError as e:
            return {"status": e.code, "corpo": e.read().decode("utf-8", errors="replace"), "cabecalhos": cabecalhos_de(e)}
    if name == "chaves": return list(vals[0].keys())
    if name == "valores": return list(vals[0].values())
    if name == "tem_chave": return vals[1] in vals[0]
    if name == "apagar":
        if isinstance(vals[0], dict):
            vals[0].pop(vals[1], None); return vals[0]
        if vals[1] in vals[0]: vals[0].remove(vals[1])
        return vals[0]
    if name == "remover":
        if vals[1] in vals[0]: vals[0].remove(vals[1])
        return vals[0]
    if name not in funcs: raise NameError(f"funcao nao definida: {name}")
    entrada = funcs[name]
    if entrada[0] == "__vm__":
        _, params, codigo, def_env = entrada
        if len(vals) != len(params): raise TypeError(f"{name} espera {len(params)} argumentos, recebeu {len(vals)}")
        local = Env(def_env)
        for p, v in zip(params, vals): local.set(p, v)
        return executar_codigo(codigo, local, funcs, eh_funcao=True, nome_funcao=name)
    params, body, def_env = entrada
    if len(vals) != len(params): raise TypeError(f"{name} espera {len(params)} argumentos, recebeu {len(vals)}")
    local = Env(def_env)
    for p, v in zip(params, vals): local.set(p, v)
    try: executar(body, local, funcs)
    except Retorno as r: return r.value
    return None

def executar(stmts, env, funcs):
    for s in stmts:
        CTX.contar_passo()
        try: executar_um(s, env, funcs)
        except (Retorno, ErroPropria): raise
        except Exception as e:
            ln = CTX.linha_de.get(id(s))
            raise ErroPropria(f"linha {ln}: {traduzir_erro(e)}") if ln else ErroPropria(traduzir_erro(e))

def executar_um(s, env, funcs):
        k = s[0]
        if k == "seja": env.set(s[1], avaliar(s[2], env, funcs))
        elif k == "atribuir": env.set_reassign(s[1], avaliar(s[2], env, funcs))
        elif k == "atribuir_indice":
            _, alvo, valor = s
            base, idx = avaliar(alvo[1], env, funcs), avaliar(alvo[2], env, funcs)
            novo = avaliar(valor, env, funcs)
            if isinstance(base, dict): base[idx] = novo
            elif isinstance(base, list) and isinstance(idx, int) and 0 <= idx < len(base): base[idx] = novo
            else: raise IndexError(f"posicao invalida: {idx}")
        elif k == "mostre": print(fmt(avaliar(s[1], env, funcs)))
        elif k == "expr": avaliar(s[1], env, funcs)
        elif k == "se":
            if avaliar(s[1], env, funcs): executar(s[2], env, funcs)
            elif s[3]: executar(s[3], env, funcs)
        elif k == "enquanto":
            while avaliar(s[1], env, funcs): executar(s[2], env, funcs)
        elif k == "para":
            for item in avaliar(s[2], env, funcs):
                env.set(s[1], item); executar(s[3], env, funcs)
        elif k == "funcao": funcs[s[1]] = (s[2], s[3], env)
        elif k == "retorne": raise Retorno(avaliar(s[1], env, funcs))
        elif k == "tentar":
            try: executar(s[1], env, funcs)
            except Retorno: raise
            except Exception as e:
                env.set("mensagem_erro", str(e)); executar(s[2], env, funcs)
        elif k == "importar":
            executar_import(fmt(avaliar(s[1], env, funcs)), env, funcs, "arvore")

def executar_import(caminho, env, funcs, motor):
    if not os.path.isabs(caminho):
        try: base = env.get("__dir__")
        except NameError: base = os.getcwd()
        caminho = os.path.join(base, caminho)
    caminho = os.path.abspath(caminho)
    if caminho in CTX.importados: return
    if not os.path.exists(caminho):
        raise FileNotFoundError(f"modulo nao encontrado: {caminho}")
    CTX.importados.add(caminho)
    with open(caminho, encoding="utf-8") as f: src = f.read()
    sub = Env(env)
    sub.set("__dir__", os.path.dirname(caminho))
    if motor == "vm":
        executar_codigo(compilar(Parser(lexer(src)).parse()), sub, funcs, eh_funcao=False)
    else:
        executar(Parser(lexer(src)).parse(), sub, funcs)
    for nome, valor in sub.vars.items():
        if nome != "__dir__": env.set(nome, valor)

# ================= v3.0: compilador para bytecode + VM =================

class Codigo:
    def __init__(self): self.instrs, self.linhas = [], []
    def emit(self, op, arg=None, linha=1):
        self.instrs.append((op, arg)); self.linhas.append(linha)
        return len(self.instrs) - 1
    def patch(self, pos, arg):
        op, _ = self.instrs[pos]; self.instrs[pos] = (op, arg)

def compilar(stmts):
    cod = Codigo()
    for s in stmts: compilar_stmt(s, cod)
    return cod

def compilar_expr(node, cod, linha):
    k = node[0]
    if k in ("num", "txt", "bool"): cod.emit("CONST", node[1], linha)
    elif k == "var": cod.emit("LOAD", node[1], linha)
    elif k == "neg":
        compilar_expr(node[1], cod, linha); cod.emit("NEG", None, linha)
    elif k == "nao":
        compilar_expr(node[1], cod, linha); cod.emit("NAO", None, linha)
    elif k == "bin":
        compilar_expr(node[2], cod, linha); compilar_expr(node[3], cod, linha)
        cod.emit("BINOP", node[1], linha)
    elif k == "e":
        compilar_expr(node[1], cod, linha)
        jf1 = cod.emit("JUMP_IF_FALSE", None, linha)
        compilar_expr(node[2], cod, linha)
        jf2 = cod.emit("JUMP_IF_FALSE", None, linha)
        cod.emit("CONST", True, linha)
        j = cod.emit("JUMP", None, linha)
        alvo = len(cod.instrs); cod.emit("CONST", False, linha)
        cod.patch(jf1, alvo); cod.patch(jf2, alvo); cod.patch(j, len(cod.instrs))
    elif k == "ou":
        compilar_expr(node[1], cod, linha)
        jt1 = cod.emit("JUMP_IF_TRUE", None, linha)
        compilar_expr(node[2], cod, linha)
        jt2 = cod.emit("JUMP_IF_TRUE", None, linha)
        cod.emit("CONST", False, linha)
        j = cod.emit("JUMP", None, linha)
        alvo = len(cod.instrs); cod.emit("CONST", True, linha)
        cod.patch(jt1, alvo); cod.patch(jt2, alvo); cod.patch(j, len(cod.instrs))
    elif k == "lista":
        for item in node[1]: compilar_expr(item, cod, linha)
        cod.emit("BUILD_LIST", len(node[1]), linha)
    elif k == "dicio":
        for _, v in node[1]: compilar_expr(v, cod, linha)
        cod.emit("BUILD_DICT", tuple(chave for chave, _ in node[1]), linha)
    elif k == "indice":
        compilar_expr(node[1], cod, linha); compilar_expr(node[2], cod, linha)
        cod.emit("INDEX", None, linha)
    elif k == "chama":
        for a in node[2]: compilar_expr(a, cod, linha)
        cod.emit("CALL", (node[1], len(node[2])), linha)
    else: raise ValueError(f"no nao compilavel: {k}")

def compilar_stmt(s, cod):
    linha = CTX.linha_de.get(id(s), 1)
    k = s[0]
    if k == "seja":
        compilar_expr(s[2], cod, linha); cod.emit("STORE", s[1], linha)
    elif k == "atribuir":
        compilar_expr(s[2], cod, linha); cod.emit("STORE_ATRIBUIR", s[1], linha)
    elif k == "atribuir_indice":
        alvo = s[1]
        compilar_expr(alvo[1], cod, linha); compilar_expr(alvo[2], cod, linha)
        compilar_expr(s[2], cod, linha); cod.emit("STORE_INDEX", None, linha)
    elif k == "mostre":
        compilar_expr(s[1], cod, linha); cod.emit("PRINT", None, linha)
    elif k == "expr":
        compilar_expr(s[1], cod, linha); cod.emit("POP", None, linha)
    elif k == "se":
        compilar_expr(s[1], cod, linha)
        jf = cod.emit("JUMP_IF_FALSE", None, linha)
        for x in s[2]: compilar_stmt(x, cod)
        if s[3]:
            j = cod.emit("JUMP", None, linha)
            cod.patch(jf, len(cod.instrs))
            for x in s[3]: compilar_stmt(x, cod)
            cod.patch(j, len(cod.instrs))
        else:
            cod.patch(jf, len(cod.instrs))
    elif k == "enquanto":
        inicio = len(cod.instrs)
        compilar_expr(s[1], cod, linha)
        jf = cod.emit("JUMP_IF_FALSE", None, linha)
        for x in s[2]: compilar_stmt(x, cod)
        cod.emit("JUMP", inicio, linha)
        cod.patch(jf, len(cod.instrs))
    elif k == "para":
        compilar_expr(s[2], cod, linha)
        cod.emit("ITER_NEW", None, linha)
        inicio = len(cod.instrs)
        nx = cod.emit("ITER_NEXT", [s[1], None], linha)
        for x in s[3]: compilar_stmt(x, cod)
        cod.emit("JUMP", inicio, linha)
        cod.instrs[nx][1][1] = len(cod.instrs)
    elif k == "funcao":
        sub = Codigo()
        for x in s[3]: compilar_stmt(x, sub)
        cod.emit("DEF_FUNC", (s[1], s[2], sub), linha)
    elif k == "retorne":
        compilar_expr(s[1], cod, linha); cod.emit("RET", None, linha)
    elif k == "tentar":
        st = cod.emit("SETUP_TRY", None, linha)
        for x in s[1]: compilar_stmt(x, cod)
        cod.emit("POP_TRY", None, linha)
        j = cod.emit("JUMP", None, linha)
        cod.patch(st, len(cod.instrs))
        for x in s[2]: compilar_stmt(x, cod)
        cod.patch(j, len(cod.instrs))
    elif k == "importar":
        compilar_expr(s[1], cod, linha); cod.emit("IMPORT", None, linha)
    else: raise ValueError(f"comando nao compilavel: {k}")

def aplicar_indice(base, idx):
    if isinstance(base, dict):
        if idx not in base: raise KeyError(f"chave nao encontrada: {idx}")
        return base[idx]
    if isinstance(base, str):
        if not isinstance(idx, int) or idx < 0 or idx >= len(base):
            raise IndexError(f"posicao invalida: {idx}")
        return base[idx]
    if not isinstance(idx, int) or idx < 0 or idx >= len(base):
        raise IndexError(f"posicao invalida: {idx}")
    return base[idx]

def executar_codigo(cod, env, funcs, eh_funcao, nome_funcao="<programa>"):
    stack, iters, trys = [], [], []
    pc = 0
    while pc < len(cod.instrs):
        CTX.contar_passo()
        op, arg = cod.instrs[pc]
        linha = cod.linhas[pc]
        pc += 1
        try:
            if op == "CONST": stack.append(arg)
            elif op == "LOAD": stack.append(env.get(arg))
            elif op == "STORE": env.set(arg, stack.pop())
            elif op == "STORE_ATRIBUIR": env.set_reassign(arg, stack.pop())
            elif op == "POP": stack.pop()
            elif op == "PRINT": print(fmt(stack.pop()))
            elif op == "BINOP":
                y = stack.pop(); x = stack.pop(); stack.append(aplicar_bin(arg, x, y))
            elif op == "NEG": stack.append(-stack.pop())
            elif op == "NAO": stack.append(not stack.pop())
            elif op == "JUMP": pc = arg
            elif op == "JUMP_IF_FALSE":
                if not stack.pop(): pc = arg
            elif op == "JUMP_IF_TRUE":
                if stack.pop(): pc = arg
            elif op == "BUILD_LIST":
                itens = stack[len(stack) - arg:] if arg else []
                if arg: del stack[len(stack) - arg:]
                stack.append(list(itens))
            elif op == "BUILD_DICT":
                n = len(arg)
                vals = stack[len(stack) - n:] if n else []
                if n: del stack[len(stack) - n:]
                stack.append(dict(zip(arg, vals)))
            elif op == "INDEX":
                idx = stack.pop(); base = stack.pop(); stack.append(aplicar_indice(base, idx))
            elif op == "STORE_INDEX":
                valor = stack.pop(); idx = stack.pop(); base = stack.pop()
                if isinstance(base, dict): base[idx] = valor
                elif isinstance(base, list) and isinstance(idx, int) and 0 <= idx < len(base): base[idx] = valor
                else: raise IndexError(f"posicao invalida: {idx}")
            elif op == "CALL":
                nome, argc = arg
                vals = stack[len(stack) - argc:] if argc else []
                if argc: del stack[len(stack) - argc:]
                stack.append(chamar_valores(nome, list(vals), env, funcs))
            elif op == "DEF_FUNC":
                nome, params, sub = arg
                funcs[nome] = ("__vm__", params, sub, env)
            elif op == "RET":
                valor = stack.pop()
                if eh_funcao: return valor
                raise Retorno(valor)
            elif op == "SETUP_TRY": trys.append((arg, len(stack)))
            elif op == "POP_TRY": trys.pop()
            elif op == "ITER_NEW": iters.append(iter(stack.pop()))
            elif op == "ITER_NEXT":
                nome_var, destino = arg
                try: valor = next(iters[-1])
                except StopIteration:
                    iters.pop(); pc = destino; continue
                env.set(nome_var, valor)
            elif op == "IMPORT":
                executar_import(fmt(stack.pop()), env, funcs, "vm")
            else: raise ValueError(f"instrucao desconhecida: {op}")
        except Retorno: raise
        except Exception as e:
            if trys:
                destino, tam = trys.pop()
                del stack[tam:]
                env.set("mensagem_erro", str(e) if isinstance(e, ErroPropria) else f"linha {linha}: {traduzir_erro(e)}")
                pc = destino
                continue
            if isinstance(e, ErroPropria):
                e.trilha.append((nome_funcao, linha))
                raise
            novo = ErroPropria(f"linha {linha}: {traduzir_erro(e)}")
            novo.trilha.append((nome_funcao, linha))
            raise novo
    return None

def rodar(src, env, funcs):
    executar(Parser(lexer(src)).parse(), env, funcs)

def rodar_vm(src, env, funcs):
    executar_codigo(compilar(Parser(lexer(src)).parse()), env, funcs, eh_funcao=False)

def repl():
    print(f"Propria v{VERSAO} - modo interativo. Digite 'sair' para encerrar.")
    env, funcs = Env(), {}
    while True:
        try: linha = input("propria> ")
        except (EOFError, KeyboardInterrupt): print(); break
        if linha.strip() in ("sair", ""): 
            if linha.strip() == "sair": break
            continue
        try: rodar(linha, env, funcs)
        except Retorno: print("Erro: 'retorne' fora de funcao")
        except Exception as e: print(f"Erro: {e}")

def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--versao":
        print(f"Propria {VERSAO}"); return
    novo_contexto()
    if len(sys.argv) < 2: repl(); return
    CTX.argumentos = sys.argv[2:]
    with open(sys.argv[1], encoding="utf-8") as f: src = f.read()
    env = Env(); env.set("__dir__", os.path.dirname(os.path.abspath(sys.argv[1])))
    try:
        if os.environ.get("PROPRIA_MOTOR") == "arvore": rodar(src, env, {})
        else: rodar_vm(src, env, {})
    except Retorno: print("Erro: 'retorne' fora de funcao"); sys.exit(1)
    except ErroPropria as e:
        print(f"Erro: {e}")
        for nome_f, ln in e.trilha[1:]:
            print(f"  chamado de {nome_f} (linha {ln})")
        sys.exit(1)
    except Exception as e: print(f"Erro: {traduzir_erro(e)}"); sys.exit(1)

if __name__ == "__main__": main()

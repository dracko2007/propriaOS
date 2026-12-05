#!/usr/bin/env python3
"""Compilador da Propria (Etapa 10 - linguagem 10.0, "Propria compilada").

Le um programa .propria, reaproveita o lexer/parser/AST do interpretador
(propria.py - a gramatica e uma so) e gera C, compilado com gcc para um
binario nativo. O modelo de valores, os escopos (seja x atribuicao), a
conversao para texto e as mensagens de erro seguem os motores atuais;
a biblioteca de runtime fica em compilado/runtime.c.

Uso: ./compilar programa.propria [-o saida] [--so-c arquivo.c]

Cobertura da v1: exatamente o nucleo que a suite oficial exercita
(ver SUPORTADOS em compilado/runtime.c). Builtins de GUI, rede e sistema
ficam SO no interpretador: usa-los aqui e erro de compilacao, nomeando
o builtin - nunca C quebrado em silencio.
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)

import propria  # lexer, Parser, AST - a gramatica oficial

VERSAO = "10.0"

# Builtins que existem nos interpretadores mas NAO na compilada v1.
RECUSADOS = {
    # sistema e rede (fases 4+)
    "sistema", "executar_cmd", "buscar", "requisicao",
    # GUI (motor 9.x, via Xlib - so no motor C interpretado)
    "janela", "rotulo", "botao", "mostrar", "fechar", "campo", "lista",
    "adicionar_item", "valor", "mudar_texto", "temporizador", "ao_enviar",
    "posicao", "imagem", "tela", "tema", "painel",
    # GUI v9.8 (porte Fluent, build118 - idem: so no motor C interpretado)
    "cartao", "barra_progresso", "mudar_progresso",
    # GUI v9.14 (build129, porte Luna - idem)
    "rotulo_cor", "botao_cor", "caixa", "gradiente", "caixa_arredondada",
    # GUI v9.9 (build119: clique direito da sessao - idem)
    "clique_botao",
    # GUI v9.10 (build125: arrasto na area_clique + medicao
    # real de texto - idem)
    "clique_x", "clique_y", "clique_tipo", "medir_texto",
    # GUI v9.13 (build126: selecao programatica da lista - idem)
    "selecionar_lista",
    # ponte com o kernel (motor 9.7, build112 - so no motor C
    # interpretado; a logica de hardware vive nas bibliotecas
    # .propria, nunca em codigo compilado)
    "abrir", "fechar_fd", "ler_bytes", "escrever_bytes", "ioctl",
    "ioctl_ref", "empacotar", "desempacotar", "poll", "soquete",
}

SUPORTADOS = {
    "leia", "tamanho", "adicionar", "contem", "juntar", "linhas",
    "salvar", "carregar", "dividir", "substituir", "maiusculas",
    "minusculas", "aparar", "comeca_com", "termina_com", "ordenar",
    "inverter", "soma", "maior", "menor", "texto", "numero",
    "para_json", "de_json", "sha256", "agora", "argumentos", "ambiente",
    "chaves", "valores", "tem_chave", "apagar", "remover",
}


class ErroCompilacao(Exception):
    pass


def escapar_c(texto):
    """Texto Python -> literal C entre aspas (bytes UTF-8, escapes octais)."""
    partes = ['"']
    for b in texto.encode("utf-8"):
        c = chr(b)
        if c == '"':
            partes.append('\\"')
        elif c == "\\":
            partes.append("\\\\")
        elif c == "\n":
            partes.append("\\n")
        elif c == "\t":
            partes.append("\\t")
        elif c == "\r":
            partes.append("\\r")
        elif 32 <= b < 127:
            partes.append(c)
        else:
            partes.append("\\%03o" % b)
    partes.append('"')
    return "".join(partes)


def analisar_fonte(src):
    """Devolve a lista de comandos (nos da AST) de um fonte Propria."""
    return propria.Parser(propria.lexer(src)).parse()


def linha_de(no):
    return propria.CTX.linha_de.get(id(no), 1)


class Expansor:
    """Expande 'importar' na compilacao (o interpretador faz em tempo de
    execucao; aqui o modulo entra no binario). Caminho tem de ser literal
    de texto - importar dinamico fica so no interpretador (v1).
    Devolve comandos anotados: (no, linha, arquivo)."""

    def __init__(self):
        self.importados = set()

    def expandir(self, stmts, diretorio, arquivo):
        saida = []
        for s in stmts:
            saida.extend(self.expandir_stmt(s, diretorio, arquivo))
        return saida

    def expandir_stmt(self, s, diretorio, arquivo):
        linha = linha_de(s)
        k = s[0]
        if k == "importar":
            expr = s[1]
            if expr[0] != "txt":
                raise ErroCompilacao(
                    f"{arquivo}: linha {linha}: importar com caminho dinamico "
                    "nao faz parte da Propria compilada v1 (so no interpretador)")
            caminho = os.path.abspath(os.path.join(diretorio, expr[1]))
            if caminho in self.importados:
                return []
            self.importados.add(caminho)
            if not os.path.exists(caminho):
                # Erro em tempo de execucao, igual ao interpretador:
                # capturavel por tentar/erro, com o caminho absoluto.
                return [(("erro_modulo", caminho), linha, arquivo)]
            with open(caminho, encoding="utf-8") as f:
                sub = analisar_fonte(f.read())
            return self.expandir(sub, os.path.dirname(caminho), caminho)
        # desce nos blocos para expandir importar aninhado
        if k == "se":
            return [(("se", s[1],
                      self._bloco(s[2], diretorio, arquivo),
                      self._bloco(s[3], diretorio, arquivo) if s[3] else None),
                     linha, arquivo)]
        if k == "enquanto":
            return [(("enquanto", s[1], self._bloco(s[2], diretorio, arquivo)), linha, arquivo)]
        if k == "para":
            return [(("para", s[1], s[2], self._bloco(s[3], diretorio, arquivo)), linha, arquivo)]
        if k == "funcao":
            return [(("funcao", s[1], s[2], self._bloco(s[3], diretorio, arquivo)), linha, arquivo)]
        if k == "tentar":
            return [(("tentar",
                      self._bloco(s[1], diretorio, arquivo),
                      self._bloco(s[2], diretorio, arquivo)), linha, arquivo)]
        return [(s, linha, arquivo)]

    def _bloco(self, stmts, diretorio, arquivo):
        if stmts is None:
            return None
        return self.expandir(stmts, diretorio, arquivo)


class Gerador:
    def __init__(self):
        self.linhas = []
        self.ntemp = 0
        self.funcoes = []          # (nome, params, corpo_anotado)
        self.func_idx = {}         # id(no funcao) -> indice
        self.nomes_funcoes = set()

    # ---------- utilidades ----------
    def temp(self):
        self.ntemp += 1
        return f"_t{self.ntemp}"

    def emit(self, txt, nivel=0):
        self.linhas.append("    " * nivel + txt)

    # ---------- coleta de funcoes ----------
    def coletar(self, anotados):
        for s, _linha, _arq in anotados:
            k = s[0]
            if k == "funcao":
                idx = len(self.funcoes)
                self.funcoes.append((s[1], s[2], s[3]))
                self.func_idx[id(s)] = idx
                self.nomes_funcoes.add(s[1])
                self.coletar(s[3])
            elif k == "se":
                self.coletar(s[2])
                if s[3]:
                    self.coletar(s[3])
            elif k in ("enquanto",):
                self.coletar(s[2])
            elif k == "para":
                self.coletar(s[3])
            elif k == "tentar":
                self.coletar(s[1])
                self.coletar(s[2])

    # ---------- verificacao de builtins ----------
    def verificar(self, anotados):
        for s, linha, arq in anotados:
            self.verificar_stmt(s, linha, arq)

    def verificar_stmt(self, s, linha, arq):
        k = s[0]
        def vexpr(e):
            if not isinstance(e, tuple):
                return
            if e[0] == "chama":
                nome = e[1]
                if nome in RECUSADOS:
                    raise ErroCompilacao(
                        f"{arq}: linha {linha}: o builtin '{nome}' nao faz parte "
                        "da Propria compilada v1 - ele fica so no interpretador "
                        "(ver a lista na ESPECIFICACAO, secao do compilador)")
                for a in e[2]:
                    vexpr(a)
                return
            for parte in e[1:]:
                if isinstance(parte, tuple):
                    vexpr(parte)
                elif isinstance(parte, list):
                    for item in parte:
                        if isinstance(item, tuple):
                            vexpr(item)
                        elif isinstance(item, list):
                            for sub in item:
                                if isinstance(sub, tuple):
                                    vexpr(sub)
        def vbloco(bloco):
            if bloco:
                for item in bloco:
                    self.verificar_stmt(item[0], item[1], item[2])
        if k in ("seja", "atribuir", "mostre", "retorne", "expr"):
            vexpr(s[-1] if k != "expr" else s[1])
            if k == "atribuir":
                vexpr(s[2])
        elif k == "atribuir_indice":
            vexpr(s[1]); vexpr(s[2])
        elif k == "se":
            vexpr(s[1]); vbloco(s[2]); vbloco(s[3])
        elif k == "enquanto":
            vexpr(s[1]); vbloco(s[2])
        elif k == "para":
            vexpr(s[2]); vbloco(s[3])
        elif k == "funcao":
            vbloco(s[3])
        elif k == "tentar":
            vbloco(s[1]); vbloco(s[2])
        elif k == "importar":
            vexpr(s[1])

    # ---------- expressoes (devolvem nome do temp com ref propria) ----------
    def expr(self, e, nivel):
        k = e[0]
        t = self.temp()
        if k == "num":
            v = e[1]
            if isinstance(v, float):
                self.emit(f"Valor *{t} = v_real({v!r});", nivel)
            elif -2**63 <= v < 2**63:
                self.emit(f"Valor *{t} = v_int({v}LL);", nivel)
            else:
                self.emit(f"Valor *{t} = v_big_de_texto(\"{v}\");", nivel)
            return t
        if k == "txt":
            self.emit(f"Valor *{t} = v_texto({escapar_c(e[1])});", nivel)
            return t
        if k == "bool":
            self.emit(f"Valor *{t} = v_bool({1 if e[1] else 0});", nivel)
            return t
        if k == "var":
            self.emit(f"Valor *{t} = env_obter(env, {escapar_c(e[1])});", nivel)
            return t
        if k == "neg":
            a = self.expr(e[1], nivel)
            self.emit(f"Valor *{t} = v_neg({a}); v_decref({a});", nivel)
            return t
        if k == "nao":
            a = self.expr(e[1], nivel)
            self.emit(f"Valor *{t} = v_nao({a}); v_decref({a});", nivel)
            return t
        if k in ("e", "ou"):
            a = self.expr(e[1], nivel)
            self.emit(f"Valor *{t} = NULL;", nivel)
            self.emit(f"{{ int _v = v_verdade({a}); v_decref({a});", nivel)
            cond = "_v" if k == "e" else "!_v"
            self.emit(f"if ({cond}) {{ Valor *_b = NULL; (void)_b;", nivel + 1)
            b = self.expr(e[2], nivel + 1)
            self.emit(f"{t} = v_bool(v_verdade({b})); v_decref({b});", nivel + 1)
            self.emit(f"}} else {t} = v_bool({0 if k == 'e' else 1});", nivel + 1)
            self.emit("}", nivel)
            return t
        if k == "bin":
            a = self.expr(e[2], nivel)
            b = self.expr(e[3], nivel)
            self.emit(f"Valor *{t} = v_binop(\"{e[1]}\", {a}, {b}); v_decref({a}); v_decref({b});", nivel)
            return t
        if k == "lista":
            self.emit(f"Valor *{t} = v_lista();", nivel)
            for item in e[1]:
                a = self.expr(item, nivel)
                self.emit(f"v_lista_adicionar({t}, {a}); v_decref({a});", nivel)
            return t
        if k == "dicio":
            self.emit(f"Valor *{t} = v_dicio();", nivel)
            for chave, valor in e[1]:
                kv = self.temp()
                self.emit(f"Valor *{kv} = v_texto({escapar_c(chave)});", nivel)
                a = self.expr(valor, nivel)
                self.emit(f"v_atribuir_indice({t}, {kv}, {a}); v_decref({kv}); v_decref({a});", nivel)
            return t
        if k == "indice":
            a = self.expr(e[1], nivel)
            b = self.expr(e[2], nivel)
            self.emit(f"Valor *{t} = v_indice({a}, {b}); v_decref({a}); v_decref({b});", nivel)
            return t
        if k == "chama":
            nome, args = e[1], e[2]
            temps = [self.expr(a, nivel) for a in args]
            arr = self.temp()
            if temps:
                lista = ", ".join(temps)
                self.emit(f"Valor *{arr}[] = {{ {lista} }};", nivel)
                arr_ref = arr
            else:
                arr_ref = "NULL"
            if nome in SUPORTADOS:
                chamada = f"builtin_chamar({escapar_c(nome)}, {arr_ref}, {len(temps)})"
            else:
                chamada = f"chamar_usuario({escapar_c(nome)}, {arr_ref}, {len(temps)})"
            self.emit(f"Valor *{t} = {chamada};", nivel)
            for a in temps:
                self.emit(f"v_decref({a});", nivel)
            return t
        raise ErroCompilacao(f"expressao nao suportada na compilada v1: {k}")

    # ---------- comandos ----------
    def stmts(self, anotados, nivel, em_funcao):
        for s, linha, _arq in anotados:
            self.stmt(s, linha, nivel, em_funcao)

    def stmt(self, s, linha, nivel, em_funcao):
        k = s[0]
        self.emit(f"linha_atual = {linha};", nivel)
        if k == "erro_modulo":
            self.emit(f"erro_fmt(\"modulo nao encontrado: %s\", {escapar_c(s[1])});", nivel)
        elif k == "seja":
            a = self.expr(s[2], nivel)
            self.emit(f"env_definir(env, {escapar_c(s[1])}, {a}); v_decref({a});", nivel)
        elif k == "atribuir":
            a = self.expr(s[2], nivel)
            self.emit(f"env_reatribuir(env, {escapar_c(s[1])}, {a}); v_decref({a});", nivel)
        elif k == "atribuir_indice":
            alvo = s[1]
            if alvo[0] != "indice":
                raise ErroCompilacao("alvo de atribuicao por indice nao suportado")
            b = self.expr(alvo[1], nivel)
            i = self.expr(alvo[2], nivel)
            a = self.expr(s[2], nivel)
            self.emit(f"v_atribuir_indice({b}, {i}, {a}); v_decref({b}); v_decref({i}); v_decref({a});", nivel)
        elif k == "mostre":
            a = self.expr(s[1], nivel)
            f = self.temp()
            self.emit(f"{{ char *{f} = v_fmt({a}); printf(\"%s\\n\", {f}); free({f}); v_decref({a}); }}", nivel)
        elif k == "expr":
            a = self.expr(s[1], nivel)
            self.emit(f"v_decref({a});", nivel)
        elif k == "se":
            c = self.expr(s[1], nivel)
            self.emit(f"{{ int _c = v_verdade({c}); v_decref({c});", nivel)
            self.emit("if (_c) {", nivel)
            self.stmts(s[2], nivel + 1, em_funcao)
            if s[3]:
                self.emit("} else {", nivel)
                self.stmts(s[3], nivel + 1, em_funcao)
            self.emit("} }", nivel)
        elif k == "enquanto":
            self.emit("for (;;) {", nivel)
            self.emit(f"linha_atual = {linha};", nivel + 1)
            c = self.expr(s[1], nivel + 1)
            self.emit(f"{{ int _c = v_verdade({c}); v_decref({c}); if (!_c) break; }}", nivel + 1)
            self.stmts(s[2], nivel + 1, em_funcao)
            self.emit("}", nivel)
        elif k == "para":
            col = self.expr(s[2], nivel)
            it = self.temp()
            self.emit(f"{{ Iter *{it} = iter_novo({col}); v_decref({col});", nivel)
            self.emit(f"Valor *_item; while ((_item = iter_proximo({it})) != NULL) {{", nivel)
            self.emit(f"env_definir(env, {escapar_c(s[1])}, _item); v_decref(_item);", nivel + 1)
            self.stmts(s[3], nivel + 1, em_funcao)
            self.emit("}", nivel)
            self.emit(f"iter_liberar({it}); }}", nivel)
        elif k == "funcao":
            idx = self.func_idx[id(s)]
            self.emit(f"registrar_funcao({escapar_c(s[1])}, {idx}, env, {len(s[2])});", nivel)
        elif k == "retorne":
            a = self.expr(s[1], nivel)
            if em_funcao:
                self.emit(f"{{ Valor *_r = {a}; try_topo = _try_save; env_decref(env); return _r; }}", nivel)
            else:
                self.emit(f"v_decref({a}); erro_fatal_sem_linha(\"'retorne' fora de funcao\");", nivel)
        elif k == "tentar":
            self.emit("{ TryFrame _tf; _tf.ant = try_topo; try_topo = &_tf;", nivel)
            self.emit("if (setjmp(_tf.jb) == 0) {", nivel)
            self.stmts(s[1], nivel + 1, em_funcao)
            self.emit("try_topo = _tf.ant;", nivel + 1)
            self.emit("} else {", nivel)
            self.emit("try_topo = _tf.ant;", nivel + 1)
            m = self.temp()
            self.emit(f"{{ Valor *{m} = v_texto(erro_msg); env_definir(env, \"mensagem_erro\", {m}); v_decref({m}); }}", nivel + 1)
            self.stmts(s[2], nivel + 1, em_funcao)
            self.emit("} }", nivel)
        elif k == "importar":
            raise ErroCompilacao("importar nao expandido (erro interno do compilador)")
        else:
            raise ErroCompilacao(f"comando nao suportado na compilada v1: {k}")

    # ---------- programa inteiro ----------
    def gerar(self, anotados):
        self.coletar(anotados)
        self.verificar(anotados)
        out = []
        out.append("/* Gerado pelo compilador da Propria 10.0 - nao editar. */")
        out.append('#include "runtime.h"')
        out.append("#include <stdio.h>")
        out.append("#include <stdlib.h>")
        out.append("")
        # corpos das funcoes
        for idx, (nome, params, corpo) in enumerate(self.funcoes):
            self.linhas = []
            self.ntemp = 0
            self.emit(f"static Valor *fn_{idx}(Env *defenv, Valor **args, int nargs) {{", 0)
            self.emit("(void)nargs;", 1)
            self.emit("TryFrame *_try_save = try_topo;", 1)
            self.emit("Env *env = env_novo(defenv);", 1)
            for i, p in enumerate(params):
                self.emit(f"env_definir(env, {escapar_c(p)}, args[{i}]);", 1)
            self.stmts(corpo, 1, em_funcao=True)
            self.emit("try_topo = _try_save;", 1)
            self.emit("env_decref(env);", 1)
            self.emit("return v_nulo();", 1)
            self.emit("}", 0)
            out.extend(self.linhas)
            out.append("")
        # despachante
        out.append("Valor *despachar_funcao(int idx, Env *defenv, Valor **args, int nargs) {")
        out.append("    switch (idx) {")
        for idx in range(len(self.funcoes)):
            out.append(f"        case {idx}: return fn_{idx}(defenv, args, nargs);")
        out.append("    }")
        out.append("    return v_nulo();")
        out.append("}")
        out.append("")
        # principal
        self.linhas = []
        self.ntemp = 0
        self.emit("int main(int argc, char **argv) {", 0)
        self.emit("rt_init(argc, argv);", 1)
        self.emit("Env *env = env_novo(NULL);", 1)
        self.stmts(anotados, 1, em_funcao=False)
        self.emit("env_decref(env);", 1)
        self.emit("return 0;", 1)
        self.emit("}", 0)
        out.extend(self.linhas)
        return "\n".join(out) + "\n"


def compilar_programa(caminho_fonte):
    """Le, analisa, expande e gera o C. Devolve (codigo_c, nome_base)."""
    caminho_fonte = os.path.abspath(caminho_fonte)
    with open(caminho_fonte, encoding="utf-8") as f:
        src = f.read()
    propria.novo_contexto()
    stmts = analisar_fonte(src)
    expansor = Expansor()
    expansor.importados.add(caminho_fonte)
    anotados = expansor.expandir(stmts, os.path.dirname(caminho_fonte), caminho_fonte)
    gerador = Gerador()
    codigo = gerador.gerar(anotados)
    base = os.path.splitext(os.path.basename(caminho_fonte))[0]
    return codigo, base


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--ajuda"):
        print(__doc__)
        return 0
    fonte = args[0]
    saida = None
    so_c = None
    i = 1
    while i < len(args):
        if args[i] == "-o" and i + 1 < len(args):
            saida = args[i + 1]; i += 2
        elif args[i] == "--so-c" and i + 1 < len(args):
            so_c = args[i + 1]; i += 2
        else:
            print(f"Erro de compilacao: argumento nao reconhecido: {args[i]}")
            return 1
    if not os.path.exists(fonte):
        print(f"Erro de compilacao: arquivo nao encontrado: {fonte}")
        return 1
    try:
        codigo, base = compilar_programa(fonte)
    except ErroCompilacao as e:
        print(f"Erro de compilacao: {e}")
        return 1
    except SyntaxError as e:
        print(f"Erro de compilacao: {e}")
        return 1
    if saida is None:
        saida = os.path.join(os.getcwd(), base)
    caminho_c = so_c
    temporario = False
    if caminho_c is None:
        import tempfile
        fd, caminho_c = tempfile.mkstemp(suffix=".c", prefix="propria-compilado-")
        os.close(fd)
        temporario = True
    with open(caminho_c, "w", encoding="utf-8") as f:
        f.write(codigo)
    if so_c:
        print(f"C gerado em {so_c}")
        return 0
    runtime_c = os.path.join(RAIZ, "compilado", "runtime.c")
    comando = ["gcc", "-O2", "-I", os.path.join(RAIZ, "compilado"),
               caminho_c, runtime_c, "-o", saida, "-lcrypto", "-lm"]
    r = subprocess.run(comando, capture_output=True, text=True)
    if temporario:
        os.unlink(caminho_c)
    if r.returncode != 0:
        print("Erro de compilacao: o gcc falhou:")
        print(r.stderr)
        return 1
    print(f"Compilado: {fonte} -> {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

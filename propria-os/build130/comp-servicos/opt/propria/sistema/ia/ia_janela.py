#!/usr/bin/env python3
# ia_janela.py - Propria OS (build124, Frente 2): ajudante X11
# da conversa da IA, no mesmo padrao do barra_strut.py (ctypes
# sobre a libX11, so a biblioteca padrao).
#
# O motor nao expoe nem o tamanho atual da janela nem a area
# de transferencia - e o dono pediu as duas coisas: a conversa
# acompanhando o tamanho da janela (maximizar/arrastar a borda
# de verdade) e COPIAR a conversa (ele precisou tirar varios
# prints para mostrar um codigo que a IA gerou). Este ajudante
# cobre os dois lados:
#
#   ia_janela.py tamanho "<titulo>"
#       imprime "LARG ALT X Y" da janela-cliente com esse
#       titulo (busca recursiva na arvore, como o strut: a
#       janela mora dentro do quadro do IceWM), ou "0 0 0 0".
#       X/Y sao a posicao absoluta (XTranslateCoords p/ a raiz).
#   ia_janela.py copiar <arquivo>
#       le o arquivo e vira o DONO da selecao CLIPBOARD (e da
#       PRIMARY) com esse texto. Selecao X so vive enquanto o
#       dono vive: o processo se desdobra (o pai sai na hora,
#       para quem chamou nao travar) e o filho serve os pedidos
#       de colagem por ate 10 minutos, ou ate outro programa
#       copiar outra coisa.
#   ia_janela.py colar
#       imprime o texto atual da CLIPBOARD (a verificacao do
#       aceite usa; tambem serve de diagnostico).
#
# build125 (a rodada da tela da conversa):
#   ia_janela.py tamanho "<titulo>"
#       ganha um QUINTO campo: 1 se a janela esta MAXIMIZADA
#       (o _NET_WM_STATE dela), 0 se nao. O app guarda o
#       estado e o restaura a cada remontagem - antes,
#       QUALQUER remontagem (inclusive a do botao Copiar)
#       tirava a janela do maximizado, queixa do dono.
#   ia_janela.py maximizar "<titulo>"
#       espera a janela (re)nascer e ficar visivel e pede a
#       maximizacao ao gerenciador (mensagem EWMH
#       _NET_WM_STATE para a raiz - o caminho do wmctrl).
#       Quem chama e o app, destacado, logo apos remontar
#       uma janela que estava maximizada.
#   ia_janela.py banda "<titulo>" <arquivo>
#       segue o arquivo da banda elastica da SELECAO por
#       arrasto: o app grava "x y larg alt" (coordenadas da
#       janela) a cada movimento do arrasto e este ajudante
#       desenha o contorno na janela do app com XOR (apaga
#       redesenhando o mesmo contorno); "limpar" apaga,
#       "sair" apaga e encerra. O motor nao redesenha o app
#       durante o arrasto (a janela morreria no meio do
#       gesto) - a banda e o retorno visual ao vivo, e o
#       destaque definitivo o app pinta ao soltar.
#
# Falhar aqui nunca pode derrubar a conversa: qualquer erro
# sai em silencio com codigo != 0 (copiar) ou "0 0 0 0"
# (tamanho), e o app segue sem a funcao.

import ctypes
import os
import sys
import time

X = ctypes.CDLL("libX11.so.6")

XA_ATOM = 4
XA_STRING = 31

X.XOpenDisplay.restype = ctypes.c_void_p
X.XInternAtom.restype = ctypes.c_ulong
X.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                         ctypes.POINTER(ctypes.c_void_p)]
X.XGetWindowProperty.argtypes = [
    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
    ctypes.c_long, ctypes.c_int, ctypes.c_ulong,
    ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
    ctypes.POINTER(ctypes.c_void_p)]


class XWindowAttributes(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int),
                ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int),
                ("depth", ctypes.c_uint), ("visual", ctypes.c_void_p),
                ("root", ctypes.c_ulong), ("class_", ctypes.c_int),
                ("bit_gravity", ctypes.c_int), ("win_gravity", ctypes.c_int),
                ("backing_store", ctypes.c_ulong),
                ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong),
                ("save_under", ctypes.c_int),
                ("colormap", ctypes.c_ulong),
                ("map_installed", ctypes.c_int),
                ("map_state", ctypes.c_int),
                ("all_event_masks", ctypes.c_long),
                ("your_event_mask", ctypes.c_long),
                ("do_not_propagate_mask", ctypes.c_long),
                ("override_redirect", ctypes.c_int),
                ("screen", ctypes.c_void_p)]


class XSelectionEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong),
                ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p),
                ("requestor", ctypes.c_ulong),
                ("selection", ctypes.c_ulong),
                ("target", ctypes.c_ulong),
                ("property", ctypes.c_ulong),
                ("time", ctypes.c_ulong)]


class XSelectionRequestEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong),
                ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p),
                ("owner", ctypes.c_ulong),
                ("requestor", ctypes.c_ulong),
                ("selection", ctypes.c_ulong),
                ("target", ctypes.c_ulong),
                ("property", ctypes.c_ulong),
                ("time", ctypes.c_ulong)]


SELECTION_CLEAR = 29
SELECTION_REQUEST = 30
SELECTION_NOTIFY = 31


def _nome(dpy, win):
    nome = ctypes.c_void_p()
    try:
        if X.XFetchName(dpy, ctypes.c_ulong(win), ctypes.byref(nome)) and nome:
            txt = ctypes.cast(nome, ctypes.c_char_p).value
            X.XFree(nome)
            return txt or b""
    except Exception:
        pass
    return b""


def _procurar(dpy, win, titulo, profundidade, melhor):
    # Recursivo: a janela do app e neta da raiz (quadro do WM).
    # ATENCAO (aceite build124): o QUADRO do IceWM carrega o
    # MESMO titulo da janela-cliente - pegar o primeiro match
    # devolvia a geometria do quadro (cliente + bordas) e o
    # app remontava sempre um pouco maior, em laco. Vale a
    # janela MAIS FUNDA com o titulo (a cliente, filha do
    # quadro).
    if profundidade > 6:
        return
    if _nome(dpy, win) == titulo:
        if melhor[0] is None or profundidade > melhor[1]:
            melhor[0] = win
            melhor[1] = profundidade
    r_ret = ctypes.c_ulong()
    p_ret = ctypes.c_ulong()
    filhos = ctypes.c_void_p()
    n = ctypes.c_uint()
    if not X.XQueryTree(dpy, ctypes.c_ulong(win), ctypes.byref(r_ret),
                        ctypes.byref(p_ret), ctypes.byref(filhos),
                        ctypes.byref(n)):
        return
    if filhos and n.value:
        arr = ctypes.cast(filhos, ctypes.POINTER(ctypes.c_ulong * n.value))
        for f in arr.contents:
            _procurar(dpy, f, titulo, profundidade + 1, melhor)
        X.XFree(filhos)


def _abrir():
    dpy = X.XOpenDisplay(None)
    if not dpy:
        return None
    return ctypes.c_void_p(dpy)


def _estado_max(dpy, win):
    # 1 se o _NET_WM_STATE da janela tem MAXIMIZADA nos dois
    # eixos. O IceWM grava o estado na janela-cliente; se ela
    # nao tiver a propriedade, tenta o pai (o quadro).
    a_estado = X.XInternAtom(dpy, b"_NET_WM_STATE", True)
    a_horz = X.XInternAtom(dpy, b"_NET_WM_STATE_MAXIMIZED_HORZ", True)
    a_vert = X.XInternAtom(dpy, b"_NET_WM_STATE_MAXIMIZED_VERT", True)
    if not a_estado or not a_horz or not a_vert:
        return 0
    alvo = win
    for _ in range(2):
        at = ctypes.c_ulong()
        af = ctypes.c_int()
        n = ctypes.c_ulong()
        dep = ctypes.c_ulong()
        dados = ctypes.c_void_p()
        r = X.XGetWindowProperty(dpy, ctypes.c_ulong(alvo),
                                 ctypes.c_ulong(a_estado), 0, 64, 0,
                                 ctypes.c_ulong(XA_ATOM), ctypes.byref(at),
                                 ctypes.byref(af), ctypes.byref(n),
                                 ctypes.byref(dep), ctypes.byref(dados))
        if r == 0 and dados and n.value:
            atomos = ctypes.cast(dados, ctypes.POINTER(
                ctypes.c_ulong * n.value)).contents
            vals = [atomos[i] for i in range(n.value)]
            X.XFree(dados)
            return 1 if (a_horz in vals and a_vert in vals) else 0
        if dados:
            X.XFree(dados)
        # sobe para o pai e tenta de novo
        r_ret = ctypes.c_ulong()
        p_ret = ctypes.c_ulong()
        filhos = ctypes.c_void_p()
        nn = ctypes.c_uint()
        if not X.XQueryTree(dpy, ctypes.c_ulong(alvo), ctypes.byref(r_ret),
                            ctypes.byref(p_ret), ctypes.byref(filhos),
                            ctypes.byref(nn)):
            return 0
        if filhos:
            X.XFree(filhos)
        if not p_ret.value or p_ret.value == alvo:
            return 0
        alvo = p_ret.value
    return 0


def _achar(dpy, titulo):
    raiz = X.XDefaultRootWindow(dpy)
    melhor = [None, -1]
    _procurar(dpy, raiz, titulo.encode("utf-8"), 0, melhor)
    return melhor[0]


def cmd_tamanho(titulo):
    dpy = _abrir()
    if not dpy:
        print("0 0 0 0 0")
        return 0
    raiz = X.XDefaultRootWindow(dpy)
    alvo = _achar(dpy, titulo)
    if not alvo:
        print("0 0 0 0 0")
        return 0
    attrs = XWindowAttributes()
    if not X.XGetWindowAttributes(dpy, ctypes.c_ulong(alvo),
                                  ctypes.byref(attrs)):
        print("0 0 0 0 0")
        return 0
    rx = ctypes.c_int(0)
    ry = ctypes.c_int(0)
    filho = ctypes.c_ulong(0)
    # O simbolo da libX11 e XTranslateCoordinates (com
    # "inates"): a primeira versao chamava XTranslateCoords,
    # que nao existe - o ajudante morria em silencio e o
    # redimensionamento nunca acontecia (achado do aceite).
    X.XTranslateCoordinates(dpy, ctypes.c_ulong(alvo),
                            ctypes.c_ulong(raiz),
                            0, 0, ctypes.byref(rx), ctypes.byref(ry),
                            ctypes.byref(filho))
    print("%d %d %d %d %d" % (attrs.width, attrs.height, rx.value,
                             ry.value, _estado_max(dpy, alvo)))
    return 0


class XClientMessageEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong),
                ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p),
                ("window", ctypes.c_ulong),
                ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int),
                ("data", ctypes.c_ulong * 5)]


def cmd_maximizar(titulo):
    # Espera a janela (re)nascer VISIVEL (o app remonta a
    # janela a cada acao; a mensagem so vale depois que o
    # gerenciador a adotou) e pede a maximizacao pelo caminho
    # EWMH: ClientMessage _NET_WM_STATE (ADD, HORZ+VERT)
    # para a raiz, como o wmctrl faz.
    dpy = _abrir()
    if not dpy:
        return 1
    raiz = X.XDefaultRootWindow(dpy)
    a_estado = X.XInternAtom(dpy, b"_NET_WM_STATE", False)
    a_horz = X.XInternAtom(dpy, b"_NET_WM_STATE_MAXIMIZED_HORZ", False)
    a_vert = X.XInternAtom(dpy, b"_NET_WM_STATE_MAXIMIZED_VERT", False)
    alvo = None
    fim = time.time() + 3.0
    while time.time() < fim:
        cand = _achar(dpy, titulo)
        if cand:
            attrs = XWindowAttributes()
            if X.XGetWindowAttributes(dpy, ctypes.c_ulong(cand),
                                      ctypes.byref(attrs)) \
                    and attrs.map_state == 2:  # IsViewable
                alvo = cand
                break
        time.sleep(0.1)
    if not alvo:
        return 1
    for _ in range(2):
        ev = XClientMessageEvent()
        ev.type = 33  # ClientMessage
        ev.display = dpy
        ev.window = ctypes.c_ulong(alvo)
        ev.message_type = ctypes.c_ulong(a_estado)
        ev.format = 32
        ev.data[0] = 1  # _NET_WM_STATE_ADD
        ev.data[1] = a_horz
        ev.data[2] = a_vert
        ev.data[3] = 1  # fonte: aplicacao
        ev.data[4] = 0
        # SubstructureRedirectMask | SubstructureNotifyMask
        X.XSendEvent(dpy, ctypes.c_ulong(raiz), 0,
                     (1 << 20) | (1 << 19), ctypes.byref(ev))
        X.XFlush(dpy)
        time.sleep(0.25)
        if _estado_max(dpy, alvo):
            return 0
    return 0


def cmd_levantar(titulo):
    # build125: traz a janela para a frente e desminimiza,
    # pelo caminho EWMH (_NET_ACTIVE_WINDOW para a raiz) -
    # o mesmo gesto que um clique na lista de janelas faz.
    # Serve de apoio (testes, scripts) sem depender do
    # painel de janelas do desktop.
    dpy = _abrir()
    if not dpy:
        return 1
    raiz = X.XDefaultRootWindow(dpy)
    alvo = _achar(dpy, titulo)
    if not alvo:
        return 1
    a_ativa = X.XInternAtom(dpy, b"_NET_ACTIVE_WINDOW", False)
    ev = XClientMessageEvent()
    ev.type = 33  # ClientMessage
    ev.display = dpy
    ev.window = ctypes.c_ulong(alvo)
    ev.message_type = ctypes.c_ulong(a_ativa)
    ev.format = 32
    ev.data[0] = 1  # fonte: aplicacao
    ev.data[1] = 0  # timestamp (CurrentTime)
    ev.data[2] = 0  # janela ativa atual (nenhuma)
    X.XSendEvent(dpy, ctypes.c_ulong(raiz), 0,
                 (1 << 20) | (1 << 19), ctypes.byref(ev))
    X.XMapRaised(dpy, ctypes.c_ulong(alvo))
    X.XFlush(dpy)
    return 0


XA_ATOM = 4  # o atomo pre-definido XA_ATOM da libX11

_tipo_erro_x = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p,
                                ctypes.c_void_p)


def _erro_x(d, e):
    return 0


# guardado em nivel de modulo: o ctypes precisa do objeto
# vivo enquanto o handler estiver instalado
_CB_ERRO_X = _tipo_erro_x(_erro_x)


def cmd_banda(titulo, arquivo):
    # A banda elastica da selecao por arrasto (ver o cabecalho
    # do arquivo). build127 (Frente 9): os retangulos cheios
    # (formato v2) sao desenhados com GXcopy no ambar do app e
    # REPINTADOS a cada volta do laco - o XOR da build126 era
    # apagado pelas repinturas do motor durante o arrasto e
    # nunca voltava (o laco so desenhava na mudanca do
    # arquivo). O contorno v1 segue em XOR (desenhar de novo
    # apaga). Se a janela renascer (o app remonta ao soltar),
    # o desenho velho morre com ela - basta esquecer o desenho
    # quando o id da janela muda. O handler de erro X vira
    # "engolir tudo": a banda nunca pode derrubar a sessao por
    # um erro transitorio (janela morrendo no meio do desenho).
    dpy = _abrir()
    if not dpy:
        return 1
    X.XSetErrorHandler(_CB_ERRO_X)
    # build126 (Frente 3): o estado vira [janela, modo, dados] -
    # modo "preenchidos": dados = LISTA de retangulos cheios
    # (o formato v2 do app: um por linha da selecao, para o
    # destaque aparecer DURANTE o arrasto); modo "contorno":
    # dados = um retangulo so (o formato v1, mantido).
    desenhado = [None, None, None]

    def _gc_xor(win):
        gc = X.XCreateGC(dpy, ctypes.c_ulong(win), 0, None)
        # GXxor = 6; a cor e um pixel claro qualquer (o XOR
        # inverte o que esta embaixo, escuro ou claro).
        X.XSetFunction(dpy, gc, 6)
        X.XSetForeground(dpy, gc, 0xFFFFFF)
        return gc

    def _gc_copia(win):
        # build127 (Frente 9): GXcopy = 3 com o ambar da
        # selecao do app (0x7A6414, o mesmo que desenhar_visao
        # pinta ao soltar). O modo XOR antigo NAO aparecia
        # durante o arrasto: o motor repinta a janela a cada
        # evento do arrasto e apagava o preenchimento XOR em
        # milissegundos - e o laco so desenhava quando o
        # arquivo MUDava, entao o destaque nunca voltava (o
        # dono: "a selecao so aparece quando solto o mouse").
        # Com copia simples + repintura a cada volta do laco
        # (ver abaixo), o ambar sobrevive ao arrasto.
        gc = X.XCreateGC(dpy, ctypes.c_ulong(win), 0, None)
        X.XSetFunction(dpy, gc, 3)
        X.XSetForeground(dpy, gc, 0x7A6414)
        return gc

    def _ret(win, ret):
        gc = _gc_xor(win)
        X.XSetLineAttributes(dpy, gc, 2, 0, 0, 0)
        x, y, l, a = ret
        X.XDrawRectangle(dpy, ctypes.c_ulong(win), gc, x, y, l, a)
        if l > 6 and a > 6:
            X.XDrawRectangle(dpy, ctypes.c_ulong(win), gc,
                             x + 3, y + 3, l - 6, a - 6)
        X.XFreeGC(dpy, gc)
        X.XFlush(dpy)

    def _preencher(win, ret):
        gc = _gc_copia(win)
        x, y, l, a = ret
        X.XFillRectangle(dpy, ctypes.c_ulong(win), gc, x, y, l, a)
        X.XFreeGC(dpy, gc)
        X.XFlush(dpy)

    def _desenhar(win, modo, dados):
        if modo == "preenchidos":
            for ret in dados:
                _preencher(win, ret)
        elif dados is not None:
            _ret(win, dados)

    def _apagar():
        if desenhado[0] and desenhado[1]:
            atual = _achar(dpy, titulo)
            if atual == desenhado[0]:
                try:
                    if desenhado[1] == "preenchidos":
                        # copia nao desfaz com XOR: pede ao X
                        # para expor os retangulos - o motor
                        # repinta o texto dele por cima.
                        for ret in desenhado[2] or []:
                            x, y, l, a = ret
                            X.XClearArea(dpy, ctypes.c_ulong(atual),
                                         x, y, l, a, 1)
                        X.XFlush(dpy)
                    else:
                        _desenhar(atual, desenhado[1], desenhado[2])
                except Exception:
                    pass
            desenhado[0] = None
            desenhado[1] = None
            desenhado[2] = None

    inicio = time.time()
    while time.time() - inicio < 4 * 3600:
        try:
            with open(arquivo, encoding="utf-8") as f:
                conteudo = f.read().strip()
        except OSError:
            conteudo = ""
        if conteudo == "sair":
            _apagar()
            return 0
        if conteudo == "" or conteudo == "limpar":
            _apagar()
            time.sleep(0.05)
            continue
        # build126 (Frente 3): dois formatos - o v2
        # ("retangulos" + uma linha por retangulo) e o v1
        # (um retangulo so, o contorno duplo de sempre).
        modo = None
        dados = None
        if conteudo.startswith("retangulos"):
            rects = []
            for linha in conteudo.splitlines()[1:]:
                p = linha.split()
                if len(p) == 4:
                    try:
                        rects.append(tuple(int(v) for v in p))
                    except ValueError:
                        pass
            if rects:
                modo = "preenchidos"
                dados = rects
        else:
            partes = conteudo.split()
            if len(partes) == 4:
                try:
                    dados = tuple(int(p) for p in partes)
                    modo = "contorno"
                except ValueError:
                    dados = None
        if modo is None:
            time.sleep(0.05)
            continue
        alvo = _achar(dpy, titulo)
        if not alvo:
            time.sleep(0.05)
            continue
        if desenhado[0] is not None and desenhado[0] != alvo:
            # a janela renasceu: o desenho antigo morreu nela
            desenhado[0] = None
            desenhado[1] = None
            desenhado[2] = None
        if desenhado[1] != modo or desenhado[2] != dados or desenhado[0] != alvo:
            _apagar()
            try:
                _desenhar(alvo, modo, dados)
                desenhado[0] = alvo
                desenhado[1] = modo
                desenhado[2] = dados
            except Exception:
                desenhado[0] = None
                desenhado[1] = None
                desenhado[2] = None
        elif modo == "preenchidos":
            # build127 (Frente 9): sem mudanca no arquivo, o
            # motor pode ter repintado a janela por cima do
            # ambar (ele repinta a cada evento do arrasto) -
            # repinta os mesmos retangulos a cada volta, para
            # o destaque DURAR enquanto o arquivo manda.
            try:
                _desenhar(alvo, modo, dados)
            except Exception:
                pass
        time.sleep(0.04)
    _apagar()
    return 0


def _janela_oculta(dpy):
    raiz = X.XDefaultRootWindow(dpy)
    return X.XCreateSimpleWindow(dpy, ctypes.c_ulong(raiz), 0, 0, 1, 1, 0, 0, 0)


def cmd_copiar(arquivo):
    try:
        with open(arquivo, "rb") as f:
            dados = f.read()
    except OSError:
        return 1
    dpy = _abrir()
    if not dpy:
        return 1
    # Desdobra: o pai devolve o controle na hora; o filho fica
    # dono da selecao servindo colagens (e o pai nao segura o
    # executar_cmd de quem chamou).
    pid = os.fork()
    if pid > 0:
        return 0
    try:
        os.setsid()
        devnull = os.open("/dev/null", os.O_RDONLY)
        os.dup2(devnull, 0)
        devnullw = os.open("/dev/null", os.O_WRONLY)
        os.dup2(devnullw, 1)
        os.dup2(devnullw, 2)
        _servir_selecao(dpy, dados)
    except Exception:
        pass
    os._exit(0)


def _servir_selecao(dpy, dados):
    a_clip = X.XInternAtom(dpy, b"CLIPBOARD", False)
    a_prim = X.XInternAtom(dpy, b"PRIMARY", False)
    a_utf8 = X.XInternAtom(dpy, b"UTF8_STRING", False)
    a_text = X.XInternAtom(dpy, b"TEXT", False)
    a_targets = X.XInternAtom(dpy, b"TARGETS", False)
    win = _janela_oculta(dpy)
    agora = 0  # CurrentTime
    X.XSetSelectionOwner(dpy, ctypes.c_ulong(a_clip), ctypes.c_ulong(win), agora)
    X.XSetSelectionOwner(dpy, ctypes.c_ulong(a_prim), ctypes.c_ulong(win), agora)
    if X.XGetSelectionOwner(dpy, ctypes.c_ulong(a_clip)) != win:
        return
    X.XFlush(dpy)
    inicio = time.time()
    evbuf = ctypes.create_string_buffer(256)
    while time.time() - inicio < 600:
        while X.XPending(dpy):
            X.XNextEvent(dpy, evbuf)
            tipo = ctypes.cast(evbuf, ctypes.POINTER(ctypes.c_int)).contents.value
            if tipo == SELECTION_CLEAR:
                return
            if tipo != SELECTION_REQUEST:
                continue
            req = ctypes.cast(evbuf, ctypes.POINTER(
                XSelectionRequestEvent)).contents
            resp = XSelectionEvent()
            resp.type = SELECTION_NOTIFY
            resp.requestor = req.requestor
            resp.selection = req.selection
            resp.target = req.target
            resp.time = req.time
            prop = req.property
            if prop == 0:
                prop = req.target
            resp.property = 0
            if req.target in (a_utf8, XA_STRING, a_text):
                X.XChangeProperty(dpy, ctypes.c_ulong(req.requestor),
                                  ctypes.c_ulong(prop),
                                  ctypes.c_ulong(req.target), 8, 0,
                                  dados, len(dados))
                resp.property = prop
            elif req.target == a_targets:
                alvos = (ctypes.c_ulong * 4)(a_targets, a_utf8,
                                             XA_STRING, a_text)
                X.XChangeProperty(dpy, ctypes.c_ulong(req.requestor),
                                  ctypes.c_ulong(prop),
                                  ctypes.c_ulong(XA_ATOM), 32, 0,
                                  alvos, 4)
                resp.property = prop
            X.XSendEvent(dpy, ctypes.c_ulong(req.requestor), 0, 0,
                         ctypes.byref(resp))
            X.XFlush(dpy)
        # Espera curta entre varreduras (sem busy loop).
        # A primeira versao usava ConnectionNumber() - que e
        # uma MACRO do Xlib, nao um simbolo: o dono da selecao
        # morria aqui e ninguem respondia aos pedidos de
        # colagem (achado do aceite build124).
        time.sleep(0.05)


def cmd_colar():
    dpy = _abrir()
    if not dpy:
        return 1
    a_clip = X.XInternAtom(dpy, b"CLIPBOARD", False)
    a_utf8 = X.XInternAtom(dpy, b"UTF8_STRING", False)
    a_prop = X.XInternAtom(dpy, b"PROPRIA_COLAR", False)
    win = _janela_oculta(dpy)
    X.XConvertSelection(dpy, ctypes.c_ulong(a_clip), ctypes.c_ulong(a_utf8),
                        ctypes.c_ulong(a_prop), ctypes.c_ulong(win), 0)
    X.XFlush(dpy)
    evbuf = ctypes.create_string_buffer(256)
    fim = time.time() + 5
    while time.time() < fim:
        if not X.XPending(dpy):
            time.sleep(0.05)
            continue
        X.XNextEvent(dpy, evbuf)
        tipo = ctypes.cast(evbuf, ctypes.POINTER(ctypes.c_int)).contents.value
        if tipo != SELECTION_NOTIFY:
            continue
        ev = ctypes.cast(evbuf, ctypes.POINTER(XSelectionEvent)).contents
        if ev.property == 0:
            return 1
        at = ctypes.c_ulong()
        af = ctypes.c_int()
        n = ctypes.c_ulong()
        dep = ctypes.c_ulong()
        dados = ctypes.c_void_p()
        r = X.XGetWindowProperty(dpy, ctypes.c_ulong(win),
                                 ctypes.c_ulong(a_prop), 0, 1 << 22, 0,
                                 ctypes.c_ulong(0), ctypes.byref(at),
                                 ctypes.byref(af), ctypes.byref(n),
                                 ctypes.byref(dep), ctypes.byref(dados))
        if r != 0 or not dados:
            return 1
        texto = ctypes.string_at(dados.value, n.value)
        X.XFree(dados)
        X.XDeleteProperty(dpy, ctypes.c_ulong(win), ctypes.c_ulong(a_prop))
        sys.stdout.write(texto.decode("utf-8", "replace"))
        return 0
    return 1


def main():
    if len(sys.argv) < 2:
        return 2
    cmd = sys.argv[1]
    if cmd == "tamanho" and len(sys.argv) >= 3:
        return cmd_tamanho(sys.argv[2])
    if cmd == "maximizar" and len(sys.argv) >= 3:
        return cmd_maximizar(sys.argv[2])
    if cmd == "levantar" and len(sys.argv) >= 3:
        return cmd_levantar(sys.argv[2])
    if cmd == "banda" and len(sys.argv) >= 4:
        return cmd_banda(sys.argv[2], sys.argv[3])
    if cmd == "copiar" and len(sys.argv) >= 3:
        return cmd_copiar(sys.argv[2])
    if cmd == "colar":
        return cmd_colar()
    return 2


if __name__ == "__main__":
    sys.exit(main())

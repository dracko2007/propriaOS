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


def cmd_tamanho(titulo):
    dpy = _abrir()
    if not dpy:
        print("0 0 0 0")
        return 0
    raiz = X.XDefaultRootWindow(dpy)
    melhor = [None, -1]
    _procurar(dpy, raiz, titulo.encode("utf-8"), 0, melhor)
    alvo = melhor[0]
    if not alvo:
        print("0 0 0 0")
        return 0
    attrs = XWindowAttributes()
    if not X.XGetWindowAttributes(dpy, ctypes.c_ulong(alvo),
                                  ctypes.byref(attrs)):
        print("0 0 0 0")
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
    print("%d %d %d %d" % (attrs.width, attrs.height, rx.value, ry.value))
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
    if cmd == "copiar" and len(sys.argv) >= 3:
        return cmd_copiar(sys.argv[2])
    if cmd == "colar":
        return cmd_colar()
    return 2


if __name__ == "__main__":
    sys.exit(main())

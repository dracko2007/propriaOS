#!/usr/bin/env python3
# Propria UX (desktop 9.4.13, build125 - Frente 5) - clicar
# FORA fecha os pop-ups da sessao.
#
# Problema (o padrao Windows que faltava): o menu Iniciar
# aberto e o painel da bandeja (status agrupado) so fechavam
# no botao Fechar deles. Clicar em qualquer outro lugar da
# tela nao fazia nada.
#
# Por que um ajudante X11, e nao o proprio desktop em
# Propria? Porque quem recebe o clique no fundo e nos icones
# e o PCManFM --desktop, um PROCESSO separado: a sessao
# Propria nao ve clique nenhum la. O vigia ve TODOS os
# cliques do botao esquerdo, de qualquer janela:
#
#   - ele segura um grab PASSIVO sincrono do botao 1 na raiz
#     (XGrabButton): a cada aperto, o servidor congela a
#     fila do ponteiro por um instante, o vigia anota a
#     janela clicada e devolve o evento intacto com
#     XAllowEvents(ReplayPointer) - o clique segue para o
#     programa clicado como se o vigia nao existisse (e o
#     PRIMEIRO ato do vigia ao acordar: liberar o evento,
#     antes de qualquer outra coisa);
#   - se a janela clicada e da PROPRIA sessao (classe
#     propria-barra: a barra e todos os pop-ups dela, que o
#     motor cria com painel()), nada acontece - clique
#     dentro continua sendo clique dentro;
#   - se e qualquer outra (o fundo do PCManFM, outro
#     programa, a raiz nua), o vigia grava a marca
#     /tmp/propria-fechar-popups-<uid> (por usuario, F3 da
#     build138 - ver a constante MARCA abaixo); a sessao a le no tique do
#     vigia (250 ms) e fecha os pop-ups abertos
#     (fechar_popups no desktop_sessao.propria).
#
# Os dialogos de DECISAO nao sao pop-ups para este fim: a
# confirmacao de desligar, o aviso de acesso negado e o
# pedido do botao de energia NAO fecham por clique fora
# (quem fecha pop-up e o fechar_popups da sessao, que so
# conhece menu/bandeja/janelas).
#
# Falhar aqui nunca pode quebrar a sessao: se o grab estiver
# ocupado ou o X cair, o vigia anota no log e sai em
# silencio - a sessao segue sem o clique-fora, como antes.
# Log em /var/log/popup-vigia.log. So a biblioteca padrao
# (ctypes sobre a libX11), como o barra_strut.py.

import ctypes
import os
import time

LOG = "/var/log/popup-vigia.log"
# build138 (F3): a marca e POR USUARIO - "/tmp/propria-fechar-
# popups-<uid>", com o uid numerico de quem roda ESTE vigia
# (os.getuid()). Antes era um nome global em /tmp: a sessao
# local (root) criava a marca e a sessao remota (usuario comum)
# a CONSUMIA como se fosse sua (o snippet do desktop usa ";",
# entao o eco da idade rodava mesmo com o rm falhando no /tmp
# sticky) - clique-fora de um usuario fechava os pop-ups do
# outro. O desktop_sessao.propria deriva o MESMO caminho com
# executar_cmd(["id", "-u"]) uma unica vez na subida (global
# marca_popups); uid numerico nao depende de USER/XDG no
# ambiente, que diferem entre a sessao local e a remota.
MARCA = "/tmp/propria-fechar-popups-%d" % os.getuid()
CLASSE_SESSAO = "propria-barra"

X = ctypes.CDLL("libX11.so.6")
X.XOpenDisplay.restype = ctypes.c_void_p
X.XInternAtom.restype = ctypes.c_ulong
X.XGetWindowProperty.argtypes = [
    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
    ctypes.c_long, ctypes.c_int, ctypes.c_ulong,
    ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
    ctypes.POINTER(ctypes.c_void_p)]


class XButtonEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("_pad0", ctypes.c_int),
                ("serial", ctypes.c_ulong),
                ("send_event", ctypes.c_int), ("_pad1", ctypes.c_int),
                ("display", ctypes.c_void_p),
                ("window", ctypes.c_ulong),
                ("root", ctypes.c_ulong),
                ("subwindow", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("x", ctypes.c_int), ("y", ctypes.c_int),
                ("x_root", ctypes.c_int), ("y_root", ctypes.c_int),
                ("state", ctypes.c_uint), ("button", ctypes.c_uint),
                ("same_screen", ctypes.c_int)]


def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write(msg + "\n")
    except OSError:
        pass


# O handler de erro X padrao MATA o processo (exit) em
# BadWindow/BadAccess - uma janela morrendo no meio da
# consulta derrubaria o vigia. Este engole tudo e conta:
# serve tambem para saber se o grab inicial falhou.
_erros = [0]
_tipo_erro_x = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p,
                                ctypes.c_void_p)


def _erro_x(d, e):
    _erros[0] += 1
    return 0


_CB_ERRO_X = _tipo_erro_x(_erro_x)


def _classe(dpy, win):
    # WM_CLASS: "instancia\0classe\0" (tipo STRING=31).
    a = X.XInternAtom(dpy, b"WM_CLASS", True)
    if not a:
        return ""
    at = ctypes.c_ulong()
    af = ctypes.c_int()
    n = ctypes.c_ulong()
    dep = ctypes.c_ulong()
    dados = ctypes.c_void_p()
    r = X.XGetWindowProperty(dpy, ctypes.c_ulong(win),
                             ctypes.c_ulong(a), 0, 64, 0, 31,
                             ctypes.byref(at), ctypes.byref(af),
                             ctypes.byref(n), ctypes.byref(dep),
                             ctypes.byref(dados))
    if r != 0 or not dados:
        return ""
    bruto = ctypes.cast(dados, ctypes.c_char_p).value or b""
    X.XFree(dados)
    return bruto.decode("utf-8", "replace")


def _arvore(dpy, win):
    # (raiz, pai, primeiro_filho) da janela, ou None.
    r_ret = ctypes.c_ulong()
    p_ret = ctypes.c_ulong()
    filhos = ctypes.c_void_p()
    n = ctypes.c_uint()
    if not X.XQueryTree(dpy, ctypes.c_ulong(win),
                        ctypes.byref(r_ret), ctypes.byref(p_ret),
                        ctypes.byref(filhos), ctypes.byref(n)):
        return None
    filho = None
    if filhos and n.value:
        arr = ctypes.cast(filhos,
                          ctypes.POINTER(ctypes.c_ulong * n.value))
        filho = arr.contents[0]
        X.XFree(filhos)
    return r_ret.value, p_ret.value, filho


def _filhos(dpy, win):
    # Todos os filhos imediatos da janela (lista, pode ser []).
    r_ret = ctypes.c_ulong()
    p_ret = ctypes.c_ulong()
    filhos = ctypes.c_void_p()
    n = ctypes.c_uint()
    if not X.XQueryTree(dpy, ctypes.c_ulong(win),
                        ctypes.byref(r_ret), ctypes.byref(p_ret),
                        ctypes.byref(filhos), ctypes.byref(n)):
        return []
    res = []
    if filhos and n.value:
        arr = ctypes.cast(filhos,
                          ctypes.POINTER(ctypes.c_ulong * n.value))
        res = [arr.contents[i] for i in range(n.value)]
        X.XFree(filhos)
    return res


def _eh_da_sessao(dpy, win):
    # A janela clicada pode chegar de dois jeitos:
    #  a) o QUADRO do IceWM (filho da raiz) - a cliente mora
    #     DENTRO dele (quadro -> container -> cliente, o
    #     caminho do barra_strut): desce a cadeia do primeiro
    #     filho procurando a classe da sessao;
    #  b) uma janela-folha da propria sessao - as areas de
    #     clique da barra sao janelas filhas InputOnly, sem
    #     classe e sem filhos: a sessao esta PARA CIMA, na
    #     janela-mae (a barra). Sobe a cadeia de pais.
    # (build125, achado do aceite: sem a subida, TODO clique
    # nas zonas da bandeja era lido como "fora" - o painel de
    # status abria e o tique do vigia o fechava em <=250 ms,
    # tao rapido que nem aparecia na tela. Os botoes do menu
    # Iniciar nao sofriam: o clique neles cai no quadro da
    # barra, e a descida achava a classe.)
    # Confere a propria janela tambem (o fundo do PCManFM e
    # filho direto da raiz, sem quadro).
    # build128: varredura LIMITADA da subarvore (largura,
    # teto de 24 janelas) em vez da descida pelo PRIMEIRO
    # filho. A descida antiga falhava quando o IceWM
    # enquadrava a janela da sessao: o quadro tem VARIOS
    # filhos (os botoes do titulo vem antes do cliente na
    # lista) e o clique no painel de Energia enquadrado caia
    # "fora" - a marca gravada fechava a confirmacao que o
    # clique tinha acabado de abrir (o relato do dono,
    # reproduzido no aceite da build128 com o vigia
    # instrumentado). Com a varredura, qualquer descendente
    # com a classe da sessao classifica o clique como dentro.
    fila = [win]
    vistos = 0
    while fila and vistos < 24:
        atual = fila.pop(0)
        vistos += 1
        if not atual:
            continue
        if CLASSE_SESSAO in _classe(dpy, atual):
            return True
        fila.extend(_filhos(dpy, atual))
    atual = win
    for _ in range(5):
        if not atual:
            return False
        if CLASSE_SESSAO in _classe(dpy, atual):
            return True
        t = _arvore(dpy, atual)
        if not t:
            return False
        pai = t[1]
        if not pai or pai == t[0]:
            return False
        atual = pai
    return False


def main():
    dpy = None
    while not dpy:
        dpy = X.XOpenDisplay(None)
        if not dpy:
            time.sleep(2)
    dpy = ctypes.c_void_p(dpy)
    X.XSetErrorHandler(_CB_ERRO_X)
    raiz = X.XDefaultRootWindow(dpy)

    # GrabModeSync=0 no ponteiro: o servidor congela a fila
    # ate o XAllowEvents. GrabModeAsync=1 no teclado (tanto
    # faz: o grab e so do botao). AnyModifier = 0x8000.
    antes = _erros[0]
    X.XGrabButton(dpy, 1, 0x8000, ctypes.c_ulong(raiz), 1,
                  1 << 2,  # ButtonPressMask
                  0, 1, 0, 0)
    X.XSync(dpy, 0)
    if _erros[0] > antes:
        log("aviso: o grab do botao 1 falhou (outro cliente ja "
            "o tinha?) - clique-fora desligado nesta sessao")
        return 0
    log("popup-vigia iniciado (grab do botao 1 na raiz)")

    evento = ctypes.create_string_buffer(256)
    ultima_marca = 0.0
    while True:
        X.XNextEvent(dpy, evento)
        ev = ctypes.cast(evento, ctypes.POINTER(XButtonEvent)).contents
        # PRIMEIRO: devolve o clique ao dono, intacto.
        # ReplayPointer = 2.
        try:
            X.XAllowEvents(dpy, 2, ev.time)
            X.XFlush(dpy)
        except Exception:
            pass
        if ev.type != 4 or ev.button != 1:  # ButtonPress do botao 1
            continue
        try:
            alvo = ev.subwindow
            if alvo and _eh_da_sessao(dpy, alvo):
                continue
            agora = time.time()
            if agora - ultima_marca < 0.3:
                continue
            ultima_marca = agora
            with open(MARCA, "w") as f:
                f.write("fechar\n")
        except Exception as e:  # nunca derruba a sessao
            log("aviso: %r" % (e,))


if __name__ == "__main__":
    main()

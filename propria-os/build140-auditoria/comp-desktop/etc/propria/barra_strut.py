#!/usr/bin/env python3
# Propria UX (desktop 9.4.6, build117; busca corrigida na
# build122) - reserva da faixa da barra de tarefas.
#
# Problema (SPEC-janelas, achado do dono em 1366x768): a barra do
# Propria UX nao reservava a faixa dela na tela. Sem reserva, o
# IceWM considera a area util = tela inteira e janelas maximizadas
# deslizam PARA BAIXO da barra - o corte inferior em todos os
# programas (botoes Salvar/Fechar das Configuracoes inalcancaveis).
#
# Correcao (estagio 1 da SPEC, sem mudar o motor): este ajudante
# vigia a janela da barra (titulo "Barra Propria", classe
# propria-barra) e grava NELA as propriedades EWMH de reserva:
#   _NET_WM_STRUT_PARTIAL (bottom = altura da barra, faixa inteira)
#   _NET_WM_STRUT         (idem, forma legada)
# Com a reserva, o _NET_WORKAREA do IceWM passa a ser
# (tela - barra) e maximizar/posicionar respeita a faixa.
#
# build122 (item 4 da rodada do dono - "no hardware real a
# maximizada fica ABAIXO da barra"): a busca original olhava SO
# os filhos DIRETOS da raiz, por XFetchName. Mas o IceWM
# ENQUADRA a barra: os filhos diretos da raiz sao os quadros
# dele (nome "Frame") e a barra de verdade e NETA da raiz
# (raiz -> Frame -> Container -> "Barra Propria"). O ajudante
# rodava, nunca achava a barra, nunca aplicava a reserva - e a
# WORKAREA ficava a tela inteira (provado em guest na v20:
# _NET_WORKAREA [0,0,1366,768] e o quadro maximizado com
# fundo=768, sob a barra em 728..768). A busca agora e
# RECURSIVA na arvore inteira, por titulo OU pela instancia da
# classe (propria-barra), e a reserva vai na janela-cliente (e
# dela que o IceWM le). A geometria (altura/largura) continua
# lida da propria barra, como na build117.
#
# A sessao do desktop reinicia a barra quando aplica
# configuracoes; por isso o ajudante NAO roda uma vez so: ele
# vigia (1s) e reaplica a reserva se uma barra nova nascer.
# Roda pelo xinitrc, em fundo. Log em /var/log/barra-strut.log.
#
# Usa so a biblioteca padrao (ctypes sobre a libX11) - o mesmo
# python3 de que os servicos do sistema ja dependem.

import ctypes
import time

LOG = "/var/log/barra-strut.log"
TITULO_BARRA = b"Barra Propria"
CLASSE_BARRA = "propria-barra"

X = ctypes.CDLL("libX11.so.6")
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

_pendentes = []


def _flush_log():
    # O /var/log do sistema instalado e um symlink cujo alvo pode
    # nascer DEPOIS do ajudante (montagem tardia): uma escrita que
    # falha nao pode perder a linha. As linhas ficam na fila e cada
    # volta do laco tenta gravar de novo, ate conseguir.
    while _pendentes:
        try:
            with open(LOG, "a") as f:
                for m in _pendentes:
                    f.write(m + "\n")
            del _pendentes[:]
        except OSError:
            return


def log(msg):
    _pendentes.append(msg)
    _flush_log()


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
    r = X.XGetWindowProperty(dpy, ctypes.c_ulong(win), ctypes.c_ulong(a),
                             0, 64, 0, 31, ctypes.byref(at),
                             ctypes.byref(af), ctypes.byref(n),
                             ctypes.byref(dep), ctypes.byref(dados))
    if r != 0 or not dados:
        return ""
    bruto = ctypes.cast(dados, ctypes.c_char_p).value or b""
    X.XFree(dados)
    return bruto.decode("utf-8", "replace")


def _eh_barra(dpy, win):
    if _nome(dpy, win) == TITULO_BARRA:
        return True
    return CLASSE_BARRA in _classe(dpy, win)


def _procurar(dpy, win, profundidade):
    # Recursivo: a barra mora dentro do quadro do IceWM.
    if profundidade > 6:
        return None
    if _eh_barra(dpy, win):
        return win
    r_ret = ctypes.c_ulong()
    p_ret = ctypes.c_ulong()
    filhos = ctypes.c_void_p()
    n = ctypes.c_uint()
    if not X.XQueryTree(dpy, ctypes.c_ulong(win), ctypes.byref(r_ret),
                        ctypes.byref(p_ret), ctypes.byref(filhos),
                        ctypes.byref(n)):
        return None
    achou = None
    if filhos and n.value:
        arr = ctypes.cast(filhos, ctypes.POINTER(ctypes.c_ulong * n.value))
        for f in arr.contents:
            achou = _procurar(dpy, f, profundidade + 1)
            if achou:
                break
        X.XFree(filhos)
    return achou


def _moldura(dpy, win):
    # build139: a moldura do WM mora na janela-quadro (a mae da
    # barra): _NET_FRAME_EXTENTS nela diz se o IceWM emoldurou a
    # barra (o defeito da foto do dono no Luna: barra com titulo
    # e barra do IceWM visivel). Devolve (esq, dir, topo, base)
    # ou None se a mae nao tem a propriedade.
    r_ret = ctypes.c_ulong()
    p_ret = ctypes.c_ulong()
    filhos = ctypes.c_void_p()
    n = ctypes.c_uint()
    if not X.XQueryTree(dpy, ctypes.c_ulong(win), ctypes.byref(r_ret),
                        ctypes.byref(p_ret), ctypes.byref(filhos),
                        ctypes.byref(n)):
        return None
    if filhos:
        X.XFree(filhos)
    mae = p_ret.value
    if not mae or mae == r_ret.value:
        return None
    a_frame = X.XInternAtom(dpy, b"_NET_FRAME_EXTENTS", True)
    if not a_frame:
        return None
    at = ctypes.c_ulong()
    af = ctypes.c_int()
    qtd = ctypes.c_ulong()
    dep = ctypes.c_ulong()
    dados = ctypes.c_void_p()
    r = X.XGetWindowProperty(dpy, ctypes.c_ulong(mae),
                             ctypes.c_ulong(a_frame),
                             0, 4, 0, 0,
                             ctypes.byref(at), ctypes.byref(af),
                             ctypes.byref(qtd), ctypes.byref(dep),
                             ctypes.byref(dados))
    if r != 0 or not dados or qtd.value < 4:
        return None
    vals = ctypes.cast(dados, ctypes.POINTER(ctypes.c_ulong * 4))
    ext = tuple(vals.contents)
    X.XFree(dados)
    return ext


def main():
    dpy = None
    while not dpy:
        dpy = X.XOpenDisplay(None)
        if not dpy:
            time.sleep(2)
    dpy = ctypes.c_void_p(dpy)

    raiz = X.XDefaultRootWindow(dpy)
    a_strut_parcial = X.XInternAtom(dpy, b"_NET_WM_STRUT_PARTIAL", False)
    a_strut = X.XInternAtom(dpy, b"_NET_WM_STRUT", False)
    a_cardinal = X.XInternAtom(dpy, b"CARDINAL", False)

    aplicada = None  # (janela, altura, largura) da ultima reserva
    moldura_de = None  # janela da barra ja diagnosticada (build139)
    voltas_sem_barra = 0
    log("barra-strut iniciado (busca recursiva, build122)")

    while True:
        try:
            alvo = _procurar(dpy, raiz, 0)
            if alvo:
                voltas_sem_barra = 0
                # geometria da barra: altura = faixa; largura = trecho
                attrs = ctypes.create_string_buffer(256)
                X.XGetWindowAttributes(dpy, ctypes.c_ulong(alvo), attrs)
                ints = ctypes.cast(attrs, ctypes.POINTER(ctypes.c_int * 4))
                largura = ints.contents[2]
                altura = ints.contents[3]
                if largura > 0 and altura > 0 and \
                        aplicada != (alvo, altura, largura):
                    parcial = (ctypes.c_ulong * 12)(
                        0, 0, 0, altura,
                        0, 0, 0, 0,
                        0, 0, 0, largura - 1)
                    X.XChangeProperty(dpy, ctypes.c_ulong(alvo),
                                      ctypes.c_ulong(a_strut_parcial),
                                      ctypes.c_ulong(a_cardinal), 32, 0,
                                      parcial, 12)
                    legado = (ctypes.c_ulong * 4)(0, 0, 0, altura)
                    X.XChangeProperty(dpy, ctypes.c_ulong(alvo),
                                      ctypes.c_ulong(a_strut),
                                      ctypes.c_ulong(a_cardinal), 32, 0,
                                      legado, 4)
                    X.XFlush(dpy)
                    aplicada = (alvo, altura, largura)
                    log("reserva aplicada: janela %d, faixa inferior "
                        "de %d px em %d px de largura"
                        % (alvo, altura, largura))
                # build139: diagnostico da moldura, uma vez por
                # barra nova - e a prova textual de que a barra
                # esta (ou nao) emoldurada pelo WM.
                if moldura_de != alvo:
                    moldura_de = alvo
                    ext = _moldura(dpy, alvo)
                    if ext and (ext[0] or ext[1] or ext[2] or ext[3]):
                        log("barra %d COM moldura do WM (extents "
                            "%s) - a casca nao e so a barra"
                            % (alvo, ext))
                    else:
                        log("barra %d sem moldura (dock limpo)"
                            % alvo)
            else:
                aplicada = None
                moldura_de = None
                voltas_sem_barra += 1
                if voltas_sem_barra % 30 == 1:
                    log("aviso: barra nao encontrada na arvore de janelas")
        except Exception as e:  # nunca derruba a sessao por causa disto
            if not _pendentes:
                log("aviso: %r" % (e,))
        _flush_log()
        time.sleep(1)


if __name__ == "__main__":
    main()

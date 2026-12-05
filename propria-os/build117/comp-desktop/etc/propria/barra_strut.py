#!/usr/bin/env python3
# Propria UX (desktop 9.4.6, build117) - reserva da faixa da barra.
#
# Problema (SPEC-janelas, achado do dono em 1366x768): a barra do
# Propria UX nao reservava a faixa dela na tela. Sem reserva, o
# IceWM considera a area util = tela inteira e janelas maximizadas
# deslizam PARA BAIXO da barra - o corte inferior em todos os
# programas (botoes Salvar/Fechar das Configuracoes inalcancaveis).
#
# Correcao (estagio 1 da SPEC, sem mudar o motor): este ajudante
# vigia a janela da barra (titulo "Barra Propria", classe
# PropriaBarra) e grava nela as propriedades EWMH de reserva:
#   _NET_WM_STRUT_PARTIAL (bottom = altura da barra, faixa inteira)
#   _NET_WM_STRUT         (idem, forma legada)
# Com a reserva, o _NET_WORKAREA do IceWM passa a ser
# (tela - barra) e maximizar/posicionar respeita a faixa.
#
# A sessao do desktop reinicia a barra quando aplica configuracoes;
# por isso o ajudante NAO roda uma vez so: ele vigia (1s) e reaplica
# a reserva se uma barra nova nascer. Roda pelo xinitrc, em fundo.
# Log em /var/log/barra-strut.log (uma linha por aplicacao).
#
# Usa so a biblioteca padrao (ctypes sobre a libX11) - o mesmo
# python3 de que os servicos do sistema ja dependem.

import ctypes
import time

LOG = "/var/log/barra-strut.log"
TITULO_BARRA = b"Barra Propria"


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


def main():
    X = ctypes.CDLL("libX11.so.6")
    X.XOpenDisplay.restype = ctypes.c_void_p
    X.XInternAtom.restype = ctypes.c_ulong
    X.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                             ctypes.POINTER(ctypes.c_void_p)]

    dpy = None
    while not dpy:
        dpy = X.XOpenDisplay(None)
        if not dpy:
            time.sleep(2)

    raiz = X.XDefaultRootWindow(ctypes.c_void_p(dpy))
    a_strut_parcial = X.XInternAtom(ctypes.c_void_p(dpy),
                                    b"_NET_WM_STRUT_PARTIAL", False)
    a_strut = X.XInternAtom(ctypes.c_void_p(dpy),
                            b"_NET_WM_STRUT", False)
    a_cardinal = X.XInternAtom(ctypes.c_void_p(dpy), b"CARDINAL", False)

    aplicada = None  # (janela, altura, largura) da ultima reserva

    while True:
        try:
            # enumera as janelas de topo procurando a barra
            r_ret = ctypes.c_ulong()
            p_ret = ctypes.c_ulong()
            filhos = ctypes.c_void_p()
            n = ctypes.c_uint()
            X.XQueryTree(ctypes.c_void_p(dpy), ctypes.c_ulong(raiz),
                         ctypes.byref(r_ret), ctypes.byref(p_ret),
                         ctypes.byref(filhos), ctypes.byref(n))
            alvo = None
            if filhos:
                arr = ctypes.cast(filhos,
                                  ctypes.POINTER(ctypes.c_ulong * n.value))
                for win in arr.contents:
                    nome = ctypes.c_void_p()
                    if X.XFetchName(ctypes.c_void_p(dpy),
                                    ctypes.c_ulong(win),
                                    ctypes.byref(nome)) and nome:
                        txt = ctypes.cast(nome, ctypes.c_char_p).value
                        X.XFree(nome)
                        if txt == TITULO_BARRA:
                            alvo = win
                            break
                X.XFree(filhos)

            if alvo:
                # geometria da barra: altura = faixa; largura = trecho
                attrs = ctypes.create_string_buffer(256)
                X.XGetWindowAttributes(ctypes.c_void_p(dpy),
                                       ctypes.c_ulong(alvo), attrs)
                ints = ctypes.cast(attrs, ctypes.POINTER(ctypes.c_int * 4))
                largura = ints.contents[2]
                altura = ints.contents[3]
                if largura > 0 and altura > 0 and \
                        aplicada != (alvo, altura, largura):
                    parcial = (ctypes.c_ulong * 12)(
                        0, 0, 0, altura,
                        0, 0, 0, 0,
                        0, 0, 0, largura - 1)
                    X.XChangeProperty(ctypes.c_void_p(dpy),
                                      ctypes.c_ulong(alvo),
                                      ctypes.c_ulong(a_strut_parcial),
                                      ctypes.c_ulong(a_cardinal), 32, 0,
                                      parcial, 12)
                    legado = (ctypes.c_ulong * 4)(0, 0, 0, altura)
                    X.XChangeProperty(ctypes.c_void_p(dpy),
                                      ctypes.c_ulong(alvo),
                                      ctypes.c_ulong(a_strut),
                                      ctypes.c_ulong(a_cardinal), 32, 0,
                                      legado, 4)
                    X.XFlush(ctypes.c_void_p(dpy))
                    aplicada = (alvo, altura, largura)
                    log("reserva aplicada: janela %d, faixa inferior "
                        "de %d px em %d px de largura"
                        % (alvo, altura, largura))
            else:
                aplicada = None
        except Exception as e:  # nunca derruba a sessao por causa disto
            if not _pendentes:
                log("aviso: %r" % (e,))
        _flush_log()
        time.sleep(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# Lista as janelas com titulo e geometria ABSOLUTA (build106).
# Uso: janelas.py  -> linhas "x y larg alt titulo"
# Os drivers usam isto para clicar em coordenadas reais, sem
# depender de onde o IceWM colocou a janela.
import ctypes
import os
import sys

x11 = ctypes.CDLL("libX11.so.6")
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XRootWindow.restype = ctypes.c_void_p
dpy = x11.XOpenDisplay(os.environ.get("DISPLAY", ":0").encode())
if not dpy:
    print("sem display")
    sys.exit(1)
root = x11.XRootWindow(dpy, 0)


def nome(win):
    p = ctypes.c_char_p()
    if x11.XFetchName(dpy, win, ctypes.byref(p)) and p.value:
        return p.value.decode("utf-8", "replace")
    return ""


def geom_abs(win):
    rx = ctypes.c_int()
    ry = ctypes.c_int()
    filho = ctypes.c_void_p()
    x11.XTranslateCoordinates(dpy, win, root, 0, 0,
                              ctypes.byref(rx), ctypes.byref(ry),
                              ctypes.byref(filho))
    r = ctypes.c_void_p()
    x = ctypes.c_int()
    y = ctypes.c_int()
    w = ctypes.c_uint()
    h = ctypes.c_uint()
    b = ctypes.c_uint()
    dd = ctypes.c_uint()
    x11.XGetGeometry(dpy, win, ctypes.byref(r), ctypes.byref(x),
                     ctypes.byref(y), ctypes.byref(w),
                     ctypes.byref(h), ctypes.byref(b),
                     ctypes.byref(dd))
    return rx.value, ry.value, w.value, h.value


def varrer(win):
    r = ctypes.c_void_p()
    pai = ctypes.c_void_p()
    filhos = ctypes.POINTER(ctypes.c_ulong)()
    n = ctypes.c_uint()
    if not x11.XQueryTree(dpy, win, ctypes.byref(r), ctypes.byref(pai),
                          ctypes.byref(filhos), ctypes.byref(n)):
        return
    for i in range(n.value):
        f = filhos[i]
        t = nome(f)
        if t:
            x, y, w, h = geom_abs(f)
            print("%d %d %d %d %s" % (x, y, w, h, t), flush=True)
        varrer(f)
    if filhos:
        x11.XFree(ctypes.cast(filhos, ctypes.c_void_p))


varrer(root)

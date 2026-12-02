#!/usr/bin/env python3
# Localiza janela pelo trecho do titulo e imprime "x y larg alt"
# absolutos (ctypes/libX11 do guest). Uso: localizar.py <trecho>
import ctypes, os, sys
x11 = ctypes.CDLL("libX11.so.6")
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XInternAtom.restype = ctypes.c_ulong
dpy = x11.XOpenDisplay(os.environ.get("DISPLAY", ":0").encode())
if not dpy: sys.exit(1)
dpy = ctypes.c_void_p(dpy)
root = ctypes.c_ulong(0)
x11.XDefaultRootWindow.restype = ctypes.c_ulong
root = x11.XDefaultRootWindow(dpy)
trecho = sys.argv[1]
class XWA(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int) for n in ("x","y","width","height","border_width","depth")] + \
               [("visual", ctypes.c_void_p), ("root", ctypes.c_ulong), ("class", ctypes.c_int),
                ("bit_gravity", ctypes.c_int), ("win_gravity", ctypes.c_int),
                ("backing_store", ctypes.c_int), ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int),
                ("colormap", ctypes.c_ulong), ("map_installed", ctypes.c_int),
                ("map_state", ctypes.c_int), ("all_event_masks", ctypes.c_long),
                ("your_event_mask", ctypes.c_long), ("do_not_propagate_mask", ctypes.c_long),
                ("override_redirect", ctypes.c_int), ("screen", ctypes.c_void_p)]
def nome(win):
    nome_p = ctypes.c_char_p()
    if x11.XFetchName(dpy, ctypes.c_ulong(win), ctypes.byref(nome_p)) and nome_p.value:
        return nome_p.value.decode("utf-8", "replace")
    return ""
def filhos(win):
    r = ctypes.c_ulong(); p = ctypes.c_ulong()
    lst = ctypes.POINTER(ctypes.c_ulong)(); n = ctypes.c_uint()
    if not x11.XQueryTree(dpy, ctypes.c_ulong(win), ctypes.byref(r), ctypes.byref(p), ctypes.byref(lst), ctypes.byref(n)):
        return []
    out = [lst[i] for i in range(n.value)]
    x11.XFree(lst)
    return out
def procurar(win, prof=0):
    if prof > 3: return None
    for f in filhos(win):
        nm = nome(f)
        if trecho in nm:
            wa = XWA()
            x11.XGetWindowAttributes(dpy, ctypes.c_ulong(f), ctypes.byref(wa))
            xr, yr = ctypes.c_int(), ctypes.c_int()
            filho_ret = ctypes.c_ulong()
            x11.XTranslateCoordinates(dpy, ctypes.c_ulong(f), ctypes.c_ulong(root),
                                      0, 0, ctypes.byref(xr), ctypes.byref(yr), ctypes.byref(filho_ret))
            print(xr.value, yr.value, wa.width, wa.height)
            return True
        if procurar(f, prof + 1): return True
    return None
if not procurar(root):
    sys.exit(2)

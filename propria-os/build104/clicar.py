#!/usr/bin/env python3
# Clique X11 via ctypes (libXtst/libX11 do proprio guest).
# Uso: clicar.py <x> <y> [espera_s]
import ctypes
import os
import sys
import time

x11 = ctypes.CDLL("libX11.so.6")
xtst = ctypes.CDLL("libXtst.so.6")
x11.XOpenDisplay.restype = ctypes.c_void_p
dpy = x11.XOpenDisplay(os.environ.get("DISPLAY", ":0").encode())
if not dpy:
    print("sem display")
    sys.exit(1)
x = int(sys.argv[1])
y = int(sys.argv[2])
xtst.XTestFakeMotionEvent(ctypes.c_void_p(dpy), 0, x, y, 0)
x11.XFlush(ctypes.c_void_p(dpy))
time.sleep(0.4)
xtst.XTestFakeButtonEvent(ctypes.c_void_p(dpy), 1, 1, 0)
x11.XFlush(ctypes.c_void_p(dpy))
time.sleep(0.3)
xtst.XTestFakeButtonEvent(ctypes.c_void_p(dpy), 1, 0, 0)
x11.XFlush(ctypes.c_void_p(dpy))
print("clique em", x, y)

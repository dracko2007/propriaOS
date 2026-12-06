import ctypes, sys, time

x, y = int(sys.argv[1]), int(sys.argv[2])
X = ctypes.CDLL("libX11.so.6")
T = ctypes.CDLL("libXtst.so.6")
X.XOpenDisplay.restype = ctypes.c_void_p
d = X.XOpenDisplay(None)
if not d:
    print("sem display")
    sys.exit(1)
root = X.XDefaultRootWindow(ctypes.c_void_p(d))
T.XTestFakeMotionEvent(ctypes.c_void_p(d), -1, x, y, 0)
X.XFlush(ctypes.c_void_p(d))
time.sleep(0.3)
T.XTestFakeButtonEvent(ctypes.c_void_p(d), 1, 1, 0)
X.XFlush(ctypes.c_void_p(d))
time.sleep(0.15)
T.XTestFakeButtonEvent(ctypes.c_void_p(d), 1, 0, 0)
X.XFlush(ctypes.c_void_p(d))
print("clique injetado em", x, y)

import ctypes, sys

X = ctypes.CDLL("libX11.so.6")


class Attr(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int),
                ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int),
                ("depth", ctypes.c_int),
                ("visual", ctypes.c_void_p),
                ("root", ctypes.c_ulong),
                ("class_", ctypes.c_int),
                ("bit_gravity", ctypes.c_int),
                ("win_gravity", ctypes.c_int),
                ("backing_store", ctypes.c_int),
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


X.XOpenDisplay.restype = ctypes.c_void_p
X.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                         ctypes.POINTER(ctypes.c_char_p)]
d = X.XOpenDisplay(None)
if not d:
    print("sem display")
    sys.exit(1)
d = ctypes.c_void_p(d)
root = X.XDefaultRootWindow(d)


def nome(win):
    p = ctypes.c_char_p()
    if X.XFetchName(d, win, ctypes.byref(p)) and p.value:
        return p.value.decode("utf-8", "replace")
    return ""


ALVO = "IA Propria"


def anda(win, prof, ox, oy, dentro=False):
    a = Attr()
    if not X.XGetWindowAttributes(d, win, ctypes.byref(a)):
        return
    ax, oy2 = ox + a.x, oy + a.y
    n = nome(win)
    if ALVO in n:
        dentro = True
    if dentro:
        print("  " * prof + "win %d '%s' abs=(%d,%d) %dx%d map=%d" %
              (win, n, ax, oy2, a.width, a.height, a.map_state))
    if prof >= 4:
        return
    filhos = ctypes.POINTER(ctypes.c_ulong)()
    nf = ctypes.c_uint()
    raiz = ctypes.c_ulong()
    pai = ctypes.c_ulong()
    if X.XQueryTree(d, win, ctypes.byref(raiz), ctypes.byref(pai),
                    ctypes.byref(filhos), ctypes.byref(nf)):
        for i in range(nf.value):
            anda(filhos[i], prof + 1, ax, oy2, dentro)


anda(root, 0, 0, 0)

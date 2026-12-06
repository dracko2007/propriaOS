import ctypes, sys

X = ctypes.CDLL("libX11.so.6")
XF = ctypes.CDLL("libXfixes.so.6")


class Img(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short),
                ("width", ctypes.c_ushort), ("height", ctypes.c_ushort),
                ("xhot", ctypes.c_ushort), ("yhot", ctypes.c_ushort),
                ("serial", ctypes.c_ulong),
                ("pixels", ctypes.POINTER(ctypes.c_ulong)),
                ("atom", ctypes.c_ulong),
                ("name", ctypes.c_char_p)]


X.XOpenDisplay.restype = ctypes.c_void_p
XF.XFixesGetCursorImage.restype = ctypes.POINTER(Img)
d = X.XOpenDisplay(None)
if not d:
    print("sem display")
    sys.exit(1)
img = XF.XFixesGetCursorImage(ctypes.c_void_p(d)).contents
print("cursor:", img.width, "x", img.height, "hot", img.xhot, img.yhot)
for yy in range(img.height):
    linha = ""
    for xx in range(img.width):
        p = img.pixels[yy * img.width + xx]
        a = (p >> 24) & 0xFF
        linha += "#" if a > 128 else ("." if a > 10 else " ")
    print(linha)
